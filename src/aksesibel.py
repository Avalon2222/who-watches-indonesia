"""Aksesibilitas grafik: data di balik grafik, ringkasan teks, dan unduhan CSV.

Grafik Plotly enak dilihat, tetapi tidak semua orang bisa (atau mau) membacanya secara visual.
Modul ini mengambil kembali angka dari objek figure supaya bisa diunduh sebagai CSV dan
diringkas menjadi kalimat biasa yang bisa dibaca screen reader. Semua fungsi di sini murni
(kecuali ``tampilkan_grafik``) sehingga mudah diuji tanpa Streamlit.
"""
from __future__ import annotations

import datetime
import re
import unicodedata

import numpy as np
import pandas as pd

TIPE_PETA_TITIK = {"scattergeo", "scattermap", "scattermapbox", "densitymap", "densitymapbox"}
TIPE_BAGIAN = {"pie", "funnelarea", "treemap", "sunburst", "icicle"}


def _daftar(nilai) -> list:
    """Ubah array Plotly (tuple, ndarray, None) menjadi list biasa."""
    if nilai is None:
        return []
    if isinstance(nilai, np.ndarray):
        return nilai.tolist()
    if isinstance(nilai, (list, tuple)):
        return list(nilai)
    return [nilai]


def bersihkan_html(teks: str | None) -> str:
    """Buang tag HTML ringan dari judul Plotly (<b>, <br>, <sup>) dan rapikan spasi."""
    if not teks:
        return ""
    teks = re.sub(r"<br\s*/?>", " ", str(teks), flags=re.IGNORECASE)
    teks = re.sub(r"<[^>]+>", "", teks)
    return re.sub(r"\s+", " ", teks).strip()


def judul_grafik(fig) -> str:
    """Judul grafik; kalau kosong, pakai judul sumbu ("Y menurut X")."""
    judul = bersihkan_html(fig.layout.title.text)
    if judul:
        return judul
    sumbu_x = bersihkan_html(getattr(fig.layout.xaxis.title, "text", None))
    sumbu_y = bersihkan_html(getattr(fig.layout.yaxis.title, "text", None))
    if sumbu_x and sumbu_y:
        return f"{sumbu_y} menurut {sumbu_x}"
    return sumbu_y or sumbu_x


def nama_berkas(judul: str | None, ekstensi: str = "csv", cadangan: str = "grafik") -> str:
    """Nama berkas aman dari judul: huruf kecil ASCII, tanda hubung, maksimal 60 karakter."""
    teks = unicodedata.normalize("NFKD", bersihkan_html(judul)).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", teks.lower()).strip("-")[:60].strip("-")
    return f"{slug or cadangan}.{ekstensi.lstrip('.')}"


def konfigurasi_grafik(fig, kunci: str, skala: int = 2) -> dict:
    """Pengaturan toolbar Plotly untuk satu grafik.

    Tombol kamera menyimpan PNG dua kali lebih tajam (cocok untuk slide atau laporan) dengan nama
    berkas dari judul grafik, bukan "newplot.png". Logo Plotly disembunyikan supaya toolbar lebih ringkas.
    """
    nama = nama_berkas(judul_grafik(fig), "png", cadangan=f"grafik-{kunci}").removesuffix(".png")
    return {"displaylogo": False, "toImageButtonOptions": {"format": "png", "filename": nama, "scale": skala}}


