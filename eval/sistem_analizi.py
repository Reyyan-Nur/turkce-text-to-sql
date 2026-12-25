import os
import sqlite3
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dogrulama import dogrula
from fallback_analizi import DB_KOK, hatali_idler, maliyetler
from ortak import db_uri, log_oku, son_kayitlar


def gecen_duzeltmeler(log_yolu):
    """düzeltilmiş sql'i doğrulamadan geçen soruların soru_id kümesi"""
    gecenler = set()
    for k in son_kayitlar(log_oku(log_yolu)):
        if k["hata"] is not None:
            continue
        db_yolu = os.path.join(DB_KOK, k["db_id"], f"{k['db_id']}.sqlite")
        conn = sqlite3.connect(db_uri(db_yolu), uri=True)
        gecti, _, _ = dogrula(conn, k["tahmin_sql"])
        conn.close()
        if gecti:
            gecenler.add(k["soru_id"])
    return gecenler


if __name__ == "__main__":
    ek = sys.argv[1] if len(sys.argv) > 1 else "_v2"  # "_v2" ya da v1 için ""
    qwen = pd.read_csv("results/qwen_dev_detay.csv").set_index("soru_id")["dogru"]
    gpt = pd.read_csv("results/gpt4om_dev_detay.csv").set_index("soru_id")["dogru"]
    duz = pd.read_csv(f"results/qwen_dev_duzeltme{ek}_detay.csv").set_index("soru_id")["dogru"]
    hatali = hatali_idler("results/qwen_dev_tam.jsonl", DB_KOK)
    gecen = gecen_duzeltmeler(f"results/qwen_dev_duzeltme{ek}.jsonl")
    gpt_maliyet = maliyetler("results/gpt4om_dev_tam.jsonl")

    dogru = 0
    maliyet = 0.0
    gpt_sayisi = 0
    for sid in qwen.index:
        if sid not in hatali:  # qwen'in ilk sql'i geçti
            dogru += qwen[sid]
        elif sid in gecen:  # düzeltme geçti, qwen'de kaldı
            dogru += duz[sid]
        else:  # düzeltme de geçmedi, gpt'ye
            dogru += gpt[sid]
            maliyet += gpt_maliyet[sid]
            gpt_sayisi += 1

    n = len(qwen)
    kalan_dogru = sum(duz[s] for s in gecen)
    print(f"düzeltme geçti: {len(gecen)} soru ({kalan_dogru} doğru, {len(gecen) - kalan_dogru} yanlış)")
    print(f"Fallback + düzeltme EX:  %{100*dogru/n:.1f}")
    print(f"GPT'ye giden:            {gpt_sayisi} soru (%{100*gpt_sayisi/n:.1f})")
    print(f"Maliyet / 1000 soru:     {1000*maliyet/n:.4f} $")