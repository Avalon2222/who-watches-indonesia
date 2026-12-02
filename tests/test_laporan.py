"""Tes src/laporan.py: cek kualitas, laporan Markdown, teks bagikan."""
import pandas as pd

from src import laporan
from tests.test_ringkasan import _lewat


def _idx(hasil: pd.DataFrame) -> pd.DataFrame:
    return hasil.set_index("pemeriksaan")


def _katalog() -> pd.DataFrame:
    return pd.DataFrame({
        "norad": [1, 2, 3, 4],
        "nama": ["SAT-1", "SAT-2", "SAT-3", "SAT-4"],
        "inklinasi_deg": [97.5, 53.0, 0.1, 55.0],
        "periode_menit": [95.0, 101.0, 1436.0, 718.0],
        "epoch": pd.to_datetime(["2026-11-01", "2026-11-01", "2026-10-31", "2026-11-02"], utc=True),
        "negara": ["Tiongkok", "Amerika Serikat", "Indonesia", "Rusia"],
        "kelompok": ["Militer asing", "Pengintai sipil & komersial asing", "Indonesia", "Militer asing"],
    })


def test_cek_kualitas_katalog_bersih():
    hasil = _idx(laporan.cek_kualitas(_katalog(), pd.Timestamp("2026-11-03", tz="UTC")))
    assert hasil.loc["Jumlah satelit", "nilai"] == "4"
    assert (hasil["status"] == "ok").all()
    assert hasil.loc["TLE lebih tua dari 30 hari", "nilai"] == "0 (0%)"


def test_cek_kualitas_menangkap_masalah():
    df = _katalog()
    df.loc[1, "norad"] = 1
    df.loc[2, "nama"] = " "
    df.loc[3, "inklinasi_deg"] = 190.0
    df.loc[0, "periode_menit"] = 0.0
    df.loc[0, "epoch"] = pd.Timestamp("2026-01-01", tz="UTC")
    df.loc[3, "kelompok"] = "Belum terkatalog"
    hasil = _idx(laporan.cek_kualitas(df, pd.Timestamp("2026-11-03", tz="UTC")))
    assert hasil.loc["NORAD ganda", "nilai"] == "1"
    assert hasil.loc["Nama kosong", "status"] == "perhatian"
    assert hasil.loc["Inklinasi kosong atau di luar 0–180°", "nilai"] == "1"
    assert hasil.loc["Periode orbit kosong atau ≤ 0", "nilai"] == "1"
    assert hasil.loc["TLE lebih tua dari 30 hari", "nilai"] == "1 (25%)" and hasil.loc["TLE lebih tua dari 30 hari", "status"] == "perhatian"
    assert hasil.loc["Belum terkatalog di GCAT", "status"] == "perhatian"


def test_cek_kualitas_kosong():
    hasil = laporan.cek_kualitas(_katalog().iloc[0:0])
    assert len(hasil) == 1 and hasil.iloc[0]["status"] == "perhatian"


def test_laporan_markdown_lengkap():
    df = _lewat().assign(nama=["A", "B", "C", "D"])
    teks = laporan.laporan_markdown(df, 24)
    assert teks.startswith("# Who Watches Indonesia: lintasan satelit pengamat dalam 24 jam")
    assert "Satelit melintas: **4** dengan **14** lintasan" in teks
    assert "Satelit asing: **3**; satelit Indonesia: **1**" in teks
    assert "| Tiongkok | 2 | 7 |" in teks
    assert "| Militer asing | 2 | 8 |" in teks
    assert "| A | Tiongkok | Pencitraan optik | 5 |" in teks


def test_laporan_markdown_kosong():
    assert "Tidak ada satelit" in laporan.laporan_markdown(_lewat().iloc[0:0], 12)


def test_teks_bagikan_lengkap_dan_dipotong():
    teks = laporan.teks_bagikan(_lewat(), 24)
    assert teks.startswith("Who Watches Indonesia: 4 satelit pengamat melintas di atas Indonesia dalam 24 jam (14 lintasan)")
    assert "3 di antaranya asing dan 2 milik militer. Terbanyak: Tiongkok." in teks
    assert teks.endswith("#satelit #OSINT") and len(teks) <= 280
    pendek = laporan.teks_bagikan(_lewat(), 24, batas=50)
    assert len(pendek) <= 50 and pendek.endswith("…")


def test_teks_bagikan_kosong():
    assert "tidak ada satelit pengamat" in laporan.teks_bagikan(_lewat().iloc[0:0], 6)
