"""Halaman cetak: satu berkas data jadi satu halaman HTML yang rapi saat dicetak atau disimpan sebagai PDF.

Mencetak aplikasi Streamlit langsung dari peramban ikut membawa menu, tombol, dan tabel yang terpotong di tepi layar.
Modul ini menyusun halaman terpisah berukuran A4: judul, ringkasan setiap kolom, tabel dengan judul kolom yang berulang
di setiap lembar, dan sumber datanya. Halamannya mandiri, tanpa berkas gaya atau skrip dari luar, jadi tetap bisa dibuka
tanpa internet. Semua fungsi murni (tanpa Streamlit) supaya mudah dites.
Dari terminal::

    python -m src.halaman_cetak data/berkas.csv
    python -m src.halaman_cetak data/berkas.csv --kolom nama,nilai --baris 50 --keluar cetak.html
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from html import escape
from pathlib import Path

import pandas as pd

from src import kamus_data, sitasi
from src.cuplikan import FOLDER_DATA
from src.dua_periode import BERKAS_CONTOH, muat_tabel
from src.penyaring import format_angka, teks_seri

JUDUL = "🖨️ Halaman cetak"
PENGANTAR = (
    "Satu berkas data sebagai halaman A4 yang siap dicetak atau disimpan sebagai PDF: ringkasan kolom, tabel dengan "
    "judul kolom yang berulang di setiap lembar, dan sumber datanya. Unduh, buka di peramban, lalu tekan Ctrl+P."
)
TANPA_DATA = "Tidak ada berkas tabel yang bisa dicetak."
PILIHAN_BARIS = (25, 100, 500)
BARIS_BAWAAN = 100
#: Kolom awal yang dipilih; lebih dari ini hurufnya terlalu rapat di kertas A4.
KOLOM_BAWAAN = 8
#: Mulai sebanyak ini kolomnya, kertas diputar jadi mendatar.
KOLOM_MENDATAR = 7
#: Isi sel yang lebih panjang dipotong supaya satu baris tidak menghabiskan satu lembar.
MAKS_SEL = 120
#: Kata yang lebih panjang dari ini boleh dipenggal di tengah supaya tabelnya tidak keluar dari kertas.
MAKS_KATA = 24

_GAYA = """
@page { size: A4 %(arah)s; margin: 14mm 12mm; }
* { box-sizing: border-box; }
body { font: 10pt/1.45 system-ui, "Segoe UI", Arial, sans-serif; color: #1a1a1a; background: #fff; max-width: 1100px;
       margin: 0 auto; padding: 16px; }
