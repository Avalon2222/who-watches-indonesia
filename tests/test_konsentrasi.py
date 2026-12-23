"""Tes modul konsentrasi: aturan Pareto, HHI, ringkasan, terminal, dan diagramnya."""
import pandas as pd
import pytest

from src import konsentrasi as ks


@pytest.fixture
def kontrak():
    return pd.DataFrame({
        "instansi": ["A", "A", "B", "C", "D", None],
        "nilai": [30, 20, 30, 15, 5, 99],
    })


def test_pangsa_urut_dan_kumulatif(kontrak):
    k = ks.hitung(kontrak, "instansi", ks.TOTAL, "nilai")
    assert list(k.tabel["kategori"]) == ["A", "B", "C", "D"]
    assert list(k.tabel["pangsa"]) == pytest.approx([50, 30, 15, 5])
    assert list(k.tabel["kumulatif"]) == pytest.approx([50, 80, 95, 100])
    assert k.total == 100
    assert k.kosong == 1, "baris tanpa kategori tidak ikut total"


@pytest.mark.parametrize("target, kunci", [(50, 1), (50.1, 2), (80, 2), (90, 3), (100, 4)])
def test_jumlah_kategori_kunci(kontrak, target, kunci):
    assert ks.hitung(kontrak, "instansi", ks.TOTAL, "nilai", target).kunci == kunci


def test_target_tidak_meleset_karena_pembulatan():
    df = pd.DataFrame({"kota": [f"k{i}" for i in range(10)], "nilai": [0.1] * 10})
    assert ks.hitung(df, "kota", ks.TOTAL, "nilai", 80).kunci == 8


def test_hhi_dan_jumlah_setara():
    rata = ks.hitung(pd.DataFrame({"kota": list("ABCD")}), "kota")
    assert rata.hhi == pytest.approx(2500)
    assert rata.setara == pytest.approx(4), "empat kategori sama besar setara empat kategori"
    satu = ks.hitung(pd.DataFrame({"kota": ["A", "B"], "nilai": [10, 0]}), "kota", ks.TOTAL, "nilai")
    assert satu.hhi == pytest.approx(10_000)
    assert satu.jumlah == 2, "kategori bernilai nol tetap dihitung sebagai kategori"


@pytest.mark.parametrize("banyak, tingkat", [(11, "tersebar"), (10, "cukup terpusat"), (6, "cukup terpusat"), (5, "terpusat")])
def test_tingkat_di_batasnya(banyak, tingkat):
    df = pd.DataFrame({"kota": [f"k{i}" for i in range(banyak)]})
    assert ks.hitung(df, "kota").tingkat == tingkat


def test_nilai_negatif_dilewati_dan_dihitung():
    df = pd.DataFrame({"kota": ["A", "B", "C"], "nilai": [75, 25, -40]})
    k = ks.hitung(df, "kota", ks.TOTAL, "nilai")
    assert (k.total, k.jumlah, k.negatif) == (100, 2, 1)


def test_masukan_yang_ditolak(kontrak):
    with pytest.raises(ValueError, match="ukuran harus"):
        ks.hitung(kontrak, "instansi", "rata-rata", "nilai")
    for target in (0, -5, 101):
        with pytest.raises(ValueError, match="target harus"):
            ks.hitung(kontrak, "instansi", target=target)
    with pytest.raises(ValueError, match="nol"):
        ks.hitung(pd.DataFrame({"kota": ["A", "B"], "nilai": [0, 0]}), "kota", ks.TOTAL, "nilai")


def test_ringkasan_menyebut_kunci_hhi_dan_yang_dilewati(kontrak):
    teks = ks.teks_ringkasan(ks.hitung(kontrak, "instansi", ks.TOTAL, "nilai"))
    assert teks == ("2 dari 4 instansi sudah mencakup 80,0 % dari total nilai; yang terbesar A (50,0 %). HHI 3.650 "
                    "(terpusat), setara dibagi rata ke 2,7 instansi; dengan 4 instansi saja, HHI terendah yang mungkin "
                    "sudah 2.500; 1 baris tanpa instansi diabaikan.")


def test_ringkasan_tanpa_catatan_kalau_kategorinya_cukup_banyak():
    teks = ks.teks_ringkasan(ks.hitung(pd.DataFrame({"kota": [f"k{i:02d}" for i in range(20)]}), "kota"))
    assert teks == ("16 dari 20 kota sudah mencakup 80,0 % dari jumlah baris; yang terbesar k00 (5,0 %). HHI 500 "
                    "(tersebar), setara dibagi rata ke 20,0 kota.")


def test_tabel_kunci_hanya_sampai_target(kontrak):
    tabel = ks.tabel_kunci(ks.hitung(kontrak, "instansi", ks.TOTAL, "nilai"))
    assert tabel == [
        {"#": 1, "instansi": "A", "Total nilai": "50", "Pangsa": "50,0 %", "Kumulatif": "50,0 %"},
        {"#": 2, "instansi": "B", "Total nilai": "30", "Pangsa": "30,0 %", "Kumulatif": "80,0 %"},
    ]


def test_semua_berkas_di_repo_bisa_dihitung():
    tabel = ks.muat_berkas_konsentrasi()
    assert ks.BERKAS_CONTOH in tabel
    for nama, df in tabel.items():
        k = ks.hitung(df, *ks.bawaan(df))
        assert k.tabel["pangsa"].sum() == pytest.approx(100), nama
        assert 1 <= k.kunci <= k.jumlah, nama
        assert 1 <= k.setara <= k.jumlah + 1e-6, nama


def test_terminal(capsys):
    assert ks.main([]) == 0
    keluar = capsys.readouterr().out
    assert ks.BERKAS_CONTOH in keluar and "HHI" in keluar
    kategori = ks.bawaan(ks.muat_berkas_konsentrasi()[ks.BERKAS_CONTOH])[0]
    assert ks.main([f"data/{ks.BERKAS_CONTOH}", kategori, "--target", "50"]) == 0
    assert "jumlah baris" in capsys.readouterr().out, "tanpa kolom angka yang dihitung jumlah barisnya"


@pytest.mark.parametrize("argumen", [["tidak_ada.csv"], [ks.BERKAS_CONTOH, "bukan_kolom"], [ks.BERKAS_CONTOH, "--target", "0"]])
def test_terminal_gagal_dengan_pesan(argumen, capsys):
    assert ks.main(argumen) == 1
    assert capsys.readouterr().err.startswith("Gagal:")
