"""Tes modul tabel silang: sumbu kategori, perhitungan sel dan tepi, pelipatan, persen, ringkasan, dan ekspornya."""

import pandas as pd
import pytest

from src import tabel_silang as ts


@pytest.fixture
def kejadian():
    return pd.DataFrame({
        "id": [1, 2, 3, 4, 5, 6, 7, 8],
        "negara": ["Ukraina", "Ukraina", "Sudan", "Sudan", "Myanmar", "Ukraina", None, "Yaman"],
        "tahun": [2024.0, 2025.0, 2025.0, 2024.0, 2025.0, 2025.0, 2025.0, None],
        "jenis": ["perang", "perang", "kudeta", "perang", "kudeta", "kudeta", "perang", "perang"],
        "korban": [100, 200, 300, 50, 10, "tidak ada", 7, 6],
        "tanggal": ["2024-01-05", "2025-02-06", "2025-03-07", "2024-04-08", "2025-05-09", "2025-06-10",
                    "2025-07-11", "2025-08-12"],
        "catatan": [f"catatan panjang yang berbeda untuk baris nomor {i} " * 3 for i in range(8)],
    })


def test_label_kategori_merapikan_teks_dan_tahun_pecahan():
    assert list(ts.label_kategori(pd.Series([2024.0, None, 2025.0]))) == ["2024", "", "2025"]
    assert list(ts.label_kategori(pd.Series([" a ", None, ""]))) == ["a", "", ""]
    assert list(ts.label_kategori(pd.Series([1.5, 2.0]))) == ["1.5", "2.0"], "pecahan sungguhan tidak dibulatkan"


def test_kolom_silang_memilih_kategori_tahun_dan_sumbu_tanggal(kejadian):
    assert ts.kolom_silang(kejadian) == ["negara", "tahun", "jenis", "tanggal (tahun)"]
    tanpa_tanggal = kejadian.drop(columns=["tanggal", "tahun"])
    assert ts.kolom_silang(tanpa_tanggal) == ["negara", "jenis"], "korban adalah ukuran, bukan sumbu; id pengenal"
    banyak = pd.DataFrame({"skor": list(range(ts.MAKS_UNIK_ANGKA + 1)) * 2, "kelas": ["a", "b"] * (ts.MAKS_UNIK_ANGKA + 1)})
    assert ts.kolom_silang(banyak) == ["kelas"], "angka dengan terlalu banyak nilai berbeda bukan sumbu"
    assert ts.ukuran_tersedia(kejadian) == ts.UKURAN
    assert ts.ukuran_tersedia(kejadian[["negara", "jenis"]]) == (ts.BARIS,)


def test_seri_sumbu_menurunkan_tahun_dari_tanggal(kejadian):
    assert list(ts.seri_sumbu(kejadian, "tanggal (tahun)")) == ["2024", "2025", "2025", "2024", "2025", "2025", "2025", "2025"]
    assert list(ts.seri_sumbu(kejadian, "jenis")) == list(kejadian["jenis"])
    with pytest.raises(ValueError):
        ts.seri_sumbu(kejadian, "tidak_ada")
    with pytest.raises(ValueError):
        ts.seri_sumbu(kejadian, "negara (tahun)")


def test_bawaan_memilih_baris_berulang_dan_kolom_tersempit(kejadian):
    assert ts.bawaan(kejadian) == ("negara", "tahun", ts.TOTAL, "korban")
    assert ts.bawaan(kejadian[["negara", "jenis"]]) == ("negara", "jenis", ts.BARIS, None)
    with pytest.raises(ValueError):
        ts.bawaan(kejadian[["negara", "korban"]])


def test_hitung_jumlah_baris_dengan_tepi(kejadian):
    s = ts.hitung(kejadian, "negara", "jenis")
    assert list(s.tabel.index) == ["Ukraina", "Sudan", "Myanmar", "Yaman", "Jumlah"], "turun menurut jumlah lalu nama"
    assert list(s.tabel.columns) == ["perang", "kudeta", "Jumlah"]
    assert s.tabel.to_numpy().tolist() == [[2, 1, 3], [1, 1, 2], [0, 1, 1], [1, 0, 1], [4, 3, 7]]
    assert (s.tabel.index.name, s.tabel.columns.name) == ("negara", "jenis")
    assert (s.n_baris, s.n_kolom, s.dilipat_baris, s.dilipat_kolom) == (4, 2, 0, 0)
    assert (s.jumlah_data, s.kosong, s.ukuran, s.angka) == (7, 1, ts.BARIS, None)
    assert ts.tanpa_tepi(s).shape == (4, 2)


