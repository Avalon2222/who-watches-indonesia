"""Tes kamus data: menebak jenis kolom, merangkum setiap berkas tabel di data/, dan menuliskannya sebagai Markdown."""
import gzip
import json

import pandas as pd
import pytest

from src import kamus_data
from src.cuplikan import FOLDER_DATA, daftar_berkas, ekstensi


def tulis_csv(path, header, baris):
    teks = ",".join(header) + "\n" + "".join(",".join(map(str, b)) + "\n" for b in baris)
    path.write_text(teks, encoding="utf-8")
    return path


@pytest.fixture
def folder(tmp_path):
    tulis_csv(tmp_path / "kota.csv", ["kota", "pulau", "penduduk", "luas_km2", "ibu_kota", "tanggal", "catatan"], [
        ("Jakarta", "Jawa", 10500000, 661.5, "ya", "2026-01-05", "pusat pemerintahan"),
        ("Surabaya", "Jawa", 2900000, 350.5, "tidak", "2026-02-10", ""),
        ("Manado", "Jawa", 450000, 157.3, "tidak", "2026-03-15", "kota | pelabuhan"),
        ("Medan", "Sumatra", 2400000, 265.1, "tidak", "2025-12-31", ""),
    ])
    tulis_csv(tmp_path / "header_saja.csv", ["id", "nilai"], [])
    (tmp_path / "titik.geojson").write_text(json.dumps({
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "properties": {"nama": "Pelabuhan Jakarta", "kode": 7, "tag": ["a", "b"]},
             "geometry": {"type": "Point", "coordinates": [106.8, -6.1]}},
            {"type": "Feature", "properties": {"nama": "Pelabuhan Medan", "kode": 9, "tag": []},
             "geometry": {"type": "Point", "coordinates": [98.7, 3.6]}},
        ],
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


# ----------------------------------------------------------------------------- jenis kolom
@pytest.mark.parametrize("nilai, jenis", [
    ([1, 2, 3], "angka bulat"),
    ([1.0, 2.0, None], "angka bulat"),
    ([1.5, 2.0, 3.25], "angka desimal"),
    ([True, False, True], "boolean"),
    (["ya", "Tidak", "YA", None], "boolean"),
    (["true", "false"], "boolean"),
    (["2026-01-05", "2026-02-10T13:00:00+07:00", "2025-12-31 08:30"], "tanggal"),
    (["2026-01-05", "kemarin"], "teks"),
    (["Jawa", "Jawa", "Sumatra", "Jawa", "Sumatra", "Bali"], "kategori"),
    (["a", "b", "c", "d"], "teks"),
    ([None, None, "", "  "], "kosong"),
    ([], "kosong"),
    ([pd.Timestamp("2026-01-01"), pd.Timestamp("2026-01-02")], "tanggal"),
    ([float("inf"), 1.0], "angka bulat"),
])
def test_tebak_jenis(nilai, jenis):
    assert kamus_data.tebak_jenis(pd.Series(nilai, dtype=object if not nilai else None)) == jenis


def test_kategori_butuh_nilai_yang_berulang():
    sedikit_tapi_unik = pd.Series(["a", "b", "c"])
    assert kamus_data.tebak_jenis(sedikit_tapi_unik) == "teks"
    banyak_nilai = pd.Series([f"k{i % 25}" for i in range(200)])
    assert kamus_data.tebak_jenis(banyak_nilai) == "teks"
    assert kamus_data.tebak_jenis(pd.Series([f"k{i % 20}" for i in range(200)])) == "kategori"


# ----------------------------------------------------------------------------- ringkasan kolom
def test_ringkas_kolom_angka_mencatat_rentang_dan_contoh():
    k = kamus_data.ringkas_kolom("penduduk", pd.Series([10500000, 2900000, None, 2900000]))
    assert (k.jenis, k.terisi, k.kosong, k.unik) == ("angka bulat", 3, 1, 2)
    assert (k.minimum, k.maksimum) == ("2900000", "10500000")
    assert k.contoh == ("10500000", "2900000")
    assert k.persen_terisi == 75.0


def test_ringkas_kolom_desimal_dibulatkan_rapi():
    k = kamus_data.ringkas_kolom("rasio", pd.Series([0.123456, 2.5, 1234567.891]))
    assert k.jenis == "angka desimal"
    assert (k.minimum, k.maksimum) == ("0.12", "1.235e+06")
    assert k.contoh == ("0.12", "2.5", "1.235e+06")


def test_ringkas_kolom_kategori_memilih_nilai_paling_sering():
    k = kamus_data.ringkas_kolom("pulau", pd.Series(["Sumatra", "Jawa", "Jawa", "Bali", "Sumatra", "Jawa", "", None]))
    assert k.jenis == "kategori"
    assert (k.terisi, k.kosong, k.unik) == (6, 2, 3)
    assert k.contoh == ("Jawa", "Sumatra", "Bali")
    assert (k.minimum, k.maksimum) == ("", "")


def test_ringkas_kolom_tanggal_memakai_urutan_iso():
    k = kamus_data.ringkas_kolom("tanggal", pd.Series(["2026-02-10", "2025-12-31", "2026-01-05"]))
    assert k.jenis == "tanggal"
    assert (k.minimum, k.maksimum) == ("2025-12-31", "2026-02-10")


def test_ringkas_kolom_teks_memotong_contoh_panjang():
    panjang = "x" * 100
    k = kamus_data.ringkas_kolom("catatan", pd.Series([panjang, "pendek", "a  b\n c", "pendek"]))
    assert k.jenis == "teks"
    assert k.unik == 3
    assert k.contoh == ("x" * 39 + "…", "pendek", "a b c")
    assert len(k.contoh[0]) == kamus_data.PANJANG_CONTOH


def test_ringkas_kolom_kosong():
    k = kamus_data.ringkas_kolom("kosong", pd.Series([None, "", None]))
    assert k == kamus_data.Kolom("kosong", "kosong", 0, 3, 0, "", "", ())
    assert k.persen_terisi == 0.0


# ----------------------------------------------------------------------------- memuat berkas
def test_muat_tabel_menebak_jenis_dan_menangani_geojson(folder):
    df = kamus_data.muat_tabel(folder / "kota.csv")
    assert list(df.columns) == ["kota", "pulau", "penduduk", "luas_km2", "ibu_kota", "tanggal", "catatan"]
    assert pd.api.types.is_integer_dtype(df["penduduk"])
    geo = kamus_data.muat_tabel(folder / "titik.geojson")
    assert list(geo.columns) == ["nama", "kode", "tag", "geometri"]
    assert list(geo["geometri"]) == ["Point", "Point"]
    assert list(geo["tag"]) == ['["a", "b"]', "[]"]
    header = kamus_data.muat_tabel(folder / "header_saja.csv")
    assert list(header.columns) == ["id", "nilai"] and len(header) == 0


@pytest.mark.parametrize("nama", ["meta.json", "rusak.json", "kosong.csv", "catatan.txt", "SUMBER_DATA.md", "tidak_ada.csv"])
def test_muat_tabel_melewati_yang_bukan_tabel(folder, nama):
    assert kamus_data.muat_tabel(folder / nama) is None


def test_buat_kamus_urut_nama_dan_melewati_bukan_tabel(folder):
    kamus = kamus_data.buat_kamus(folder)
    assert [b.nama for b in kamus] == ["daftar.json", "header_saja.csv", "kota.csv", "sub/relasi.csv.gz", "titik.geojson"]
    kota = next(b for b in kamus if b.nama == "kota.csv")
    assert kota.baris == 4 and kota.jumlah_kolom == 7
    assert [k.jenis for k in kota.kolom] == ["teks", "kategori", "angka bulat", "angka desimal", "boolean", "tanggal", "teks"]
    assert kota.hitung_jenis() == {"angka bulat": 1, "angka desimal": 1, "tanggal": 1, "boolean": 1, "kategori": 1, "teks": 2}
    header = next(b for b in kamus if b.nama == "header_saja.csv")
    assert header.baris == 0 and [k.jenis for k in header.kolom] == ["kosong", "kosong"]
    assert kamus_data.buat_kamus(folder / "tidak_ada") == []


# ----------------------------------------------------------------------------- tabel dan teks
def test_tabel_berkas_dan_tabel_kolom(folder):
    kamus = kamus_data.buat_kamus(folder)
    tabel = kamus_data.tabel_berkas(kamus)
    assert [t["Berkas"] for t in tabel] == [b.nama for b in kamus]
    kota = next(t for t in tabel if t["Berkas"] == "kota.csv")
    assert kota == {"Berkas": "kota.csv", "Baris": 4, "Kolom": 7,
                    "Jenis kolom": "1 angka bulat, 1 angka desimal, 1 tanggal, 1 boolean, 1 kategori, 2 teks"}
    kolom = kamus_data.tabel_kolom(next(b for b in kamus if b.nama == "kota.csv"))
    assert list(kolom[0]) == ["Kolom", "Jenis", "Terisi", "Kosong", "Unik", "Min", "Maks", "Contoh"]
    assert kolom[2] == {"Kolom": "penduduk", "Jenis": "angka bulat", "Terisi": 4, "Kosong": 0, "Unik": 4,
                        "Min": "450000", "Maks": "10500000", "Contoh": "10500000 · 2900000 · 450000"}


def test_teks_ringkasan(folder):
    kamus = kamus_data.buat_kamus(folder)
    teks = kamus_data.teks_ringkasan(kamus)
    assert teks.startswith("5 berkas data, 17 kolom, 10 baris. Jenis kolom: ")
    assert "2 kategori" in teks and teks.endswith(".")
    assert kamus_data.teks_ringkasan([]) == kamus_data.TANPA_DATA


def test_teks_markdown_punya_judul_tabel_dan_escape_pipa(folder):
    kamus = kamus_data.buat_kamus(folder)
    md = kamus_data.teks_markdown(kamus, dibuat="11 Des 2026 10:00 WIB", judul_proyek="Proyek Uji")
    assert md.startswith("# 📒 Kamus data · Proyek Uji\n\nDibuat otomatis dari isi folder `data/` pada 11 Des 2026 10:00 WIB")
    assert "| `kota.csv` | 4 | 7 |" in md
    assert "## `kota.csv`\n\n4 baris · 7 kolom\n\n| Kolom | Jenis | Terisi | Unik | Min | Maks | Contoh |" in md
    assert "| `penduduk` | angka bulat | 4 | 4 | 450000 | 10500000 | 10500000 · 2900000 · 450000 |" in md
    assert "kota \\| pelabuhan" in md, "tanda | di nilai tidak boleh merusak tabel"
    assert "| `ibu_kota` | boolean | 4 | 2 |  |  | tidak · ya |" in md
    assert md.count("\n## `") == len(kamus)
    assert md.endswith("|\n") and "\n\n\n" not in md
    assert kamus_data.teks_markdown([]) == f"# {kamus_data.JUDUL}\n\nDibuat otomatis dari isi folder `data/` dengan `python -m src.kamus_data`. {kamus_data.TANPA_DATA}\n"


def test_terisi_dengan_persen_saat_ada_yang_kosong(folder):
    kamus = kamus_data.buat_kamus(folder)
    md = kamus_data.teks_markdown(kamus)
    assert "| `catatan` | teks | 2 (50%) | 2 |" in md


# ----------------------------------------------------------------------------- data repo
def test_kamus_repo_mencakup_semua_berkas_tabel():
    kamus = kamus_data.buat_kamus()
    assert kamus, "folder data/ harus punya minimal satu berkas tabel"
    nama = [b.nama for b in kamus]
    assert nama == sorted(nama)
    tabel = [p.relative_to(FOLDER_DATA).as_posix() for p in daftar_berkas()
             if ekstensi(p.name) in kamus_data.EKSTENSI_TABEL and kamus_data.muat_tabel(p) is not None]
    assert nama == tabel
    for berkas in kamus:
        assert berkas.kolom, berkas.nama
        for kolom in berkas.kolom:
            assert kolom.jenis in kamus_data.JENIS, (berkas.nama, kolom.nama)
            assert kolom.terisi + kolom.kosong == berkas.baris, (berkas.nama, kolom.nama)
            assert len(kolom.contoh) <= kamus_data.MAKS_CONTOH
    assert kamus_data.teks_ringkasan(kamus).startswith(f"{len(kamus)} berkas data")


# ----------------------------------------------------------------------------- docs/KAMUS_DATA.md
def test_struktur_bisa_dibaca_kembali_dari_markdown(folder):
    kamus = kamus_data.buat_kamus(folder)
    md = kamus_data.teks_markdown(kamus, dibuat="11 Des 2026", judul_proyek="Uji | Pipa")
    assert kamus_data.struktur_dari_markdown(md) == kamus_data.struktur(kamus)
    assert kamus_data.struktur_dari_markdown("# kosong\n") == {}


def test_beda_struktur_menyebut_berkas_dan_kolom():
    lama = {"a.csv": ["x", "y"], "b.csv": ["id"], "hilang.csv": ["z"]}
    baru = {"a.csv": ["x", "w"], "b.csv": ["id"], "baru.csv": ["q"]}
    assert kamus_data.beda_struktur(lama, baru) == [
        "a.csv: kolom berubah (kolom hilang: y; kolom baru: w)",
        "baru.csv: belum ada di kamus",
        "hilang.csv: ada di kamus, tidak ada lagi di data/",
    ]
    assert kamus_data.beda_struktur({"a.csv": ["x", "y"]}, {"a.csv": ["y", "x"]}) == ["a.csv: kolom berubah (urutan berbeda)"]
    assert kamus_data.beda_struktur(lama, lama) == []


def test_simpan_kamus_menulis_markdown_dengan_judul_proyek(folder, tmp_path):
    kamus = kamus_data.buat_kamus(folder)
    path = kamus_data.simpan_kamus(kamus, tmp_path / "docs" / "KAMUS.md", dibuat="11 Des 2026 10:00 WIB")
    teks = path.read_text(encoding="utf-8")
    assert teks == kamus_data.teks_markdown(kamus, "11 Des 2026 10:00 WIB", kamus_data.judul_proyek())
    assert kamus_data.judul_proyek() and kamus_data.judul_proyek() in teks.splitlines()[0]


def test_main_menulis_lalu_cek_mendeteksi_perubahan(folder, tmp_path, capsys):
    keluaran = tmp_path / "KAMUS.md"
    assert kamus_data.main(["--cek", "--folder", str(folder), "--keluaran", str(keluaran)]) == 1
    assert "belum ada" in capsys.readouterr().out
    assert kamus_data.main(["--folder", str(folder), "--keluaran", str(keluaran)]) == 0
    assert "Kamus data ditulis ke" in capsys.readouterr().out
    assert kamus_data.main(["--cek", "--folder", str(folder), "--keluaran", str(keluaran)]) == 0
    assert "masih sesuai" in capsys.readouterr().out
    tulis_csv(folder / "kota.csv", ["kota", "pulau"], [("Jakarta", "Jawa")])
    (folder / "tambahan.csv").write_text("x\n1\n", encoding="utf-8")
    assert kamus_data.main(["--cek", "--folder", str(folder), "--keluaran", str(keluaran)]) == 1
    keluar = capsys.readouterr().out
    assert "kota.csv: kolom berubah (kolom hilang: penduduk, luas_km2, ibu_kota, tanggal, catatan)" in keluar
    assert "tambahan.csv: belum ada di kamus" in keluar and "2 perbedaan." in keluar


def test_kamus_tersimpan_sinkron_dengan_data_repo():
    assert kamus_data.BERKAS_KAMUS.is_file(), "jalankan python -m src.kamus_data"
    tersimpan = kamus_data.struktur_dari_markdown(kamus_data.BERKAS_KAMUS.read_text(encoding="utf-8"))
    assert kamus_data.beda_struktur(tersimpan, kamus_data.struktur(kamus_data.buat_kamus())) == []
