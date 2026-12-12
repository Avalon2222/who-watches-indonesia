"""Tes modul dua_periode: deteksi kolom waktu/angka, pemotongan periode, dan ringkasan perbandingannya."""
import json

import pandas as pd
import pytest

from src import dua_periode as dp


def tulis_csv(path, header, baris):
    teks = ",".join(header) + "\n" + "".join(",".join(map(str, b)) + "\n" for b in baris)
    path.write_text(teks, encoding="utf-8")
    return path


@pytest.fixture
def harian():
    tanggal = pd.date_range("2026-10-01", "2026-12-15", freq="D")
    return pd.DataFrame({
        "tanggal": tanggal.strftime("%Y-%m-%d"),
        "nilai": range(len(tanggal)),
        "harga": [10.5] * len(tanggal),
        "lat": [-6.2] * len(tanggal),
        "nama": ["x"] * len(tanggal),
    })


@pytest.fixture
def folder(tmp_path):
    tulis_csv(tmp_path / "tahunan.csv", ["negara", "tahun", "korban"],
              [("A", 2023, 10), ("A", 2024, 30), ("B", 2024, 5), ("B", 2025, 7)])
    tulis_csv(tmp_path / "tanpa_waktu.csv", ["kota", "penduduk"], [("Jakarta", 10), ("Medan", 2)])
    (tmp_path / "berkomentar.csv").write_text("# Sumber: contoh\n# Lisensi: CC BY\ntanggal,nilai\n2026-01-01,1\n2026-02-01,2\n", encoding="utf-8")
    (tmp_path / "posisi.json").write_text(json.dumps([
        {"waktu_posisi": 1793469819, "kecepatan": 200.0}, {"waktu_posisi": 1793556219, "kecepatan": 100.0},
    ]), encoding="utf-8")
    (tmp_path / "gempa.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"time": 1793469819000, "mag": 5.1}, "geometry": None},
        {"type": "Feature", "properties": {"time": 1793469819000 + 86_400_000 * 10, "mag": 4.0}, "geometry": None},
    ]}), encoding="utf-8")
    (tmp_path / "bungkus.json").write_text(json.dumps({"Info": {"gempa": [
        {"DateTime": "2026-10-31T08:23:13+00:00", "Magnitude": "3.5"}, {"DateTime": "2026-11-02T01:00:00+00:00", "Magnitude": "5.0"},
    ]}}), encoding="utf-8")
    (tmp_path / "meta.json").write_text(json.dumps({"dibuat": "2026-01-01"}), encoding="utf-8")
    (tmp_path / "rusak.json").write_text("{bukan json", encoding="utf-8")
    (tmp_path / "kosong.csv").write_text("", encoding="utf-8")
    (tmp_path / "SUMBER_DATA.md").write_text("# catatan\n", encoding="utf-8")
    return tmp_path


def test_jenis_kolom_tanggal_tahun_epoch_dan_bukan_waktu(harian):
    assert dp.jenis_kolom(harian["tanggal"]) == "tanggal"
    assert dp.jenis_kolom(pd.Series(["01/02/2026", "15/03/2026", "x", "2/4/2026", "3/4/2026"], name="mulai")) == "tanggal"
    assert dp.ke_waktu(pd.Series(["01/02/2026", "15/03/2026"]), "tanggal").tolist() == [pd.Timestamp("2026-02-01"), pd.Timestamp("2026-03-15")], "garis miring = tanggal dulu"
    assert dp.jenis_kolom(pd.Series([2020, 2021, 2022], name="tahun")) == "tahun"
    assert dp.jenis_kolom(pd.Series([2020, 2021, 2022], name="elevasi_m")) is None, "angka 2020 tanpa nama tahun bukan waktu"
    assert dp.jenis_kolom(pd.Series([1793469819, 1793556219], name="waktu_posisi")) == "epoch"
    assert dp.jenis_kolom(pd.Series([1793469819000, 1793556219000], name="time")) == "epoch"
    assert dp.jenis_kolom(pd.Series([1793469819, 1793556219], name="jumlah")) is None
    assert dp.jenis_kolom(pd.Series(["Jakarta", "Medan"], name="kota")) is None
    assert dp.jenis_kolom(pd.Series([None, None], name="kosong")) is None
    assert dp.jenis_kolom(pd.Series(["2026-01-01", "bukan", "juga bukan", "x", "y"], name="campur")) is None


