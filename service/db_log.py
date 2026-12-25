import os

import psycopg


def log_kaydet(kayit):
    """bir sorgu kaydını query_log tablosuna yazar"""
    sutunlar = ", ".join(kayit.keys())
    yer_tutucular = ", ".join(["%s"] * len(kayit))  # her değer için bir %s
    sorgu = f"INSERT INTO query_log ({sutunlar}) VALUES ({yer_tutucular})"
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:  # with bitince otomatik commit
        conn.execute(sorgu, list(kayit.values()))