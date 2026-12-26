import sqlglot
from sqlglot import exp

from run_sql import run_sql

# izin verilen sorgu türleri: select ve küme işlemleri (union, intersect, except)
SORGU_TIPLERI = (exp.Select, exp.Union, exp.Intersect, exp.Except)


def dogrula(conn, sql):
    """sql'i ucuzdan pahalıya kontrol eder: (geçti mi, kaldığı kontrol, hata mesajı)"""
    if not sql or not sql.strip():
        return False, "bos", ""

    try:
        ifade = sqlglot.parse_one(sql, read="sqlite")
    except sqlglot.errors.SqlglotError as e:  # ParseError ve TokenError ikisi de bunun alt türü
        return False, "sozdizimi", str(e)

    if not isinstance(ifade, SORGU_TIPLERI):
        return False, "select_degil", type(ifade).__name__

    sonuc = run_sql(conn, sql)
    if not sonuc["ok"]:
        hata = str(sonuc["error"])
        if "no such column" in hata or "no such table" in hata:
            return False, "sema", hata  # olmayan tablo ya da sütun
        return False, "calistirma", hata  # diğer çalışma hataları, zaman aşımı dahil

    return True, "gecti", ""