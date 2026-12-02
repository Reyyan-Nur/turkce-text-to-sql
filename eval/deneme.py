import sqlite3
from run_sql import run_sql   # dosya adı, fonksiyon adı

conn = sqlite3.connect(":memory:")

sonsuz = """
WITH RECURSIVE sayac(x) AS (
    SELECT 1
    UNION ALL
    SELECT x + 1 FROM sayac
)
SELECT count(*) FROM sayac
"""

print(run_sql(conn, "SELECT 1"))
print(run_sql(conn, sonsuz, 2))   # sınır: 2 saniye
conn.close()