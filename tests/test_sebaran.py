"""Tes modul sebaran & pencilan: lima angka ringkasan, pagar Tukey, baris pencilan, ringkasan teks, dan ekspornya."""
import math

import pandas as pd
import pytest

from src import sebaran as sb


@pytest.fixture
def kontrak():
    return pd.DataFrame({
        "instansi": ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"],
        "nilai": [10, 12, 11, 13, 9, 10, 500, "rahasia", -80, 12],
        "aktif": [True, False, True, True, False, True, True, False, True, True],
    })


def test_nilai_angka_membuang_teks_boolean_dan_tak_hingga():
    df = pd.DataFrame({"x": [1, "dua", math.inf, -math.inf, None, 2.5], "b": [True, False, True, True, False, True]})
    assert sb.nilai_angka(df, "x").tolist()[::5] == [1.0, 2.5]
    assert sb.nilai_angka(df, "x").isna().sum() == 4
    assert sb.nilai_angka(df, "b").isna().all(), "boolean bukan angka"
    with pytest.raises(ValueError, match="tidak ada"):
        sb.nilai_angka(df, "z")


def test_ringkas_lima_angka_dan_pagar_tukey(kontrak):
    s = sb.ringkas(kontrak, "nilai")
    isi = pd.Series([10, 12, 11, 13, 9, 10, 500, -80, 12], dtype=float)
    assert (s.jumlah, s.kosong) == (9, 1)
    assert (s.minimum, s.maksimum) == (-80.0, 500.0)
    assert (s.q1, s.median, s.q3) == (isi.quantile(0.25), isi.median(), isi.quantile(0.75))
    assert s.iqr == s.q3 - s.q1 == 2.0
    assert (s.batas_bawah, s.batas_atas) == (10 - 3.0, 12 + 3.0)
    assert (s.di_bawah, s.di_atas, s.pencilan) == (1, 1, 2)
    assert s.rata == pytest.approx(isi.mean())
    assert s.simpangan == pytest.approx(isi.std())


def test_pengali_lebih_besar_berarti_pagar_lebih_lebar(kontrak):
    umum, ekstrem = sb.ringkas(kontrak, "nilai", 1.5), sb.ringkas(kontrak, "nilai", 3)
    assert ekstrem.batas_bawah < umum.batas_bawah and ekstrem.batas_atas > umum.batas_atas
    assert sb.ringkas(kontrak, "nilai", 300).pencilan == 0
    with pytest.raises(ValueError, match="lebih dari nol"):
        sb.ringkas(kontrak, "nilai", 0)


def test_nilai_tepat_di_pagar_bukan_pencilan():
    df = pd.DataFrame({"x": [0, 1, 2, 3, 4, 10]})
    s = sb.ringkas(df, "x")
    assert s.batas_atas == s.q3 + 1.5 * s.iqr
    df2 = pd.DataFrame({"x": [0, 1, 2, 3, 4, s.batas_atas]})
    assert sb.ringkas(df2, "x").di_atas == 0


def test_ringkas_menolak_kolom_tanpa_angka(kontrak):
    with pytest.raises(ValueError, match="tidak berisi angka"):
        sb.ringkas(kontrak, "instansi")
    with pytest.raises(ValueError, match="tidak berisi angka"):
        sb.ringkas(kontrak, "aktif")


def test_satu_nilai_saja_simpangan_nol():
    s = sb.ringkas(pd.DataFrame({"x": [7]}), "x")
    assert (s.jumlah, s.simpangan, s.iqr, s.pencilan) == (1, 0.0, 0.0, 0)


def test_pencilan_terjauh_dulu_dengan_posisi(kontrak):
    s = sb.ringkas(kontrak, "nilai")
    luar = sb.pencilan(kontrak, s)
    assert list(luar.columns) == [sb.POSISI, "instansi", "nilai", "aktif"]
    assert list(luar["instansi"]) == ["G", "I"], "500 lebih jauh dari median daripada -80"
    assert list(luar[sb.POSISI]) == [sb.DI_ATAS, sb.DI_BAWAH]
    assert list(luar.index) == [0, 1]
    assert sb.pencilan(kontrak, sb.ringkas(kontrak, "nilai", 300)).empty
    assert sb.POSISI not in kontrak.columns, "tabel asal tidak diubah"


