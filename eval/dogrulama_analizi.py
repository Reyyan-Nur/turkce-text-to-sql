import os
import sqlite3
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dogrulama import dogrula
from ortak import db_uri, log_oku, son_kayitlar

DB_KOK = "data/TURSpider/database"


def analiz(log_yolu, detay_yolu):
    """her sql'i doğrulayıcıdan geçirir, hangi kontrolde kaç tanesinin kaldığını sayar"""
    dogru = pd.read_csv(detay_yolu).set_index("soru_id")["dogru"]
    sayac = Counter()
    yanlis_alarm = 0
    for k in son_kayitlar(log_oku(log_yolu)):
        db_yolu = os.path.join(DB_KOK, k["db_id"], f"{k['db_id']}.sqlite")
        conn = sqlite3.connect(db_uri(db_yolu), uri=True)
        gecti, kontrol, _ = dogrula(conn, k["tahmin_sql"])
        conn.close()
        sayac[kontrol] += 1
        if not gecti and dogru[k["soru_id"]] == 1:
            yanlis_alarm += 1  # aslında doğru olan sql'i reddettik

    n = sum(sayac.values())
    for kontrol, adet in sayac.most_common():
        print(f"  {kontrol:13s} {adet:5d} (%{100*adet/n:.1f})")
    print(f"  yanlış alarm: {yanlis_alarm}")


if __name__ == "__main__":
    print("Qwen:")
    analiz("results/qwen_dev_tam.jsonl", "results/qwen_dev_detay.csv")
    print("GPT-4o-mini:")
    analiz("results/gpt4om_dev_tam.jsonl", "results/gpt4om_dev_detay.csv")