def test_ke_waktu_tiap_jenis_dan_nilai_rusak():
    tahun = dp.ke_waktu(pd.Series([2020, 2021.0, None]), "tahun")
    assert tahun.tolist()[:2] == [pd.Timestamp("2020-01-01"), pd.Timestamp("2021-01-01")]
    assert pd.isna(tahun.iloc[2])
    detik = dp.ke_waktu(pd.Series([1793469819, None]), "epoch")
    assert detik.iloc[0] == pd.Timestamp("2026-10-31 18:03:39")
    assert dp.ke_waktu(pd.Series([1793469819000]), "epoch").iloc[0] == pd.Timestamp("2026-10-31 18:03:39")
    teks = dp.ke_waktu(pd.Series(["2026-10-31T08:23:13+07:00", "2026-11-02", "x"]), "tanggal")
    assert teks.iloc[0] == pd.Timestamp("2026-10-31 01:23:13"), "zona waktu dikonversi ke UTC lalu dibuat naif"
    assert teks.iloc[1] == pd.Timestamp("2026-11-02")
    assert pd.isna(teks.iloc[2])


def test_kolom_waktu_dan_kolom_angka(harian):
    harian["tahun"] = 2026
    assert dp.kolom_waktu(harian) == {"tanggal": "tanggal", "tahun": "tahun"}
    assert dp.kolom_angka(harian) == ["nilai", "harga"], "tanpa kolom waktu, koordinat, dan teks"
    assert dp.kolom_angka(harian, kecuali=("nilai",)) == ["harga"]
    harian["id"] = 1
    harian["kode_bps"] = 32
    harian["mmsi"] = 525000001
    assert dp.kolom_angka(harian) == ["nilai", "harga"], "kolom pengenal tidak dijumlahkan"
    lebar = pd.DataFrame({f"k{i}": [1.0, 2.0] for i in range(12)})
    assert len(dp.kolom_angka(lebar)) == dp.MAKS_KOLOM_ANGKA


def test_satuan_bawaan_ikut_rentang_data():
    def seri(hari):
        return pd.Series(pd.date_range("2026-01-01", periods=hari, freq="D"))
    assert dp.satuan_bawaan(seri(5)) == "hari"
    assert dp.satuan_bawaan(pd.Series(pd.date_range("2026-01-01", periods=10, freq="h"))) == "jam"
    assert dp.satuan_bawaan(seri(30)) == "minggu"
    assert dp.satuan_bawaan(seri(200)) == "bulan"
    assert dp.satuan_bawaan(seri(4 * 365)) == "tahun"
    assert dp.satuan_bawaan(seri(5), "tahun") == "tahun"
    assert dp.satuan_bawaan(pd.Series([pd.NaT])) == "hari"


def test_daftar_periode_hanya_yang_ada_isinya_dengan_label_indonesia():
    waktu = pd.Series(pd.to_datetime(["2026-11-30", "2026-12-01", "2026-12-05", "2026-12-05", None]))
    bulan = dp.daftar_periode(waktu, "bulan")
    assert [(p.kunci, p.label, p.baris) for p in bulan] == [("2026-11", "Nov 2026", 1), ("2026-12", "Des 2026", 3)]
    assert bulan[1].awal == pd.Timestamp("2026-12-01") and bulan[1].akhir.date() == pd.Timestamp("2026-12-31").date()
    minggu = dp.daftar_periode(waktu, "minggu")
    assert [p.label for p in minggu] == ["30 Nov–6 Des 2026"], "satu minggu yang melintasi bulan"
    assert [p.label for p in dp.daftar_periode(waktu, "hari")] == ["30 Nov 2026", "1 Des 2026", "5 Des 2026"]
    assert [p.label for p in dp.daftar_periode(waktu, "tahun")] == ["2026"]
    jam = dp.daftar_periode(pd.Series(pd.to_datetime(["2026-12-05 14:05", "2026-12-05 14:50", "2026-12-05 16:00"])), "jam")
    assert [(p.label, p.baris) for p in jam] == [("5 Des 2026 14:00", 2), ("5 Des 2026 16:00", 1)]
    assert dp.daftar_periode(pd.Series([pd.NaT]), "bulan") == []
    with pytest.raises(ValueError):
        dp.daftar_periode(waktu, "dekade")


def test_label_minggu_dalam_satu_bulan_dan_lintas_tahun():
    assert dp.label_periode(pd.Period("2026-12-07", "W-SUN"), "minggu") == "7–13 Des 2026"
    assert dp.label_periode(pd.Period("2026-12-28", "W-SUN"), "minggu") == "28 Des 2026–3 Jan 2027"