def _seri(trace) -> pd.DataFrame:
    """Data satu trace dalam bentuk tabel; kolom bergantung pada jenis grafik."""
    tipe = trace.type
    if tipe in TIPE_BAGIAN:
        label = _daftar(trace.labels)
        nilai = _daftar(getattr(trace, "values", None))
        if not nilai:
            nilai = [None] * len(label)
        data = {"label": label, "nilai": nilai}
        induk = _daftar(getattr(trace, "parents", None))
        if induk and len(induk) == len(label):
            data["induk"] = induk
        return pd.DataFrame(data)
    if tipe == "choropleth":
        return pd.DataFrame({"lokasi": _daftar(trace.locations), "nilai": _daftar(trace.z)})
    if tipe in TIPE_PETA_TITIK:
        lat, lon = _daftar(trace.lat), _daftar(trace.lon)
        if not lat and getattr(trace, "locations", None) is not None:
            return pd.DataFrame({"lokasi": _daftar(trace.locations)})
        data = {"lat": lat, "lon": lon}
        teks = _daftar(getattr(trace, "text", None))
        if len(teks) == len(lat) and lat:
            data["teks"] = teks
        return pd.DataFrame(data)
    if tipe == "sankey":
        label = _daftar(trace.node.label)
        sumber, tujuan = _daftar(trace.link.source), _daftar(trace.link.target)
        nama = lambda i: label[i] if isinstance(i, (int, np.integer)) and 0 <= i < len(label) else i  # noqa: E731
        return pd.DataFrame({
            "dari": [nama(i) for i in sumber],
            "ke": [nama(i) for i in tujuan],
            "nilai": _daftar(trace.link.value),
        })
    if tipe == "heatmap":
        z = np.asarray(_daftar(trace.z), dtype=object)
        if z.ndim != 2 or z.size == 0:
            return pd.DataFrame(columns=["x", "y", "nilai"])
        xs = _daftar(trace.x) or list(range(z.shape[1]))
        ys = _daftar(trace.y) or list(range(z.shape[0]))
        baris = [(xs[j], ys[i], z[i, j]) for i in range(z.shape[0]) for j in range(z.shape[1])
                 if i < len(ys) and j < len(xs)]
        return pd.DataFrame(baris, columns=["x", "y", "nilai"])
    if tipe == "histogram":
        return pd.DataFrame({"nilai": _daftar(trace.x) or _daftar(trace.y)})
    if tipe == "indicator":
        return pd.DataFrame({"nilai": [trace.value]})
    if tipe == "candlestick":
        return pd.DataFrame({
            "x": _daftar(trace.x), "open": _daftar(trace.open), "high": _daftar(trace.high),
            "low": _daftar(trace.low), "close": _daftar(trace.close),
        })
    xs, ys = _daftar(getattr(trace, "x", None)), _daftar(getattr(trace, "y", None))
    if not xs and not ys:
        return pd.DataFrame(columns=["x", "y"])
    if not xs:
        xs = list(range(len(ys)))
    if not ys:
        ys = [None] * len(xs)
    n = min(len(xs), len(ys))
    return pd.DataFrame({"x": xs[:n], "y": ys[:n]})


def data_grafik(fig) -> pd.DataFrame:
    """Gabungkan data semua trace; kolom ``seri`` ditambahkan kalau ada lebih dari satu trace."""
    potongan = []
    for i, trace in enumerate(fig.data):
        df = _seri(trace)
        if df.empty:
            continue
        df.insert(0, "seri", bersihkan_html(trace.name) or f"{trace.type} {i + 1}")
        potongan.append(df)
    if not potongan:
        return pd.DataFrame()
    hasil = pd.concat(potongan, ignore_index=True)
    if hasil["seri"].nunique() == 1 and len(potongan) == 1:
        hasil = hasil.drop(columns="seri")
    return hasil


def csv_bytes(df: pd.DataFrame) -> bytes:
    """CSV UTF-8 dengan BOM supaya huruf beraksen tetap rapi saat dibuka di Excel."""
    return df.to_csv(index=False).encode("utf-8-sig")


JENIS = {
    "bar": "batang", "pie": "lingkaran", "choropleth": "peta warna", "histogram": "histogram",
    "heatmap": "peta panas", "box": "kotak", "violin": "biola", "sankey": "Sankey",
    "treemap": "treemap", "sunburst": "sunburst", "icicle": "icicle", "funnelarea": "corong",
    "indicator": "indikator", "candlestick": "candlestick", "scatterpolar": "radar",
}


