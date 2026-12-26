"""
sadece fonk ve ayar tanımlar.
Pilot, tam koşu ve ileride FastAPI servisi bu dosyayı import eder.
Böylece prompt, SQL ayıklama ve loglama her yerde AYNI olur
(değişirse tek yerden değişir, sonuçlar karşılaştırılabilir kalır).
"""
import json
import os
import re
import sqlite3
import time
from pathlib import Path

from openai import OpenAI


# 1) MODELLER
# Ollama, OpenAI ile aynı API biçimini sunuyor (localhost:11434/v1).
# Bu yüzden hem yerel hem bulut modeli TEK bir istemciyle çağırıyoruz.
MODELLER = {
    "qwen":   {"ad": "qwen2.5-coder:1.5b", "yer": "yerel", "giris_fiyat": 0.0,  "cikis_fiyat": 0.0}, #anahtar
    "qwenv2": {"ad": "qwen2.5-coder:1.5b", "yer": "yerel", "giris_fiyat": 0.0, "cikis_fiyat": 0.0, "prompt": "v2"},
    "qwen3b": {"ad": "qwen2.5-coder:3b", "yer": "yerel", "giris_fiyat": 0.0, "cikis_fiyat": 0.0},
    "llama":  {"ad": "llama3.2:3b",        "yer": "yerel", "giris_fiyat": 0.0,  "cikis_fiyat": 0.0}, #ad
    "gpt4om": {"ad": "gpt-4o-mini",        "yer": "bulut", "giris_fiyat": 0.15, "cikis_fiyat": 0.60}, #yer
}

_yerel = OpenAI(base_url=os.environ.get("OLLAMA_URL", "http://localhost:11434/v1"), api_key="ollama", timeout=60, max_retries=0)  # docker'da adres değişir
_bulut = OpenAI(api_key=os.environ["OPENAI_API_KEY"], timeout=30)

def _istemci(model_kisa):
    global _bulut
    if MODELLER[model_kisa]["yer"] == "yerel":
        return _yerel
    if _bulut is None:
        _bulut = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    return _bulut


#Windows yolu (boşluk, #, ?) URI'yi bozmasın diye as_uri() kullanılıyor
def db_uri(db_yolu):
    return Path(db_yolu).resolve().as_uri() + "?mode=ro"


# 2) ŞEMA: veritabanındaki CREATE TABLE ifadelerini olduğu gibi al
#    tablo verilirse sadece o tablonun şeması (TUR2SQL: her soru tek tabloya ait)
def sema_getir(db_yolu, tablo=None):
    if not os.path.exists(db_yolu):
        raise FileNotFoundError(f"Veritabanı bulunamadı: {db_yolu}")
    sorgu = ("SELECT sql FROM sqlite_master "
             "WHERE type='table' AND sql IS NOT NULL "
             "AND name NOT LIKE 'sqlite_%'")
    parametre = ()
    if tablo:
        sorgu += " AND name = ?"
        parametre = (tablo,)
    con = sqlite3.connect(db_uri(db_yolu), uri=True)
    try:
        satirlar = con.execute(sorgu, parametre).fetchall()
    finally:
        con.close()
    if not satirlar:
        raise ValueError(f"Şema boş (tablo={tablo}): {db_yolu}")
    return "\n\n".join(s[0].strip() + ";" for s in satirlar)

def ad_listesi(db_yolu):
    """her tablonun adı ve sütunları, tek satırda: tablo(sütun1, sütun2, ...)"""
    con = sqlite3.connect(db_uri(db_yolu), uri=True)
    try:
        tablolar = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        satirlar = []
        for t in tablolar:
            sutunlar = [r[1] for r in con.execute(f'PRAGMA table_info("{t}")')]  # r[1] = sütun adı
            satirlar.append(f"{t}({', '.join(sutunlar)})")
    finally:
        con.close()
    return "\n".join(satirlar)

# 3) PROMPT: zero-shot, tüm modellere aynı metin
SISTEM = "You are an expert SQLite assistant. Return only one SQL query, no explanation."

def prompt_olustur(soru, sema, surum="v1"):
    if surum == "v2":
        ek = ("Use table and column names exactly as written in the schema, including Turkish "
              "characters (ç, ğ, ı, İ, ö, ş, ü). Never replace them with ASCII letters.\n")
    else:
        ek = ""
    return (
        f"Database schema:\n{sema}\n\n"
        f"Question (in Turkish): {soru}\n\n"
        f"{ek}"
        "Write a single SQLite query that answers the question. Return only the SQL."
    )

