"""Klasemen: urutkan kategori dalam satu berkas data menurut satu ukuran, lalu tampilkan N teratas atau terbawah.

Pertanyaan pertama orang pada tabel apa pun biasanya "siapa yang paling besar?". Modul ini menjawabnya untuk semua
berkas di folder ``data/``: kolom kategori (negara, provinsi, operator, jenis) dikenali dari isinya, kolom angka
dipinjam dari :mod:`src.dua_periode`, lalu kategori diurutkan menurut total, rata-rata, atau maksimum satu kolom
angka, atau sekadar jumlah barisnya. Peringkat memakai aturan kompetisi (nilai sama berbagi posisi, posisi
berikutnya dilompati), pangsa dihitung terhadap total seluruh kategori, dan kategori di luar N dilipat menjadi satu
baris "lainnya" supaya totalnya tetap utuh. Semua fungsi murni (tanpa Streamlit) supaya mudah dites; ``app.py``
cukup memanggil :func:`muat_berkas_kategori` sekali (di-cache) lalu :func:`susun` setiap kali pilihannya berubah.

Dari terminal::

    python -m src.klasemen                                     # berkas contoh, kategori & ukuran bawaan, 10 teratas
    python -m src.klasemen data/berkas.csv negara total korban 5 terbawah
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

from src.cuplikan import FOLDER_DATA, daftar_berkas
from src.dua_periode import format_angka, kolom_angka, kolom_waktu, muat_tabel

JUDUL = "🏆 Klasemen"
PENGANTAR = (
    "Pilih satu berkas data, kolom kategorinya (misalnya negara atau provinsi), dan ukurannya: total, rata-rata, atau "
    "maksimum satu kolom angka, atau sekadar jumlah baris. Kategori lalu diurutkan dari yang terbesar (atau terkecil) "
    "dengan pangsanya terhadap total; kategori di luar daftar dilipat menjadi satu baris supaya totalnya tetap utuh."
)
TANPA_DATA = "Tidak ada berkas data dengan kolom kategori yang bisa diurutkan."
BERKAS_CONTOH = "katalog_satelit.csv"
TOTAL, RATA, MAKS, BARIS = "total", "rata-rata", "maksimum", "jumlah baris"
UKURAN = (TOTAL, RATA, MAKS, BARIS)
TERATAS, TERBAWAH = "teratas", "terbawah"
ARAH = (TERATAS, TERBAWAH)
PILIHAN_N = (5, 10, 20)
N_BAWAAN = 10
MIN_UNIK = 2
MAKS_UNIK = 500
MAKS_PANJANG = 60
MIN_ANGKA = 0.8
# Nama kolom yang bukan kategori walau isinya teks: tautan dan keterangan, pengenal (id, kode, callsign), kolom waktu dan
# koordinat yang tidak terbaca sebagai angka, serta kolom terjemahan (``nama_en``) dan kode ISO yang menggandakan kolom lain.
_NAMA_BUKAN_KATEGORI = re.compile(
    r"url|link|tautan|sumber|keterangan|deskripsi|catatan|ringkasan|judul|title|alamat|geometry|koordinat|coordinat|"
    r"tanggal|date|waktu|time|jam|lintang|bujur|latitude|longitude|callsign|alias|iso\d|_en$|id$|"
    r"(^|_)(id|kode|imo|mmsi|norad|icao24|icao|iata|nomor|no|hash|txid|lat|lon|lng)($|_)",
    re.IGNORECASE,
)
# Kolom angka yang masuk akal dijumlahkan (jumlah, nilai uang, korban, durasi, panjang, ...); elevasi, magnitudo, harga,
# atau kecepatan tidak, jadi ukuran bawaannya jumlah baris.
_NAMA_DIJUMLAH = re.compile(
    r"jumlah|total|korban|nilai|anggaran|realisasi|durasi|kapasitas|panjang|^n_|count|btc|usd|gbp|massa|penduduk|dwt|"
    r"muatan|belanja|kejadian|relasi|simpul|vessel|skor|luas|plafon|dibayar|diikat|tiv|juta|miliar|ribu|hari|menit|km",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Baris:
    """Satu kategori di klasemen: posisi (aturan kompetisi), nama, nilai ukurannya, jumlah baris datanya, dan pangsa (%)
    terhadap total semua kategori (``None`` kalau ukurannya tidak bisa dijumlahkan atau totalnya tidak positif)."""

    peringkat: int
    kategori: str
    nilai: float
    baris: int
    pangsa: float | None


@dataclass(frozen=True)
class Klasemen:
    """Hasil :func:`susun`: N baris teratas/terbawah, sisanya terlipat di ``sisa`` (``None`` kalau tidak ada atau tidak
    bisa dijumlahkan), total semua kategori (``None`` untuk rata-rata/maksimum), dan jumlah baris tanpa kategori."""

    kategori: str
    ukuran: str
    angka: str | None
    arah: str
    n: int
    baris: list[Baris]
    sisa: Baris | None
    jumlah_kategori: int
    total: float | None
    kosong: int


def _rasio(cocok: pd.Series) -> float:
    return float(cocok.mean()) if len(cocok) else 0.0


def kolom_kategori(df: pd.DataFrame) -> list[str]:
    """Kolom teks yang layak jadi kategori: bukan kolom waktu, pengenal, tautan, atau keterangan; isinya bukan angka;
    punya :data:`MIN_UNIK` sampai :data:`MAKS_UNIK` nilai berbeda; dan rata-rata panjangnya <= :data:`MAKS_PANJANG`."""
    waktu = kolom_waktu(df)
    hasil = []
    for nama in df.columns:
        nama = str(nama)
        if nama in waktu or _NAMA_BUKAN_KATEGORI.search(nama):
            continue
        isi = df[nama].dropna()
        if isi.empty:
            continue
        if not pd.api.types.is_bool_dtype(isi) and _rasio(pd.to_numeric(isi, errors="coerce").notna()) >= MIN_ANGKA:
            continue
        teks = isi.astype(str).str.strip()
        teks = teks[teks != ""]
        unik = teks.nunique()
        if unik < MIN_UNIK or unik > MAKS_UNIK or teks.str.len().mean() > MAKS_PANJANG:
            continue
        hasil.append(nama)
    return hasil


def ukuran_tersedia(df: pd.DataFrame) -> tuple[str, ...]:
    """Semua ukuran kalau ada kolom angka; hanya jumlah baris kalau tidak."""
    return UKURAN if kolom_angka(df) else (BARIS,)


def kategori_bawaan(df: pd.DataFrame) -> str:
    """Kolom kategori pertama yang nilainya berulang (negara, provinsi, jenis); kalau semuanya unik per baris (nama),
    kolom kategori pertama. ``ValueError`` kalau tidak ada kolom kategori."""
    kategori = kolom_kategori(df)
    if not kategori:
        raise ValueError("tabel tidak punya kolom kategori")
    for nama in kategori:
        isi = df[nama].dropna()
        if isi.astype(str).str.strip().nunique() < len(isi):
            return nama
    return kategori[0]


def angka_bawaan(df: pd.DataFrame) -> str | None:
    """Kolom angka pertama yang masuk akal dijumlahkan (lihat ``_NAMA_DIJUMLAH``); ``None`` kalau tidak ada."""
    return next((nama for nama in kolom_angka(df) if _NAMA_DIJUMLAH.search(nama)), None)


def bawaan(df: pd.DataFrame) -> tuple[str, str, str | None]:
    """``(kategori, ukuran, angka)`` awal: :func:`kategori_bawaan`, lalu total :func:`angka_bawaan` atau jumlah baris
    kalau tidak ada kolom angka yang layak dijumlahkan."""
    kategori = kategori_bawaan(df)
    angka = angka_bawaan(df)
    if angka:
        return kategori, TOTAL, angka
    return kategori, BARIS, None


def label_ukuran(ukuran: str, angka: str | None = None) -> str:
    """``Jumlah baris`` · ``Total korban`` · ``Rata-rata korban`` · ``Maksimum korban``."""
    if ukuran == BARIS:
        return "Jumlah baris"
    return f"{ukuran.capitalize()} {angka}"


def hitung(df: pd.DataFrame, kategori: str, ukuran: str, angka: str | None = None) -> tuple[pd.DataFrame, int]:
    """Nilai ukuran tiap kategori (kolom ``kategori``, ``nilai``, ``baris``) dan jumlah baris yang kategorinya kosong.
    Kategori yang semua angkanya tidak terbaca ikut dibuang."""
    if ukuran not in UKURAN:
        raise ValueError(f"ukuran harus salah satu dari {UKURAN}, bukan {ukuran!r}")
    if ukuran != BARIS and (angka is None or angka not in df.columns):
        raise ValueError(f"ukuran {ukuran!r} butuh kolom angka yang ada di tabel, bukan {angka!r}")
    kat = df[kategori].astype("string").str.strip()
    ada = kat.notna() & (kat != "")
    kat = kat[ada].astype(str)
    jumlah_baris = kat.groupby(kat).size()
    if ukuran == BARIS:
        nilai = jumlah_baris.astype(float)
    else:
        grup = pd.to_numeric(df.loc[ada, angka], errors="coerce").groupby(kat)
        nilai = {TOTAL: grup.sum(min_count=1), RATA: grup.mean(), MAKS: grup.max()}[ukuran].dropna()
    tabel = pd.DataFrame({"kategori": nilai.index.astype(str), "nilai": nilai.to_numpy(dtype=float),
                          "baris": jumlah_baris.reindex(nilai.index).to_numpy(dtype=int)})
    return tabel.reset_index(drop=True), int((~ada).sum())


def _pangsa(nilai: float, total: float | None) -> float | None:
    return nilai / total * 100 if total is not None and total > 0 else None


def susun(df: pd.DataFrame, kategori: str, ukuran: str = BARIS, angka: str | None = None,
          n: int = N_BAWAAN, arah: str = TERATAS) -> Klasemen:
    """Klasemen ``n`` kategori teratas (atau terbawah) menurut ``ukuran``; nilai sama berbagi posisi dan diurutkan
    menurut nama supaya hasilnya stabil."""
    if arah not in ARAH:
        raise ValueError(f"arah harus salah satu dari {ARAH}, bukan {arah!r}")
    if n < 1:
        raise ValueError("n harus minimal 1")
    tabel, kosong = hitung(df, kategori, ukuran, angka)
    naik = arah == TERBAWAH
    tabel = tabel.sort_values(["nilai", "kategori"], ascending=[naik, True], kind="stable")
    tabel["peringkat"] = tabel["nilai"].rank(method="min", ascending=naik).astype(int)
    total = float(tabel["nilai"].sum()) if ukuran in (TOTAL, BARIS) and len(tabel) else None
    atas, sisa = tabel.head(n), tabel.iloc[n:]
    baris = [Baris(int(r.peringkat), str(r.kategori), float(r.nilai), int(r.baris), _pangsa(float(r.nilai), total))
             for r in atas.itertuples()]
    lipat = None
    if len(sisa) and total is not None:
        jumlah = float(sisa["nilai"].sum())
        lipat = Baris(0, f"{len(sisa)} {kategori} lainnya", jumlah, int(sisa["baris"].sum()), _pangsa(jumlah, total))
    return Klasemen(kategori, ukuran, angka, arah, n, baris, lipat, int(len(tabel)), total, kosong)


def format_pangsa(pangsa: float | None) -> str:
    """``40,2 %`` · ``0,0 %`` · ``–`` kalau tidak terhitung."""
    if pangsa is None or pangsa != pangsa:
        return "–"
    return f"{pangsa:.1f} %".replace(".", ",")


def tabel_klasemen(k: Klasemen) -> list[dict]:
    """Baris tabel siap tampil (teks berformat): posisi, kategori, nilai ukuran, jumlah baris, dan pangsa kalau ada."""
    label = label_ukuran(k.ukuran, k.angka)

    def baris(b: Baris, posisi: str) -> dict:
        d = {"#": posisi, k.kategori: b.kategori, label: format_angka(b.nilai), "Baris": format_angka(b.baris)}
        if k.total is not None:
            d["Pangsa"] = format_pangsa(b.pangsa)
        return d

    hasil = [baris(b, str(b.peringkat)) for b in k.baris]
    if k.sisa is not None:
        hasil.append(baris(k.sisa, "–"))
    return hasil


def teks_ringkasan(k: Klasemen) -> str:
    """Satu kalimat: ``10 teratas dari 45 negara menurut total korban: Ukraina (12.345, pangsa 40,2 %) di posisi 1;
    10 teratas mencakup 85,3 % dari total; 2 baris tanpa negara diabaikan.``"""
    label = label_ukuran(k.ukuran, k.angka).lower()
    if not k.baris:
        return f"Tidak ada {k.kategori} yang bisa diurutkan menurut {label}."
    utama = k.baris[0]
    pangsa = f", pangsa {format_pangsa(utama.pangsa)}" if utama.pangsa is not None else ""
    teks = (f"{len(k.baris)} {k.arah} dari {format_angka(k.jumlah_kategori)} {k.kategori} menurut {label}: "
            f"{utama.kategori} ({format_angka(utama.nilai)}{pangsa}) di posisi {utama.peringkat}")
    if k.total is not None and k.sisa is not None:
        cakupan = sum(b.pangsa or 0 for b in k.baris)
        teks += f"; {len(k.baris)} {k.arah} mencakup {format_pangsa(cakupan)} dari total"
    if k.kosong:
        teks += f"; {format_angka(k.kosong)} baris tanpa {k.kategori} diabaikan"
    return teks + "."


def grafik(k: Klasemen, template: str | None = None) -> go.Figure:
    """Grafik batang mendatar, posisi 1 di paling atas, nilai berformat sebagai label; baris sisa tidak ikut."""
    nama = [b.kategori for b in k.baris][::-1]
    nilai = [b.nilai for b in k.baris][::-1]
    fig = go.Figure(go.Bar(
        x=nilai, y=nama, orientation="h", text=[format_angka(v) for v in nilai], textposition="outside",
        hovertemplate="%{y}: %{text}<extra></extra>", name=label_ukuran(k.ukuran, k.angka),
    ))
    fig.update_layout(
        title=f"{label_ukuran(k.ukuran, k.angka)} per {k.kategori} ({len(k.baris)} {k.arah})",
        xaxis_title=label_ukuran(k.ukuran, k.angka), yaxis_title=k.kategori,
        height=max(260, 70 + 28 * len(nama)), margin={"l": 10, "r": 30, "t": 48, "b": 36}, showlegend=False,
    )
    if template:
        fig.update_layout(template=template)
    return fig


def muat_berkas_kategori(folder: Path = FOLDER_DATA) -> dict[str, pd.DataFrame]:
    """Semua berkas data di ``folder`` yang punya kolom kategori, dipetakan dari jalur relatifnya (urut nama)."""
    folder = Path(folder)
    hasil = {}
    for path in daftar_berkas(folder):
        tabel = muat_tabel(path)
        if tabel is not None and kolom_kategori(tabel):
            hasil[path.relative_to(folder).as_posix()] = tabel
    return hasil


def klasemen_berkas(berkas: str = BERKAS_CONTOH, kategori: str | None = None, ukuran: str | None = None,
                    angka: str | None = None, n: int = N_BAWAAN, arah: str = TERATAS,
                    folder: Path = FOLDER_DATA) -> Klasemen:
    """Jalan pintas untuk terminal dan tes: pilih berkas lalu isi yang kosong dengan :func:`bawaan`."""
    tabel = muat_tabel(Path(folder) / berkas)
    if tabel is None:
        raise FileNotFoundError(f"berkas {berkas!r} tidak bisa dibaca sebagai tabel")
    k_awal, u_awal, a_awal = bawaan(tabel)
    kategori = kategori or k_awal
    ukuran = ukuran or (u_awal if angka is None else TOTAL)
    if kategori not in kolom_kategori(tabel):
        raise ValueError(f"kolom {kategori!r} bukan kolom kategori; yang ada: {kolom_kategori(tabel)}")
    if ukuran != BARIS:
        angka = angka or a_awal or next(iter(kolom_angka(tabel)), None)
        if angka not in kolom_angka(tabel):
            raise ValueError(f"kolom {angka!r} bukan kolom angka; yang ada: {kolom_angka(tabel)}")
    else:
        angka = None
    return susun(tabel, kategori, ukuran, angka, n, arah)


def main(argv: list[str] | None = None) -> int:
    """``python -m src.klasemen [berkas [kategori [ukuran [angka [n [arah]]]]]]``; ``-`` berarti bawaan."""
    arg = [None if a == "-" else a for a in (sys.argv[1:] if argv is None else argv)] + [None] * 6
    berkas = arg[0] or BERKAS_CONTOH
    if berkas.startswith("data/"):
        berkas = berkas[5:]
    try:
        k = klasemen_berkas(berkas, arg[1], arg[2], arg[3], int(arg[4] or N_BAWAAN), arg[5] or TERATAS)
    except (FileNotFoundError, ValueError) as e:
        print(f"Gagal: {e}", file=sys.stderr)
        return 1
    print(f"{JUDUL} {berkas}")
    print(teks_ringkasan(k))
    for baris in tabel_klasemen(k):
        print("  " + " | ".join(f"{nama}: {nilai}" for nama, nilai in baris.items()))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
