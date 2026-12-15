"""Paket data lengkap: semua berkas data plus dokumen pendampingnya dalam satu ZIP.

Orang yang ingin mengolah ulang angka di aplikasi ini biasanya perlu tiga hal sekaligus: berkas datanya,
penjelasan kolomnya, dan dari mana data itu berasal. Modul ini mengumpulkan semuanya: isi folder ``data/``,
``docs/KAMUS_DATA.md``, ``data/SUMBER_DATA.md``, ``CITATION.cff``, dan ``LICENSE``. Daftar isinya dicatat di
``MANIFEST.csv`` (jumlah baris, ukuran, sidik SHA-256), jadi isi ZIP bisa dicek ulang setelah diunduh.

Semua fungsi di sini murni (tanpa Streamlit) supaya mudah dites; ``app.py`` cukup memanggil
:func:`daftar_isi`, :func:`tabel_isi`, dan :func:`buat_zip`.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from src import sitasi
from src.cuplikan import daftar_berkas, hitung_baris

JUDUL = "📦 Paket data lengkap"
PENGANTAR = (
    "Semua berkas di folder `data/` dalam satu ZIP, lengkap dengan kamus data, catatan sumber, cara mengutip, "
    "dan lisensi. `MANIFEST.csv` di dalamnya mencatat jumlah baris, ukuran, dan sidik SHA-256 setiap berkas, "
    "jadi isinya bisa dicek ulang setelah diunduh."
)
TANPA_DATA = "Tidak ada berkas di folder `data/`."

AKAR = Path(__file__).resolve().parent.parent
NAMA_REPO = sitasi.PROYEK.repo.rstrip("/").rsplit("/", 1)[-1]
# Dokumen pendamping (path relatif terhadap akar repo). Yang tidak ada dilewati tanpa error.
PENDAMPING = ("data/SUMBER_DATA.md", "docs/KAMUS_DATA.md", "CITATION.cff", "LICENSE")
DATA = "data"
DOKUMEN = "dokumen"


@dataclass(frozen=True)
class Isi:
    """Satu berkas di dalam paket: nama di ZIP, path aslinya, jenis, dan ringkasannya."""

    arsip: str
    path: Path
    jenis: str
    baris: int | None
    ukuran: int
    sha256: str


def sha256_berkas(path: Path) -> str:
    """Sidik SHA-256 lengkap (64 karakter heksadesimal) dari isi berkas."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for potongan in iter(lambda: f.read(1 << 16), b""):
            h.update(potongan)
    return h.hexdigest()


def isi_berkas(path: Path, akar: Path = AKAR, jenis: str = DATA) -> Isi:
    """Ringkas satu berkas: nama di ZIP (path relatif, garis miring biasa), baris, ukuran, dan sidik."""
    path = Path(path)
    baris = hitung_baris(path) if jenis == DATA else None
    return Isi(path.relative_to(akar).as_posix(), path, jenis, baris, path.stat().st_size, sha256_berkas(path))


def daftar_isi(akar: Path = AKAR) -> list[Isi]:
    """Isi paket: berkas data lebih dulu (urut nama), lalu dokumen pendamping yang ada."""
    akar = Path(akar)
    hasil = [isi_berkas(p, akar) for p in daftar_berkas(akar / "data")]
    sudah = {i.arsip for i in hasil}
    for nama in PENDAMPING:
        path = akar / nama
        if path.is_file() and nama not in sudah:
            hasil.append(isi_berkas(path, akar, DOKUMEN))
    return hasil


def ukuran_ringkas(n: int) -> str:
    """Ukuran berkas yang mudah dibaca, dengan koma desimal: ``512 B``, ``1,5 KB``, ``2,3 MB``."""
    if n < 0:
        raise ValueError("ukuran tidak boleh negatif")
    if n < 1024:
        return f"{n} B"
    for satuan in ("KB", "MB", "GB"):
        n /= 1024
        if round(n, 1) < 1024 or satuan == "GB":
            return f"{n:.1f} {satuan}".replace(".", ",")
    raise AssertionError("tidak terjangkau")


def _angka(n: int | None) -> str:
    return "—" if n is None else f"{n:,}".replace(",", ".")


def tabel_isi(isi: list[Isi]) -> list[dict]:
    """Baris tabel untuk ditampilkan: nama berkas, jenis, jumlah baris, dan ukuran."""
    return [{"Berkas": i.arsip, "Jenis": i.jenis, "Baris": _angka(i.baris), "Ukuran": ukuran_ringkas(i.ukuran)}
            for i in isi]


def teks_ringkasan(isi: list[Isi]) -> str:
    """Satu kalimat: berapa berkas data dan dokumen, dan total ukurannya sebelum dikompres."""
    data = [i for i in isi if i.jenis == DATA]
    if not data:
        return TANPA_DATA
    dokumen = len(isi) - len(data)
    total = ukuran_ringkas(sum(i.ukuran for i in isi))
    teks = f"{len(data)} berkas data"
    if dokumen:
        teks += f" + {dokumen} dokumen pendamping"
    return f"{teks}, total {total} sebelum dikompres."
