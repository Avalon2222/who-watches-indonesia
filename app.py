"""
app.py - Who Watches Indonesia
================================
Jalankan dengan:   streamlit run app.py

Alur besar file ini (baca dari atas ke bawah):
  1. Import library + konfigurasi halaman
  2. Muat data: TLE live dari CelesTrak (cadangan di data/) + katalog GCAT (src/muat_data.py)
  3. Sidebar: kelompok satelit yang ditampilkan, jendela analisis, learning mode
  4. Hitung posisi sekarang (src/orbit.py) dan lintasan 24 jam di atas wilayah (src/wilayah.py)
  5. Tampilkan: angka ringkasan -> tab live map / who's watching / satelit Indonesia / track / data / cara kerja

Setiap bagian diberi komentar "APA" dan "MENGAPA". Penjelasan istilah ada di docs/BELAJAR.md.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src import (
    aksesibel, cuplikan, dua_periode, ekspor_excel, gabung_berkas, glosarium, halaman_cetak, kamus_data,
    kesegaran, klasemen, klasifikasi, konsentrasi, laporan, muat_data, mulai_cepat, orbit, paket_data,
    panduan, pencarian, penyaring, ringkasan, sebaran, sitasi, tabel_silang, tautan, tren_periode, wilayah,
)
from src.klasifikasi import KELOMPOK, WARNA_KELOMPOK

# ----------------------------------------------------------------------------
# 0. KONFIGURASI HALAMAN
# ----------------------------------------------------------------------------
st.set_page_config(page_title="Who Watches Indonesia", page_icon="🛰️", layout="wide")

WIB = timezone(timedelta(hours=7))
TEMPLATE = "plotly_dark"
DISCLAIMER = (
    "ℹ️ Seluruh data berasal dari **sumber publik**: elemen orbit (TLE) dari CelesTrak dan katalog GCAT "
    "untuk negara, operator, dan misi setiap satelit. Label \"militer\" atau \"pengintai\" mengikuti klasifikasi "
    "GCAT, bukan penilaian sendiri. Proyek ini bersifat edukatif dan portofolio pribadi, bukan dokumen resmi."
)
LANGKAH_MENIT = 1.0


def rapikan(fig: go.Figure, tinggi: int = 420) -> go.Figure:
    """Gaya seragam untuk semua grafik Plotly: latar gelap, grid tipis, legenda di atas."""
    fig.update_layout(
        template=TEMPLATE,
        height=tinggi,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=20, t=95, b=10),
        title=dict(y=0.99, yanchor="top", x=0, xanchor="left", font=dict(size=15)),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0, title=None),
        font=dict(family="system-ui, -apple-system, Segoe UI, sans-serif"),
    )
    fig.update_xaxes(showgrid=False, zeroline=False)
    fig.update_yaxes(gridcolor="#2a3242", zeroline=False)
    return fig


def wib(waktu) -> str:
    """Format waktu ke 'HH:MM WIB' (atau 'dd/mm HH:MM WIB' bila hari berbeda dari sekarang)."""
    if waktu is None or pd.isna(waktu):
        return "-"
    t = pd.Timestamp(waktu)
    t = t.tz_localize("UTC") if t.tzinfo is None else t
    t = t.tz_convert(WIB)
    return t.strftime("%H:%M WIB") if t.date() == datetime.now(WIB).date() else t.strftime("%d/%m %H:%M WIB")


# ----------------------------------------------------------------------------
# 1. MUAT DATA (di-cache 3 jam: TLE diperbarui CelesTrak beberapa kali sehari, lebih sering tidak perlu)
# ----------------------------------------------------------------------------
@st.cache_data(show_spinner="Memuat semua berkas data…")
def muat_tabel_pencarian():
    """Semua berkas tabel di data/ sebagai teks, dimuat sekali untuk kotak 🔍 Cari di semua data."""
    return pencarian.muat_semua()


@st.cache_data(show_spinner="Memuat berkas data berwaktu…")
def muat_tabel_periode():
    """Berkas data yang punya kolom waktu, dimuat sekali untuk 📆 Bandingkan dua periode dan 📈 Tren per periode."""
    return dua_periode.muat_berkas_waktu()

@st.cache_data(show_spinner="Memuat berkas data berkategori…")
def muat_tabel_klasemen():
    """Berkas data yang punya kolom kategori, dimuat sekali untuk 🏆 Klasemen."""
    return klasemen.muat_berkas_kategori()


@st.cache_data(show_spinner="Memuat berkas data untuk disaring…")
def muat_tabel_penyaring():
    """Berkas data yang punya kolom yang bisa disaring, dimuat sekali untuk 🎛️ Saring tabel per kolom."""
    return penyaring.muat_berkas_tabel()

@st.cache_data(show_spinner="Memuat berkas data untuk tabel silang…")
def muat_tabel_silang():
    """Berkas data yang punya minimal dua sumbu kategori, dimuat sekali untuk 🧮 Tabel silang."""
    return tabel_silang.muat_berkas_silang()


@st.cache_data(show_spinner="Memuat berkas data untuk sebaran…")
def muat_tabel_sebaran():
    """Berkas data yang punya kolom angka, dimuat sekali untuk 📐 Sebaran & pencilan."""
    return sebaran.muat_berkas_sebaran()


@st.cache_data(show_spinner="Menyiapkan paket data…")
def muat_paket_data(tanda: tuple) -> tuple[list, bytes]:
    """Daftar isi + ZIP paket data; dihitung ulang hanya kalau ``paket_data.tanda_isi()`` berubah."""
    isi = paket_data.daftar_isi()
    return isi, paket_data.buat_zip(isi)


@st.cache_data(show_spinner="Memuat berkas data…")
def muat_tabel_cetak(tanda: tuple) -> dict[str, pd.DataFrame]:
    """Semua berkas tabel di data/ untuk 🖨️ Halaman cetak dan 🧩 Gabung; ``tanda`` berubah begitu isi foldernya berubah."""
    return ekspor_excel.muat_tabel_semua()


@st.cache_data(show_spinner="Mencari kolom yang cocok…", max_entries=50)
def saran_kunci_gabung(tanda: tuple, utama: str, pelengkap: str) -> list:
    """Pasangan kolom yang isinya cocok di dua berkas, untuk 🧩 Gabung dua berkas."""
    tabel = muat_tabel_cetak(tanda)
    return gabung_berkas.saran_kunci(tabel[utama], tabel[pelengkap])


@st.cache_data(show_spinner="Menggabungkan berkas…", max_entries=10)
def susun_gabungan(tanda: tuple, utama: str, pelengkap: str, kolom_utama: str, kolom_pelengkap: str, cara: str) -> tuple:
    """Hasil gabungan dua berkas beserta CSV-nya, supaya tidak dihitung ulang di setiap klik."""
    tabel = muat_tabel_cetak(tanda)
    hasil = gabung_berkas.gabung(tabel[utama], tabel[pelengkap], kolom_utama, kolom_pelengkap, cara, pelengkap)
    return hasil, gabung_berkas.csv_gabungan(hasil)


@st.cache_data(show_spinner="Menyusun halaman cetak…", max_entries=20)
def susun_halaman_cetak(tanda: tuple, berkas: str, kolom: tuple[str, ...], baris: int, tanggal) -> str:
    """HTML halaman cetak; disimpan supaya ringkasan kolomnya tidak dihitung ulang di setiap klik."""
    return halaman_cetak.buat_html(berkas, muat_tabel_cetak(tanda)[berkas], list(kolom), baris, tanggal)


@st.cache_data(show_spinner="Menyusun buku kerja Excel…")
def muat_ekspor_excel(tanda: tuple) -> tuple[list, bytes]:
    """Daftar isi + buku kerja Excel semua tabel; dihitung ulang hanya kalau ``paket_data.tanda_isi()`` berubah."""
    tabel = ekspor_excel.muat_tabel_semua()
    return ekspor_excel.daftar_isi(tabel), ekspor_excel.buat_excel(tabel)


@st.cache_data(show_spinner="Menyusun kamus data…")
def muat_kamus_data():
    """Ringkasan setiap kolom di semua berkas data, dibuat sekali untuk 📒 Kamus data."""
    return kamus_data.buat_kamus()


@st.cache_data(ttl=3 * 3600, show_spinner="Mengambil TLE dari CelesTrak...")
def muat_tabel_satelit():
    df, tle = muat_data.muat_semua()
    return df, tle.sumber, tle.diambil_pada, tle.pesan


@st.cache_data(ttl=3600, show_spinner="Menghitung lintasan 24 jam untuk ribuan satelit...")
def analisis_lintasan(df_subset: pd.DataFrame, mulai_iso: str, jam: int):
    """
    APA: propagasi semua satelit di df_subset setiap 1 menit selama `jam` jam, lalu hitung kapan
    titik sub-satelitnya berada di dalam poligon Indonesia.
    MENGAPA di-cache: ~1.600 satelit x 1.440 menit = 2,3 juta posisi; cukup sekali per jam.
    """
    mulai = datetime.fromisoformat(mulai_iso)
    waktu = orbit.rentang_waktu(mulai, jam, LANGKAH_MENIT)
    hasil = orbit.propagasi(df_subset, waktu)
    mask = wilayah.di_atas_indonesia(hasil["lat"], hasil["lon"])
    ringkas = orbit.hitung_lintasan(mask, waktu, LANGKAH_MENIT)
    ringkas.index = df_subset.index
    return ringkas, mask, waktu


df_semua, sumber_tle, waktu_tle, pesan_tle = muat_tabel_satelit()
sekarang = datetime.now(timezone.utc).replace(microsecond=0)
mulai_analisis = sekarang.replace(minute=sekarang.minute // 10 * 10, second=0)  # dibulatkan ke 10 menit agar cache terpakai

# ----------------------------------------------------------------------------
# 2. SIDEBAR
# ----------------------------------------------------------------------------
with st.sidebar:
    # APA: nilai awal filter bisa datang dari URL, dibaca sekali per sesi. MENGAPA: tautan yang dibagikan
    # membuka tampilan yang sama, dan URL rusak cukup diabaikan.
    if "params_awal" not in st.session_state:
        st.session_state.params_awal = st.query_params.to_dict()
    params_url = st.session_state.params_awal

    st.title("🛰️ Who Watches Indonesia")
    st.caption("Satelit Indonesia vs satelit asing di atas Nusantara, dihitung dari orbit publik.")

    st.subheader("Map layers")
    tampil_kelompok = [k for k in KELOMPOK if st.checkbox(k, value=(k != "Satelit asing lainnya" and k != "Belum terkatalog"))]
    area = st.radio("Area", ["Hanya di atas Indonesia", "Kawasan sekitar (85-150° BT)"],
                    index=1 if tautan.baca_pilihan(params_url, "area", ["indonesia", "kawasan"], "indonesia") == "kawasan" else 0)

    st.subheader("Analysis window")
    jam_analisis = st.select_slider("Jendela analisis (jam)", options=[6, 12, 24, 48],
                                    value=tautan.baca_pilihan(params_url, "jam", [6, 12, 24, 48], 24))
    sertakan_militer_lain = st.checkbox(
        "Hitung juga satelit militer non-pengintai", value=tautan.baca_saklar(params_url, "militer", False),
        help="Komunikasi dan navigasi militer (GPS, Beidou, WGS, dsb.) ikut dihitung di papan skor.",
    )
    # APA: filter aktif ditulis ke URL. MENGAPA: alamat halaman bisa disalin untuk membagikan tampilan ini;
    # nilai bawaan tidak ditulis supaya tautan tetap pendek.
    nilai_url = {"area": "indonesia" if area.startswith("Hanya") else "kawasan", "jam": jam_analisis,
                 "militer": sertakan_militer_lain}
    bawaan_url = {"area": "indonesia", "jam": 24, "militer": False}
    tautan.terapkan(st.query_params, tautan.buat_params(nilai_url, bawaan_url), list(bawaan_url))
    st.caption("🔗 Filter tersimpan di alamat halaman. Salin URL untuk membagikan tampilan ini.")

    st.caption("Lintasan dihitung setiap 1 menit dari waktu sekarang, dibulatkan ke 10 menit.")

    mode_belajar = st.toggle("🎓 Learning mode", value=False, help="Tampilkan rumus dan potongan kode di setiap bagian.")
    auto_refresh = st.toggle("🔄 Auto-refresh live map (30 s)", value=False)

    st.subheader("Data")
    st.caption(f"TLE: **{sumber_tle}**, {wib(waktu_tle)}  \nKatalog GCAT: dibangun {muat_data.tanggal_katalog()}")
    if pesan_tle:
        st.caption(f"ℹ️ {pesan_tle}")
    if st.button("Refresh TLE", width="stretch"):
        muat_tabel_satelit.clear()
        analisis_lintasan.clear()
        st.rerun()
    st.caption("Data publik. Lihat tab *Data & Sources*.")

# ----------------------------------------------------------------------------
# 3. HITUNG: posisi sekarang + lintasan 24 jam untuk satelit yang relevan
# ----------------------------------------------------------------------------
# APA: himpunan "pemantau" = semua yang bukan "Satelit asing lainnya" (komunikasi, navigasi, dsb.).
# MENGAPA: Starlink dan kawan-kawan berjumlah belasan ribu dan tidak mengamati permukaan Bumi;
# menghitung lintasannya hanya membuang waktu.
df_pemantau = df_semua[df_semua["kelompok"].isin(["Indonesia", "Militer asing", "Pengintai sipil & komersial asing"])]
ringkas, mask_lintasan, waktu_lintasan = analisis_lintasan(df_pemantau, mulai_analisis.isoformat(), jam_analisis)
df_lintasan = df_pemantau.join(ringkas)
df_lintasan["stasioner"] = (df_lintasan["jenis_orbit"] == "GEO") & (df_lintasan["jumlah_lintasan"] >= 1)
df_lewat = df_lintasan[(df_lintasan["jumlah_lintasan"] > 0) & ~df_lintasan["stasioner"]]
df_stasioner = df_lintasan[df_lintasan["stasioner"]]
# APA: papan skor hanya menghitung satelit yang "melihat atau mendengar" (pengintai), kecuali diminta lain.
# MENGAPA: GPS militer yang lewat tidak sedang mengamati siapa pun.
if not sertakan_militer_lain:
    df_lewat = df_lewat[df_lewat["pengintai"] | (df_lewat["kelompok"] == "Indonesia")]

pos_semua = orbit.posisi_saat(df_semua, sekarang)
pos_semua["di_atas_id"] = wilayah.di_atas_indonesia(pos_semua["lat"], pos_semua["lon"])
pos_semua["di_kawasan"] = wilayah.di_kawasan(pos_semua["lat"], pos_semua["lon"])
pos_di_atas = pos_semua[pos_semua["di_atas_id"]]

# ----------------------------------------------------------------------------
# 4. JUDUL + ANGKA RINGKASAN
# ----------------------------------------------------------------------------
st.title("🛰️ Who Watches Indonesia")
st.markdown(
    "**Look up. Someone is already looking down.** Peta live satelit di atas Indonesia: mana yang milik Indonesia, "
    "mana yang milik negara lain, dan negara mana yang satelit militer serta satelit pencitraannya paling sering "
    "melintas di atas wilayah kita."
)

n_asing_pemantau_now = int((pos_di_atas["kelompok"].isin(["Militer asing", "Pengintai sipil & komersial asing"])).sum())
negara_teratas = (
    df_lewat[df_lewat["kelompok"] != "Indonesia"].groupby("negara")["jumlah_lintasan"].sum().sort_values(ascending=False)
)
WARNA_OPERATOR = {"Militer": "#ffb000", "Komersial": "#4dd0e1", "Pemerintah sipil": "#9ecae1", "Akademik & amatir": "#a1d99b", "Tidak diketahui": "#5a6170"}
URUTAN_OPERATOR = list(WARNA_OPERATOR)
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Satelit aktif dipantau", f"{len(df_semua):,}".replace(",", "."), help="Semua objek di grup 'active' CelesTrak")
k2.metric("Di atas Indonesia sekarang", f"{len(pos_di_atas)}", help="Titik sub-satelit berada di dalam poligon Indonesia saat ini")
k3.metric("…yang militer / pengintai asing", f"{n_asing_pemantau_now}")
k4.metric("Satelit Indonesia aktif", f"{int((df_semua['kelompok'] == 'Indonesia').sum())}")
k5.metric(
    f"Paling sering melintas ({jam_analisis} jam)",
    f"{negara_teratas.index[0] if len(negara_teratas) else '-'}",
    help="Negara dengan jumlah lintasan satelit pengintai (pencitraan, radar, SIGINT, peringatan dini) terbanyak di jendela analisis",
)
st.caption(f"Posisi dihitung untuk {wib(sekarang)} ({sekarang:%H:%M} UTC). " + DISCLAIMER)

# APA: tanggal terakhir tiap dataset + umurnya, ringkasannya tampil di sidebar.
# MENGAPA: pembaca langsung tahu seberapa baru data yang dilihat, dan pipeline pembaruan
# yang macet cepat terlihat.
KESEGARAN = [
    kesegaran.ringkas_dataset(f"Orbit TLE ({sumber_tle})", [waktu_tle], "harian", baris=len(df_semua)),
    kesegaran.ringkas_dataset("Katalog GCAT", [muat_data.tanggal_katalog()], "statis", baris=len(df_semua)),
]
st.sidebar.caption(kesegaran.teks_lencana(KESEGARAN[0]))
tampil_tips = st.sidebar.toggle("💡 Tips per tab", value=True,
                                 help="Satu tips singkat di atas setiap tab, berganti setiap hari.")


def tampilkan_tip(label: str) -> None:
    """Satu tips singkat di atas tab, berganti setiap hari (lihat src/panduan.py)."""
    tip = panduan.tip_hari_ini(label) if tampil_tips else None
    if tip:
        st.caption(panduan.teks_tip(tip))


# ----------------------------------------------------------------------------
# 5. TAB
# ----------------------------------------------------------------------------
LABEL_TAB = ["🛰️ Live map", "👁️ Who's watching", "🇮🇩 Satelit Indonesia", "📡 Track a satellite",
             "📋 Data & Sources", "🧭 How it works"]
# APA: tiga langkah pertama untuk pengunjung baru (lihat src/mulai_cepat.py). MENGAPA: aplikasi ini punya
# banyak tab; pengunjung yang baru datang langsung tahu harus mulai dari mana.
with st.expander(mulai_cepat.JUDUL, expanded=False):
    st.markdown(mulai_cepat.teks_mulai(LABEL_TAB))
tab_peta, tab_siapa, tab_indo, tab_track, tab_data, tab_cara = st.tabs(LABEL_TAB)


# ---------------------------------------------------------------- 5a. LIVE MAP
def gambar_peta(df_titik: pd.DataFrame, judul: str, jejak_df: pd.DataFrame | None = None, tinggi: int = 560,
                zoom: float | None = None) -> go.Figure:
    """Peta gelap dengan titik satelit (warna = kelompok) dan garis poligon Indonesia."""
    fig = px.scatter_map(
        df_titik,
        lat="lat", lon="lon",
        color="kelompok",
        color_discrete_map=WARNA_KELOMPOK,
        category_orders={"kelompok": KELOMPOK},
        hover_name="nama",
        hover_data={
            "lat": ":.2f", "lon": ":.2f", "kelompok": False,
            "negara": True, "operator": True, "misi": True, "alt_km": ":,.0f", "jenis_orbit": True,
        },
        labels={"negara": "Negara", "operator": "Operator", "misi": "Misi", "alt_km": "Ketinggian (km)", "jenis_orbit": "Orbit"},
        zoom=zoom if zoom is not None else (3.6 if area.startswith("Hanya") else 3.0),
        center={"lat": -2.5, "lon": 118.0},
        map_style="carto-darkmatter",
    )
    fig.update_traces(marker=dict(size=10, opacity=0.9))
    lon_p, lat_p = wilayah.poligon_lon_lat()
    fig.add_trace(go.Scattermap(lon=lon_p, lat=lat_p, mode="lines", line=dict(color="#e8e8e8", width=1.2), opacity=0.7,
                                name="Batas wilayah (sketsa)", hoverinfo="skip"))
    if jejak_df is not None and len(jejak_df):
        fig.add_trace(go.Scattermap(lon=jejak_df["lon"], lat=jejak_df["lat"], mode="lines",
                                    line=dict(color="#ff3b3b", width=2.5), name="Jejak darat", hoverinfo="skip"))
    fig.update_layout(height=tinggi, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      legend=dict(orientation="h", y=0.01, x=0.01, title=None, bgcolor="rgba(11,15,23,0.75)"))
    return fig


with tab_peta:
    tampilkan_tip(LABEL_TAB[0])
    @st.fragment(run_every="30s" if auto_refresh else None)
    def bagian_live_map():
        waktu_kini = datetime.now(timezone.utc).replace(microsecond=0)
        pos = orbit.posisi_saat(df_semua[df_semua["kelompok"].isin(tampil_kelompok)], waktu_kini)
        pos["di_atas_id"] = wilayah.di_atas_indonesia(pos["lat"], pos["lon"])
        pos["di_kawasan"] = wilayah.di_kawasan(pos["lat"], pos["lon"])
        df_titik = pos[pos["di_atas_id"]] if area.startswith("Hanya") else pos[pos["di_kawasan"]]

        c1, c2 = st.columns([3, 1])
        c1.subheader("Siapa yang sedang di atas kita?")
        c2.caption(f"🕒 {wib(waktu_kini)} · {len(df_titik)} satelit tampil")
        aksesibel.tampilkan_grafik(st, "g1", gambar_peta(df_titik, "live"), width="stretch", key="peta_live")

        if len(df_titik) == 0:
            st.info("Tidak ada satelit dari kelompok yang dipilih di area ini saat ini. Coba aktifkan kelompok lain di sidebar.")
            return

        kiri, kanan = st.columns([1, 1])
        hitung_negara = (
            df_titik.groupby(["negara", "kelompok"]).size().reset_index(name="jumlah")
            .sort_values("jumlah", ascending=False)
        )
        urutan = hitung_negara.groupby("negara")["jumlah"].sum().sort_values(ascending=False).head(12).index.tolist()
        fig = px.bar(
            hitung_negara[hitung_negara["negara"].isin(urutan)], x="jumlah", y="negara", color="kelompok", orientation="h",
            color_discrete_map=WARNA_KELOMPOK, category_orders={"negara": urutan, "kelompok": KELOMPOK},
            title="Per negara, saat ini", labels={"jumlah": "Jumlah satelit", "negara": ""},
        )
        aksesibel.tampilkan_grafik(kiri, "g2", rapikan(fig, 380), width="stretch", key="bar_negara_live")

        tabel = df_titik.sort_values(["kelompok", "negara", "nama"])[
            ["bendera", "nama", "negara", "operator", "misi", "jenis_orbit", "alt_km", "lat", "lon"]
        ].rename(columns={"bendera": "", "nama": "Satelit", "negara": "Negara", "operator": "Operator", "misi": "Misi",
                          "jenis_orbit": "Orbit", "alt_km": "Tinggi (km)", "lat": "Lat", "lon": "Lon"})
        kanan.markdown("**Daftar satelit yang tampil**")
        kanan.dataframe(tabel, hide_index=True, height=340,
                        column_config={"Tinggi (km)": st.column_config.NumberColumn(format="%.0f"),
                                       "Lat": st.column_config.NumberColumn(format="%.2f"),
                                       "Lon": st.column_config.NumberColumn(format="%.2f")})

    bagian_live_map()

    st.info(
        "💡 **Cara membaca peta.** Titik adalah *titik sub-satelit*: lokasi tepat di bawah satelit. Satelit orbit rendah "
        "(LEO) bergerak ±7,5 km/detik sehingga titiknya berpindah setiap kali halaman dimuat ulang; satelit GEO diam "
        "di atas khatulistiwa pada bujur tetap, itulah sebabnya satelit komunikasi Indonesia berjajar di garis khatulistiwa. "
        "Satelit pencitraan sebenarnya bisa memotret hingga ratusan km di samping jalurnya, jadi \"di atas Indonesia\" "
        "di sini adalah definisi yang ketat."
    )
    if mode_belajar:
        with st.expander("🎓 Dari TLE ke titik di peta"):
            st.markdown(
                """
