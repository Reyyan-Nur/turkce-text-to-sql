import os
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dogrulama import dogrula
from ortak import db_uri, log_oku, son_kayitlar

DB_KOK = "data/TURSpider/database"


def kontroller(log_yolu):
    """soru_id -> (kontrol adı, hata mesajı, sql)"""
    sonuc = {}
    for k in son_kayitlar(log_oku(log_yolu)):
        db_yolu = os.path.join(DB_KOK, k["db_id"], f"{k['db_id']}.sqlite")
        conn = sqlite3.connect(db_uri(db_yolu), uri=True)
        _, kontrol, mesaj = dogrula(conn, k["tahmin_sql"])
        conn.close()
        sonuc[k["soru_id"]] = (kontrol, mesaj, k["tahmin_sql"])
    return sonuc


v1 = kontroller("results/qwen_dev_pilot50.jsonl")
v2 = kontroller("results/qwenv2_dev_pilot50.jsonl")
print("v1:", dict(Counter(k for k, _, _ in v1.values())))
print("v2:", dict(Counter(k for k, _, _ in v2.values())))

# v2'de hâlâ şema hatası veren ilk 4 örnek
for sid in [s for s in v2 if v2[s][0] == "sema"][:4]:
    print(f"\nhata: {v2[sid][1]}")
    print(f"v1:   {v1[sid][2]}")
    print(f"v2:   {v2[sid][2]}")