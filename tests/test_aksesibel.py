"""Tes data di balik grafik (src/aksesibel.py)."""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src import aksesibel as ak


def test_nama_berkas_aman():
    assert ak.nama_berkas("<b>Kapal per Bendera</b> (2024)") == "kapal-per-bendera-2024.csv"
    assert ak.nama_berkas("Énergi & Air", "json") == "energi-air.json"
    assert ak.nama_berkas("", cadangan="grafik-1") == "grafik-1.csv"
    assert len(ak.nama_berkas("x" * 200)) == len("x" * 60) + 4


def test_judul_dari_sumbu_kalau_kosong():
    fig = px.bar(pd.DataFrame({"negara": ["A"], "jumlah": [3]}), x="negara", y="jumlah")
    assert ak.judul_grafik(fig) == "jumlah menurut negara"
    fig.update_layout(title="<b>Judul</b><br>Subjudul")
    assert ak.judul_grafik(fig) == "Judul Subjudul"


def test_data_garis_satu_seri():
    df = pd.DataFrame({"tahun": [2020, 2021, 2022], "nilai": [1.5, 2.0, 3.0]})
    data = ak.data_grafik(px.line(df, x="tahun", y="nilai"))
    assert list(data.columns) == ["x", "y"]
    assert data["y"].tolist() == [1.5, 2.0, 3.0]


def test_data_banyak_seri_punya_kolom_seri():
    df = pd.DataFrame({"x": [1, 2, 1, 2], "y": [3, 4, 5, 6], "grup": ["a", "a", "b", "b"]})
    data = ak.data_grafik(px.bar(df, x="x", y="y", color="grup"))
    assert data["seri"].tolist() == ["a", "a", "b", "b"]


def test_data_pie_choropleth_dan_peta_titik():
    pie = go.Figure(go.Pie(labels=["A", "B"], values=[2, 8]))
    assert ak.data_grafik(pie).to_dict("list") == {"label": ["A", "B"], "nilai": [2, 8]}
    peta = go.Figure(go.Choropleth(locations=["IDN", "MYS"], z=[10, 4]))
    assert ak.data_grafik(peta)["lokasi"].tolist() == ["IDN", "MYS"]
    titik = go.Figure(go.Scattergeo(lat=[-6.2, 1.3], lon=[106.8, 103.8], text=["Jakarta", "Singapura"]))
    assert ak.data_grafik(titik)["teks"].tolist() == ["Jakarta", "Singapura"]


def test_data_sankey_pakai_nama_node():
    fig = go.Figure(go.Sankey(node={"label": ["A", "B", "C"]},
                              link={"source": [0, 0], "target": [1, 2], "value": [5, 3]}))
    data = ak.data_grafik(fig)
    assert data[["dari", "ke"]].values.tolist() == [["A", "B"], ["A", "C"]]


def test_data_heatmap_jadi_format_panjang():
    fig = go.Figure(go.Heatmap(z=[[1, 2], [3, 4]], x=["a", "b"], y=["p", "q"]))
    data = ak.data_grafik(fig)
    assert len(data) == 4
    assert data.loc[data["nilai"] == 4, ["x", "y"]].values.tolist() == [["b", "q"]]


def test_figure_kosong_dan_csv_ber_bom():
    assert ak.data_grafik(go.Figure()).empty
    isi = ak.csv_bytes(pd.DataFrame({"nama": ["Médan"]}))
    assert isi.startswith(b"\xef\xbb\xbf")
    assert "Médan" in isi.decode("utf-8-sig")


def test_format_angka_gaya_indonesia():
    assert ak.format_angka(1234567) == "1.234.567"
    assert ak.format_angka(2024) == "2024"
    assert ak.format_angka(3.14159) == "3,14"
    assert ak.format_angka(2.0) == "2"
    assert ak.format_angka(float("nan")) == "-"
    assert ak.format_angka("abc") == "abc"


