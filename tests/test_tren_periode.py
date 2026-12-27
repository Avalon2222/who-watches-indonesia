"""Tes modul tren per periode: periode kosong, rata-rata bergerak, periode yang belum penuh, dan ringkasannya."""
import io

import pandas as pd
import pytest

from src import klasemen
from src import tren_periode as tp


@pytest.fixture
def kejadian():
    """Januari 2 baris, Februari kosong, Maret 1 baris, April 1 baris sampai tanggal 10 saja."""
    return pd.DataFrame({
        "tanggal": ["2026-01-03", "2026-01-20", "2026-03-15", "2026-04-10", None],
        "negara": ["A", "B", "A", "A ", "B"],
        "korban": [10, 20, 60, 90, 500],
    })


def tahunan(nilai, mulai=2020):
    return pd.DataFrame({"tahun": range(mulai, mulai + len(nilai)), "suhu": nilai})


def test_periode_kosong_tetap_ada_dengan_nilai_nol(kejadian):
    t = tp.susun(kejadian, "tanggal", "bulan", tp.TOTAL, "korban")
    assert list(t.tabel["kunci"]) == ["2026-01", "2026-02", "2026-03", "2026-04"]
    assert list(t.tabel["nilai"]) == [30, 0, 60, 90]
    assert list(t.tabel["baris"]) == [2, 0, 1, 1]
    assert (t.kosong, t.tanpa_waktu) == (1, 1), "baris tanpa tanggal dihitung, bukan dibuang diam-diam"


def test_rata_rata_periode_kosong_bukan_nol(kejadian):
    nilai = tp.susun(kejadian, "tanggal", "bulan", tp.RATA, "korban").tabel["nilai"]
    assert nilai[0] == 15
    assert pd.isna(nilai[1])


def test_angka_yang_tidak_terbaca_tidak_dianggap_nol():
    df = pd.DataFrame({"tahun": [2020, 2021, 2022], "nilai": ["5", "n/a", "7"]})
    nilai = tp.susun(df, "tahun", ukuran=tp.TOTAL, angka="nilai").tabel["nilai"]
    assert pd.isna(nilai[1]), "ada barisnya tetapi angkanya tidak terbaca"


def test_rata_bergerak_menunggu_jendelanya_penuh():
    t = tp.susun(tahunan([3, 6, 9, 0]), "tahun", ukuran=tp.RATA, angka="suhu", jendela=3)
    assert t.tabel["rata_bergerak"].isna().tolist() == [True, True, False, False]
    assert t.tabel["rata_bergerak"].tolist()[2:] == [6, 5]


def test_perubahan_dari_nol_tidak_dihitung():
    perubahan = tp.susun(tahunan([4, 0, 5, 10]), "tahun", ukuran=tp.TOTAL, angka="suhu").tabel["perubahan"]
    assert perubahan[1] == -100
    assert pd.isna(perubahan[0]) and pd.isna(perubahan[2])
    assert perubahan[3] == 100


def test_periode_terakhir_yang_belum_penuh_tidak_dibandingkan(kejadian):
    t = tp.susun(kejadian, "tanggal", "bulan", tp.TOTAL, "korban")
    assert t.sampai == pd.Timestamp("2026-04-10")
    assert list(t.penuh["kunci"]) == ["2026-01", "2026-02", "2026-03"]
    assert t.tabel[["perubahan", "rata_bergerak"]].iloc[-1].isna().all(), "sepuluh hari April tidak dibandingkan dengan Maret penuh"
    teks = tp.teks_ringkasan(t)
    assert "Tertinggi Mar 2026 (60), terendah Feb 2026 (0)." in teks
    assert "Data Apr 2026 baru sampai 10 Apr 2026" in teks
    assert "1 periode tidak punya baris. 1 baris tanpa tanggal diabaikan." in teks


def test_periode_terakhir_yang_penuh_ikut_dibandingkan():
    df = pd.DataFrame({"tanggal": ["2026-01-05", "2026-02-28 23:00"], "korban": [4, 6]})
    t = tp.susun(df, "tanggal", "bulan", tp.TOTAL, "korban")
    assert t.sampai is None
    assert "Feb 2026: 6, +50,0 % dari Jan 2026." in tp.teks_ringkasan(t)


@pytest.mark.parametrize("nilai, harapan", [
    ([1, 2, 3, 4], 3), ([5, 4, 3], -2), ([1, 5, 4, 6], 1), ([1, 2, 2], 0), ([7], 0),
])
def test_runtun_naik_dan_turun(nilai, harapan):
    assert tp.runtun(tp.susun(tahunan(nilai), "tahun", ukuran=tp.RATA, angka="suhu")) == harapan


def test_ringkasan_menyebut_runtun_yang_cukup_panjang():
    naik = tp.teks_ringkasan(tp.susun(tahunan([1, 2, 3, 4]), "tahun", ukuran=tp.RATA, angka="suhu"))
    assert "Sudah naik 3 periode berturut-turut." in naik
    pendek = tp.teks_ringkasan(tp.susun(tahunan([1, 2, 3]), "tahun", ukuran=tp.RATA, angka="suhu"))
    assert "berturut-turut" not in pendek


def test_satu_periode_saja_tidak_gagal():
    teks = tp.teks_ringkasan(tp.susun(tahunan([5]), "tahun", ukuran=tp.TOTAL, angka="suhu"))
    assert teks == "Total suhu per tahun, 2020 sampai 2020 (1 periode). Tertinggi 2020 (5)."


