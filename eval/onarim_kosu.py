import os
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ad_onarim import adlari_onar
from dogrulama import dogrula
from ortak import db_uri, log_oku, log_yaz, son_kayitlar

DB_KOK = "data/TURSpider/database"
LOG = sys.argv[1] if len(sys.argv) > 1 else "results/qwen_dev_tam.jsonl"  # dosya verilmezse dev
CIKTI = LOG.replace("_tam.jsonl", "_duzeltme_onarim.jsonl")

if os.path.exists(CIKTI):
    os.remove(CIKTI)  # her çalıştırmada baştan yaz, model çağrısı olmadığı için hızlı

adet = gecen = 0
for k in son_kayitlar(log_oku(LOG)):
    db_yolu = os.path.join(DB_KOK, k["db_id"], f"{k['db_id']}.sqlite")
    conn = sqlite3.connect(db_uri(db_yolu), uri=True)
    gecti, _, _ = dogrula(conn, k["tahmin_sql"])
    if gecti:
        conn.close()
        continue  # sadece doğrulamadan geçemeyenler onarılır
    yeni_sql, yeni_gecti = adlari_onar(conn, k["tahmin_sql"])
    conn.close()
    log_yaz(CIKTI, {**k, "eski_sql": k["tahmin_sql"], "tahmin_sql": yeni_sql})
    adet += 1
    gecen += yeni_gecti

print(f"onarılan: {adet} soru, doğrulamadan geçen: {gecen}")