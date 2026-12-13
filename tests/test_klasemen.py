"""Tes modul klasemen: deteksi kolom kategori, penghitungan per kategori, peringkat kompetisi, dan tampilannya."""
import json

import pandas as pd
import pytest

from src import klasemen as kl


def tulis_csv(path, header, baris):
    teks = ",".join(header) + "\n" + "".join(",".join(map(str, b)) + "\n" for b in baris)
    path.write_text(teks, encoding="utf-8")
    return path


@pytest.fixture
def korban():
    return pd.DataFrame({
        "negara": ["Ukraina", "Ukraina", "Sudan", "Myanmar", "Myanmar", "Yaman", None, " "],
        "tahun": [2024, 2025, 2025, 2024, 2025, 2025, 2025, 2025],
        "korban": [100, 200, 300, 150, 150, "tidak ada", 5, 6],
        "lat": [49.0, 49.0, 15.5, 19.7, 19.7, 15.3, 0.0, 0.0],
        "url": ["https://a"] * 8,
        "keterangan": ["kalimat panjang sekali " * 4] * 8,
        "id": [f"k-{i}" for i in range(8)],
        "militer": [True, False, True, True, False, False, True, True],
    })


@pytest.fixture
def folder(tmp_path):
    tulis_csv(tmp_path / "negara.csv", ["negara", "tahun", "korban"],
              [("A", 2023, 10), ("A", 2024, 30), ("B", 2024, 5), ("B", 2025, 7), ("C", 2025, 1)])
    tulis_csv(tmp_path / "tanpa_kategori.csv", ["tahun", "nilai"], [(2023, 1), (2024, 2)])
    tulis_csv(tmp_path / "satu_nilai.csv", ["kota", "penduduk"], [("Jakarta", 10), ("Jakarta", 2)])
    (tmp_path / "pelabuhan.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"negara": "Indonesia", "nama": "Tanjung Priok"}, "geometry": None},
        {"type": "Feature", "properties": {"negara": "Indonesia", "nama": "Belawan"}, "geometry": None},
        {"type": "Feature", "properties": {"negara": "Singapura", "nama": "Tuas"}, "geometry": None},
    ]}), encoding="utf-8")
    (tmp_path / "rusak.json").write_text("{bukan json", encoding="utf-8")
    (tmp_path / "SUMBER_DATA.md").write_text("# catatan\n", encoding="utf-8")
    return tmp_path


def test_kolom_kategori_hanya_teks_pendek_yang_bermakna(korban):
    assert kl.kolom_kategori(korban) == ["negara", "militer"], "angka, waktu, koordinat, tautan, keterangan, dan id tidak ikut"
    assert kl.kolom_kategori(pd.DataFrame({"kota": ["Jakarta"] * 3})) == [], "satu nilai saja bukan kategori"
    banyak = pd.DataFrame({"nama": [f"n{i}" for i in range(kl.MAKS_UNIK + 1)]})
    assert kl.kolom_kategori(banyak) == [], "lebih dari MAKS_UNIK nilai berbeda = pengenal, bukan kategori"
    assert kl.kolom_kategori(pd.DataFrame({"nama": [f"n{i}" for i in range(kl.MAKS_UNIK)]})) == ["nama"]
    assert kl.kolom_kategori(pd.DataFrame({"kode_pos": ["12345", "67890", "11111"]})) == [], "angka bertipe teks tetap angka"
    ganda = pd.DataFrame({"negara": ["A", "B"], "negara_en": ["A", "B"], "iso3": ["AAA", "BBB"], "portid": ["p1", "p2"],
                          "callsign": ["GIA1", "GIA2"], "Tanggal": ["12 Des 2026", "13 Des 2026"], "Lintang": ["5 LS", "6 LS"]})
    assert kl.kolom_kategori(ganda) == ["negara"], "terjemahan, kode ISO, pengenal, dan kolom waktu/koordinat teks tidak ikut"
    assert kl.kolom_kategori(pd.DataFrame({"x": [None, None]})) == []


