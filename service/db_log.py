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
               SUM (onarildi::int),
               SUM(maliyet_usd),
               AVG(maliyet_usd),
               AVG(sure_ms)
              
        FROM query_log
    """
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        satir = conn.execute(sorgu).fetchone()
    return {
        "toplam_sorgu": satir[0],
        "buyuk_orani": round(float(satir[1] or 0) * 100, 1),
        "onarim_sayisi": satir[2] or 0,
        "toplam_maliyet_usd": satir[3] or 0,
        "ort_maliyet_usd": satir[4] or 0,
        "ort_sure_ms": round(float(satir[5] or 0), 1),
    }