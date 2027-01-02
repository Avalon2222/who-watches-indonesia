"""Tes gabung dua berkas: tebakan kunci, baris tanpa pasangan, dan baris yang berlipat."""

import pandas as pd
import pytest

from src import ekspor_excel
from src import gabung_berkas as gb


def _kapal():
    return pd.DataFrame({"kapal": ["A", "B", "C", "D"], "id_kota": ["k2", "k1", None, "k9"], "muatan": [1, 2, 3, 4]})


def _kota():
    return pd.DataFrame({"id": ["k1", "k2", "k3", None], "kapal": ["x", "y", "z", "w"], "muatan": [1, 2, 3, 4]})


def test_urutan_baris_utama_tetap_dan_kunci_kosong_tidak_cocok():
    g = gb.gabung(_kapal(), _kota(), "id_kota", "id", nama_kanan="data/kota.csv")
    assert list(g.tabel["kapal"]) == ["A", "B", "C", "D"]
    assert list(g.tabel["kapal (kota)"].fillna("")) == ["y", "x", "", ""], "None di kedua berkas bukan pasangan"
    assert (g.berpasangan, g.kunci_kosong, g.tanpa_pasangan, g.baris_tambahan) == (2, 1, ("k9",), 0)
    assert "id" not in g.tabel.columns, "kunci pelengkap isinya sama dengan kunci utama"


def test_irisan_hanya_menyimpan_baris_yang_cocok():
    g = gb.gabung(_kapal(), _kota(), "id_kota", "id", gb.IRISAN)
    assert list(g.tabel["kapal"]) == ["A", "B"]
    assert g.baris_kiri == 4 and g.berpasangan == 2, "ringkasan tetap menghitung dari seluruh berkas utama"


def test_kunci_berulang_menambah_baris_dan_diperingatkan():
    kanan = pd.DataFrame({"id": ["k1", "k1", "k2"], "isi": [10, 11, 20]})
    for cara, baris in ((gb.SEMUA, 5), (gb.IRISAN, 3)):
        g = gb.gabung(_kapal(), kanan, "id_kota", "id", cara)
        assert len(g.tabel) == baris and g.baris_tambahan == 1 and g.kunci_berulang == 1
        assert "1 kunci berulang" in gb.teks_ringkasan(g) and "⚠️" in gb.teks_ringkasan(g)
    assert list(g.tabel["isi"]) == [20, 10, 11]


def test_kunci_berulang_yang_tidak_terpakai_tidak_dihitung():
    kanan = pd.DataFrame({"id": ["k1", "k2", "zz", "zz"], "isi": [1, 2, 3, 4]})
    g = gb.gabung(_kapal(), kanan, "id_kota", "id")
    assert (g.kunci_berulang, g.baris_tambahan) == (0, 0) and "⚠️" not in gb.teks_ringkasan(g)


def test_kolom_bulat_tetap_bulat_walau_ada_baris_tanpa_pasangan():
    g = gb.gabung(_kapal(), pd.DataFrame({"id": ["k1", "k2"], "tahun": [2023, 2024]}), "id_kota", "id")
    assert gb.csv_gabungan(g).splitlines()[1:] == ["A,k2,1,2024", "B,k1,2,2023", "C,,3,", "D,k9,4,"]


def test_angka_desimal_dan_bulat_dianggap_sama():
    kiri = pd.DataFrame({"imo": [9969613.0, None, 12.5]})
    kanan = pd.DataFrame({"imo": ["9969613", "12.5"], "nama": ["Satu", "Dua"]})
    assert list(gb.teks_kunci(kiri["imo"])) == ["9969613", "", "12.5"]
    assert list(gb.gabung(kiri, kanan, "imo", "imo").tabel["nama"].fillna("")) == ["Satu", "", "Dua"]


def test_saran_mendahulukan_kunci_yang_tidak_berulang():
    kiri = pd.DataFrame({"kode": ["a", "b", "b"], "n": [1, 2, 3]})
    kanan = pd.DataFrame({"grup": ["a", "b", "b"], "kode_kota": ["a", "b", "c"], "n": [1, 2, 3]})
    saran = gb.saran_kunci(kiri, kanan)
    assert [k.label for k in saran] == ["kode = kode_kota", "kode = grup"], "kolom angka n hanya kebetulan sama"
    assert saran[0].unik and not saran[1].unik and saran[0].cocok == 1
    assert gb.saran_kunci(kiri, pd.DataFrame({"lain": ["x", "y"]})) == []


