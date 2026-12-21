"""Sebaran & pencilan: lima angka ringkasan satu kolom angka, lalu baris mana yang nilainya jauh dari yang lain.

Rata-rata sering menipu: satu kontrak raksasa atau satu tahun dengan korban luar biasa banyak sudah cukup untuk
menggeser rata-rata seluruh kolom. Modul ini meringkas sebaran satu kolom angka dengan cara yang tahan terhadap nilai
ekstrem (minimum, kuartil 1, median, kuartil 3, maksimum), lalu menandai pencilan dengan aturan Tukey: nilai di bawah
``Q1 - k × IQR`` atau di atas ``Q3 + k × IQR``, dengan ``IQR = Q3 - Q1`` dan ``k`` biasanya 1,5 (pencilan umum) atau 3
(pencilan ekstrem). Semua fungsi murni (tanpa Streamlit) supaya mudah dites; ``app.py`` cukup memanggil
:func:`muat_berkas_sebaran` sekali (di-cache) lalu :func:`ringkas` dan :func:`pencilan` setiap kali pilihannya berubah.

Dari terminal::

    python -m src.sebaran                              # berkas dan kolom contoh
    python -m src.sebaran data/berkas.csv nilai        # satu kolom angka di berkas lain
    python -m src.sebaran data/berkas.csv nilai --pengali 3
"""

from __future__ import annotations

import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

from src.cuplikan import FOLDER_DATA, daftar_berkas, ekstensi
from src.dua_periode import format_angka, kolom_angka, muat_tabel
from src.klasemen import angka_bawaan
from src.penyaring import ke_angka

JUDUL = "📐 Sebaran & pencilan"
PENGANTAR = (
    "Pilih satu berkas data dan satu kolom angka. Ringkasannya memakai median dan kuartil, yang tidak mudah tergeser "
    "nilai ekstrem, lalu baris yang nilainya jauh di luar rentang antarkuartil (IQR) ditandai sebagai pencilan supaya "
    "bisa dicek satu per satu: salah ketik, kejadian luar biasa, atau memang begitu datanya."
)
TANPA_DATA = "Tidak ada berkas data dengan kolom angka yang bisa diringkas."
TANPA_PENCILAN = "Tidak ada baris di luar pagar: semua nilainya masih dalam rentang yang wajar untuk kolom ini."
BERKAS_CONTOH = "katalog_satelit.csv"
#: Kolom angka contoh di :data:`BERKAS_CONTOH` untuk terminal, README, dan tes.
CONTOH = "massa_kg"
#: Pengali IQR untuk pagar Tukey: 1,5 untuk pencilan umum, 3 untuk pencilan ekstrem.
PENGALI = 1.5
PILIHAN_PENGALI = (1.5, 3.0)
POSISI = "posisi"
DI_BAWAH, DI_ATAS = "di bawah pagar", "di atas pagar"
KOLOM_STATISTIK = ("statistik", "nilai")
MAKS_CETAK = 10


@dataclass(frozen=True)
class Sebaran:
    """Ringkasan sebaran satu kolom angka beserta pagar pencilannya."""

    kolom: str
    jumlah: int
    kosong: int
    minimum: float
    q1: float
    median: float
    q3: float
    maksimum: float
    rata: float
    simpangan: float
    pengali: float
    batas_bawah: float
    batas_atas: float
    di_bawah: int
    di_atas: int

    @property
    def iqr(self) -> float:
        """Rentang antarkuartil, ``Q3 - Q1``."""
        return self.q3 - self.q1

    @property
    def pencilan(self) -> int:
        """Banyaknya nilai di luar kedua pagar."""
        return self.di_bawah + self.di_atas


def nilai_angka(df: pd.DataFrame, kolom: str) -> pd.Series:
    """Kolom sebagai angka; sel yang bukan angka, boolean, atau tak hingga menjadi NaN."""
    if kolom not in df.columns:
        raise ValueError(f"kolom {kolom!r} tidak ada di tabel")
    angka = ke_angka(df[kolom]).astype(float)
    return angka.where(angka.abs() != math.inf)


def ringkas(df: pd.DataFrame, kolom: str, pengali: float = PENGALI) -> Sebaran:
    """Lima angka ringkasan, rata-rata, simpangan baku, dan pagar Tukey ``Q1 - k × IQR`` .. ``Q3 + k × IQR``.

    Kuartil dihitung dengan interpolasi linear (bawaan pandas). Nilai yang tepat di pagar tidak dihitung sebagai
    pencilan."""
    if not pengali > 0:
        raise ValueError(f"pengali harus lebih dari nol, bukan {pengali!r}")
    seri = nilai_angka(df, kolom)
    isi = seri.dropna()
    if isi.empty:
        raise ValueError(f"kolom {kolom!r} tidak berisi angka")
    q1, median, q3 = (float(isi.quantile(q)) for q in (0.25, 0.5, 0.75))
    iqr = q3 - q1
    bawah, atas = q1 - pengali * iqr, q3 + pengali * iqr
    simpangan = float(isi.std(ddof=1)) if len(isi) > 1 else 0.0
    return Sebaran(
        kolom=kolom, jumlah=int(len(isi)), kosong=int(len(seri) - len(isi)), minimum=float(isi.min()), q1=q1,
        median=median, q3=q3, maksimum=float(isi.max()), rata=float(isi.mean()), simpangan=simpangan,
        pengali=float(pengali), batas_bawah=bawah, batas_atas=atas, di_bawah=int((isi < bawah).sum()),
        di_atas=int((isi > atas).sum()),
    )


