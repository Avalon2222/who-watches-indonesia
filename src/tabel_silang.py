"""Tabel silang: hitung satu berkas data menurut dua kolom kategori sekaligus (baris × kolom), lengkap dengan jumlahnya.

Klasemen menjawab "siapa yang paling besar" untuk satu kolom kategori. Pertanyaan berikutnya biasanya menyilangkan dua
kolom: berapa kejadian per negara per tahun, berapa nilai kontrak per instansi per jenis, berapa kapal per bendera per
jenis. Modul ini menyusun tabel silang (pivot) dari dua kolom kategori: tiap sel berisi jumlah baris, total, atau
rata-rata satu kolom angka; kategori terbesar di tiap sumbu dipertahankan dan sisanya dilipat menjadi satu baris atau
kolom "lainnya" supaya tabelnya tetap terbaca dan totalnya tetap utuh; tepi tabel selalu memuat jumlahnya. Semua
fungsi murni (tanpa Streamlit) supaya mudah dites; ``app.py`` cukup memanggil :func:`muat_berkas_silang` sekali
(di-cache) lalu :func:`hitung` setiap kali pilihannya berubah.


"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.cuplikan import FOLDER_DATA, daftar_berkas
from src.dua_periode import format_angka, ke_waktu, kolom_angka, kolom_waktu, muat_tabel
from src.klasemen import BARIS, RATA, TOTAL, _NAMA_BUKAN_KATEGORI, _NAMA_DIJUMLAH, angka_bawaan, kolom_kategori
from src.penyaring import ke_angka, teks_seri

JUDUL = "🧮 Tabel silang"
PENGANTAR = (
    "Pilih satu berkas data lalu dua kolom kategori: satu untuk baris, satu untuk kolom. Tiap sel berisi jumlah baris, "
    "total, atau rata-rata satu kolom angka untuk pasangan kategori itu. Kategori terbesar dipertahankan, sisanya "
    "dilipat menjadi \"lainnya\", dan tepi tabel selalu memuat jumlahnya; angkanya juga bisa dibaca sebagai persen dari "
    "total, per baris, atau per kolom."
)
TANPA_DATA = "Tidak ada berkas data dengan dua kolom kategori yang bisa disilangkan."
BERKAS_CONTOH = "katalog_satelit.csv"
#: Pasangan ``(baris, kolom)`` contoh untuk terminal, README, dan tes.
CONTOH = ('kelas', 'orbit_gcat')
UKURAN = (BARIS, TOTAL, RATA)
LAINNYA = "lainnya"
#: Label tepi tabel (baris dan kolom terakhir) per ukuran.
TEPI = {BARIS: "Jumlah", TOTAL: "Jumlah", RATA: "Rata-rata"}
PILIHAN_MAKS = (6, 12, 25)
MAKS_KATEGORI = 12
#: Kolom angka bulat dengan nilai berbeda sebanyak ini atau kurang (tahun, kuartal, skor) ikut jadi sumbu kategori.
MAKS_UNIK_ANGKA = 40
#: Akhiran nama sumbu turunan dari kolom tanggal: ``tanggal (tahun)``.
SUFIKS_TAHUN = " (tahun)"
MIN_ANGKA = 0.8


@dataclass(frozen=True)
class Silang:
    """Hasil :func:`hitung`: tabel dengan tepi (baris dan kolom :data:`TEPI`), jumlah kategori asli tiap sumbu, berapa
    yang dilipat ke :data:`LAINNYA`, jumlah baris data yang dihitung, dan jumlah baris yang diabaikan karena salah satu
    kategorinya kosong (atau angkanya tidak terbaca)."""

    baris: str
    kolom: str
    ukuran: str
    angka: str | None
    tabel: pd.DataFrame
    n_baris: int
    n_kolom: int
    dilipat_baris: int
    dilipat_kolom: int
    jumlah_data: int
    kosong: int


def _rasio(cocok: pd.Series) -> float:
    return float(cocok.mean()) if len(cocok) else 0.0


def label_kategori(seri: pd.Series) -> pd.Series:
    """Isi kolom sebagai label teks: spasi dirapikan, kosong/NaN menjadi ``""``, angka bulat tanpa ``,0`` di belakang
    (``2024.0`` -> ``2024``) supaya tahun yang terbaca sebagai pecahan tetap rapi."""
    isi = ke_angka(seri.dropna())
    if len(isi) and _rasio(isi.notna()) >= MIN_ANGKA and (isi.dropna() == isi.dropna().round()).all():
        return ke_angka(seri).map(lambda v: "" if v != v else str(int(v))).astype(str)
    return teks_seri(seri)


def _label_tahun(waktu: pd.Series) -> pd.Series:
    return waktu.dt.year.map(lambda v: "" if v != v else str(int(v))).astype(str)


def seri_sumbu(df: pd.DataFrame, nama: str) -> pd.Series:
    """Label kategori satu sumbu: isi kolom ``nama`` lewat :func:`label_kategori`, atau tahun dari kolom tanggal kalau
    ``nama`` berakhiran :data:`SUFIKS_TAHUN` (``tanggal (tahun)``). ``ValueError`` kalau kolomnya tidak ada."""
    if nama in df.columns:
        return label_kategori(df[nama])
    if nama.endswith(SUFIKS_TAHUN):
        dasar = nama[: -len(SUFIKS_TAHUN)]
        jenis = kolom_waktu(df).get(dasar)
        if jenis in ("tanggal", "epoch"):
            return _label_tahun(ke_waktu(df[dasar], jenis))
    raise ValueError(f"kolom {nama!r} tidak ada di tabel")


def kolom_silang(df: pd.DataFrame) -> list[str]:
    """Sumbu yang bisa dipakai tabel silang, urut kolom: kolom kategori menurut :func:`src.klasemen.kolom_kategori`,
    kolom angka bulat (tahun, kuartal, skor) dengan 2 sampai :data:`MAKS_UNIK_ANGKA` nilai berbeda yang namanya bukan
    pengenal atau ukuran yang dijumlahkan, lalu sumbu tahun turunan dari tiap kolom tanggal (``tanggal (tahun)``)."""
    kategori = set(kolom_kategori(df))
    waktu = kolom_waktu(df)
    hasil: list[str] = []
    for nama in df.columns:
        nama = str(nama)
        if nama in kategori:
            hasil.append(nama)
            continue
        if _NAMA_BUKAN_KATEGORI.search(nama) or _NAMA_DIJUMLAH.search(nama) or waktu.get(nama) in ("tanggal", "epoch"):
            continue
        isi = df[nama].dropna()
        if isi.empty or pd.api.types.is_bool_dtype(isi):
            continue
        angka = ke_angka(isi)
        if _rasio(angka.notna()) < MIN_ANGKA:
            continue
        angka = angka.dropna()
        if not (angka == angka.round()).all():
            continue
        if 2 <= angka.nunique() <= MAKS_UNIK_ANGKA:
            hasil.append(nama)
    hasil.extend(f"{nama}{SUFIKS_TAHUN}" for nama, jenis in waktu.items() if jenis in ("tanggal", "epoch"))
    return hasil


def ukuran_tersedia(df: pd.DataFrame) -> tuple[str, ...]:
    """Semua ukuran kalau ada kolom angka yang layak dijumlahkan; hanya jumlah baris kalau tidak."""
    return UKURAN if kolom_angka(df) else (BARIS,)


def _berulang(label: pd.Series) -> bool:
    label = label[label != ""]
    return bool(len(label)) and label.nunique() < len(label)


def _nilai_berbeda(label: pd.Series) -> int:
    return int(label[label != ""].nunique())


def bawaan(df: pd.DataFrame) -> tuple[str, str, str, str | None]:
    """``(baris, kolom, ukuran, angka)`` awal: baris = sumbu pertama yang nilainya berulang (negara, jenis), kolom =
    sumbu lain dengan nilai berbeda paling sedikit (tahun, status) supaya tabelnya tidak terlalu lebar, ukuran = total
    :func:`src.klasemen.angka_bawaan` atau jumlah baris. ``ValueError`` kalau sumbunya kurang dari dua."""
    sumbu = kolom_silang(df)
    if len(sumbu) < 2:
        raise ValueError("tabel butuh minimal dua kolom kategori untuk disilangkan")
    label = {s: seri_sumbu(df, s) for s in sumbu}
    baris = next((s for s in sumbu if _berulang(label[s])), sumbu[0])
    sisa = [s for s in sumbu if s != baris]
    kolom = min(sisa, key=lambda s: (_nilai_berbeda(label[s]), sumbu.index(s)))
    angka = angka_bawaan(df)
    if angka:
        return baris, kolom, TOTAL, angka
    return baris, kolom, BARIS, None


def label_ukuran(ukuran: str, angka: str | None = None) -> str:
    """``Jumlah baris`` · ``Total korban`` · ``Rata-rata korban``."""
    if ukuran == BARIS:
        return "Jumlah baris"
    return f"{ukuran.capitalize()} {angka}"


def _urut(label: pd.Index, bobot: pd.Series) -> tuple[list[str], bool]:
    """Urutan kategori satu sumbu dan apakah sumbunya angka: naik menurut angka kalau semua labelnya angka (tahun,
    kuartal), selain itu turun menurut bobot lalu nama."""
    nama = [str(l) for l in label]
    try:
        return sorted(nama, key=float), True
    except ValueError:
        return sorted(nama, key=lambda n: (-float(bobot[n]), n)), False


def _lipat(tabel: pd.DataFrame, sumbu: int, urutan: list[str], maks: int, angka: bool) -> tuple[pd.DataFrame, int]:
    """Pertahankan ``maks`` kategori dari ``urutan`` di sumbu 0 (baris) atau 1 (kolom); sisanya dijumlahkan menjadi satu
    kategori :data:`LAINNYA`. Sumbu biasa menyimpan kategori terdepan (terbesar) dan menaruh lainnya di ujung; sumbu
    angka menyimpan nilai terakhir (tahun terbaru) dan menaruh lainnya (tahun-tahun awal) di depan. Mengembalikan tabel
    baru dan jumlah kategori yang dilipat."""
    if maks < 1:
        raise ValueError("maks kategori per sumbu harus minimal 1")
    if angka:
        dipakai, sisa = urutan[-maks:], urutan[:-maks]
    else:
        dipakai, sisa = urutan[:maks], urutan[maks:]
    if sumbu == 0:
        hasil = tabel.loc[dipakai].copy()
        if sisa:
            lainnya = tabel.loc[sisa].sum(axis=0).to_frame(LAINNYA).T
            hasil = pd.concat([lainnya, hasil] if angka else [hasil, lainnya])
    else:
        hasil = tabel[dipakai].copy()
        if sisa:
            hasil.insert(0 if angka else len(hasil.columns), LAINNYA, tabel[sisa].sum(axis=1))
    return hasil, len(sisa)


def hitung(df: pd.DataFrame, baris: str, kolom: str, ukuran: str = BARIS, angka: str | None = None,
           maks: int = MAKS_KATEGORI) -> Silang:
    """Tabel silang ``baris`` × ``kolom`` dengan isi sel menurut ``ukuran``; paling banyak ``maks`` kategori per sumbu
    (sisanya dilipat ke :data:`LAINNYA`) ditambah baris dan kolom tepi :data:`TEPI`. Baris yang salah satu kategorinya
    kosong, atau angkanya tidak terbaca, dihitung di ``kosong`` dan diabaikan. ``ValueError`` kalau kolomnya tidak ada,
    sama, atau ukurannya butuh kolom angka yang tidak diberikan."""
    if baris == kolom:
        raise ValueError("kolom baris dan kolom harus berbeda")
    lb, lk = seri_sumbu(df, baris), seri_sumbu(df, kolom)
    if ukuran not in UKURAN:
        raise ValueError(f"ukuran harus salah satu dari {UKURAN}, bukan {ukuran!r}")
    if ukuran != BARIS and (angka is None or angka not in df.columns):
        raise ValueError(f"ukuran {ukuran!r} butuh kolom angka yang ada di tabel, bukan {angka!r}")
    if ukuran == BARIS:
        angka = None
    ada = (lb != "") & (lk != "")
    nilai = pd.Series(1.0, index=df.index) if angka is None else ke_angka(df[angka])
    ada &= nilai.notna()
    panjang = pd.DataFrame({"b": lb[ada], "k": lk[ada], "v": nilai[ada].astype(float)})
    jumlah = panjang.pivot_table(index="b", columns="k", values="v", aggfunc="sum", fill_value=0.0)
    cacah = panjang.pivot_table(index="b", columns="k", values="v", aggfunc="count", fill_value=0).astype(float)
    n_baris, n_kolom = int(len(jumlah.index)), int(len(jumlah.columns))
    bobot = cacah if ukuran == RATA else jumlah
    urut_b, angka_b = _urut(jumlah.index, bobot.sum(axis=1))
    urut_k, angka_k = _urut(jumlah.columns, bobot.sum(axis=0))
    jumlah, dilipat_b = _lipat(jumlah, 0, urut_b, maks, angka_b)
    cacah, _ = _lipat(cacah, 0, urut_b, maks, angka_b)
    jumlah, dilipat_k = _lipat(jumlah, 1, urut_k, maks, angka_k)
    cacah, _ = _lipat(cacah, 1, urut_k, maks, angka_k)
    tepi = TEPI[ukuran]
    jumlah[tepi] = jumlah.sum(axis=1)
    jumlah.loc[tepi] = jumlah.sum(axis=0)
    cacah[tepi] = cacah.sum(axis=1)
    cacah.loc[tepi] = cacah.sum(axis=0)
    tabel = jumlah / cacah.where(cacah > 0) if ukuran == RATA else jumlah
    tabel.index.name, tabel.columns.name = baris, kolom
    return Silang(baris, kolom, ukuran, angka, tabel, n_baris, n_kolom, dilipat_b, dilipat_k,
                  int(len(panjang)), int((~ada).sum()))


def tanpa_tepi(s: Silang) -> pd.DataFrame:
    """Tabel tanpa baris dan kolom tepi."""
    tepi = TEPI[s.ukuran]
    return s.tabel.drop(index=tepi, columns=tepi)


def muat_berkas_silang(folder: Path = FOLDER_DATA) -> dict[str, pd.DataFrame]:
    """Semua berkas data di ``folder`` yang punya minimal dua sumbu kategori, dipetakan dari jalur relatifnya."""
    folder = Path(folder)
    hasil = {}
    for path in daftar_berkas(folder):
        tabel = muat_tabel(path)
        if tabel is not None and len(kolom_silang(tabel)) >= 2:
            hasil[path.relative_to(folder).as_posix()] = tabel
    return hasil