def test_kolom_salah_dan_hasil_terlalu_besar_ditolak(monkeypatch):
    with pytest.raises(ValueError, match="'lain' tidak ada di berkas utama"):
        gb.gabung(_kapal(), _kota(), "lain", "id")
    with pytest.raises(ValueError, match="tidak ada di berkas pelengkap"):
        gb.gabung(_kapal(), _kota(), "id_kota", "lain")
    with pytest.raises(ValueError, match="tidak dikenal"):
        gb.gabung(_kapal(), _kota(), "id_kota", "id", "silang")
    monkeypatch.setattr(gb, "MAKS_BARIS", 3)
    with pytest.raises(ValueError, match="4 baris"):
        gb.gabung(_kapal(), _kota(), "id_kota", "id")


def test_ringkasan_memotong_daftar_kunci_yang_hilang():
    kiri = pd.DataFrame({"k": [f"n{i}" for i in range(6)]})
    g = gb.gabung(kiri, pd.DataFrame({"k": ["n0"], "isi": [1]}), "k", "k")
    assert gb.teks_ringkasan(g) == (
        "1 dari 6 baris mendapat pasangan (16,7 %). Kunci yang tidak ditemukan: n1, n2, n3, dan 2 lainnya.")


def test_nama_kolom_hasil_tidak_pernah_kembar():
    kiri = pd.DataFrame({"k": ["a"], "nama": [1], "nama (kota)": [2]})
    g = gb.gabung(kiri, pd.DataFrame({"k": ["a"], "nama": [3]}), "k", "k", nama_kanan="kota.csv")
    assert list(g.tabel.columns) == ["k", "nama", "nama (kota)", "nama (kota 2)"]
    assert gb.csv_gabungan(g) == "k,nama,nama (kota),nama (kota 2)\na,1,2,3\n"
    assert gb.nama_berkas_csv("sample/kapal.csv", "kota.json") == "kapal-dengan-kota.csv"


def test_berkas_bawaan_punya_kunci_yang_cocok():
    tabel = ekspor_excel.muat_tabel_semua()
    kiri, kanan = tabel[gb.BERKAS_KIRI], tabel[gb.BERKAS_KANAN]
    saran = gb.saran_kunci(kiri, kanan)
    assert (saran[0].kiri, saran[0].kanan) == ("negara_kode", "kode_gcat")
    g = gb.gabung(kiri, kanan, saran[0].kiri, saran[0].kanan, nama_kanan=gb.BERKAS_KANAN)
    assert len(g.tabel) == len(kiri) + g.baris_tambahan and g.berpasangan > 0


def test_perintah_terminal_menulis_csv(tmp_path, capsys):
    keluar = tmp_path / "hasil.csv"
    assert gb.main([f"data/{gb.BERKAS_KIRI}", gb.BERKAS_KANAN, "--keluar", str(keluar)]) == 0
    teks = capsys.readouterr().out
    assert "mendapat pasangan" in teks and str(keluar) in teks
    tabel = ekspor_excel.muat_tabel_semua()
    assert len(pd.read_csv(keluar, low_memory=False)) >= len(tabel[gb.BERKAS_KIRI])


def test_perintah_terminal_menolak_masukan_salah(tmp_path, capsys):
    assert gb.main(["tidak-ada.csv", gb.BERKAS_KANAN]) == 1
    assert "tidak bisa dibaca" in capsys.readouterr().err
    assert gb.main([gb.BERKAS_KIRI, gb.BERKAS_KANAN, "--kunci", "tanpa-pemisah"]) == 1
    assert "utama=pelengkap" in capsys.readouterr().err
    assert gb.main([gb.BERKAS_KIRI, gb.BERKAS_KANAN, "--kunci", "lain=lain"]) == 1
    assert "tidak ada di berkas utama" in capsys.readouterr().err
    assert gb.main([gb.BERKAS_KIRI, gb.BERKAS_KANAN, "--keluar", str(tmp_path)]) == 1
    assert "Gagal menulis" in capsys.readouterr().err