Setiap satelit diwakili dua baris teks bernama **TLE** (Two-Line Element set), misalnya:

```
TELKOM 3S
1 41944U 17007A   26306.52345678  .00000123  00000+0  00000+0 0  9991
2 41944   0.0211 265.1234 0002345 123.4567 236.5432  1.00271234 35567
```

Baris 2 menyimpan bentuk orbit: inklinasi (`0.0211°`, hampir sejajar khatulistiwa), eksentrisitas, dan
*mean motion* (`1.0027` putaran per hari = geostasioner). Model **SGP4** mengubah angka-angka itu menjadi
posisi x, y, z pada waktu mana pun. Posisinya dinyatakan dalam kerangka yang tidak ikut berputar dengan Bumi,
sehingga perlu diputar sebesar sudut **GMST** (sudut rotasi Bumi saat itu) sebelum diubah ke lintang dan bujur.

```python
e, r, v = SatrecArray(satrecs).sgp4(jd, fr)       # (n_satelit, n_waktu, 3) km, kerangka TEME
lat, lon, alt = orbit.teme_ke_geodetik(r, jd+fr)  # putar dengan GMST, lalu WGS84
di_atas = wilayah.di_atas_indonesia(lat, lon)     # ray casting ke poligon
```
Kode lengkapnya ada di `src/orbit.py` dan `src/wilayah.py`, keduanya diuji di `tests/`.
"""
            )

# ---------------------------------------------------------------- 5b. WHO'S WATCHING
with tab_siapa:
    tampilkan_tip(LABEL_TAB[1])
    st.subheader(f"Negara mana yang paling sering melintas di atas Indonesia? ({jam_analisis} jam ke depan)")
    st.caption(
        "Yang dihitung: satelit **pengintai** (pencitraan optik, radar, intai sinyal, peringatan dini), militer maupun sipil/komersial"
        + (", ditambah satelit militer lain (komunikasi, navigasi)" if sertakan_militer_lain else "")
        + ". Satu lintasan = satu kali titik sub-satelit masuk poligon Indonesia. Satelit GEO yang diam di atas wilayah dihitung terpisah."
    )
    if len(df_lewat) == 0:
        st.warning("Tidak ada lintasan yang terhitung. Coba perlebar jendela analisis.")
    else:
        asing = df_lewat[df_lewat["kelompok"] != "Indonesia"]
        temuan = ringkasan.temuan_cepat(df_lewat, jam_analisis)
        if temuan:
            st.markdown("**Temuan cepat:**\n" + "\n".join(f"- {k}" for k in temuan))
        per_negara = asing.groupby(["negara", "operator"])["jumlah_lintasan"].sum().reset_index()
        urutan = per_negara.groupby("negara")["jumlah_lintasan"].sum().sort_values(ascending=False).head(15).index.tolist()
        fig = px.bar(
            per_negara[per_negara["negara"].isin(urutan)], x="jumlah_lintasan", y="negara", color="operator", orientation="h",
            color_discrete_map=WARNA_OPERATOR, category_orders={"negara": urutan, "operator": URUTAN_OPERATOR},
            title=f"Jumlah lintasan di atas Indonesia, {jam_analisis} jam", labels={"jumlah_lintasan": "Lintasan", "negara": ""},
            text="jumlah_lintasan",
        )
        fig.update_traces(textposition="inside")
        c1, c2 = st.columns([3, 2])
        aksesibel.tampilkan_grafik(c1, "g3", rapikan(fig, 480), width="stretch")

        per_misi = asing.groupby(["misi", "operator"])["jumlah_lintasan"].sum().reset_index()
        fig2 = px.bar(
            per_misi, x="jumlah_lintasan", y="misi", color="operator", orientation="h",
            title="Per jenis misi dan operator", color_discrete_map=WARNA_OPERATOR, category_orders={"operator": URUTAN_OPERATOR},
            labels={"jumlah_lintasan": "Lintasan", "misi": "", "operator": "Operator"},
        )
        aksesibel.tampilkan_grafik(c2, "g4", rapikan(fig2, 480), width="stretch")

        # Jumlah satelit unik vs lintasan: supaya adil, tampilkan keduanya
        ringkas_negara = (
            asing.groupby("negara")
            .agg(satelit=("norad", "nunique"), lintasan=("jumlah_lintasan", "sum"), menit=("menit_di_atas", "sum"),
                 militer=("operator", lambda s: int((s == "Militer").sum())))
            .sort_values("lintasan", ascending=False)
        )
        ringkas_negara["menit_per_jam"] = ringkas_negara["menit"] / jam_analisis
        st.markdown("**Papan skor**")
        st.dataframe(
            ringkas_negara.reset_index()[["negara", "satelit", "militer", "lintasan", "menit", "menit_per_jam"]].rename(columns={
                "negara": "Negara", "satelit": "Satelit yang melintas", "militer": "…di antaranya militer",
                "lintasan": "Lintasan", "menit": "Total menit-satelit di atas wilayah", "menit_per_jam": "Menit-satelit per jam",
            }),
            hide_index=True, width="stretch",
            column_config={"Menit-satelit per jam": st.column_config.NumberColumn(format="%.1f", help="Rata-rata jumlah menit satelit negara itu berada di atas wilayah, per jam"),
                           "Total menit-satelit di atas wilayah": st.column_config.NumberColumn(format="%.0f")},
        )

        st.markdown("**Bandingkan dua negara**")
        n1, n2 = st.columns(2)
        negara_a = n1.selectbox("Negara pertama", urutan, index=0, key="banding_a")
        negara_b = n2.selectbox("Negara kedua", urutan, index=min(1, len(urutan) - 1), key="banding_b")
        st.dataframe(ringkasan.bandingkan_negara(asing, negara_a, negara_b, jam_analisis), hide_index=True, width="stretch")

        # Jam sibuk: kapan lintasan dimulai (WIB), untuk 8 negara teratas
        st.markdown("**Jam berapa mereka lewat?** (jam mulai lintasan, WIB)")
        idx_asing = df_pemantau.index.get_indexer(asing.index)
        m = mask_lintasan[idx_asing]
        tepi = m & ~np.concatenate([np.zeros((m.shape[0], 1), bool), m[:, :-1]], axis=1)
        jam_wib = ((waktu_lintasan.hour + 7) % 24).to_numpy()
        baris_heat = []
        for negara in urutan[:8]:
            sel = (asing["negara"] == negara).to_numpy()
            hit = tepi[sel].sum(axis=0)
            per_jam = np.bincount(jam_wib, weights=hit, minlength=24)
            baris_heat.append(per_jam)
        heat = np.array(baris_heat)
        fig3 = go.Figure(go.Heatmap(z=heat, x=[f"{h:02d}" for h in range(24)], y=urutan[:8], colorscale="YlOrRd",
                                    hovertemplate="%{y} · %{x}:00 WIB · %{z} lintasan<extra></extra>"))
        fig3.update_layout(title="Lintasan per jam (WIB)", xaxis_title="Jam mulai lintasan", yaxis_autorange="reversed")
        aksesibel.tampilkan_grafik(st, "g5", rapikan(fig3, 360), width="stretch")

        st.info(
            "💡 **Pola yang terlihat.** Satelit pencitraan hampir selalu memakai orbit *sun-synchronous*: mereka melintasi "
            "setiap tempat pada jam matahari yang sama (umumnya pukul 10-11 pagi dan 22-23 malam waktu setempat) supaya "
            "pencahayaan fotonya konsisten. Itulah sebabnya kolom pagi dan malam pada heatmap lebih gelap. Satelit intai "
            "sinyal tidak butuh cahaya, jadi lintasannya lebih merata."
        )

        if len(df_stasioner):
            st.markdown("**Diam permanen di atas wilayah (GEO)**")
            st.caption("Satelit geostasioner yang titik sub-satelitnya berada di dalam poligon Indonesia. Mereka tidak \"melintas\", mereka menetap.")
            st.dataframe(
                df_stasioner.sort_values(["kelompok", "negara"])[["bendera", "nama", "negara", "operator", "misi", "program"]]
                .rename(columns={"bendera": "", "nama": "Satelit", "negara": "Negara", "operator": "Operator", "misi": "Misi", "program": "Program"}),
                hide_index=True, width="stretch",
            )

        st.markdown("**Rincian per satelit**")
        pilih_negara = st.multiselect("Filter negara", urutan, default=urutan[:5], key="filter_negara_rinci")
        rinci = asing[asing["negara"].isin(pilih_negara)].sort_values("jumlah_lintasan", ascending=False)
        st.dataframe(
            rinci.assign(berikutnya=rinci["lintasan_pertama"].map(wib))[
                ["bendera", "nama", "negara", "operator", "misi", "program", "jumlah_lintasan", "menit_di_atas", "berikutnya"]
            ].rename(columns={"bendera": "", "nama": "Satelit", "negara": "Negara", "operator": "Operator", "misi": "Misi",
                              "program": "Program", "jumlah_lintasan": "Lintasan", "menit_di_atas": "Menit", "berikutnya": "Lintasan berikutnya"}),
            hide_index=True, width="stretch", height=420,
        )

    if mode_belajar:
        with st.expander("🎓 Bagaimana lintasan dihitung"):
            st.markdown(
                """
