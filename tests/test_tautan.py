"""Tes untuk src/tautan.py: membaca filter dari query params."""
from __future__ import annotations

from src import tautan

PILIHAN = ["AD", "AL", "AU", "Gabungan"]


def test_baca_pilihan():
    assert tautan.baca_pilihan({"m": "al"}, "m", PILIHAN, "AD") == "AL"
    assert tautan.baca_pilihan({"m": ["AD", " gabungan "]}, "m", PILIHAN, "AD") == "Gabungan"
    assert tautan.baca_pilihan({"m": "XX"}, "m", PILIHAN, "AD") == "AD"
    assert tautan.baca_pilihan({"m": ""}, "m", PILIHAN, "AD") == "AD"
    assert tautan.baca_pilihan({}, "m", PILIHAN, "AD") == "AD"


def test_baca_pilihan_angka_sebagai_pilihan():
    assert tautan.baca_pilihan({"j": "30"}, "j", [7, 30], 7) == 30


def test_baca_daftar():
    assert tautan.baca_daftar({"m": "au,AD,au"}, "m", PILIHAN, PILIHAN) == ["AU", "AD"]
    assert tautan.baca_daftar({"m": "AU,XX"}, "m", PILIHAN, PILIHAN) == ["AU"]
    assert tautan.baca_daftar({}, "m", PILIHAN, ["AD"]) == ["AD"]
    assert tautan.baca_daftar({"m": "XX,YY"}, "m", PILIHAN, ["AD"]) == ["AD"]
    assert tautan.baca_daftar({"m": ""}, "m", PILIHAN, ["AD"]) == []


def test_baca_daftar_tidak_mengubah_bawaan():
    bawaan = ["AD"]
    hasil = tautan.baca_daftar({}, "m", PILIHAN, bawaan)
    hasil.append("AL")
    assert bawaan == ["AD"]


def test_baca_angka_dijepit_dan_tipe_ikut_bawaan():
    assert tautan.baca_angka({"n": "12"}, "n", 3, 10, 5) == 10
    assert tautan.baca_angka({"n": "-4"}, "n", 3, 10, 5) == 3
    assert tautan.baca_angka({"n": "6.6"}, "n", 3, 10, 5) == 7
    assert isinstance(tautan.baca_angka({"n": "6.6"}, "n", 3, 10, 5), int)
    assert tautan.baca_angka({"n": "4.25"}, "n", 2.5, 6.0, 2.5) == 4.25


def test_baca_angka_nilai_rusak_kembali_ke_bawaan():
    for rusak in ["abc", "", "nan", "inf"]:
        assert tautan.baca_angka({"n": rusak}, "n", 0, 10, 5) == 5


def test_baca_rentang():
    assert tautan.baca_rentang({"t": "2010..2020"}, "t", 2000, 2025, (2000, 2025)) == (2010, 2020)
    assert tautan.baca_rentang({"t": "2020..2010"}, "t", 2000, 2025, (2000, 2025)) == (2010, 2020)
    assert tautan.baca_rentang({"t": "1990..2100"}, "t", 2000, 2025, (2000, 2025)) == (2000, 2025)
    assert tautan.baca_rentang({"t": "-5..10"}, "t", -10, 40, (-1, 10)) == (-5, 10)


def test_baca_rentang_rusak_kembali_ke_bawaan():
    for rusak in ["2010", "a..b", "2010..", ""]:
        assert tautan.baca_rentang({"t": rusak}, "t", 2000, 2025, (2000, 2025)) == (2000, 2025)


def test_baca_saklar():
    assert tautan.baca_saklar({"s": "1"}, "s", False) is True
    assert tautan.baca_saklar({"s": "Tidak"}, "s", True) is False
    assert tautan.baca_saklar({"s": "mungkin"}, "s", True) is True
    assert tautan.baca_saklar({}, "s", False) is False
