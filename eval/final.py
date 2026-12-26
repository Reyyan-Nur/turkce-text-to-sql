import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold, cross_val_predict

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "router"))
from kural import kural_puani
from ortak import log_oku, son_kayitlar
from sistem import sistem
from tfidf import model_kur

ESIKLER = np.round(np.arange(0, 1.001, 0.01), 2)  # 0.00, 0.01, ... 1.00
TOLERANS = 1.0  # b kuralı: gpt'nin ex'inden en fazla 1 puan düşük


def qwen_sql(veri):
    """qwen'in onarılmamış sql'i (doğrulamasız router için)"""
    kayitlar = son_kayitlar(log_oku(f"results/qwen_{veri}_tam.jsonl"))
    return {k["soru_id"]: k["tahmin_sql"] for k in kayitlar}


def router_egit(egitim, dev, x_e, y_e, x_d):
    """train için çapraz doğrulamalı, dev için train'in tamamıyla eğitilmiş olasılıklar"""
    cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)
    p_e = cross_val_predict(model_kur(), x_e, y_e, groups=egitim["db_id"],
                            cv=cv, method="predict_proba")[:, 1]
    model = model_kur().fit(x_e, y_e)
    return p_e, model.predict_proba(x_d)[:, 1], model


def esik_sec(t, p, dogrulama=True):
    """b kuralı: ex'i hedefin üstünde kalan eşiklerden en ucuzu"""
    hedef = sistem(t, np.ones(len(t)), 0.5)["ex"] - TOLERANS
    egri = [sistem(t, p, e, dogrulama) for e in ESIKLER]
    uygun = [s for s in egri if s["ex"] >= hedef]
    return min(uygun, key=lambda s: s["maliyet_1000"])["esik"]

def esik_sec_butce(t, p, oran=0.5):
    """a kuralı: maliyet gpt'nin yarısını geçmesin, bu bütçedeki en yüksek ex"""
    butce = sistem(t, np.ones(len(t)), 0.5)["maliyet_1000"] * oran
    egri = [sistem(t, p, e) for e in ESIKLER]
    uygun = [s for s in egri if s["maliyet_1000"] <= butce]
    if not uygun:  # tasarım bu bütçenin altına inemiyor, en ucuz noktayı al
        en_ucuz = min(egri, key=lambda s: s["maliyet_1000"])
        print(f"  not: {butce:.4f} $ bütçesine inilemiyor, en ucuz nokta {en_ucuz['maliyet_1000']:.4f} $")
        return en_ucuz["esik"]
    return max(uygun, key=lambda s: s["ex"])["esik"]

