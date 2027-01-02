"""Gabung dua berkas: pasangkan baris dua berkas data lewat kolom kunci yang isinya sama.

Data di folder ``data/`` terpecah ke beberapa berkas yang saling merujuk lewat kode. Modul ini menebak pasangan kolom
yang cocok dari isinya, menggabungkan kedua tabel, lalu melaporkan hal yang mudah terlewat saat menggabungkan sendiri:
baris yang tidak mendapat pasangan dan baris yang berlipat karena kuncinya berulang. Kunci kosong tidak pernah
dianggap cocok. Semua fungsi murni (tanpa Streamlit) supaya mudah dites.
Dari terminal::

    python -m src.gabung_berkas data/katalog_satelit.csv data/kode_negara.csv
    python -m src.gabung_berkas data/katalog_satelit.csv data/kode_negara.csv --kunci negara_kode=kode_gcat --irisan --keluar gabungan.csv
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.cuplikan import FOLDER_DATA
from src.dua_periode import muat_tabel
from src.penyaring import format_angka, format_persen, teks_seri

JUDUL = "🧩 Gabung dua berkas"
PENGANTAR = (
    "Lengkapi satu berkas data dengan kolom dari berkas lain lewat kode yang sama di keduanya. Pasangan kolom yang "
    "cocok dicari otomatis, dan baris yang tidak mendapat pasangan atau menjadi berlipat selalu dilaporkan."
)
TANPA_DATA = "Perlu minimal dua berkas tabel untuk digabung."
TANPA_KUNCI = "Tidak ada kolom yang isinya cocok di kedua berkas ini. Coba pasangan berkas lain."
#: Berkas utama dan berkas pelengkap yang dipilih pertama kali.
BERKAS_KIRI = "katalog_satelit.csv"
BERKAS_KANAN = "kode_negara.csv"
SEMUA, IRISAN = "Semua baris berkas utama", "Hanya baris yang cocok"
CARA = (SEMUA, IRISAN)
#: Pasangan kolom baru disarankan kalau paling sedikit sebagian ini nilai berbeda di berkas utama ada di pelengkapnya.
MIN_COCOK = 0.5
#: Gabungan yang lebih besar dari ini ditolak sebelum dihitung, karena hampir selalu kuncinya yang salah pilih.
MAKS_BARIS = 200_000
MAKS_TAMPIL = 200
#: Kolom angka yang namanya seperti ini boleh menjadi kunci; angka lain (jumlah, urutan) sering kebetulan sama.
_NAMA_KUNCI = re.compile(r"(?:^|_)(?:id|kode|code|norad|mmsi|imo|tahun|year)(?:_|$)|id$", re.IGNORECASE)


@dataclass(frozen=True)
class Kunci:
    """Satu pasangan kolom. ``cocok`` adalah bagian nilai berbeda di ``kiri`` yang ada di ``kanan`` (0 sampai 1)."""

    kiri: str
    kanan: str
    cocok: float
    unik: bool

    @property
    def label(self) -> str:
        return f"{self.kiri} = {self.kanan}"


@dataclass(frozen=True)
class Gabungan:
    """Hasil :func:`gabung` beserta hitungan yang dibutuhkan untuk menilainya."""

    tabel: pd.DataFrame
    baris_kiri: int
    berpasangan: int
    kunci_kosong: int
    kunci_berulang: int
    #: Baris ekstra yang muncul karena satu baris berkas utama cocok dengan beberapa baris pelengkap.
    baris_tambahan: int
    tanpa_pasangan: tuple[str, ...]


def teks_kunci(seri: pd.Series) -> pd.Series:
    """Isi kolom sebagai teks yang bisa dicocokkan: ``12`` dan ``12.0`` dianggap sama, sel kosong menjadi ``""``."""
    if pd.api.types.is_float_dtype(seri):
        return seri.map(lambda n: "" if pd.isna(n) else str(int(n)) if float(n).is_integer() else str(n)).astype(str)
    return teks_seri(seri)


def _nilai(df: pd.DataFrame) -> dict[str, tuple[set[str], bool, bool]]:
    """``{kolom: (nilai berbeda, tidak berulang, berisi angka)}`` untuk kolom yang punya minimal dua nilai berbeda."""
    hasil = {}
    for nama in df.columns:
        if pd.api.types.is_bool_dtype(df[nama]):
            continue
        teks = teks_kunci(df[nama])
        teks = teks[teks != ""]
        nilai = set(teks)
        if len(nilai) >= 2:
            hasil[str(nama)] = (nilai, len(nilai) == len(teks), pd.api.types.is_numeric_dtype(df[nama]))
    return hasil


def saran_kunci(kiri: pd.DataFrame, kanan: pd.DataFrame) -> list[Kunci]:
    """Pasangan kolom yang isinya cocok, yang paling layak lebih dulu.

    Kolom pelengkap yang nilainya tidak berulang didahulukan karena tidak melipatgandakan baris, lalu yang paling
    banyak cocok, lalu yang nama kolomnya sama.
    """
    isi_kiri, isi_kanan = _nilai(kiri), _nilai(kanan)
    hasil = []
    for a, (nilai_a, _, angka_a) in isi_kiri.items():
        for b, (nilai_b, unik, angka_b) in isi_kanan.items():
            if (angka_a and not _NAMA_KUNCI.search(a)) or (angka_b and not _NAMA_KUNCI.search(b)):
                continue
            sama = len(nilai_a & nilai_b)
            if sama >= 2 and sama / len(nilai_a) >= MIN_COCOK:
                hasil.append(Kunci(a, b, sama / len(nilai_a), unik))
    return sorted(hasil, key=lambda k: (not k.unik, -k.cocok, k.kiri != k.kanan, k.kiri, k.kanan))


def _nama_baru(nama: str, terpakai: set[str], berkas: str) -> str:
    """Nama kolom pelengkap; yang bentrok diberi nama berkasnya, misalnya ``nama (kapal)``."""
    if nama not in terpakai:
        return nama
    dasar = berkas.replace("\\", "/").rsplit("/", 1)[-1].split(".", 1)[0] or "pelengkap"
    calon, n = f"{nama} ({dasar})", 2
    while calon in terpakai:
        calon, n = f"{nama} ({dasar} {n})", n + 1
    return calon


def gabung(kiri: pd.DataFrame, kanan: pd.DataFrame, kolom_kiri: str, kolom_kanan: str, cara: str = SEMUA,
           nama_kanan: str = "pelengkap") -> Gabungan:
    """Tambahkan kolom ``kanan`` ke ``kiri`` untuk baris yang kuncinya sama. Urutan baris ``kiri`` dipertahankan.

    ``ValueError`` kalau kolomnya tidak ada, ``cara`` tidak dikenal, atau hasilnya melebihi :data:`MAKS_BARIS`.
    """
    for df, kolom, sebutan in ((kiri, kolom_kiri, "utama"), (kanan, kolom_kanan, "pelengkap")):
        if kolom not in df.columns:
            raise ValueError(f"kolom {kolom!r} tidak ada di berkas {sebutan}")
    if cara not in CARA:
        raise ValueError(f"cara {cara!r} tidak dikenal")
    kunci_a, kunci_b = teks_kunci(kiri[kolom_kiri]), teks_kunci(kanan[kolom_kanan])
    kali = kunci_b[kunci_b != ""].value_counts()
    jumlah = kunci_a.map(kali).fillna(0).astype(int)
    cocok = jumlah > 0
    baris = int(jumlah.sum()) + (int((~cocok).sum()) if cara == SEMUA else 0)
    if baris > MAKS_BARIS:
        raise ValueError(f"hasilnya {format_angka(baris)} baris karena kuncinya banyak berulang; pilih kolom lain")

    posisi = pd.DataFrame({"kunci": kunci_b.to_numpy(), "b": range(len(kanan))})
    pasangan = pd.DataFrame({"kunci": kunci_a.to_numpy(), "a": range(len(kiri))}).merge(
        posisi[posisi["kunci"] != ""], on="kunci", how="left" if cara == SEMUA else "inner", sort=False,
    ).sort_values(["a", "b"], kind="stable")
    hasil = kiri.iloc[pasangan["a"]].reset_index(drop=True)
    tambahan = kanan.drop(columns=kolom_kanan).reset_index(drop=True)
    if pasangan["b"].isna().any():
        # Sel kosong membuat kolom bulat menjadi desimal (2024 jadi 2024.0); Int64 mengenal kosong tanpa itu.
        bulat = [k for k in tambahan.columns if pd.api.types.is_integer_dtype(tambahan[k])]
        tambahan = tambahan.astype({k: "Int64" for k in bulat})
    tambahan = tambahan.reindex(pasangan["b"]).reset_index(drop=True)
    terpakai = {str(k) for k in hasil.columns}
    nama = []
    for k in tambahan.columns:
        nama.append(_nama_baru(str(k), terpakai, nama_kanan))
        terpakai.add(nama[-1])
    tambahan.columns = nama
    lepas = kunci_a[~cocok & (kunci_a != "")]
    return Gabungan(
        tabel=pd.concat([hasil, tambahan], axis=1),
        baris_kiri=len(kiri),
        berpasangan=int(cocok.sum()),
        kunci_kosong=int((kunci_a == "").sum()),
        kunci_berulang=int(kunci_a[jumlah > 1].nunique()),
        baris_tambahan=int(jumlah.sum() - cocok.sum()),
        tanpa_pasangan=tuple(dict.fromkeys(lepas)),
    )


def teks_ringkasan(g: Gabungan, maks_contoh: int = 3) -> str:
    """Berapa baris yang mendapat pasangan, contoh kunci yang tidak ditemukan, dan peringatan baris berlipat."""
    persen = format_persen(g.berpasangan, g.baris_kiri)
    kalimat = [f"{format_angka(g.berpasangan)} dari {format_angka(g.baris_kiri)} baris mendapat pasangan ({persen})."]
    if g.tanpa_pasangan:
        contoh = ", ".join(g.tanpa_pasangan[:maks_contoh])
        sisa = len(g.tanpa_pasangan) - maks_contoh
        ekor = f", dan {format_angka(sisa)} lainnya" if sisa > 0 else ""
        kalimat.append(f"Kunci yang tidak ditemukan: {contoh}{ekor}.")
    if g.kunci_kosong:
        kalimat.append(f"{format_angka(g.kunci_kosong)} baris kuncinya kosong.")
    if g.baris_tambahan:
        kalimat.append(
            f"⚠️ {format_angka(g.kunci_berulang)} kunci berulang di berkas pelengkap, sehingga ada "
            f"{format_angka(g.baris_tambahan)} baris tambahan; angka dari berkas utama jangan dijumlahkan langsung."
        )
    return " ".join(kalimat)


def csv_gabungan(g: Gabungan) -> str:
    """Seluruh hasil gabungan sebagai CSV."""
    return g.tabel.to_csv(index=False)


def nama_berkas_csv(berkas_kiri: str, berkas_kanan: str) -> str:
    """``("kapal.csv", "data/kota.json")`` -> ``kapal-dengan-kota.csv``."""
    a, b = (n.replace("\\", "/").rsplit("/", 1)[-1].split(".", 1)[0] for n in (berkas_kiri, berkas_kanan))
    return f"{a}-dengan-{b}.csv"


def main(argv: list[str] | None = None) -> int:
    """``python -m src.gabung_berkas utama pelengkap [--kunci a=b] [--irisan] [--keluar nama.csv]``."""
    pengurai = argparse.ArgumentParser(prog="python -m src.gabung_berkas", description="Gabung dua berkas data.")
    pengurai.add_argument("utama", help="berkas di data/ yang barisnya dipertahankan")
    pengurai.add_argument("pelengkap", help="berkas di data/ yang kolomnya ditambahkan")
    pengurai.add_argument("--kunci", metavar="UTAMA=PELENGKAP", help="pasangan kolom; bawaannya saran pertama")
    pengurai.add_argument("--irisan", action="store_true", help="buang baris yang tidak mendapat pasangan")
    pengurai.add_argument("--keluar", type=Path, help="nama berkas CSV hasil; tanpa ini hanya ringkasannya yang tampil")
    arg = pengurai.parse_args(argv)
    nama = [n.removeprefix("data/") for n in (arg.utama, arg.pelengkap)]
    tabel = [muat_tabel(FOLDER_DATA / n) for n in nama]
    for n, t in zip(nama, tabel):
        if t is None:
            print(f"Gagal: berkas {n!r} tidak bisa dibaca sebagai tabel", file=sys.stderr)
            return 1
    try:
        if arg.kunci:
            a, pemisah, b = (p.strip() for p in arg.kunci.partition("="))
            if not pemisah:
                raise ValueError(f"--kunci harus berbentuk utama=pelengkap, bukan {arg.kunci!r}")
        else:
            saran = saran_kunci(*tabel)
            if not saran:
                raise ValueError("tidak ada kolom yang isinya cocok; tentukan sendiri dengan --kunci")
            a, b = saran[0].kiri, saran[0].kanan
        hasil = gabung(*tabel, a, b, IRISAN if arg.irisan else SEMUA, nama[1])
    except ValueError as e:
        print(f"Gagal: {e}", file=sys.stderr)
        return 1
    print(f"{nama[0]} + {nama[1]} lewat {a} = {b}")
    print(teks_ringkasan(hasil))
    if arg.keluar:
        try:
            arg.keluar.write_text(csv_gabungan(hasil), encoding="utf-8")
        except OSError as e:
            print(f"Gagal menulis {arg.keluar}: {e.strerror}", file=sys.stderr)
            return 1
        print(f"{arg.keluar}: {format_angka(len(hasil.tabel))} baris, {len(hasil.tabel.columns)} kolom")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
