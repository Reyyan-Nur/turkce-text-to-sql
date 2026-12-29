"""
önerilen (onarımsız) tasarımda router'ın katkısını ölçer, model çağrısı yapmaz
  1) aynı sayıda soruyu rastgele gönderen router ile karşılaştırma (5000 tekrar)
  2) sadece gpt-4o-mini ile soru bazında karşılaştırma (mcnemar)
  3) üç router'ın aynı maliyette karşılaştırılması

örnek:
  python eval/router_analiz.py
"""
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from scipy.stats import binomtest
from sklearn.metrics import roc_auc_score

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "router"))
from kural import kural_puani
from sistem import sistem

ESIK = 0.37  # train'de seçilen eşik
TEKRAR = 5000


def cevaplar(t, p, esik):
    """her soru için sistemin cevabı doğru mu, soru gpt'ye gitti mi"""
    gpt = ~t["gecerli"] | (p >= esik)
    return t["gpt_dogru"].where(gpt, t["son_dogru"]).values, gpt.values


def mcnemar(a, b):
    """yalnız a'nın ve yalnız b'nin doğru bildiği soru sayısı, p değeri"""
    sadece_a = int(((a == 1) & (b == 0)).sum())
    sadece_b = int(((a == 0) & (b == 1)).sum())
    if sadece_a + sadece_b == 0:
        return 0, 0, 1.0
    return sadece_a, sadece_b, binomtest(min(sadece_a, sadece_b), sadece_a + sadece_b).pvalue


if __name__ == "__main__":
    dev = pd.read_csv("results/sistem_dev.csv")
    dev = dev.assign(gecerli=dev["qwen_gecti"], son_dogru=dev["qwen_dogru"])  # onarımsız tasarım
    gecerli = dev["gecerli"].values
    model = joblib.load("router/model_tfidf_onarimsiz.joblib")

    # geçersiz sorular zaten gpt'ye gider, onların olasılığı sonucu etkilemez
    p_tfidf = model.predict_proba(dev["soru"] + " [sql] " + dev["son_sql"].fillna(""))[:, 1]
    p_bert = dev["soru_id"].map(pd.read_csv("results/berturk_dev.csv").set_index("soru_id")["p"]).values
    p_kural = dev["soru"].apply(kural_puani).values

    oneri = sistem(dev, p_tfidf, ESIK)
    dogru, gpt = cevaplar(dev, p_tfidf, ESIK)
    print(f"önerilen: EX %{oneri['ex']:.2f} | {oneri['maliyet_1000']:.4f} $ | gpt %{oneri['gpt_orani']:.1f}")

    # 1) rastgele: router'ın gönderdiği kadar geçerli soru rastgele seçilir
    adet = int((gpt & gecerli).sum())
    adaylar = np.flatnonzero(gecerli)
    rng = np.random.default_rng(42)
    ex, maliyet = [], []
    for _ in range(TEKRAR):
        secilen = ~gecerli
        secilen[rng.choice(adaylar, adet, replace=False)] = True
        ex.append(100 * np.where(secilen, dev["gpt_dogru"], dev["son_dogru"]).mean())
        maliyet.append(1000 * np.where(secilen, dev["gpt_maliyet"], 0).mean())
    ex = np.array(ex)
    alt, ust = np.percentile(ex, [2.5, 97.5])
    oran = (ex >= oneri["ex"] - 1e-9).mean()
    print(f"rastgele ({adet} soru, {TEKRAR} tekrar): ort EX %{ex.mean():.2f} "
          f"[%{alt:.2f} - %{ust:.2f}] | {np.mean(maliyet):.4f} $ | önerilene ulaşan tekrar %{100 * oran:.1f}")

    # 2) sadece gpt ile fark tesadüf olabilir mi
    a, b, p = mcnemar(dev["gpt_dogru"].values, dogru)
    print(f"sadece gpt doğru: {a} soru, sadece önerilen doğru: {b} soru, p = {p:.2f}")

    # 3) aynı tasarım ve aynı maliyette üç router
    for ad, olasilik in [("tf-idf", p_tfidf), ("berturk", p_bert), ("kural", p_kural)]:
        auc = roc_auc_score(1 - dev.loc[gecerli, "son_dogru"], olasilik[gecerli])
        egri = [sistem(dev, olasilik, e) for e in np.arange(0, 1.0005, 0.001)]
        s = min(egri, key=lambda x: abs(x["maliyet_1000"] - oneri["maliyet_1000"]))
        if ad == "tf-idf":
            s = oneri
        a, b, p = mcnemar(dogru, cevaplar(dev, olasilik, s["esik"])[0])
        print(f"{ad:8s} AUC {auc:.3f} | EX %{s['ex']:.2f} | {s['maliyet_1000']:.4f} $ | "
              f"gpt %{s['gpt_orani']:.1f} | tf-idf'e karşı {a}-{b}, p = {p:.2f}")
