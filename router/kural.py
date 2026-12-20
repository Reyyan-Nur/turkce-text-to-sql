import sys
from pathlib import Path

import pandas as pd
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
from degerlendir import hazirla, rapor

# zor SQL yapılarına işaret eden Türkçe ifadeler, gruplara ayrılmış
ISARETLER = {
    "gruplama":      ["her bir", "her ", "başına", "göre"],
    "toplama":       ["ortalama", "toplam", "sayısı", "kaç ", "en çok", "en fazla", "en az",
                      "en yüksek", "en düşük", "maksimum", "minimum"],
    "olumsuzluk":    ["olmayan", "değil", "hiç", "hariç", "dışında"],
    "karsilastirma": ["daha fazla", "daha az", "daha büyük", "daha küçük", "ortalamadan",
                      "ortalamanın", "birden fazla", "birden çok", "en az iki", "kaçıncı"],
    "birlestirme":   [" ve ", " veya ", " ya da ", "hem ", " ama ", " ancak "],
}


def kucuk_harf(metin):
    """Türkçe'ye uygun küçük harf: Python'un lower()'ı 'I'yı 'i' yapar"""
    return metin.replace("I", "ı").replace("İ", "i").lower()


def kural_puani(soru):
    """0-1 arası 'zorluk' puanı: yarısı soru uzunluğundan, yarısı işaret gruplarından"""
    s = kucuk_harf(soru)
    kelime = len(s.split())
    eslesen_grup = sum(any(ifade in s for ifade in liste) for liste in ISARETLER.values())

    uzunluk_puani = min(kelime / 30, 1.0)            # 30+ kelime = en uzun kabul
    isaret_puani = eslesen_grup / len(ISARETLER)
    return 0.5 * uzunluk_puani + 0.5 * isaret_puani


if __name__ == "__main__":
    # geliştirme: listeyi değiştirdikçe SADECE buna
    ayar = pd.read_csv("router/veri/ayar.csv")
    ayar_puan = ayar["soru"].apply(kural_puani)
    print(f"ROC-AUC (ayar): {roc_auc_score(ayar['etiket'], ayar_puan):.3f}")

    #son değerlendirme: liste kesinleşince dev'de bir kez
    if "--dev" in sys.argv:
        v = hazirla()
        dev = pd.read_csv("router/veri/dev.csv")
        rapor("kural", dev["soru"].apply(kural_puani).values, v)