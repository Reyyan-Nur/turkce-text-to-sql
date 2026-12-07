"""
uvicorn service.main:app --reload
http://127.0.0.1:8000/docs
"""
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from ortak import model_cagir, sema_getir, log_yaz, db_uri
from eval.run_sql import run_sql

DB_KOK = Path("data/TURSpider/database")
MODEL_ADI = {"kucuk": "qwen", "buyuk": "gpt4om"}
LOG_DOSYASI = Path("results/servis_log.jsonl")   # deney loglarından ayrı

app = FastAPI(title="Maliyet Duyarlı Türkçe Text-to-SQL")


class SorguCevabi(BaseModel):
    secim: str            # router kararı: kucuk / buyuk
    model: str            # gerçekten çağrılan model
    sql: str
    gecerli: bool         # validate() sonucu
    ok: bool              # SQL hatasız çalıştı mı
    rows: list | None = None
    hata: str | None = None
    model_sure_sn: float  # sadece model çağrısı
    toplam_sure_sn: float # isteğin baştan sona süresi
    maliyet_usd: float

class SorguIstegi(BaseModel):
    soru: str
    db_id: str

    model_config = {"json_schema_extra": {"examples": [
        {"soru": "Kaç tane eyalet var?", "db_id": "seçmen_1"}
    ]}}

def route(soru: str) -> str:
    """buraya router gelecek"""
    return "kucuk"


def validate(sql: str) -> bool:
    """SQL kontrolü buraya gelecek"""
    return True


@app.post("/query", response_model=SorguCevabi)
def query(istek: SorguIstegi):
    t0 = time.perf_counter()
    db_yolu = DB_KOK / istek.db_id / f"{istek.db_id}.sqlite"

    # db_id yanlışsa 404, sunucu çökmesin)
    try:
        sema = sema_getir(db_yolu)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"db_id bulunamadı: {istek.db_id}")

    # model seçimi
    secim = route(istek.soru)
    model = MODEL_ADI[secim]

    # SQL üret
    cevap = model_cagir(model, istek.soru, sema)
    sql = cevap["tahmin_sql"]

    # kontrol geçerse salt okunur bağlantıyla çalıştır
    if cevap["hata"]:  # model çağrısı başarısız?
        gecerli = False
        sonuc = {"ok": False, "rows": None, "error": cevap["hata"]}
    else:
        gecerli = validate(sql)
        if gecerli:
            conn = sqlite3.connect(db_uri(db_yolu), uri=True)
            try:
                sonuc = run_sql(conn, sql)
            finally:
                conn.close()
        else:
            sonuc = {"ok": False, "rows": None, "error": "validate: SQL reddedildi"}

    toplam = round(time.perf_counter() - t0, 3)


    log_yaz(LOG_DOSYASI, {
        "zaman": datetime.now().isoformat(timespec="seconds"),
        "soru": istek.soru, "db_id": istek.db_id,
        "secim": secim, "model": model, "tahmin_sql": sql,
        "gecerli": gecerli, "ok": sonuc["ok"], "hata": sonuc["error"],
        "girdi_token": cevap["girdi_token"], "cikti_token": cevap["cikti_token"],
        "model_sure_sn": cevap["sure_sn"], "toplam_sure_sn": toplam,
        "maliyet_usd": cevap["maliyet_usd"],
    })

    return SorguCevabi(
        secim=secim, model=model, sql=sql, gecerli=gecerli,
        ok=sonuc["ok"], rows=sonuc["rows"], hata=sonuc["error"],
        model_sure_sn=cevap["sure_sn"], toplam_sure_sn=toplam,
        maliyet_usd=cevap["maliyet_usd"],
    )