1. Ambil semua satelit berkelompok *Indonesia*, *Militer asing*, dan *Pengintai sipil & komersial asing* (sekitar 1.600).
2. Buat deret waktu setiap 1 menit sepanjang jendela analisis: 24 jam = 1.440 titik waktu.
3. Propagasi semuanya sekaligus dengan `SatrecArray.sgp4` → matriks posisi berukuran (1.600 × 1.440 × 3).
4. Uji setiap posisi terhadap poligon Indonesia → matriks boolean `mask` (1.600 × 1.440).
5. Hitung *tepi naik* (False → True) per baris: itu jumlah lintasan. Jumlah True × 1 menit = total menit di atas wilayah.

```python
sebelumnya = np.concatenate([np.zeros((n, 1), bool), mask[:, :-1]], axis=1)
jumlah_lintasan = (mask & ~sebelumnya).sum(axis=1)
```
Dengan langkah 1 menit, lintasan LEO yang hanya menyentuh ujung poligon kurang dari 1 menit bisa terlewat.
Itu kompromi yang disengaja supaya seluruh perhitungan selesai dalam 2-3 detik.
"""
            )

# ---------------------------------------------------------------- 5c. SATELIT INDONESIA
with tab_indo:
    tampilkan_tip(LABEL_TAB[2])
    st.subheader("Satelit Indonesia yang masih aktif")
    df_id = df_semua[df_semua["kelompok"] == "Indonesia"].merge(
        muat_data.muat_catatan_indonesia(), on="norad", how="left", suffixes=("", "_catatan")
    )
    pos_id = pos_semua[pos_semua["kelompok"] == "Indonesia"][["norad", "lat", "lon", "alt_km"]]
    df_id = df_id.merge(pos_id, on="norad", how="left")

    c1, c2, c3 = st.columns(3)
    c1.metric("Satelit aktif (ada TLE)", len(df_id))
    c2.metric("Komunikasi (GEO)", int((df_id["misi"] == "Komunikasi").sum()))
    c3.metric("Observasi Bumi (LEO)", int(df_id["pengintai"].sum()))

    aksesibel.tampilkan_grafik(st, "g6", gambar_peta(df_id.assign(kelompok="Indonesia").dropna(subset=["lat"]), "indonesia", tinggi=380, zoom=3.0),
                    width="stretch", key="peta_indonesia")
    st.caption("Tujuh satelit komunikasi berjajar di khatulistiwa (GEO, ±35.800 km); dua satelit LAPAN melesat di orbit rendah dan hanya sesekali berada di atas Indonesia.")

    tabel_id = df_id[["bendera", "nama_catatan", "operator_catatan", "fungsi", "orbit", "diluncurkan", "catatan", "sumber", "url_sumber"]].rename(columns={
        "bendera": "", "nama_catatan": "Satelit", "operator_catatan": "Operator", "fungsi": "Fungsi", "orbit": "Orbit",
        "diluncurkan": "Diluncurkan", "catatan": "Catatan", "sumber": "Sumber", "url_sumber": "URL",
    })
    tabel_id["Satelit"] = tabel_id["Satelit"].fillna(df_id["nama"])
    st.dataframe(tabel_id, hide_index=True, width="stretch", column_config={"URL": st.column_config.LinkColumn()})

    st.markdown("**Indonesia dibandingkan tetangga** (satelit aktif dengan TLE publik, per kelompok)")
    tetangga = ["ID", "MY", "SG", "T", "VN", "PH", "AU", "IN", "KR", "J", "CN"]
    df_tetangga = df_semua[df_semua["negara_kode"].isin(tetangga)].copy()
    df_tetangga["kelompok_banding"] = np.select(
        [df_tetangga["operator"] == "Militer", df_tetangga["pengintai"]],
        ["Militer", "Pengintai sipil & komersial"], "Lainnya (komunikasi, navigasi, dsb.)",
    )
    banding = df_tetangga.groupby(["negara", "kelompok_banding"]).size().reset_index(name="jumlah")
    urutan_b = banding.groupby("negara")["jumlah"].sum().sort_values(ascending=False).index.tolist()
    fig = px.bar(
        banding, x="jumlah", y="negara", color="kelompok_banding", orientation="h", log_x=True, barmode="group",
        category_orders={"negara": urutan_b, "kelompok_banding": ["Militer", "Pengintai sipil & komersial", "Lainnya (komunikasi, navigasi, dsb.)"]},
        color_discrete_map={"Militer": "#ffb000", "Pengintai sipil & komersial": "#4dd0e1", "Lainnya (komunikasi, navigasi, dsb.)": "#55607a"},
        title="Jumlah satelit aktif per negara (skala log)", labels={"jumlah": "Satelit aktif", "negara": "", "kelompok_banding": ""},
        text="jumlah",
    )
    fig.update_traces(textposition="outside")
    aksesibel.tampilkan_grafik(st, "g7", rapikan(fig, 560), width="stretch")
    st.info(
        "💡 **Yang menonjol.** Semua satelit Indonesia yang aktif adalah satelit komunikasi komersial di GEO, ditambah dua satelit "
        "observasi LAPAN. Menurut katalog GCAT tidak ada satu pun satelit Indonesia yang dioperasikan militer, sementara "
        "China, Amerika Serikat, dan Rusia masing-masing mengoperasikan ratusan. Pengamatan dari orbit di atas Indonesia hampir "
        "seluruhnya dilakukan oleh satelit negara lain, sipil maupun militer."
    )
    if mode_belajar:
        with st.expander("🎓 Mengapa satelit GEO terlihat diam"):
            st.markdown(
                """
