"""
uvicorn service.main:app --reload
http://127.0.0.1:8000/docs
"""
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path
import csv
from fastapi.responses import FileResponse
import joblib
import urllib.request
import xml.etree.ElementTree as ET
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field


KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "eval"))  # dogrulama, ad_onarim, run_sql
sys.path.insert(0, str(KOK / "router"))  # router modelinin ihtiyaç duyduğu kural.kucuk_harf
load_dotenv(KOK / ".env")  # DATABASE_URL ve OPENAI_API_KEY buradan okunur

from ad_onarim import adlari_onar
from dogrulama import dogrula
from ortak import db_uri, log_yaz, model_cagir, sema_getir
from run_sql import run_sql
from service.db_log import istatistik, log_kaydet

DB_KOK = KOK / "data/TURSpider/database"
LOG_DOSYASI = KOK / "results/servis_log.jsonl"  # deney loglarından ayrı
ESIK = 0.37  # aşama 9'da train üzerinden b kuralıyla seçildi
ONARIM = False  # aşama 9: onarımsız tasarım train'de daha iyi çıktı
ROUTER = joblib.load(KOK / "router/model_tfidf_onarimsiz.joblib")  # servis açılırken bir kez yüklenir
model_cagir("qwen", "test", "CREATE TABLE t (x INT);")  # ısınma: qwen'i gpu'ya şimdi yükle
app = FastAPI(title="Maliyet Duyarlı Türkçe Text-to-SQL")
# veritabanı -> örnek sorular (öneriler için dev setinden)
ORNEKLER = {}
with open(KOK / "service/ornekler.csv", encoding="utf-8") as f:  # her sql için tek soru (eval/ornek_sec.py)
    for satir in csv.DictReader(f):
        ORNEKLER.setdefault(satir["db_id"], []).append(satir["soru"])


class SorguIstegi(BaseModel):
    soru: str = Field(min_length=1, max_length=500)  # boş ya da aşırı uzun soru gpt'ye gitmesin
    db_id: str

    model_config = {"json_schema_extra": {"examples": [
        {"soru": "1930'dan önce kurulmuş ülkelerin toplam farklı resmi dil sayısı nedir?",
         "db_id": "dünya_1"}
    ]}}


class SorguCevabi(BaseModel):
    secim: str  # kucuk / buyuk
    neden: str  # kararın sebebi
    model: str  # cevabı veren model
    kucuk_sql: str  # qwen'in sql'i (gerekirse onarılmış)
    sql: str
    onarildi: bool  # ad onarımı uygulandı mı
    router_olasilik: float | None  # router'ın "qwen yanlış" olasılığı
    esik: float  # router eşiği
    gecerli: bool
    ok: bool
    rows: list | None = None
    hata: str | None = None
    model_sure_sn: float
    toplam_sure_sn: float
    maliyet_usd: float


def kontrol_et(db_yolu, sql):
    """doğrula, geçmezse adları onar: (sql, geçti mi, onarıldı mı)"""
    conn = sqlite3.connect(db_uri(db_yolu), uri=True)
    try:
        gecti, _, _ = dogrula(conn, sql)
        if gecti or not ONARIM:  # onarım kapalıysa geçersiz sql doğrudan gpt'ye
            return sql, gecti, False
        yeni_sql, gecti = adlari_onar(conn, sql)
        return yeni_sql, gecti, yeni_sql != sql
    finally:
        conn.close()


def route(soru, sql):
    """router: qwen'in cevabının yanlış olma olasılığı"""
    return float(ROUTER.predict_proba([f"{soru} [sql] {sql}"])[0, 1])  # eğitimdeki girdi biçimiyle aynı


def calistir(db_yolu, sql):
    conn = sqlite3.connect(db_uri(db_yolu), uri=True)
    try:
        return run_sql(conn, sql)
    finally:
        conn.close()