def test_ukuran_tersedia_dan_bawaan(korban):
    assert kl.ukuran_tersedia(korban) == kl.UKURAN
    assert kl.bawaan(korban) == ("negara", kl.TOTAL, "korban")
    hanya_teks = pd.DataFrame({"negara": ["A", "B"], "nama": ["x", "y"]})
    assert kl.ukuran_tersedia(hanya_teks) == (kl.BARIS,)
    assert kl.bawaan(hanya_teks) == ("negara", kl.BARIS, None)
    gunung = pd.DataFrame({"nama": ["Merapi", "Semeru", "Agung"], "provinsi": ["Jawa Tengah", "Jawa Timur", "Bali"],
                           "elevasi_m": [2930, 3676, 3031], "letusan": [3, 1, 2]})
    assert kl.kategori_bawaan(gunung) == "nama", "semua unik: kolom kategori pertama"
    assert kl.angka_bawaan(gunung) is None and kl.bawaan(gunung) == ("nama", kl.BARIS, None), "elevasi tidak layak dijumlahkan"
    gunung.loc[2, "provinsi"] = "Jawa Timur"
    assert kl.kategori_bawaan(gunung) == "provinsi", "kolom yang nilainya berulang didahulukan"
    gunung["jumlah_letusan"] = gunung.pop("letusan")
    assert kl.bawaan(gunung) == ("provinsi", kl.TOTAL, "jumlah_letusan")
    with pytest.raises(ValueError):
        kl.bawaan(pd.DataFrame({"nilai": [1, 2, 3]}))


def test_label_ukuran():
    assert kl.label_ukuran(kl.BARIS) == "Jumlah baris"
    assert kl.label_ukuran(kl.TOTAL, "korban") == "Total korban"
    assert kl.label_ukuran(kl.RATA, "korban") == "Rata-rata korban"
    assert kl.label_ukuran(kl.MAKS, "korban") == "Maksimum korban"


def test_hitung_total_rata_maksimum_dan_jumlah_baris(korban):
    tabel, kosong = kl.hitung(korban, "negara", kl.TOTAL, "korban")
    assert kosong == 2, "None dan spasi kosong dihitung sebagai tanpa kategori"
    assert dict(zip(tabel["kategori"], tabel["nilai"])) == {"Myanmar": 300.0, "Sudan": 300.0, "Ukraina": 300.0}, "Yaman tanpa angka terbaca dibuang"
    assert dict(zip(tabel["kategori"], tabel["baris"])) == {"Myanmar": 2, "Sudan": 1, "Ukraina": 2}
    rata, _ = kl.hitung(korban, "negara", kl.RATA, "korban")
    assert dict(zip(rata["kategori"], rata["nilai"])) == {"Myanmar": 150.0, "Sudan": 300.0, "Ukraina": 150.0}
    maks, _ = kl.hitung(korban, "negara", kl.MAKS, "korban")
    assert dict(zip(maks["kategori"], maks["nilai"])) == {"Myanmar": 150.0, "Sudan": 300.0, "Ukraina": 200.0}
    baris, _ = kl.hitung(korban, "negara", kl.BARIS)
    assert dict(zip(baris["kategori"], baris["nilai"])) == {"Myanmar": 2.0, "Sudan": 1.0, "Ukraina": 2.0, "Yaman": 1.0}
    bool_, _ = kl.hitung(korban, "militer", kl.BARIS)
    assert dict(zip(bool_["kategori"], bool_["baris"])) == {"False": 3, "True": 5}
    with pytest.raises(ValueError):
        kl.hitung(korban, "negara", "median", "korban")
    with pytest.raises(ValueError):
        kl.hitung(korban, "negara", kl.TOTAL, "tidak_ada")


