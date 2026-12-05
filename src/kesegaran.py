"""Seberapa segar data yang sedang dilihat: tanggal terakhir, umur, dan status per dataset.

Semua fungsi di sini murni (tanpa Streamlit) supaya mudah dites. ``app.py`` cukup menyusun daftar
dataset lewat :func:`ringkas_dataset`, lalu menampilkan :func:`teks_lencana` di sidebar dan
:func:`tabel_kesegaran` di tab penjelasan.
"""

from __future__ import annotations

import math

import pandas as pd

BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]

# Batas umur (dalam hari) sebelum data dianggap "agak lama" lalu "lama", per irama pembaruan.
IRAMA = {
    "langsung": (0.5, 2),
    "harian": (2, 7),
    "mingguan": (9, 21),
    "bulanan": (35, 90),
    "kuartalan": (100, 200),
    "tahunan": (400, 800),
    "statis": None,
}

STATUS = {
    "segar": "🟢 segar",
    "agak lama": "🟡 agak lama",
    "lama": "🔴 lama",
    "statis": "⚪ arsip tetap",
    "kosong": "⚪ tanpa tanggal",
}


def ke_waktu(nilai, jenis: str = "tanggal") -> pd.Series:
    """Ubah kolom tanggal/teks/tahun menjadi ``datetime64`` tanpa zona waktu (UTC).

    ``jenis="tahun"`` membaca angka tahun dan menaruhnya di 31 Desember tahun itu, karena angka
    tahunan baru lengkap di akhir tahun. ``jenis="kuartal"`` membaca teks seperti ``"2026Q3"`` dan
    menaruhnya di hari terakhir kuartal itu. Nilai yang tidak terbaca menjadi ``NaT``.
    """
    seri = pd.Series(nilai)
    if jenis == "kuartal":
        teks = seri.astype("string").str.strip().str.upper()
        cocok = teks.str.fullmatch(r"\d{4}Q[1-4]").fillna(False).astype(bool)
        hasil = pd.Series(pd.NaT, index=seri.index, dtype="datetime64[ns]")
        if cocok.any():
            akhir = pd.PeriodIndex(teks[cocok].tolist(), freq="Q").end_time.normalize()
            hasil[cocok] = akhir.astype("datetime64[ns]").to_numpy()
        return hasil
    if jenis == "tahun":
        tahun = pd.to_numeric(seri, errors="coerce")
        tahun = tahun.where((tahun >= 1) & (tahun <= 9999))
        return pd.to_datetime(
            {"year": tahun, "month": 12, "day": 31}, errors="coerce"
        ) if len(tahun) else pd.Series([], dtype="datetime64[ns]")
    if not pd.api.types.is_datetime64_any_dtype(seri):
        seri = pd.to_datetime(seri, errors="coerce", utc=True, format="mixed")
    if getattr(seri.dt, "tz", None) is not None:
        seri = seri.dt.tz_convert("UTC").dt.tz_localize(None)
    return seri


def tanggal_terakhir(nilai, jenis: str = "tanggal") -> pd.Timestamp | None:
    """Tanggal paling baru di sebuah kolom, atau ``None`` kalau tidak ada yang terbaca."""
    waktu = ke_waktu(nilai, jenis).dropna()
    return None if waktu.empty else waktu.max()


def umur_hari(terakhir, sekarang=None) -> float | None:
    """Selisih ``sekarang - terakhir`` dalam hari (pecahan).

    Hasilnya negatif kalau tanggal terakhir ada di masa depan (misalnya jadwal pelayaran).
    """
    if terakhir is None or pd.isna(terakhir):
        return None
    sekarang = pd.Timestamp.now(tz="UTC").tz_localize(None) if sekarang is None else pd.Timestamp(sekarang)
    terakhir = pd.Timestamp(terakhir)
    if terakhir.tzinfo is not None:
        terakhir = terakhir.tz_convert("UTC").tz_localize(None)
    if sekarang.tzinfo is not None:
        sekarang = sekarang.tz_convert("UTC").tz_localize(None)
    return (sekarang - terakhir).total_seconds() / 86400


def label_umur(hari: float | None) -> str:
    """Umur dalam bahasa sehari-hari: "baru saja", "3 jam lalu", "kemarin", "2 minggu lalu", ..."""
    if hari is None or (isinstance(hari, float) and math.isnan(hari)):
        return "tidak diketahui"
    if hari < -1 / 24:
        return "dijadwalkan"
    jam = hari * 24
    if jam < 1:
        return "baru saja"
    if hari < 1:
        return f"{int(jam)} jam lalu"
    if hari < 2:
        return "kemarin"
    if hari < 14:
        return f"{int(hari)} hari lalu"
    if hari < 60:
        return f"{int(hari // 7)} minggu lalu"
    if hari < 730:
        return f"{int(hari // 30.44)} bulan lalu"
    return f"{int(hari // 365.25)} tahun lalu"


