import sys
import os
import sqlite3
import pandas as pd
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from run_sql import run_sql
from ortak import db_uri, log_oku

DB_KOK = "data/TURSpider/database"


def hatali_idler(log_yolu, db_kok):
    """SQL'i hiç çalışmayan soruların soru_id kümesi."""
    hatalilar = set()
    sayilan = set()
    for kayit in log_oku(log_yolu):
        if kayit["hata"] is not None or kayit["soru_id"] in sayilan:
            continue
        sayilan.add(kayit["soru_id"])
        db_yolu = os.path.join(db_kok, kayit["db_id"], f"{kayit['db_id']}.sqlite")
        conn = sqlite3.connect(db_uri(db_yolu), uri=True)
        sonuc = run_sql(conn, kayit["tahmin_sql"])
        conn.close()
        if not sonuc["ok"]:
            hatalilar.add(kayit["soru_id"])
    return hatalilar


def maliyetler(log_yolu):
    """soru_id - o sorunun maliyeti (USD)."""
    return {k["soru_id"]: k["maliyet_usd"] for k in log_oku(log_yolu) if k["hata"] is None}


if __name__ == "__main__":
    qwen = pd.read_csv("results/qwen_dev_detay.csv").set_index("soru_id")["dogru"]
    gpt = pd.read_csv("results/gpt4om_dev_detay.csv").set_index("soru_id")["dogru"]
    hatali = hatali_idler("results/qwen_dev_tam.jsonl", DB_KOK)
    gpt_maliyet = maliyetler("results/gpt4om_dev_tam.jsonl")

    dogru = 0
    toplam_maliyet = 0.0
    for sid in qwen.index:
        if sid in hatali:
            dogru += gpt[sid]
            toplam_maliyet += gpt_maliyet[sid]
        else:
            dogru += qwen[sid]

    n = len(qwen)
    print(f"Fallback EX:          %{100*dogru/n:.1f}")
    print(f"GPT'ye giden:         {len(hatali)} soru (%{100*len(hatali)/n:.1f})")
    print(f"Maliyet / 1000 soru:  {1000*toplam_maliyet/n:.4f} $")
    print(f"Sadece GPT maliyeti:  {1000*sum(gpt_maliyet.values())/n:.4f} $")