def test_tren_naik_turun_datar():
    assert ak.tren([1, 2, 3, 4]) == "naik"
    assert ak.tren([10, 8, 5]) == "turun"
    assert ak.tren([100, 120, 101]) == "cenderung datar"
    assert ak.tren([1, 2]) == ""


def test_deskripsi_garis_sebut_puncak_dan_tren():
    df = pd.DataFrame({"tanggal": pd.date_range("2024-01-01", periods=4), "harga": [10, 30, 20, 40]})
    teks = ak.deskripsi_grafik(px.line(df, x="tanggal", y="harga", title="Harga harian"))
    assert teks.startswith('Grafik garis "Harga harian".')
    assert "Tertinggi 40 (2024-01-04)" in teks
    assert "terendah 10 (2024-01-01)" in teks
    assert "naik" in teks


def test_deskripsi_batang_horizontal_pakai_sumbu_x_sebagai_nilai():
    df = pd.DataFrame({"negara": ["A", "B", "C"], "jumlah": [5, 50, 1]})
    teks = ak.deskripsi_grafik(px.bar(df, x="jumlah", y="negara", orientation="h"))
    assert "Tertinggi 50 (B)" in teks
    assert "terendah 1 (C)" in teks
    assert "Secara umum" not in teks


def test_deskripsi_pie_dan_choropleth():
    pie = go.Figure(go.Pie(labels=["A", "B", "C"], values=[1, 6, 3]), layout={"title": "Porsi"})
    assert ak.deskripsi_grafik(pie) == 'Grafik lingkaran "Porsi". 3 bagian. Terbesar: B 6 (60%), C 3 (30%), A 1 (10%).'
    peta = go.Figure(go.Choropleth(locations=["IDN", "MYS"], z=[10, 4]))
    assert "Tertinggi IDN (10), terendah MYS (4)" in ak.deskripsi_grafik(peta)


def test_deskripsi_banyak_seri_cari_puncak_di_semua_seri():
    df = pd.DataFrame({"x": [1, 2, 3, 1], "y": [1, 2, 3, 9], "grup": ["a", "a", "a", "b"]})
    teks = ak.deskripsi_grafik(px.line(df, x="x", y="y", color="grup"))
    assert "dengan 2 seri" in teks
    assert "Tertinggi 9 (1, b)" in teks
    assert "terendah 1 (1, a)" in teks
    assert 'Seri "a" secara umum naik' in teks
    assert ak.deskripsi_grafik(go.Figure()) == "Grafik belum berisi data."


def test_deskripsi_dua_sumbu_tidak_dicampur():
    fig = go.Figure([go.Scatter(x=[1, 2, 3], y=[10, 20, 30], mode="lines", name="harga"),
                     go.Bar(x=[1, 2], y=[5000, 1], name="volume", yaxis="y2")])
    fig.update_layout(yaxis2={"overlaying": "y", "side": "right"})
    teks = ak.deskripsi_grafik(fig)
    assert "Tertinggi 30 (3)" in teks
    assert "5000" not in teks


def test_deskripsi_jenis_campuran_dan_jaringan():
    fig = go.Figure([go.Bar(x=["a", "b"], y=[1, 2], name="batang"),
                     go.Scatter(x=["a", "b"], y=[2, 1], mode="lines", name="garis"),
                     go.Scatter(x=["a"], y=[3], mode="markers", name="titik")])
    assert ak.deskripsi_grafik(fig).startswith("Grafik batang, garis, dan titik dengan 3 seri.")
    jaringan = go.Figure([go.Scatter(x=[0, 1, None], y=[0, 1, None], mode="lines"),
                          go.Scatter(x=[0, 1], y=[0, 1], mode="markers+text", text=["A", "B"])])
    jaringan.update_xaxes(visible=False)
    jaringan.update_yaxes(visible=False)
    assert ak.deskripsi_grafik(jaringan).endswith("Diagram tanpa sumbu angka (misalnya jaringan) dengan 2 simpul.")


