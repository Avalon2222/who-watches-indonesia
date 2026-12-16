"""Tes modul penyaring: jenis kolom, syarat per kolom, penerapannya, sintaks teks, dan ringkasannya."""
import json

import pandas as pd
import pytest

from src import penyaring as ps


@pytest.fixture
def korban():
    return pd.DataFrame({
        "negara": ["Ukraina", "Ukraina", "Sudan", "Myanmar", " Myanmar", None, "Yaman", ""],
        "tahun": [2024, 2025, 2025, 2024, 2025, 2025, 2025, 2025],
        "korban": [100, 200, 300, 150, 150, 5, "tidak ada", 6],
        "judul": ["Serangan drone", "Gencatan senjata", "Sérangan darat", "Banjir", "Kudeta", "Pemilu", "Blokade", None],
        "militer": [True, False, True, True, False, True, False, True],
        "kosong": [None] * 8,
        "catatan": [f"catatan panjang nomor {i}" for i in range(8)],
    })


def test_jenis_kolom_dikenali_dari_isinya(korban):
    assert ps.jenis_kolom(korban) == {"negara": ps.KATEGORI, "tahun": ps.ANGKA, "korban": ps.ANGKA,
                                      "judul": ps.KATEGORI, "militer": ps.KATEGORI, "catatan": ps.KATEGORI}
    banyak = pd.DataFrame({"nama": [f"n{i}" for i in range(ps.MAKS_PILIHAN + 1)], "kode": [str(i) for i in range(31)]})
    assert ps.jenis_kolom(banyak) == {"nama": ps.TEKS, "kode": ps.ANGKA}, "teks bertipe str tetap angka; >30 nilai = teks"
    assert ps.jenis_kolom(pd.DataFrame({"x": [None, None], "y": ["", " "]})) == {}, "kolom kosong tidak bisa disaring"
    campur = pd.DataFrame({"nilai": [1, 2, 3, 4, "n/a"]})
    assert ps.jenis_kolom(campur) == {"nilai": ps.ANGKA}, "80 % angka sudah dianggap kolom angka"
    assert ps.jenis_kolom(pd.DataFrame({"nilai": [1, 2, "a", "b", "c"]})) == {"nilai": ps.KATEGORI}


def test_rentang_bulat_dan_pilihan(korban):
    assert ps.rentang(korban["korban"]) == (5.0, 300.0), "teks di kolom angka diabaikan"
    assert ps.bulat(korban["korban"]) and ps.bulat(korban["tahun"])
    assert not ps.bulat(pd.Series([1.5, 2.0]))
    assert not ps.bulat(pd.Series(["a", "b"]))
    with pytest.raises(ValueError):
        ps.rentang(korban["judul"])
    assert ps.pilihan(korban["negara"]) == ["Myanmar", "Sudan", "Ukraina", "Yaman"], "dirapikan, tanpa kosong, urut abjad"
    assert ps.pilihan(korban["militer"]) == ["False", "True"]
    assert ps.pilihan(pd.Series(["b", "A", "a", "B"])) == ["A", "a", "B", "b"], "urut tanpa peka huruf besar"


def test_konstruktor_syarat_menolak_masukan_kosong_atau_terbalik():
    assert ps.syarat_rentang("korban", 10, "20") == ps.Syarat("korban", ps.ANGKA, (10.0, 20.0))
    assert ps.syarat_rentang("korban", 7, 7).nilai == (7.0, 7.0)
    with pytest.raises(ValueError):
        ps.syarat_rentang("korban", 20, 10)
    with pytest.raises(ValueError):
        ps.syarat_rentang("korban", "a", 10)
    with pytest.raises(ValueError):
        ps.syarat_rentang("korban", float("nan"), 10)
    assert ps.syarat_pilihan("negara", ["Sudan", " Ukraina ", "Sudan", ""]).nilai == ("Sudan", "Ukraina")
    with pytest.raises(ValueError):
        ps.syarat_pilihan("negara", ["", None])
    assert ps.syarat_teks("judul", "  Serangan ").nilai == ("Serangan",)
    with pytest.raises(ValueError):
        ps.syarat_teks("judul", "   ")


