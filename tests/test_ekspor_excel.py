"""Tes ekspor ke Excel: nama lembar, penyiapan tabel, daftar isi, buku kerja yang deterministik, dan pemeriksaannya."""
import io
from pathlib import Path

import pandas as pd
import pytest

from src import ekspor_excel

AKAR = Path(__file__).resolve().parents[1]


@pytest.fixture()
def folder(tmp_path):
    """Folder data mini: dua CSV (satu di subfolder, satu bernama sama), satu JSON, dan berkas yang harus dilewati."""
    (tmp_path / "sub").mkdir()
    (tmp_path / "harga.csv").write_text("tanggal,harga\n2026-01-01,1\n2026-01-02,2\n", encoding="utf-8")
    (tmp_path / "sub" / "harga.csv").write_text("kode,nilai\nA,10\nB,20\nC,30\n", encoding="utf-8")
    (tmp_path / "titik.json").write_text('[{"id": 1, "tag": ["a", "b"]}, {"id": 2, "tag": []}]', encoding="utf-8")
    (tmp_path / "SUMBER_DATA.md").write_text("# Sumber\n", encoding="utf-8")
    (tmp_path / "cuplikan_data.json").write_text("{}", encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize("berkas, nama", [
    ("harga.csv", "harga"),
    ("sub/titik.geojson", "sub_titik"),
    ("a/b/c.csv.gz", "a_b_c"),
    ("tanya?[apa]:ini*.csv", "tanyaapaini"),
    ("'kutip'.csv", "kutip"),
    ("???.csv", "Lembar"),
])
def test_dasar_nama_membuang_ekstensi_dan_karakter_terlarang(berkas, nama):
    assert ekspor_excel.dasar_nama(berkas) == nama


def test_nama_lembar_dipotong_31_karakter_dan_unik():
    panjang = "x" * 40 + ".csv"
    assert ekspor_excel.nama_lembar(panjang) == "x" * 31
    assert ekspor_excel.nama_lembar(panjang, {"x" * 31}) == "x" * 27 + " (2)"
    assert ekspor_excel.nama_lembar("harga.csv", {"Harga"}) == "harga (2)"
    assert ekspor_excel.nama_lembar("daftar isi.csv") == "daftar isi (2)"


def test_peta_lembar_urut_masukan_dan_tanpa_bentrok():
    peta = ekspor_excel.peta_lembar(["b.csv", "a.csv", "sub/a.csv", "A.json"])
    assert list(peta) == ["b.csv", "a.csv", "sub/a.csv", "A.json"]
    assert peta == {"b.csv": "b", "a.csv": "a", "sub/a.csv": "sub_a", "A.json": "A (2)"}
    assert len({v.casefold() for v in peta.values()}) == 4


def test_siapkan_mengubah_objek_jadi_teks_melepas_zona_waktu_dan_membuang_karakter_kendali():
    df = pd.DataFrame({
        "tag": [["a", "b"], None],
        "waktu": pd.to_datetime(["2026-01-01 07:00", "2026-01-02 07:00"]).tz_localize("Asia/Jakarta"),
        "teks": ["ok\x00\x01", "biasa"],
        "angka": [1.5, 2.5],
    })
    aman, catatan = ekspor_excel.siapkan(df)
    assert catatan == ""
    assert list(aman["tag"]) == ["['a', 'b']", ""]
    assert aman["waktu"].dt.tz is None and str(aman["waktu"].iloc[0]) == "2026-01-01 07:00:00"
    assert list(aman["teks"]) == ["ok", "biasa"]
    assert list(aman["angka"]) == [1.5, 2.5]
    assert list(df["teks"]) == ["ok\x00\x01", "biasa"], "tabel aslinya tidak boleh berubah"


def test_siapkan_memotong_tabel_yang_melebihi_batas_baris(monkeypatch):
    monkeypatch.setattr(ekspor_excel, "MAKS_BARIS", 3)
    aman, catatan = ekspor_excel.siapkan(pd.DataFrame({"n": range(5)}))
    assert len(aman) == 3
    assert catatan == "terpotong: hanya 3 baris pertama dari 5"


def test_muat_tabel_semua_melewati_dokumen_dan_cuplikan(folder):
    tabel = ekspor_excel.muat_tabel_semua(folder)
    assert list(tabel) == ["harga.csv", "sub/harga.csv", "titik.json"]
    assert len(tabel["sub/harga.csv"]) == 3


def test_daftar_isi_dan_ringkasan(folder):
    daftar = ekspor_excel.daftar_isi(ekspor_excel.muat_tabel_semua(folder))
    assert [d["lembar"] for d in daftar] == ["harga", "sub_harga", "titik"]
    assert [(d["baris"], d["kolom"]) for d in daftar] == [(2, 2), (3, 2), (2, 2)]
    assert all(d["catatan"] == "" for d in daftar)
    assert list(ekspor_excel.tabel_daftar(daftar).columns) == list(ekspor_excel.KOLOM_DAFTAR)
    assert ekspor_excel.teks_ringkasan(daftar) == "3 lembar data (7 baris) ditambah lembar Daftar isi."
    assert ekspor_excel.teks_ringkasan([]) == ekspor_excel.TANPA_DATA


def test_ringkasan_menyebut_lembar_yang_terpotong():
    daftar = [{"lembar": "a", "berkas": "a.csv", "baris": 3, "kolom": 1, "catatan": "terpotong"},
              {"lembar": "b", "berkas": "b.csv", "baris": 2, "kolom": 1, "catatan": ""}]
    assert ekspor_excel.teks_ringkasan(daftar).endswith("1 lembar terpotong karena melebihi batas baris Excel.")


def test_daftar_isi_repo_ini_mencakup_semua_berkas_tabel():
    tabel = ekspor_excel.muat_tabel_semua()
    daftar = ekspor_excel.daftar_isi(tabel)
    assert tabel, "folder data/ harus punya minimal satu tabel"
    assert [d["berkas"] for d in daftar] == list(tabel)
    assert all(d["baris"] == min(len(tabel[d["berkas"]]), ekspor_excel.MAKS_BARIS) for d in daftar)
