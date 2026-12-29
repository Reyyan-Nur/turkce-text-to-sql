# Maliyet Duyarlı Türkçe Text-to-SQL

Türkçe doğal dil sorularını SQL'e çeviren ve maliyeti düşürmek için önce küçük,
yerel bir modeli kullanan sistem. Küçük modelin SQL'i geçersizse ya da router
cevabı riskli bulursa soru büyük modele aktarılır.

- **Küçük model:** Qwen2.5-Coder 1.5B (Ollama ile yerel, ücretsiz)
- **Büyük model:** GPT-4o-mini (OpenAI API)
- **Veri seti:** TURSpider (Spider'ın Türkçe çevirisi)

![Arayüz](docs/arayuz.png)

## Sonuçlar

TURSpider dev seti (1034 soru, eğitimde görülmeyen 20 veritabanı), execution accuracy:

| Sistem | Doğruluk | Maliyet (1000 soru) | Ort. süre |
|---|---|---|---|
| Sadece Qwen | %31.7 | 0 $ | 0.62 sn |
| Sadece GPT-4o-mini | %60.3 | 0.099 $ | 1.63 sn |
| Fallback (geçersizse GPT) | %53.8 | 0.047 $ | 1.35 sn |
| Rastgele yönlendirme (aynı sayıda soru, 5000 tekrarın ortalaması) | %59.1 | 0.089 $ | |
| **Router (önerilen, eşik 0.37)** | **%60.1** | **0.091 $** | 2.11 sn |
| Oracle (bu tasarımın üst sınırı) | %63.7 | 0.072 $ | |

Router, GPT-4o-mini ile aynı doğruluğu yaklaşık %8 daha düşük maliyetle sağlıyor ve
aynı sayıda soruyu rastgele göndermekten 1.0 puan daha doğru (`eval/router_analiz.py`). Eşik, dev setine bakılmadan
train setinde seçildi. Ayrıntılar: `results/final.csv`, `results/final_grafik.png`.

## Akış

```
soru → Qwen 1.5B → SQL doğrulama ─┬─ geçersiz ──────────────────────→ GPT-4o-mini
                                  │
                                  └─ geçerli → router ─┬─ risk düşük → Qwen'in cevabı
                                                       └─ risk yüksek → GPT-4o-mini
```

- **Doğrulama:** boş SQL, sözdizimi (sqlglot), yalnızca SELECT, şema ve çalıştırma kontrolü.
  Geçersiz SQL router'a sorulmadan büyük modele gider.
- **Router:** TF-IDF (karakter 2–5 gram) + lojistik regresyon. Soruya ve Qwen'in SQL'ine
  bakıp cevabın yanlış olma olasılığını tahmin eder. Olasılık eşiği (0.37) aşarsa soru
  büyük modele gider.

## Kurulum

Gerekenler: Python, [Docker Desktop](https://www.docker.com/products/docker-desktop/),
[Ollama](https://ollama.com), OpenAI API anahtarı. Komutlar Windows PowerShell içindir.

### 1) Veriyi indir (Docker'dan önce)

Proje klasöründe:

```powershell
git clone --depth 1 https://github.com/alibugra/TURSpider.git data/TURSpider
```

Veritabanları iki zip dosyası halinde gelir, bir kez açılmaları gerekir. PowerShell'in
`Expand-Archive` komutu Türkçe klasör adlarını bozabildiği için Python kullanılır:

```powershell
python -c "import zipfile, glob; [zipfile.ZipFile(z).extractall('data/TURSpider/database') for z in glob.glob('data/TURSpider/database/*.zip')]"
```

Sonunda yapı şöyle olmalı:

```
data/
└── TURSpider/
    ├── data/
    │   ├── train.csv
    │   └── dev.csv
    └── database/
        ├── araba_1/araba_1.sqlite
        ├── dünya_1/dünya_1.sqlite
        └── ...
```

Kontrol: `Test-Path data\TURSpider\database\araba_1\araba_1.sqlite` komutu `True` vermeli.

> Veri, servisi başlatmadan önce yerinde olmalı. Klasör yoksa Docker onu boş olarak
> oluşturur ve sonradan kopyalanan dosyalar iç içe klasörlere gidebilir.

### 2) Küçük modeli indir

Ollama açıkken:

```powershell
ollama pull qwen2.5-coder:1.5b
```

### 3) Ayar dosyasını oluştur

```powershell
Copy-Item .env.example .env
notepad .env
```

Açılan dosyada şu alanları doldur ve kaydet:

| Alan | Açıklama |
|---|---|
| `OPENAI_API_KEY` | OpenAI API anahtarı |
| `POSTGRES_USER` | veritabanı kullanıcı adı (örn. `textsql`) |
| `POSTGRES_PASSWORD` | yalnızca harf ve rakam (`@`, `:`, Türkçe karakter bağlantı adresini bozar) |
| `POSTGRES_DB` | veritabanı adı (örn. `textsql`) |
| `DATABASE_URL` | yalnızca servisi Docker dışında çalıştırırken kullanılır; kullanıcı, şifre ve veritabanı adı yukarıdakilerle aynı olmalı (port 5433) |

`.env` git'e yüklenmez, anahtarı kimseyle paylaşma.

### 4) Servisi başlat

```powershell
docker compose up -d --build
docker compose logs api --tail 5
```

`Application startup complete` görününce tarayıcıda **http://127.0.0.1:8000** adresini aç.
Portlar yalnızca bu bilgisayara açıktır (`127.0.0.1`), aynı ağdaki başkaları erişemez.

> Ollama modeli 5 dakika kullanılmayınca bellekten çıkarır. Ara sonrası ilk soru birkaç
> saniye daha uzun sürer, demodan önce bir ısınma sorusu sormak iyi olur.

Durdurmak için: `docker compose down` (sorgu kayıtları korunur).

## Servis

| Endpoint | Açıklama |
|---|---|
| `GET /` | arayüz |
| `POST /query` | soruyu SQL'e çevirir, çalıştırır, sonucu döner |
| `GET /stats` | toplam sorgu, büyük modele giden oran, maliyet, tahmini tasarruf |
| `GET /dbs` | veritabanı listesi |
| `GET /ornekler?db_id=...` | o veritabanı için örnek sorular (dev seti) |
| `GET /kur` | TCMB günlük dolar kuru (bir saatlik önbellek) |
| `GET /docs` | Swagger belgeleri |

Her sorgu PostgreSQL'deki `query_log` tablosuna kaydedilir (`db/init.sql`).

Örnek istek, `POST /query`:

```json
{"soru": "Kaç tane eyalet var?", "db_id": "seçmen_1"}
```

Yanıt:

```json
{
  "secim": "kucuk",
  "neden": "küçük modelin cevabı yeterli bulundu",
  "model": "qwen",
  "kucuk_sql": "SELECT count(DISTINCT eyalet) FROM ALAN_KODU_EYALET",
  "sql": "SELECT count(DISTINCT eyalet) FROM ALAN_KODU_EYALET",
  "onarildi": false,
  "router_olasilik": 0.149,
  "esik": 0.37,
  "gecerli": true,
  "ok": true,
  "rows": [[51]],
  "hata": null,
  "model_sure_sn": 1.115,
  "toplam_sure_sn": 1.195,
  "maliyet_usd": 0
}
```

## Deneyleri yeniden çalıştırma

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# ortak.py açılırken okunur, bu pencerede bir kez tanımlanır
$env:OPENAI_API_KEY = "anahtarın"

# bir modeli dev setinde çalıştır ve değerlendir
python calistir.py --model qwen --csv data/TURSpider/data/dev.csv --db-kok data/TURSpider/database
python eval/evaluate.py --log results/qwen_dev_tam.jsonl --db-kok data/TURSpider/database --detay results/qwen_dev_detay.csv

# temel sonuç tablosu ve oracle (ideal yönlendirici) analizi
python eval/baseline_tablo.py
python eval/oracle.py --kucuk results/qwen_dev_detay.csv --buyuk results/gpt4om_dev_detay.csv

# hata analizi, doğrulama ve türkçe ad onarımı
python eval/hata_analizi.py
python eval/dogrulama_analizi.py
python eval/onarim_kosu.py

# router verisi, eğitimi ve karşılaştırma
python router/veri.py
python router/tfidf.py
python router/karsilastir.py

# final tablo ve grafik
python eval/onarim_kosu.py results/qwen_train_tam.jsonl
python eval/sistem.py
python eval/final.py
python eval/router_analiz.py
python eval/final_grafik.py

# ek deney: türkçe karakter içermeyen sorular
python eval/ascii_veri.py
python calistir.py --model qwen --csv data/TURSpider/data/dev_ascii.csv --db-kok data/TURSpider/database --cikti results/qwen_dev_ascii_tam.jsonl
python eval/evaluate.py --log results/qwen_dev_ascii_tam.jsonl --db-kok data/TURSpider/database --detay results/qwen_dev_ascii_detay.csv
python eval/ascii_analiz.py
python eval/ascii_hata.py

# arayüzün öneri listesi (her sql için en kısa soru)
python eval/ornek_sec.py

# testler
pytest tests/test_dogrulama.py
python tests/uctan_uca.py   # servis açıkken
```

**Türkçe ad onarımı:** Qwen tablo ve sütun adlarındaki Türkçe karakterleri bozuyor
(`ülkedili` → `ulkedili`). `eval/ad_onarim.py` hatalı adı veritabanındaki en yakın adla
eşleştirir. Dev setinde geçersiz 446 SQL'in 211'ini çalışır hale getirdi, ama onarılan
SQL'lerin çoğu yine yanlış sonuç verdiği için final tasarımda kapalıdır
(`service/main.py` içinde `ONARIM = False`).

## Sınırlılıklar

- Cevaplanamayan sorular için ayrı bir yanıt türü yok; anlamsız bir soruda da geçerli ama
  ilgisiz bir SQL sonucu gösterilebiliyor.
- Router'ın AUC değeri yaklaşık 0.68; Qwen'in doğru cevaplarının bir kısmı da gereksiz
  yere büyük modele gidiyor (oracle ile aradaki fark).
- TURSpider soruları çeviri kaynaklı yazım ve anlatım hataları içeriyor.

## Klasörler

| Klasör | İçerik |
|---|---|
| `eval/` | SQL çalıştırma, değerlendirme, doğrulama, ad onarımı, final tablo ve grafik |
| `router/` | kural, TF-IDF + LR ve BERTurk router'ları, kayıtlı modeller, router verisi |
| `service/` | FastAPI servisi, arayüz (`arayuz.html`), PostgreSQL kaydı |
| `db/` | `query_log` tablosunun tanımı |
| `notebooks/` | veri keşfi ve BERTurk eğitimi (Colab) |
| `results/` | model logları, sonuç tabloları, grafikler |
| `tests/` | doğrulayıcı birim testleri ve uçtan uca servis testi |
| `docs/` | README görselleri |

## Veri lisansı

TURSpider ([github.com/alibugra/TURSpider](https://github.com/alibugra/TURSpider)) ve
TUR2SQL ([github.com/alibugra/TUR2SQL](https://github.com/alibugra/TUR2SQL))
CC BY 4.0 lisanslıdır. Döviz kuru TCMB'nin günlük gösterge kurlarından (`today.xml`)
kaynak gösterilerek alınır.