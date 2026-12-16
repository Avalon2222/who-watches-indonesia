"""Penyaring tabel per kolom: saring baris satu berkas data dengan syarat per kolom, tanpa spreadsheet.

Setelah klasemen menjawab "siapa yang paling besar" dan dua periode menjawab "naik atau turun", pertanyaan berikutnya
biasanya "tunjukkan hanya baris yang ...": angka di atas ambang tertentu, beberapa kategori saja, atau teks yang
memuat satu kata. Modul ini mengenali jenis tiap kolom dari isinya (angka, kategori, atau teks), menyusun syarat per
kolom, menerapkannya sebagai satu topeng boolean (semua syarat berlaku sekaligus), lalu merangkum berapa baris yang
lolos. Semua fungsi murni (tanpa Streamlit) supaya mudah dites; ``app.py`` cukup memanggil :func:`muat_berkas_tabel`
sekali (di-cache) lalu :func:`terapkan` setiap kali syaratnya berubah.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from src.pencarian import rapikan, rapikan_seri

JUDUL = "🎛️ Saring tabel per kolom"
PENGANTAR = (
    "Pilih satu berkas data lalu kolom yang ingin disaring. Kolom angka disaring dengan rentang, kolom kategori "
    "dengan daftar nilai, dan kolom teks dengan potongan kata. Semua syarat berlaku sekaligus; jumlah baris yang lolos "
    "selalu dilaporkan, dan hasilnya bisa diunduh sebagai CSV."
)
#: Syarat contoh untuk terminal dan README, dalam sintaks :func:`urai`.
ANGKA, KATEGORI, TEKS = "angka", "kategori", "teks"
JENIS = (ANGKA, KATEGORI, TEKS)
#: Kolom teks dengan nilai berbeda sebanyak ini atau kurang disaring lewat daftar pilihan, selebihnya lewat potongan kata.
MAKS_PILIHAN = 30
MIN_ANGKA = 0.8


@dataclass(frozen=True)
class Syarat:
    """Satu syarat pada satu kolom. ``nilai`` adalah ``(bawah, atas)`` untuk :data:`ANGKA`, daftar nilai yang
    diterima untuk :data:`KATEGORI`, dan ``(potongan,)`` untuk :data:`TEKS`."""

    kolom: str
    jenis: str
    nilai: tuple


def _rasio(cocok: pd.Series) -> float:
    return float(cocok.mean()) if len(cocok) else 0.0


def _teks(nilai: object) -> str:
    if nilai is None or (isinstance(nilai, float) and nilai != nilai):
        return ""
    return str(nilai).strip()


def teks_seri(seri: pd.Series) -> pd.Series:
    """Semua sel sebagai teks yang dirapikan spasinya; kosong/NaN/None menjadi ``""``."""
    return seri.map(_teks).astype(str)


def ke_angka(seri: pd.Series) -> pd.Series:
    """Kolom sebagai angka; sel yang bukan angka menjadi NaN (boolean ikut dianggap bukan angka)."""
    if pd.api.types.is_bool_dtype(seri):
        return pd.Series([float("nan")] * len(seri), index=seri.index, dtype=float)
    return pd.to_numeric(seri, errors="coerce")


def jenis_kolom(df: pd.DataFrame) -> dict[str, str]:
    """Jenis tiap kolom yang bisa disaring, urut kolom: :data:`ANGKA` kalau >= :data:`MIN_ANGKA` isinya terbaca sebagai
    angka, :data:`KATEGORI` kalau boolean atau nilai berbedanya <= :data:`MAKS_PILIHAN`, selain itu :data:`TEKS`.
    Kolom yang seluruhnya kosong dilewati."""
    hasil: dict[str, str] = {}
    for nama in df.columns:
        nama = str(nama)
        isi = df[nama].dropna()
        if isi.empty:
            continue
        if pd.api.types.is_bool_dtype(isi):
            hasil[nama] = KATEGORI
            continue
        if _rasio(ke_angka(isi).notna()) >= MIN_ANGKA:
            hasil[nama] = ANGKA
            continue
        teks = teks_seri(isi)
        teks = teks[teks != ""]
        if teks.empty:
            continue
        hasil[nama] = KATEGORI if teks.nunique() <= MAKS_PILIHAN else TEKS
    return hasil


def rentang(seri: pd.Series) -> tuple[float, float]:
    """``(terkecil, terbesar)`` dari isi yang terbaca sebagai angka; ``ValueError`` kalau tidak ada angka sama sekali."""
    angka = ke_angka(seri).dropna()
    if angka.empty:
        raise ValueError(f"kolom {seri.name!r} tidak punya angka yang bisa disaring")
    return float(angka.min()), float(angka.max())


def bulat(seri: pd.Series) -> bool:
    """Benar kalau semua angka di kolom ini bilangan bulat (dipakai memilih langkah penggeser)."""
    angka = ke_angka(seri).dropna()
    return bool(len(angka)) and bool((angka == angka.round()).all())


def pilihan(seri: pd.Series) -> list[str]:
    """Nilai berbeda di kolom (sebagai teks, tanpa kosong), urut abjad tanpa peka huruf besar."""
    teks = teks_seri(seri)
    return sorted({t for t in teks if t}, key=lambda t: (rapikan(t), t))


def syarat_rentang(kolom: str, bawah: float, atas: float) -> Syarat:
    """Baris lolos kalau ``bawah <= angka <= atas``; ``ValueError`` kalau batasnya terbalik atau bukan angka."""
    try:
        b, a = float(bawah), float(atas)
    except (TypeError, ValueError) as e:
        raise ValueError(f"batas rentang {kolom!r} harus angka: {bawah!r}, {atas!r}") from e
    if b != b or a != a or b > a:
        raise ValueError(f"rentang {kolom!r} terbalik atau kosong: {bawah!r}..{atas!r}")
    return Syarat(kolom, ANGKA, (b, a))


def syarat_pilihan(kolom: str, daftar) -> Syarat:
    """Baris lolos kalau nilainya (sebagai teks) salah satu dari ``daftar``; ``ValueError`` kalau daftarnya kosong."""
    nilai = tuple(sorted({_teks(d) for d in daftar if _teks(d)}, key=lambda t: (rapikan(t), t)))
    if not nilai:
        raise ValueError(f"pilih minimal satu nilai untuk kolom {kolom!r}")
    return Syarat(kolom, KATEGORI, nilai)


def syarat_teks(kolom: str, potongan: str) -> Syarat:
    """Baris lolos kalau teksnya memuat ``potongan`` (tanpa peka huruf besar dan aksen); ``ValueError`` kalau kosong."""
    potongan = _teks(potongan)
    if not potongan:
        raise ValueError(f"potongan teks untuk kolom {kolom!r} kosong")
    return Syarat(kolom, TEKS, (potongan,))


def cocok(df: pd.DataFrame, syarat: Syarat) -> pd.Series:
    """Topeng boolean satu syarat; sel kosong atau tak terbaca tidak pernah lolos. ``ValueError`` kalau kolomnya tidak ada."""
    if syarat.kolom not in df.columns:
        raise ValueError(f"kolom {syarat.kolom!r} tidak ada di tabel")
    seri = df[syarat.kolom]
    if syarat.jenis == ANGKA:
        angka = ke_angka(seri)
        bawah, atas = syarat.nilai
        return (angka >= bawah) & (angka <= atas)
    if syarat.jenis == KATEGORI:
        return teks_seri(seri).isin(syarat.nilai)
    if syarat.jenis == TEKS:
        return rapikan_seri(seri).str.contains(rapikan(syarat.nilai[0]), regex=False)
    raise ValueError(f"jenis syarat harus salah satu dari {JENIS}, bukan {syarat.jenis!r}")


def topeng(df: pd.DataFrame, daftar: list[Syarat] | tuple[Syarat, ...]) -> pd.Series:
    """Gabungan semua syarat (DAN); tanpa syarat semua baris lolos."""
    hasil = pd.Series(True, index=df.index)
    for syarat in daftar:
        hasil &= cocok(df, syarat)
    return hasil


def terapkan(df: pd.DataFrame, daftar: list[Syarat] | tuple[Syarat, ...]) -> pd.DataFrame:
    """Baris yang lolos semua syarat, urutan dan indeks aslinya dipertahankan."""
    return df[topeng(df, daftar)]
