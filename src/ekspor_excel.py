"""Ekspor semua tabel ke satu buku kerja Excel, satu lembar per berkas data.

Banyak orang lebih nyaman mengolah angka di spreadsheet daripada membuka belasan CSV satu per satu. Modul ini
mengumpulkan semua berkas tabel di folder ``data/`` ke dalam satu berkas ``.xlsx``: lembar pertama berisi daftar isi
(nama lembar, berkas asal, jumlah baris dan kolom) dengan tautan ke setiap lembar, lalu satu lembar per berkas dengan
baris judul yang dibekukan dan lebar kolom yang disesuaikan.

Semua fungsi di sini murni (tanpa Streamlit) supaya mudah dites; ``app.py`` cukup memanggil
:func:`muat_tabel_semua`, :func:`daftar_isi`, dan :func:`buat_excel`.

Dari terminal::

    python -m src.ekspor_excel                       # tulis <repo>-semua-tabel.xlsx di folder ini
    python -m src.ekspor_excel --keluar tabel.xlsx   # pilih nama berkasnya sendiri
    python -m src.ekspor_excel --cek tabel.xlsx      # cocokkan isi berkas Excel dengan data/ saat ini
"""

from __future__ import annotations

import argparse
import datetime as dt
import io
import re
import sys
import zipfile
from pathlib import Path

import pandas as pd

from src import sitasi
from src.cuplikan import FOLDER_DATA, daftar_berkas, ekstensi
from src.dua_periode import muat_tabel
from src.penyaring import format_angka, teks_seri

JUDUL = "📗 Ekspor ke Excel"
PENGANTAR = (
    "Semua berkas tabel di folder `data/` dalam satu buku kerja Excel: lembar **Daftar isi** di depan dengan tautan "
    "ke setiap lembar, lalu satu lembar per berkas dengan baris judul yang dibekukan. Cocok buat yang lebih nyaman "
    "mengolah angka di spreadsheet daripada membuka CSV satu per satu."
)
TANPA_DATA = "Tidak ada berkas tabel di folder `data/`."

NAMA_REPO = sitasi.PROYEK.repo.rstrip("/").rsplit("/", 1)[-1]
LEMBAR_DAFTAR = "Daftar isi"
KOLOM_DAFTAR = ("lembar", "berkas", "baris", "kolom", "catatan")
# Batas Excel: nama lembar maksimal 31 karakter tanpa []:*?/\ , dan 1.048.576 baris per lembar (termasuk judul).
MAKS_NAMA = 31
_TERLARANG = re.compile(r"[\[\]:*?/\\]")
MAKS_BARIS = 1_048_575
# Karakter kendali yang ditolak format XML di dalam .xlsx (tab dan baris baru tetap boleh).
_KENDALI = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
LEBAR_MIN = 8
LEBAR_MAKS = 60
CONTOH_LEBAR = 500
# Properti dokumen memakai waktu yang sama, jadi isi yang sama selalu menghasilkan berkas yang sama persis.
WAKTU_TETAP = dt.datetime(2026, 1, 1)
_POLA_WAKTU_DOKUMEN = re.compile(rb"(<dcterms:(?:created|modified)[^>]*>)[^<]*")


def dasar_nama(berkas: str) -> str:
    """Nama lembar mentah dari jalur berkas: tanpa ekstensi, pemisah folder jadi ``_``, karakter terlarang dibuang."""
    nama = berkas.replace("\\", "/").strip("/")
    eks = ekstensi(nama.rsplit("/", 1)[-1])
    if eks and nama.lower().endswith(eks):
        nama = nama[: -len(eks)]
    nama = _TERLARANG.sub("", nama.replace("/", "_")).strip().strip("'")
    return nama or "Lembar"


def nama_lembar(berkas: str, terpakai: set[str] | frozenset[str] = frozenset()) -> str:
    """Nama lembar yang sah untuk ``berkas``: ≤31 karakter, unik (tanpa membedakan huruf besar) terhadap ``terpakai``."""
    dasar = dasar_nama(berkas)[:MAKS_NAMA]
    ada = {t.casefold() for t in terpakai} | {LEMBAR_DAFTAR.casefold()}
    calon, n = dasar, 1
    while calon.casefold() in ada:
        n += 1
        akhiran = f" ({n})"
        calon = dasar[: MAKS_NAMA - len(akhiran)].rstrip() + akhiran
    return calon


def peta_lembar(berkas: list[str] | tuple[str, ...]) -> dict[str, str]:
    """Nama lembar untuk setiap berkas, urut seperti masukannya; berkas yang namanya bentrok dapat akhiran ``(2)``."""
    hasil: dict[str, str] = {}
    for nama in berkas:
        hasil[nama] = nama_lembar(nama, set(hasil.values()))
    return hasil