def test_susun_peringkat_kompetisi_pangsa_dan_sisa(korban):
    k = kl.susun(korban, "negara", kl.TOTAL, "korban", n=2)
    assert [(b.peringkat, b.kategori, b.nilai, b.baris) for b in k.baris] == [(1, "Myanmar", 300.0, 2), (1, "Sudan", 300.0, 1)], "nilai sama berbagi posisi, urut nama"
    assert k.total == 900.0 and k.jumlah_kategori == 3 and k.kosong == 2
    assert [round(b.pangsa, 2) for b in k.baris] == [33.33, 33.33]
    assert k.sisa == kl.Baris(0, "1 negara lainnya", 300.0, 2, pytest.approx(33.33, abs=0.01))
    semua = kl.susun(korban, "negara", kl.MAKS, "korban", n=10)
    assert [(b.peringkat, b.kategori) for b in semua.baris] == [(1, "Sudan"), (2, "Ukraina"), (3, "Myanmar")]
    assert semua.total is None and semua.sisa is None and all(b.pangsa is None for b in semua.baris), "maksimum tidak dijumlahkan"
    bawah = kl.susun(korban, "negara", kl.BARIS, n=1, arah=kl.TERBAWAH)
    assert [(b.peringkat, b.kategori, b.nilai) for b in bawah.baris] == [(1, "Sudan", 1.0)]
    assert bawah.sisa.kategori == "3 negara lainnya" and bawah.sisa.nilai == 5.0
    assert round(bawah.sisa.pangsa, 1) == 83.3
    with pytest.raises(ValueError):
        kl.susun(korban, "negara", kl.BARIS, arah="acak")
    with pytest.raises(ValueError):
        kl.susun(korban, "negara", kl.BARIS, n=0)


def test_susun_lompati_posisi_setelah_seri_dan_tabel_kosong():
    df = pd.DataFrame({"tim": ["A", "B", "C", "D"], "poin": [9, 9, 9, 3]})
    k = kl.susun(df, "tim", kl.TOTAL, "poin")
    assert [b.peringkat for b in k.baris] == [1, 1, 1, 4]
    kosong = kl.susun(pd.DataFrame({"tim": [None, None], "poin": [1, 2]}), "tim", kl.TOTAL, "poin")
    assert kosong.baris == [] and kosong.total is None and kosong.kosong == 2
    assert kl.teks_ringkasan(kosong) == "Tidak ada tim yang bisa diurutkan menurut total poin."


def test_format_pangsa_tabel_dan_teks_ringkasan(korban):
    assert kl.format_pangsa(40.25) == "40,2 %" and kl.format_pangsa(0) == "0,0 %" and kl.format_pangsa(None) == "–"
    k = kl.susun(korban, "negara", kl.TOTAL, "korban", n=2)
    tabel = kl.tabel_klasemen(k)
    assert list(tabel[0]) == ["#", "negara", "Total korban", "Baris", "Pangsa"]
    assert tabel[0] == {"#": "1", "negara": "Myanmar", "Total korban": "300", "Baris": "2", "Pangsa": "33,3 %"}
    assert tabel[-1] == {"#": "–", "negara": "1 negara lainnya", "Total korban": "300", "Baris": "2", "Pangsa": "33,3 %"}
    assert kl.teks_ringkasan(k) == (
        "2 teratas dari 3 negara menurut total korban: Myanmar (300, pangsa 33,3 %) di posisi 1; "
        "2 teratas mencakup 66,7 % dari total; 2 baris tanpa negara diabaikan."
    )
    maks = kl.susun(korban.dropna(subset=["negara"]).query("negara != ' '"), "negara", kl.MAKS, "korban")
    assert "Pangsa" not in kl.tabel_klasemen(maks)[0]
    assert kl.teks_ringkasan(maks) == "3 teratas dari 3 negara menurut maksimum korban: Sudan (300) di posisi 1."


def test_grafik_batang_mendatar_posisi_satu_di_atas(korban):
    k = kl.susun(korban, "negara", kl.TOTAL, "korban", n=2)
    fig = kl.grafik(k, template="plotly_dark")
    assert len(fig.data) == 1 and fig.data[0].orientation == "h"
    assert list(fig.data[0].y) == ["Sudan", "Myanmar"], "dibalik supaya posisi 1 tergambar paling atas"
    assert list(fig.data[0].x) == [300.0, 300.0] and list(fig.data[0].text) == ["300", "300"]
    assert fig.layout.title.text == "Total korban per negara (2 teratas)"
    assert fig.layout.template.layout.paper_bgcolor == "rgb(17,17,17)"
    assert kl.grafik(k).layout.height == 260, "tinggi minimum"