def pencilan(df: pd.DataFrame, s: Sebaran) -> pd.DataFrame:
    """Baris yang nilainya di luar pagar ``s``, yang paling jauh dari median lebih dulu, dengan kolom :data:`POSISI`
    di depan. Urutan baris yang sama jauhnya mengikuti urutan di berkas."""
    seri = nilai_angka(df, s.kolom)
    luar = seri[(seri < s.batas_bawah) | (seri > s.batas_atas)]
    jarak = (luar - s.median).abs().sort_values(ascending=False, kind="stable")
    hasil = df.loc[jarak.index].copy()
    hasil.insert(0, POSISI, [DI_ATAS if v > s.batas_atas else DI_BAWAH for v in seri.loc[jarak.index]])
    return hasil.reset_index(drop=True)


def desimal_singkat(nilai: float) -> str:
    """Angka kecil tanpa nol di belakang koma: ``1,5`` · ``3`` · ``22,2``."""
    return f"{nilai:g}".replace(".", ",")


def format_pengali(pengali: float) -> str:
    """``1,5 × IQR`` · ``3 × IQR``."""
    return f"{desimal_singkat(pengali)} × IQR"


def tabel_statistik(s: Sebaran) -> list[dict]:
    """Ringkasan sebaran sebagai baris ``statistik``/``nilai`` yang sudah diformat gaya Indonesia."""
    baris = [
        ("nilai terbaca", s.jumlah), ("baris kosong / bukan angka", s.kosong), ("minimum", s.minimum),
        ("kuartil 1 (Q1)", s.q1), ("median", s.median), ("kuartil 3 (Q3)", s.q3), ("maksimum", s.maksimum),
        ("rata-rata", s.rata), ("simpangan baku", s.simpangan), ("rentang antarkuartil (IQR)", s.iqr),
        (f"pagar bawah (Q1 - {format_pengali(s.pengali)})", s.batas_bawah),
        (f"pagar atas (Q3 + {format_pengali(s.pengali)})", s.batas_atas),
        ("pencilan di bawah", s.di_bawah), ("pencilan di atas", s.di_atas),
    ]
    return [dict(zip(KOLOM_STATISTIK, (nama, format_angka(nilai)))) for nama, nilai in baris]


def teks_ringkasan(s: Sebaran) -> str:
    """Satu kalimat: median dan separuh nilai di tengah, lalu berapa pencilannya."""
    teks = (f"{format_angka(s.jumlah)} nilai {s.kolom}: median {format_angka(s.median)}, separuh nilai di tengah "
            f"antara {format_angka(s.q1)} dan {format_angka(s.q3)}")
    if s.pencilan == 0:
        teks += f"; tidak ada pencilan pada {format_pengali(s.pengali)}"
    else:
        persen = desimal_singkat(round(100 * s.pencilan / s.jumlah, 1))
        bagian = [f"{format_angka(n)} {nama}" for n, nama in ((s.di_bawah, DI_BAWAH), (s.di_atas, DI_ATAS)) if n]
        teks += f"; {format_angka(s.pencilan)} pencilan ({persen} %) pada {format_pengali(s.pengali)}: " + ", ".join(bagian)
    if s.iqr == 0:
        teks += ". IQR nol (lebih dari separuh nilainya sama), jadi setiap nilai yang berbeda terhitung pencilan"
    if s.kosong:
        teks += f". {format_angka(s.kosong)} baris kosong atau bukan angka tidak dihitung"
    return teks + "."


def kolom_bawaan(df: pd.DataFrame) -> str | None:
    """Kolom angka yang paling masuk akal untuk diringkas: yang biasa dijumlahkan (lihat 🏆 Klasemen) kalau ada, kalau
    tidak kolom angka pertama; ``None`` kalau tidak ada kolom angka."""
    return angka_bawaan(df) or next(iter(kolom_angka(df)), None)


def muat_berkas_sebaran(folder: Path = FOLDER_DATA) -> dict[str, pd.DataFrame]:
    """Semua berkas data di ``folder`` yang punya kolom angka, dipetakan dari jalur relatifnya."""
    folder = Path(folder)
    hasil = {}
    for path in daftar_berkas(folder):
        tabel = muat_tabel(path)
        if tabel is not None and kolom_angka(tabel):
            hasil[path.relative_to(folder).as_posix()] = tabel
    return hasil