if __name__ == "__main__":
    train = pd.read_csv("results/sistem_train.csv")
    dev = pd.read_csv("results/sistem_dev.csv")
    n = len(dev)

    # 1) router olasılıkları
    routerlar = {}
    rng = np.random.default_rng(42)
    routerlar["Rastgele router"] = (rng.random(len(train)), rng.random(n), True)
    routerlar["Kural router"] = (train["soru"].apply(kural_puani).values,
                                 dev["soru"].apply(kural_puani).values, True)

    # tf-idf kaskad: sadece geçerli sql'lerle, onarılmış sql dahil
    gecerli = train["gecerli"].values
    x_e = train.loc[gecerli, "soru"] + " [sql] " + train.loc[gecerli, "son_sql"].fillna("")
    y_e = 1 - train.loc[gecerli, "son_dogru"]
    x_d = dev["soru"] + " [sql] " + dev["son_sql"].fillna("")
    p_e, p_d, model = router_egit(train[gecerli], dev, x_e, y_e, x_d)
    p_train = np.zeros(len(train))
    p_train[gecerli] = p_e  # geçersizler zaten gpt'ye gidiyor, değeri önemsiz
    routerlar["TF-IDF router"] = (p_train, p_d, True)
    joblib.dump(model, "router/model_tfidf.joblib")  # servisin modeli

    # tf-idf doğrulamasız: bütün sorular, onarılmamış sql
    sql_e = train["soru_id"].map(qwen_sql("train")).fillna("")
    sql_d = dev["soru_id"].map(qwen_sql("dev")).fillna("")
    p_e2, p_d2, _ = router_egit(train, dev, train["soru"] + " [sql] " + sql_e,
                                1 - train["qwen_dogru"], dev["soru"] + " [sql] " + sql_d)
    routerlar["TF-IDF router, doğrulamasız"] = (p_e2, p_d2, False)

    # 2) sabit sistemler
    satirlar = []
    satirlar.append({"sistem": "Sadece Qwen", **sistem(dev, np.zeros(n), 0.5, dogrulama=False)})
    s = sistem(dev, np.ones(n), 0.5)
    s["gecikme_sn"] = dev["gpt_sure"].mean()  # qwen hiç çalışmıyor
    satirlar.append({"sistem": "Sadece GPT-4o-mini", **s})
    onarimsiz = dev.assign(gecerli=dev["qwen_gecti"], son_dogru=dev["qwen_dogru"])
    satirlar.append({"sistem": "Fallback", **sistem(onarimsiz, np.zeros(n), 0.5)})
    satirlar.append({"sistem": "Fallback + ad onarımı", **sistem(dev, np.zeros(n), 0.5)})

    # 3) router'lar: eşik train'de seçilir, dev'de bir kez ölçülür
    for ad, (pt, pdev, dg) in routerlar.items():
        esik = esik_sec(train, pt, dg)
        satirlar.append({"sistem": ad, **sistem(dev, pdev, esik, dg)})
        pd.DataFrame([sistem(dev, pdev, e, dg) for e in ESIKLER]).to_csv(
            f"results/final_egri_{ad.split(',')[0].replace(' ', '_').lower()}"
            f"{'_dogrulamasiz' if not dg else ''}.csv", index=False)
        print(f"{ad}: eşik {esik}")


    # a kuralı: yarı bütçe, eşik yine train'de seçilir
    pt, pdev, _ = routerlar["TF-IDF router"]
    esik_a = esik_sec_butce(train, pt)
    satirlar.append({"sistem": "TF-IDF router (yarı bütçe)", **sistem(dev, pdev, esik_a)})
    print(f"TF-IDF router (yarı bütçe): eşik {esik_a}")

    # onarımsız tasarım: sadece qwen'in kendi geçerli sql'leri, geçersizler doğrudan gpt'ye
    train_o = train.assign(gecerli=train["qwen_gecti"], son_dogru=train["qwen_dogru"])
    dev_o = dev.assign(gecerli=dev["qwen_gecti"], son_dogru=dev["qwen_dogru"])
    g = train_o["gecerli"].values
    x_e = train_o.loc[g, "soru"] + " [sql] " + train_o.loc[g, "son_sql"].fillna("")
    x_d = dev_o["soru"] + " [sql] " + dev_o["son_sql"].fillna("")
    p_e_o, p_d_o, model_o = router_egit(train_o[g], dev_o, x_e, 1 - train_o.loc[g, "son_dogru"], x_d)
    p_t_o = np.zeros(len(train_o))
    p_t_o[g] = p_e_o
    joblib.dump(model_o, "router/model_tfidf_onarimsiz.joblib")  # karar onarımsızdan yana çıkarsa servis bunu kullanacak

    # karar train'de: iki tasarımın b noktası, maliyeti düşük olan kazanır
    print("\ntasarım karşılaştırması (train):")
    pt, pdev, _ = routerlar["TF-IDF router"]
    for ad, tr, p_t in [("onarımlı", train, pt), ("onarımsız", train_o, p_t_o)]:
        e_b, e_a = esik_sec(tr, p_t), esik_sec_butce(tr, p_t)
        sb, sa = sistem(tr, p_t, e_b), sistem(tr, p_t, e_a)
        print(f"  {ad:9s} B: eşik {e_b} EX %{sb['ex']:.1f} {sb['maliyet_1000']:.4f} $ | "
              f"A: eşik {e_a} EX %{sa['ex']:.1f} {sa['maliyet_1000']:.4f} $")

    # dev'de ikisi de ölçülür
    e_b, e_a = esik_sec(train_o, p_t_o), esik_sec_butce(train_o, p_t_o)
    satirlar.append({"sistem": "TF-IDF router, onarımsız", **sistem(dev_o, p_d_o, e_b)})
    satirlar.append({"sistem": "TF-IDF router, onarımsız (yarı bütçe)", **sistem(dev_o, p_d_o, e_a)})
    pd.DataFrame([sistem(dev_o, p_d_o, e) for e in ESIKLER]).to_csv(
        "results/final_egri_tf-idf_router_onarimsiz.csv", index=False)
    
    # 4) berturk: tf-idf ile aynı maliyetteki noktada
    pb = dev["soru_id"].map(pd.read_csv("results/berturk_dev.csv").set_index("soru_id")["p"]).values
    hedef = next(r for r in satirlar if r["sistem"] == "TF-IDF router")["maliyet_1000"]
    egri_b = [sistem(dev, pb, e) for e in ESIKLER]
    pd.DataFrame(egri_b).to_csv("results/final_egri_berturk_router.csv", index=False)
    satirlar.append({"sistem": "BERTurk router (aynı maliyette)",
                     **min(egri_b, key=lambda s: abs(s["maliyet_1000"] - hedef))})

    # 5) tavan
    satirlar.append({"sistem": "Oracle", **sistem(dev, 1 - dev["son_dogru"], 0.5)})

    final = pd.DataFrame(satirlar)
    final.to_csv("results/final.csv", index=False)
    print()
    print(final[["sistem", "esik", "ex", "gpt_orani", "maliyet_1000", "gecikme_sn"]]
          .round(3).to_string(index=False))