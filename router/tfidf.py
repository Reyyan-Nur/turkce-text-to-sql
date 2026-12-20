import sys
from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline

sys.path.insert(0, str(Path(__file__).resolve().parent))
from degerlendir import hazirla, rapor
from kural import kucuk_harf


def model_kur():
    """TF-IDF (harf parçaları) + Logistic Regression"""
    return make_pipeline(
        TfidfVectorizer(
            analyzer="char_wb", # kelime içindeki harf parçaları
            ngram_range=(2, 5), # 2-5 harflik parçalar
            min_df=2, # sadece 1 soruda geçen parçaları at
            sublinear_tf=True, # çok tekrar eden parçanın etkisini yumuşat
            preprocessor=kucuk_harf, # Türkçeye uygun küçük harf
        ),
        LogisticRegression(class_weight="balanced", max_iter=1000),
    )


if __name__ == "__main__":
    egitim = pd.read_csv("router/veri/egitim.csv")
    ayar = pd.read_csv("router/veri/ayar.csv")
    dev = pd.read_csv("router/veri/dev.csv")
    v = hazirla() if "--dev" in sys.argv else None

    for etiket in ["etiket", "etiket2"]:
        model = model_kur()
        model.fit(egitim["soru"], egitim[etiket])
        p_ayar = model.predict_proba(ayar["soru"])[:, 1]
        print(f"[{etiket}] ROC-AUC (ayar): {roc_auc_score(ayar[etiket], p_ayar):.3f}")

        if v is not None:
            p_dev = model.predict_proba(dev["soru"])[:, 1]
            rapor(f"tfidf_{etiket}", p_dev, v, etiket)