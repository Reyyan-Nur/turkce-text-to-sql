import matplotlib.pyplot as plt
import pandas as pd

final = pd.read_csv("results/final.csv").set_index("sistem")

# router eğrileri: dosya, ad, renk, çizgi biçimi
EGRILER = [
    ("rastgele_router", "Rastgele router", "#b8b8b8", "--"),
    ("kural_router", "Kural router", "#f4a6c6", ":"),
    ("berturk_router", "BERTurk router", "#e24d8b", "-."),
    ("tf-idf_router", "TF-IDF router, onarımlı", "#9c1652", "--"),
    ("tf-idf_router_onarimsiz", "TF-IDF router, onarımsız (önerilen)", "#4a0d2c", "-"),
]
NOKTALAR = ["Sadece GPT-4o-mini", "Fallback", "Fallback + ad onarımı", "Oracle"]
KAYMA = {"Fallback": dict(xytext=(-8, 6), ha="right")}  # bu etiket eğrilerin üstüne biniyordu, sol üste
KOYU = "#5a1e3a"  # sabit sistemlerin noktaları ve yazıları

fig, ax = plt.subplots(figsize=(8, 5))
for dosya, ad, renk, cizgi in EGRILER:
    e = pd.read_csv(f"results/final_egri_{dosya}.csv")
    ax.plot(e["maliyet_1000"], e["ex"], color=renk, linestyle=cizgi, linewidth=2.2, label=ad)

for ad in NOKTALAR:
    x, y = final.loc[ad, "maliyet_1000"], final.loc[ad, "ex"]
    ax.scatter(x, y, color=KOYU, s=50, zorder=3)
    yer = KAYMA.get(ad, dict(xytext=(6, -12), ha="left"))  # varsayılan: noktanın sağ altı
    ax.annotate(ad, (x, y), textcoords="offset points", fontsize=9, color=KOYU,
                bbox=dict(facecolor="white", edgecolor="none", alpha=0.8, pad=1), **yer)  # eğri üstünde okunsun
    # train'de seçilen iki çalışma noktası
for ad, isaret, boyut, etiket in [
    ("TF-IDF router, onarımsız", "*", 260, "B: önerilen"),
    ("TF-IDF router (yarı bütçe)", "D", 90, "A: yarı bütçe, onarımlı"),
]:
    x, y = final.loc[ad, "maliyet_1000"], final.loc[ad, "ex"]
    ax.scatter(x, y, color="#4a0d2c", marker=isaret, s=boyut, zorder=4,
               edgecolors="white", linewidths=1, label=f"{etiket} (eşik {final.loc[ad, 'esik']})")
    
ax.set_xlabel("Maliyet ($ / 1000 soru)")
ax.set_ylabel("Execution Accuracy (%)")
ax.set_title("TURSpider dev: maliyet – doğruluk (Sadece Qwen: %31,7 / 0 $)")
ax.set_ylim(45, 66)
ax.grid(alpha=0.3)
ax.spines[["top", "right"]].set_visible(False)
ax.legend(frameon=False, loc="lower right", fontsize=9)
fig.tight_layout()
fig.savefig("results/final_grafik.png", dpi=200)
print("kaydedildi: results/final_grafik.png")