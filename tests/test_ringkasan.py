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
