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



@pytest.mark.parametrize("nilai, judul, lebar", [
    ([], "id", 8.0),
    (["x" * 20], "id", 22.0),
    (["x" * 200], "id", 60.0),
    ([1, 2], "judul_yang_panjang", 20.0),
])
def test_lebar_kolom_dari_judul_dan_isi_dengan_batas(nilai, judul, lebar):
    assert ekspor_excel.lebar_kolom(pd.Series(nilai, dtype=object), judul) == lebar


def test_buku_kerja_berisi_daftar_isi_di_depan_lalu_satu_lembar_per_berkas(folder):
    tabel = ekspor_excel.muat_tabel_semua(folder)
    buku = pd.read_excel(io.BytesIO(ekspor_excel.buat_excel(tabel)), sheet_name=None)
    assert list(buku) == ["Daftar isi", "harga", "sub_harga", "titik"]
    daftar = buku["Daftar isi"]
    assert list(daftar.columns) == list(ekspor_excel.KOLOM_DAFTAR)
    assert list(daftar["berkas"]) == ["harga.csv", "sub/harga.csv", "titik.json"]
    assert list(buku["sub_harga"]["nilai"]) == [10, 20, 30]
    assert list(buku["titik"]["tag"]) == ["['a', 'b']", "[]"]


def test_lembar_punya_judul_beku_lebar_kolom_dan_tautan_daftar_isi(folder):
    from openpyxl import load_workbook

    tabel = ekspor_excel.muat_tabel_semua(folder)
    wb = load_workbook(io.BytesIO(ekspor_excel.buat_excel(tabel)))
    assert wb["sub_harga"].freeze_panes == "A2"
    assert wb["sub_harga"].column_dimensions["A"].width == ekspor_excel.LEBAR_MIN
    daftar = wb["Daftar isi"]
    assert [daftar.cell(row=r, column=1).hyperlink.location for r in (2, 3, 4)] == \
        ["'harga'!A1", "'sub_harga'!A1", "'titik'!A1"]
    assert wb.properties.created == ekspor_excel.WAKTU_TETAP


def test_buku_kerja_deterministik_walau_dibuat_di_detik_berbeda(folder):
    import time
    import zipfile

    tabel = ekspor_excel.muat_tabel_semua(folder)
    pertama = ekspor_excel.buat_excel(tabel)
    time.sleep(1.1)
    assert pertama == ekspor_excel.buat_excel(tabel)
    with zipfile.ZipFile(io.BytesIO(pertama)) as arsip:
        assert {i.date_time for i in arsip.infolist()} == {ekspor_excel.WAKTU_TETAP.timetuple()[:6]}


def test_buku_kerja_tanpa_tabel_hanya_daftar_isi_kosong():
    buku = pd.read_excel(io.BytesIO(ekspor_excel.buat_excel({})), sheet_name=None)
    assert list(buku) == ["Daftar isi"] and buku["Daftar isi"].empty


def test_nama_berkas_excel_dari_nama_repo():
    assert ekspor_excel.nama_berkas_excel() == f"{ekspor_excel.NAMA_REPO}-semua-tabel.xlsx"
    assert ekspor_excel.NAMA_REPO and "/" not in ekspor_excel.NAMA_REPO


def test_openpyxl_tercatat_di_requirements():
    baris = (AKAR / "requirements.txt").read_text(encoding="utf-8").splitlines()
    assert any(b.startswith("openpyxl==") for b in baris)



def test_buku_kerja_utuh_lolos_pemeriksaan(folder):
    tabel = ekspor_excel.muat_tabel_semua(folder)
    assert ekspor_excel.periksa_excel(ekspor_excel.buat_excel(tabel), tabel) == []


def test_pemeriksaan_menemukan_lembar_yang_berubah_hilang_atau_asing(folder):
    tabel = ekspor_excel.muat_tabel_semua(folder)
    lama = ekspor_excel.buat_excel(tabel)
    (folder / "sub" / "harga.csv").write_text("kode,nilai\nA,10\n", encoding="utf-8")
    (folder / "titik.json").unlink()
    (folder / "baru.csv").write_text("a\n1\n", encoding="utf-8")
    masalah = ekspor_excel.periksa_excel(lama, ekspor_excel.muat_tabel_semua(folder))
    assert masalah == [
        "baru.csv: ada di data/ tetapi tidak tercatat di Daftar isi",
        "sub/harga.csv: 3 baris di Excel, 1 di data/",
        "titik.json: tercatat di Daftar isi tetapi tidak ada di data/",
    ]


def test_pemeriksaan_berkas_bukan_excel_atau_tanpa_daftar_isi(folder):
    tabel = ekspor_excel.muat_tabel_semua(folder)
    assert ekspor_excel.periksa_excel(b"bukan excel", tabel) == ["bukan berkas Excel yang valid"]
    keluaran = io.BytesIO()
    tabel["harga.csv"].to_excel(keluaran, sheet_name="harga", index=False)
    assert ekspor_excel.periksa_excel(keluaran.getvalue(), tabel) == ["lembar Daftar isi tidak ada"]


def test_cli_tulis_lalu_cek(tmp_path, capsys):
    tujuan = tmp_path / "tabel.xlsx"
    assert ekspor_excel.main(["--keluar", str(tujuan)]) == 0
    assert tujuan.read_bytes() == ekspor_excel.buat_excel(ekspor_excel.muat_tabel_semua())
    assert str(tujuan) in capsys.readouterr().out
    assert ekspor_excel.main(["--cek", str(tujuan)]) == 0
    assert "✅" in capsys.readouterr().out


def test_cli_cek_berkas_tidak_cocok_keluar_satu(tmp_path, folder, capsys):
    lain = tmp_path / "lain.xlsx"
    lain.write_bytes(ekspor_excel.buat_excel(ekspor_excel.muat_tabel_semua(folder)))
    assert ekspor_excel.main(["--cek", str(lain)]) == 1
    keluaran = capsys.readouterr().out
    assert "❌" in keluaran and "tercatat di Daftar isi tetapi tidak ada di data/" in keluaran


def test_berkas_hasil_cli_diabaikan_git():
    aturan = (AKAR / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "*-semua-tabel.xlsx" in aturan



def test_readme_menjelaskan_ekspor_excel():
    readme = (AKAR / "README.md").read_text(encoding="utf-8")
    assert f"## {ekspor_excel.JUDUL}" in readme
    assert "Daftar isi" in readme
    assert "python -m src.ekspor_excel --cek" in readme
    assert readme.index(f"## {ekspor_excel.JUDUL}") < readme.index("## 📦 Paket data lengkap")
