import os
import sys
from pathlib import Path

import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "eval"))
from ortak import log_oku
from fallback_analizi import hatali_idler, DB_KOK


def veri_yukle(log_yolu, detay_yolu):
    """detay CSV'sine soru metnini ekler, iki etiketi üretir"""
    sorular = {k["soru_id"]: k["soru"] for k in log_oku(log_yolu) if k["hata"] is None}
    dbler = {k["soru_id"]: k["db_id"] for k in log_oku(log_yolu) if k["hata"] is None}
    hatali = hatali_idler(log_yolu, DB_KOK) # qwen'in SQL'i çalışmayan sorular
    detay = pd.read_csv(detay_yolu)
    detay["soru"] = detay["soru_id"].map(sorular)
    detay["db_id"] = detay["soru_id"].map(dbler)
    detay["etiket"] = 1 - detay["dogru"] # 1 = qwen yanlış
    detay["etiket2"] = ((detay["etiket"] == 1) # 1 = qwen yanlış ve SQL'i çalıştı
                        & (~detay["soru_id"].isin(hatali))).astype(int)
    return detay[["soru_id", "db_id", "soru", "hardness", "etiket", "etiket2"]]

if __name__ == "__main__":
    train = veri_yukle("results/qwen_train_tam.jsonl", "results/qwen_train_detay.csv")
    dev = veri_yukle("results/qwen_dev_tam.jsonl", "results/qwen_dev_detay.csv")

    # aynı veritabanı hem egitimde hem ayarda olmasın, etiket oranı da korunsun
    bolucu = StratifiedGroupKFold(n_splits=10, shuffle=True, random_state=42)
    egitim_idx, ayar_idx = next(bolucu.split(train, train["etiket"], groups=train["db_id"]))
    egitim, ayar = train.iloc[egitim_idx], train.iloc[ayar_idx]
    ortak = set(egitim["db_id"]) & set(ayar["db_id"])
    print(f"egitim {egitim['db_id'].nunique()} db, ayar {ayar['db_id'].nunique()} db, ortak db: {len(ortak)}")

    os.makedirs("router/veri", exist_ok=True)
    for ad, tablo in [("egitim", egitim), ("ayar", ayar), ("dev", dev)]:
        tablo.to_csv(f"router/veri/{ad}.csv", index=False)
        print(f"{ad:7s} {len(tablo):5d} satır | etiket=1 %{100*tablo['etiket'].mean():.1f} "
              f"| etiket2=1 %{100*tablo['etiket2'].mean():.1f} "
              f"| soru eksik: {tablo['soru'].isna().sum()}")