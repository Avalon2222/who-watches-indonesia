"""Penyaring tabel per kolom: saring baris satu berkas data dengan syarat per kolom, tanpa spreadsheet.

Setelah klasemen menjawab "siapa yang paling besar" dan dua periode menjawab "naik atau turun", pertanyaan berikutnya
biasanya "tunjukkan hanya baris yang ...": angka di atas ambang tertentu, beberapa kategori saja, atau teks yang
memuat satu kata. Modul ini mengenali jenis tiap kolom dari isinya (angka, kategori, atau teks), menyusun syarat per
kolom, menerapkannya sebagai satu topeng boolean (semua syarat berlaku sekaligus), lalu merangkum berapa baris yang
lolos. Semua fungsi murni (tanpa Streamlit) supaya mudah dites; ``app.py`` cukup memanggil :func:`muat_berkas_tabel`
sekali (di-cache) lalu :func:`terapkan` setiap kali syaratnya berubah.

Syarat juga bisa ditulis sebagai teks pendek supaya bisa dipakai dari terminal: ``korban=100..500`` (rentang angka),
``negara=Ukraina|Sudan`` (salah satu nilai), dan ``judul~serangan`` (mengandung potongan teks)::

    python -m src.penyaring                                   # berkas contoh dengan syarat contoh
    python -m src.penyaring data/berkas.csv                   # tanpa syarat: jenis dan isi tiap kolom
    python -m src.penyaring data/berkas.csv "korban=100..500" "negara=Ukraina|Sudan"
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.cuplikan import FOLDER_DATA, daftar_berkas, ekstensi
from src.dua_periode import format_angka, muat_tabel
from src.pencarian import rapikan, rapikan_seri

JUDUL = "🎛️ Saring tabel per kolom"
PENGANTAR = (
    "Pilih satu berkas data lalu kolom yang ingin disaring. Kolom angka disaring dengan rentang, kolom kategori "
    "dengan daftar nilai, dan kolom teks dengan potongan kata. Semua syarat berlaku sekaligus; jumlah baris yang lolos "
    "selalu dilaporkan, dan hasilnya bisa diunduh sebagai CSV."
)
TANPA_DATA = "Tidak ada berkas data yang bisa disaring."
BERKAS_CONTOH = "katalog_satelit.csv"
#: Syarat contoh untuk terminal dan README, dalam sintaks :func:`urai`.
CONTOH = ("negara_kode~CN", "orbit_gcat~LEO")
ANGKA, KATEGORI, TEKS = "angka", "kategori", "teks"
JENIS = (ANGKA, KATEGORI, TEKS)
#: Kolom teks dengan nilai berbeda sebanyak ini atau kurang disaring lewat daftar pilihan, selebihnya lewat potongan kata.
MAKS_PILIHAN = 30
MIN_ANGKA = 0.8
MAKS_TAMPIL = 200
MAKS_CONTOH = 5
_POLA_RENTANG = re.compile(r"^\s*(-?[\d.,]+(?:e-?\d+)?)\s*\.\.\s*(-?[\d.,]+(?:e-?\d+)?)\s*$", re.IGNORECASE)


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


def keterangan(syarat: Syarat) -> str:
    """Kalimat pendek satu syarat: ``korban antara 100 dan 500`` · ``negara salah satu dari Sudan, Ukraina`` ·
    ``negara = Ukraina`` · ``judul mengandung "serangan"``."""
    if syarat.jenis == ANGKA:
        bawah, atas = syarat.nilai
        if bawah == atas:
            return f"{syarat.kolom} = {format_angka(bawah)}"
        return f"{syarat.kolom} antara {format_angka(bawah)} dan {format_angka(atas)}"
    if syarat.jenis == KATEGORI:
        if len(syarat.nilai) == 1:
            return f"{syarat.kolom} = {syarat.nilai[0]}"
        return f"{syarat.kolom} salah satu dari {', '.join(syarat.nilai)}"
    return f'{syarat.kolom} mengandung "{syarat.nilai[0]}"'


def tabel_syarat(daftar: list[Syarat] | tuple[Syarat, ...]) -> list[dict]:
    """Baris tabel syarat aktif: kolom, jenis, dan keterangannya."""
    return [{"Kolom": s.kolom, "Jenis": s.jenis, "Syarat": keterangan(s)} for s in daftar]


def format_persen(bagian: int, total: int) -> str:
    """``2,7 %`` dari ``bagian/total``; ``–`` kalau totalnya nol."""
    if total <= 0:
        return "–"
    return f"{bagian / total * 100:.1f} %".replace(".", ",")


def teks_ringkasan(total: int, lolos: int, daftar: list[Syarat] | tuple[Syarat, ...]) -> str:
    """Satu kalimat: ``Belum ada syarat; semua 4.567 baris tampil.`` · ``123 dari 4.567 baris (2,7 %) lolos 2 syarat:
    korban antara 100 dan 500; negara = Ukraina.`` · ``Tidak ada baris yang lolos 1 syarat: ...``"""
    if not daftar:
        return f"Belum ada syarat; semua {format_angka(total)} baris tampil."
    rincian = "; ".join(keterangan(s) for s in daftar)
    if lolos == 0:
        return f"Tidak ada baris yang lolos {len(daftar)} syarat: {rincian}."
    return (f"{format_angka(lolos)} dari {format_angka(total)} baris ({format_persen(lolos, total)}) lolos "
            f"{len(daftar)} syarat: {rincian}.")


def _angka_teks(teks: str) -> float:
    """``1.234,5`` dan ``1234.5`` sama-sama terbaca; ``ValueError`` kalau bukan angka."""
    t = teks.strip()
    if "," in t and "." in t:
        t = t.replace(".", "").replace(",", ".")
    elif "," in t:
        t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError as e:
        raise ValueError(f"{teks!r} bukan angka") from e


def urai(teks: str, df: pd.DataFrame) -> Syarat:
    """Syarat dari teks pendek: ``kolom=a..b`` rentang angka, ``kolom=a|b|c`` salah satu nilai, ``kolom~kata`` mengandung
    teks. Tanda ``=`` pada kolom angka dengan satu nilai berarti sama persis; pada kolom teks panjang pakai ``~``.
    ``ValueError`` kalau bentuknya salah atau kolomnya tidak ada."""
    if "~" in teks and ("=" not in teks or teks.index("~") < teks.index("=")):
        kolom, potongan = teks.split("~", 1)
        if kolom.strip() not in df.columns:
            raise ValueError(f"kolom {kolom.strip()!r} tidak ada di tabel")
        return syarat_teks(kolom.strip(), potongan)
    if "=" not in teks:
        raise ValueError(f"syarat {teks!r} harus berbentuk kolom=nilai, kolom=a..b, kolom=a|b, atau kolom~kata")
    kolom, nilai = (bagian.strip() for bagian in teks.split("=", 1))
    jenis = jenis_kolom(df).get(kolom)
    if jenis is None:
        raise ValueError(f"kolom {kolom!r} tidak ada di tabel atau seluruhnya kosong")
    if jenis == ANGKA:
        m = _POLA_RENTANG.match(nilai)
        if m:
            return syarat_rentang(kolom, _angka_teks(m.group(1)), _angka_teks(m.group(2)))
        angka = _angka_teks(nilai)
        return syarat_rentang(kolom, angka, angka)
    if jenis == KATEGORI:
        return syarat_pilihan(kolom, nilai.split("|"))
    raise ValueError(f"kolom {kolom!r} berisi teks panjang; saring dengan {kolom}~kata")


def muat_berkas_tabel(folder: Path = FOLDER_DATA) -> dict[str, pd.DataFrame]:
    """Semua berkas data di ``folder`` yang punya kolom yang bisa disaring, dipetakan dari jalur relatifnya (urut nama)."""
    folder = Path(folder)
    hasil = {}
    for path in daftar_berkas(folder):
        tabel = muat_tabel(path)
        if tabel is not None and jenis_kolom(tabel):
            hasil[path.relative_to(folder).as_posix()] = tabel
    return hasil


def saring_berkas(berkas: str = BERKAS_CONTOH, syarat: list[str] | tuple[str, ...] = (),
                  folder: Path = FOLDER_DATA) -> tuple[pd.DataFrame, pd.DataFrame, list[Syarat]]:
    """Jalan pintas untuk terminal dan tes: ``(tabel asli, hasil saringan, daftar syarat)`` dari teks syarat."""
    tabel = muat_tabel(Path(folder) / berkas)
    if tabel is None:
        raise FileNotFoundError(f"berkas {berkas!r} tidak bisa dibaca sebagai tabel")
    daftar = [urai(t, tabel) for t in syarat]
    return tabel, terapkan(tabel, daftar), daftar


def ringkas_kolom(df: pd.DataFrame) -> list[dict]:
    """Satu baris per kolom yang bisa disaring: jenis dan isinya (rentang, daftar pilihan, atau jumlah nilai berbeda)."""
    hasil = []
    for nama, jenis in jenis_kolom(df).items():
        if jenis == ANGKA:
            bawah, atas = rentang(df[nama])
            isi = f"{format_angka(bawah)} .. {format_angka(atas)}"
        elif jenis == KATEGORI:
            isi = " | ".join(pilihan(df[nama]))
        else:
            isi = f"{format_angka(teks_seri(df[nama]).nunique())} nilai berbeda"
        hasil.append({"Kolom": nama, "Jenis": jenis, "Isi": isi})
    return hasil


def main(argv: list[str] | None = None) -> int:
    """``python -m src.penyaring [berkas [syarat ...]]``; tanpa argumen memakai :data:`BERKAS_CONTOH` dan :data:`CONTOH`."""
    arg = sys.argv[1:] if argv is None else list(argv)
    berkas = arg[0] if arg else BERKAS_CONTOH
    if berkas.startswith("data/"):
        berkas = berkas[5:]
    syarat = tuple(arg[1:]) if arg else CONTOH
    try:
        tabel, hasil, daftar = saring_berkas(berkas, syarat, FOLDER_DATA)
    except (FileNotFoundError, ValueError) as e:
        print(f"Gagal: {e}", file=sys.stderr)
        return 1
    print(f"{JUDUL} {berkas}")
    if not daftar:
        for baris in ringkas_kolom(tabel):
            print(f"  {baris['Kolom']} ({baris['Jenis']}): {baris['Isi']}")
    print(teks_ringkasan(len(tabel), len(hasil), daftar))
    for _, baris in hasil.head(MAKS_CONTOH).iterrows():
        print("  " + " | ".join(f"{k}: {_teks(v)}" for k, v in baris.items()))
    return 0


def tabel_tampil(df: pd.DataFrame, n: int = MAKS_TAMPIL) -> pd.DataFrame:
    """``n`` baris pertama dengan kolom bertipe objek diubah ke teks supaya aman ditampilkan (isi JSON bersarang)."""
    potongan = df.head(n).copy()
    for nama in potongan.columns:
        if potongan[nama].dtype == object:
            potongan[nama] = teks_seri(potongan[nama])
    return potongan


def csv_hasil(df: pd.DataFrame) -> str:
    """Hasil saringan sebagai CSV tanpa indeks, siap diunduh."""
    return df.to_csv(index=False)


def nama_berkas_csv(berkas: str, daftar: list[Syarat] | tuple[Syarat, ...]) -> str:
    """``saring_berita_besar_2syarat.csv`` · ``saring_berita_besar_semua.csv`` (nama berkas asal tanpa ekstensi, huruf
    dan angka saja)."""
    nama = Path(berkas).name
    nama = nama[: -len(ekstensi(nama))] if ekstensi(nama) else nama
    nama = re.sub(r"[^0-9A-Za-z]+", "_", nama).strip("_") or "tabel"
    akhiran = f"{len(daftar)}syarat" if daftar else "semua"
    return f"saring_{nama}_{akhiran}.csv"


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
