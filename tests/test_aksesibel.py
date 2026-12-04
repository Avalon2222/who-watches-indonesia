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
