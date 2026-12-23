"""Konsentrasi: apakah totalnya dikuasai segelintir kategori, atau tersebar merata.

Klasemen menjawab "siapa yang paling besar"; modul ini menjawab pertanyaan lanjutannya, "seberapa besar kendali yang
paling besar itu". Ada tiga ukuran. Aturan Pareto menghitung berapa kategori yang cukup untuk mencapai 80 % dari total.
Indeks Herfindahl-Hirschman (HHI) menjumlahkan kuadrat pangsa: mendekati 0 kalau tersebar, 10.000 kalau semuanya milik
satu kategori. Jumlah setara (10.000 / HHI) menerjemahkannya menjadi "seolah-olah dibagi rata ke sekian kategori".
Semua fungsi murni (tanpa Streamlit) supaya mudah dites; kolom kategori dan penghitungannya dipinjam dari
:mod:`src.klasemen`.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from src import klasemen
from src.klasemen import BARIS, TOTAL

JUDUL = "⚖️ Konsentrasi"
PENGANTAR = (
    "Pilih satu berkas data, kolom kategorinya, dan ukurannya untuk melihat apakah totalnya dikuasai segelintir kategori "
    "atau tersebar merata. Kategori diurutkan dari yang terbesar lalu pangsanya dijumlahkan sampai mencapai target, dan "
    "indeks HHI merangkum sebarannya dalam satu angka."
)
TANPA_DATA = "Tidak ada berkas data dengan kolom kategori yang bisa dihitung konsentrasinya."
#: Ukuran yang bisa dijumlahkan; pangsa dari rata-rata atau maksimum tidak ada artinya.
UKURAN = (TOTAL, BARIS)
#: Target pangsa kumulatif (%) yang bisa dipilih; 80 mengikuti aturan Pareto.
PILIHAN_TARGET = (50, 80, 90)
TARGET = 80
#: Batas atas (tidak termasuk) HHI untuk tiap sebutan, sisanya "terpusat". Angkanya mengikuti pedoman merger Amerika
#: Serikat edisi 2023, yang dipakai untuk pasar; untuk data lain anggap sebagai patokan kasar.
TINGKAT = ((1000, "tersebar"), (1800, "cukup terpusat"))
TERPUSAT = "terpusat"


@dataclass(frozen=True)
class Konsentrasi:
    """Hasil :func:`hitung`. ``tabel`` berisi kategori urut dari yang terbesar dengan kolom ``kategori``, ``nilai``,
    ``pangsa``, dan ``kumulatif`` (persen); ``kunci`` adalah banyaknya kategori teratas yang cukup untuk mencapai
    ``target``; ``negatif`` dan ``kosong`` menghitung kategori bernilai negatif dan baris tanpa kategori yang dilewati."""

    kategori: str
    ukuran: str
    angka: str | None
    target: float
    tabel: pd.DataFrame
    total: float
    kunci: int
    hhi: float
    negatif: int
    kosong: int

    @property
    def jumlah(self) -> int:
        """Banyaknya kategori yang ikut dihitung."""
        return len(self.tabel)

    @property
    def setara(self) -> float:
        """Banyaknya kategori berukuran sama yang menghasilkan HHI ini."""
        return 10_000 / self.hhi

    @property
    def tingkat(self) -> str:
        """Sebutan menurut :data:`TINGKAT`."""
        return next((nama for batas, nama in TINGKAT if self.hhi < batas), TERPUSAT)


def hitung(df: pd.DataFrame, kategori: str, ukuran: str = BARIS, angka: str | None = None,
           target: float = TARGET) -> Konsentrasi:
    """Konsentrasi ``ukuran`` menurut ``kategori``. Kategori bernilai negatif dilewati karena pangsanya tidak bermakna.
    ``ValueError`` kalau ukurannya tidak bisa dijumlahkan, targetnya di luar 0-100, atau totalnya nol."""
    if ukuran not in UKURAN:
        raise ValueError(f"ukuran harus salah satu dari {UKURAN}, bukan {ukuran!r}")
    if not 0 < target <= 100:
        raise ValueError("target harus lebih dari 0 dan paling besar 100")
    tabel, kosong = klasemen.hitung(df, kategori, ukuran, angka)
    positif = tabel[tabel["nilai"] >= 0].sort_values(["nilai", "kategori"], ascending=[False, True])
    total = float(positif["nilai"].sum())
    if total <= 0:
        raise ValueError("total nilainya nol, jadi pangsanya tidak bisa dihitung")
    pangsa = positif["nilai"] / total * 100
    hasil = pd.DataFrame({"kategori": positif["kategori"], "nilai": positif["nilai"], "pangsa": pangsa,
                          "kumulatif": pangsa.cumsum()}).reset_index(drop=True)
    # Toleransi kecil supaya 80 yang tersimpan sebagai 79,99999999 tetap dianggap mencapai target.
    kunci = int((hasil["kumulatif"] < target - 1e-9).sum()) + 1
    return Konsentrasi(kategori, ukuran, angka if ukuran == TOTAL else None, float(target), hasil, total,
                       min(kunci, len(hasil)), float((pangsa ** 2).sum()), len(tabel) - len(positif), kosong)