def test_periode_bawaan_dan_cari_periode():
    waktu = pd.Series(pd.to_datetime(["2024-01-01", "2025-01-01", "2026-01-01"]))
    daftar = dp.daftar_periode(waktu, "tahun")
    a, b = dp.periode_bawaan(daftar)
    assert (a.label, b.label) == ("2025", "2026")
    assert dp.periode_bawaan(daftar[:1]) == (daftar[0], daftar[0])
    assert dp.periode_bawaan([]) is None
    assert dp.cari_periode(daftar, "2024") is daftar[0]
    assert dp.cari_periode(daftar, daftar[2].label) is daftar[2]
    assert dp.cari_periode(daftar, "1999") is None


def test_bandingkan_menghitung_baris_total_rata_dan_persen(harian):
    waktu = dp.ke_waktu(harian["tanggal"], "tanggal")
    daftar = dp.daftar_periode(waktu, "bulan")
    assert [p.label for p in daftar] == ["Okt 2026", "Nov 2026", "Des 2026"]
    okt, nov = daftar[0], daftar[1]
    baris = dp.bandingkan(harian, "tanggal", okt, nov)
    assert [r.metrik for r in baris] == [dp.METRIK_BARIS, "Total nilai", "Rata-rata nilai", "Total harga", "Rata-rata harga"]
    assert (baris[0].a, baris[0].b, baris[0].selisih) == (31, 30, -1)
    assert baris[0].persen == pytest.approx(-100 / 31)
    assert baris[1].a == sum(range(31)) and baris[1].b == sum(range(31, 61))
    assert baris[2].a == 15 and baris[2].b == 45.5
    assert baris[4].selisih == 0 and baris[4].persen == 0
    assert dp.hitung_arah(baris) == {"naik": 2, "turun": 1, "tetap": 1}, "total harga turun (31 vs 30 hari), rata-ratanya tetap"
    hanya = dp.bandingkan(harian, "tanggal", okt, nov, kolom=["harga"])
    assert [r.metrik for r in hanya] == [dp.METRIK_BARIS, "Total harga", "Rata-rata harga"]
    with pytest.raises(ValueError):
        dp.bandingkan(harian, "nama", okt, nov)


def test_periode_kosong_memberi_nol_dan_persen_tidak_terhitung(harian):
    kosong = dp.Periode("2027-01", "Jan 2027", pd.Timestamp("2027-01-01"), pd.Timestamp("2027-01-31 23:59:59"), 0)
    des = dp.daftar_periode(dp.ke_waktu(harian["tanggal"], "tanggal"), "bulan")[-1]
    baris = dp.bandingkan(harian, "tanggal", kosong, des, kolom=["nilai"])
    assert (baris[0].a, baris[0].b, baris[0].persen) == (0, 15, None), "pembagi nol -> persen None"
    assert baris[2].a is None and baris[2].selisih is None, "rata-rata periode kosong tidak ada"
    assert dp.persen_perubahan(None, 1) is None and dp.persen_perubahan(-10, -5) == 50


def test_format_angka_persen_selisih_gaya_indonesia():
    assert dp.format_angka(1234567) == "1.234.567"
    assert dp.format_angka(1234.5) == "1.234,50"
    assert dp.format_angka(-0.25) == "-0,25"
    assert dp.format_angka(None) == "–" and dp.format_angka(float("nan")) == "–"
    assert dp.format_persen(12.54) == "+12,5 %" and dp.format_persen(-3) == "-3,0 %" and dp.format_persen(0) == "0,0 %"
    assert dp.format_persen(None) == "–"
    assert dp.teks_selisih(1200) == "+1.200" and dp.teks_selisih(-3.5) == "-3,50" and dp.teks_selisih(0) == "0"
    assert dp.teks_selisih(None) == "–"


