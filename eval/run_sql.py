import sqlite3
import time

def run_sql(conn,sql, sure_siniri=10): #CONN db baglantısı,dışardan alınır. aynı baglantıyla birkaç sorgu çalıştırabilir.
    baslangic_=time.monotonic() # başlangıç zamanını alır, her sorguda sıfırdan başlar

    #zaman asimi sonsuz donguye giren işlemi durdurur.
    def sure_kontrol():
        gecen_sure=time.monotonic()-baslangic_ # geçen süreyi hesapla
        if gecen_sure>sure_siniri:
            return 1 #kes 
        return 0 #devam et
    #deneme.pydaki sayac bunu test ediyor. 
    conn.set_progress_handler(sure_kontrol, 1000) # her 1000 talimatta bir sure_kontrol fonksiyonunu çağır

    try:
        cursor=conn.execute(sql) # 1) sql'i çalıştır
        rows= cursor.fetchall()  # 2) kalan bütün satırları al
        return {"ok": True, "rows": rows, "error": None}

    except sqlite3.Error as e: #hata çıkarsa sonrakine geçiliyor.
        return {"ok": False, "rows": None, "error": str(e)}
    
""" 
#deneme veritabanı oluşturma ve tablo ekleme  

conn = sqlite3.connect("deneme.db") 
conn.execute("DROP TABLE IF EXISTS ogrenci") # eğer ogrenci tablosu varsa sil
conn.execute("CREATE TABLE ogrenci(ad TEXT, yas INTEGER)")
conn.execute("INSERT INTO ogrenci VALUES ('Ali', 20), ('Ece', 22)")

conn.commit() # değişiklikleri kaydet

print(run_sql(conn, "SELECT ad FROM ogrenci"))
print(run_sql(conn, "SELECT yas FROM ogrenci"))

conn.close() """


""" #salt okunur açma

conn = sqlite3.connect("file:deneme.db?mode=ro", uri=True) #ro=salt okunur modda aç

print(run_sql(conn, "SELECT * FROM ogrenci"))
print(run_sql(conn, "DELETE FROM ogrenci"))

conn.close() """
