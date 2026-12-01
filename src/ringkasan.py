"""
ringkasan.py - Tabel dan kalimat ringkas dari hasil klasifikasi dan hitungan lintasan.

Fungsi di sini murni pandas (tanpa Streamlit dan tanpa propagasi orbit), sehingga mudah diuji.
"""

from __future__ import annotations

import pandas as pd

URUTAN_ORBIT = ["LEO", "MEO", "HEO/MEO tinggi", "GSO", "GSO miring", "GEO", "Tidak diketahui"]


def sebaran_orbit(df: pd.DataFrame) -> pd.DataFrame:
    """Jumlah satelit per jenis orbit, persennya, serta periode dan inklinasi median.

    Urutan baris dari orbit terendah ke tertinggi; jenis orbit kosong dihitung sebagai "Tidak diketahui".
    """
    kolom = ["jenis_orbit", "satelit", "persen", "periode_median", "inklinasi_median"]
    if df.empty:
        return pd.DataFrame(columns=kolom)
    jenis = df["jenis_orbit"].fillna("Tidak diketahui").astype(str)
    grup = df.assign(jenis_orbit=jenis).groupby("jenis_orbit")
    hasil = pd.DataFrame({
        "satelit": grup.size(),
        "periode_median": grup["periode_menit"].median().round(1),
        "inklinasi_median": grup["inklinasi_deg"].median().round(1),
    }).reset_index()
    hasil["persen"] = (hasil["satelit"] / len(df) * 100).round(1)
    urutan = {nama: i for i, nama in enumerate(URUTAN_ORBIT)}
    hasil = hasil.sort_values("jenis_orbit", key=lambda s: s.map(urutan).fillna(len(urutan)), kind="mergesort")
    return hasil.reset_index(drop=True)[kolom]
