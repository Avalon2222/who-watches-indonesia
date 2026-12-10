"""Tes modul pencarian: memuat semua berkas tabel di data/ dan mencari kata kunci di setiap kolom."""
import gzip
import json
from datetime import datetime

import pandas as pd
import pytest

from src import pencarian


def tulis_csv(path, header, baris):
    teks = ",".join(header) + "\n" + "".join(",".join(map(str, b)) + "\n" for b in baris)
    path.write_text(teks, encoding="utf-8")
    return path


@pytest.fixture
def folder(tmp_path):
    tulis_csv(tmp_path / "kota.csv", ["kota", "pulau", "penduduk"],
              [("Jakarta", "Jawa", 10500000), ("Surabaya", "Jawa", 2900000), ("Manado", "Sulawesi", 450000)])
    tulis_csv(tmp_path / "catatan.csv", ["id", "teks"], [(1, "Dari JAKARTA ke Bandung"), (2, "Jákarta Timur"), (3, "Medan")])
    (tmp_path / "titik.geojson").write_text(json.dumps({
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "properties": {"nama": "Pelabuhan Jakarta", "kode": 7, "tag": ["a", "b"]},
                      "geometry": None}],
    }), encoding="utf-8")
    (tmp_path / "daftar.json").write_text(json.dumps([{"id": 1, "nama": "x"}, {"id": 2, "nama": None}]), encoding="utf-8")
    (tmp_path / "meta.json").write_text(json.dumps({"dibuat": "2026-01-01", "berkas": {}}), encoding="utf-8")
    (tmp_path / "rusak.json").write_text("{bukan json", encoding="utf-8")
    (tmp_path / "kosong.csv").write_text("", encoding="utf-8")
    (tmp_path / "catatan.txt").write_text("Jakarta\n", encoding="utf-8")
    (tmp_path / "SUMBER_DATA.md").write_text("# Jakarta\n", encoding="utf-8")
    (tmp_path / "sub").mkdir()
    with gzip.open(tmp_path / "sub" / "relasi.csv.gz", "wt", encoding="utf-8") as f:
        f.write("a,b\n1,Jakarta\n3,4\n")
    return tmp_path


def test_rapikan_huruf_kecil_tanpa_aksen_spasi_padat():
    assert pencarian.rapikan("  JÁKARTA   Pusat ") == "jakarta pusat"
    assert pencarian.rapikan(None) == ""
    assert pencarian.rapikan(12.5) == "12.5"
    seri = pencarian.rapikan_seri(pd.Series(["  JÁKARTA   Pusat ", None, 7]))
    assert list(seri) == ["jakarta pusat", "", "7"]


def test_muat_tabel_per_jenis_berkas(folder):
    kota = pencarian.muat_tabel(folder / "kota.csv")
    assert list(kota.columns) == ["kota", "pulau", "penduduk"]
    assert kota["penduduk"].tolist() == ["10500000", "2900000", "450000"], "semua sel dibaca sebagai teks"
    assert pencarian.muat_tabel(folder / "sub" / "relasi.csv.gz")["b"].tolist() == ["Jakarta", "4"]
    titik = pencarian.muat_tabel(folder / "titik.geojson")
    assert titik.iloc[0].to_dict() == {"nama": "Pelabuhan Jakarta", "kode": "7", "tag": '["a", "b"]'}
    assert pencarian.muat_tabel(folder / "daftar.json")["nama"].tolist() == ["x", ""]
    for nama in ["meta.json", "rusak.json", "kosong.csv", "catatan.txt", "SUMBER_DATA.md", "tidak_ada.csv"]:
        assert pencarian.muat_tabel(folder / nama) is None, nama


def test_muat_semua_hanya_tabel_urut_nama(folder):
    tabel = pencarian.muat_semua(folder)
    assert list(tabel) == ["catatan.csv", "daftar.json", "kota.csv", "sub/relasi.csv.gz", "titik.geojson"]
    assert pencarian.muat_semua(folder / "tidak_ada") == {}


