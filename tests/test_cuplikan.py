"""Tes modul perubahan: cuplikan berkas data dan perbandingannya dengan cuplikan tersimpan."""
import gzip
import json
from datetime import datetime, timezone

import pytest

from src import cuplikan


def tulis_csv(path, header, baris):
    teks = ",".join(header) + "\n" + "".join(",".join(map(str, b)) + "\n" for b in baris)
    path.write_text(teks, encoding="utf-8")
    return path


@pytest.fixture
def folder(tmp_path):
    tulis_csv(tmp_path / "harga.csv", ["tanggal", "harga"], [("2026-01-01", 1), ("2026-01-02", 2), ("2026-01-03", 3)])
    (tmp_path / "titik.geojson").write_text(json.dumps({
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "properties": {"nama": "A", "kode": 1}, "geometry": None}],
    }), encoding="utf-8")
    (tmp_path / "daftar.json").write_text(json.dumps([{"id": 1, "nama": "x"}, {"id": 2, "nama": "y"}]), encoding="utf-8")
    (tmp_path / "catatan.txt").write_text("satu\n\ndua\n", encoding="utf-8")
    (tmp_path / "SUMBER_DATA.md").write_text("# bukan data\n", encoding="utf-8")
    (tmp_path / "sub").mkdir()
    with gzip.open(tmp_path / "sub" / "relasi.csv.gz", "wt", encoding="utf-8") as f:
        f.write("a,b\n1,2\n3,4\n")
    (tmp_path / cuplikan.NAMA_CUPLIKAN).write_text("{}", encoding="utf-8")
    return tmp_path


def test_daftar_berkas_hanya_berkas_data_urut_nama(folder):
    nama = [p.relative_to(folder).as_posix() for p in cuplikan.daftar_berkas(folder)]
    assert nama == ["catatan.txt", "daftar.json", "harga.csv", "sub/relasi.csv.gz", "titik.geojson"]
    assert cuplikan.daftar_berkas(folder / "tidak_ada") == []


def test_ekstensi_ganda_dikenali():
    assert cuplikan.ekstensi("relasi.csv.gz") == ".csv.gz"
    assert cuplikan.ekstensi("DATA.CSV") == ".csv"
    assert cuplikan.ekstensi("peta.geojson") == ".geojson"
    assert cuplikan.ekstensi("catatan.md") == ".md"


def test_hitung_baris_per_jenis_berkas(folder):
    assert cuplikan.hitung_baris(folder / "harga.csv") == 3
    assert cuplikan.hitung_baris(folder / "sub" / "relasi.csv.gz") == 2
    assert cuplikan.hitung_baris(folder / "titik.geojson") == 1
    assert cuplikan.hitung_baris(folder / "daftar.json") == 2
    assert cuplikan.hitung_baris(folder / "catatan.txt") == 2
    (folder / "kosong.csv").write_text("", encoding="utf-8")
    assert cuplikan.hitung_baris(folder / "kosong.csv") == 0
    (folder / "model.parquet").write_bytes(b"\x00\x01")
    assert cuplikan.hitung_baris(folder / "model.parquet") is None


def test_kolom_berkas_dari_header_dan_properti(folder):
    assert cuplikan.kolom_berkas(folder / "harga.csv") == ["tanggal", "harga"]
    assert cuplikan.kolom_berkas(folder / "titik.geojson") == ["kode", "nama"]
    assert cuplikan.kolom_berkas(folder / "daftar.json") == ["id", "nama"]
    assert cuplikan.kolom_berkas(folder / "catatan.txt") is None
    (folder / "rusak.json").write_text("{bukan json", encoding="utf-8")
    assert cuplikan.kolom_berkas(folder / "rusak.json") is None
    assert cuplikan.hitung_baris(folder / "rusak.json") is None


def test_cuplikan_deterministik_dan_peka_isi(folder):
    satu = cuplikan.buat_cuplikan(folder, datetime(2026, 12, 9, 13, 0, tzinfo=cuplikan.WIB))
    dua = cuplikan.buat_cuplikan(folder, datetime(2026, 12, 9, 13, 0, tzinfo=cuplikan.WIB))
    assert satu == dua
    assert satu["dibuat"] == "2026-12-09T13:00:00+07:00"
    assert set(satu["berkas"]) == {"catatan.txt", "daftar.json", "harga.csv", "sub/relasi.csv.gz", "titik.geojson"}
    harga = satu["berkas"]["harga.csv"]
    assert harga["baris"] == 3 and harga["kolom"] == ["tanggal", "harga"] and len(harga["sidik"]) == 12
    tulis_csv(folder / "harga.csv", ["tanggal", "harga"], [("2026-01-01", 1), ("2026-01-02", 2), ("2026-01-03", 9)])
    tiga = cuplikan.buat_cuplikan(folder)
    assert tiga["berkas"]["harga.csv"]["sidik"] != harga["sidik"]
    assert tiga["berkas"]["harga.csv"]["baris"] == 3


