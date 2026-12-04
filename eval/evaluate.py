import sys
import csv 
import json
import argparse
import sqlite3
from pathlib import Path
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from run_sql import run_sql
from compare import sonuclar_esit_mi, sirali_mi
from ortak import db_uri, log_oku, son_kayitlar


#şimdilik, model seçildiğinde güncellenecek 
FIYATLAR = {
    "ornek-api-modeli": {"giris": 0.0, "cikis": 0.0},
}
GPU_SAAT_UCRETI = {
    "ornek-acik-model": 0.0,
}


def soru_dogru_mu(db_yolu, dogru_sql, tahmin_sql):
    # boş tahmin + boş gold sonucu "[] == []" diye doğru sayılmasın
    if not tahmin_sql or not tahmin_sql.strip():
        return False

    conn = sqlite3.connect(db_uri(db_yolu), uri=True)  # salt okunur aç
    try:  # hata olsa da bağlantı kapansın
        dogru = run_sql(conn, dogru_sql)   # zaman sınırı run_sql içinde
        tahmin = run_sql(conn, tahmin_sql)
    finally:
        conn.close()

    if not tahmin["ok"] or not dogru["ok"]:
        return False
    return sonuclar_esit_mi(dogru["rows"], tahmin["rows"], sirali=sirali_mi(dogru_sql))


def ex_hesapla(sorular):
    dogru_sayisi = 0

    for soru in sorular:
        if soru_dogru_mu(soru["db_yolu"], soru["dogru_sql"], soru["tahmin_sql"]):
            dogru_sayisi += 1

    return dogru_sayisi / len(sorular) * 100

#jsonu pythona çevirir.
def sorulari_oku(dosya_yolu):
    with open(dosya_yolu, encoding="utf-8") as f:
        sorular = json.load(f)
    return sorular


def ortalama(sorular, anahtar):
    toplam = 0
    for soru in sorular:
        toplam += soru[anahtar]
    return toplam / len(sorular)


#sorular.json ->sabit, cvp anahtarı diyebiliriz; tahminler.json -> sahte modelin tahminleri
def birlestir(sorular, tahminler):
    #Tahminleri soru_id ile doğru sorulara bağlar.
    soru_sozlugu = {s["soru_id"]: s for s in sorular}
    sonuc = []
    for t in tahminler:
        s = soru_sozlugu[t["soru_id"]]  #tahmin sorusunu bulur
        sonuc.append({ #ikisinin bilgilrini tek kayıtta birleştirme
            "soru_id": t["soru_id"],
            "model": t["model"],
            "zorluk": s.get("zorluk", "bilinmiyor"), #zorluk bilgisi yoksa bilinmiyor yazar
            "db_yolu": s["db_yolu"],
            "dogru_sql": s["dogru_sql"],
            "tahmin_sql": t["tahmin_sql"],
            "giris_token": t["giris_token"],
            "cikis_token": t["cikis_token"],
            "sure": t["sure"],
        })
    return sonuc


# DÜZELTME: calistir.py'nin JSONL logunu evaluate'in beklediği kayıt biçimine çevirir
def logdan_kayitlar(log_yolu, db_kok):
    kayitlar, hatali = [], 0
    for k in son_kayitlar(log_oku(log_yolu)):
        if k["hata"]:  # API/bağlantı hatası modelin suçu değil -> sayma, uyar
            hatali += 1
            continue
        kayitlar.append({
            "soru_id": k["soru_id"],
            "model": k["model"],
            "zorluk": k.get("zorluk") or "bilinmiyor",
            "db_yolu": str(Path(db_kok) / k["db_id"] / f"{k['db_id']}.sqlite"),
            "dogru_sql": k["gold_sql"],
            "tahmin_sql": k["tahmin_sql"],
            "giris_token": k["girdi_token"],
            "cikis_token": k["cikti_token"],
            "sure": k["sure_sn"],
            "maliyet": k["maliyet_usd"],  # ortak.py zaten hesapladı
        })
    if hatali:
        print(f"UYARI: {hatali} soru hata aldığı için değerlendirilmedi. "
              f"calistir.py'yi aynı komutla tekrar çalıştırıp tamamla.\n")
    return kayitlar


def sql_normalize(sql):
    """Exact Match için basit normalizasyon: küçük harf, fazla boşluk ve ; temizle."""
    return " ".join(sql.lower().replace(";", " ").split())

#API: Fiyat milyon token başına olduğu için 1.000.000'a bölünüyor.
#GPU: Saniyeyi saate çevirip (/3600) saatlik ücretle çarpıyor.
#Model tabloda yoksa 0 dönüyor.
def maliyet_hesapla(kayit):
    model = kayit["model"]
    if model in FIYATLAR:
        f = FIYATLAR[model]
        return (kayit["giris_token"] * f["giris"] + kayit["cikis_token"] * f["cikis"]) / 1_000_000
    if model in GPU_SAAT_UCRETI:
        return kayit["sure"] / 3600 * GPU_SAAT_UCRETI[model]
    return 0.0