def test_cari_tabel_menghitung_baris_dan_kolom(folder):
    kota = pencarian.muat_tabel(folder / "kota.csv")
    hasil = pencarian.cari_tabel(kota, "jawa", "kota.csv")
    assert (hasil.berkas, hasil.total_baris, hasil.baris_cocok) == ("kota.csv", 3, 2)
    assert hasil.kolom == (("pulau", 2),)
    assert [c["kota"] for c in hasil.contoh] == ["Jakarta", "Surabaya"]
    # Kata yang muncul di dua kolom pada baris yang sama dihitung satu baris, tetapi dua kolom.
    tulis_csv(folder / "ganda.csv", ["a", "b"], [("Jawa", "jawa"), ("x", "Jawa Barat"), ("y", "z")])
    ganda = pencarian.cari_tabel(pencarian.muat_tabel(folder / "ganda.csv"), "Jawa", "ganda.csv")
    assert ganda.baris_cocok == 2 and ganda.kolom == (("b", 2), ("a", 1))
    assert len(pencarian.cari_tabel(kota, "a", maks_contoh=1) or ()) == 0, "kata satu huruf diabaikan"
    assert pencarian.cari_tabel(kota, "jawa", maks_contoh=1).contoh == ({"kota": "Jakarta", "pulau": "Jawa", "penduduk": "10500000"},)
    assert pencarian.cari_tabel(kota, "tidak ada") is None
    assert pencarian.cari_tabel(pd.DataFrame(), "jawa") is None


def test_cari_tidak_peka_huruf_besar_dan_aksen(folder):
    tabel = pencarian.muat_semua(folder)
    for kata in ["jakarta", "JAKARTA", "Jákarta", " jakarta "]:
        hasil = pencarian.cari(tabel, kata)
        assert [(c.berkas, c.baris_cocok) for c in hasil] == [
            ("catatan.csv", 2), ("kota.csv", 1), ("sub/relasi.csv.gz", 1), ("titik.geojson", 1)], kata
    assert [c["teks"] for c in pencarian.cari(tabel, "jakarta")[0].contoh] == ["Dari JAKARTA ke Bandung", "Jákarta Timur"]


def test_cari_urut_baris_cocok_lalu_nama_dan_kata_pendek(folder):
    tabel = pencarian.muat_semua(folder)
    assert [c.berkas for c in pencarian.cari(tabel, "ja")] == ["catatan.csv", "kota.csv", "sub/relasi.csv.gz", "titik.geojson"]
    assert pencarian.cari(tabel, "j") == []
    assert pencarian.cari(tabel, "   ") == []
    assert pencarian.cari(tabel, "zzz") == []
    assert pencarian.cari_di_data("manado", folder)[0].berkas == "kota.csv"


def test_teks_ringkasan_tiga_keadaan(folder):
    hasil = pencarian.cari_di_data("Jakarta", folder)
    assert pencarian.teks_ringkasan(hasil, " Jakarta ", 5) == "Ditemukan 5 baris di 4 berkas dari 5 berkas data untuk “Jakarta”."
    assert pencarian.teks_ringkasan(hasil, "Jakarta") == "Ditemukan 5 baris di 4 berkas untuk “Jakarta”."
    assert pencarian.teks_ringkasan([], "zzz", 5) == "Tidak ada baris yang memuat “zzz” dari 5 berkas data."
    assert pencarian.teks_ringkasan([], "j", 5) == pencarian.TERLALU_PENDEK == "Ketik minimal 2 karakter."
    besar = [pencarian.Cocokan("a.csv", 2000000, 1234567, (("x", 1234567),), ())]
    assert pencarian.teks_ringkasan(besar, "x1") == "Ditemukan 1.234.567 baris di 1 berkas untuk “x1”."


def test_tabel_hasil_dan_contoh_markdown(folder):
    hasil = pencarian.cari_di_data("jakarta", folder)
    assert pencarian.tabel_hasil(hasil)[0] == {"Berkas": "catatan.csv", "Baris cocok": 2, "Total baris": 3, "Kolom cocok": "teks"}
    assert pencarian.tabel_hasil([]) == []
    assert pencarian.sorot("Dari JAKARTA ke Jakarta", "jakarta") == "Dari **JAKARTA** ke **Jakarta**"
    assert pencarian.sorot("Jakarta", "  ") == "Jakarta"
    assert pencarian.sorot("a.b", "a.b") == "**a.b**", "tanda baca dicari apa adanya, bukan sebagai regex"
    md = pencarian.contoh_markdown(hasil[0], "jakarta")
    assert md.split("\n") == [
        "**`catatan.csv`** · 2 dari 3 baris",
        "- teks: Dari **JAKARTA** ke Bandung",
        "- teks: Jákarta Timur",
    ]
    assert pencarian.contoh_markdown(hasil[1], "jakarta") == "**`kota.csv`** · 1 dari 3 baris\n- kota: **Jakarta**"


def test_kata_contoh_ditemukan_di_data_repo():
    tabel = pencarian.muat_semua()
    assert tabel, "folder data/ harus punya berkas tabel"
    hasil = pencarian.cari(tabel, pencarian.CONTOH)
    assert hasil, f"kata contoh {pencarian.CONTOH!r} harus ada di data"
    assert all(c.baris_cocok <= c.total_baris and c.contoh for c in hasil)
    assert pencarian.teks_ringkasan(hasil, pencarian.CONTOH, len(tabel)).startswith("Ditemukan ")
