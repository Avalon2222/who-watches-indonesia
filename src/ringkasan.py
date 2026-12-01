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


def temuan_cepat(df_lewat: pd.DataFrame, jam: float) -> list[str]:
    """Kalimat temuan singkat dari lintasan: negara asing teratas, porsi militer, misi terbanyak, satelit tersering.

    Satelit Indonesia tidak ikut dihitung sebagai "asing". Data kosong menghasilkan list kosong.
    """
    if df_lewat.empty or not jam > 0:
        return []
    asing = df_lewat[df_lewat["kelompok"] != "Indonesia"]
    if asing.empty:
        return []
    kalimat = []
    per_negara = asing.groupby("negara")["jumlah_lintasan"].sum().sort_values(ascending=False, kind="mergesort")
    total = per_negara.sum()
    kalimat.append(f"{per_negara.index[0]} mencatat {int(per_negara.iloc[0])} lintasan dalam {jam:g} jam, "
                   f"{per_negara.iloc[0] / total * 100:.0f}% dari semua lintasan satelit asing.")
    militer = asing.loc[asing["operator"] == "Militer", "jumlah_lintasan"].sum()
    kalimat.append(f"{militer / total * 100:.0f}% lintasan asing berasal dari satelit militer.")
    misi = asing.groupby("misi")["jumlah_lintasan"].sum().sort_values(ascending=False, kind="mergesort")
    kalimat.append(f"Misi yang paling sering lewat: {str(misi.index[0]).lower()}.")
    if "nama" in asing.columns:
        sering = asing.sort_values(["jumlah_lintasan", "nama"], ascending=[False, True], kind="mergesort").iloc[0]
        kalimat.append(f"Satelit paling sering lewat: {sering['nama']} ({sering['negara']}), {int(sering['jumlah_lintasan'])} kali.")
    return kalimat