def test_waktu_wib_mengubah_zona_lain():
    utc = datetime(2026, 12, 9, 6, 30, 15, 123456, tzinfo=timezone.utc)
    assert cuplikan.waktu_wib(utc) == "2026-12-09T13:30:15+07:00"
    assert cuplikan.waktu_wib(datetime(2026, 1, 2, 3, 4, 5)) == "2026-01-02T03:04:05+07:00"


def test_simpan_dan_muat_cuplikan(folder):
    hasil = cuplikan.buat_cuplikan(folder)
    path = cuplikan.simpan_cuplikan(hasil, folder / cuplikan.NAMA_CUPLIKAN)
    assert cuplikan.muat_cuplikan(path) == hasil
    assert cuplikan.muat_cuplikan(folder / "tidak_ada.json") is None
    path.write_text("{bukan json", encoding="utf-8")
    assert cuplikan.muat_cuplikan(path) is None
    path.write_text(json.dumps({"dibuat": "x"}), encoding="utf-8")
    assert cuplikan.muat_cuplikan(path) is None


def buat(**berkas):
    return {"dibuat": "2026-12-09T13:00:00+07:00", "berkas": berkas}


def berkas(baris, kolom, sidik, ukuran=100):
    return {"baris": baris, "kolom": kolom, "sidik": sidik, "ukuran": ukuran}


def test_bandingkan_mengenali_empat_jenis_dan_urutannya():
    lama = buat(
        **{"a.csv": berkas(10, ["x", "y"], "aaa"), "b.csv": berkas(5, ["x"], "bbb"),
           "hilang.csv": berkas(1, ["x"], "ccc"), "z.csv": berkas(3, ["x", "lama"], "zzz")},
    )
    baru = buat(
        **{"a.csv": berkas(10, ["x", "y"], "aaa"), "b.csv": berkas(8, ["x", "baru"], "bb2"),
           "baru.csv": berkas(2, ["q"], "ddd"), "z.csv": berkas(3, ["x"], "zz2")},
    )
    hasil = cuplikan.bandingkan(lama, baru)
    assert [(p.nama, p.jenis) for p in hasil] == [
        ("baru.csv", "baru"), ("hilang.csv", "hilang"), ("b.csv", "berubah"), ("z.csv", "berubah"), ("a.csv", "sama"),
    ]
    b = hasil[2]
    assert b.delta_baris == 3 and b.kolom_baru == ["baru"] and b.kolom_hilang == []
    assert b.keterangan == "+3 baris; kolom baru: baru"
    z = hasil[3]
    assert z.delta_baris == 0 and z.kolom_hilang == ["lama"]
    assert z.keterangan == "kolom hilang: lama"
    assert hasil[0].keterangan == "berkas baru (2 baris)"
    assert hasil[1].keterangan == "berkas tidak ada lagi"
    assert hasil[4].keterangan == "tidak berubah"
    assert cuplikan.ringkas(hasil) == {"baru": 1, "hilang": 1, "berubah": 2, "sama": 1}
    assert cuplikan.ada_perubahan(hasil)


def test_bandingkan_isi_berubah_tanpa_baris_dan_kolom_berubah():
    lama = buat(**{"a.csv": berkas(10, ["x"], "aaa")})
    baru = buat(**{"a.csv": berkas(10, ["x"], "bbb"), })
    (satu,) = cuplikan.bandingkan(lama, baru)
    assert satu.jenis == "berubah" and satu.delta_baris == 0
    assert satu.keterangan == "isi berubah, jumlah baris dan kolom tetap"
    baru["berkas"]["a.csv"]["baris"] = None
    (dua,) = cuplikan.bandingkan(lama, baru)
    assert dua.delta_baris is None
    assert cuplikan.bandingkan({}, {}) == []
    assert not cuplikan.ada_perubahan(cuplikan.bandingkan(lama, lama))


