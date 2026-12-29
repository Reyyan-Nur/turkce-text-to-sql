# servisin öneri listesi için her sql'den tek soru seçer
import pandas as pd

d = pd.read_csv("data/TURSpider/data/dev.csv", sep="\t")
d["anahtar"] = d["query"].str.lower().str.split().str.join(" ")  # büyük/küçük harf ve boşluk farkını yok say
d["uzunluk"] = d["question"].str.len()

tekil = d.sort_values("uzunluk").drop_duplicates(subset=["db_id", "anahtar"], keep="first")

tekil = tekil.sort_index()  # veri setindeki orijinal sıraya geri dön
tekil = tekil[["db_id", "question"]].rename(columns={"question": "soru"})
tekil.to_csv("service/ornekler.csv", index=False, encoding="utf-8")
print(len(d), "->", len(tekil))