def test_deskripsi_histogram_dan_sankey():
    hist = go.Figure(go.Histogram(x=[1, 2, 2, 3, 10]))
    assert "5 nilai, rentang 1 sampai 10, median 2" in ak.deskripsi_grafik(hist)
    sankey = go.Figure(go.Sankey(node={"label": ["A", "B", "C"]},
                                 link={"source": [0, 0], "target": [1, 2], "value": [5, 3]}))
    assert "Terbesar A ke B (5)" in ak.deskripsi_grafik(sankey)


class WadahPalsu:
    """Pengganti st/kolom Streamlit yang hanya mencatat panggilan."""

    def __init__(self):
        self.panggilan = []

    def plotly_chart(self, fig, **kwargs):
        self.panggilan.append(("plotly_chart", kwargs))
        return "hasil-chart"

    def caption(self, teks):
        self.panggilan.append(("caption", teks))

    def download_button(self, label, data, **kwargs):
        self.panggilan.append(("download_button", kwargs))


def test_tampilkan_grafik_tambah_ringkasan_dan_unduhan():
    wadah = WadahPalsu()
    fig = px.bar(pd.DataFrame({"k": ["a", "b"], "v": [1, 2]}), x="k", y="v", title="Uji")
    hasil = ak.tampilkan_grafik(wadah, "uji", fig, width="stretch")
    assert hasil == "hasil-chart"
    nama = [p[0] for p in wadah.panggilan]
    assert nama == ["plotly_chart", "caption", "download_button"]
    assert wadah.panggilan[0][1]["width"] == "stretch"
    assert wadah.panggilan[0][1]["config"]["toImageButtonOptions"]["filename"] == "uji"
    assert wadah.panggilan[1][1].startswith("♿ Grafik batang")
    unduh = wadah.panggilan[2][1]
    assert unduh["file_name"] == "uji.csv"
    assert unduh["key"] == "unduh_grafik_uji"


def test_tampilkan_grafik_kosong_tanpa_tombol_unduh():
    wadah = WadahPalsu()
    ak.tampilkan_grafik(wadah, "kosong", go.Figure())
    assert [p[0] for p in wadah.panggilan] == ["plotly_chart", "caption"]


def test_tampilkan_grafik_bisa_pakai_deskripsi_dan_data_sendiri():
    wadah = WadahPalsu()
    fig = go.Figure(go.Scatter(x=[0, 1], y=[0, 1], mode="markers"))
    ak.tampilkan_grafik(wadah, "jaringan", fig, deskripsi="Graf berisi 2 simpul.",
                        data=pd.DataFrame({"dari": ["A"], "ke": ["B"]}))
    assert wadah.panggilan[1] == ("caption", "♿ Graf berisi 2 simpul.")
    assert wadah.panggilan[2][1]["file_name"] == "grafik-jaringan.csv"


def test_konfigurasi_grafik_png_pakai_judul():
    fig = px.bar(pd.DataFrame({"k": ["a"], "v": [1]}), x="k", y="v", title="<b>Ekspor</b> Nikel 2024")
    config = ak.konfigurasi_grafik(fig, "nikel")
    assert config["displaylogo"] is False
    assert config["toImageButtonOptions"] == {"format": "png", "filename": "ekspor-nikel-2024", "scale": 2}


def test_konfigurasi_grafik_tanpa_judul_pakai_kunci():
    config = ak.konfigurasi_grafik(go.Figure(), "peta-utama", skala=3)
    assert config["toImageButtonOptions"]["filename"] == "grafik-peta-utama"
    assert config["toImageButtonOptions"]["scale"] == 3


def test_tampilkan_grafik_config_pemanggil_tetap_dipakai():
    wadah = WadahPalsu()
    ak.tampilkan_grafik(wadah, "x", go.Figure(), config={"scrollZoom": True, "displaylogo": True})
    config = wadah.panggilan[0][1]["config"]
    assert config["scrollZoom"] is True and config["displaylogo"] is True
    assert config["toImageButtonOptions"]["filename"] == "grafik-x"
