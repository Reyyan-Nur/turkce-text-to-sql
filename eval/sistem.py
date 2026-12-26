import os
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dogrulama import dogrula
from ortak import db_uri, log_oku, son_kayitlar

DB_KOK = "data/TURSpider/database"
ZORLUKLAR = ["easy", "medium", "hard", "extra"]


def gecerli_mi(kayitlar):
    """soru_id -> sql doğrulamadan geçti mi"""
    sonuc = {}
    for k in kayitlar:
        db_yolu = os.path.join(DB_KOK, k["db_id"], f"{k['db_id']}.sqlite")
        conn = sqlite3.connect(db_uri(db_yolu), uri=True)
        sonuc[k["soru_id"]] = dogrula(conn, k["tahmin_sql"])[0]
        conn.close()
    return sonuc


def tablo_kur(veri):
    """veri 'dev' ya da 'train': her soru için sistemi hesaplamaya yetecek bilgiler"""
    qwen = {k["soru_id"]: k for k in son_kayitlar(log_oku(f"results/qwen_{veri}_tam.jsonl"))}
    gpt = {k["soru_id"]: k for k in son_kayitlar(log_oku(f"results/gpt4om_{veri}_tam.jsonl"))}
    onarim = {k["soru_id"]: k for k in son_kayitlar(log_oku(f"results/qwen_{veri}_duzeltme_onarim.jsonl"))}

    t = pd.read_csv(f"results/qwen_{veri}_detay.csv").rename(columns={"dogru": "qwen_dogru"})
    sid = t["soru_id"]
    t["gpt_dogru"] = sid.map(pd.read_csv(f"results/gpt4om_{veri}_detay.csv").set_index("soru_id")["dogru"])
    t["db_id"] = sid.map(lambda i: qwen[i]["db_id"])
    t["soru"] = sid.map(lambda i: qwen[i]["soru"])
    t["qwen_sure"] = sid.map(lambda i: qwen[i]["sure_sn"])
    t["gpt_sure"] = sid.map(lambda i: gpt[i]["sure_sn"])
    t["gpt_maliyet"] = sid.map(lambda i: gpt[i]["maliyet_usd"])

    # doğrulama ve onarım
    qwen_gecti = gecerli_mi(qwen.values())
    onarim_gecti = gecerli_mi(onarim.values())
    t["qwen_gecti"] = sid.map(qwen_gecti)
    t["onarim_gecti"] = sid.map(lambda i: onarim_gecti.get(i, False))  # onarıma hiç girmeyenler False
    t["gecerli"] = t["qwen_gecti"] | t["onarim_gecti"]
    onarilan = ~t["qwen_gecti"] & t["onarim_gecti"]

    # router'ın göreceği sql ve qwen tarafının son cevabı: onarıldıysa onarılmış hali
    t["son_sql"] = sid.map(lambda i: qwen[i]["tahmin_sql"])
    t.loc[onarilan, "son_sql"] = sid[onarilan].map(lambda i: onarim[i]["tahmin_sql"])
    onarim_dogru = pd.read_csv(f"results/qwen_{veri}_duzeltme_onarim_detay.csv").set_index("soru_id")["dogru"]
    t["son_dogru"] = t["qwen_dogru"]
    t.loc[onarilan, "son_dogru"] = sid[onarilan].map(onarim_dogru)
    return t


def sistem(t, p, esik, dogrulama=True):
    """router olasılığı + eşik -> ex, gpt oranı, maliyet, gecikme, zorluğa göre ex"""
    p = pd.Series(np.asarray(p, dtype=float), index=t.index)
    if dogrulama:
        gpt = ~t["gecerli"] | (p >= esik)  # geçersizse ya da router güvenmezse
        qwen_cevap = t["son_dogru"]
    else:
        gpt = p >= esik  # doğrulama yok: geçersiz sql de qwen'de kalabilir
        qwen_cevap = t["qwen_dogru"]
    dogru = t["gpt_dogru"].where(gpt, qwen_cevap)  # gpt'ye gittiyse gpt'nin, yoksa qwen'in sonucu
    sonuc = {
        "esik": esik,
        "ex": 100 * dogru.mean(),
        "gpt_orani": 100 * gpt.mean(),
        "maliyet_1000": 1000 * t["gpt_maliyet"].where(gpt, 0).mean(),
        "gecikme_sn": (t["qwen_sure"] + t["gpt_sure"].where(gpt, 0)).mean(),  # kaskad: önce hep qwen
    }
    for z in ZORLUKLAR:
        sonuc[f"ex_{z}"] = 100 * dogru[t["hardness"] == z].mean()
    return sonuc


if __name__ == "__main__":
    for veri in ["dev", "train"]:
        t = tablo_kur(veri)
        t.to_csv(f"results/sistem_{veri}.csv", index=False)
        n = len(t)
        print(f"\n{veri}: {n} soru, geçerli (onarım dahil) %{100*t['gecerli'].mean():.1f}")
        for ad, p in [("hep qwen", np.zeros(n)), ("hep gpt", np.ones(n))]:
            s = sistem(t, p, 0.5)
            print(f"  {ad:9s} EX %{s['ex']:.1f} | gpt %{s['gpt_orani']:.1f} | "
                  f"{s['maliyet_1000']:.4f} $ | {s['gecikme_sn']:.2f} sn")