"""Tes untuk src/glosarium.py: isi glosarium dan pencarian istilah."""
from __future__ import annotations

import pytest

from src import glosarium

CONTOH = {
    "Alfa": "Huruf pertama, sering dipakai bersama beta.",
    "Beta": "Huruf kedua.",
    "Gamma": "Huruf ketiga, setelah beta.",
    "Café": "Contoh istilah beraksen.",
}


def test_glosarium_cukup_lengkap_dan_rapi():
    assert len(glosarium.GLOSARIUM) >= 10
    for istilah, arti in glosarium.GLOSARIUM.items():
        assert istilah.strip() == istilah and istilah
        assert len(arti) >= 20, istilah
        assert arti.endswith("."), istilah
    kunci = [glosarium.normalkan(k) for k in glosarium.GLOSARIUM]
    assert len(kunci) == len(set(kunci)), "ada istilah ganda (beda huruf besar saja)"


@pytest.mark.parametrize("istilah", ['TLE', 'SGP4', 'LEO'])
def test_istilah_penting_ada(istilah):
    assert istilah in glosarium.GLOSARIUM


def test_kueri_kosong_mengembalikan_semua_urut_abjad():
    hasil = glosarium.cari_istilah("  ", CONTOH)
    assert [k for k, _ in hasil] == ["Alfa", "Beta", "Café", "Gamma"]
    assert len(glosarium.cari_istilah("")) == len(glosarium.GLOSARIUM)


def test_cocok_di_nama_didahulukan():
    hasil = glosarium.cari_istilah("beta", CONTOH)
    assert [k for k, _ in hasil] == ["Beta", "Alfa", "Gamma"]


def test_tidak_peka_huruf_besar_dan_aksen():
    assert glosarium.cari_istilah("CAFE", CONTOH)[0][0] == "Café"
    assert glosarium.cari_istilah("café", CONTOH)[0][0] == "Café"
    pertama = 'TLE'
    assert glosarium.cari_istilah(pertama.upper())[0][0] == pertama


def test_tidak_ada_hasil():
    assert glosarium.cari_istilah("zzzz-tidak-ada", CONTOH) == []


def test_normalkan():
    assert glosarium.normalkan("  Café   Ünik ") == "cafe unik"
    assert glosarium.normalkan(None) == ""
