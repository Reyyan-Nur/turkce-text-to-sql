# normal ve ascii koşularında qwen'in sql'lerini doğrulayıcıdan geçirip hata türlerini sayar
import json
import sqlite3
from collections import Counter

from dogrulama import dogrula


def say(log):
    sayac = Counter()
    for satir in open(log, encoding="utf-8"):
        k = json.loads(satir)
        yol = f"data/TURSpider/database/{k['db_id']}/{k['db_id']}.sqlite"
        conn = sqlite3.connect(f"file:{yol}?mode=ro", uri=True)  # salt okunur
        _, kontrol, _ = dogrula(conn, k["tahmin_sql"] or "")
        conn.close()
        sayac[kontrol] += 1
    return sayac


for ad, log in [("normal", "results/qwen_dev_tam.jsonl"), ("ascii ", "results/qwen_dev_ascii_tam.jsonl")]:
    print(ad, dict(say(log)))