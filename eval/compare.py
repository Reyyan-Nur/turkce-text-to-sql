#iki sonucu karsilastirma -> modelin yazdigi ile doğru sql sonucu aynı mı?

from collections import Counter #counter her elemanin kaç kez geçtiini sayar.

def sonuclar_esit_mi(rows1, rows2, sirali=False):
    if sirali:
        return rows1 == rows2
    else:
        return Counter(rows1) == Counter(rows2) 

def sirali_mi(sql):
    return "ORDER BY" in sql.upper()

if __name__ == "__main__":
    print(sonuclar_esit_mi([("Ali",), ("Ece",)], [("Ece",), ("Ali",)]))
    print(sonuclar_esit_mi([("Ali",), ("Ece",)], [("Ali",), ("Ali",), ("Ece",)]))
    print(sonuclar_esit_mi([("Ali",), ("Ece",)], [("Ece",), ("Ali",)], sirali=True))

    print(sirali_mi("SELECT name FROM singer ORDER BY age"))  # True
    print(sirali_mi("select name from singer order by age"))  # True
    print(sirali_mi("SELECT name FROM singer"))               # False