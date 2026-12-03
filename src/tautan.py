"""Filter yang tersimpan di URL (query params).

APA: fungsi murni untuk membaca nilai filter dari query params dengan aman (nilai asing diabaikan,
angka dijepit ke rentang yang sah) dan menuliskannya kembali dalam bentuk pendek. MENGAPA: tampilan
yang sudah difilter bisa dibagikan lewat satu tautan, dan tautan rusak tidak membuat aplikasi error.
"""
from __future__ import annotations

from collections.abc import Mapping, MutableMapping, Sequence
from typing import Any

PEMISAH = ","
PEMISAH_RENTANG = ".."


def _ambil(params: Mapping[str, Any], kunci: str) -> str | None:
    """Nilai mentah untuk kunci (nilai terakhir jika berupa daftar), atau None jika tidak ada."""
    if kunci not in params:
        return None
    nilai = params[kunci]
    if isinstance(nilai, (list, tuple)):
        nilai = nilai[-1] if nilai else ""
    return "" if nilai is None else str(nilai).strip()


def _peta(pilihan: Sequence[Any]) -> dict[str, Any]:
    return {str(p).strip().casefold(): p for p in pilihan}


def baca_pilihan(params: Mapping[str, Any], kunci: str, pilihan: Sequence[Any], bawaan: Any) -> Any:
    """Satu nilai dari daftar pilihan (tidak peka huruf besar). Nilai asing atau kosong -> bawaan."""
    mentah = _ambil(params, kunci)
    if not mentah:
        return bawaan
    return _peta(pilihan).get(mentah.casefold(), bawaan)


def baca_daftar(params: Mapping[str, Any], kunci: str, pilihan: Sequence[Any], bawaan: Sequence[Any]) -> list:
    """Beberapa nilai dipisah koma, misalnya "AD,AL".

    Kunci tidak ada -> bawaan. Kunci ada tapi kosong -> daftar kosong (pengguna memang mengosongkan
    filter). Semua nilai asing -> bawaan. Urutan mengikuti URL, nilai ganda dibuang.
    """
    mentah = _ambil(params, kunci)
    if mentah is None:
        return list(bawaan)
    if mentah == "":
        return []
    peta = _peta(pilihan)
    hasil: list = []
    for bagian in mentah.split(PEMISAH):
        nilai = peta.get(bagian.strip().casefold())
        if nilai is not None and nilai not in hasil:
            hasil.append(nilai)
    return hasil or list(bawaan)


def baca_saklar(params: Mapping[str, Any], kunci: str, bawaan: bool) -> bool:
    """Nilai ya/tidak: "1", "ya", "true", "on" -> True; "0", "tidak", "false", "off" -> False; lainnya -> bawaan."""
    mentah = (_ambil(params, kunci) or "").casefold()
    if mentah in {"1", "ya", "true", "on"}:
        return True
    if mentah in {"0", "tidak", "false", "off"}:
        return False
    return bawaan


def _angka(teks: str, contoh: int | float) -> int | float | None:
    try:
        x = float(teks)
    except (TypeError, ValueError):
        return None
    if x != x or x in (float("inf"), float("-inf")):
        return None
    return int(round(x)) if isinstance(contoh, int) and not isinstance(contoh, bool) else x


def baca_angka(params: Mapping[str, Any], kunci: str, minimum: int | float, maksimum: int | float,
               bawaan: int | float) -> int | float:
    """Satu angka yang dijepit ke [minimum, maksimum]; tipe (int/float) mengikuti bawaan."""
    mentah = _ambil(params, kunci)
    x = _angka(mentah, bawaan) if mentah else None
    if x is None:
        return bawaan
    return min(max(x, minimum), maksimum)


def baca_rentang(params: Mapping[str, Any], kunci: str, minimum: int | float, maksimum: int | float,
                 bawaan: tuple) -> tuple:
    """Rentang "awal..akhir" (misalnya 2010..2020), dijepit dan ditukar jika terbalik."""
    mentah = _ambil(params, kunci)
    if not mentah or PEMISAH_RENTANG not in mentah:
        return tuple(bawaan)
    kiri, kanan = mentah.split(PEMISAH_RENTANG, 1)
    a, b = _angka(kiri, bawaan[0]), _angka(kanan, bawaan[1])
    if a is None or b is None:
        return tuple(bawaan)
    a, b = sorted((min(max(a, minimum), maksimum), min(max(b, minimum), maksimum)))
    return (a, b)


def format_nilai(nilai: Any) -> str:
    """Nilai filter -> teks URL: daftar dipisah koma, rentang (tuple 2 angka) pakai "..", angka tanpa nol berlebih."""
    if isinstance(nilai, bool):
        return "1" if nilai else "0"
    if isinstance(nilai, tuple) and len(nilai) == 2:
        return f"{format_nilai(nilai[0])}{PEMISAH_RENTANG}{format_nilai(nilai[1])}"
    if isinstance(nilai, (list, tuple, set)):
        return PEMISAH.join(format_nilai(x) for x in nilai)
    if isinstance(nilai, float):
        return f"{nilai:g}"
    return str(nilai)


def _sama(a: Any, b: Any) -> bool:
    if isinstance(a, list) and isinstance(b, (list, tuple)):
        return set(map(str, a)) == set(map(str, b)) and len(a) == len(set(map(str, b)))
    if isinstance(a, tuple) and isinstance(b, tuple):
        return list(a) == list(b)
    return a == b


def buat_params(nilai: Mapping[str, Any], bawaan: Mapping[str, Any]) -> dict[str, str]:
    """Query params untuk filter aktif. Nilai yang sama dengan bawaan tidak ditulis supaya tautan pendek."""
    return {k: format_nilai(v) for k, v in nilai.items() if not (k in bawaan and _sama(v, bawaan[k]))}


def terapkan(params: MutableMapping[str, Any], baru: Mapping[str, str], kunci: Sequence[str]) -> bool:
    """Samakan params dengan `baru` untuk kunci yang dikelola; kunci lain tidak disentuh.

    Hanya menulis jika ada perubahan (menulis query params bisa memicu pembaruan URL di peramban).
    Mengembalikan True jika ada yang berubah.
    """
    berubah = False
    for k in kunci:
        if k in baru:
            if _ambil(params, k) != baru[k]:
                params[k] = baru[k]
                berubah = True
        elif k in params:
            del params[k]
            berubah = True
    return berubah