Periode orbit mengikuti hukum Kepler ketiga: makin tinggi orbit, makin lambat putarannya. Pada ketinggian
**35.786 km** satu putaran persis 23 jam 56 menit, sama dengan rotasi Bumi, sehingga satelit tampak diam di
satu bujur. Dari TLE, ciri GEO adalah *mean motion* ≈ 1,0027 putaran/hari dan inklinasi mendekati 0°.

```python
def jenis_orbit(mean_motion, inklinasi_deg):
    if 0.9 <= mean_motion <= 1.1:
        return "GEO" if inklinasi_deg < 10 else "GSO miring"
    ...
```
Satelit LEO LAPAN-A3 di 500 km menempuh satu putaran dalam ±95 menit (≈15 putaran per hari).
"""
            )

# ---------------------------------------------------------------- 5d. TRACK A SATELLITE
with tab_track:
    tampilkan_tip(LABEL_TAB[3])
    st.subheader("Lacak satu satelit")
    kandidat = df_pemantau.sort_values(["kelompok", "negara", "nama"])
    label = kandidat["bendera"] + " " + kandidat["nama"] + " · " + kandidat["negara"] + " · " + kandidat["misi"]
    default_idx = int(np.argmax((kandidat["nama"] == "LAPAN-A3").to_numpy())) if (kandidat["nama"] == "LAPAN-A3").any() else 0
    pilihan = st.selectbox("Pilih satelit (ketik untuk mencari)", options=list(range(len(kandidat))), index=default_idx,
                           format_func=lambda i: label.iloc[i])
    sat = kandidat.iloc[pilihan]
    menit_jejak = st.slider("Panjang jejak darat ke depan (menit)", 30, 360, 100, step=10)

    jejak_df = orbit.potong_di_garis_tanggal(orbit.jejak(sat["line1"], sat["line2"], sekarang, menit_jejak, 30))
    pos_sat = pos_semua[pos_semua["norad"] == sat["norad"]]
    titik = pos_sat.assign(kelompok=sat["kelompok"]) if len(pos_sat) else pd.DataFrame(columns=pos_semua.columns)
    c1, c2 = st.columns([3, 1])
    with c1:
        aksesibel.tampilkan_grafik(st, "g8", gambar_peta(titik, "track", jejak_df=jejak_df, tinggi=480, zoom=1.3), width="stretch", key="peta_track")
    with c2:
        st.markdown(f"### {sat['bendera']} {sat['nama']}")
        st.markdown(
            f"**Negara:** {sat['negara']}  \n**Operator:** {sat['operator']} ({sat['pemilik']})  \n**Misi:** {sat['misi']}  \n"
            f"**Program:** {sat['program']}  \n**Diluncurkan:** {sat['tanggal_luncur']}  \n**NORAD:** {sat['norad']}  \n"
            f"**Orbit:** {sat['jenis_orbit']}, inklinasi {sat['inklinasi_deg']:.1f}°, periode {sat['periode_menit']:.0f} menit, "
            f"tinggi rata-rata ±{orbit.tinggi_orbit_km(sat['mean_motion']):,.0f} km, "
            f"melaju ±{orbit.kecepatan_orbit_kms(sat['mean_motion']) * 3600:,.0f} km/jam  \n"
            f"**Epoch TLE:** {wib(sat['epoch'])}"
        )
        if len(pos_sat):
            st.markdown(f"**Sekarang:** lat {pos_sat['lat'].iloc[0]:.2f}, lon {pos_sat['lon'].iloc[0]:.2f}, tinggi {pos_sat['alt_km'].iloc[0]:,.0f} km")

    idx_sat = df_pemantau.index.get_loc(sat.name)
    jadwal = orbit.daftar_lintasan(mask_lintasan[idx_sat], waktu_lintasan, LANGKAH_MENIT)
    berikut = orbit.lintasan_berikutnya(jadwal, sekarang)
    if berikut and berikut["sedang"]:
        st.success(f"🔴 {sat['nama']} sedang melintas di atas Indonesia sampai {wib(berikut['selesai'])}.")
    elif berikut:
        jam_lagi, menit_lagi = divmod(int(round(berikut["menit_lagi"])), 60)
        st.info(f"⏱️ Lintasan berikutnya dalam **{jam_lagi} jam {menit_lagi} menit** ({wib(berikut['mulai'])}, "
                f"±{berikut['durasi_menit']:.0f} menit).")
    st.markdown(f"**Jadwal lintasan di atas Indonesia, {jam_analisis} jam ke depan** ({len(jadwal)} lintasan)")
    if len(jadwal):
        st.dataframe(
            jadwal.assign(Mulai=jadwal["mulai"].map(wib), Selesai=jadwal["selesai"].map(wib))[["Mulai", "Selesai", "durasi_menit"]]
            .rename(columns={"durasi_menit": "Durasi (menit)"}),
            hide_index=True, width="stretch",
        )
    else:
        st.caption("Tidak melintasi poligon Indonesia dalam jendela ini.")
    if mode_belajar:
        with st.expander("🎓 Mengapa jejak darat berbentuk gelombang"):
            st.markdown(
                """
