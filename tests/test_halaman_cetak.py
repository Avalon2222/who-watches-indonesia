"""Tes halaman cetak: pilihan kolom dan baris, isi HTML, dan nama berkasnya."""

from datetime import date

import pandas as pd
import pytest

from src import ekspor_excel, sitasi
from src import halaman_cetak as hc


def _contoh(n=30):
    return pd.DataFrame({
        "nama": [f"Kota {i}" for i in range(n)],
        "nilai": list(range(n)),
        "hampa": [None] * n,
    })


def test_kolom_bawaan_melewati_kolom_kosong_dan_dibatasi():
    assert hc.kolom_bawaan(_contoh()) == ["nama", "nilai"]
    lebar = pd.DataFrame({f"k{i}": [i] for i in range(20)})
    assert hc.kolom_bawaan(lebar) == [f"k{i}" for i in range(hc.KOLOM_BAWAAN)]
    assert hc.kolom_bawaan(pd.DataFrame({"a": [None], "b": [""]})) == ["a", "b"]


def test_siapkan_menjaga_urutan_pilihan_dan_menolak_pilihan_salah():
    hasil = hc.siapkan(_contoh(), ["nilai", "nama"], 5)
    assert list(hasil.columns) == ["nilai", "nama"] and len(hasil) == 5
    with pytest.raises(ValueError, match="minimal satu kolom"):
        hc.siapkan(_contoh(), [])
    with pytest.raises(ValueError, match="'lain' tidak ada"):
        hc.siapkan(_contoh(), ["nama", "lain"])
    with pytest.raises(ValueError, match="minimal 1"):
        hc.siapkan(_contoh(), ["nama"], 0)


def test_kertas_mendatar_untuk_tabel_lebar():
    assert hc.arah_kertas(hc.KOLOM_MENDATAR - 1) == "portrait"
    assert hc.arah_kertas(hc.KOLOM_MENDATAR) == "landscape"
    lebar = pd.DataFrame({f"k{i}": [i] for i in range(hc.KOLOM_MENDATAR)})
    assert "size: A4 landscape" in hc.buat_html("lebar.csv", lebar)
    assert "size: A4 portrait" in hc.buat_html("sempit.csv", _contoh())


def test_ringkasan_menyebut_potongan():
    df = _contoh(1200)
    assert hc.teks_ringkasan(df, hc.siapkan(df, None, 100)) == (
        "100 baris pertama dari 1.200, 2 dari 3 kolom, kertas A4 tegak.")
    assert hc.teks_ringkasan(df, df) == "Semua 1.200 baris, semua 3 kolom, kertas A4 tegak."


def test_isi_sel_dan_judul_kolom_di_escape():
    df = pd.DataFrame({"<b>x</b>": ["<script>alert(1)</script>", 'a & "b"']})
    halaman = hc.buat_html("<i>.csv", df)
    assert "<script" not in halaman and "<b>x" not in halaman and "<i>" not in halaman
    assert "&lt;script&gt;" in halaman and "a &amp; &quot;b&quot;" in halaman


def test_tabel_html_angka_rata_kanan_dan_sel_panjang_dipotong():
    df = pd.DataFrame({"n": [1.0, None], "ya": [True, False], "t": ["x" * 500, "pendek"]})
    tabel = hc.tabel_html(df)
    assert '<th scope="col" class="angka">n</th>' in tabel
    assert '<th scope="col">ya</th>' in tabel
    assert "x" * (hc.MAKS_SEL - 1) + "…" in tabel and "x" * hc.MAKS_SEL not in tabel
    assert '<td class="angka"></td>' in tabel and "nan" not in tabel.lower()


def test_tahun_dengan_sel_kosong_ditulis_tanpa_desimal():
    assert hc.teks_sel(pd.Series([2016.0, None, 2028.0])) == ["2016", "", "2028"]
    assert hc.teks_sel(pd.Series([1.5, 2.0])) == ["1.5", "2.0"]
    assert hc.teks_sel(pd.Series([float("inf"), 1.0])) == ["inf", "1.0"]


def test_hanya_kata_sangat_panjang_yang_boleh_dipenggal():
    tabel = hc.tabel_html(pd.DataFrame({"t": ["kabel domestik biasa", "https://contoh.id/" + "a" * 30]}))
    assert "<td>kabel domestik biasa</td>" in tabel and '<td class="panjang">https://' in tabel


def test_ringkasan_kolom_dari_semua_baris_bukan_yang_dicetak():
    df = _contoh(300)
    halaman = hc.buat_html("contoh.csv", df, ["nilai"], 10)
    assert "300 dari 300" in halaman and "299" in halaman
    assert halaman.count("<tr>") == 1 + 1 + 1 + 10


def test_halaman_mandiri_dengan_tanggal_dan_sumber():
    halaman = hc.buat_html("contoh.csv", _contoh(), tanggal=date(2026, 12, 31))
    assert "Dibuat 31 Desember 2026" in halaman
    assert halaman.startswith("<!DOCTYPE html>") and "<link" not in halaman and "src=" not in halaman
    assert halaman.count("<li>") == len(sitasi.SUMBER)


def test_nama_berkas_html():
    assert hc.nama_berkas_html("data/simpul.csv.gz") == "simpul-cetak.html"
    assert hc.nama_berkas_html("kapal.csv") == "kapal-cetak.html"


def test_semua_berkas_data_bisa_dicetak():
    tabel = ekspor_excel.muat_tabel_semua()
    assert tabel
    for berkas, df in tabel.items():
        halaman = hc.buat_html(berkas, df, baris=5)
        assert halaman.count("<tr>") == 2 + len(hc.kolom_bawaan(df)) + min(5, len(df)), berkas


def test_perintah_terminal_menulis_berkas(tmp_path, capsys):
    keluar = tmp_path / "hasil.html"
    assert hc.main([f"data/{hc.BERKAS_CONTOH}", "--baris", "3", "--keluar", str(keluar)]) == 0
    assert keluar.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")
    assert "kertas A4" in capsys.readouterr().out


def test_perintah_terminal_melaporkan_kesalahan(tmp_path, capsys):
    assert hc.main(["tidak_ada.csv"]) == 1
    assert hc.main([hc.BERKAS_CONTOH, "--kolom", "tidak_ada", "--keluar", str(tmp_path / "x.html")]) == 1
    assert hc.main([hc.BERKAS_CONTOH, "--keluar", str(tmp_path / "belum" / "x.html")]) == 1
    assert capsys.readouterr().err.count("Gagal") == 3
    assert not list(tmp_path.iterdir())
