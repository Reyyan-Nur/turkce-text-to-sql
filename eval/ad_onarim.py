import difflib
import re

from dogrulama import dogrula

TR = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def sade(ad):
    """karşılaştırma için sadeleştir: türkçe karakter -> latin, küçük harf, alt çizgisiz"""
    return ad.translate(TR).lower().replace("_", "").replace("sh", "s")


def gercek_adlar(conn):
    """veritabanındaki tüm tablo ve sütun adları"""
    tablolar = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    sutunlar = set()
    for t in tablolar:
        sutunlar.update(r[1] for r in conn.execute(f'PRAGMA table_info("{t}")'))
    return tablolar, sorted(sutunlar)


def en_yakin(ad, adaylar):
    """sadeleşmiş hali aynı ya da çok benzeyen gerçek adı bulur, yoksa None"""
    sozluk = {sade(a): a for a in adaylar}
    hedef = sade(ad)
    if hedef in sozluk:
        return sozluk[hedef]
    yakin = difflib.get_close_matches(hedef, sozluk.keys(), n=1, cutoff=0.8)
    return sozluk[yakin[0]] if yakin else None


def adlari_onar(conn, sql, en_fazla=5):
    """şema hatası veren adları gerçek adlarla değiştirir: (yeni sql, doğrulamadan geçti mi)"""
    tablolar, sutunlar = gercek_adlar(conn)
    for _ in range(en_fazla):
        gecti, kontrol, mesaj = dogrula(conn, sql)
        if gecti or kontrol != "sema":
            return sql, gecti
        m = re.search(r"no such (table|column): (\S+)", mesaj)
        if not m:
            return sql, False
        tur, yanlis = m.group(1), m.group(2).split(".")[-1]  # "ks.sharkıcı_no" -> "sharkıcı_no"
        dogru_ad = en_yakin(yanlis, tablolar if tur == "table" else sutunlar)
        if dogru_ad is None:
            return sql, False  # benzeyen ad yok, onarılamaz
        sql = re.sub(rf"(?<!\w){re.escape(yanlis)}(?!\w)", f'"{dogru_ad}"', sql)
    gecti, _, _ = dogrula(conn, sql)
    return sql, gecti