""" Detay CSV'ler (dogru) + JSONL loglar (süre, token, maliyet)
birleştirilip sonuç tablosu üretilir.
Çıktılar:
  results/baseline.csv        -> uzun format (model x veri x zorluk)
  results/baseline_pivot.csv  -> rapora girecek EX tablosu
 """

from pathlib import Path
import pandas as pd

SONUC=Path("results")

# (model, veri, detay dosyası, log dosyası)
KOSULAR = [
    ("qwen",   "turspider_dev",   "qwen_dev_detay.csv",     "qwen_dev_tam.jsonl"),
    ("llama",  "turspider_dev",   "llama_dev_detay.csv",    "llama_dev_tam.jsonl"),
    ("gpt4om", "turspider_dev",   "gpt4om_dev_detay.csv",   "gpt4om_dev_tam.jsonl"),
    ("qwen",   "tur2sql_test",    "qwen_tur2sql_detay.csv", "qwen_tur2sql_tam.jsonl"),
    ("gpt4om", "tur2sql_test",    "gpt4om_tur2sql_detay.csv", "gpt4om_tur2sql_tam.jsonl"),
    ("qwen",   "turspider_train", "qwen_train_detay.csv",   "qwen_train_tam.jsonl"),
]
BEKLENEN_N = {"turspider_dev": 1034, "tur2sql_test": 2162, "turspider_train": 8659}

KUCUK, BUYUK = "qwen", "gpt4om"
ORACLE_VERILER = ["turspider_dev", "tur2sql_test"]
ZORLUK_SIRASI = ["easy", "medium", "hard", "extra", "hepsi"]
SAYISAL = ["sure_sn", "girdi_token", "cikti_token", "maliyet_usd"]


def oku(model, veri, detay_adi, log_adi):
    detay = pd.read_csv(SONUC / detay_adi)[["soru_id", "dogru"]]
    log = pd.read_json(SONUC / log_adi, lines=True)

    # son kaydı tut (başarılı olan o).
    log = log.drop_duplicates("soru_id", keep="last")
    log = log[["soru_id", "zorluk"] + SAYISAL]

    df = detay.merge(log, on="soru_id", how="inner", validate="one_to_one")

    df["dogru"] = df["dogru"].astype(int)          # True/False veya 1/0 -> 1/0
    # TUR2SQL'de zorluk boş ("" veya None); tanımlı 4 zorluk dışındaki her şey "yok"
    df.loc[~df["zorluk"].isin(ZORLUK_SIRASI), "zorluk"] = "yok"
    df["model"], df["veri"] = model, veri
    df["kucukte"] = float("nan")                   # sadece oracle'da dolu

    for ad, n in [("detay", len(detay)), ("birleşik", len(df))]:
        if n != BEKLENEN_N[veri]:
            print(f"UYARI: {model}/{veri} {ad} {n} satır, beklenen {BEKLENEN_N[veri]}")
    return df


def oracle(df, veri):
    """İdeal router: küçük doğruysa küçükte bırak, değilse büyüğe gönder.
    Sadece seçilen modelin süresi/maliyeti sayılır."""
    k = df[(df.model == KUCUK) & (df.veri == veri)].set_index("soru_id")
    b = df[(df.model == BUYUK) & (df.veri == veri)].set_index("soru_id")
    ortak = k.index.intersection(b.index)
    k, b = k.loc[ortak], b.loc[ortak]
    kucukte = k["dogru"] == 1

    o = pd.DataFrame(index=ortak)
    o["model"], o["veri"], o["zorluk"] = "oracle", veri, k["zorluk"]
    o["dogru"] = (k["dogru"] | b["dogru"]).astype(int)
    for s in SAYISAL:
        o[s] = k[s].where(kucukte, b[s])           # kucukte True -> küçüğün değeri
    o["kucukte"] = kucukte.astype(float)
    return o.reset_index()


def ozet(df, gruplar):
    return df.groupby(gruplar).agg(
        n=("dogru", "size"),
        ex=("dogru", "mean"),
        ort_sure_sn=("sure_sn", "mean"),
        ort_girdi_token=("girdi_token", "mean"),
        ort_cikti_token=("cikti_token", "mean"),
        soru_basi_maliyet_usd=("maliyet_usd", "mean"),
        kucukte_orani=("kucukte", "mean"),
    ).reset_index()


def main():
    df = pd.concat([oku(*k) for k in KOSULAR], ignore_index=True)
    df = pd.concat([df] + [oracle(df, v) for v in ORACLE_VERILER], ignore_index=True)

    zorluklu = ozet(df[df.zorluk != "yok"], ["model", "veri", "zorluk"])
    hepsi = ozet(df, ["model", "veri"])
    hepsi["zorluk"] = "hepsi"
    tablo = pd.concat([zorluklu, hepsi], ignore_index=True)

    tablo["ex"] = (tablo["ex"] * 100).round(1)
    tablo["kucukte_orani"] = (tablo["kucukte_orani"] * 100).round(1)
    tablo = tablo.round({"ort_sure_sn": 2, "ort_girdi_token": 0, "ort_cikti_token": 0})
    tablo["zorluk"] = pd.Categorical(tablo["zorluk"], ZORLUK_SIRASI, ordered=True)
    tablo = tablo.sort_values(["veri", "model", "zorluk"])
    tablo.to_csv(SONUC / "baseline.csv", index=False)

    pivot = tablo.pivot_table(index=["veri", "model"], columns="zorluk",
                              values="ex", observed=True)
    pivot.to_csv(SONUC / "baseline_pivot.csv")

    print(pivot, "\n")
    print(tablo[tablo.zorluk == "hepsi"][["veri", "model", "n", "ex", "ort_sure_sn",
                                         "soru_basi_maliyet_usd", "kucukte_orani"]]
          .to_string(index=False))


if __name__ == "__main__":
    main()