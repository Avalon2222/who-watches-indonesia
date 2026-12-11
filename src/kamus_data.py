"""Kamus data: ringkasan setiap kolom di semua berkas tabel di folder ``data/``.

Folder ``data/`` berisi banyak berkas CSV dan JSON, dan pertanyaan pertama orang yang membukanya biasanya
"kolom ini isinya apa?". Modul ini membaca setiap berkas tabel, menebak jenis tiap kolom (angka bulat, angka
desimal, tanggal, boolean, kategori, teks), lalu mencatat berapa baris yang terisi, berapa nilai uniknya, nilai
terkecil dan terbesarnya, serta beberapa contoh. Semua fungsi murni (tanpa Streamlit) supaya mudah dites;
``app.py`` cukup memanggil :func:`buat_kamus` sekali (di-cache) lalu :func:`tabel_kolom` untuk berkas yang dipilih.

Dari terminal::

    python -c "from src import kamus_data; print(kamus_data.teks_markdown(kamus_data.buat_kamus()))"
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from pandas.api import types as tipe

from src.cuplikan import AKAR, FOLDER_DATA, daftar_berkas, ekstensi, format_tanggal, waktu_wib

JUDUL = "📒 Kamus data"
PENGANTAR = (
    "Setiap kolom di berkas CSV dan JSON folder `data/`: jenis, baris terisi, nilai unik, rentang, dan contohnya. "
    "Dibuat otomatis dari datanya, jadi selalu sama dengan yang sedang dipakai aplikasi."
)
TANPA_DATA = "Tidak ada berkas tabel di folder `data/`."
NAMA_BERKAS = "kamus_data.md"
EKSTENSI_TABEL = (".csv", ".csv.gz", ".json", ".geojson")
JENIS = ("angka bulat", "angka desimal", "tanggal", "boolean", "kategori", "teks", "kosong")
MAKS_KATEGORI = 20
MAKS_CONTOH = 3
PANJANG_CONTOH = 40
_TANGGAL = re.compile(r"^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?)?(Z|[+-]\d{2}:?\d{2})?$")
_BOOLEAN = frozenset({"true", "false", "ya", "tidak", "yes", "no"})
_SPASI = re.compile(r"\s+")


# ----------------------------------------------------------------------------- memuat berkas
def _tabel_dari_json(isi: object) -> pd.DataFrame | None:
    """GeoJSON -> properti tiap fitur plus kolom ``geometri``; daftar objek -> satu baris per objek."""
    if isinstance(isi, dict) and isi.get("type") == "FeatureCollection":
        fitur = [f for f in isi.get("features", []) if isinstance(f, dict)]
        baris = [{**(f.get("properties") or {}), "geometri": (f.get("geometry") or {}).get("type")} for f in fitur]
    elif isinstance(isi, list) and isi and all(isinstance(b, dict) for b in isi):
        baris = isi
    else:
        return None
    if not baris:
        return None
    df = pd.DataFrame(baris)
    for nama in df.columns:
        bersarang = df[nama].map(lambda v: isinstance(v, (dict, list)))
        if bersarang.any():
            df[nama] = df[nama].map(
                lambda v: json.dumps(v, ensure_ascii=False, sort_keys=True) if isinstance(v, (dict, list)) else v
            )
    return df


def muat_tabel(path: Path) -> pd.DataFrame | None:
    """Baca satu berkas sebagai tabel dengan jenis kolom tertebak; ``None`` kalau bukan tabel atau rusak.

    Berkas yang hanya berisi header tetap dikembalikan (nol baris) supaya kolomnya ikut tercatat.
    """
    path = Path(path)
    eks = ekstensi(path.name)
    try:
        if eks in (".csv", ".csv.gz"):
            df = pd.read_csv(path, low_memory=False, on_bad_lines="skip")
        elif eks in (".json", ".geojson"):
            with open(path, encoding="utf-8") as f:
                df = _tabel_dari_json(json.load(f))
        else:
            return None
    except (OSError, ValueError, UnicodeDecodeError):
        # EmptyDataError, ParserError, dan JSONDecodeError semuanya turunan ValueError.
        return None
    if df is None or not len(df.columns):
        return None
    df.columns = [str(k) for k in df.columns]
    return df


# ----------------------------------------------------------------------------- menebak jenis kolom
def _bersih(seri: pd.Series) -> pd.Series:
    """Nilai terisi saja: NaN dibuang, begitu juga teks kosong atau hanya spasi."""
    isi = seri.dropna()
    if isi.empty:
        return isi
    if tipe.is_object_dtype(isi) or tipe.is_string_dtype(isi):
        isi = isi.astype(str).str.strip()
        isi = isi[isi != ""]
    return isi


def tebak_jenis(seri: pd.Series) -> str:
    """Salah satu dari :data:`JENIS` untuk satu kolom.

    Angka desimal yang semuanya bulat (biasanya karena ada sel kosong) dianggap ``angka bulat``; teks yang
    seluruhnya ``ya/tidak`` atau ``true/false`` dianggap ``boolean``; teks berpola ISO 8601 dianggap ``tanggal``;
    teks dengan sedikit nilai yang sering berulang dianggap ``kategori``.
    """
    isi = _bersih(seri)
    if isi.empty:
        return "kosong"
    if tipe.is_bool_dtype(isi):
        return "boolean"
    if tipe.is_datetime64_any_dtype(isi):
        return "tanggal"
    if tipe.is_integer_dtype(isi):
        return "angka bulat"
    if tipe.is_numeric_dtype(isi):
        terhingga = isi[isi.map(lambda v: math.isfinite(float(v)))]
        return "angka bulat" if len(terhingga) and (terhingga == terhingga.round()).all() else "angka desimal"
    teks = isi.astype(str)
    if set(teks.str.lower().drop_duplicates()) <= _BOOLEAN:
        return "boolean"
    if teks.str.match(_TANGGAL.pattern).all():
        return "tanggal"
    unik = int(teks.nunique())
    if unik <= MAKS_KATEGORI and unik * 2 <= len(teks):
        return "kategori"
    return "teks"


# ----------------------------------------------------------------------------- merangkum
@dataclass(frozen=True)
class Kolom:
    """Ringkasan satu kolom."""

    nama: str
    jenis: str
    terisi: int
    kosong: int
    unik: int
    #: Nilai terkecil/terbesar sebagai teks; kosong untuk kategori, boolean, dan teks bebas.
    minimum: str
    maksimum: str
    #: Beberapa nilai contoh: paling sering untuk kategori/boolean, pertama muncul untuk jenis lain.
    contoh: tuple[str, ...]

    @property
    def persen_terisi(self) -> float:
        total = self.terisi + self.kosong
        return 100.0 if total == 0 else round(100 * self.terisi / total, 1)


@dataclass(frozen=True)
class Berkas:
    """Ringkasan satu berkas tabel."""

    nama: str
    baris: int
    kolom: tuple[Kolom, ...]

    @property
    def jumlah_kolom(self) -> int:
        return len(self.kolom)

    def hitung_jenis(self) -> dict[str, int]:
        """``{jenis: jumlah kolom}`` dalam urutan :data:`JENIS`, hanya yang ada."""
        hitung = {j: sum(1 for k in self.kolom if k.jenis == j) for j in JENIS}
        return {j: n for j, n in hitung.items() if n}


def _potong(teks: str, panjang: int = PANJANG_CONTOH) -> str:
    return teks if len(teks) <= panjang else teks[: panjang - 1].rstrip() + "…"


def _teks(nilai: object) -> str:
    """Nilai sel sebagai teks ringkas: ``3.0`` -> ``3``, ``0.123456`` -> ``0.12``, spasi dipadatkan."""
    if isinstance(nilai, float):
        if not math.isfinite(nilai):
            return "" if nilai != nilai else str(nilai)
        if nilai == int(nilai) and abs(nilai) < 1e15:
            return str(int(nilai))
        if abs(nilai) < 1e-3 or abs(nilai) >= 1e6:
            return f"{nilai:.4g}"
        return f"{nilai:.2f}".rstrip("0").rstrip(".")
    if isinstance(nilai, pd.Timestamp):
        return nilai.isoformat()
    return _SPASI.sub(" ", str(nilai)).strip()


def _angka(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def ringkas_kolom(nama: str, seri: pd.Series) -> Kolom:
    """Statistik satu kolom; nilai contoh dipotong ke :data:`PANJANG_CONTOH` karakter."""
    jenis = tebak_jenis(seri)
    isi = _bersih(seri)
    terisi, kosong = int(len(isi)), int(len(seri) - len(isi))
    if jenis == "kosong":
        return Kolom(nama, jenis, 0, kosong, 0, "", "", ())
    if jenis in ("angka bulat", "angka desimal") and tipe.is_numeric_dtype(isi):
        angka = isi.astype(float)
        angka = angka[angka.map(math.isfinite)]
        unik = int(angka.nunique())
        minimum, maksimum = _teks(float(angka.min())), _teks(float(angka.max()))
        contoh = tuple(_teks(float(v)) for v in angka.drop_duplicates().head(MAKS_CONTOH))
        return Kolom(nama, jenis, terisi, kosong, unik, minimum, maksimum, contoh)
    teks = isi.astype(str).map(_teks)
    unik = int(teks.nunique())
    minimum = maksimum = ""
    if jenis == "tanggal":
        minimum, maksimum = str(teks.min()), str(teks.max())
        contoh = tuple(teks.drop_duplicates().head(MAKS_CONTOH))
    elif jenis in ("kategori", "boolean"):
        sering = sorted(teks.value_counts().items(), key=lambda kv: (-int(kv[1]), str(kv[0])))
        contoh = tuple(str(nilai) for nilai, _ in sering[:MAKS_CONTOH])
    else:
        contoh = tuple(teks.drop_duplicates().head(MAKS_CONTOH))
    return Kolom(nama, jenis, terisi, kosong, unik, minimum, maksimum, tuple(_potong(c) for c in contoh))


def ringkas_tabel(nama: str, df: pd.DataFrame) -> Berkas:
    """Ringkasan semua kolom satu tabel, urut sesuai urutan kolom di berkasnya."""
    return Berkas(nama, int(len(df)), tuple(ringkas_kolom(str(k), df[k]) for k in df.columns))


def buat_kamus(folder: Path = FOLDER_DATA) -> list[Berkas]:
    """Kamus semua berkas tabel di ``folder`` (termasuk subfolder), urut nama; berkas bukan tabel dilewati."""
    folder = Path(folder)
    kamus: list[Berkas] = []
    for path in daftar_berkas(folder):
        if ekstensi(path.name) not in EKSTENSI_TABEL:
            continue
        df = muat_tabel(path)
        if df is not None:
            kamus.append(ringkas_tabel(path.relative_to(folder).as_posix(), df))
    return kamus


# ----------------------------------------------------------------------------- menampilkan
def teks_jenis(berkas: Berkas) -> str:
    """``"3 angka bulat, 2 teks"``."""
    return ", ".join(f"{n} {j}" for j, n in berkas.hitung_jenis().items())


def tabel_berkas(kamus: list[Berkas]) -> list[dict]:
    """Satu baris per berkas untuk ``st.dataframe``."""
    return [{"Berkas": b.nama, "Baris": b.baris, "Kolom": b.jumlah_kolom, "Jenis kolom": teks_jenis(b)} for b in kamus]


def tabel_kolom(berkas: Berkas) -> list[dict]:
    """Satu baris per kolom untuk ``st.dataframe``."""
    return [
        {"Kolom": k.nama, "Jenis": k.jenis, "Terisi": k.terisi, "Kosong": k.kosong, "Unik": k.unik,
         "Min": k.minimum, "Maks": k.maksimum, "Contoh": " · ".join(k.contoh)}
        for k in berkas.kolom
    ]


def teks_ringkasan(kamus: list[Berkas]) -> str:
    """Satu kalimat: jumlah berkas, kolom, baris, dan sebaran jenis kolom."""
    if not kamus:
        return TANPA_DATA
    kolom = sum(b.jumlah_kolom for b in kamus)
    baris = sum(b.baris for b in kamus)
    jenis: dict[str, int] = {}
    for b in kamus:
        for j, n in b.hitung_jenis().items():
            jenis[j] = jenis.get(j, 0) + n
    sebaran = ", ".join(f"{jenis[j]} {j}" for j in JENIS if j in jenis)
    return f"{len(kamus)} berkas data, {_angka(kolom)} kolom, {_angka(baris)} baris. Jenis kolom: {sebaran}."


def _sel(teks: object) -> str:
    return str(teks).replace("|", "\\|").replace("\n", " ")


def teks_markdown(kamus: list[Berkas], dibuat: str | None = None, judul_proyek: str | None = None) -> str:
    """Seluruh kamus sebagai dokumen Markdown: tabel ringkas semua berkas lalu satu tabel kolom per berkas."""
    judul = JUDUL if not judul_proyek else f"{JUDUL} · {judul_proyek}"
    kapan = f" pada {dibuat}" if dibuat else ""
    baris = [
        f"# {judul}", "",
        f"Dibuat otomatis dari isi folder `data/`{kapan} dengan `python -m src.kamus_data`. {teks_ringkasan(kamus)}",
        "",
    ]
    if kamus:
        baris += ["| Berkas | Baris | Kolom | Jenis kolom |", "|---|---:|---:|---|"]
        baris += [f"| `{_sel(b.nama)}` | {_angka(b.baris)} | {b.jumlah_kolom} | {_sel(teks_jenis(b))} |" for b in kamus]
        baris.append("")
    for b in kamus:
        baris += [
            f"## `{_sel(b.nama)}`", "",
            f"{_angka(b.baris)} baris · {b.jumlah_kolom} kolom", "",
            "| Kolom | Jenis | Terisi | Unik | Min | Maks | Contoh |", "|---|---|---:|---:|---|---|---|",
        ]
        for k in b.kolom:
            terisi = f"{_angka(k.terisi)} ({k.persen_terisi:g}%)" if k.kosong else _angka(k.terisi)
            baris.append(
                f"| `{_sel(k.nama)}` | {k.jenis} | {terisi} | {_angka(k.unik)} | {_sel(k.minimum)} | "
                f"{_sel(k.maksimum)} | {_sel(' · '.join(k.contoh))} |"
            )
        baris.append("")
    return "\n".join(baris).rstrip() + "\n"


# ----------------------------------------------------------------------------- menyimpan ke docs/
BERKAS_KAMUS = AKAR / "docs" / "KAMUS_DATA.md"
_JUDUL_BERKAS = re.compile(r"^## `(.+)`$")
_BARIS_KOLOM = re.compile(r"^\| `(.+?)` \|")


def struktur(kamus: list[Berkas]) -> dict[str, list[str]]:
    """``{nama berkas: [nama kolom, ...]}``: bagian kamus yang jarang berubah dan dipakai untuk pengecekan."""
    return {b.nama: [k.nama for k in b.kolom] for b in kamus}


def struktur_dari_markdown(teks: str) -> dict[str, list[str]]:
    """Baca kembali :func:`struktur` dari dokumen buatan :func:`teks_markdown`."""
    hasil: dict[str, list[str]] = {}
    berkas: str | None = None
    for baris in teks.splitlines():
        judul = _JUDUL_BERKAS.match(baris)
        if judul:
            berkas = judul.group(1).replace("\\|", "|")
            hasil[berkas] = []
            continue
        kolom = _BARIS_KOLOM.match(baris)
        if berkas is not None and kolom:
            hasil[berkas].append(kolom.group(1).replace("\\|", "|"))
    return hasil


def judul_proyek() -> str:
    """Judul proyek dari ``src.sitasi`` kalau ada, kalau tidak nama folder repo."""
    try:
        from src import sitasi
        return sitasi.PROYEK.judul
    except (ImportError, AttributeError):
        return AKAR.name


def simpan_kamus(kamus: list[Berkas], path: Path = BERKAS_KAMUS, dibuat: str | None = None) -> Path:
    """Tulis dokumen Markdown ke ``path`` (folder dibuat kalau belum ada) dan kembalikan path-nya."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(teks_markdown(kamus, dibuat or format_tanggal(waktu_wib()), judul_proyek()), encoding="utf-8")
    return path