def duzeltme_prompt(soru, sema, sql, hata, adlar):
    """hatalı sql'i, hata mesajını ve geçerli adları vererek düzeltme ister"""
    return (
        prompt_olustur(soru, sema)
        + f"\n\nA previous attempt was:\n{sql}\n\n"
        f"It failed with this error: {hata}\n\n"
        "IMPORTANT: Table and column names are in English. Use them exactly as written "
        "in the schema. Never translate them into Turkish.\n"
        f"Valid tables and columns:\n{adlar}\n\n"
        "Fix the query. Return only the corrected SQL."
    )

# 4) SQL AYIKLAMA: modelin cevabından sadece sorguyu çek
def sql_ayikla(metin):
    if not metin:
        return ""
    blok = re.search(r"```[a-zA-Z]*\s*(.*?)```", metin, re.S)
    if blok:
        metin = blok.group(1)
    else:
        metin = re.sub(r"```[a-zA-Z]*", "", metin)  
    bas = (re.search(r"^\s*(SELECT\b|WITH\s+\w+\s+AS\b)", metin, re.I | re.M)
       or re.search(r"\bSELECT\b", metin, re.I))
    if bas:
        metin = metin[bas.start():]
    return metin.split(";")[0].strip()  # ilk ifadeyi al (birden fazla sorgu yazarsa)


# 5) MODEL ÇAĞIRMA: tek soru -> tahmin + token + süre + maliyet
def model_cagir(model_kisa, soru, sema, istem=None):
    m = MODELLER[model_kisa]
    baslangic = time.perf_counter()
    try:
        cevap = _istemci(model_kisa).chat.completions.create(
            model=m["ad"],
            messages=[
                {"role": "system", "content": SISTEM},
                {"role": "user", "content": istem or prompt_olustur(soru, sema, m.get("prompt", "v1"))},
            ],
            temperature=0,   # aynı soruya hep aynı cevap -> tekrarlanabilir deney
            max_tokens=300,  # SQL için yeterli, model saçmalarsa da sınırlı
        )
        sure = time.perf_counter() - baslangic
        ham = cevap.choices[0].message.content or ""
        u = cevap.usage  
        giris = u.prompt_tokens if u else 0
        cikis = u.completion_tokens if u else 0
        return {
            "ham_cikti": ham,
            "tahmin_sql": sql_ayikla(ham),
            "girdi_token": giris,
            "cikti_token": cikis,
            "sure_sn": round(sure, 3),
            "maliyet_usd": (giris * m["giris_fiyat"] + cikis * m["cikis_fiyat"]) / 1_000_000,
            "hata": None,
        }
    except Exception as e:  # ağ hatası, Ollama kapalı vs. -> koşu durmasın, logda görünsün
        return {
            "ham_cikti": "", "tahmin_sql": "", "girdi_token": 0, "cikti_token": 0,
            "sure_sn": round(time.perf_counter() - baslangic, 3), "maliyet_usd": 0.0,
            "hata": f"{type(e).__name__}: {e}",
        }


# 6) LOGLAMA: JSONL = her satır bir JSON (yarıda kesilse bile önceki satırlar sağlam)
def log_yaz(dosya_yolu, kayit):
    with open(dosya_yolu, "a", encoding="utf-8") as f:
        f.write(json.dumps(kayit, ensure_ascii=False) + "\n")


def log_oku(dosya_yolu):
    if not os.path.exists(dosya_yolu):
        return []
    kayitlar = []
    with open(dosya_yolu, encoding="utf-8") as f:
        for satir in f:
            if not satir.strip():
                continue
            try:
                kayitlar.append(json.loads(satir))
            except json.JSONDecodeError: 
                pass
    return kayitlar


#tekrar çalıştırınca aynı soru logda birden fazla olabilir, soru başına tek kayıt
def son_kayitlar(kayitlar):
    """Her soru_id için hatasız kayıt varsa onu, yoksa sonuncuyu tutar."""
    secilen = {}
    for k in kayitlar:
        onceki = secilen.get(k["soru_id"])
        if onceki is None or k["hata"] is None or onceki["hata"] is not None:
            secilen[k["soru_id"]] = k
    return list(secilen.values())