@app.post("/query", response_model=SorguCevabi)
def query(istek: SorguIstegi):
    t0 = time.perf_counter()
    db_yolu = DB_KOK / istek.db_id / f"{istek.db_id}.sqlite"

    try:
        sema = sema_getir(db_yolu)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"db_id bulunamadı: {istek.db_id}")

    # 1) küçük model: üret, doğrula, gerekirse onar
    kucuk = model_cagir("qwen", istek.soru, sema)
    model_sure = kucuk["sure_sn"]
    maliyet = kucuk["maliyet_usd"]
    girdi, cikti = kucuk["girdi_token"], kucuk["cikti_token"]
    if kucuk["hata"]:  # ollama kapalı vb.
        sql, gecti, onarildi = "", False, False
    else:
        sql, gecti, onarildi = kontrol_et(db_yolu, kucuk["tahmin_sql"])
    kucuk_sql = sql

    # 2) karar: geçtiyse router sorulur, geçmediyse doğrudan büyük model
    olasilik = None
    if gecti:
        olasilik = route(istek.soru, sql)
        secim = "buyuk" if olasilik >= ESIK else "kucuk"
        neden = "küçük modelin cevabı riskli bulundu" if secim == "buyuk" else "küçük modelin cevabı yeterli bulundu"
    else:
        secim = "buyuk"
        neden = "küçük modele ulaşılamadı" if kucuk["hata"] else "küçük modelin SQL'i geçersiz"
    # 3) gerekirse büyük model
    model = "qwen"
    if secim == "buyuk":
        model = "gpt4om"
        buyuk = model_cagir(model, istek.soru, sema)
        model_sure += buyuk["sure_sn"]
        maliyet += buyuk["maliyet_usd"]
        girdi += buyuk["girdi_token"]
        cikti += buyuk["cikti_token"]
        if buyuk["hata"]:
            sql, gecti = "", False
        else:
            sql, gecti, _ = kontrol_et(db_yolu, buyuk["tahmin_sql"])

    # 4) geçerli sql'i çalıştır
    if gecti:
        sonuc = calistir(db_yolu, sql)
    else:
        sonuc = {"ok": False, "rows": None, "error": "SQL doğrulamadan geçmedi"}

    toplam = round(time.perf_counter() - t0, 3)
    kayit = {
        "soru": istek.soru, "db_id": istek.db_id, "secim": secim, "neden": neden,
        "router_olasilik": olasilik, "model": model, "onarildi": onarildi,
        "gecerli": gecti, "ok": sonuc["ok"], "kucuk_sql": kucuk_sql, "sql": sql,
        "girdi_token": girdi, "cikti_token": cikti, "maliyet_usd": maliyet,
        "sure_ms": int(toplam * 1000), "hata": sonuc["error"],
    }
    try:
        log_kaydet(kayit)
    except Exception as e:  # veritabanı kapalıysa cevap yine dönsün, kayıt dosyaya düşsün
        log_yaz(LOG_DOSYASI, {**kayit, "zaman": datetime.now().isoformat(timespec="seconds"),
                              "db_hatasi": str(e)})

    return SorguCevabi(
        secim=secim, neden=neden, model=model, kucuk_sql=kucuk_sql, sql=sql, onarildi=onarildi,
        router_olasilik=olasilik, esik=ESIK, gecerli=gecti, ok=sonuc["ok"], rows=sonuc["rows"],
        hata=sonuc["error"], model_sure_sn=round(model_sure, 3), toplam_sure_sn=toplam,
        maliyet_usd=maliyet,
    )

@app.get("/stats")
def stats():
    return istatistik()

@app.get("/", include_in_schema=False)
def arayuz():
    return FileResponse(KOK / "service/arayuz.html")

@app.get("/dbs")
def dbs():
    return sorted(ORNEKLER)

@app.get("/ornekler")
def ornekler(db_id: str):
    return ORNEKLER.get(db_id, [])

_kur = {"deger": None, "tarih": None, "zaman": 0.0}  # tcmb kuru, bir saatlik önbellek


@app.get("/kur")
def kur():
    """tcmb'nin günlük dolar satış kuru"""
    if time.time() - _kur["zaman"] > 3600:  # bir saatte bir yenile
        try:
            istek = urllib.request.Request("https://www.tcmb.gov.tr/kurlar/today.xml",
                                           headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(istek, timeout=5) as yanit:
                kok = ET.fromstring(yanit.read())
            usd = kok.find("Currency[@CurrencyCode='USD']")
            _kur.update(deger=float(usd.find("ForexSelling").text), tarih=kok.get("Tarih"), zaman=time.time())
        except Exception:
            pass  # tcmb'ye ulaşılamazsa eldeki değer döner, hiç yoksa tl düğmesi pasif kalır
    return {"usd_try": _kur["deger"], "tarih": _kur["tarih"], "kaynak": "TCMB"}