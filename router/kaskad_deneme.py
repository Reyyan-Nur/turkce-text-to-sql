import sys
from pathlib import Path

import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold, cross_val_predict

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tfidf import model_kur


def girdiler(tablo):
    """aynı sorular için üç farklı girdi metni"""
    soru = tablo["soru"]
    sql = tablo["tahmin_sql"].fillna("")
    bos = tablo["satir_sayisi"].map(lambda n: " boşsonuç" if n == 0 else "")
    return {
        "sadece soru": soru,
        "soru + sql": soru + " [sql] " + sql,
        "soru + sql + boş": soru + " [sql] " + sql + bos,
    }


if __name__ == "__main__":
    # egitim + ayar = train'in tamamı, sadece sql'i çalışanlar
    train = pd.concat([pd.read_csv("router/veri/egitim.csv"),
                       pd.read_csv("router/veri/ayar.csv")])
    train = train.query("calisti == 1").reset_index(drop=True)
    print(f"{len(train)} soru, {train['db_id'].nunique()} db")

    bos_mu = (train["satir_sayisi"] == 0).astype(int)
    print(f"{'sadece boş sonuç':18s} ROC-AUC: {roc_auc_score(train['etiket'], bos_mu):.3f}")

    # her soru, kendi veritabanını hiç görmemiş bir modelle tahmin edilir
    cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)
    for ad, girdi in girdiler(train).items():
        p = cross_val_predict(model_kur(), girdi, train["etiket"], groups=train["db_id"],
                              cv=cv, method="predict_proba")[:, 1]
        print(f"{ad:18s} ROC-AUC: {roc_auc_score(train['etiket'], p):.3f}")