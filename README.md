# Maliyet Duyarlı Türkçe Text-to-SQL

Türkçe doğal dil sorularını SQL'e çeviren ve maliyeti düşürmek için önce küçük,
yerel bir modeli kullanan sistem. Küçük modelin cevabı geçersiz ya da riskliyse
soru büyük modele aktarılır.

- **Küçük model:** Qwen2.5-Coder 1.5B (Ollama ile yerel, ücretsiz)
- **Büyük model:** GPT-4o-mini (OpenAI API)
- **Veri seti:** TURSpider (Spider'ın Türkçe çevirisi)

## Akış

```
soru → Qwen → SQL doğrulama → geçersiz → Türkçe ad onarımı → hâlâ geçersiz → GPT-4o-mini
                            ↘ geçerli ←──────────────────── geçerli
                                ↓
                  router (TF-IDF + LR): risk düşük → Qwen'in cevabı
                                        risk yüksek → GPT-4o-mini
```

- **Doğrulama:** boş SQL, sözdizimi (sqlglot), yalnızca SELECT, şema ve çalıştırma kontrolü
- **Ad onarımı:** Qwen Türkçe karakterleri bozuyor (`ülkedili` → `ulkedili`). Hata
  mesajındaki adı veritabanındaki gerçek adla eşleştirir, model çağrısı yapmaz.
- **Router:** Soruya ve Qwen'in SQL'ine bakıp cevabın yanlış olma olasılığını tahmin eder.

## Kurulum

Gerekenler: Docker Desktop, [Ollama](https://ollama.com), OpenAI API anahtarı.

```bash
# 1) küçük modeli indir (ollama açık olmalı)
ollama pull qwen2.5-coder:1.5b

# 2) ayar dosyası: .env.example'ı .env olarak kopyala, anahtarı ve şifreyi doldur
cp .env.example .env

# 3) servisi ve veritabanını başlat
docker compose up -d --build
```

Servis `http://127.0.0.1:8000/docs` adresinde açılır. Sorgu kayıtları PostgreSQL'deki
`query_log` tablosuna yazılır.

## Örnek istek ve yanıt

`POST /query`

```json
{"soru": "Kaç tane eyalet var?", "db_id": "seçmen_1"}
```

```json
{
  "secim": "kucuk",
  "neden": "küçük modelin cevabı yeterli bulundu",
  "model": "qwen",
  "kucuk_sql": "SELECT count(DISTINCT eyalet) FROM ALAN_KODU_EYALET",
  "sql": "SELECT count(DISTINCT eyalet) FROM ALAN_KODU_EYALET",
  "onarildi": false,
  "router_olasilik": 0.149,
  "gecerli": true,
  "ok": true,
  "rows": [[51]],
  "hata": null,
  "model_sure_sn": 1.115,
  "toplam_sure_sn": 1.195,
  "maliyet_usd": 0
}
```

`GET /stats`: toplam sorgu, büyük modele giden oran, onarım sayısı, toplam ve ortalama
maliyet, ortalama süre.

## Veri

Veri dosyaları repoda yoktur. `data/` klasörüne indirilmelidir:

- TURSpider (sorular ve veritabanları): https://huggingface.co/datasets/AliBugra/TURSpider
  → `data/TURSpider/data/` ve `data/TURSpider/database/<db>/<db>.sqlite`
- TUR2SQL: https://github.com/alibugra/TUR2SQL → `data/TUR2SQL/`

İki veri seti de CC BY 4.0 lisanslıdır.

## Deneyleri yeniden çalıştırma

```bash
python -m venv .venv
.venv\Scripts\activate          # windows
pip install -r requirements.txt

# bir modeli dev setinde çalıştır ve değerlendir
python calistir.py --model qwen --csv data/TURSpider/data/dev.csv --db-kok data/TURSpider/database
python eval/evaluate.py --log results/qwen_dev_tam.jsonl --db-kok data/TURSpider/database --detay results/qwen_dev_detay.csv

# router verisi, eğitimi ve karşılaştırma
python router/veri.py
python router/tfidf.py
python router/karsilastir.py

# uçtan uca servis testi (servis açıkken)
python tests/uctan_uca.py
```

## Klasörler

| Klasör | İçerik |
|---|---|
| `eval/` | SQL çalıştırma, değerlendirme, doğrulama, ad onarımı, analiz betikleri |
| `router/` | kural, TF-IDF + LR ve BERTurk router'ları, kayıtlı model |
| `service/` | FastAPI servisi ve PostgreSQL kaydı |
| `db/` | `query_log` tablosunun tanımı |
| `notebooks/` | veri keşfi ve BERTurk eğitimi (Colab) |
| `results/` | model logları, sonuç tabloları, grafikler |
| `tests/` | uçtan uca servis testi |