def test_format_tanggal_wib_dan_teks_ringkasan():
    assert cuplikan.format_tanggal("2026-12-09T13:20:00+07:00") == "9 Des 2026 13:20 WIB"
    assert cuplikan.format_tanggal("2026-12-09T06:20:00+00:00") == "9 Des 2026 13:20 WIB"
    assert cuplikan.format_tanggal("entah") == "entah"
    assert cuplikan.format_tanggal(None) == "tanggal tidak diketahui"
    lama = buat(**{"a.csv": berkas(10, ["x"], "aaa"), "b.csv": berkas(1, ["x"], "bbb")})
    sama = cuplikan.bandingkan(lama, lama)
    assert cuplikan.teks_ringkasan(sama, lama["dibuat"]) == "Semua 2 berkas data sama dengan cuplikan 9 Des 2026 13:00 WIB."
    baru = buat(**{"a.csv": berkas(12, ["x"], "aa2"), "c.csv": berkas(1, ["x"], "ccc")})
    teks = cuplikan.teks_ringkasan(cuplikan.bandingkan(lama, baru), lama["dibuat"])
    assert teks == "Sejak cuplikan 9 Des 2026 13:00 WIB: 1 berubah, 1 baru, 1 hilang dari 3 berkas data; 0 tidak berubah."


def test_tabel_perubahan_satu_baris_per_berkas():
    lama = buat(**{"a.csv": berkas(10, ["x"], "aaa", ukuran=2048), "h.csv": berkas(1, ["x"], "hhh", ukuran=10)})
    baru = buat(**{"a.csv": berkas(12, ["x"], "aa2", ukuran=3 * 1024 ** 2)})
    tabel = cuplikan.tabel_perubahan(cuplikan.bandingkan(lama, baru))
    assert [t["Berkas"] for t in tabel] == ["h.csv", "a.csv"]
    assert list(tabel[0]) == ["Berkas", "Status", "Baris lama", "Baris baru", "Δ baris", "Ukuran", "Keterangan"]
    assert tabel[0]["Status"] == "❌ hilang" and tabel[0]["Ukuran"] == "10 B"
    assert tabel[1]["Δ baris"] == 2 and tabel[1]["Ukuran"] == "3,0 MB" and tabel[1]["Status"] == "✏️ berubah"


def test_cuplikan_repo_tersimpan_dan_mencakup_semua_berkas_data():
    tersimpan = cuplikan.muat_cuplikan()
    assert tersimpan is not None, "jalankan `python -m src.cuplikan`"
    datetime.fromisoformat(tersimpan["dibuat"])
    assert set(tersimpan["berkas"]) == {p.relative_to(cuplikan.FOLDER_DATA).as_posix() for p in cuplikan.daftar_berkas()}
    assert cuplikan.NAMA_CUPLIKAN not in tersimpan["berkas"]
    for nama, isi in tersimpan["berkas"].items():
        assert isi["nama"] == nama and len(isi["sidik"]) == 12 and isi["ukuran"] > 0, nama


def test_main_cek_tanpa_menulis_dan_tulis_cuplikan(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cuplikan, "FOLDER_DATA", tmp_path)
    monkeypatch.setattr(cuplikan, "BERKAS_CUPLIKAN", tmp_path / cuplikan.NAMA_CUPLIKAN)
    monkeypatch.setattr(cuplikan, "AKAR", tmp_path.parent)
    tulis_csv(tmp_path / "harga.csv", ["tanggal", "harga"], [("2026-01-01", 1)])
    assert cuplikan.main(["--cek"]) == 1
    assert cuplikan.TANPA_CUPLIKAN in capsys.readouterr().out
    assert not (tmp_path / cuplikan.NAMA_CUPLIKAN).exists()
    assert cuplikan.main([]) == 0
    assert "Cuplikan ditulis" in capsys.readouterr().out
    assert cuplikan.main(["--cek"]) == 0
    assert "Semua 1 berkas data sama" in capsys.readouterr().out
    tulis_csv(tmp_path / "harga.csv", ["tanggal", "harga"], [("2026-01-01", 1), ("2026-01-02", 2)])
    assert cuplikan.main(["--cek"]) == 1
    keluaran = capsys.readouterr().out
    assert "1 berubah" in keluaran and "harga.csv: +1 baris" in keluaran


def test_readme_menjelaskan_cuplikan_data():
    readme = (cuplikan.AKAR / "README.md").read_text(encoding="utf-8")
    bagian = readme.split("## 🔄 Apa yang berubah")[1].split("\n## ")[0]
    assert "data/cuplikan_data.json" in bagian
    assert "python -m src.cuplikan" in bagian and "--cek" in bagian
