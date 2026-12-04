import json
import sqlite3
from collections import Counter
from pathlib import Path

KOK = Path("data/TUR2SQL/data")

with open(KOK / "test.jsonl", encoding="utf-8") as f:
    satirlar = [json.loads(s) for s in f]

print("Soru sayısı   :", len(satirlar))
print("agg dağılımı  :", Counter(s["sql"]["agg"] for s in satirlar))
print("op dağılımı   :", Counter(k[1] for s in satirlar for k in s["sql"]["conds"]))
print("koşul sayısı  :", Counter(len(s["sql"]["conds"]) for s in satirlar))
print("phase         :", Counter(s["phase"] for s in satirlar))

con = sqlite3.connect(KOK / "data.db")
tablolar = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
print("DB tablo sayısı:", len(tablolar))

print("\nDB'deki ilk 5 tablo:", sorted(tablolar)[:5])

ilk = sorted(tablolar)[0]
print("\nŞeması:")
print(con.execute("SELECT sql FROM sqlite_master WHERE name=?", (ilk,)).fetchone()[0])
print(con.execute(f'SELECT * FROM "{ilk}" LIMIT 3').fetchall())

with open(KOK / "data.tables.jsonl", encoding="utf-8") as f:
    meta = [json.loads(s) for s in f]
print("\ntables.jsonl ilk 3 kayıt:")
for m in meta[:3]:
    print(m["id"], m["name"], m["header"])