def beda_struktur(tersimpan: dict[str, list[str]], sekarang: dict[str, list[str]]) -> list[str]:
    """Kalimat per perbedaan antara kamus tersimpan dan data sekarang; kosong kalau sama."""
    beda = []
    for nama in sorted(set(tersimpan) | set(sekarang)):
        if nama not in sekarang:
            beda.append(f"{nama}: ada di kamus, tidak ada lagi di data/")
        elif nama not in tersimpan:
            beda.append(f"{nama}: belum ada di kamus")
        elif tersimpan[nama] != sekarang[nama]:
            hilang = [k for k in tersimpan[nama] if k not in sekarang[nama]]
            baru = [k for k in sekarang[nama] if k not in tersimpan[nama]]
            rincian = "; ".join(filter(None, [f"kolom hilang: {', '.join(hilang)}" if hilang else "",
                                              f"kolom baru: {', '.join(baru)}" if baru else ""]))
            beda.append(f"{nama}: kolom berubah ({rincian or 'urutan berbeda'})")
    return beda


def main(argv: list[str] | None = None) -> int:
    """``python -m src.kamus_data`` menulis ``docs/KAMUS_DATA.md``; ``--cek`` hanya membandingkan (keluar 1 kalau beda)."""
    import argparse

    parser = argparse.ArgumentParser(description="Susun kamus data dari folder data/.")
    parser.add_argument("--cek", action="store_true", help="hanya bandingkan kamus tersimpan dengan data sekarang")
    parser.add_argument("--folder", type=Path, default=FOLDER_DATA, help="folder data yang dibaca")
    parser.add_argument("--keluaran", type=Path, default=BERKAS_KAMUS, help="berkas Markdown tujuan")
    args = parser.parse_args(argv)
    kamus = buat_kamus(args.folder)
    if args.cek:
        if not Path(args.keluaran).is_file():
            print(f"{args.keluaran} belum ada; jalankan python -m src.kamus_data")
            return 1
        beda = beda_struktur(struktur_dari_markdown(Path(args.keluaran).read_text(encoding="utf-8")), struktur(kamus))
        for baris in beda:
            print(baris)
        print("Kamus masih sesuai dengan data." if not beda else f"{len(beda)} perbedaan.")
        return 1 if beda else 0
    path = simpan_kamus(kamus, args.keluaran)
    print(f"Kamus data ditulis ke {path}: {teks_ringkasan(kamus)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