def test_pencilan_sama_jauh_mengikuti_urutan_berkas():
    df = pd.DataFrame({"nama": ["p", "q", "r", "s", "t", "u"], "x": [5, 5, 5, 5, -100, 120]})
    luar = sb.pencilan(df, sb.ringkas(df, "x"))
    assert list(luar["nama"]) == ["u", "t"]
    df = pd.DataFrame({"nama": ["p", "q", "r", "s", "t", "u"], "x": [5, 5, 5, 5, 105, -95]})
    assert list(sb.pencilan(df, sb.ringkas(df, "x"))["nama"]) == ["t", "u"]


def test_tabel_statistik_berformat_indonesia(kontrak):
    s = sb.ringkas(kontrak, "nilai")
    tabel = sb.tabel_statistik(s)
    assert all(list(b) == list(sb.KOLOM_STATISTIK) for b in tabel)
    nilai = {b["statistik"]: b["nilai"] for b in tabel}
    assert nilai["nilai terbaca"] == "9"
    assert nilai["minimum"] == "-80"
    assert nilai["pagar atas (Q3 + 1,5 × IQR)"] == "15"
    assert nilai["rata-rata"] == sb.format_angka(s.rata)
    assert sb.format_pengali(3.0) == "3 × IQR"
    assert sb.desimal_singkat(22.2) == "22,2"


def test_contoh_ada_di_berkas_contoh():
    from src.dua_periode import kolom_angka, muat_tabel
    tabel = muat_tabel(sb.FOLDER_DATA / sb.BERKAS_CONTOH)
    assert tabel is not None
    assert sb.CONTOH in kolom_angka(tabel)
    s = sb.ringkas(tabel, sb.CONTOH)
    assert s.jumlah > 0 and s.minimum <= s.q1 <= s.median <= s.q3 <= s.maksimum


def test_teks_ringkasan_menyebut_median_pencilan_dan_baris_kosong(kontrak):
    s = sb.ringkas(kontrak, "nilai")
    teks = sb.teks_ringkasan(s)
    assert teks.startswith("9 nilai nilai: median 11, separuh nilai di tengah antara 10 dan 12")
    assert "2 pencilan (22,2 %) pada 1,5 × IQR: 1 di bawah pagar, 1 di atas pagar" in teks
    assert teks.endswith("1 baris kosong atau bukan angka tidak dihitung.")
    tenang = sb.teks_ringkasan(sb.ringkas(kontrak, "nilai", 300))
    assert "tidak ada pencilan pada 300 × IQR" in tenang


def test_teks_ringkasan_hanya_menyebut_sisi_yang_ada():
    df = pd.DataFrame({"x": [1, 2, 3, 4, 5, 99]})
    teks = sb.teks_ringkasan(sb.ringkas(df, "x"))
    assert "1 di atas pagar" in teks and "di bawah pagar" not in teks
    assert "baris kosong" not in teks


def test_teks_ringkasan_memperingatkan_iqr_nol():
    teks = sb.teks_ringkasan(sb.ringkas(pd.DataFrame({"x": [3, 3, 3, 3, 3, 4]}), "x"))
    assert "IQR nol" in teks and "1 pencilan" in teks


def test_kolom_bawaan_memilih_kolom_yang_dijumlahkan():
    from src.klasemen import angka_bawaan
    df = pd.DataFrame({"skor": [1, 2, 3], "nama": ["a", "b", "c"]})
    assert sb.kolom_bawaan(df) == "skor", "tanpa kolom yang biasa dijumlahkan, ambil kolom angka pertama"
    contoh = sb.muat_berkas_sebaran()[sb.BERKAS_CONTOH]
    if angka_bawaan(contoh):
        assert sb.kolom_bawaan(contoh) == angka_bawaan(contoh)
    assert sb.kolom_bawaan(df[["nama"]]) is None


def test_muat_berkas_sebaran_hanya_berkas_dengan_kolom_angka(tmp_path):
    pd.DataFrame({"nama": ["a", "b"], "nilai": [1, 2]}).to_csv(tmp_path / "angka.csv", index=False)
    pd.DataFrame({"nama": ["a", "b"], "kota": ["x", "y"]}).to_csv(tmp_path / "teks.csv", index=False)
    (tmp_path / "sub").mkdir()
    pd.DataFrame({"nilai": [3, 4]}).to_csv(tmp_path / "sub" / "lagi.csv", index=False)
    hasil = sb.muat_berkas_sebaran(tmp_path)
    assert sorted(hasil) == ["angka.csv", "sub/lagi.csv"]
    assert list(hasil["angka.csv"]["nilai"]) == [1, 2]


def test_berkas_contoh_ikut_dimuat():
    assert sb.BERKAS_CONTOH in sb.muat_berkas_sebaran()


