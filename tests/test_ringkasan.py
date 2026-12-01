"""Uji tabel dan kalimat ringkas di src/ringkasan.py."""

import pandas as pd
import pytest

from src import ringkasan


def test_sebaran_orbit_urut_dari_rendah_ke_tinggi():
    df = pd.DataFrame({
        "jenis_orbit": ["GEO", "LEO", "LEO", "MEO", None],
        "periode_menit": [1436.0, 95.0, 101.0, 718.0, None],
        "inklinasi_deg": [0.1, 97.5, 53.0, 55.0, None],
    })
    hasil = ringkasan.sebaran_orbit(df)
    assert list(hasil["jenis_orbit"]) == ["LEO", "MEO", "GEO", "Tidak diketahui"]
    leo = hasil.iloc[0]
    assert leo["satelit"] == 2 and leo["persen"] == pytest.approx(40.0)
    assert leo["periode_median"] == pytest.approx(98.0)
    assert hasil["satelit"].sum() == 5


def test_sebaran_orbit_kosong():
    assert ringkasan.sebaran_orbit(pd.DataFrame(columns=["jenis_orbit", "periode_menit", "inklinasi_deg"])).empty


def _lewat() -> pd.DataFrame:
    return pd.DataFrame({
        "norad": [1, 2, 3, 4],
        "negara": ["Tiongkok", "Tiongkok", "Amerika Serikat", "Indonesia"],
        "kelompok": ["Militer asing", "Pengintai sipil & komersial asing", "Militer asing", "Indonesia"],
        "operator": ["Militer", "Komersial", "Militer", "Pemerintah sipil"],
        "misi": ["Pencitraan optik", "Pencitraan radar", "Intai sinyal", "Pencitraan optik"],
        "jumlah_lintasan": [5, 2, 3, 4],
        "menit_di_atas": [40.0, 8.0, 24.0, 30.0],
    })


def test_bandingkan_negara_berdampingan():
    hasil = ringkasan.bandingkan_negara(_lewat(), "Tiongkok", "Amerika Serikat", jam=24).set_index("metrik")
    assert hasil.loc["Satelit yang melintas", "Tiongkok"] == "2"
    assert hasil.loc["…di antaranya militer", "Tiongkok"] == "1"
    assert hasil.loc["Lintasan", "Amerika Serikat"] == "3"
    assert hasil.loc["Menit-satelit per jam", "Tiongkok"] == "2.0"
    assert hasil.loc["Misi utama", "Tiongkok"] == "Pencitraan optik"


def test_bandingkan_negara_tanpa_lintasan_dan_jam_nol():
    hasil = ringkasan.bandingkan_negara(_lewat(), "Tiongkok", "Prancis", jam=12).set_index("metrik")
    assert hasil.loc["Lintasan", "Prancis"] == "0" and hasil.loc["Misi utama", "Prancis"] == "-"
    with pytest.raises(ValueError):
        ringkasan.bandingkan_negara(_lewat(), "Tiongkok", "Prancis", jam=0)


def test_temuan_cepat_tanpa_satelit_indonesia():
    lewat = _lewat().assign(nama=["YAOGAN-1", "JILIN-1", "USA 1", "LAPAN-A2"])
    kalimat = ringkasan.temuan_cepat(lewat, 24)
    # Total lintasan asing = 5 + 2 + 3 = 10; lintasan LAPAN-A2 tidak ikut.
    assert kalimat[0] == "Tiongkok mencatat 7 lintasan dalam 24 jam, 70% dari semua lintasan satelit asing."
    assert kalimat[1] == "80% lintasan asing berasal dari satelit militer."
    assert kalimat[2] == "Misi yang paling sering lewat: pencitraan optik."
    assert kalimat[3] == "Satelit paling sering lewat: YAOGAN-1 (Tiongkok), 5 kali."


def test_temuan_cepat_kosong():
    assert ringkasan.temuan_cepat(_lewat().iloc[0:0], 24) == []
    assert ringkasan.temuan_cepat(_lewat()[_lewat()["negara"] == "Indonesia"], 24) == []