def test_muat_berkas_kategori_dan_klasemen_berkas(folder, capsys):
    tabel = kl.muat_berkas_kategori(folder)
    assert list(tabel) == ["negara.csv", "pelabuhan.geojson"], "tanpa kolom kategori atau satu nilai saja tidak ikut"
    k = kl.klasemen_berkas("negara.csv", folder=folder)
    assert (k.kategori, k.ukuran, k.angka, k.n, k.arah) == ("negara", kl.TOTAL, "korban", kl.N_BAWAAN, kl.TERATAS)
    assert [(b.peringkat, b.kategori, b.nilai) for b in k.baris] == [(1, "A", 40.0), (2, "B", 12.0), (3, "C", 1.0)]
    k = kl.klasemen_berkas("pelabuhan.geojson", folder=folder)
    assert (k.ukuran, k.angka) == (kl.BARIS, None) and [(b.kategori, b.nilai) for b in k.baris] == [("Indonesia", 2.0), ("Singapura", 1.0)]
    k = kl.klasemen_berkas("negara.csv", "negara", kl.RATA, n=1, arah=kl.TERBAWAH, folder=folder)
    assert [(b.kategori, b.nilai) for b in k.baris] == [("C", 1.0)] and k.angka == "korban"
    tulis_csv(folder / "gunung.csv", ["provinsi", "elevasi_m"], [("Bali", 3031), ("Jawa Timur", 3676), ("Jawa Timur", 1000)])
    k = kl.klasemen_berkas("gunung.csv", folder=folder)
    assert (k.ukuran, k.angka) == (kl.BARIS, None), "elevasi tidak dijumlahkan secara bawaan"
    assert kl.klasemen_berkas("gunung.csv", ukuran=kl.MAKS, folder=folder).angka == "elevasi_m", "kolom angka pertama dipinjam"
    assert kl.klasemen_berkas("negara.csv", angka="korban", folder=folder).ukuran == kl.TOTAL
    assert kl.klasemen_berkas("negara.csv", ukuran=kl.BARIS, angka="korban", folder=folder).angka is None
    with pytest.raises(FileNotFoundError):
        kl.klasemen_berkas("tidak_ada.csv", folder=folder)
    with pytest.raises(ValueError):
        kl.klasemen_berkas("negara.csv", "korban", folder=folder)
    with pytest.raises(ValueError):
        kl.klasemen_berkas("negara.csv", "negara", kl.TOTAL, "negara", folder=folder)
    with pytest.raises(ValueError):
        kl.klasemen_berkas("tanpa_kategori.csv", folder=folder)
    assert kl.main(["tidak_ada.csv"]) == 1
    assert "tidak bisa dibaca" in capsys.readouterr().err


def test_berkas_contoh_ada_dan_bisa_diurutkan(capsys):
    tabel = kl.muat_berkas_kategori()
    assert kl.BERKAS_CONTOH in tabel, f"berkas contoh harus ada di data/: {list(tabel)}"
    k = kl.klasemen_berkas()
    assert k.baris and k.baris[0].peringkat == 1
    assert kl.main([]) == 0
    keluaran = capsys.readouterr().out
    assert kl.BERKAS_CONTOH in keluaran and kl.teks_ringkasan(k) in keluaran
    assert kl.main([f"data/{kl.BERKAS_CONTOH}", "-", kl.BARIS, "-", "3", kl.TERBAWAH]) == 0
    assert "3 terbawah" in capsys.readouterr().out


def test_readme_menjelaskan_klasemen():
    from src.cuplikan import AKAR
    readme = (AKAR / "README.md").read_text(encoding="utf-8")
    assert f"## {kl.JUDUL}" in readme
    assert "python -m src.klasemen" in readme and "`src/klasemen.py`" in readme
    assert f"`{kl.BERKAS_CONTOH}`" in readme, "berkas contoh disebut di README"


