"""Apa yang berubah sejak cuplikan terakhir: membandingkan berkas data sekarang dengan cuplikan tersimpan.

Berkas di folder ``data/`` bisa berubah tanpa terasa, terutama yang diperbarui otomatis. Modul ini
merekam *cuplikan* setiap berkas (jumlah baris, daftar kolom, ukuran, sidik SHA-256) ke
``data/cuplikan_data.json``, lalu membandingkan data yang sedang dipakai dengan cuplikan itu. Semua
fungsi di sini murni (tanpa Streamlit) supaya mudah dites; ``app.py`` cukup memanggil
:func:`bandingkan` dan menampilkan :func:`teks_ringkasan` serta :func:`tabel_perubahan`.

Perbarui cuplikan setelah memeriksa data baru::

    python -m src.cuplikan          # tulis cuplikan baru
    python -m src.cuplikan --cek    # hanya tampilkan perbedaan
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

JUDUL = "🔄 Apa yang berubah sejak cuplikan terakhir"
PENGANTAR = (
    "Setiap berkas di folder `data/` dibandingkan dengan cuplikan yang tersimpan di "
    "`data/cuplikan_data.json`: jumlah baris, kolom, ukuran, dan sidik isinya. Jadi data yang "
    "diperbarui diam-diam langsung kelihatan di sini."
)
TANPA_CUPLIKAN = "Belum ada cuplikan tersimpan. Jalankan `python -m src.cuplikan` untuk membuatnya."

AKAR = Path(__file__).resolve().parent.parent
FOLDER_DATA = AKAR / "data"
NAMA_CUPLIKAN = "cuplikan_data.json"
BERKAS_CUPLIKAN = FOLDER_DATA / NAMA_CUPLIKAN
WIB = ZoneInfo("Asia/Jakarta")
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]

# Ekstensi yang dianggap berkas data. Dokumen (.md) dan cuplikannya sendiri tidak ikut.
EKSTENSI_DATA = (".csv", ".csv.gz", ".json", ".geojson", ".txt", ".parquet", ".duckdb")
URUTAN_JENIS = {"baru": 0, "hilang": 1, "berubah": 2, "sama": 3}
LABEL_JENIS = {"baru": "🆕 baru", "hilang": "❌ hilang", "berubah": "✏️ berubah", "sama": "✅ sama"}


def ekstensi(nama: str) -> str:
    """Ekstensi berkas dengan dukungan ganda seperti ``.csv.gz``; huruf kecil."""
    nama = nama.lower()
    for eks in EKSTENSI_DATA:
        if nama.endswith(eks):
            return eks
    return Path(nama).suffix


def daftar_berkas(folder: Path = FOLDER_DATA) -> list[Path]:
    """Semua berkas data di ``folder`` (termasuk subfolder), urut nama, tanpa cuplikannya sendiri."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    hasil = [
        p for p in folder.rglob("*")
        if p.is_file() and p.name != NAMA_CUPLIKAN and ekstensi(p.name) in EKSTENSI_DATA
    ]
    return sorted(hasil, key=lambda p: p.relative_to(folder).as_posix())


def _buka_teks(path: Path):
    if ekstensi(path.name) == ".csv.gz":
        return gzip.open(path, "rt", encoding="utf-8", newline="")
    return open(path, encoding="utf-8", newline="")


