"""Glosarium istilah satelit dan orbit.

APA: daftar istilah yang sering muncul di aplikasi beserta penjelasan singkatnya, plus pencarian yang
tidak peka huruf besar dan aksen. MENGAPA: banyak singkatan teknis di grafik dan tabel; pembaca baru
bisa langsung mencari artinya tanpa meninggalkan aplikasi.
"""
from __future__ import annotations

import unicodedata
from collections.abc import Mapping

GLOSARIUM: dict[str, str] = {
    'TLE': (
        'Two-Line Element: dua baris angka yang menggambarkan orbit satelit pada satu waktu.'
    ),
    'SGP4': (
        'Model perhitungan standar untuk memprediksi posisi satelit dari TLE.'
    ),
    'NORAD ID': (
        'Nomor katalog unik setiap objek di orbit, misalnya 25544 untuk ISS.'
    ),
    'CelesTrak': (
        'Situs yang membagikan TLE publik; sumber katalog aplikasi ini.'
    ),
    'LEO': (
        'Low Earth Orbit, di bawah sekitar 2.000 km. Satelit pencitraan dan konstelasi internet ada di sini.'
    ),
    'MEO': (
        'Medium Earth Orbit, sekitar 2.000 sampai 35.786 km. Tempat satelit navigasi seperti GPS.'
    ),
    'GEO': (
        'Orbit geostasioner di sekitar 35.786 km di atas khatulistiwa; satelit terlihat diam dari bumi.'
    ),
    'Inklinasi': (
        'Sudut orbit terhadap khatulistiwa. Inklinasi rendah lebih sering melintas di atas Indonesia.'
    ),
    'Periode orbit': (
        'Waktu satu putaran mengelilingi bumi; LEO sekitar 90 menit, GEO 24 jam.'
    ),
    'Jejak darat': (
        'Garis di peta yang menunjukkan titik di bawah satelit sepanjang waktu.'
    ),
    'Perigee': (
        'Titik orbit yang paling dekat ke bumi.'
    ),
    'Apogee': (
        'Titik orbit yang paling jauh dari bumi.'
    ),
}


def normalkan(teks: str) -> str:
    """Huruf kecil, tanpa aksen, spasi dirapikan: "  Café " -> "cafe"."""
    teks = unicodedata.normalize("NFKD", str(teks or ""))
    teks = "".join(c for c in teks if not unicodedata.combining(c))
    return " ".join(teks.casefold().split())


def cari_istilah(kueri: str, glosarium: Mapping[str, str] | None = None) -> list[tuple[str, str]]:
    """Istilah yang cocok dengan kueri, sebagai daftar (istilah, penjelasan).

    Cocok di nama istilah didahulukan, lalu cocok di penjelasan; masing-masing urut abjad.
    Kueri kosong mengembalikan seluruh glosarium dalam urutan abjad.
    """
    glosarium = GLOSARIUM if glosarium is None else glosarium
    urut = sorted(glosarium.items(), key=lambda kv: normalkan(kv[0]))
    k = normalkan(kueri)
    if not k:
        return urut
    di_nama = [kv for kv in urut if k in normalkan(kv[0])]
    di_arti = [kv for kv in urut if k not in normalkan(kv[0]) and k in normalkan(kv[1])]
    return di_nama + di_arti