def jenis_grafik(trace) -> str:
    """Nama jenis grafik dalam bahasa sehari-hari."""
    if trace.type in TIPE_PETA_TITIK:
        return "peta titik"
    if trace.type in ("scatter", "scattergl"):
        mode = trace.mode or "markers"
        return "garis" if "lines" in mode else "titik"
    return JENIS.get(trace.type, trace.type)


def format_angka(nilai) -> str:
    """Angka gaya Indonesia: 1.234.567 untuk angka besar, 3,14 untuk pecahan, tahun tetap 2024."""
    try:
        x = float(nilai)
    except (TypeError, ValueError):
        return str(nilai)
    if not np.isfinite(x):
        return "-"
    if abs(x) >= 10000:
        return f"{x:,.0f}".replace(",", ".")
    if x == int(x):
        return str(int(x))
    teks = f"{x:.2f}".rstrip("0").rstrip(".")
    return teks.replace(".", ",")


def _label(nilai) -> str:
    """Label sumbu x yang enak dibaca (tanggal ISO dipotong ke YYYY-MM-DD)."""
    if isinstance(nilai, (pd.Timestamp, np.datetime64, datetime.date)):
        stempel = pd.Timestamp(nilai)
        return stempel.strftime("%Y-%m-%d" if stempel == stempel.normalize() else "%Y-%m-%d %H:%M")
    if isinstance(nilai, (float, np.floating)):
        return format_angka(nilai)
    teks = str(nilai)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}T00:00:00(\.0+)?", teks):
        return teks[:10]
    return teks


def _numerik(nilai: list) -> pd.Series:
    return pd.to_numeric(pd.Series(nilai, dtype=object), errors="coerce")


def tren(nilai: list, ambang: float = 0.05) -> str:
    """"naik", "turun", atau "cenderung datar" dari nilai pertama ke terakhir (ambang relatif)."""
    angka = _numerik(nilai).dropna()
    if len(angka) < 3:
        return ""
    awal, akhir = float(angka.iloc[0]), float(angka.iloc[-1])
    skala = max(abs(awal), abs(akhir), 1e-12)
    perubahan = (akhir - awal) / skala
    if perubahan > ambang:
        return "naik"
    if perubahan < -ambang:
        return "turun"
    return "cenderung datar"


def _nilai_xy(trace) -> pd.DataFrame:
    """Kategori (sumbu x, atau y untuk batang horizontal) dan nilainya dari satu trace."""
    horizontal = trace.type == "bar" and trace.orientation == "h"
    kategori = _daftar(trace.y if horizontal else trace.x)
    nilai = _daftar(trace.x if horizontal else trace.y)
    if not kategori:
        kategori = list(range(len(nilai)))
    n = min(len(kategori), len(nilai))
    return pd.DataFrame({"kategori": kategori[:n], "nilai": _numerik(nilai[:n]).tolist()})


def _kalimat_xy(daftar_trace: list) -> str:
    """Puncak dan lembah dari semua seri sekaligus, plus arah tren untuk grafik garis."""
    if not daftar_trace:
        return ""
    potongan = []
    for trace in daftar_trace:
        df = _nilai_xy(trace)
        df["seri"] = bersihkan_html(trace.name)
        potongan.append(df)
    data = pd.concat(potongan, ignore_index=True)
    n = len(data)
    angka = data.dropna(subset=["nilai"])
    if angka.empty:
        return f"{n} titik data."
    banyak_seri = len(daftar_trace) > 1

    def sebut(baris) -> str:
        label = _label(baris["kategori"])
        if banyak_seri and baris["seri"] and baris["seri"] != label:
            label += f", {baris['seri']}"
        return f"{format_angka(baris['nilai'])} ({label})"

    atas = angka.loc[angka["nilai"].idxmax()]
    bawah = angka.loc[angka["nilai"].idxmin()]
    kalimat = f"{n} titik data. Tertinggi {sebut(atas)}, terendah {sebut(bawah)}."
    garis = [t for t in daftar_trace if jenis_grafik(t) == "garis"]
    if garis:
        utama = max(garis, key=lambda t: len(_nilai_xy(t)))
        seri = _nilai_xy(utama)
        arah = tren(seri["nilai"].tolist())
        if arah:
            nama = bersihkan_html(utama.name)
            subjek = f"Seri \"{nama}\" secara umum" if banyak_seri and nama else "Secara umum"
            kalimat += (f" {subjek} {arah} dari {_label(seri['kategori'].iloc[0])} "
                        f"ke {_label(seri['kategori'].iloc[-1])}.")
    return kalimat


