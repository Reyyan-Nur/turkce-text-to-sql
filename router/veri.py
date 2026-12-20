import os
import sqlite3
import sys
from pathlib import Path

import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "eval"))
from ortak import db_uri, log_oku
from run_sql import run_sql
from fallback_analizi import DB_KOK


def sql_bilgisi(kayitlar):
    """soru_id - (sql çalıştı mı, kaç satır döndü)"""
    bilgi = {}
    for k in kayitlar:
        db_yolu = os.path.join(DB_KOK, k["db_id"], f"{k['db_id']}.sqlite")
        conn = sqlite3.connect(db_uri(db_yolu), uri=True)
        sonuc = run_sql(conn, k["tahmin_sql"])
        conn.close()
        satir = len(sonuc["rows"]) if sonuc["ok"] else 0
        bilgi[k["soru_id"]] = (sonuc["ok"], satir)
    return bilgi


def veri_yukle(log_yolu, detay_yolu, gpt_detay_yolu):
    """detay csv'sine soru, qwen'in sql'i ve sql sonucunu ekler, etiketleri üretir"""
    kayitlar = {}
    for k in log_oku(log_yolu):
        if k["hata"] is None and k["soru_id"] not in kayitlar:  # hatalı ve tekrar eden kayıtları atla
            kayitlar[k["soru_id"]] = k
    bilgi = sql_bilgisi(kayitlar.values())

    detay = pd.read_csv(detay_yolu)
    sid = detay["soru_id"]
    detay["db_id"] = sid.map(lambda i: kayitlar[i]["db_id"])
    detay["soru"] = sid.map(lambda i: kayitlar[i]["soru"])
    detay["tahmin_sql"] = sid.map(lambda i: kayitlar[i]["tahmin_sql"])
    detay["calisti"] = sid.map(lambda i: int(bilgi[i][0]))
    detay["satir_sayisi"] = sid.map(lambda i: bilgi[i][1])
    detay["etiket"] = 1 - detay["dogru"]  # 1 = qwen yanlış
    detay["etiket2"] = ((detay["etiket"] == 1) & (detay["calisti"] == 1)).astype(int)  # 1 = qwen yanlış ama sql çalıştı
    gpt = pd.read_csv(gpt_detay_yolu).set_index("soru_id")["dogru"]
    detay["gpt_dogru"] = sid.map(gpt)
    detay["etiket3"] = ((detay["gpt_dogru"] == 1) & (detay["etiket"] == 1)).astype(int)  # 1 = gpt'ye göndermek kazandırır
    return detay[["soru_id", "db_id", "soru", "tahmin_sql", "calisti", "satir_sayisi",
                  "hardness", "gpt_dogru", "etiket", "etiket2", "etiket3"]]


if __name__ == "__main__":
    train = veri_yukle("results/qwen_train_tam.jsonl", "results/qwen_train_detay.csv",
                       "results/gpt4om_train_detay.csv")
    dev = veri_yukle("results/qwen_dev_tam.jsonl", "results/qwen_dev_detay.csv",
                     "results/gpt4om_dev_detay.csv")
    # aynı veritabanı hem egitimde hem ayarda olmasın etiket oranı da korunsun
    bolucu = StratifiedGroupKFold(n_splits=10, shuffle=True, random_state=42)
    egitim_idx, ayar_idx = next(bolucu.split(train, train["etiket"], groups=train["db_id"]))
    egitim, ayar = train.iloc[egitim_idx], train.iloc[ayar_idx]
    ortak = set(egitim["db_id"]) & set(ayar["db_id"])
    print(f"egitim {egitim['db_id'].nunique()} db, ayar {ayar['db_id'].nunique()} db, ortak db: {len(ortak)}")

    os.makedirs("router/veri", exist_ok=True)
    for ad, tablo in [("egitim", egitim), ("ayar", ayar), ("dev", dev)]:
        tablo.to_csv(f"router/veri/{ad}.csv", index=False)
        print(f"{ad:7s} {len(tablo):5d} satır | etiket=1 %{100*tablo['etiket'].mean():.1f} "
              f"| etiket3=1 %{100*tablo['etiket3'].mean():.1f} "
              f"| sql çalıştı %{100*tablo['calisti'].mean():.1f}")