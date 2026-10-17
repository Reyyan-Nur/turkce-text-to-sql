# Maliyet Duyarlı Türkçe Text-to-SQL

Türkçe doğal dil sorularını SQL'e çeviren, soruyu zorluğuna göre
küçük/büyük modele yönlendiren bir sistem.

## Veri
Veri dosyaları repoda yoktur. `data/` klasörüne şunlar indirilmelidir:
- TURSpider: https://huggingface.co/datasets/AliBugra/TURSpider
- Spider veritabanları: https://yale-lily.github.io/spider
- TUR2SQL: https://github.com/alibugra/TUR2SQL

## Klasörler
- `notebooks/` – veri keşfi ve deneyler
- `eval/` – değerlendirme betikleri
- `router/` – zorluk sınıflandırıcı
- `service/` – API servisi
- `results/` – sonuçlar