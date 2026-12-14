"""Format angka gaya Indonesia yang ringkas dan mudah dibaca: ``1,2 rb``, ``3,4 jt``, ``5,6 M``, ``7,8 T``.

Dipakai untuk metrik dan tabel supaya angka besar tidak memenuhi layar.
"""
from __future__ import annotations

import math

KOSONG = "–"
SATUAN = [(1e12, "T"), (1e9, "M"), (1e6, "jt"), (1e3, "rb")]


def _kosong(nilai) -> bool:
    try:
        return nilai is None or math.isnan(float(nilai))
    except (TypeError, ValueError):
        return True


def _desimal_id(teks: str) -> str:
    """Tukar pemisah gaya Inggris (``1,234.5``) jadi gaya Indonesia (``1.234,5``)."""
    return teks.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def singkat(nilai, desimal: int = 1) -> str:
    """``1234`` -> ``1,2 rb`` · ``2500000`` -> ``2,5 jt`` · ``-3e9`` -> ``-3,0 M`` · ``None`` -> ``–``."""
    if _kosong(nilai):
        return KOSONG
    x = float(nilai)
    besar = abs(x)
    tanda = "-" if x < 0 else ""
    for i, (batas, nama) in enumerate(SATUAN):
        if besar >= batas:
            hasil = round(besar / batas, desimal)
            if hasil >= 1000 and i > 0:
                batas, nama = SATUAN[i - 1]
                hasil = round(besar / batas, desimal)
            return f"{tanda}{_desimal_id(f'{hasil:.{desimal}f}')} {nama}"
    if round(besar, desimal) >= 1000:
        return f"{tanda}{_desimal_id(f'{1:.{desimal}f}')} rb"
    teks = f"{besar:.0f}" if besar.is_integer() else f"{besar:.{desimal}f}"
    return tanda + _desimal_id(teks)


def ribuan(nilai, desimal: int = 0) -> str:
    """Angka lengkap dengan titik ribuan: ``1234567`` -> ``1.234.567`` · ``(1234.5, 2)`` -> ``1.234,50``."""
    if _kosong(nilai):
        return KOSONG
    return _desimal_id(f"{float(nilai):,.{desimal}f}")


def persen_dari(bagian, total, desimal: int = 1) -> str:
    """Pangsa ``bagian`` terhadap ``total``: ``(25, 200)`` -> ``12,5%``. Total nol atau kosong -> ``–``."""
    if _kosong(bagian) or _kosong(total) or float(total) == 0:
        return KOSONG
    return _desimal_id(f"{float(bagian) / float(total) * 100:.{desimal}f}") + "%"


def format_tabel(df, kolom=None, gaya: str = "singkat", desimal: int = 1):
    """Salinan DataFrame dengan kolom angka diubah jadi teks berformat (``singkat`` atau ``ribuan``).

    ``kolom`` kosong berarti semua kolom numerik. Kolom bool dan non-angka dibiarkan apa adanya.
    """
    import pandas as pd

    if gaya not in ("singkat", "ribuan"):
        raise ValueError(f"gaya tidak dikenal: {gaya!r}")
    ubah = singkat if gaya == "singkat" else ribuan
    hasil = df.copy()
    if kolom is None:
        kolom = [
            k for k in hasil.columns
            if pd.api.types.is_numeric_dtype(hasil[k]) and not pd.api.types.is_bool_dtype(hasil[k])
        ]
    for k in kolom:
        hasil[k] = [ubah(v, desimal) for v in hasil[k]]
    return hasil


def main(argv=None) -> int:
    """CLI: ``python -m src.angka_singkat 1234567 [desimal]`` mencetak versi ringkas dan lengkapnya."""
    import sys

    argumen = list(sys.argv[1:] if argv is None else argv)
    if not argumen:
        print("Pakai: python -m src.angka_singkat ANGKA [DESIMAL]")
        return 2
    try:
        nilai = float(argumen[0].replace("_", ""))
        desimal = int(argumen[1]) if len(argumen) > 1 else 1
    except ValueError:
        print(f"Bukan angka: {' '.join(argumen)}")
        return 2
    print(f"{singkat(nilai, desimal)}\t{ribuan(nilai, desimal if not nilai.is_integer() else 0)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
