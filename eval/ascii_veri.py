# dev sorularını türkçe karakterlerden arındırır, şema ve doğru sql'ler aynı kalır
import pandas as pd

TABLO = str.maketrans("şığüöçŞİĞÜÖÇ", "siguocSIGUOC")  # türkçe harf -> ascii karşılığı


def ascii_yap(metin):
    return metin.translate(TABLO)


d = pd.read_csv("data/TURSpider/data/dev.csv", sep="\t")
d["question"] = d["question"].map(ascii_yap)
d.to_csv("data/TURSpider/data/dev_ascii.csv", sep="\t", index=False)
print(d["question"].head(3).tolist())