def test_cocok_per_jenis_syarat(korban):
    assert list(ps.cocok(korban, ps.syarat_rentang("korban", 100, 200))) == [True, True, False, True, True, False, False, False]
    assert list(ps.cocok(korban, ps.syarat_pilihan("negara", ["Myanmar"]))) == [False, False, False, True, True, False, False, False], \
        "spasi di sel dirapikan dulu"
    assert list(ps.cocok(korban, ps.syarat_pilihan("militer", ["True"]))) == [True, False, True, True, False, True, False, True]
    assert list(ps.cocok(korban, ps.syarat_teks("judul", "serangan"))) == [True, False, True, False, False, False, False, False], \
        "tanpa peka huruf besar dan aksen; sel kosong tidak lolos"
    assert list(ps.cocok(korban, ps.syarat_teks("tahun", "2024"))) == [True, False, False, True, False, False, False, False], \
        "potongan teks boleh dipakai pada kolom angka"
    with pytest.raises(ValueError):
        ps.cocok(korban, ps.syarat_teks("tidak_ada", "x"))
    with pytest.raises(ValueError):
        ps.cocok(korban, ps.Syarat("korban", "aneh", (1,)))


def test_terapkan_menggabungkan_syarat_dengan_dan(korban):
    semua = ps.terapkan(korban, [])
    assert semua.equals(korban), "tanpa syarat semua baris lolos"
    hasil = ps.terapkan(korban, [ps.syarat_rentang("tahun", 2025, 2025), ps.syarat_pilihan("negara", ["Ukraina", "Sudan"])])
    assert list(hasil.index) == [1, 2], "indeks dan urutan asli dipertahankan"
    assert ps.topeng(korban, [ps.syarat_rentang("korban", 1000, 2000)]).sum() == 0


def test_keterangan_dan_tabel_syarat():
    assert ps.keterangan(ps.syarat_rentang("korban", 100, 1500.5)) == "korban antara 100 dan 1.500,50"
    assert ps.keterangan(ps.syarat_rentang("tahun", 2025, 2025)) == "tahun = 2.025"
    assert ps.keterangan(ps.syarat_pilihan("negara", ["Ukraina"])) == "negara = Ukraina"
    assert ps.keterangan(ps.syarat_pilihan("negara", ["Ukraina", "Sudan"])) == "negara salah satu dari Sudan, Ukraina"
    assert ps.keterangan(ps.syarat_teks("judul", "serangan")) == 'judul mengandung "serangan"'
    assert ps.tabel_syarat([ps.syarat_teks("judul", "x")]) == [{"Kolom": "judul", "Jenis": "teks", "Syarat": 'judul mengandung "x"'}]
    assert ps.tabel_syarat([]) == []


def test_teks_ringkasan_tiga_keadaan():
    syarat = [ps.syarat_rentang("korban", 100, 500), ps.syarat_pilihan("negara", ["Ukraina"])]
    assert ps.teks_ringkasan(4567, 4567, []) == "Belum ada syarat; semua 4.567 baris tampil."
    assert ps.teks_ringkasan(4567, 123, syarat) == ("123 dari 4.567 baris (2,7 %) lolos 2 syarat: "
                                                   "korban antara 100 dan 500; negara = Ukraina.")
    assert ps.teks_ringkasan(10, 0, syarat[:1]) == "Tidak ada baris yang lolos 1 syarat: korban antara 100 dan 500."
    assert ps.format_persen(1, 0) == "–"


def test_urai_sintaks_teks(korban):
    assert ps.urai("korban=100..500", korban) == ps.syarat_rentang("korban", 100, 500)
    assert ps.urai("korban = 1.000,5 .. 2e3", korban) == ps.syarat_rentang("korban", 1000.5, 2000), "spasi dan gaya angka Indonesia"
    assert ps.urai("tahun=2025", korban) == ps.syarat_rentang("tahun", 2025, 2025), "satu nilai pada kolom angka = sama persis"
    assert ps.urai("negara=Ukraina|Sudan", korban) == ps.syarat_pilihan("negara", ["Sudan", "Ukraina"])
    assert ps.urai("judul~serangan", korban) == ps.syarat_teks("judul", "serangan")
    assert ps.urai("tahun~202", korban) == ps.syarat_teks("tahun", "202"), "~ boleh pada kolom apa pun"
    assert ps.urai("judul~a=b", korban) == ps.syarat_teks("judul", "a=b"), "tanda sama dengan setelah ~ ikut potongan"
    panjang = pd.DataFrame({"nama": [f"nama {i}" for i in range(40)]})
    with pytest.raises(ValueError, match="nama~kata"):
        ps.urai("nama=nama 1", panjang)
    for salah in ("korban", "tidak_ada=1", "kosong=1", "korban=a..b", "korban=500..100", "negara=", "judul~ "):
        with pytest.raises(ValueError):
            ps.urai(salah, korban)


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "negara.csv").write_text(
        "negara,tahun,korban,judul\nA,2023,10,Serangan pagi\nA,2024,30,Banjir\nB,2024,5,Serangan malam\nB,2025,7,Pemilu\n",
        encoding="utf-8")
    (tmp_path / "kosong.csv").write_text("x,y\n,\n,\n", encoding="utf-8")
    (tmp_path / "pelabuhan.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"negara": "Indonesia", "nama": "Tanjung Priok"}, "geometry": None},
        {"type": "Feature", "properties": {"negara": "Singapura", "nama": "Tuas"}, "geometry": None},
    ]}), encoding="utf-8")
    (tmp_path / "rusak.json").write_text("{bukan json", encoding="utf-8")
    (tmp_path / "SUMBER_DATA.md").write_text("# catatan\n", encoding="utf-8")
    return tmp_path


