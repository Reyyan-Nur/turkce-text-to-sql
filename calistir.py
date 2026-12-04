"""
Bir modeli bir veri setinin üzerinde koşturur, her soruyu JSONL'e loglar.

Örnekler:
  python calistir.py --model qwen   --csv data/TURSpider/data/dev.csv --db-kok data/TURSpider/database --pilot 50
  python calistir.py --model gpt4om --csv data/TURSpider/data/dev.csv --db-kok data/TURSpider/database

Yarıda kesilirse aynı komutu tekrar çalıştır: logdaki soruları atlar, kaldığı yerden devam eder.
"""
import argparse
import csv
import os
import random
import sys

from ortak import MODELLER, log_oku, log_yaz, model_cagir, sema_getir

p = argparse.ArgumentParser()
p.add_argument("--model", required=True, choices=MODELLER.keys())
p.add_argument("--csv", required=True) #soru dosyası
p.add_argument("--db-kok", required=True) #db klasorleri
p.add_argument("--pilot", type=int, default=0, help="0 = hepsi, N = rastgele N soru") #0 bütün sorular, N rastgele N soru
p.add_argument("--cikti", default=None) #log dosyası, verilmezse oto isim üretilir
a = p.parse_args()

# soru_id = CSV'deki satır sırası
with open(a.csv, encoding="utf-8") as f:
    ayirac = "\t" if "\t" in f.readline() else ","   # ilk satıra bak: sekme mi virgül mü
    f.seek(0)                                          # dosyanın başına geri dön
    okuyucu = csv.DictReader(f, delimiter=ayirac)
    eksik = {"question", "query", "db_id"} - set(okuyucu.fieldnames or [])
    if eksik:
        sys.exit(f"CSV'de eksik sütun: {eksik}. Mevcut sütunlar: {okuyucu.fieldnames}")
    sorular = [dict(r, soru_id=i) for i, r in enumerate(okuyucu)]

if a.pilot:
    random.seed(42)  # sabit tohum: 3 model AYNI soruları görsün
    sorular = random.sample(sorular, min(a.pilot, len(sorular)))  #N > soru sayısı ise çökmesin

veri_adi = os.path.splitext(os.path.basename(a.csv))[0]
etiket = f"pilot{a.pilot}" if a.pilot else "tam"
cikti = a.cikti or f"results/{a.model}_{veri_adi}_{etiket}.jsonl"
os.makedirs(os.path.dirname(cikti) or ".", exist_ok=True)

# Kaldığı yerden devam: daha önce hatasız yapılmış soruları atla
yapilan = {k["soru_id"] for k in log_oku(cikti) if k["hata"] is None}
kalan = [s for s in sorular if s["soru_id"] not in yapilan]
print(f"{cikti}: toplam {len(sorular)}, yapılmış {len(yapilan)}, kalan {len(kalan)}")

# Isınma + ön kontrol. model_cagir hatayı yuttuğu için Ollama kapalıysa 
# ya da API anahtarı yoksa eski kod tüm soruları hatalı loglayarak sonuna kadar giderdi.
# (Yerel modelde ilk çağrı modeli GPU'ya yüklediği için yavaştır; gecikme ölçümünü bozmasın.)
if kalan:
    test = model_cagir(a.model, "test", "CREATE TABLE t (x INT);")
    if test["hata"]:
        sys.exit(f"Model çağrılamadı, koşu başlamadı: {test['hata']}")

sema_onbellek = {}  # aynı veritabanının şemasını her soruda tekrar okuma
hata_sayisi = 0
for i, s in enumerate(kalan, 1):
    db = s["db_id"]
    tablo = s.get("tablo") or None          # TURSpider'da bu sütun yok -> None -> tüm şema
    anahtar = (db, tablo)
    if anahtar not in sema_onbellek:
        sema_onbellek[anahtar] = sema_getir(os.path.join(a.db_kok, db, f"{db}.sqlite"), tablo)

    sonuc = model_cagir(a.model, s["question"], sema_onbellek[anahtar])
    log_yaz(cikti, {
        "soru_id": s["soru_id"], "model": a.model, "veri": veri_adi,
        "db_id": db, "zorluk": s.get("hardness", ""), "soru": s["question"],
        "gold_sql": s["query"], **sonuc,
    })
    if sonuc["hata"]:
        hata_sayisi += 1
    if i % 25 == 0 or sonuc["hata"]:
        print(f"{i}/{len(kalan)}  son süre {sonuc['sure_sn']} sn  hata: {sonuc['hata']}")

print(f"bitti. Bu koşuda hatalı: {hata_sayisi}" + ("  -> aynı komutu tekrar çalıştır" if hata_sayisi else ""))