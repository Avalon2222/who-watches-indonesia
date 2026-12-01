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


def bandingkan_negara(df_lewat: pd.DataFrame, negara_a: str, negara_b: str, jam: float) -> pd.DataFrame:
    """Dua negara berdampingan: satelit yang melintas, yang militer, lintasan, menit per jam, misi utama.

    ``df_lewat`` = satelit yang tercatat melintas (kolom norad, negara, operator, misi, jumlah_lintasan,
    menit_di_atas). Negara tanpa lintasan tetap muncul dengan angka 0 dan "-". ``jam`` harus positif.
    """
    if not jam > 0:
        raise ValueError("jam harus lebih dari 0")
    metrik = ["Satelit yang melintas", "…di antaranya militer", "Lintasan", "Menit-satelit per jam", "Misi utama"]
    kolom = {}
    for negara in (negara_a, negara_b):
        bagian = df_lewat[df_lewat["negara"] == negara]
        misi = bagian.groupby("misi")["jumlah_lintasan"].sum().sort_values(ascending=False, kind="mergesort")
        kolom[negara] = [
            int(bagian["norad"].nunique()),
            int(bagian.loc[bagian["operator"] == "Militer", "norad"].nunique()),
            int(bagian["jumlah_lintasan"].sum()),
            f"{bagian['menit_di_atas'].sum() / jam:.1f}",
            str(misi.index[0]) if len(misi) else "-",
        ]
    return pd.DataFrame(kolom, index=metrik).astype(str).rename_axis("metrik").reset_index()
