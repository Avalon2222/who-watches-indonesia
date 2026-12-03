"""Filter yang tersimpan di URL (query params).

APA: fungsi murni untuk membaca nilai filter dari query params dengan aman (nilai asing diabaikan,
angka dijepit ke rentang yang sah) dan menuliskannya kembali dalam bentuk pendek. MENGAPA: tampilan
yang sudah difilter bisa dibagikan lewat satu tautan, dan tautan rusak tidak membuat aplikasi error.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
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
