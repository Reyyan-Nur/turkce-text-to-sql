# normal ve ascii sorularla qwen sonuçlarını soru soru karşılaştırır
import pandas as pd
from scipy.stats import binomtest

normal = pd.read_csv("results/qwen_dev_detay.csv").set_index("soru_id")["dogru"].astype(bool)
ascii_ = pd.read_csv("results/qwen_dev_ascii_detay.csv").set_index("soru_id")["dogru"].astype(bool)

kaybedilen = int((normal & ~ascii_).sum())  # normalde doğru, ascii'de yanlış
kazanilan = int((~normal & ascii_).sum())  # normalde yanlış, ascii'de doğru
p = binomtest(min(kaybedilen, kazanilan), kaybedilen + kazanilan, 0.5).pvalue  # mcnemar kesin testi

print("kaybedilen:", kaybedilen)
print("kazanılan :", kazanilan)
print("p değeri  :", round(p, 4))
