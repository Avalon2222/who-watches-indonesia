"""Tes modul tabel silang: sumbu kategori, perhitungan sel dan tepi, pelipatan, persen, ringkasan, dan ekspornya."""
import io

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


def test_persen_dari_total_per_baris_dan_per_kolom(kejadian):
    s = ts.hitung(kejadian, "negara", "jenis")
    total = ts.persen(s, ts.PERSEN_TOTAL)
    assert total.loc["Ukraina", "perang"] == pytest.approx(2 / 7 * 100)
    assert total.loc["Jumlah", "Jumlah"] == 100
    baris = ts.persen(s, ts.PERSEN_BARIS)
    assert baris.loc["Ukraina"].tolist() == pytest.approx([200 / 3, 100 / 3, 100])
    assert baris.loc["Myanmar"].tolist() == [0, 100, 100]
    kolom = ts.persen(s, ts.PERSEN_KOLOM)
    assert kolom.loc["Jumlah"].tolist() == [100, 100, 100]
    assert kolom.loc["Ukraina", "perang"] == 50
    assert ts.tampilan(s, ts.ANGKA) is s.tabel
    assert ts.tampilan_tersedia(s) == ts.TAMPILAN
    rata = ts.hitung(kejadian, "negara", "jenis", ts.RATA, "korban")
    assert ts.tampilan_tersedia(rata) == (ts.ANGKA,)
    with pytest.raises(ValueError):
        ts.persen(rata)
    with pytest.raises(ValueError):
        ts.persen(s, "persen miring")
    with pytest.raises(ValueError):
        ts.tampilan(s, "miring")


def test_tabel_teks_berformat_indonesia(kejadian):
    s = ts.hitung(kejadian, "negara", "tahun", ts.TOTAL, "korban")
    teks = ts.tabel_teks(s)
    assert list(teks.columns) == ["negara", "2024", "2025", "Jumlah"]
    assert teks.iloc[0].tolist() == ["Sudan", "50", "300", "350"]
    assert teks.iloc[-1].tolist() == ["Jumlah", "150", "510", "660"]
    persen = ts.tabel_teks(s, ts.PERSEN_BARIS)
    assert persen.iloc[1].tolist() == ["Ukraina", "33,3 %", "66,7 %", "100,0 %"]
    rata = ts.tabel_teks(ts.hitung(kejadian, "negara", "tahun", ts.RATA, "korban"))
    assert rata.iloc[2].tolist() == ["Myanmar", "–", "10", "10"]
    assert ts.format_persen(None) == "–" and ts.format_persen(12.345) == "12,3 %"


def test_sel_terbesar_dan_ringkasan(kejadian):
    s = ts.hitung(kejadian, "negara", "jenis")
    assert ts.sel_terbesar(s) == ("Ukraina", "perang", 2.0)
    assert ts.teks_ringkasan(s) == ("Jumlah baris per negara × jenis dari 7 baris: 4 negara × 2 jenis; sel terbesar "
                                    "Ukraina × perang = 2; 1 baris tanpa negara atau jenis diabaikan.")
    lipat = ts.hitung(kejadian, "negara", "jenis", maks=1)
    assert ts.sel_terbesar(lipat) == ("Ukraina", "perang", 2.0), "lainnya dan tepi tidak ikut"
    assert ts.teks_ringkasan(lipat) == (
        "Jumlah baris per negara × jenis dari 7 baris: 1 dari 4 negara (3 dilipat ke lainnya) × 1 dari 2 jenis "
        "(1 dilipat ke lainnya); sel terbesar Ukraina × perang = 2; 1 baris tanpa negara atau jenis diabaikan.")
    total = ts.hitung(kejadian, "negara", "tahun", ts.TOTAL, "korban")
    assert ts.teks_ringkasan(total) == ("Total korban per negara × tahun dari 5 baris: 3 negara × 2 tahun; sel terbesar "
                                        "Sudan × 2025 = 300; 3 baris tanpa negara atau tahun diabaikan.")
    kosong = ts.hitung(kejadian[kejadian["negara"].isna()], "negara", "jenis")
    assert ts.sel_terbesar(kosong) is None
    assert ts.teks_ringkasan(kosong) == "Jumlah baris per negara × jenis dari 0 baris: tidak ada baris yang bisa dihitung."