Orbit satelit adalah lingkaran miring di ruang angkasa, tetapi Bumi berputar di bawahnya. Proyeksi lingkaran
miring ke peta datar menghasilkan kurva sinus dengan amplitudo = inklinasi (satelit berinklinasi 97° mencapai
lintang ±83°). Karena Bumi berputar ke timur sebesar ±22,5° setiap 90 menit, setiap putaran berikutnya
bergeser ke barat. Inilah alasan satelit LEO hanya "mampir" di atas Indonesia beberapa kali sehari.
"""
            )

# ---------------------------------------------------------------- 5e. DATA & SOURCES
with tab_data:
    tampilkan_tip(LABEL_TAB[4])
    st.subheader("Data & sumber")
    st.markdown(
        f"""
| Data | Sumber | Diperbarui | Lisensi |
|---|---|---|---|
| Elemen orbit (TLE) {f"{len(df_semua):,}".replace(",", ".")} satelit aktif | [CelesTrak](https://celestrak.org/NORAD/elements/) grup *active* | {sumber_tle}, {wib(waktu_tle)}; snapshot harian di `data/tle_cadangan.txt` | bebas dipakai dengan atribusi |
| Negara, operator, misi per satelit | [GCAT](https://planet4589.org/space/gcat/) (Jonathan McDowell), tabel *satcat* + *psatcat* | katalog dibangun {muat_data.tanggal_katalog()} (`scripts/bangun_katalog.py`) | CC BY 4.0 |
| Catatan satelit Indonesia | Wikipedia, per baris ada tautan | `data/satelit_indonesia.csv` | CC BY-SA |
| Batas wilayah | sketsa poligon sendiri di `src/wilayah.py` | - | - |
"""
    )
    st.markdown("**Arti kelompok**")
    st.markdown(
        """
| Kelompok | Definisi (dari kode GCAT) |
|---|---|
| 🇮🇩 Indonesia | Negara pemilik = Indonesia, apa pun misinya |
| Militer asing | Kelas operator **D** (defense) menurut GCAT, apa pun misinya: pencitraan, SIGINT, komunikasi militer, navigasi militer |
| Pengintai sipil & komersial asing | Kelas A/B/C dengan misi IMG (pencitraan optik), IMG-R (radar), SIG (intai sinyal), atau EW (peringatan dini) |
| Satelit asing lainnya | Sisanya: komunikasi (termasuk Starlink, OneWeb), navigasi, cuaca, sains, uji teknologi |
| Belum terkatalog | Ada di TLE CelesTrak tetapi belum ada di katalog GCAT (biasanya baru diluncurkan); sebagian ditebak dari pola nama |
"""
    )
    st.markdown("**Keterbatasan yang perlu diketahui**")
    st.markdown(
        """
- **"Di atas Indonesia" = titik sub-satelit di dalam poligon sketsa.** Satelit pencitraan bisa melihat ratusan km ke samping,
  jadi jumlah lintasan di sini adalah batas bawah dari "berapa kali Indonesia bisa dipotret".
- **Poligon adalah perkiraan** (simpangan 50-100 km), Timor-Leste ikut terlingkupi, dan bukan batas resmi.
- **TLE punya umur.** Akurasi posisi SGP4 menurun beberapa km per hari setelah epoch; TLE diperbarui CelesTrak harian.
- **Satelit militer yang paling rahasia tidak punya TLE publik** (misalnya sebagian satelit NRO Amerika). Yang terlihat di sini
  hanya yang dilacak dan dipublikasikan.
- **Klasifikasi mengikuti GCAT.** Satelit dual-use (misalnya Gaofen, KOMPSAT) bisa masuk kelas sipil meskipun citranya dipakai militer.
- Melintas di atas suatu negara **bukan pelanggaran**: ruang angkasa tidak tunduk pada kedaulatan wilayah (Outer Space Treaty 1967).
"""
    )
    st.markdown("**Satelit aktif per jenis orbit**")
    st.dataframe(
        ringkasan.sebaran_orbit(df_semua).rename(columns={
            "jenis_orbit": "Orbit", "satelit": "Satelit", "persen": "Persen",
            "periode_median": "Periode median (menit)", "inklinasi_median": "Inklinasi median (°)",
        }),
        hide_index=True, width="stretch",
        column_config={"Persen": st.column_config.ProgressColumn(format="%.1f%%", min_value=0, max_value=100)},
    )
    st.markdown("**Unduh data yang sedang dipakai**")
    kolom_unduh = ["norad", "nama", "negara", "operator", "misi", "kelompok", "program", "tanggal_luncur", "jenis_orbit", "inklinasi_deg", "periode_menit", "epoch"]
    c1, c2 = st.columns(2)
    c1.download_button("⬇️ Semua satelit aktif + klasifikasi (CSV)", df_semua[kolom_unduh].to_csv(index=False).encode(),
                       "satelit_aktif_klasifikasi.csv", "text/csv", width="stretch")
    c2.download_button(f"⬇️ Hasil lintasan {jam_analisis} jam (CSV)",
                       df_lintasan[kolom_unduh + ["jumlah_lintasan", "menit_di_atas", "lintasan_pertama"]].to_csv(index=False).encode(),
                       "lintasan_di_atas_indonesia.csv", "text/csv", width="stretch")
    st.download_button("📝 Unduh laporan Markdown", laporan.laporan_markdown(df_lewat, jam_analisis).encode("utf-8"),
                       f"laporan_lintasan_{jam_analisis}jam.md", "text/markdown",
                       help="Angka utama, negara dan kelompok teratas, serta satelit paling sering melintas dalam format Markdown.")
    with st.expander("📣 Teks ringkas untuk dibagikan"):
        st.caption("Satu paragraf (maks. 280 karakter) yang merangkum lintasan sesuai filter. Salin dari kotak di bawah.")
        st.code(laporan.teks_bagikan(df_lewat, jam_analisis), language=None)
    with st.expander("🩺 Cek kualitas katalog satelit aktif"):
        st.caption("Pemeriksaan otomatis: NORAD ganda, nama kosong, inklinasi atau periode tidak wajar, TLE yang sudah tua, "
                   "satelit yang belum terkatalog. Baris berstatus *perhatian* perlu dicek sebelum angka dikutip.")
        st.dataframe(laporan.cek_kualitas(df_semua), width="stretch", hide_index=True)
    st.markdown("**Tabel lengkap satelit aktif**")
    st.dataframe(df_semua[kolom_unduh].sort_values(["kelompok", "negara", "nama"]), hide_index=True, height=400, width="stretch")

# ---------------------------------------------------------------- 5f. HOW IT WORKS
with tab_cara:
    tampilkan_tip(LABEL_TAB[5])
    # APA: cakupan dan umur setiap dataset. MENGAPA: rincian dari lencana 🕒 di sidebar.
    with st.expander("📅 Cakupan & kesegaran data"):
        st.caption("Tanggal terakhir tiap dataset dibanding hari ini. Status mengikuti jadwal pembaruan sumbernya: "
                   "🟢 sesuai jadwal, 🟡 mulai terlambat, 🔴 jauh lewat jadwal, ⚪ arsip yang memang tidak diperbarui.")
        st.dataframe(kesegaran.tabel_kesegaran(KESEGARAN), hide_index=True, width="stretch")
    # APA: kamus data per berkas dan kolom. MENGAPA: jenis, isi kosong, dan rentang tiap kolom kelihatan tanpa membuka
    # berkasnya; dokumen Markdown-nya bisa diunduh.
    with st.expander(kamus_data.JUDUL):
        st.caption(kamus_data.PENGANTAR)
        kamus = muat_kamus_data()
        if not kamus:
            st.info(kamus_data.TANPA_DATA)
        else:
            st.caption(kamus_data.teks_ringkasan(kamus))
            st.dataframe(pd.DataFrame(kamus_data.tabel_berkas(kamus)), hide_index=True, width="stretch")
            pilihan_kamus = st.selectbox("Berkas", [b.nama for b in kamus], key="kamus_berkas")
            berkas_kamus = next(b for b in kamus if b.nama == pilihan_kamus)
            st.dataframe(pd.DataFrame(kamus_data.tabel_kolom(berkas_kamus)), hide_index=True, width="stretch")
            st.download_button("⬇️ Unduh kamus data (.md)", kamus_data.teks_markdown(kamus),
                               kamus_data.NAMA_BERKAS, "text/markdown", key="unduh_kamus")
    # APA: sebaran satu kolom angka dan baris yang menyimpang. MENGAPA: satu nilai ekstrem cukup untuk menggeser rata-rata
    # dan skala grafik; median, kuartil, dan daftar pencilan menunjukkan baris mana yang perlu dicek lebih dulu.
    with st.expander(sebaran.JUDUL):
        st.caption(sebaran.PENGANTAR)
        sb_tabel = muat_tabel_sebaran()
        if not sb_tabel:
            st.info(sebaran.TANPA_DATA)
        else:
            sb_nama = list(sb_tabel)
            sb_berkas = st.selectbox(
                "Berkas data", sb_nama, key="sebaran_berkas",
                index=sb_nama.index(sebaran.BERKAS_CONTOH) if sebaran.BERKAS_CONTOH in sb_nama else 0,
            )
            sb_df = sb_tabel[sb_berkas]
            sb_opsi = sebaran.kolom_angka(sb_df)
            sb_awal = sebaran.kolom_bawaan(sb_df)
            sb_kiri, sb_kanan = st.columns(2)
            sb_kolom = sb_kiri.selectbox("Kolom angka", sb_opsi, key="sebaran_kolom",
                                         index=sb_opsi.index(sb_awal) if sb_awal in sb_opsi else 0)
            sb_pengali = sb_kanan.radio("Batas pencilan", sebaran.PILIHAN_PENGALI, horizontal=True,
                                        key="sebaran_pengali", format_func=sebaran.format_pengali)
            sb_hasil = sebaran.ringkas(sb_df, sb_kolom, sb_pengali)
            st.caption(sebaran.teks_ringkasan(sb_hasil))
            aksesibel.tampilkan_grafik(st, "sebaran", sebaran.grafik(sb_df, sb_hasil, template=TEMPLATE),
                                       width="stretch", key="grafik_sebaran")
            st.dataframe(pd.DataFrame(sebaran.tabel_statistik(sb_hasil)), hide_index=True, width="stretch")
            sb_luar = sebaran.pencilan(sb_df, sb_hasil)
            if sb_luar.empty:
                st.info(sebaran.TANPA_PENCILAN)
            else:
                st.dataframe(sb_luar, hide_index=True, width="stretch")
                st.download_button("⬇️ Unduh baris pencilan (.csv)", sebaran.csv_pencilan(sb_df, sb_hasil),
                                   sebaran.nama_berkas_csv(sb_berkas, sb_hasil), "text/csv", key="unduh_pencilan")
    # APA: tabel silang dua kolom kategori. MENGAPA: "berapa per X per Y?" butuh dua sumbu sekaligus, dan di spreadsheet
    # ini berarti pivot table manual yang mudah salah; di sini jumlah di tepi selalu utuh walau kategorinya dilipat.
    with st.expander(tabel_silang.JUDUL):
        st.caption(tabel_silang.PENGANTAR)
        ts_tabel = muat_tabel_silang()
        if not ts_tabel:
            st.info(tabel_silang.TANPA_DATA)
        else:
            ts_nama = list(ts_tabel)
            ts_berkas = st.selectbox(
                "Berkas data", ts_nama, key="silang_berkas",
                index=ts_nama.index(tabel_silang.BERKAS_CONTOH) if tabel_silang.BERKAS_CONTOH in ts_nama else 0,
            )
            ts_df = ts_tabel[ts_berkas]
            ts_baris_awal, ts_kolom_awal, ts_ukuran_awal, ts_angka_awal = tabel_silang.bawaan(ts_df)
            ts_sumbu = tabel_silang.kolom_silang(ts_df)
            ts_kiri, ts_kanan = st.columns(2)
            ts_baris = ts_kiri.selectbox("Baris", ts_sumbu, key="silang_baris", index=ts_sumbu.index(ts_baris_awal))
            ts_opsi_kolom = [s for s in ts_sumbu if s != ts_baris]
            ts_kolom = ts_kanan.selectbox("Kolom", ts_opsi_kolom, key="silang_kolom",
                                          index=ts_opsi_kolom.index(ts_kolom_awal) if ts_kolom_awal in ts_opsi_kolom else 0)
            ts_opsi_ukuran = tabel_silang.ukuran_tersedia(ts_df)
            ts_ukuran = ts_kiri.selectbox("Isi sel", ts_opsi_ukuran, key="silang_ukuran",
                                          index=ts_opsi_ukuran.index(ts_ukuran_awal))
            ts_angka = None
            if ts_ukuran != tabel_silang.BARIS:
                ts_opsi_angka = tabel_silang.kolom_angka(ts_df)
                ts_angka = ts_kanan.selectbox("Kolom angka", ts_opsi_angka, key="silang_angka",
                                              index=ts_opsi_angka.index(ts_angka_awal) if ts_angka_awal in ts_opsi_angka else 0)
            ts_maks = st.radio("Kategori per sumbu", tabel_silang.PILIHAN_MAKS, horizontal=True, key="silang_maks",
                               index=tabel_silang.PILIHAN_MAKS.index(tabel_silang.MAKS_KATEGORI))
            ts_hasil = tabel_silang.hitung(ts_df, ts_baris, ts_kolom, ts_ukuran, ts_angka, ts_maks)
            st.caption(tabel_silang.teks_ringkasan(ts_hasil))
            ts_mode = st.radio("Tampilan", tabel_silang.tampilan_tersedia(ts_hasil), horizontal=True, key="silang_tampilan")
            st.dataframe(tabel_silang.tabel_teks(ts_hasil, ts_mode), hide_index=True, width="stretch")
            if ts_hasil.jumlah_data:
                aksesibel.tampilkan_grafik(st, "silang", tabel_silang.grafik(ts_hasil, template=TEMPLATE),
                                           width="stretch", key="grafik_silang")
            st.download_button("⬇️ Unduh tabel silang (.csv)", tabel_silang.csv_silang(ts_hasil, ts_mode),
                               tabel_silang.nama_berkas_csv(ts_berkas, ts_hasil, ts_mode), "text/csv", key="unduh_silang")
    # APA: saring baris satu berkas data dengan syarat per kolom. MENGAPA: "tunjukkan hanya baris yang ..." adalah langkah
    # pertama sebelum menghitung apa pun, dan hasilnya harus bisa dibawa pulang sebagai CSV, bukan hanya dilihat di layar.
    with st.expander(penyaring.JUDUL):
        st.caption(penyaring.PENGANTAR)
        ps_tabel = muat_tabel_penyaring()
        if not ps_tabel:
            st.info(penyaring.TANPA_DATA)
        else:
            ps_nama = list(ps_tabel)
            ps_berkas = st.selectbox(
                "Berkas data", ps_nama, key="saring_berkas",
                index=ps_nama.index(penyaring.BERKAS_CONTOH) if penyaring.BERKAS_CONTOH in ps_nama else 0,
            )
            ps_df = ps_tabel[ps_berkas]
            ps_jenis = penyaring.jenis_kolom(ps_df)
            ps_kolom = st.multiselect("Kolom yang disaring", list(ps_jenis), key="saring_kolom",
                                      placeholder="pilih satu kolom atau lebih")
            ps_syarat = []
            for ps_k in ps_kolom:
                ps_seri = ps_df[ps_k]
                if ps_jenis[ps_k] == penyaring.ANGKA:
                    ps_bawah, ps_atas = penyaring.rentang(ps_seri)
                    if penyaring.bulat(ps_seri):
                        ps_bawah, ps_atas = int(ps_bawah), int(ps_atas)
                    if ps_bawah == ps_atas:
                        st.caption(f"{ps_k}: semua nilainya {penyaring.format_angka(ps_bawah)}, tidak perlu disaring.")
                        continue
                    ps_pilih = st.slider(f"{ps_k} (angka)", ps_bawah, ps_atas, (ps_bawah, ps_atas),
                                         key=f"saring_nilai_{ps_k}")
                    ps_syarat.append(penyaring.syarat_rentang(ps_k, *ps_pilih))
                elif ps_jenis[ps_k] == penyaring.KATEGORI:
                    ps_pilih = st.multiselect(f"{ps_k} (kategori)", penyaring.pilihan(ps_seri),
                                              key=f"saring_nilai_{ps_k}", placeholder="semua nilai")
                    if ps_pilih:
                        ps_syarat.append(penyaring.syarat_pilihan(ps_k, ps_pilih))
                else:
                    ps_kata = st.text_input(f"{ps_k} (teks)", key=f"saring_nilai_{ps_k}", placeholder="potongan kata")
                    if ps_kata.strip():
                        ps_syarat.append(penyaring.syarat_teks(ps_k, ps_kata))
            ps_hasil = penyaring.terapkan(ps_df, ps_syarat)
            st.caption(penyaring.teks_ringkasan(len(ps_df), len(ps_hasil), ps_syarat))
            if ps_syarat:
                st.dataframe(pd.DataFrame(penyaring.tabel_syarat(ps_syarat)), hide_index=True, width="stretch")
            st.dataframe(penyaring.tabel_tampil(ps_hasil), hide_index=True, width="stretch")
            if len(ps_hasil) > penyaring.MAKS_TAMPIL:
                st.caption(f"Hanya {penyaring.MAKS_TAMPIL} baris pertama yang tampil; berkas unduhannya memuat semua baris.")
            st.download_button("⬇️ Unduh hasil saringan (.csv)", penyaring.csv_hasil(ps_hasil),
                               penyaring.nama_berkas_csv(ps_berkas, ps_syarat), "text/csv", key="unduh_saringan")
    # APA: seberapa terpusat satu ukuran di segelintir kategori. MENGAPA: klasemen menunjukkan siapa yang terbesar, tetapi
    # belum menjawab apakah yang terbesar itu menguasai semuanya; diagram Pareto dan HHI menjawabnya dengan angka.
    with st.expander(konsentrasi.JUDUL):
        st.caption(konsentrasi.PENGANTAR)
        ks_tabel = muat_tabel_klasemen()
        if not ks_tabel:
            st.info(konsentrasi.TANPA_DATA)
        else:
            ks_nama = list(ks_tabel)
            ks_berkas = st.selectbox(
                "Berkas data", ks_nama, key="konsentrasi_berkas",
                index=ks_nama.index(konsentrasi.BERKAS_CONTOH) if konsentrasi.BERKAS_CONTOH in ks_nama else 0,
            )
            ks_df = ks_tabel[ks_berkas]
            ks_kategori_awal, ks_ukuran_awal, ks_angka_awal = konsentrasi.bawaan(ks_df)
            ks_opsi_kategori = klasemen.kolom_kategori(ks_df)
            ks_opsi_ukuran = [u for u in konsentrasi.UKURAN if u in klasemen.ukuran_tersedia(ks_df)]
            ks_kiri, ks_kanan = st.columns(2)
            ks_kategori = ks_kiri.selectbox("Kolom kategori", ks_opsi_kategori, key="konsentrasi_kategori",
                                            index=ks_opsi_kategori.index(ks_kategori_awal))
            ks_ukuran = ks_kanan.selectbox("Ukuran", ks_opsi_ukuran, key="konsentrasi_ukuran",
                                           index=ks_opsi_ukuran.index(ks_ukuran_awal))
            ks_angka = None
            if ks_ukuran == konsentrasi.TOTAL:
                ks_opsi_angka = klasemen.kolom_angka(ks_df)
                ks_angka = st.selectbox("Kolom angka", ks_opsi_angka, key="konsentrasi_angka",
                                        index=ks_opsi_angka.index(ks_angka_awal) if ks_angka_awal in ks_opsi_angka else 0)
            ks_target = st.radio("Target pangsa kumulatif (%)", konsentrasi.PILIHAN_TARGET, horizontal=True,
                                 key="konsentrasi_target", index=konsentrasi.PILIHAN_TARGET.index(konsentrasi.TARGET))
            try:
                ks_hasil = konsentrasi.hitung(ks_df, ks_kategori, ks_ukuran, ks_angka, ks_target)
            except ValueError as e:
                st.info(f"Konsentrasi tidak bisa dihitung: {e}.")
            else:
                st.caption(konsentrasi.teks_ringkasan(ks_hasil))
                aksesibel.tampilkan_grafik(st, "konsentrasi", konsentrasi.grafik(ks_hasil, template=TEMPLATE),
                                           deskripsi=konsentrasi.deskripsi(ks_hasil), width="stretch",
                                           key="grafik_konsentrasi")
                st.dataframe(pd.DataFrame(konsentrasi.tabel_kunci(ks_hasil)), hide_index=True, width="stretch")
                st.download_button("⬇️ Unduh semua kategori (.csv)", konsentrasi.csv_konsentrasi(ks_hasil),
                                   "konsentrasi.csv", "text/csv", key="unduh_konsentrasi")
    # APA: klasemen kategori menurut satu ukuran. MENGAPA: "siapa yang paling besar?" adalah pertanyaan pertama pada
    # tabel apa pun, dan jawabannya tidak boleh bergantung pada pengurutan manual di spreadsheet.
    with st.expander(klasemen.JUDUL):
        st.caption(klasemen.PENGANTAR)
        kl_tabel = muat_tabel_klasemen()
        if not kl_tabel:
            st.info(klasemen.TANPA_DATA)
        else:
            kl_nama = list(kl_tabel)
            kl_berkas = st.selectbox(
                "Berkas data", kl_nama, key="klasemen_berkas",
                index=kl_nama.index(klasemen.BERKAS_CONTOH) if klasemen.BERKAS_CONTOH in kl_nama else 0,
            )
            kl_df = kl_tabel[kl_berkas]
            kl_kategori_awal, kl_ukuran_awal, kl_angka_awal = klasemen.bawaan(kl_df)
            kl_opsi_kategori = klasemen.kolom_kategori(kl_df)
            kl_opsi_ukuran = klasemen.ukuran_tersedia(kl_df)
            kl_kiri, kl_kanan = st.columns(2)
            kl_kategori = kl_kiri.selectbox("Kolom kategori", kl_opsi_kategori, key="klasemen_kategori",
                                            index=kl_opsi_kategori.index(kl_kategori_awal))
            kl_ukuran = kl_kanan.selectbox("Ukuran", kl_opsi_ukuran, key="klasemen_ukuran",
                                           index=kl_opsi_ukuran.index(kl_ukuran_awal))
            kl_angka = None
            if kl_ukuran != klasemen.BARIS:
                kl_opsi_angka = klasemen.kolom_angka(kl_df)
                kl_angka = st.selectbox("Kolom angka", kl_opsi_angka, key="klasemen_angka",
                                        index=kl_opsi_angka.index(kl_angka_awal) if kl_angka_awal in kl_opsi_angka else 0)
            kl_kiri, kl_kanan = st.columns(2)
            kl_n = kl_kiri.radio("Tampilkan", klasemen.PILIHAN_N, horizontal=True, key="klasemen_n",
                                 index=klasemen.PILIHAN_N.index(klasemen.N_BAWAAN))
            kl_arah = kl_kanan.radio("Urutan", klasemen.ARAH, horizontal=True, key="klasemen_arah")
            kl_hasil = klasemen.susun(kl_df, kl_kategori, kl_ukuran, kl_angka, kl_n, kl_arah)
            st.caption(klasemen.teks_ringkasan(kl_hasil))
            if kl_hasil.baris:
                aksesibel.tampilkan_grafik(st, "klasemen", klasemen.grafik(kl_hasil, template=TEMPLATE),
                                           width="stretch", key="grafik_klasemen")
                st.dataframe(pd.DataFrame(klasemen.tabel_klasemen(kl_hasil)), hide_index=True, width="stretch")
    # APA: naik turunnya satu ukuran dari periode pertama sampai terakhir. MENGAPA: membandingkan dua periode bisa
    # menyesatkan kalau salah satunya kebetulan ekstrem; di sini kelihatan juga jeda data dan periode yang belum penuh.
    with st.expander(tren_periode.JUDUL):
        st.caption(tren_periode.PENGANTAR)
        tp_tabel = muat_tabel_periode()
        if not tp_tabel:
            st.info(tren_periode.TANPA_DATA)
        else:
            tp_nama = list(tp_tabel)
            tp_berkas = st.selectbox(
                "Berkas data", tp_nama, key="tren_berkas",
                index=tp_nama.index(tren_periode.BERKAS_CONTOH) if tren_periode.BERKAS_CONTOH in tp_nama else 0,
            )
            tp_df = tp_tabel[tp_berkas]
            tp_jenis = dua_periode.kolom_waktu(tp_df)
            tp_ukuran_awal, tp_angka_awal = tren_periode.bawaan(tp_df)
            tp_kiri, tp_kanan = st.columns(2)
            tp_waktu = tp_kiri.selectbox("Kolom waktu", list(tp_jenis), key="tren_waktu")
            tp_opsi_ukuran = tren_periode.ukuran_tersedia(tp_df)
            tp_ukuran = tp_kanan.selectbox("Ukuran", tp_opsi_ukuran, key="tren_ukuran",
                                           index=tp_opsi_ukuran.index(tp_ukuran_awal))
            tp_angka = None
            if tp_ukuran != tren_periode.BARIS:
                tp_opsi_angka = dua_periode.kolom_angka(tp_df)
                tp_angka = st.selectbox("Kolom angka", tp_opsi_angka, key="tren_angka",
                                        index=tp_opsi_angka.index(tp_angka_awal) if tp_angka_awal in tp_opsi_angka else 0)
            tp_kelompok, tp_isi = tren_periode.KELOMPOK_BAWAAN.get(tp_berkas, (tren_periode.SEMUA, None))
            tp_opsi_kelompok = [tren_periode.SEMUA, *klasemen.kolom_kategori(tp_df)]
            tp_kiri, tp_kanan = st.columns(2)
            tp_kelompok = tp_kiri.selectbox("Persempit menurut", tp_opsi_kelompok, key="tren_kelompok",
                                            index=tp_opsi_kelompok.index(tp_kelompok))
            if tp_kelompok != tren_periode.SEMUA:
                tp_opsi_isi = tren_periode.nilai_kelompok(tp_df, tp_kelompok)
                tp_isi = tp_kanan.selectbox("Hanya", tp_opsi_isi, key="tren_isi",
                                            index=tp_opsi_isi.index(tp_isi) if tp_isi in tp_opsi_isi else 0)
                tp_df = tren_periode.pilih_kelompok(tp_df, tp_kelompok, tp_isi)
            tp_satuan_awal = dua_periode.satuan_bawaan(dua_periode.ke_waktu(tp_df[tp_waktu], tp_jenis[tp_waktu]),
                                                       tp_jenis[tp_waktu])
            tp_opsi_satuan = tren_periode.satuan_tersedia(tp_jenis[tp_waktu])
            tp_kiri, tp_kanan = st.columns(2)
            tp_satuan = tp_kiri.radio("Satuan periode", tp_opsi_satuan, horizontal=True, key="tren_satuan",
                                      index=tp_opsi_satuan.index(tp_satuan_awal))
            tp_jendela = tp_kanan.radio("Rata-rata bergerak (periode)", tren_periode.PILIHAN_JENDELA, horizontal=True,
                                        key="tren_jendela", index=tren_periode.PILIHAN_JENDELA.index(tren_periode.JENDELA),
                                        help="1 berarti tanpa rata-rata bergerak")
            try:
                tp_hasil = tren_periode.susun(tp_df, tp_waktu, tp_satuan, tp_ukuran, tp_angka, tp_jendela)
            except ValueError as e:
                st.info(f"Tren tidak bisa dihitung: {e}.")
            else:
                st.caption(tren_periode.teks_ringkasan(tp_hasil))
                aksesibel.tampilkan_grafik(st, "tren_periode", tren_periode.grafik(tp_hasil, template=TEMPLATE),
                                           deskripsi=tren_periode.deskripsi(tp_hasil), width="stretch",
                                           key="grafik_tren_periode")
                st.dataframe(pd.DataFrame(tren_periode.tabel_tren(tp_hasil)), hide_index=True, width="stretch")
                st.download_button("⬇️ Unduh semua periode (.csv)", tren_periode.csv_tren(tp_hasil),
                                   "tren_per_periode.csv", "text/csv", key="unduh_tren")
    # APA: dua periode dari satu berkas data berdampingan. MENGAPA: pertanyaan "dibanding periode sebelumnya naik
    # atau turun?" bisa dijawab langsung dari data yang ada, tanpa mengunduh dan mengolahnya di spreadsheet.
    with st.expander(dua_periode.JUDUL):
        st.caption(dua_periode.PENGANTAR)
        bp_tabel = muat_tabel_periode()
        if not bp_tabel:
            st.info(dua_periode.TANPA_DATA)
        else:
            bp_nama = list(bp_tabel)
            bp_berkas = st.selectbox(
                "Berkas data", bp_nama, key="periode_berkas",
                index=bp_nama.index(dua_periode.BERKAS_CONTOH) if dua_periode.BERKAS_CONTOH in bp_nama else 0,
            )
            bp_df = bp_tabel[bp_berkas]
            bp_jenis = dua_periode.kolom_waktu(bp_df)
            bp_kolom = st.selectbox("Kolom waktu", list(bp_jenis), key="periode_kolom")
            bp_waktu = dua_periode.ke_waktu(bp_df[bp_kolom], bp_jenis[bp_kolom])
            bp_satuan = st.radio(
                "Satuan periode", dua_periode.SATUAN, horizontal=True, key="periode_satuan",
                index=dua_periode.SATUAN.index(dua_periode.satuan_bawaan(bp_waktu, bp_jenis[bp_kolom])),
            )
            bp_daftar = dua_periode.daftar_periode(bp_waktu, bp_satuan)
            bp_bawaan = dua_periode.periode_bawaan(bp_daftar)
            if bp_bawaan is None:
                st.info(dua_periode.TANPA_DATA)
            else:
                bp_label = [p.label for p in bp_daftar]
                bp_kiri, bp_kanan = st.columns(2)
                bp_a = dua_periode.cari_periode(bp_daftar, bp_kiri.selectbox(
                    "Periode A", bp_label, index=bp_label.index(bp_bawaan[0].label), key="periode_a"))
                bp_b = dua_periode.cari_periode(bp_daftar, bp_kanan.selectbox(
                    "Periode B", bp_label, index=bp_label.index(bp_bawaan[1].label), key="periode_b"))
                bp_baris = dua_periode.bandingkan(bp_df, bp_kolom, bp_a, bp_b)
                st.caption(dua_periode.teks_ringkasan(bp_baris, bp_a.label, bp_b.label))
                st.dataframe(pd.DataFrame(dua_periode.tabel_banding(bp_baris, bp_a.label, bp_b.label)),
                             hide_index=True, width="stretch")
    # APA: satu kotak pencarian untuk semua berkas data. MENGAPA: pertanyaan "kata ini ada di berkas mana?" tidak perlu
    # membuka berkas satu per satu.
    with st.expander(pencarian.JUDUL):
        st.caption(pencarian.PENGANTAR)
        kata_cari = st.text_input("Kata kunci", placeholder=f"contoh: {pencarian.CONTOH}", key="cari_data")
        if kata_cari.strip():
            tabel_cari = muat_tabel_pencarian()
            hasil_cari = pencarian.cari(tabel_cari, kata_cari)
            (st.success if hasil_cari else st.info)(pencarian.teks_ringkasan(hasil_cari, kata_cari, len(tabel_cari)))
            if hasil_cari:
                st.dataframe(pd.DataFrame(pencarian.tabel_hasil(hasil_cari)), hide_index=True, width="stretch")
                for cocokan in hasil_cari:
                    st.markdown(pencarian.contoh_markdown(cocokan, kata_cari))
    with st.expander(cuplikan.JUDUL):
        st.caption(cuplikan.PENGANTAR)
        cuplikan_lama = cuplikan.muat_cuplikan()
        if cuplikan_lama is None:
            st.info(cuplikan.TANPA_CUPLIKAN)
        else:
            daftar_perubahan = cuplikan.bandingkan(cuplikan_lama, cuplikan.buat_cuplikan())
            pesan = st.warning if cuplikan.ada_perubahan(daftar_perubahan) else st.success
            pesan(cuplikan.teks_ringkasan(daftar_perubahan, cuplikan_lama.get("dibuat")))
            st.dataframe(pd.DataFrame(cuplikan.tabel_perubahan(daftar_perubahan)), hide_index=True, width="stretch")

    # APA: kolom dari satu berkas data ditambahkan ke berkas lain lewat kode yang sama. MENGAPA: datanya terpecah ke
    # beberapa berkas, dan menggabungkannya di spreadsheet mudah menghilangkan atau melipatgandakan baris diam-diam.
    with st.expander(gabung_berkas.JUDUL):
        st.caption(gabung_berkas.PENGANTAR)
        gb_nama = list(muat_tabel_cetak(paket_data.tanda_isi()))
        if len(gb_nama) < 2:
            st.info(gabung_berkas.TANPA_DATA)
        else:
            gb_atas_kiri, gb_atas_kanan = st.columns(2)
            gb_utama = gb_atas_kiri.selectbox("Berkas utama", gb_nama, key="gabung_utama",
                                              index=gb_nama.index(gabung_berkas.BERKAS_KIRI))
            gb_opsi = [n for n in gb_nama if n != gb_utama]
            gb_pelengkap = gb_atas_kanan.selectbox(
                "Berkas pelengkap", gb_opsi, key="gabung_pelengkap",
                index=gb_opsi.index(gabung_berkas.BERKAS_KANAN) if gabung_berkas.BERKAS_KANAN in gb_opsi else 0,
            )
            gb_saran = {k.label: k for k in saran_kunci_gabung(paket_data.tanda_isi(), gb_utama, gb_pelengkap)}
            if not gb_saran:
                st.info(gabung_berkas.TANPA_KUNCI)
            else:
                gb_kunci = gb_saran[st.selectbox("Kolom yang dicocokkan (utama = pelengkap)", list(gb_saran),
                                                 key="gabung_kunci")]
                gb_cara = st.radio("Baris yang disimpan", gabung_berkas.CARA, horizontal=True, key="gabung_cara")
                try:
                    gb_hasil, gb_csv = susun_gabungan(paket_data.tanda_isi(), gb_utama, gb_pelengkap, gb_kunci.kiri,
                                                      gb_kunci.kanan, gb_cara)
                except ValueError as e:
                    st.info(f"Kedua berkas tidak bisa digabung: {e}.")
                else:
                    st.caption(gabung_berkas.teks_ringkasan(gb_hasil))
                    st.dataframe(gb_hasil.tabel.head(gabung_berkas.MAKS_TAMPIL), hide_index=True, width="stretch")
                    st.download_button("⬇️ Unduh hasil gabungan (.csv)", gb_csv,
                                       gabung_berkas.nama_berkas_csv(gb_utama, gb_pelengkap), "text/csv",
                                       key="unduh_gabungan")

    # APA: satu berkas data sebagai halaman HTML A4 yang siap dicetak. MENGAPA: mencetak aplikasinya langsung ikut
    # membawa menu dan tombol, dan tabelnya terpotong di tepi layar.
    with st.expander(halaman_cetak.JUDUL):
        st.caption(halaman_cetak.PENGANTAR)
        tabel_cetak = muat_tabel_cetak(paket_data.tanda_isi())
        if not tabel_cetak:
            st.info(halaman_cetak.TANPA_DATA)
        else:
            hc_nama = list(tabel_cetak)
            hc_berkas = st.selectbox(
                "Berkas data", hc_nama, key="cetak_berkas",
                index=hc_nama.index(halaman_cetak.BERKAS_CONTOH) if halaman_cetak.BERKAS_CONTOH in hc_nama else 0,
            )
            hc_df = tabel_cetak[hc_berkas]
            hc_kolom = st.multiselect("Kolom yang dicetak", list(hc_df.columns), halaman_cetak.kolom_bawaan(hc_df),
                                      key="cetak_kolom")
            hc_baris = st.radio("Baris pertama yang dicetak", halaman_cetak.PILIHAN_BARIS, horizontal=True,
                                index=halaman_cetak.PILIHAN_BARIS.index(halaman_cetak.BARIS_BAWAAN), key="cetak_baris")
            try:
                hc_cetak = halaman_cetak.siapkan(hc_df, hc_kolom, hc_baris)
            except ValueError as e:
                st.info(f"Halaman belum bisa dibuat: {e}.")
            else:
                st.caption(halaman_cetak.teks_ringkasan(hc_df, hc_cetak))
                st.download_button("⬇️ Unduh halaman cetak (.html)",
                                   susun_halaman_cetak(paket_data.tanda_isi(), hc_berkas, tuple(hc_kolom), hc_baris,
                                                       sitasi.hari_ini()),
                                   halaman_cetak.nama_berkas_html(hc_berkas), "text/html", key="unduh_cetak")

    # APA: semua berkas tabel di data/ dalam satu buku kerja Excel, satu lembar per berkas plus lembar Daftar isi.
    # MENGAPA: banyak orang lebih nyaman mengolah angka di spreadsheet daripada membuka belasan CSV satu per satu.
    with st.expander(ekspor_excel.JUDUL):
        st.caption(ekspor_excel.PENGANTAR)
        daftar_excel, buku_excel = muat_ekspor_excel(paket_data.tanda_isi())
        st.caption(ekspor_excel.teks_ringkasan(daftar_excel))
        if daftar_excel:
            st.dataframe(ekspor_excel.tabel_daftar(daftar_excel), hide_index=True, width="stretch")
            st.download_button("⬇️ Unduh semua tabel (.xlsx)", buku_excel, ekspor_excel.nama_berkas_excel(),
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="unduh_excel")

    # APA: semua berkas data plus kamus, sumber, sitasi, dan lisensi dalam satu ZIP. MENGAPA: orang yang ingin
    # mengolah ulang angkanya cukup mengunduh sekali, lalu bisa mengecek keasliannya lewat MANIFEST.csv.
    with st.expander(paket_data.JUDUL):
        st.caption(paket_data.PENGANTAR)
        isi_paket, zip_paket = muat_paket_data(paket_data.tanda_isi())
        st.caption(paket_data.teks_ringkasan(isi_paket))
        st.dataframe(pd.DataFrame(paket_data.tabel_isi(isi_paket)), hide_index=True, width="stretch")
        if isi_paket:
            st.download_button("⬇️ Unduh paket data (.zip)", zip_paket, paket_data.nama_berkas_zip(), "application/zip",
                               key="unduh_paket_data")

    # APA: glosarium yang bisa dicari. MENGAPA: banyak singkatan teknis; pembaca baru bisa langsung mencari artinya.
    with st.expander(sitasi.JUDUL):
        st.markdown(sitasi.PENGANTAR)
        gaya_sitasi = st.radio("Gaya kutipan", sitasi.GAYA, horizontal=True, key="gaya_sitasi")
        tanggal_akses = sitasi.hari_ini()
        st.code(sitasi.sitasi_proyek(gaya_sitasi, tanggal_akses), language=sitasi.bahasa_kode(gaya_sitasi),
                wrap_lines=True)
        st.markdown("**Sumber data asli**")
        st.dataframe(pd.DataFrame(sitasi.tabel_sumber()), hide_index=True, width="stretch",
                     column_config={"Tautan": st.column_config.LinkColumn("Tautan")})
        st.code(sitasi.sitasi_sumber(gaya_sitasi, tanggal_akses), language=sitasi.bahasa_kode(gaya_sitasi),
                wrap_lines=True)
        st.download_button("⬇️ Unduh semua kutipan (.bib)", sitasi.berkas_bib(tanggal_akses),
                           sitasi.nama_berkas_bib(), "application/x-bibtex", key="unduh_bib")
    with st.expander("💡 Semua tips"):
        st.caption("Tips yang sama tampil bergiliran di atas setiap tab, satu per hari.")
        st.markdown(panduan.tips_markdown(LABEL_TAB))
    with st.expander("📖 Glosarium istilah"):
        kueri_istilah = st.text_input("Cari istilah", placeholder="contoh: TLE", key="cari_istilah")
        hasil_istilah = glosarium.cari_istilah(kueri_istilah)
        if not hasil_istilah:
            st.caption("Istilah tidak ditemukan. Coba kata lain.")
        for istilah, arti in hasil_istilah:
            st.markdown(f"**{istilah}**: {arti}")

    st.subheader("Alur data → orbit → peta")
    st.graphviz_chart(
        """
digraph G {
  rankdir=LR; bgcolor="transparent";
  node [shape=box, style="rounded,filled", fillcolor="#161c28", fontcolor="#e8e8e8", color="#55607a", fontname="sans-serif", fontsize=11];
  edge [color="#8899aa", fontcolor="#aab4c4"];
  tle  [label="CelesTrak\\nTLE semua satelit aktif\\n(live, cadangan di data/)"];
  gcat [label="GCAT\\nnegara · operator · misi\\n(data/katalog_satelit.csv)"];
  muat [label="src/muat_data.py\\ngabung TLE + katalog"];
  klas [label="src/klasifikasi.py\\nkode GCAT -> kelompok"];
  orb  [label="src/orbit.py\\nSGP4 -> TEME -> GMST -> lat/lon"];
  wil  [label="src/wilayah.py\\npoligon Indonesia, ray casting"];
  app  [label="app.py\\nsidebar, tab, grafik Plotly"];
  user [label="Browser\\n(Streamlit)", fillcolor="#3a2f10"];
  tle -> muat; gcat -> muat; muat -> klas -> app; muat -> orb -> wil -> app; app -> user; user -> app [label="klik -> rerun", fontsize=9];
}
"""
    )
    st.markdown(
        """
| Langkah | File | Yang terjadi |
|---|---|---|
| 1 | `src/muat_data.py` | Unduh TLE grup *active* dari CelesTrak (±16.000 objek). Gagal? Pakai snapshot harian `data/tle_cadangan.txt`. |
| 2 | `scripts/bangun_katalog.py` | Sekali-sekali: unduh GCAT, saring payload, simpan negara/operator/misi per nomor NORAD. |
| 3 | `src/klasifikasi.py` | Kelas D → Militer; misi IMG/IMG-R/SIG/EW → pengintai; negara ID → Indonesia. |
| 4 | `src/orbit.py` | **SGP4** menghitung posisi; **GMST** memutar ke kerangka Bumi; **WGS84** memberi lintang-bujur-tinggi. |
| 5 | `src/wilayah.py` | Uji titik-di-dalam-poligon (ray casting) untuk jutaan titik sekaligus dengan numpy. |
| 6 | `app.py` | Posisi sekarang untuk peta live; matriks 1.600 × 1.440 menit untuk papan skor dan jadwal lintasan. |

**Konsep yang dipakai**

- **TLE / SGP4**: format standar NORAD untuk orbit dan model propagasinya; akurat ±1 km dekat epoch.
- **Kerangka koordinat**: TEME (tidak berputar bersama Bumi) → ECEF (menempel pada Bumi) lewat sudut GMST.
- **Lintang geodetik WGS84**: Bumi pepat, sehingga konversi dari x,y,z ke lintang butuh iterasi kecil.
- **Titik sub-satelit & jejak darat**: proyeksi satelit ke permukaan dan kurvanya seiring waktu.
- **Orbit sun-synchronous**: inklinasi ±98° yang membuat satelit lewat pada jam matahari yang sama setiap hari.
- **Vektorisasi numpy**: semua satelit × semua waktu dihitung sebagai satu matriks, bukan perulangan Python.
"""
    )
    st.caption(DISCLAIMER)
