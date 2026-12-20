import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "eval"))
from fallback_analizi import hatali_idler, maliyetler, DB_KOK


def hazirla():
    """Değerlendirme için gereken her şeyi bir kez yükler"""
    dev = pd.read_csv("router/veri/dev.csv")
    return {
        "soru_id": dev["soru_id"].tolist(),
        "etiket": dev["etiket"].values,
        "etiket2": dev["etiket2"].values,
        "qwen": pd.read_csv("results/qwen_dev_detay.csv").set_index("soru_id")["dogru"],
        "gpt": pd.read_csv("results/gpt4om_dev_detay.csv").set_index("soru_id")["dogru"],
        "hatali": hatali_idler("results/qwen_dev_tam.jsonl", DB_KOK),
        "gpt_maliyet": maliyetler("results/gpt4om_dev_tam.jsonl"),
    }


def sistem_degerlendir(olasiliklar, esik, v):
    """Router + fallback sisteminin tek bir eşikteki EX'i, GPT oranı ve maliyeti"""
    dogru = 0
    maliyet = 0.0
    gpt_sayisi = 0
    for sid, p in zip(v["soru_id"], olasiliklar):
        if p >= esik or sid in v["hatali"]: # router GPT dedi YA DA Qwen'in SQL'i çalışmadı
            dogru += v["gpt"][sid]
            maliyet += v["gpt_maliyet"][sid]
            gpt_sayisi += 1
        else: # Qwen'de kaldı
            dogru += v["qwen"][sid]
    n = len(v["soru_id"])
    return {"esik": esik, "ex": 100 * dogru / n,
            "gpt_orani": 100 * gpt_sayisi / n, "maliyet_1000": 1000 * maliyet / n}


def esik_egrisi(olasiliklar, v, adim=0.05):
    """0'dan 1'e her eşik için sistem_degerlendir sonuc tablo olarak"""
    esikler = np.arange(0, 1 + adim / 2, adim)
    return pd.DataFrame([sistem_degerlendir(olasiliklar, e, v) for e in esikler])

def rapor(ad, olasiliklar, v, etiket="etiket"):
    """bir router'ın dev sonuçlarını yazdırır ve eşik eğrisini results/ altına kaydeder"""
    print(f"\n=== {ad} ===")
    if etiket is not None:  # etiket=None ise auc'yi çağıran dosya kendisi hesaplar
        print(f"ROC-AUC (dev, {etiket}): {roc_auc_score(v[etiket], olasiliklar):.3f}")
    egri = esik_egrisi(olasiliklar, v)
    egri.to_csv(f"results/router_{ad}_egri.csv", index=False)
    print(egri.round(3).to_string(index=False))
    return egri

if __name__ == "__main__":
    v = hazirla()
    n = len(v["soru_id"])

    print("Hep Qwen + fallback:", sistem_degerlendir(np.zeros(n), 0.5, v))
    print("Hep GPT:            ", sistem_degerlendir(np.ones(n), 0.5, v))
    print("Oracle + fallback:  ", sistem_degerlendir(v["etiket"], 0.5, v))

    rng = np.random.default_rng(42)
    rapor("rastgele", rng.random(n), v)