def sebaran_berkas(berkas: str = BERKAS_CONTOH, kolom: str | None = None, pengali: float = PENGALI,
                   folder: Path = FOLDER_DATA) -> tuple[pd.DataFrame, Sebaran]:
    """Jalan pintas untuk terminal dan tes: baca berkas, pilih kolom (bawaan :func:`kolom_bawaan`), lalu ringkas."""
    tabel = muat_tabel(Path(folder) / berkas)
    if tabel is None:
        raise FileNotFoundError(f"berkas {berkas!r} tidak bisa dibaca sebagai tabel")
    pilihan = kolom_angka(tabel)
    kolom = kolom or kolom_bawaan(tabel)
    if kolom not in pilihan:
        raise ValueError(f"kolom {kolom!r} bukan kolom angka; yang ada: {pilihan}")
    return tabel, ringkas(tabel, kolom, pengali)


def main(argv: list[str] | None = None) -> int:
    """``python -m src.sebaran [berkas [kolom]] [--pengali k]``; tanpa argumen memakai :data:`BERKAS_CONTOH` dan
    :data:`CONTOH`."""
    arg = sys.argv[1:] if argv is None else list(argv)
    pengali = PENGALI
    if "--pengali" in arg:
        i = arg.index("--pengali")
        teks = arg[i + 1] if i + 1 < len(arg) else ""
        try:
            pengali = float(teks.replace(",", "."))
        except ValueError:
            print(f"Gagal: --pengali harus angka, bukan {teks!r}", file=sys.stderr)
            return 1
        arg = arg[:i] + arg[i + 2:]
    berkas = arg[0] if arg else BERKAS_CONTOH
    if berkas.startswith("data/"):
        berkas = berkas[5:]
    kolom = arg[1] if len(arg) >= 2 else (CONTOH if not arg else None)
    try:
        tabel, s = sebaran_berkas(berkas, kolom, pengali)
    except (FileNotFoundError, ValueError) as e:
        print(f"Gagal: {e}", file=sys.stderr)
        return 1
    print(f"{JUDUL} {berkas} · {s.kolom}")
    print(teks_ringkasan(s))
    print(pd.DataFrame(tabel_statistik(s)).to_string(index=False))
    luar = pencilan(tabel, s)
    if not luar.empty:
        print(f"\nPencilan terjauh dari median (paling banyak {MAKS_CETAK}):")
        print(luar.head(MAKS_CETAK).to_string(index=False, max_colwidth=40))
    return 0


def grafik(df: pd.DataFrame, s: Sebaran, template: str | None = None) -> go.Figure:
    """Histogram nilai kolom dengan garis putus-putus di median dan di kedua pagar yang masih di dalam rentang data."""
    isi = nilai_angka(df, s.kolom).dropna()
    fig = go.Figure(go.Histogram(
        x=isi, nbinsx=min(40, max(5, int(math.sqrt(len(isi))))), marker_color="#4C78A8", name=s.kolom,
        hovertemplate=f"{s.kolom}: %{{x}}<br>baris: %{{y}}<extra></extra>",
    ))
    garis = [(s.median, "median", "#F39C12")]
    garis += [(nilai, nama, "#E74C3C") for nilai, nama in ((s.batas_bawah, "pagar bawah"), (s.batas_atas, "pagar atas"))
              if s.minimum <= nilai <= s.maksimum]
    # Median dan pagar sering berdekatan: labelnya disusun bertingkat dan mengarah ke dalam supaya tidak saling menimpa.
    tengah = (s.minimum + s.maksimum) / 2
    for tingkat, (nilai, nama, warna) in enumerate(garis):
        fig.add_vline(x=nilai, line_dash="dash", line_color=warna)
        fig.add_annotation(x=nilai, y=1, yref="paper", yanchor="bottom", yshift=16 * tingkat, showarrow=False,
                           xanchor="left" if nilai <= tengah else "right", text=f"{nama} {format_angka(nilai)}",
                           font={"color": warna})
    fig.update_layout(
        title=f"Sebaran {s.kolom} ({format_angka(s.pencilan)} pencilan pada {format_pengali(s.pengali)})",
        xaxis_title=s.kolom, yaxis_title="banyak baris", showlegend=False, bargap=0.05, height=380,
        margin={"l": 10, "r": 10, "t": 100, "b": 36},
    )
    if template:
        fig.update_layout(template=template)
    return fig


def csv_pencilan(df: pd.DataFrame, s: Sebaran) -> str:
    """Baris pencilan (dengan kolom :data:`POSISI`) sebagai CSV, urutan sama dengan :func:`pencilan`."""
    return pencilan(df, s).to_csv(index=False)


def nama_berkas_csv(berkas: str, s: Sebaran) -> str:
    """``pencilan_kontrak_nilai_usd_1_5iqr.csv`` (huruf kecil, angka, dan garis bawah saja)."""
    nama = Path(berkas).name
    nama = nama[: -len(ekstensi(nama))] if ekstensi(nama) else nama
    pengali = desimal_singkat(s.pengali).replace(",", "_")
    teks = f"pencilan_{nama}_{s.kolom}_{pengali}iqr".lower()
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", teks)).strip("_") + ".csv"


if __name__ == "__main__":
    raise SystemExit(main())
