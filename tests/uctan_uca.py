import httpx
import pandas as pd

ADRES = "http://127.0.0.1:8000"

# dev setinden rastgele 5 soru, her çalıştırmada aynıları
sorular = pd.read_csv("router/veri/dev.csv").sample(5, random_state=42)

for _, s in sorular.iterrows():
    cevap = httpx.post(f"{ADRES}/query", json={"soru": s["soru"], "db_id": s["db_id"]}, timeout=180)
    print(f"\n[{s['db_id']}] {s['soru']}")
    if cevap.status_code != 200:
        print("HATA:", cevap.status_code, cevap.text)
        continue
    c = cevap.json()
    print(f"{c['model']} | {c['neden']} | çalıştı: {c['ok']} | {c['toplam_sure_sn']} sn")

print("\nstats:", httpx.get(f"{ADRES}/stats").json())