def siapkan(df: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    """Tabel yang aman ditulis ke Excel plus catatannya (``""`` kalau tidak ada yang perlu dicatat).

    Kolom objek (termasuk isi JSON bersarang) jadi teks, karakter kendali dibuang, zona waktu dilepas, dan tabel yang
    melebihi batas baris Excel dipotong.
    """
    catatan = []
    if len(df) > MAKS_BARIS:
        catatan.append(f"terpotong: hanya {format_angka(MAKS_BARIS)} baris pertama dari {format_angka(len(df))}")
        df = df.head(MAKS_BARIS)
    aman = df.copy()
    aman.columns = [_KENDALI.sub("", str(k)) for k in aman.columns]
    for nama in aman.columns:
        seri = aman[nama]
        if isinstance(seri.dtype, pd.DatetimeTZDtype):
            aman[nama] = seri.dt.tz_localize(None)
        elif seri.dtype == object or pd.api.types.is_string_dtype(seri.dtype):
            aman[nama] = teks_seri(seri).str.replace(_KENDALI, "", regex=True)
    return aman, "; ".join(catatan)


def muat_tabel_semua(folder: Path = FOLDER_DATA) -> dict[str, pd.DataFrame]:
    """Semua berkas tabel di ``folder`` (termasuk subfolder) sebagai ``{nama_relatif: DataFrame}``, urut nama."""
    folder = Path(folder)
    hasil = {}
    for path in daftar_berkas(folder):
        tabel = muat_tabel(path)
        if tabel is not None:
            hasil[path.relative_to(folder).as_posix()] = tabel
    return hasil


def daftar_isi(tabel: dict[str, pd.DataFrame]) -> list[dict]:
    """Satu baris per lembar data: nama lembar, berkas asal, jumlah baris dan kolom yang ditulis, dan catatannya."""
    peta = peta_lembar(list(tabel))
    hasil = []
    for berkas, df in tabel.items():
        aman, catatan = siapkan(df)
        hasil.append({"lembar": peta[berkas], "berkas": berkas, "baris": len(aman), "kolom": len(aman.columns),
                      "catatan": catatan})
    return hasil


def tabel_daftar(daftar: list[dict]) -> pd.DataFrame:
    """Daftar isi sebagai DataFrame dengan urutan kolom tetap (untuk lembar pertama dan tampilan di aplikasi)."""
    return pd.DataFrame(daftar, columns=list(KOLOM_DAFTAR))


def teks_ringkasan(daftar: list[dict]) -> str:
    """Satu kalimat: berapa lembar data, total baris, dan berapa yang terpotong."""
    if not daftar:
        return TANPA_DATA
    total = sum(d["baris"] for d in daftar)
    teks = f"{len(daftar)} lembar data ({format_angka(total)} baris) ditambah lembar {LEMBAR_DAFTAR}."
    terpotong = sum(1 for d in daftar if d["catatan"])
    if terpotong:
        teks += f" {terpotong} lembar terpotong karena melebihi batas baris Excel."
    return teks


# ---------------------------------------------------------------------------- pembuat buku kerja


def lebar_kolom(seri: pd.Series, judul: str, contoh: int = CONTOH_LEBAR) -> float:
    """Lebar kolom (satuan karakter Excel) dari judul dan ``contoh`` sel pertama, dibatasi LEBAR_MIN..LEBAR_MAKS."""
    panjang = [len(str(judul))] + [len(str(v)) for v in seri.head(contoh).tolist()]
    return float(min(LEBAR_MAKS, max(LEBAR_MIN, max(panjang) + 2)))


def _rapikan_lembar(ws, df: pd.DataFrame) -> None:
    from openpyxl.utils import get_column_letter  # impor di sini supaya tahap awal modul tidak butuh openpyxl

    ws.freeze_panes = "A2"
    for i, nama in enumerate(df.columns, start=1):
        ws.column_dimensions[get_column_letter(i)].width = lebar_kolom(df[nama], nama)


def buat_excel(tabel: dict[str, pd.DataFrame]) -> bytes:
    """Buku kerja ``.xlsx``: lembar ``Daftar isi`` (dengan tautan ke tiap lembar) lalu satu lembar per berkas.

    Properti dokumen dibuat tetap, jadi tabel yang sama selalu menghasilkan byte yang sama persis.
    """
    from openpyxl.worksheet.hyperlink import Hyperlink

    peta = peta_lembar(list(tabel))
    daftar = tabel_daftar(daftar_isi(tabel))
    keluaran = io.BytesIO()
    with pd.ExcelWriter(keluaran, engine="openpyxl") as penulis:
        daftar.to_excel(penulis, sheet_name=LEMBAR_DAFTAR, index=False)
        ws = penulis.sheets[LEMBAR_DAFTAR]
        _rapikan_lembar(ws, daftar)
        for baris, lembar in enumerate(daftar["lembar"], start=2):
            sel = ws.cell(row=baris, column=1)
            sel.hyperlink = Hyperlink(ref=sel.coordinate, location=f"'{lembar}'!A1")
            sel.style = "Hyperlink"
        for berkas, df in tabel.items():
            aman, _ = siapkan(df)
            aman.to_excel(penulis, sheet_name=peta[berkas], index=False)
            _rapikan_lembar(penulis.sheets[peta[berkas]], aman)
        buku = penulis.book
        buku.properties.created = WAKTU_TETAP
        buku.properties.modified = WAKTU_TETAP
        buku.properties.creator = NAMA_REPO
        buku.properties.lastModifiedBy = NAMA_REPO
    return tetapkan_waktu_zip(keluaran.getvalue())


def tetapkan_waktu_zip(data: bytes) -> bytes:
    """Salin arsip ZIP (sebuah .xlsx adalah ZIP) dengan waktu entri yang tetap, supaya hasilnya deterministik."""
    keluaran = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as lama, zipfile.ZipFile(keluaran, "w", zipfile.ZIP_DEFLATED) as baru:
        for info in lama.infolist():
            isi = lama.read(info.filename)
            if info.filename == "docProps/core.xml":
                # openpyxl selalu menulis waktu "modified" saat menyimpan; samakan dengan WAKTU_TETAP.
                isi = _POLA_WAKTU_DOKUMEN.sub(rb"\g<1>" + WAKTU_TETAP.strftime("%Y-%m-%dT%H:%M:%SZ").encode(), isi)
            salinan = zipfile.ZipInfo(info.filename, date_time=WAKTU_TETAP.timetuple()[:6])
            salinan.compress_type = zipfile.ZIP_DEFLATED
            salinan.external_attr = info.external_attr
            baru.writestr(salinan, isi)
    return keluaran.getvalue()


def nama_berkas_excel() -> str:
    """Nama berkas unduhan, misalnya ``cut-the-cable-semua-tabel.xlsx``."""
    return f"{NAMA_REPO}-semua-tabel.xlsx"


# ---------------------------------------------------------------------------- pemeriksa dan perintah terminal


def periksa_excel(data: bytes, tabel: dict[str, pd.DataFrame]) -> list[str]:
    """Cocokkan buku kerja dengan ``tabel`` saat ini; daftar masalah (kosong kalau semuanya cocok)."""
    try:
        buku = pd.read_excel(io.BytesIO(data), sheet_name=None, header=0)
    except (ValueError, OSError, KeyError):
        return ["bukan berkas Excel yang valid"]
    if LEMBAR_DAFTAR not in buku:
        return [f"lembar {LEMBAR_DAFTAR} tidak ada"]
    masalah = []
    tercatat = buku[LEMBAR_DAFTAR]
    if list(tercatat.columns) != list(KOLOM_DAFTAR):
        masalah.append(f"kolom lembar {LEMBAR_DAFTAR} tidak sesuai")
        return masalah
    harapan = {d["berkas"]: d for d in daftar_isi(tabel)}
    ada = {str(b): int(n) for b, n in zip(tercatat["berkas"], tercatat["baris"])}
    for berkas, d in harapan.items():
        if berkas not in ada:
            masalah.append(f"{berkas}: ada di data/ tetapi tidak tercatat di {LEMBAR_DAFTAR}")
            continue
        if d["lembar"] not in buku:
            masalah.append(f"{berkas}: lembar {d['lembar']} tidak ada")
            continue
        baris = len(buku[d["lembar"]])
        if baris != d["baris"]:
            masalah.append(f"{berkas}: {format_angka(baris)} baris di Excel, {format_angka(d['baris'])} di data/")
    for berkas in ada:
        if berkas not in harapan:
            masalah.append(f"{berkas}: tercatat di {LEMBAR_DAFTAR} tetapi tidak ada di data/")
    return masalah


def main(argv: list[str] | None = None) -> int:
    """Tulis buku kerja (bawaan) atau periksa berkas yang sudah ada (``--cek``); kembalikan kode keluar."""
    pengurai = argparse.ArgumentParser(prog="python -m src.ekspor_excel", description=__doc__.split("\n\n")[0])
    pengurai.add_argument("--keluar", default=nama_berkas_excel(), help="nama berkas .xlsx yang ditulis")
    pengurai.add_argument("--cek", metavar="BERKAS", help="periksa berkas .xlsx ini, jangan menulis")
    arg = pengurai.parse_args(argv)
    tabel = muat_tabel_semua()
    if arg.cek:
        masalah = periksa_excel(Path(arg.cek).read_bytes(), tabel)
        if masalah:
            print(f"❌ {len(masalah)} masalah di {arg.cek}:")
            for m in masalah:
                print(f"  - {m}")
            return 1
        print(f"✅ {arg.cek} cocok dengan data/ ({teks_ringkasan(daftar_isi(tabel))})")
        return 0
    tujuan = Path(arg.keluar)
    tujuan.write_bytes(buat_excel(tabel))
    print(f"Ditulis {tujuan} - {teks_ringkasan(daftar_isi(tabel))}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
