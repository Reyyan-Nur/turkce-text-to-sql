import sys
from pathlib import Path

import pandas as pd
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
from degerlendir import hazirla, rapor

if __name__ == "__main__":
    dev = pd.read_csv("router/veri/dev.csv")
    p = pd.read_csv("results/berturk_dev.csv").set_index("soru_id")["p"]
    p_dev = dev["soru_id"].map(p).values  # colab'daki olasılıkları dev sırasına diz

    calisan = (dev["calisti"] == 1).values
    auc = roc_auc_score(dev.loc[calisan, "etiket"], p_dev[calisan])
    print(f"ROC-AUC (dev, sql'i çalışanlar): {auc:.3f}")
    rapor("berturk_kaskad", p_dev, hazirla(), etiket=None)