def _muat_json(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def hitung_baris(path: Path) -> int | None:
    """Jumlah baris data: CSV tanpa header, JSON = jumlah elemen/fitur, teks = jumlah baris berisi.

    Berkas biner (parquet, duckdb) mengembalikan ``None`` karena hanya ukuran dan sidiknya yang dibandingkan.
    """
    path = Path(path)
    eks = ekstensi(path.name)
    try:
        if eks in (".csv", ".csv.gz"):
            with _buka_teks(path) as f:
                return max(sum(1 for _ in csv.reader(f)) - 1, 0)
        if eks in (".json", ".geojson"):
            isi = _muat_json(path)
            if isinstance(isi, dict) and isinstance(isi.get("features"), list):
                return len(isi["features"])
            return len(isi) if isinstance(isi, (list, dict)) else None
        if eks == ".txt":
            with _buka_teks(path) as f:
                return sum(1 for baris in f if baris.strip())
    except (OSError, UnicodeDecodeError, ValueError, csv.Error):
        return None
    return None


def kolom_berkas(path: Path) -> list[str] | None:
    """Nama kolom: header CSV, kunci elemen pertama JSON, atau properti fitur pertama GeoJSON."""
    path = Path(path)
    eks = ekstensi(path.name)
    try:
        if eks in (".csv", ".csv.gz"):
            with _buka_teks(path) as f:
                header = next(csv.reader(f), [])
            return [h.strip() for h in header]
        if eks in (".json", ".geojson"):
            isi = _muat_json(path)
            if isinstance(isi, dict) and isinstance(isi.get("features"), list):
                fitur = isi["features"][0] if isi["features"] else {}
                return sorted((fitur.get("properties") or {}).keys())
            if isinstance(isi, list):
                return sorted(isi[0].keys()) if isi and isinstance(isi[0], dict) else []
            if isinstance(isi, dict):
                return sorted(isi.keys())
    except (OSError, UnicodeDecodeError, ValueError, csv.Error, AttributeError):
        return None
    return None


def sidik(path: Path, panjang: int = 12) -> str:
    """Sidik SHA-256 isi berkas, dipotong ``panjang`` huruf heksadesimal."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for potongan in iter(lambda: f.read(1 << 20), b""):
            h.update(potongan)
    return h.hexdigest()[:panjang]


def cuplikan_berkas(path: Path, akar: Path = FOLDER_DATA) -> dict:
    """Ringkasan satu berkas: nama relatif, ukuran, baris, kolom, sidik."""
    path = Path(path)
    return {
        "nama": path.relative_to(akar).as_posix(),
        "ukuran": path.stat().st_size,
        "baris": hitung_baris(path),
        "kolom": kolom_berkas(path),
        "sidik": sidik(path),
    }


def waktu_wib(sekarang: datetime | None = None) -> str:
    """Cap waktu ISO dalam WIB, detik dibulatkan."""
    sekarang = datetime.now(WIB) if sekarang is None else sekarang
    if sekarang.tzinfo is None:
        sekarang = sekarang.replace(tzinfo=WIB)
    return sekarang.astimezone(WIB).replace(microsecond=0).isoformat()


def buat_cuplikan(folder: Path = FOLDER_DATA, sekarang: datetime | None = None) -> dict:
    """Cuplikan semua berkas data: ``{"dibuat": ..., "berkas": {nama: ringkasan}}``."""
    folder = Path(folder)
    berkas = [cuplikan_berkas(p, folder) for p in daftar_berkas(folder)]
    return {"dibuat": waktu_wib(sekarang), "berkas": {b["nama"]: b for b in berkas}}


def simpan_cuplikan(cuplikan: dict, path: Path = BERKAS_CUPLIKAN) -> Path:
    path = Path(path)
    path.write_text(json.dumps(cuplikan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def muat_cuplikan(path: Path = BERKAS_CUPLIKAN) -> dict | None:
    """Cuplikan tersimpan, atau ``None`` kalau berkasnya belum ada atau rusak."""
    path = Path(path)
    if not path.is_file():
        return None
    try:
        isi = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(isi, dict) or not isinstance(isi.get("berkas"), dict):
        return None
    return isi


@dataclass
class Perubahan:
    """Perbedaan satu berkas antara cuplikan lama dan data sekarang."""

    nama: str
    jenis: str  # baru | hilang | berubah | sama
    baris_lama: int | None = None
    baris_baru: int | None = None
    ukuran_lama: int | None = None
    ukuran_baru: int | None = None
    kolom_baru: list[str] = field(default_factory=list)
    kolom_hilang: list[str] = field(default_factory=list)

    @property
    def delta_baris(self) -> int | None:
        if self.baris_lama is None or self.baris_baru is None:
            return None
        return self.baris_baru - self.baris_lama

    @property
    def keterangan(self) -> str:
        """Satu kalimat pendek: apa yang berubah pada berkas ini."""
        if self.jenis == "baru":
            return f"berkas baru ({_teks_baris(self.baris_baru)})"
        if self.jenis == "hilang":
            return "berkas tidak ada lagi"
        if self.jenis == "sama":
            return "tidak berubah"
        bagian = []
        if self.delta_baris:
            bagian.append(f"{self.delta_baris:+,} baris".replace(",", "."))
        if self.kolom_baru:
            bagian.append("kolom baru: " + ", ".join(self.kolom_baru))
        if self.kolom_hilang:
            bagian.append("kolom hilang: " + ", ".join(self.kolom_hilang))
        if not bagian:
            bagian.append("isi berubah, jumlah baris dan kolom tetap")
        return "; ".join(bagian)


def _teks_baris(n: int | None) -> str:
    return "jumlah baris tidak dihitung" if n is None else f"{n:,} baris".replace(",", ".")


def bandingkan(lama: dict, baru: dict) -> list[Perubahan]:
    """Bandingkan dua cuplikan; hasil urut: baru, hilang, berubah, lalu sama (abjad di dalamnya)."""
    berkas_lama = lama.get("berkas", {}) if lama else {}
    berkas_baru = baru.get("berkas", {}) if baru else {}
    hasil: list[Perubahan] = []
    for nama in set(berkas_lama) | set(berkas_baru):
        a, b = berkas_lama.get(nama), berkas_baru.get(nama)
        if a is None:
            hasil.append(Perubahan(nama, "baru", baris_baru=b.get("baris"), ukuran_baru=b.get("ukuran")))
            continue
        if b is None:
            hasil.append(Perubahan(nama, "hilang", baris_lama=a.get("baris"), ukuran_lama=a.get("ukuran")))
            continue
        kolom_a, kolom_b = set(a.get("kolom") or []), set(b.get("kolom") or [])
        jenis = "sama" if a.get("sidik") == b.get("sidik") else "berubah"
        hasil.append(Perubahan(
            nama, jenis,
            baris_lama=a.get("baris"), baris_baru=b.get("baris"),
            ukuran_lama=a.get("ukuran"), ukuran_baru=b.get("ukuran"),
            kolom_baru=sorted(kolom_b - kolom_a), kolom_hilang=sorted(kolom_a - kolom_b),
        ))
    return sorted(hasil, key=lambda p: (URUTAN_JENIS[p.jenis], p.nama))


def ringkas(perubahan: list[Perubahan]) -> dict[str, int]:
    """Jumlah berkas per jenis, selalu dengan keempat kunci."""
    hasil = {jenis: 0 for jenis in URUTAN_JENIS}
    for p in perubahan:
        hasil[p.jenis] += 1
    return hasil


def ada_perubahan(perubahan: list[Perubahan]) -> bool:
    return any(p.jenis != "sama" for p in perubahan)


def format_tanggal(iso: str | None) -> str:
    """``2026-12-09T13:20:00+07:00`` -> ``9 Des 2026 13:20 WIB``; teks tak terbaca dikembalikan apa adanya."""
    if not iso:
        return "tanggal tidak diketahui"
    try:
        waktu = datetime.fromisoformat(iso)
    except ValueError:
        return iso
    if waktu.tzinfo is not None:
        waktu = waktu.astimezone(WIB)
    return f"{waktu.day} {BULAN[waktu.month - 1]} {waktu.year} {waktu:%H:%M} WIB"


def teks_ringkasan(perubahan: list[Perubahan], dibuat: str | None) -> str:
    """Satu kalimat untuk ditampilkan di atas tabel."""
    jumlah = ringkas(perubahan)
    total = len(perubahan)
    kapan = format_tanggal(dibuat)
    if not ada_perubahan(perubahan):
        return f"Semua {total} berkas data sama dengan cuplikan {kapan}."
    bagian = [f"{jumlah[j]} {j}" for j in ("berubah", "baru", "hilang") if jumlah[j]]
    return f"Sejak cuplikan {kapan}: {', '.join(bagian)} dari {total} berkas data; {jumlah['sama']} tidak berubah."


def _ukuran(n: int | None) -> str:
    if n is None:
        return "-"
    if n < 1024:
        return f"{n} B"
    if n < 1024 ** 2:
        return f"{n / 1024:.1f} KB".replace(".", ",")
    return f"{n / 1024 ** 2:.1f} MB".replace(".", ",")


def tabel_perubahan(perubahan: list[Perubahan]) -> list[dict]:
    """Baris tabel untuk ``st.dataframe``: Berkas, Status, Baris lama, Baris baru, Δ baris, Ukuran, Keterangan."""
    return [
        {
            "Berkas": p.nama,
            "Status": LABEL_JENIS[p.jenis],
            "Baris lama": p.baris_lama,
            "Baris baru": p.baris_baru,
            "Δ baris": p.delta_baris,
            "Ukuran": _ukuran(p.ukuran_baru if p.jenis != "hilang" else p.ukuran_lama),
            "Keterangan": p.keterangan,
        }
        for p in perubahan
    ]


def main(argv: list[str] | None = None) -> int:
    """``python -m src.cuplikan [--cek]``: tampilkan perbedaan, lalu tulis cuplikan baru kecuali ``--cek``."""
    argv = sys.argv[1:] if argv is None else argv
    hanya_cek = "--cek" in argv
    lama = muat_cuplikan(BERKAS_CUPLIKAN)
    baru = buat_cuplikan(FOLDER_DATA)
    if lama is None:
        print(TANPA_CUPLIKAN if hanya_cek else f"Membuat cuplikan pertama untuk {len(baru['berkas'])} berkas data.")
    else:
        hasil = bandingkan(lama, baru)
        print(teks_ringkasan(hasil, lama.get("dibuat")))
        for p in hasil:
            if p.jenis != "sama":
                print(f"  {LABEL_JENIS[p.jenis]:<12} {p.nama}: {p.keterangan}")
    if hanya_cek:
        return 1 if lama is None or ada_perubahan(bandingkan(lama, baru)) else 0
    simpan_cuplikan(baru, BERKAS_CUPLIKAN)
    print(f"Cuplikan ditulis ke {BERKAS_CUPLIKAN.relative_to(AKAR).as_posix()} ({baru['dibuat']}).")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