def test_muat_berkas_tabel_hanya_tabel_yang_bisa_disaring(folder):
    tabel = ps.muat_berkas_tabel(folder)
    assert list(tabel) == ["negara.csv", "pelabuhan.geojson"], "tabel kosong, berkas rusak, dan Markdown dilewati"
    assert ps.jenis_kolom(tabel["pelabuhan.geojson"]) == {"negara": ps.KATEGORI, "nama": ps.KATEGORI}
    assert ps.muat_berkas_tabel(folder / "tidak_ada") == {}


def test_saring_berkas_dan_ringkas_kolom(folder):
    tabel, hasil, daftar = ps.saring_berkas("negara.csv", ("tahun=2024..2025", "judul~serangan"), folder)
    assert len(tabel) == 4 and list(hasil["negara"]) == ["B"]
    assert [ps.keterangan(s) for s in daftar] == ["tahun antara 2.024 dan 2.025", 'judul mengandung "serangan"']
    assert ps.ringkas_kolom(tabel) == [
        {"Kolom": "negara", "Jenis": "kategori", "Isi": "A | B"},
        {"Kolom": "tahun", "Jenis": "angka", "Isi": "2.023 .. 2.025"},
        {"Kolom": "korban", "Jenis": "angka", "Isi": "5 .. 30"},
        {"Kolom": "judul", "Jenis": "kategori", "Isi": "Banjir | Pemilu | Serangan malam | Serangan pagi"},
    ]
    with pytest.raises(FileNotFoundError):
        ps.saring_berkas("tidak_ada.csv", (), folder)


def test_berkas_contoh_dan_syarat_contoh_berlaku_di_data_asli():
    tabel, hasil, daftar = ps.saring_berkas(ps.BERKAS_CONTOH, ps.CONTOH)
    assert len(daftar) == len(ps.CONTOH) >= 1
    assert 0 < len(hasil) < len(tabel), "syarat contoh harus menyaring sebagian, bukan semua atau tidak sama sekali"


def test_main_mencetak_ringkasan(folder, capsys, monkeypatch):
    monkeypatch.setattr(ps, "FOLDER_DATA", folder)
    assert ps.main(["data/negara.csv", "korban=10..30"]) == 0
    keluar = capsys.readouterr().out
    assert keluar.startswith(f"{ps.JUDUL} negara.csv\n")
    assert "2 dari 4 baris (50,0 %) lolos 1 syarat: korban antara 10 dan 30." in keluar
    assert keluar.count("\n  ") == 2, "dua baris contoh hasil"
    assert ps.main(["negara.csv"]) == 0
    keluar = capsys.readouterr().out
    assert "negara (kategori): A | B" in keluar and "Belum ada syarat; semua 4 baris tampil." in keluar
    assert ps.main(["negara.csv", "korban=x"]) == 1
    assert capsys.readouterr().err.startswith("Gagal: ")
    assert ps.main(["tidak_ada.csv"]) == 1


def test_tabel_tampil_mengubah_isi_bersarang_jadi_teks():
    df = pd.DataFrame({"a": [{"x": 1}, [1, 2], None], "b": [1, 2, 3]})
    tampil = ps.tabel_tampil(df, 2)
    assert list(tampil["a"]) == ["{'x': 1}", "[1, 2]"] and list(tampil["b"]) == [1, 2]
    assert len(ps.tabel_tampil(df)) == 3


def test_csv_hasil_dan_nama_berkas(korban):
    hasil = ps.terapkan(korban, [ps.syarat_pilihan("negara", ["Sudan"])])
    teks = ps.csv_hasil(hasil)
    assert teks.splitlines()[0] == "negara,tahun,korban,judul,militer,kosong,catatan" and len(teks.splitlines()) == 2
    assert ps.nama_berkas_csv("berita_besar.csv", []) == "saring_berita_besar_semua.csv"
    assert ps.nama_berkas_csv("sub/Data Kapal.csv.gz", [ps.syarat_teks("a", "b")] * 2) == "saring_Data_Kapal_2syarat.csv"
    assert ps.nama_berkas_csv("???.json", []) == "saring_tabel_semua.csv"
