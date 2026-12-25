import sys
from pathlib import Path
import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline

sys.path.insert(0, str(Path(__file__).resolve().parent))
from degerlendir import hazirla, rapor
from kural import kucuk_harf

ETIKET = "etiket"  # hangi etiketle eğitileceği

def model_kur():
    """tf-idf (harf parçaları) + logistic regression"""
    return make_pipeline(
        TfidfVectorizer(
            analyzer="char_wb",  # kelime içindeki harf parçaları
            ngram_range=(2, 5),  # 2-5 harflik parçalar
            min_df=2,  # sadece 1 soruda geçen parçaları at
            sublinear_tf=True,  # çok tekrar eden parçanın etkisini yumuşat
            preprocessor=kucuk_harf,  # türkçeye uygun küçük harf
        ),
        LogisticRegression(class_weight="balanced", max_iter=1000),
    )


def girdi(tablo):
    """router girdisi: soru + qwen'in sql'i"""
    return tablo["soru"] + " [sql] " + tablo["tahmin_sql"].fillna("")


if __name__ == "__main__":
    # kaskad: router sadece qwen'in sql'i çalışan sorularda karar verir
    train = pd.concat([pd.read_csv("router/veri/egitim.csv"),
                       pd.read_csv("router/veri/ayar.csv")])
    train = train.query("calisti == 1")
    dev = pd.read_csv("router/veri/dev.csv")

    model = model_kur()
    model.fit(girdi(train), train[ETIKET])

    joblib.dump(model, "router/model_tfidf.joblib")  # servis bu dosyayı yükler

    p_dev = model.predict_proba(girdi(dev))[:, 1]
    calisan = (dev["calisti"] == 1).values
    auc = roc_auc_score(dev.loc[calisan, ETIKET], p_dev[calisan])
    print(f"ROC-AUC (dev, sql'i çalışanlar): {auc:.3f}")
    rapor(f"tfidf_kaskad_{ETIKET}", p_dev, hazirla(), etiket=None)