import os
import sys
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ortak import log_oku


def veri_yukle(log_yolu, detay_yolu):
    """Detay CSV'sine soru metnini ekler, etiketi üretir"""
    sorular = {k["soru_id"]: k["soru"] for k in log_oku(log_yolu) if k["hata"] is None}
    detay = pd.read_csv(detay_yolu)
    detay["soru"] = detay["soru_id"].map(sorular)  # soru_id ile soru metnini eşleştir
    detay["etiket"] = 1 - detay["dogru"]  # Qwen doğru -> 0, yanlış -> 1
    return detay[["soru_id", "soru", "hardness", "etiket"]]


if __name__ == "__main__":
    train = veri_yukle("results/qwen_train_tam.jsonl", "results/qwen_train_detay.csv")
    dev = veri_yukle("results/qwen_dev_tam.jsonl", "results/qwen_dev_detay.csv")

    egitim, ayar = train_test_split(
        train, test_size=0.1, stratify=train["etiket"], random_state=42
    )

    os.makedirs("router/veri", exist_ok=True)
    for ad, tablo in [("egitim", egitim), ("ayar", ayar), ("dev", dev)]:
        tablo.to_csv(f"router/veri/{ad}.csv", index=False)
        print(f"{ad:7s} {len(tablo):5d} satır | etiket=1 oranı %{100*tablo['etiket'].mean():.1f} "
              f"| soru metni eksik: {tablo['soru'].isna().sum()}")