def _sumbu_sama(utama, daftar_trace: list) -> list:
    """Trace x/y yang berbagi sumbu dengan trace utama.

    Grafik dua sumbu (misalnya harga di kiri, jumlah di kanan) atau subplot memakai satuan yang
    berbeda, jadi puncak dan lembahnya tidak boleh dibandingkan langsung.
    """
    def sumbu(t) -> tuple:
        return (getattr(t, "xaxis", None) or "x", getattr(t, "yaxis", None) or "y")
    return [t for t in daftar_trace
            if t.type not in TIPE_PETA_TITIK and t.type not in TIPE_BAGIAN and hasattr(t, "y")
            and sumbu(t) == sumbu(utama)]


def _tanpa_sumbu(fig) -> bool:
    """Diagram jaringan biasanya menyembunyikan kedua sumbu; koordinatnya tidak bermakna."""
    def tersembunyi(sumbu) -> bool:
        return sumbu.visible is False or sumbu.showticklabels is False
    return tersembunyi(fig.layout.xaxis) and tersembunyi(fig.layout.yaxis)


def _gabung(kata: list[str]) -> str:
    """["a"] -> "a", ["a", "b"] -> "a dan b", ["a", "b", "c"] -> "a, b, dan c"."""
    if len(kata) <= 2:
        return " dan ".join(kata)
    return ", ".join(kata[:-1]) + f", dan {kata[-1]}"


def _kalimat_bagian(trace, maks: int) -> str:
    label = _daftar(trace.labels)
    nilai = _numerik(_daftar(getattr(trace, "values", None)))
    if nilai.dropna().empty or len(nilai) != len(label):
        return f"{len(label)} bagian."
    total = float(nilai.sum())
    urut = nilai.sort_values(ascending=False).head(maks)
    bagian = ", ".join(
        f"{label[i]} {format_angka(v)}" + (f" ({v / total:.0%})" if total > 0 else "")
        for i, v in urut.items()
    )
    return f"{len(label)} bagian. Terbesar: {bagian}."


