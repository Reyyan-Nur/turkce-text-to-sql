import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ortak import ad_listesi, log_oku

# lise öğrencisi ve 1930 sorularının veritabanlarındaki gerçek adlar
for k in log_oku("results/qwen_dev_duzeltme_v2.jsonl"):
    if "lise" in k["soru"].lower() or "1930" in k["soru"]:
        print(f"[{k['db_id']}] {k['soru']}")
        print(ad_listesi(f"data/TURSpider/database/{k['db_id']}/{k['db_id']}.sqlite"))
        print()