def test_sebaran_berkas_bawaan_dan_kolom_salah(tmp_path):
    pd.DataFrame({"nama": list("abcde"), "nilai": [1, 2, 3, 4, 50]}).to_csv(tmp_path / "x.csv", index=False)
    tabel, s = sb.sebaran_berkas("x.csv", folder=tmp_path)
    assert (len(tabel), s.kolom, s.di_atas) == (5, "nilai", 1)
    assert sb.sebaran_berkas("x.csv", "nilai", 100, folder=tmp_path)[1].pencilan == 0
    with pytest.raises(ValueError, match="bukan kolom angka"):
        sb.sebaran_berkas("x.csv", "nama", folder=tmp_path)
    with pytest.raises(FileNotFoundError):
        sb.sebaran_berkas("tidak_ada.csv", folder=tmp_path)


def test_cli_tanpa_argumen_memakai_contoh(capsys):
    assert sb.main([]) == 0
    keluar = capsys.readouterr().out
    assert keluar.startswith(f"{sb.JUDUL} {sb.BERKAS_CONTOH} · {sb.CONTOH}")
    assert "kuartil 1 (Q1)" in keluar


def test_cli_berkas_kolom_dan_pengali(capsys):
    assert sb.main([f"data/{sb.BERKAS_CONTOH}", sb.CONTOH, "--pengali", "3"]) == 0
    assert "3 × IQR" in capsys.readouterr().out
    assert sb.main([sb.BERKAS_CONTOH, sb.CONTOH, "--pengali", "1,5"]) == 0
    assert "1,5 × IQR" in capsys.readouterr().out


def test_cli_gagal_dengan_pesan_jelas(capsys):
    assert sb.main(["tidak_ada.csv"]) == 1
    assert "Gagal" in capsys.readouterr().err
    assert sb.main([sb.BERKAS_CONTOH, sb.CONTOH, "--pengali", "banyak"]) == 1
    assert "--pengali harus angka" in capsys.readouterr().err


def test_grafik_histogram_dengan_garis_median_dan_pagar(kontrak):
    s = sb.ringkas(kontrak, "nilai")
    fig = sb.grafik(kontrak, s, template="plotly_white")
    assert fig.data[0].type == "histogram"
    assert sorted(float(x) for x in fig.data[0].x) == sorted([10, 12, 11, 13, 9, 10, 500, -80, 12])
    garis = [b.x0 for b in fig.layout.shapes]
    assert garis == [s.median, s.batas_bawah, s.batas_atas]
    assert "2 pencilan pada 1,5 × IQR" in fig.layout.title.text


def test_label_garis_grafik_tidak_saling_menimpa(kontrak):
    s = sb.ringkas(kontrak, "nilai")
    label = sb.grafik(kontrak, s).layout.annotations
    assert [a.text for a in label] == ["median 11", "pagar bawah 7", "pagar atas 15"]
    assert len({a.yshift for a in label}) == len(label), "tiap label di ketinggian sendiri"
    kanan = pd.DataFrame({"x": [-500, 10, 11, 12, 13]})
    assert {a.xanchor for a in sb.grafik(kanan, sb.ringkas(kanan, "x")).layout.annotations} == {"right"}


def test_grafik_tanpa_garis_pagar_di_luar_rentang_data(kontrak):
    s = sb.ringkas(kontrak, "nilai", 300)
    assert [b.x0 for b in sb.grafik(kontrak, s).layout.shapes] == [s.median]


def test_csv_pencilan_sama_dengan_tabel_pencilan(kontrak):
    import io
    s = sb.ringkas(kontrak, "nilai")
    hasil = pd.read_csv(io.StringIO(sb.csv_pencilan(kontrak, s)))
    assert list(hasil.columns) == [sb.POSISI, "instansi", "nilai", "aktif"]
    assert list(hasil["instansi"]) == ["G", "I"]
    kosong = pd.read_csv(io.StringIO(sb.csv_pencilan(kontrak, sb.ringkas(kontrak, "nilai", 300))))
    assert kosong.empty and list(kosong.columns)[0] == sb.POSISI


def test_nama_berkas_csv_aman():
    s = sb.ringkas(pd.DataFrame({"Nilai (USD)": [1, 2, 3]}), "Nilai (USD)")
    assert sb.nama_berkas_csv("sub/Kontrak AS.csv.gz", s) == "pencilan_kontrak_as_nilai_usd_1_5iqr.csv"
    s3 = sb.ringkas(pd.DataFrame({"x": [1, 2]}), "x", 3)
    assert sb.nama_berkas_csv("a.json", s3) == "pencilan_a_x_3iqr.csv"
