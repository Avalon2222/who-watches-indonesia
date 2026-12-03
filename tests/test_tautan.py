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


def test_format_nilai():
    assert tautan.format_nilai(["AD", "AL"]) == "AD,AL"
    assert tautan.format_nilai((2010, 2020)) == "2010..2020"
    assert tautan.format_nilai((-1, 10)) == "-1..10"
    assert tautan.format_nilai(2.50) == "2.5"
    assert tautan.format_nilai([250, 500]) == "250,500"
    assert tautan.format_nilai(True) == "1" and tautan.format_nilai(False) == "0"


def test_buat_params_melewati_nilai_bawaan():
    nilai = {"m": ["AL", "AD"], "t": (2010, 2025), "k": 2.5}
    bawaan = {"m": ["AD", "AL"], "t": (2000, 2025), "k": 2.5}
    assert tautan.buat_params(nilai, bawaan) == {"t": "2010..2025"}


def test_buat_params_daftar_kosong_tetap_ditulis():
    assert tautan.buat_params({"m": []}, {"m": ["AD"]}) == {"m": ""}


def test_bolak_balik_buat_lalu_baca():
    nilai = {"m": ["AU", "AD"], "t": (2012, 2018), "n": 7}
    p = tautan.buat_params(nilai, {})
    assert tautan.baca_daftar(p, "m", PILIHAN, PILIHAN) == ["AU", "AD"]
    assert tautan.baca_rentang(p, "t", 2000, 2025, (2000, 2025)) == (2012, 2018)
    assert tautan.baca_angka(p, "n", 0, 10, 5) == 7


def test_terapkan_hanya_kunci_yang_dikelola():
    params = {"m": "AD", "lain": "x", "t": "2000..2025"}
    berubah = tautan.terapkan(params, {"m": "AL"}, ["m", "t"])
    assert berubah is True
    assert params == {"m": "AL", "lain": "x"}


def test_terapkan_tanpa_perubahan():
    params = {"m": "AL"}
    assert tautan.terapkan(params, {"m": "AL"}, ["m", "t"]) is False
    assert params == {"m": "AL"}


def test_bolak_balik_saklar():
    p = tautan.buat_params({"s": True}, {"s": False})
    assert p == {"s": "1"}
    assert tautan.baca_saklar(p, "s", False) is True