def test_periode_terlama_dipotong_dan_disebut():
    df = pd.DataFrame({"tanggal": ["1990-01-01 00:00", "2026-01-01 05:00"]})
    t = tp.susun(df, "tanggal", "jam")
    assert len(t.tabel) == tp.MAKS_PERIODE
    assert t.tabel["kunci"].iloc[-1] == "2026-01-01 05:00"
    assert t.dipotong > 300_000
    assert "periode terlama tidak ditampilkan" in tp.teks_ringkasan(t)


def test_pilih_kelompok(kejadian):
    assert len(tp.pilih_kelompok(kejadian, "negara", "A")) == 3, "spasi di tepi diabaikan"
    assert tp.nilai_kelompok(kejadian, "negara") == ["A", "B"]
    with pytest.raises(ValueError, match="tidak ada baris"):
        tp.pilih_kelompok(kejadian, "negara", "C")
    with pytest.raises(ValueError, match="kolom 'benua' tidak ada"):
        tp.pilih_kelompok(kejadian, "benua", "C")


def test_bawaan_mengikuti_jenis_angkanya():
    assert tp.bawaan(pd.DataFrame({"tahun": [2020, 2021], "korban": [1, 2]})) == (tp.TOTAL, "korban")
    assert tp.bawaan(tahunan([20.5, 21.0])) == (tp.RATA, "suhu"), "suhu tidak masuk akal dijumlahkan"
    assert tp.bawaan(pd.DataFrame({"tahun": [2020, 2021], "negara": ["A", "B"]})) == (tp.BARIS, None)


def test_masukan_yang_ditolak(kejadian):
    with pytest.raises(ValueError, match="ukuran harus"):
        tp.susun(kejadian, "tanggal", "bulan", "median", "korban")
    with pytest.raises(ValueError, match="butuh kolom angka"):
        tp.susun(kejadian, "tanggal", "bulan", tp.TOTAL)
    with pytest.raises(ValueError, match="tidak berisi waktu"):
        tp.susun(kejadian, "negara")
    with pytest.raises(ValueError, match="jendela"):
        tp.susun(kejadian, "tanggal", jendela=0)
    with pytest.raises(ValueError, match="satuan untuk kolom 'tahun'"):
        tp.susun(tahunan([1, 2]), "tahun", "bulan")


def test_grafik_batang_atau_garis_menurut_ukuran(kejadian):
    total = tp.grafik(tp.susun(kejadian, "tanggal", "bulan", tp.TOTAL, "korban"))
    assert [j.type for j in total.data] == ["bar", "scatter"]
    assert list(total.data[0].marker.opacity) == [1, 1, 1, 0.4], "bulan yang belum penuh digambar pucat"
    rata = tp.grafik(tp.susun(kejadian, "tanggal", "bulan", tp.RATA, "korban", jendela=1))
    assert [j.type for j in rata.data] == ["scatter"], "tanpa garis rata-rata bergerak kalau jendelanya 1"


def test_deskripsi_dimulai_dengan_jenis_grafik(kejadian):
    t = tp.susun(kejadian, "tanggal", "bulan", tp.TOTAL, "korban")
    assert tp.deskripsi(t) == f"Grafik batang dengan rata-rata bergerak 3 bulan. {tp.teks_ringkasan(t)}"


def test_tabel_dari_periode_terbaru(kejadian):
    tabel = tp.tabel_tren(tp.susun(kejadian, "tanggal", "bulan", tp.TOTAL, "korban"), 2)
    assert tabel == [
        {"Periode": "Apr 2026", "Total korban": "90", "Baris": "1", "Perubahan": "–", "Rata-rata 3 bulan": "–"},
        {"Periode": "Mar 2026", "Total korban": "60", "Baris": "1", "Perubahan": "–", "Rata-rata 3 bulan": "30"},
    ]


def test_csv_memuat_semua_periode(kejadian):
    csv = pd.read_csv(io.StringIO(tp.csv_tren(tp.susun(kejadian, "tanggal", "bulan", tp.TOTAL, "korban"))))
    assert list(csv.columns) == ["bulan", "nilai", "baris", "rata_bergerak", "perubahan"]
    assert list(csv["nilai"]) == [30, 0, 60, 90]


def test_semua_berkas_di_repo_bisa_dihitung():
    from src.dua_periode import muat_berkas_waktu
    berkas = muat_berkas_waktu()
    assert tp.BERKAS_CONTOH in berkas
    for nama, df in berkas.items():
        ukuran, angka = tp.bawaan(df)
        for waktu in tp.kolom_waktu(df):
            t = tp.susun(df, waktu, ukuran=ukuran, angka=angka)
            assert t.dipotong or t.tabel["baris"].sum() == len(df) - t.tanpa_waktu, (nama, waktu)
            assert tp.teks_ringkasan(t)


def test_kelompok_bawaan_ada_di_datanya():
    for berkas, (kolom, nilai) in tp.KELOMPOK_BAWAAN.items():
        df = tp.muat_tabel(tp.FOLDER_DATA / berkas)
        assert kolom in klasemen.kolom_kategori(df)
        assert nilai in tp.nilai_kelompok(df, kolom)


def test_perintah_terminal(capsys):
    assert tp.main([]) == 0
    assert tp.main([f"data/{tp.BERKAS_CONTOH}", "--ukuran", tp.BARIS, "--jendela", "1"]) == 0
    assert "Jumlah baris per" in capsys.readouterr().out
    assert tp.main(["tidak_ada.csv"]) == 1
    assert tp.main([tp.BERKAS_CONTOH, "--hanya", "tanpa pemisah"]) == 1
    assert "kolom=nilai" in capsys.readouterr().err
