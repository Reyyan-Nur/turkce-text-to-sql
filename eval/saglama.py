import csv
from pathlib import Path
from evaluate import ex_hesapla

def turspider_oku(csv_yolu, db_klasoru):
    sorular = []
    with open(csv_yolu, encoding="utf-8", newline="") as f:
        okuyucu = csv.DictReader(f, delimiter="\t")
        for satir in okuyucu:
            ad = satir["db_id"]
            db_yolu = db_klasoru / ad / f"{ad}.sqlite"
            soru = {
                "db_yolu": db_yolu,
                "dogru_sql": satir["query"],
                "tahmin_sql": satir["query"],   # sağlama: tahmin = doğru
            }
            sorular.append(soru)
    return sorular

if __name__ == "__main__":
    proje = Path(__file__).parent.parent        # eval'in bir üstü
    veri = proje / "data" / "TURSpider"
    sorular = turspider_oku(veri / "data" / "dev.csv", veri / "database")
    print(len(sorular))
    print(sorular[0])
    print(ex_hesapla(sorular))  