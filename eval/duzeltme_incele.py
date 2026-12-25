import os
import random
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dogrulama import dogrula
from ortak import db_uri, log_oku

DB_KOK = "data/TURSpider/database"
kayitlar = log_oku(sys.argv[1] if len(sys.argv) > 1 else "results/qwen_dev_duzeltme.jsonl")

# 1) düzeltilmiş sql'ler doğrulamadan geçiyor mu
sayac = Counter()
for k in kayitlar:
    db_yolu = os.path.join(DB_KOK, k["db_id"], f"{k['db_id']}.sqlite")
    conn = sqlite3.connect(db_uri(db_yolu), uri=True)
    gecti, kontrol, _ = dogrula(conn, k["tahmin_sql"])
    conn.close()
    sayac[kontrol] += 1
print("düzeltilmiş sql'ler:", dict(sayac))

# 2) rastgele 6 örnek: hata mesajı, eski ve yeni sql
random.seed(42)
for k in random.sample(kayitlar, 6):
    print(f"\nsoru: {k['soru']}")
    print(f"hata: {k['hata_mesaji']}")
    print(f"eski: {k['eski_sql']}")
    print(f"yeni: {k['tahmin_sql']}")