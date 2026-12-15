"""Paket data lengkap: semua berkas data plus dokumen pendampingnya dalam satu ZIP.

Orang yang ingin mengolah ulang angka di aplikasi ini biasanya perlu tiga hal sekaligus: berkas datanya,
penjelasan kolomnya, dan dari mana data itu berasal. Modul ini mengumpulkan semuanya: isi folder ``data/``,
``docs/KAMUS_DATA.md``, ``data/SUMBER_DATA.md``, ``CITATION.cff``, dan ``LICENSE``. Daftar isinya dicatat di
``MANIFEST.csv`` (jumlah baris, ukuran, sidik SHA-256), jadi isi ZIP bisa dicek ulang setelah diunduh.

Semua fungsi di sini murni (tanpa Streamlit) supaya mudah dites; ``app.py`` cukup memanggil
:func:`daftar_isi`, :func:`tabel_isi`, dan :func:`buat_zip`.

Dari terminal::

    python -m src.paket_data                     # tulis <repo>-paket-data.zip di folder ini
    python -m src.paket_data --keluar paket.zip  # pilih nama berkasnya sendiri
    python -m src.paket_data --cek paket.zip     # periksa ZIP yang sudah diunduh
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import sys
import zipfile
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
NAMA_MANIFEST = "MANIFEST.csv"
NAMA_BACA = "BACA_DULU.txt"
KOLOM_MANIFEST = ("berkas", "jenis", "baris", "ukuran_byte", "sha256")
# Semua entri ZIP memakai waktu yang sama, jadi isi yang sama selalu menghasilkan ZIP yang sama persis.
WAKTU_TETAP = (2026, 1, 1, 0, 0, 0)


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


def teks_manifest(isi: list[Isi]) -> str:
    """Isi ``MANIFEST.csv``: satu baris per berkas, baris kosong untuk berkas yang jumlah barisnya tidak dihitung."""
    keluaran = io.StringIO()
    tulis = csv.writer(keluaran, lineterminator="\n")
    tulis.writerow(KOLOM_MANIFEST)
    for i in isi:
        tulis.writerow([i.arsip, i.jenis, "" if i.baris is None else i.baris, i.ukuran, i.sha256])
    return keluaran.getvalue()


def teks_baca(isi: list[Isi]) -> str:
    """Isi ``BACA_DULU.txt``: judul proyek, tautan, daftar berkas, dan cara mengecek sidiknya."""
    proyek = sitasi.PROYEK
    baris = [
        f"{proyek.judul}: paket data",
        "",
        f"Repo     : {proyek.repo}",
        f"Aplikasi : {proyek.aplikasi}",
        f"Lisensi kode: {proyek.lisensi}. Lisensi setiap sumber data ada di data/SUMBER_DATA.md.",
        "",
        "Isi paket:",
    ]
    baris += [f"  - {i.arsip} ({ukuran_ringkas(i.ukuran)})" for i in isi]
    baris += [
        "",
        f"{NAMA_MANIFEST} mencatat jumlah baris, ukuran, dan sidik SHA-256 setiap berkas.",
        "Untuk mengecek satu berkas: sha256sum <berkas> (Linux), shasum -a 256 <berkas> (macOS),",
        "atau Get-FileHash <berkas> (PowerShell), lalu cocokkan dengan kolom sha256.",
        "",
    ]
    return "\n".join(baris)


def _tulis(zf: zipfile.ZipFile, nama: str, data: bytes) -> None:
    info = zipfile.ZipInfo(nama, date_time=WAKTU_TETAP)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    zf.writestr(info, data)


def buat_zip(isi: list[Isi]) -> bytes:
    """ZIP berisi ``BACA_DULU.txt``, ``MANIFEST.csv``, lalu semua berkas. Isi yang sama → byte yang sama."""
    keluaran = io.BytesIO()
    with zipfile.ZipFile(keluaran, "w") as zf:
        _tulis(zf, NAMA_BACA, teks_baca(isi).encode("utf-8"))
        _tulis(zf, NAMA_MANIFEST, teks_manifest(isi).encode("utf-8"))
        for i in isi:
            _tulis(zf, i.arsip, i.path.read_bytes())
    return keluaran.getvalue()


def nama_berkas_zip() -> str:
    """Nama berkas unduhan, misalnya ``cut-the-cable-paket-data.zip``."""
    return f"{NAMA_REPO}-paket-data.zip"


def tanda_isi(akar: Path = AKAR) -> tuple[tuple[str, int, int], ...]:
    """Tanda murah (nama, ukuran, waktu ubah) untuk kunci cache: berubah kalau ada berkas yang berubah."""
    akar = Path(akar)
    paths = list(daftar_berkas(akar / "data")) + [akar / n for n in PENDAMPING if (akar / n).is_file()]
    return tuple((p.relative_to(akar).as_posix(), p.stat().st_size, p.stat().st_mtime_ns) for p in paths)


def baca_manifest(teks: str) -> dict[str, dict[str, str]]:
    """Manifest dari teks CSV, diindeks dengan nama berkas."""
    return {baris["berkas"]: baris for baris in csv.DictReader(io.StringIO(teks))}


def periksa_zip(data: bytes) -> list[str]:
    """Daftar masalah pada ZIP paket data; daftar kosong berarti semua berkas cocok dengan manifest."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        return ["bukan berkas ZIP yang valid"]
    with zf:
        nama = set(zf.namelist())
        if NAMA_MANIFEST not in nama:
            return [f"{NAMA_MANIFEST} tidak ada"]
        try:
            manifest = baca_manifest(zf.read(NAMA_MANIFEST).decode("utf-8"))
        except (UnicodeDecodeError, KeyError, csv.Error):
            return [f"{NAMA_MANIFEST} tidak bisa dibaca"]
        masalah = []
        for berkas, baris in manifest.items():
            if berkas not in nama:
                masalah.append(f"{berkas}: tercatat di manifest tetapi tidak ada di ZIP")
                continue
            isi = zf.read(berkas)
            if str(len(isi)) != baris.get("ukuran_byte"):
                masalah.append(f"{berkas}: ukuran {len(isi)} byte, manifest {baris.get('ukuran_byte')}")
            if hashlib.sha256(isi).hexdigest() != baris.get("sha256"):
                masalah.append(f"{berkas}: sidik SHA-256 tidak cocok")
        for berkas in sorted(nama - set(manifest) - {NAMA_MANIFEST, NAMA_BACA}):
            masalah.append(f"{berkas}: ada di ZIP tetapi tidak tercatat di manifest")
    return masalah


def main(argv: list[str] | None = None) -> int:
    """Tulis ZIP paket data, atau periksa ZIP yang sudah ada dengan ``--cek``. Keluar 1 kalau ada masalah."""
    parser = argparse.ArgumentParser(prog="python -m src.paket_data", description=JUDUL)
    parser.add_argument("--keluar", type=Path, default=Path(nama_berkas_zip()), help="nama berkas ZIP")
    parser.add_argument("--cek", type=Path, help="periksa ZIP yang sudah ada, tanpa menulis apa pun")
    args = parser.parse_args(argv)
    if args.cek is not None:
        masalah = periksa_zip(args.cek.read_bytes())
        for m in masalah:
            print(f"❌ {m}")
        print("✅ Semua berkas cocok dengan manifest." if not masalah else f"{len(masalah)} masalah ditemukan.")
        return 1 if masalah else 0
    isi = daftar_isi()
    if not any(i.jenis == DATA for i in isi):
        print(TANPA_DATA)
        return 1
    data = buat_zip(isi)
    args.keluar.write_bytes(data)
    print(f"{args.keluar}: {teks_ringkasan(isi)} Ukuran ZIP {ukuran_ringkas(len(data))}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
