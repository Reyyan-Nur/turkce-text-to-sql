import csv
import json
import shutil
import sqlite3
from pathlib import Path

KOK = Path("data/TUR2SQL")
VERI = KOK / "data"
DB_ID = "tur2sql"
AGG = ["", "MAX", "MIN", "COUNT", "SUM", "AVG"]
OPS = ["=", ">", "<"]


def tablo_eslestir(con):
    with open(VERI / "data.tables.jsonl", encoding="utf-8") as f:
        meta = [json.loads(s) for s in f]
    adlar = [r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY rowid")]

    if len(meta) != len(adlar):
        raise SystemExit(f"Sayı tutmuyor: meta {len(meta)}, db {len(adlar)}")

    eslesme = {}
    for m, ad in zip(meta, adlar):
        sutunlar = [r[1] for r in con.execute(f'PRAGMA table_info("{ad}")')]
        if sutunlar != m["header"]:
            raise SystemExit(f"Sütunlar tutmuyor: {m['id']} {m['header']} <-> {ad} {sutunlar}")
        eslesme[m["id"]] = (ad, m["header"])
    return eslesme


def altin_sql(s, tablo, header):
    sql = s["sql"]
    sutun = f'"{header[sql["sel"]]}"'
    if sql["agg"]:
        sutun = f'{AGG[sql["agg"]]}({sutun})'
    sorgu = f'SELECT {sutun} FROM "{tablo}"'

    kosullar = []
    for c, op, deger in sql["conds"]:
        deger = str(deger).replace("'", "''")
        kosullar.append(f"\"{header[c]}\" {OPS[op]} '{deger}'")
    if kosullar:
        sorgu += " WHERE " + " AND ".join(kosullar)
    return sorgu


def main():
    con = sqlite3.connect(VERI / "data.db")
    eslesme = tablo_eslestir(con)

    print("Göz kontrolü (soru metinleriyle karşılaştır):")
    for tid in ["100011", "100027", "100032", "100037", "100038"]:
        print(" ", tid, "->", eslesme[tid][0])

    with open(VERI / "test.jsonl", encoding="utf-8") as f:
        satirlar = [json.loads(s) for s in f]

    hata, bos, cikti = 0, 0, []
    for s in satirlar:
        tablo, header = eslesme[s["table_id"]]
        sorgu = altin_sql(s, tablo, header)
        try:
            if not con.execute(sorgu).fetchall():
                bos += 1
        except sqlite3.Error as e:
            hata += 1
            print("HATA:", sorgu, "->", e)
        cikti.append({"db_id": DB_ID, "question": s["question"],
                      "hardness": "tur2sql", "query": sorgu, "tablo": tablo})
    con.close()

    print(f"Soru: {len(cikti)}  hata: {hata}  boş sonuç: {bos}")

    hedef_db = KOK / "database" / DB_ID / f"{DB_ID}.sqlite"
    hedef_db.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(VERI / "data.db", hedef_db)

    with open(KOK / "test.csv", "w", newline="", encoding="utf-8") as f:
        yazici = csv.DictWriter(f, fieldnames=["db_id", "question", "hardness", "query", "tablo"])
        yazici.writeheader()
        yazici.writerows(cikti)
    print("Yazıldı:", KOK / "test.csv", "ve", hedef_db)


if __name__ == "__main__":
    main()