def deskripsi_grafik(fig, maks: int = 3) -> str:
    """Ringkasan teks satu grafik untuk pembaca layar dan untuk yang ingin angka cepat."""
    trace_ada = [t for t in fig.data if not _seri(t).empty]
    judul = judul_grafik(fig)
    if not trace_ada:
        return f"Grafik \"{judul}\" belum berisi data." if judul else "Grafik belum berisi data."
    jenis = sorted({jenis_grafik(t) for t in trace_ada})
    kepala = f"Grafik {_gabung(jenis)}"
    if judul:
        kepala += f" \"{judul}\""
    if len(trace_ada) > 1:
        kepala += f" dengan {len(trace_ada)} seri"
    utama = max(trace_ada, key=lambda t: len(_seri(t)))
    tipe = utama.type
    if tipe in TIPE_BAGIAN:
        isi = _kalimat_bagian(utama, maks)
    elif tipe == "choropleth":
        data = _seri(utama).assign(nilai=lambda d: pd.to_numeric(d["nilai"], errors="coerce")).dropna()
        if data.empty:
            isi = "Peta belum berisi nilai."
        else:
            atas, bawah = data.loc[data["nilai"].idxmax()], data.loc[data["nilai"].idxmin()]
            isi = (f"{len(data)} wilayah. Tertinggi {atas['lokasi']} ({format_angka(atas['nilai'])}), "
                   f"terendah {bawah['lokasi']} ({format_angka(bawah['nilai'])}).")
    elif tipe in TIPE_PETA_TITIK:
        isi = f"{sum(len(_seri(t)) for t in trace_ada if t.type in TIPE_PETA_TITIK)} titik di peta."
    elif tipe == "histogram":
        nilai = _numerik(_seri(utama)["nilai"].tolist()).dropna()
        if nilai.empty:
            isi = f"{len(_seri(utama))} nilai."
        else:
            isi = (f"{len(nilai)} nilai, rentang {format_angka(nilai.min())} sampai {format_angka(nilai.max())}, "
                   f"median {format_angka(nilai.median())}.")
    elif tipe == "sankey":
        data = _seri(utama).assign(nilai=lambda d: pd.to_numeric(d["nilai"], errors="coerce"))
        terbesar = data.sort_values("nilai", ascending=False).iloc[0]
        isi = (f"{len(data)} aliran. Terbesar {terbesar['dari']} ke {terbesar['ke']} "
               f"({format_angka(terbesar['nilai'])}).")
    elif tipe == "heatmap":
        data = _seri(utama).assign(nilai=lambda d: pd.to_numeric(d["nilai"], errors="coerce")).dropna()
        if data.empty:
            isi = "Peta panas belum berisi nilai."
        else:
            atas = data.loc[data["nilai"].idxmax()]
            isi = f"{len(data)} sel. Tertinggi {format_angka(atas['nilai'])} ({_label(atas['x'])}, {_label(atas['y'])})."
    elif tipe == "indicator":
        isi = f"Nilai {format_angka(utama.value)}."
    elif tipe == "candlestick":
        data = _seri(utama)
        isi = f"{len(data)} periode, dari {_label(data['x'].iloc[0])} sampai {_label(data['x'].iloc[-1])}."
    elif tipe in ("scatter", "scattergl") and _tanpa_sumbu(fig):
        simpul = sum(len(_seri(t)) for t in trace_ada if "markers" in (t.mode or "markers"))
        isi = f"Diagram tanpa sumbu angka (misalnya jaringan) dengan {simpul} simpul."
    else:
        isi = _kalimat_xy(_sumbu_sama(utama, trace_ada))
    return f"{kepala}. {isi}"


def tampilkan_grafik(wadah, kunci: str, fig, *, deskripsi: str | None = None,
                     data: pd.DataFrame | None = None, **kwargs):
    """Gambar grafik di ``wadah`` (``st`` atau kolom), lalu ringkasan teks + tombol unduh CSV.

    Toolbar grafik memakai :func:`konfigurasi_grafik`, jadi tombol kamera langsung menyimpan PNG rapi.

    ``kunci`` harus unik per grafik di satu halaman karena dipakai untuk key tombol unduh.
    ``deskripsi`` dan ``data`` bisa diisi sendiri kalau ringkasan otomatis kurang pas (misalnya
    diagram jaringan yang koordinatnya tidak bermakna). Nilai kembalian ``plotly_chart`` diteruskan
    (penting untuk grafik yang memakai ``on_select``).
    """
    # ``config`` dari pemanggil tetap menang kalau ada kunci yang sama.
    config = {**konfigurasi_grafik(fig, kunci), **(kwargs.pop("config", None) or {})}
    hasil = wadah.plotly_chart(fig, config=config, **kwargs)
    try:
        teks = deskripsi if deskripsi is not None else deskripsi_grafik(fig)
        data = data if data is not None else data_grafik(fig)
    except Exception:  # ringkasan tidak boleh membuat grafiknya ikut gagal
        return hasil
    wadah.caption(f"♿ {teks}")
    if not data.empty:
        wadah.download_button(
            "⬇️ Data grafik (CSV)",
            csv_bytes(data),
            file_name=nama_berkas(judul_grafik(fig), cadangan=f"grafik-{kunci}"),
            mime="text/csv",
            key=f"unduh_grafik_{kunci}",
            type="tertiary",
            on_click="ignore",
        )
    return hasil