def status_kesegaran(hari: float | None, irama: str = "harian") -> str:
    """Kunci status ("segar", "agak lama", "lama", "statis", "kosong") menurut irama pembaruan."""
    if irama not in IRAMA:
        raise ValueError(f"Irama tidak dikenal: {irama!r}. Pilihan: {', '.join(IRAMA)}")
    if hari is None:
        return "kosong"
    batas = IRAMA[irama]
    if batas is None:
        return "statis"
    if hari <= batas[0]:
        return "segar"
    if hari <= batas[1]:
        return "agak lama"
    return "lama"


def format_tanggal(waktu, jenis: str = "tanggal") -> str:
    """``Timestamp`` menjadi "4 Des 2026" ("2024" untuk data tahunan, "Q3 2026" untuk kuartalan).

    Nilai kosong menjadi "-".
    """
    if waktu is None or pd.isna(waktu):
        return "-"
    waktu = pd.Timestamp(waktu)
    if jenis == "tahun":
        return str(waktu.year)
    if jenis == "kuartal":
        return f"Q{waktu.quarter} {waktu.year}"
    return f"{waktu.day} {BULAN[waktu.month - 1]} {waktu.year}"


def rentang_tanggal(nilai, jenis: str = "tanggal") -> str:
    """Cakupan waktu sebuah kolom, misalnya "1 Jan 2014 – 4 Des 2026" atau "1989–2024"."""
    waktu = ke_waktu(nilai, jenis).dropna()
    if waktu.empty:
        return "-"
    awal, akhir = format_tanggal(waktu.min(), jenis), format_tanggal(waktu.max(), jenis)
    if awal == akhir:
        return awal
    return f"{awal}–{akhir}" if jenis == "tahun" else f"{awal} – {akhir}"


def ringkas_dataset(nama: str, nilai, irama: str = "harian", *, jenis: str = "tanggal",
                    baris: int | None = None, sekarang=None) -> dict:
    """Satu baris ringkasan untuk sebuah dataset (kolom waktu ``nilai``).

    ``baris`` dipakai kalau ``nilai`` bukan kolom penuh, misalnya hanya tanggal snapshot dari META.json.
    """
    seri = pd.Series(nilai)
    terakhir = tanggal_terakhir(seri, jenis)
    hari = umur_hari(terakhir, sekarang)
    # Angka tahun/kuartal yang belum selesai (akhir periodenya masih di depan) bukan jadwal, tetapi data
    # periode berjalan.
    berjalan = jenis in ("tahun", "kuartal") and hari is not None and hari < 0
    if berjalan:
        hari = 0.0
    kunci = status_kesegaran(hari, irama)
    return {
        "Dataset": nama,
        "Baris": int(len(seri) if baris is None else baris),
        "Cakupan": rentang_tanggal(seri, jenis),
        "Terakhir": format_tanggal(terakhir, jenis),
        "Umur": "-" if hari is None else (f"{jenis} berjalan" if berjalan else label_umur(hari)),
        "Diperbarui": irama,
        "Status": STATUS[kunci],
    }


def tabel_kesegaran(ringkasan: list[dict]) -> pd.DataFrame:
    """Gabungkan ringkasan beberapa dataset menjadi tabel; data paling bermasalah di atas."""
    kolom = ["Dataset", "Baris", "Cakupan", "Terakhir", "Umur", "Diperbarui", "Status"]
    if not ringkasan:
        return pd.DataFrame(columns=kolom)
    urutan = {teks: i for i, teks in enumerate(
        [STATUS["lama"], STATUS["agak lama"], STATUS["kosong"], STATUS["segar"], STATUS["statis"]])}
    df = pd.DataFrame(ringkasan)[kolom]
    return df.sort_values("Status", key=lambda s: s.map(urutan), kind="stable").reset_index(drop=True)


def teks_lencana(ringkasan: dict) -> str:
    """Kalimat pendek untuk sidebar, misalnya "🕒 Data terbaru: 4 Des 2026 (kemarin) · 🟢 segar"."""
    if ringkasan["Terakhir"] == "-":
        return f"🕒 {ringkasan['Dataset']}: belum ada tanggal yang terbaca"
    umur = "" if ringkasan["Umur"] == "-" else f" ({ringkasan['Umur']})"
    return f"🕒 {ringkasan['Dataset']}: {ringkasan['Terakhir']}{umur} · {ringkasan['Status']}"
