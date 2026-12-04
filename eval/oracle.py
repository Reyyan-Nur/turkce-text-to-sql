import argparse
import csv
from collections import defaultdict

GRUPLAR = ["ikisi", "sadece_kucuk", "sadece_buyuk", "hicbiri"]
ZORLUKLAR = ["easy", "medium", "hard", "extra", "toplam"]


def oku(yol):
    sonuc = {}
    with open(yol, encoding="utf-8") as f:
        for satir in csv.DictReader(f):
            sonuc[int(satir["soru_id"])] = (satir["hardness"], satir["dogru"] == "1")
    return sonuc


def grupla(kucuk, buyuk):
    sayac = defaultdict(lambda: dict.fromkeys(GRUPLAR, 0))
    for soru_id, (zorluk, k) in kucuk.items():
        b = buyuk[soru_id][1]
        if k and b:
            grup = "ikisi"
        elif k:
            grup = "sadece_kucuk"
        elif b:
            grup = "sadece_buyuk"
        else:
            grup = "hicbiri"
        sayac[zorluk][grup] += 1
        sayac["toplam"][grup] += 1
    return sayac


def yazdir(sayac):
    print(f"{'zorluk':8}{'n':>6}{'ikisi':>7}{'s_kucuk':>9}{'s_buyuk':>9}{'hicbiri':>9}{'oracle':>9}{'kucuge':>8}")
    for z in ZORLUKLAR:
        g = sayac[z]
        n = sum(g.values())
        if n == 0:
            continue
        oracle = (n - g["hicbiri"]) / n * 100
        kucuge = (g["ikisi"] + g["sadece_kucuk"]) / n * 100
        print(f"{z:8}{n:>6}{g['ikisi']:>7}{g['sadece_kucuk']:>9}{g['sadece_buyuk']:>9}"
              f"{g['hicbiri']:>9}{oracle:>8.1f}%{kucuge:>7.1f}%")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--kucuk", required=True)
    p.add_argument("--buyuk", required=True)
    args = p.parse_args()
    yazdir(grupla(oku(args.kucuk), oku(args.buyuk)))