def test_hitung_total_dan_rata_rata_kolom_angka(kejadian):
    total = ts.hitung(kejadian, "negara", "tahun", ts.TOTAL, "korban")
    assert list(total.tabel.index) == ["Sudan", "Ukraina", "Myanmar", "Jumlah"]
    assert list(total.tabel.columns) == ["2024", "2025", "Jumlah"], "sumbu angka diurutkan menaik"
    assert total.tabel.to_numpy().tolist() == [[50, 300, 350], [100, 200, 300], [0, 10, 10], [150, 510, 660]]
    assert (total.jumlah_data, total.kosong) == (5, 3), "korban tak terbaca, negara kosong, tahun kosong diabaikan"
    rata = ts.hitung(kejadian, "negara", "tahun", ts.RATA, "korban")
    assert list(rata.tabel.index) == ["Sudan", "Ukraina", "Myanmar", "Rata-rata"], "bobot rata-rata = jumlah baris"
    assert rata.tabel.loc["Ukraina"].tolist() == [100, 200, 150]
    assert rata.tabel.loc["Sudan"].tolist() == [50, 300, 175]
    assert rata.tabel.loc["Myanmar", "2024"] != rata.tabel.loc["Myanmar", "2024"], "sel tanpa data = NaN, bukan 0"
    assert rata.tabel.loc["Rata-rata"].tolist() == [75, 170, 132], "tepi rata-rata dihitung dari semua baris"


def test_hitung_melipat_kategori_di_luar_maks(kejadian):
    s = ts.hitung(kejadian, "negara", "jenis", maks=1)
    assert list(s.tabel.index) == ["Ukraina", ts.LAINNYA, "Jumlah"]
    assert list(s.tabel.columns) == ["perang", ts.LAINNYA, "Jumlah"]
    assert s.tabel.to_numpy().tolist() == [[2, 1, 3], [2, 2, 4], [4, 3, 7]], "total tetap utuh"
    assert (s.dilipat_baris, s.dilipat_kolom) == (3, 1)
    tahun = ts.hitung(kejadian, "jenis", "tahun", maks=1)
    assert list(tahun.tabel.columns) == [ts.LAINNYA, "2025", "Jumlah"], "sumbu angka menyimpan nilai terbaru"
    assert tahun.tabel.loc["Jumlah"].tolist() == [2, 5, 7]
    turunan = ts.hitung(kejadian, "jenis", "tanggal (tahun)")
    assert turunan.tabel.to_numpy().tolist() == [[2, 3, 5], [0, 3, 3], [2, 6, 8]]


def test_hitung_menolak_masukan_yang_salah(kejadian):
    with pytest.raises(ValueError):
        ts.hitung(kejadian, "negara", "negara")
    with pytest.raises(ValueError):
        ts.hitung(kejadian, "negara", "tidak_ada")
    with pytest.raises(ValueError):
        ts.hitung(kejadian, "negara", "jenis", "median", "korban")
    with pytest.raises(ValueError):
        ts.hitung(kejadian, "negara", "jenis", ts.TOTAL)
    with pytest.raises(ValueError):
        ts.hitung(kejadian, "negara", "jenis", maks=0)
    kosong = ts.hitung(kejadian[kejadian["negara"].isna()], "negara", "jenis")
    assert (kosong.jumlah_data, kosong.kosong) == (0, 1) and kosong.tabel.shape == (1, 1)


def test_berkas_contoh_dan_pasangan_contoh_dari_data_asli():
    tabel = ts.muat_berkas_silang()
    assert ts.BERKAS_CONTOH in tabel
    assert all(len(ts.kolom_silang(t)) >= 2 for t in tabel.values())
    df = tabel[ts.BERKAS_CONTOH]
    sumbu = ts.kolom_silang(df)
    assert ts.CONTOH[0] in sumbu and ts.CONTOH[1] in sumbu and ts.CONTOH[0] != ts.CONTOH[1]
    baris, kolom, ukuran, angka = ts.bawaan(df)
    assert baris in sumbu and kolom in sumbu and baris != kolom
    s = ts.hitung(df, *ts.CONTOH)
    inti = ts.tanpa_tepi(s)
    assert inti.shape[0] >= 2 and inti.shape[1] >= 2
    assert inti.shape[0] <= ts.MAKS_KATEGORI + 1 and inti.shape[1] <= ts.MAKS_KATEGORI + 1
    assert s.tabel.loc["Jumlah", "Jumlah"] == pytest.approx(inti.to_numpy().sum()) == s.jumlah_data
    awal = ts.hitung(df, baris, kolom, ukuran, angka)
    assert awal.jumlah_data + awal.kosong == len(df)
