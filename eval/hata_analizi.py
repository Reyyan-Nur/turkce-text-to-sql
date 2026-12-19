import sys
import pandas as pd
import os
import sqlite3
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from run_sql import run_sql
from ortak import db_uri, log_oku


def hata_say(log_yolu, detay_yolu, db_kok):
    loglar = log_oku(log_yolu)
    detay = pd.read_csv(detay_yolu)
    yanlislar = set(detay[detay["dogru"] == 0]["soru_id"])

    sql_hatasi = 0
    yanlis_sonuc = 0
    sayilan = set() # aynı soruyu iki kez saymamak için
    for kayit in loglar:
        if kayit["hata"] is not None: # model çağrısı başarısız olmuş kayıt, atla
            continue
        sid = kayit["soru_id"]
        if sid not in yanlislar or sid in sayilan:
            continue
        sayilan.add(sid)

        db_yolu = os.path.join(db_kok, kayit["db_id"], f"{kayit['db_id']}.sqlite")
        conn = sqlite3.connect(db_uri(db_yolu), uri=True)   # uri=True: salt-okunur adresi tanısr
        sonuc = run_sql(conn, kayit["tahmin_sql"])
        conn.close()
        if not sonuc["ok"]: # SQL hiç çalışmadı
            sql_hatasi += 1
        else: # çalıştı ama sonuç yanlış
            yanlis_sonuc += 1

    toplam = len(detay)
    print(f"Yanlış soru:  {len(yanlislar)}")
    print(f"SQL hatası:   {sql_hatasi} (%{100*sql_hatasi/toplam:.1f})")
    print(f"Yanlış sonuç: {yanlis_sonuc} (%{100*yanlis_sonuc/toplam:.1f})")

print("- Qwen -")
hata_say("results/qwen_dev_tam.jsonl", "results/qwen_dev_detay.csv", "data/TURSpider/database")

print("- GPT-4o-mini -")
hata_say("results/gpt4om_dev_tam.jsonl", "results/gpt4om_dev_detay.csv", "data/TURSpider/database")