"""Tren per periode: satu ukuran dari satu berkas data, dihitung ulang per tahun, bulan, minggu, hari, atau jam.

:mod:`src.dua_periode` membandingkan dua titik waktu; modul ini menampilkan perjalanan di antaranya. Setiap periode dari
yang pertama sampai yang terakhir ikut dihitung, termasuk yang tidak punya baris sama sekali, supaya jeda di data tidak
tersembunyi. Di atasnya ada rata-rata bergerak untuk meredam naik turun sesaat, dan catatan kalau periode terakhirnya
belum penuh sehingga belum adil dibandingkan. Semua fungsi murni (tanpa Streamlit) supaya mudah dites; pengenalan kolom
waktu dipinjam dari :mod:`src.dua_periode`.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from src.dua_periode import (
    SATUAN, format_angka, format_persen, ke_waktu, kolom_angka, kolom_waktu, label_periode, persen_perubahan,
    satuan_bawaan,
)
from src.klasemen import _NAMA_DIJUMLAH, BARIS, RATA, TOTAL, angka_bawaan, label_ukuran

JUDUL = "📈 Tren per periode"
PENGANTAR = (
    "Pilih satu berkas data, kolom waktunya, dan ukurannya untuk melihat naik turunnya dari periode pertama sampai "
    "terakhir. Garis rata-rata bergerak meredam naik turun sesaat, dan periode tanpa data tetap ditampilkan supaya "
    "jedanya kelihatan. Datanya bisa dipersempit ke satu kelompok saja, misalnya satu negara atau satu jenis."
)
TANPA_DATA = "Tidak ada berkas data dengan kolom waktu yang bisa dihitung trennya."
UKURAN = (TOTAL, RATA, BARIS)
#: Panjang rata-rata bergerak yang bisa dipilih, dalam periode; 1 berarti tanpa rata-rata bergerak.
PILIHAN_JENDELA = (1, 3, 5, 12)
JENDELA = 3
#: Periode terbaru yang disimpan; tanpa batas, satu tanggal salah ketik bisa menghasilkan jutaan jam kosong.
MAKS_PERIODE = 600
#: Naik atau turun berturut-turut baru disebut di ringkasan kalau sepanjang ini.
MIN_RUNTUN = 3
SEMUA = "semua baris"
#: Kelompok awal untuk berkas yang barisnya saling tumpang tindih, supaya totalnya tidak terhitung ganda.
KELOMPOK_BAWAAN: dict[str, tuple[str, str]] = {}
_FREQ = {"tahun": "Y", "bulan": "M", "minggu": "W-SUN", "hari": "D", "jam": "h"}


@dataclass(frozen=True)
class Tren:
    """Hasil :func:`susun`. ``tabel`` berisi satu baris per periode dengan kolom ``kunci``, ``label``, ``awal``, ``nilai``,
    ``baris``, ``rata_bergerak``, dan ``perubahan`` (persen terhadap periode sebelumnya); dua yang terakhir kosong di
    periode yang belum penuh. ``sampai`` adalah tanggal data terakhir kalau periode terakhirnya belum penuh, ``dipotong``
    banyaknya periode terlama yang tidak disimpan, dan ``tanpa_waktu`` banyaknya baris yang waktunya tidak terbaca."""

    waktu: str
    satuan: str
    ukuran: str
    angka: str | None
    jendela: int
    tabel: pd.DataFrame
    sampai: pd.Timestamp | None
    dipotong: int
    tanpa_waktu: int

    @property
    def kosong(self) -> int:
        """Banyaknya periode tanpa satu baris pun."""
        return int((self.tabel["baris"] == 0).sum())

    @property
    def penuh(self) -> pd.DataFrame:
        """Periode yang datanya lengkap dan nilainya ada: periode terakhir dilewati kalau belum penuh."""
        isi = self.tabel if self.sampai is None else self.tabel.iloc[:-1]
        return isi[isi["nilai"].notna()]


def satuan_tersedia(jenis: str) -> tuple[str, ...]:
    """Satuan yang masuk akal untuk jenis kolom waktunya: kolom tahun tidak bisa dipecah menjadi bulan atau hari."""
    return ("tahun",) if jenis == "tahun" else SATUAN


def ukuran_tersedia(df: pd.DataFrame) -> tuple[str, ...]:
    """Semua ukuran kalau ada kolom angka; hanya jumlah baris kalau tidak."""
    return UKURAN if kolom_angka(df) else (BARIS,)


def bawaan(df: pd.DataFrame) -> tuple[str, str | None]:
    """``(ukuran, angka)`` awal: total kolom yang layak dijumlahkan; kalau tidak ada, rata-rata kolom angka pertama
    (harga, kecepatan, suhu); kalau itu pun tidak ada, jumlah baris. Kolom yang namanya layak dijumlahkan tetapi dilewati
    klasemen tidak dirata-ratakan juga, karena alasan melewatinya (misalnya mata uang campuran) tetap berlaku."""
    total = angka_bawaan(df)
    if total:
        return TOTAL, total
    rata = next((nama for nama in kolom_angka(df) if not _NAMA_DIJUMLAH.search(nama)), None)
    return (RATA, rata) if rata else (BARIS, None)


def pilih_kelompok(df: pd.DataFrame, kolom: str, nilai: str) -> pd.DataFrame:
    """Baris yang ``kolom``-nya persis ``nilai`` (spasi di tepi diabaikan). ``ValueError`` kalau tidak ada yang cocok."""
    if kolom not in df.columns:
        raise ValueError(f"kolom {kolom!r} tidak ada")
    hasil = df[(df[kolom].astype("string").str.strip() == str(nilai).strip()).fillna(False).astype(bool)]
    if hasil.empty:
        raise ValueError(f"tidak ada baris dengan {kolom} = {nilai!r}")
    return hasil


def nilai_kelompok(df: pd.DataFrame, kolom: str) -> list[str]:
    """Isi ``kolom`` yang bisa dipilih, yang barisnya paling banyak lebih dulu lalu menurut abjad."""
    teks = df[kolom].astype("string").str.strip().dropna()
    hitung = teks[teks != ""].value_counts()
    return sorted((str(n) for n in hitung.index), key=lambda n: (-int(hitung[n]), n))


def susun(df: pd.DataFrame, waktu: str, satuan: str | None = None, ukuran: str = BARIS, angka: str | None = None,
          jendela: int = JENDELA) -> Tren:
    """Nilai ``ukuran`` untuk setiap periode dari yang pertama sampai yang terakhir.

    Periode tanpa baris bernilai 0 untuk jumlah baris dan total, dan kosong untuk rata-rata. Periode yang punya baris
    tetapi semua angkanya tidak terbaca selalu kosong, bukan 0. Rata-rata bergerak baru muncul setelah ``jendela``
    periode berturut-turut punya nilai."""
    if ukuran not in UKURAN:
        raise ValueError(f"ukuran harus salah satu dari {UKURAN}, bukan {ukuran!r}")
    if ukuran != BARIS and angka not in df.columns:
        raise ValueError(f"ukuran {ukuran!r} butuh kolom angka yang ada di tabel, bukan {angka!r}")
    if jendela < 1:
        raise ValueError("jendela harus minimal 1")
    jenis = kolom_waktu(df[[waktu]]).get(waktu) if waktu in df.columns else None
    if jenis is None:
        raise ValueError(f"kolom {waktu!r} tidak berisi waktu yang bisa dibaca")
    saat = ke_waktu(df[waktu], jenis)
    satuan = satuan or satuan_bawaan(saat, jenis)
    if satuan not in satuan_tersedia(jenis):
        raise ValueError(f"satuan untuk kolom {waktu!r} harus salah satu dari {satuan_tersedia(jenis)}, bukan {satuan!r}")
    ada = saat.notna()
    periode = saat[ada].dt.to_period(_FREQ[satuan])
    awal, akhir = periode.min(), periode.max()
    panjang = (akhir - awal).n + 1
    dipotong = max(panjang - MAKS_PERIODE, 0)
    semua = pd.period_range(awal + dipotong, akhir, freq=_FREQ[satuan])

    baris = periode.groupby(periode).size().reindex(semua, fill_value=0)
    if ukuran == BARIS:
        nilai = baris.astype(float)
    else:
        grup = pd.to_numeric(df.loc[ada, angka], errors="coerce").groupby(periode)
        nilai = (grup.sum(min_count=1) if ukuran == TOTAL else grup.mean()).reindex(semua).astype(float)
        if ukuran == TOTAL:
            nilai = nilai.mask(baris == 0, 0.0)
    isi = [None if n != n else float(n) for n in nilai]
    tabel = pd.DataFrame({
        "kunci": [str(p) for p in semua],
        "label": [label_periode(p, satuan) for p in semua],
        "awal": semua.start_time,
        "nilai": nilai.to_numpy(),
        "baris": baris.to_numpy(dtype=int),
        "rata_bergerak": nilai.rolling(jendela, min_periods=jendela).mean().to_numpy(),
        "perubahan": pd.Series([None] + [persen_perubahan(a, b) for a, b in zip(isi, isi[1:])], dtype=float),
    })
    # Kolom tahun tidak menyimpan tanggal, jadi penuh tidaknya tahun terakhir tidak bisa diketahui dari datanya.
    terakhir = saat.max()
    belum_penuh = jenis != "tahun" and terakhir.normalize() < akhir.end_time.normalize()
    if belum_penuh:
        # Sebagian tahun dibanding setahun penuh hampir selalu tampak anjlok, jadi persen dan rata-ratanya dikosongkan.
        tabel.loc[len(tabel) - 1, ["perubahan", "rata_bergerak"]] = float("nan")
    return Tren(waktu, satuan, ukuran, angka if ukuran != BARIS else None, jendela, tabel,
                terakhir if belum_penuh else None, dipotong, int((~ada).sum()))


def runtun(t: Tren) -> int:
    """Berapa periode berturut-turut nilainya naik (positif) atau turun (negatif) sampai periode penuh terakhir."""
    nilai = t.penuh["nilai"].tolist()
    hasil = 0
    for lama, baru in zip(reversed(nilai[:-1]), reversed(nilai)):
        arah = (baru > lama) - (baru < lama)
        if arah == 0 or hasil * arah < 0:
            break
        hasil += arah
    return hasil


def _tanggal(t: pd.Timestamp) -> str:
    return label_periode(pd.Period(t, freq="D"), "hari")


def teks_ringkasan(t: Tren) -> str:
    """Rentang, periode tertinggi dan terendah, perubahan terakhir, lalu catatan tentang data yang belum lengkap."""
    tabel, penuh = t.tabel, t.penuh
    teks = (f"{label_ukuran(t.ukuran, t.angka)} per {t.satuan}, {tabel['label'].iloc[0]} sampai "
            f"{tabel['label'].iloc[-1]} ({format_angka(len(tabel))} periode).")
    if len(penuh):
        atas, bawah = penuh.loc[penuh["nilai"].idxmax()], penuh.loc[penuh["nilai"].idxmin()]
        teks += f" Tertinggi {atas['label']} ({format_angka(atas['nilai'])})"
        teks += f", terendah {bawah['label']} ({format_angka(bawah['nilai'])})." if atas["nilai"] != bawah["nilai"] else "."
        akhir = penuh.iloc[-1]
        if akhir["perubahan"] == akhir["perubahan"]:
            sebelum = tabel["label"].iloc[penuh.index[-1] - 1]
            teks += f" {akhir['label']}: {format_angka(akhir['nilai'])}, {format_persen(akhir['perubahan'])} dari {sebelum}."
        r = runtun(t)
        if abs(r) >= MIN_RUNTUN:
            teks += f" Sudah {'naik' if r > 0 else 'turun'} {abs(r)} periode berturut-turut."
    if t.sampai is not None:
        teks += (f" Data {tabel['label'].iloc[-1]} baru sampai {_tanggal(t.sampai)}, jadi periode itu belum ikut "
                 "dibandingkan.")
    if t.kosong:
        teks += f" {format_angka(t.kosong)} periode tidak punya baris."
    if t.dipotong:
        teks += f" {format_angka(t.dipotong)} periode terlama tidak ditampilkan."
    if t.tanpa_waktu:
        teks += f" {format_angka(t.tanpa_waktu)} baris tanpa {t.waktu} diabaikan."
    return teks