def test_tabel_dan_teks_ringkasan(harian):
    daftar = dp.daftar_periode(dp.ke_waktu(harian["tanggal"], "tanggal"), "bulan")
    baris = dp.bandingkan(harian, "tanggal", daftar[0], daftar[1], kolom=["nilai"])
    tabel = dp.tabel_banding(baris, "Okt 2026", "Nov 2026")
    assert list(tabel[0]) == ["Metrik", "A: Okt 2026", "B: Nov 2026", "Selisih", "Perubahan (%)"]
    assert tabel[0] == {"Metrik": dp.METRIK_BARIS, "A: Okt 2026": "31", "B: Nov 2026": "30", "Selisih": "-1", "Perubahan (%)": "-3,2 %"}
    assert tabel[1]["Selisih"] == "+900" and tabel[1]["Perubahan (%)"] == "+193,5 %"
    assert dp.teks_ringkasan(baris, "Okt 2026", "Nov 2026") == (
        "Okt 2026 → Nov 2026: 31 → 30 baris (-3,2 %); 2 metrik naik, 0 turun, 0 tetap."
    )
    assert dp.teks_ringkasan([], "A", "B") == "A → B: 0 → 0 baris (–); 0 metrik naik, 0 turun, 0 tetap."


def test_muat_tabel_per_jenis_berkas(folder):
    assert list(dp.muat_tabel(folder / "tahunan.csv").columns) == ["negara", "tahun", "korban"]
    assert list(dp.muat_tabel(folder / "berkomentar.csv").columns) == ["tanggal", "nilai"], "baris # di awal dilewati"
    assert dp.muat_tabel(folder / "posisi.json")["kecepatan"].tolist() == [200.0, 100.0]
    assert dp.muat_tabel(folder / "gempa.geojson")["mag"].tolist() == [5.1, 4.0]
    assert dp.muat_tabel(folder / "bungkus.json")["Magnitude"].tolist() == ["3.5", "5.0"], "daftar objek di dalam objek ditemukan"
    for nama in ["meta.json", "rusak.json", "kosong.csv", "SUMBER_DATA.md", "tidak_ada.csv"]:
        assert dp.muat_tabel(folder / nama) is None, nama


def test_muat_berkas_waktu_hanya_yang_punya_kolom_waktu(folder):
    tabel = dp.muat_berkas_waktu(folder)
    assert list(tabel) == ["berkomentar.csv", "bungkus.json", "gempa.geojson", "posisi.json", "tahunan.csv"]
    assert dp.kolom_waktu(tabel["tahunan.csv"]) == {"tahun": "tahun"}
    assert dp.kolom_waktu(tabel["gempa.geojson"]) == {"time": "epoch"}
    assert dp.muat_berkas_waktu(folder / "tidak_ada") == {}


def test_bandingkan_berkas_dari_terminal(folder, capsys):
    a, b, baris = dp.bandingkan_berkas("tahunan.csv", folder=folder)
    assert (a.label, b.label) == ("2024", "2025"), "bawaan: dua periode terakhir"
    assert (baris[0].a, baris[0].b) == (2, 1) and baris[1].a == 35 and baris[1].b == 7
    a, b, _ = dp.bandingkan_berkas("tahunan.csv", "tahun", "tahun", "2023", "2025", folder=folder)
    assert (a.kunci, b.kunci) == ("2023", "2025")
    with pytest.raises(ValueError):
        dp.bandingkan_berkas("tanpa_waktu.csv", folder=folder)
    with pytest.raises(ValueError):
        dp.bandingkan_berkas("tahunan.csv", "tahun", "tahun", "1999", "2025", folder=folder)
    with pytest.raises(FileNotFoundError):
        dp.bandingkan_berkas("tidak_ada.csv", folder=folder)
    assert dp.main(["tidak_ada.csv"]) == 1
    assert "tidak bisa dibaca" in capsys.readouterr().err


def test_berkas_contoh_ada_dan_bisa_dibandingkan(capsys):
    tabel = dp.muat_berkas_waktu()
    assert dp.BERKAS_CONTOH in tabel, f"berkas contoh harus ada di data/: {list(tabel)}"
    a, b, baris = dp.bandingkan_berkas()
    assert baris[0].metrik == dp.METRIK_BARIS and (baris[0].a or 0) + (baris[0].b or 0) > 0
    assert dp.main([]) == 0
    keluaran = capsys.readouterr().out
    assert dp.BERKAS_CONTOH in keluaran and dp.teks_ringkasan(baris, a.label, b.label) in keluaran




def test_readme_menjelaskan_pembanding_periode():
    from src.cuplikan import AKAR
    readme = (AKAR / "README.md").read_text(encoding="utf-8")
    assert f"## {dp.JUDUL}" in readme
    assert "python -m src.dua_periode" in readme and "`src/dua_periode.py`" in readme
    assert f"`{dp.BERKAS_CONTOH}`" in readme, "berkas contoh disebut di README"
