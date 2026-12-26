import os

import psycopg


def log_kaydet(kayit):
    """bir sorgu kaydını query_log tablosuna yazar"""
    sutunlar = ", ".join(kayit.keys())
    yer_tutucular = ", ".join(["%s"] * len(kayit))  # her değer için bir %s
    sorgu = f"INSERT INTO query_log ({sutunlar}) VALUES ({yer_tutucular})"
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:  # with bitince otomatik commit
        conn.execute(sorgu, list(kayit.values()))


def istatistik():
    """query_log tablosunun özeti"""
    sorgu = """
        SELECT COUNT(*),
               AVG((secim = 'buyuk')::int),
               SUM(onarildi::int),
               SUM(maliyet_usd),
               AVG(maliyet_usd),
               AVG(sure_ms),
               AVG(maliyet_usd) FILTER (WHERE model = 'gpt4om')
        FROM query_log
    """
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        satir = conn.execute(sorgu).fetchone()

    toplam_sorgu = satir[0]
    toplam_maliyet = satir[3] or 0
    tahmini_gpt = (satir[6] or 0) * toplam_sorgu  # hepsi gpt'ye gitseydi: gpt'nin ortalama maliyeti x soru sayısı
    tasarruf = 100 * (1 - toplam_maliyet / tahmini_gpt) if tahmini_gpt else 0
    return {
        "toplam_sorgu": toplam_sorgu,
        "buyuk_orani": round(float(satir[1] or 0) * 100, 1),
        "onarim_sayisi": satir[2] or 0,
        "toplam_maliyet_usd": toplam_maliyet,
        "ort_maliyet_usd": satir[4] or 0,
        "ort_sure_ms": round(float(satir[5] or 0), 1),
        "tahmini_gpt_maliyet_usd": tahmini_gpt,
        "tasarruf_yuzde": round(tasarruf, 1),
    }