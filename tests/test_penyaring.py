"""Tes modul penyaring: jenis kolom, syarat per kolom, penerapannya, sintaks teks, dan ringkasannya."""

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