h1 { font-size: 17pt; margin: 0 0 2px; }
h2 { font-size: 12pt; margin: 18px 0 6px; break-after: avoid; }
p { margin: 4px 0; }
.redup { color: #555; font-size: 9pt; }
.gulir { overflow-x: auto; }
table { border-collapse: collapse; width: 100%%; font-size: 8.5pt; }
thead { display: table-header-group; }
tr { break-inside: avoid; }
th, td { border-bottom: 1px solid #ccc; padding: 3px 6px; text-align: left; vertical-align: top; }
th { border-bottom: 1.5px solid #333; }
/* Hanya kata yang sangat panjang (tautan, misalnya) yang boleh dipenggal di tengah. */
.panjang { overflow-wrap: anywhere; }
.angka { text-align: right; font-variant-numeric: tabular-nums; }
@media print { body { padding: 0; max-width: none; } .gulir { overflow: visible; } }
""".strip()


def kolom_bawaan(df: pd.DataFrame) -> list[str]:
    """Kolom pertama yang ada isinya, paling banyak :data:`KOLOM_BAWAAN`."""
    isi = [str(k) for k in df.columns if (teks_seri(df[k]) != "").any()]
    return (isi or [str(k) for k in df.columns])[:KOLOM_BAWAAN]


def siapkan(df: pd.DataFrame, kolom: list[str] | None = None, baris: int = BARIS_BAWAAN) -> pd.DataFrame:
    """``baris`` baris pertama dari ``kolom`` yang dipilih. ``ValueError`` kalau kolomnya kosong atau tidak ada."""
    kolom = kolom_bawaan(df) if kolom is None else list(kolom)
    if not kolom:
        raise ValueError("pilih minimal satu kolom")
    asing = [k for k in kolom if k not in df.columns]
    if asing:
        raise ValueError(f"kolom {', '.join(map(repr, asing))} tidak ada")
    if baris < 1:
        raise ValueError("jumlah baris harus minimal 1")
    return df[kolom].head(baris)


def arah_kertas(jumlah_kolom: int) -> str:
    """``portrait`` untuk tabel sempit, ``landscape`` untuk tabel lebar (istilah CSS)."""
    return "landscape" if jumlah_kolom >= KOLOM_MENDATAR else "portrait"


def teks_ringkasan(df: pd.DataFrame, cetak: pd.DataFrame) -> str:
    """Berapa baris dan kolom yang ikut dicetak dari keseluruhan berkas, supaya potongan tidak dikira data lengkap."""
    if len(cetak) < len(df):
        baris = f"{format_angka(len(cetak))} baris pertama dari {format_angka(len(df))}"
    else:
        baris = f"Semua {format_angka(len(df))} baris"
    if len(cetak.columns) < len(df.columns):
        kolom = f"{format_angka(len(cetak.columns))} dari {format_angka(len(df.columns))} kolom"
    else:
        kolom = f"semua {format_angka(len(df.columns))} kolom"
    kertas = "mendatar" if arah_kertas(len(cetak.columns)) == "landscape" else "tegak"
    return f"{baris}, {kolom}, kertas A4 {kertas}."


def _potong(teks: str) -> str:
    return teks if len(teks) <= MAKS_SEL else teks[: MAKS_SEL - 1].rstrip() + "…"


def teks_sel(seri: pd.Series) -> list[str]:
    """Isi kolom sebagai teks. Kolom bulat yang jadi desimal karena ada sel kosong ditulis tanpa ``.0``."""
    if pd.api.types.is_float_dtype(seri):
        isi = seri.dropna()
        if (isi % 1 == 0).all():
            return ["" if n != n else str(int(n)) for n in seri.astype(float)]
    return [_potong(t) for t in teks_seri(seri)]


def _sel(teks: str, kelas: str) -> str:
    if not kelas and any(len(k) > MAKS_KATA for k in teks.split()):
        kelas = ' class="panjang"'
    return f"<td{kelas}>{escape(teks)}</td>"


def tabel_html(df: pd.DataFrame) -> str:
    """Tabel HTML dengan semua isi di-escape; kolom angka rata kanan."""
    kelas = [' class="angka"' if pd.api.types.is_numeric_dtype(df[k]) and not pd.api.types.is_bool_dtype(df[k]) else ""
             for k in df.columns]
    kepala = "".join(f'<th scope="col"{c}>{escape(str(k))}</th>' for k, c in zip(df.columns, kelas))
    sel = [teks_sel(df[k]) for k in df.columns]
    isi = "\n".join("<tr>" + "".join(_sel(t, c) for t, c in zip(b, kelas)) + "</tr>" for b in zip(*sel))
    return f'<div class="gulir"><table>\n<thead><tr>{kepala}</tr></thead>\n<tbody>\n{isi}\n</tbody>\n</table></div>'


def tabel_kolom(df: pd.DataFrame) -> pd.DataFrame:
    """Jenis, jumlah terisi, nilai unik, dan rentang setiap kolom, dihitung dari seluruh baris ``df``."""
    kolom = kamus_data.ringkas_tabel("", df).kolom
    return pd.DataFrame({
        "Kolom": [k.nama for k in kolom],
        "Jenis": [k.jenis for k in kolom],
        "Terisi": [f"{format_angka(k.terisi)} dari {format_angka(k.terisi + k.kosong)}" for k in kolom],
        "Nilai unik": [format_angka(k.unik) for k in kolom],
        "Terkecil": [k.minimum for k in kolom],
        "Terbesar": [k.maksimum for k in kolom],
    })


def buat_html(berkas: str, df: pd.DataFrame, kolom: list[str] | None = None, baris: int = BARIS_BAWAAN,
              tanggal: date | None = None) -> str:
    """Halaman HTML utuh untuk ``berkas``. Ringkasan kolom memakai semua baris, bukan hanya yang dicetak."""
    cetak = siapkan(df, kolom, baris)
    proyek = sitasi.PROYEK
    dicetak = sitasi.tanggal_panjang(tanggal or sitasi.hari_ini())
    sumber = "\n".join(
        f"<li>{escape(s.judul)}, {escape(s.penerbit)}. {escape(s.url)}</li>" for s in sitasi.SUMBER
    )
    return f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(proyek.judul)}: {escape(berkas)}</title>
<style>
{_GAYA % {"arah": arah_kertas(len(cetak.columns))}}
</style>
</head>
<body>
<h1>{escape(proyek.judul)}</h1>
<p>Berkas <strong>{escape(berkas)}</strong>. {escape(teks_ringkasan(df, cetak))}</p>
<p class="redup">Dibuat {escape(dicetak)} dari {escape(proyek.aplikasi)}</p>
<h2>Ringkasan kolom</h2>
{tabel_html(tabel_kolom(df[list(cetak.columns)]))}
<h2>Isi tabel</h2>
{tabel_html(cetak)}
<h2>Sumber data proyek</h2>
<ul class="redup">
{sumber}
</ul>
</body>
</html>
"""


def nama_berkas_html(berkas: str) -> str:
    """``data/kabel.csv`` -> ``kabel-cetak.html``."""
    nama = berkas.replace("\\", "/").rsplit("/", 1)[-1]
    return f"{nama.split('.', 1)[0] or 'tabel'}-cetak.html"


def main(argv: list[str] | None = None) -> int:
    """``python -m src.halaman_cetak berkas [--kolom a,b] [--baris n] [--keluar nama.html]``."""
    pengurai = argparse.ArgumentParser(prog="python -m src.halaman_cetak", description="Halaman cetak satu berkas data.")
    pengurai.add_argument("berkas", help="nama berkas di data/, misalnya " + BERKAS_CONTOH)
    pengurai.add_argument("--kolom", help="nama kolom dipisah koma; bawaannya kolom pertama yang ada isinya")
    pengurai.add_argument("--baris", type=int, default=BARIS_BAWAAN, help="jumlah baris pertama yang dicetak")
    pengurai.add_argument("--keluar", type=Path, help="nama berkas hasil")
    arg = pengurai.parse_args(argv)
    berkas = arg.berkas.removeprefix("data/")
    tabel = muat_tabel(FOLDER_DATA / berkas)
    if tabel is None:
        print(f"Gagal: berkas {berkas!r} tidak bisa dibaca sebagai tabel", file=sys.stderr)
        return 1
    kolom = [k.strip() for k in arg.kolom.split(",") if k.strip()] if arg.kolom is not None else None
    try:
        halaman = buat_html(berkas, tabel, kolom, arg.baris)
        ringkasan = teks_ringkasan(tabel, siapkan(tabel, kolom, arg.baris))
    except ValueError as e:
        print(f"Gagal: {e}", file=sys.stderr)
        return 1
    keluar = arg.keluar or Path(nama_berkas_html(berkas))
    try:
        keluar.write_text(halaman, encoding="utf-8")
    except OSError as e:
        print(f"Gagal menulis {keluar}: {e.strerror}", file=sys.stderr)
        return 1
    print(f"{keluar}: {ringkasan}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