def test_silang_berkas_mengisi_pilihan_yang_kosong(kejadian, tmp_path):
    kejadian.to_csv(tmp_path / "kejadian.csv", index=False)
    s = ts.silang_berkas("kejadian.csv", folder=tmp_path)
    assert (s.baris, s.kolom, s.ukuran, s.angka) == ("negara", "tahun", ts.TOTAL, "korban")
    s = ts.silang_berkas("kejadian.csv", "jenis", folder=tmp_path)
    assert (s.baris, s.kolom) == ("jenis", "tahun")
    s = ts.silang_berkas("kejadian.csv", "tahun", folder=tmp_path)
    assert (s.baris, s.kolom) == ("tahun", "negara"), "kolom bawaan sama dengan baris, jadi pakai baris bawaan"
    s = ts.silang_berkas("kejadian.csv", "jenis", "negara", ts.BARIS, "korban", folder=tmp_path)
    assert (s.ukuran, s.angka) == (ts.BARIS, None)
    s = ts.silang_berkas("kejadian.csv", "jenis", "negara", angka="korban", folder=tmp_path)
    assert s.ukuran == ts.TOTAL
    with pytest.raises(FileNotFoundError):
        ts.silang_berkas("tidak_ada.csv", folder=tmp_path)
    with pytest.raises(ValueError):
        ts.silang_berkas("kejadian.csv", "negara", "catatan", folder=tmp_path)
    with pytest.raises(ValueError):
        ts.silang_berkas("kejadian.csv", "negara", "jenis", ts.RATA, "id", folder=tmp_path)


def test_main_mencetak_tabel_contoh_dan_menolak_masukan_salah(capsys):
    assert ts.main([]) == 0
    keluar = capsys.readouterr().out
    assert keluar.startswith(f"{ts.JUDUL} {ts.BERKAS_CONTOH}")
    assert ts.CONTOH[0] in keluar and "Jumlah" in keluar
    assert ts.main([f"data/{ts.BERKAS_CONTOH}", *ts.CONTOH, "--persen", "baris"]) == 0
    baris = capsys.readouterr().out.splitlines()
    tabel = [b for b in baris[2:] if not b.startswith("  ...")]
    assert all(b.rstrip().endswith("100,0 %") for b in tabel[1:]), "kolom tepi selalu dicetak"
    assert ts.main([ts.BERKAS_CONTOH]) == 0, "tanpa pasangan kolom memakai bawaan"
    assert ts.main(["tidak_ada.csv"]) == 1
    assert capsys.readouterr().err.startswith("Gagal:")
    assert ts.main(["--persen", "miring"]) == 1
    assert ts.main([ts.BERKAS_CONTOH, ts.CONTOH[0], ts.CONTOH[0]]) == 1


def test_grafik_peta_panas_tanpa_tepi(kejadian):
    s = ts.hitung(kejadian, "negara", "jenis")
    fig = ts.grafik(s, template="plotly_dark")
    assert fig.data[0].type == "heatmap"
    assert len(fig.data[0].z) == 4 and len(fig.data[0].z[0]) == 2, "tepi tidak digambar"
    assert list(fig.data[0].x) == ["perang", "kudeta"]
    assert list(fig.data[0].y) == ["Yaman", "Myanmar", "Sudan", "Ukraina"], "baris pertama tabel di paling atas"
    assert fig.data[0].text[-1][0] == "2"
    assert fig.layout.title.text == "Jumlah baris per negara × jenis"
    assert fig.layout.template.layout.paper_bgcolor == "rgb(17,17,17)"


def test_csv_silang_bisa_dibaca_balik_dan_namanya_rapi(kejadian):
    s = ts.hitung(kejadian, "negara", "tahun", ts.TOTAL, "korban")
    balik = pd.read_csv(io.StringIO(ts.csv_silang(s)), index_col=0)
    assert balik.index.name == "negara" and list(balik.columns) == ["2024", "2025", "Jumlah"]
    assert balik.loc["Jumlah"].tolist() == [150, 510, 660]
    persen = pd.read_csv(io.StringIO(ts.csv_silang(s, ts.PERSEN_KOLOM)), index_col=0)
    assert persen.loc["Jumlah"].tolist() == [100, 100, 100]
    assert ts.nama_berkas_csv("korban_negara_tahun.csv", s) == "silang_korban_negara_tahun_negara_x_tahun.csv"
    assert ts.nama_berkas_csv("korban.csv", s, ts.PERSEN_BARIS) == "silang_korban_negara_x_tahun_persen_baris.csv"
    turunan = ts.hitung(kejadian, "jenis", "tanggal (tahun)")
    assert ts.nama_berkas_csv("a b.csv.gz", turunan, ts.PERSEN_TOTAL) == "silang_a_b_jenis_x_tanggal_tahun_persen_total.csv"
