import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "eval"))
from ad_onarim import adlari_onar
from dogrulama import dogrula


@pytest.fixture
def conn():
    """her test için bellekte küçük, türkçe adlı bir veritabanı"""
    c = sqlite3.connect(":memory:")
    c.execute('CREATE TABLE "ülke" ("Kod" TEXT, "İsim" TEXT, "Nüfus" INTEGER)')
    c.execute("INSERT INTO \"ülke\" VALUES ('TR', 'Türkiye', 85)")
    yield c
    c.close()


def test_dogru_sql(conn):
    gecti, kontrol, _ = dogrula(conn, "SELECT İsim FROM ülke")
    assert gecti and kontrol == "gecti"


def test_bos_sql(conn):
    gecti, kontrol, _ = dogrula(conn, "   ")
    assert not gecti and kontrol == "bos"


def test_sozdizimi_hatasi(conn):
    gecti, kontrol, _ = dogrula(conn, "SELECT (İsim FROM ülke")  # kapanmamış parantez
    assert not gecti and kontrol == "sozdizimi"


def test_kesik_sql(conn):
    # dün train'de çıkan durum: tırnağın ortasında kesilmiş sql
    gecti, kontrol, _ = dogrula(conn, "SELECT * FROM ülke WHERE İsim = 'Tür")
    assert not gecti and kontrol == "sozdizimi"


def test_drop_table(conn):
    gecti, kontrol, _ = dogrula(conn, "DROP TABLE ülke")
    assert not gecti and kontrol == "select_degil"


def test_olmayan_sutun(conn):
    gecti, kontrol, _ = dogrula(conn, "SELECT Başkent FROM ülke")  # tırnaksız, yoksa sqlite metin sanar
    assert not gecti and kontrol == "sema"


def test_ad_onarimi(conn):
    # qwen'in bozduğu adlar: ülke -> ulke, İsim -> Isim
    sql, gecti = adlari_onar(conn, "SELECT Isim FROM ulke")
    assert gecti and "ülke" in sql and "İsim" in sql