def degerlendir(kayitlar):
    """Her kayda 'ex', 'em', 'maliyet' ekler; genel ve zorluğa göre özet döndürür."""
    for k in kayitlar:
        k["ex"] = soru_dogru_mu(k["db_yolu"], k["dogru_sql"], k["tahmin_sql"])
        k["em"] = sql_normalize(k["dogru_sql"]) == sql_normalize(k["tahmin_sql"])
        if "maliyet" not in k:  # DÜZELTME: logdan geldiyse hazır maliyeti ezme
            k["maliyet"] = maliyet_hesapla(k)


    #eklenen yerlerin yüzdelerini hesaplama:
    #sum doğru sayısını verir. 
    def ozet(liste):
        n = len(liste)
        return {
            "soru_sayisi": n,
            "ex": sum(k["ex"] for k in liste) / n * 100,
            "em": sum(k["em"] for k in liste) / n * 100,
            "ort_maliyet": sum(k["maliyet"] for k in liste) / n,
            "ort_gecikme": sum(k["sure"] for k in liste) / n,
        }

    gruplar = defaultdict(list)
    for k in kayitlar:
        gruplar[k["zorluk"]].append(k)

    return {
        "genel": ozet(kayitlar),
        "zorluga_gore": {z: ozet(l) for z, l in gruplar.items()},
    }


# YENİ: degerlendir() her kayda "ex" ekledikten sonra çağrılır.
# Her soru için tek satır yazar: hangi soru, zorluğu ne, model doğru mu bildi.
# oracle.py bu dosyayı okuyup küçük/büyük modeli soru soru karşılaştırır.
def detay_yaz(kayitlar, yol):
    with open(yol, "w", newline="", encoding="utf-8") as f:
        yazici = csv.DictWriter(f, fieldnames=["soru_id", "hardness", "dogru"])
        yazici.writeheader()
        for k in kayitlar:
            yazici.writerow({
                "soru_id": k["soru_id"],
                "hardness": k["zorluk"],
                "dogru": int(k["ex"]),  # True/False -> 1/0
            })
    print(f"\nSoru bazında sonuçlar yazıldı: {yol}")


def rapor_yazdir(sonuc):
    g = sonuc["genel"]
    print(f"Soru sayısı : {g['soru_sayisi']}")
    print(f"EX          : %{g['ex']:.2f}")
    print(f"Exact Match : %{g['em']:.2f}")
    print(f"Ort. maliyet: ${g['ort_maliyet']:.6f} / soru")
    print(f"Ort. gecikme: {g['ort_gecikme']:.2f} sn / soru")
    print("\nZorluğa göre:")
    for zorluk, o in sonuc["zorluga_gore"].items():
        print(f"  {zorluk:<10} n={o['soru_sayisi']:<4} EX=%{o['ex']:.2f}  EM=%{o['em']:.2f}")

#betiği test etme: 
def saglama(sorular):
    """Doğru SQL'leri tahmin diye ver -> EX %100 olmalı."""
    tahminler = [
        {"soru_id": s["soru_id"], "model": "saglama", "tahmin_sql": s["dogru_sql"], #modelin cevabı=doğru cevap
         "giris_token": 0, "cikis_token": 0, "sure": 0.0}
        for s in sorular
    ]
    sonuc = degerlendir(birlestir(sorular, tahminler))
    ex = sonuc["genel"]["ex"]
    print(f"Sağlama EX = %{ex:.2f}")
    if ex == 100.0:
        print("TAMAM: betik doğru çalışıyor.")
    else:
        print("HATA: EX %100 çıkmadı, run_sql / compare / evaluate içinde hata var.")
# EX %100 cıkmalı, cıkmıyorsa sıkıtnılı. 


def kendi_testim():
    db = r"C:\Users\reyyn\projeler\turkce-text-to-sql\deneme.db"
    print(soru_dogru_mu(db, "SELECT 1", "SELECT 1"))  # True
    print(soru_dogru_mu(db, "SELECT 1", "SELECT 2"))  # False
    print(soru_dogru_mu(db, "SELECT 1", "SELEC 1"))   # False
    print(soru_dogru_mu(db, "SELEC 1", "SELECT 1"))   # False

if __name__ == "__main__":

    ap = argparse.ArgumentParser()
    ap.add_argument("--sorular", default=str(Path(__file__).parent / "sorular.json"))
    ap.add_argument("--tahmin", help="tahmin dosyası (json)")
    ap.add_argument("--log", help="calistir.py'nin ürettiği JSONL log")         
    ap.add_argument("--db-kok", help="--log ile birlikte: veritabanı klasörü")  
    ap.add_argument("--detay", help="--log ile birlikte: soru bazında doğru/yanlış CSV yolu")
    ap.add_argument("--saglama", action="store_true", help="doğru SQL'lerle EX=%%100 testi")
    ap.add_argument("--test", action="store_true", help="eski küçük testler")
    args = ap.parse_args()


    if args.test:
        kendi_testim()
    elif args.log:  # DÜZELTME: gerçek koşu sonuçlarını değerlendir
        if not args.db_kok:
            ap.error("--log ile birlikte --db-kok vermelisin")
        kayitlar = logdan_kayitlar(args.log, args.db_kok)
        if not kayitlar:
            ap.error("logda değerlendirilecek hatasız kayıt yok")
        sonuc = degerlendir(kayitlar)
        rapor_yazdir(sonuc)
        if args.detay:        
            detay_yaz(kayitlar, args.detay)

    else:
        sorular = sorulari_oku(args.sorular)
        if args.saglama:
            saglama(sorular)
        elif args.tahmin:
            tahminler = sorulari_oku(args.tahmin)
            rapor_yazdir(degerlendir(birlestir(sorular, tahminler)))
        else:
            ap.error("--saglama, --tahmin veya --log vermelisin")