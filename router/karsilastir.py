import matplotlib.pyplot as plt
import pandas as pd

# router eğrileri: dosya, grafikteki adı, renk
EGRILER = [
    ("results/router_kural_egri.csv", "Kural (sadece soru)", "#257de0"),
    ("results/router_tfidf_kaskad_egri.csv", "TF-IDF + LR (kaskad)", "#00b894"),
    ("results/router_berturk_kaskad_egri.csv", "BERTurk (kaskad)", "#ea005e"),
]
# dev'de sabit sistemler: ad, maliyet ($/1000 soru), ex (%)
NOKTALAR = [
    ("Fallback", 0.047, 53.8, (8, -14)),  # yazı noktanın sağ altında
    ("Sadece GPT", 0.099, 60.3, (6, 6)),
    ("Oracle + fallback", 0.072, 63.7, (6, 6)),
]

fig, ax = plt.subplots(figsize=(8, 5))

rastgele = pd.read_csv("results/router_rastgele_egri.csv")
ax.plot(rastgele["maliyet_1000"], rastgele["ex"], color="#9c9c9c", linestyle="--",
        linewidth=2, label="Rastgele")  # kıyas çizgisi, gri ve kesikli

for dosya, ad, renk in EGRILER:
    e = pd.read_csv(dosya)
    ax.plot(e["maliyet_1000"], e["ex"], color=renk, linewidth=2, marker="o", markersize=5, label=ad)

for ad, x, y, kayma in NOKTALAR:
    ax.scatter(x, y, color="#333333", s=60, zorder=3)
    ax.annotate(ad, (x, y), textcoords="offset points", xytext=kayma, fontsize=9, color="#333333")

ax.set_xlabel("Maliyet ($ / 1000 soru)")
ax.set_ylabel("Execution Accuracy (%)")
ax.set_title("Router karşılaştırması: TURSpider dev, maliyet – doğruluk")
ax.set_ylim(52, 65)
ax.grid(alpha=0.3)
ax.spines[["top", "right"]].set_visible(False)  # üst ve sağ çerçeveyi kaldır
ax.legend(frameon=False, loc="lower right")
fig.tight_layout()
fig.savefig("results/router_karsilastirma.png", dpi=200)
print("kaydedildi: results/router_karsilastirma.png")