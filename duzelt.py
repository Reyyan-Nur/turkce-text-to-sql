"""
qwen'in doğrulamadan geçemeyen sql'lerini hata mesajıyla birlikte qwen'e geri verir

örnek:
  python duzelt.py --log results/qwen_dev_tam.jsonl --db-kok data/TURSpider/database
"""
import argparse
import os
import sqlite3
import sys
from ortak import ad_listesi, db_uri, duzeltme_prompt, log_oku, log_yaz, model_cagir, sema_getir, son_kayitlar
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "eval"))
from dogrulama import dogrula
from ortak import db_uri, duzeltme_prompt, log_oku, log_yaz, model_cagir, sema_getir, son_kayitlar

p = argparse.ArgumentParser()
p.add_argument("--log", required=True)  # asıl koşunun logu
p.add_argument("--db-kok", required=True)
p.add_argument("--model", default="qwen")
a = p.parse_args()

cikti = a.log.replace("_tam.jsonl", "_duzeltme_v2.jsonl")
yapilan = {k["soru_id"] for k in log_oku(cikti) if k["hata"] is None}  # kaldığı yerden devam

sema_onbellek = {}
adet = 0
for k in son_kayitlar(log_oku(a.log)):
    if k["hata"] is not None or k["soru_id"] in yapilan:
        continue
    db = k["db_id"]
    db_yolu = os.path.join(a.db_kok, db, f"{db}.sqlite")
    conn = sqlite3.connect(db_uri(db_yolu), uri=True)
    gecti, kontrol, mesaj = dogrula(conn, k["tahmin_sql"])
    conn.close()
    if gecti:
        continue  # sadece doğrulamadan geçemeyenler düzeltilir

    if db not in sema_onbellek:
        sema_onbellek[db] = (sema_getir(db_yolu), ad_listesi(db_yolu))
    sema, adlar = sema_onbellek[db]
    istem = duzeltme_prompt(k["soru"], sema, k["tahmin_sql"], mesaj or kontrol, adlar)
    sonuc = model_cagir(a.model, k["soru"], sema, istem=istem)
    log_yaz(cikti, {
        "soru_id": k["soru_id"], "model": a.model, "veri": k["veri"], "db_id": db,
        "zorluk": k["zorluk"], "soru": k["soru"], "gold_sql": k["gold_sql"],
        "eski_sql": k["tahmin_sql"], "kontrol": kontrol, "hata_mesaji": mesaj, **sonuc,
    })
    adet += 1
    if adet % 25 == 0:
        print(f"{adet} soru düzeltmeye gönderildi")

print(f"bitti: {adet} soru -> {cikti}")