"""Konsentrasi: apakah totalnya dikuasai segelintir kategori, atau tersebar merata.

Klasemen menjawab "siapa yang paling besar"; modul ini menjawab pertanyaan lanjutannya, "seberapa besar kendali yang
paling besar itu". Ada tiga ukuran. Aturan Pareto menghitung berapa kategori yang cukup untuk mencapai 80 % dari total.
Indeks Herfindahl-Hirschman (HHI) menjumlahkan kuadrat pangsa: mendekati 0 kalau tersebar, 10.000 kalau semuanya milik
satu kategori. Jumlah setara (10.000 / HHI) menerjemahkannya menjadi "seolah-olah dibagi rata ke sekian kategori".
Semua fungsi murni (tanpa Streamlit) supaya mudah dites; kolom kategori dan penghitungannya dipinjam dari
:mod:`src.klasemen`.

Dari terminal::

    python -m src.konsentrasi                                   # berkas dan ukuran bawaan
    python -m src.konsentrasi data/berkas.csv kategori angka --target 90
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

from src import klasemen
from src.cuplikan import FOLDER_DATA
from src.dua_periode import format_angka, muat_tabel
from src.klasemen import BARIS, BERKAS_CONTOH, TOTAL, format_pangsa, label_ukuran

JUDUL = "⚖️ Konsentrasi"
PENGANTAR = (
    "Pilih satu berkas data, kolom kategorinya, dan ukurannya untuk melihat apakah totalnya dikuasai segelintir kategori "
    "atau tersebar merata. Kategori diurutkan dari yang terbesar lalu pangsanya dijumlahkan sampai mencapai target, dan "
    "indeks HHI merangkum sebarannya dalam satu angka."
)
TANPA_DATA = "Tidak ada berkas data dengan kolom kategori yang bisa dihitung konsentrasinya."
#: Ukuran yang bisa dijumlahkan; pangsa dari rata-rata atau maksimum tidak ada artinya.
UKURAN = (TOTAL, BARIS)
#: Target pangsa kumulatif (%) yang bisa dipilih; 80 mengikuti aturan Pareto.
PILIHAN_TARGET = (50, 80, 90)
TARGET = 80
#: Batas atas (tidak termasuk) HHI untuk tiap sebutan, sisanya "terpusat". Angkanya mengikuti pedoman merger Amerika
#: Serikat edisi 2023, yang dipakai untuk pasar; untuk data lain anggap sebagai patokan kasar.
TINGKAT = ((1000, "tersebar"), (1800, "cukup terpusat"))
TERPUSAT = "terpusat"
#: Batang yang digambar paling banyak, dan panjang label sumbunya.
MAKS_BATANG = 30
MAKS_LABEL = 24


@dataclass(frozen=True)
class Konsentrasi:
    """Hasil :func:`hitung`. ``tabel`` berisi kategori urut dari yang terbesar dengan kolom ``kategori``, ``nilai``,
    ``pangsa``, dan ``kumulatif`` (persen); ``kunci`` adalah banyaknya kategori teratas yang cukup untuk mencapai
    ``target``; ``negatif`` dan ``kosong`` menghitung kategori bernilai negatif dan baris tanpa kategori yang dilewati."""

    kategori: str
    ukuran: str
    angka: str | None
    target: float
    tabel: pd.DataFrame
    total: float
    kunci: int
    hhi: float
    negatif: int
    kosong: int

    @property
    def jumlah(self) -> int:
        """Banyaknya kategori yang ikut dihitung."""
        return len(self.tabel)

    @property
    def setara(self) -> float:
        """Banyaknya kategori berukuran sama yang menghasilkan HHI ini."""
        return 10_000 / self.hhi

    @property
    def tingkat(self) -> str:
        """Sebutan menurut :data:`TINGKAT`."""
        return next((nama for batas, nama in TINGKAT if self.hhi < batas), TERPUSAT)


def hitung(df: pd.DataFrame, kategori: str, ukuran: str = BARIS, angka: str | None = None,
           target: float = TARGET) -> Konsentrasi:
    """Konsentrasi ``ukuran`` menurut ``kategori``. Kategori bernilai negatif dilewati karena pangsanya tidak bermakna.
    ``ValueError`` kalau ukurannya tidak bisa dijumlahkan, targetnya di luar 0-100, atau totalnya nol."""
    if ukuran not in UKURAN:
        raise ValueError(f"ukuran harus salah satu dari {UKURAN}, bukan {ukuran!r}")
    if not 0 < target <= 100:
        raise ValueError("target harus lebih dari 0 dan paling besar 100")
    tabel, kosong = klasemen.hitung(df, kategori, ukuran, angka)
    positif = tabel[tabel["nilai"] >= 0].sort_values(["nilai", "kategori"], ascending=[False, True])
    total = float(positif["nilai"].sum())
    if total <= 0:
        raise ValueError("total nilainya nol, jadi pangsanya tidak bisa dihitung")
    pangsa = positif["nilai"] / total * 100
    hasil = pd.DataFrame({"kategori": positif["kategori"], "nilai": positif["nilai"], "pangsa": pangsa,
                          "kumulatif": pangsa.cumsum()}).reset_index(drop=True)
    # Toleransi kecil supaya 80 yang tersimpan sebagai 79,99999999 tetap dianggap mencapai target.
    kunci = int((hasil["kumulatif"] < target - 1e-9).sum()) + 1
    return Konsentrasi(kategori, ukuran, angka if ukuran == TOTAL else None, float(target), hasil, total,
                       min(kunci, len(hasil)), float((pangsa ** 2).sum()), len(tabel) - len(positif), kosong)


def teks_ringkasan(k: Konsentrasi) -> str:
    """Dua kalimat: berapa kategori yang cukup untuk mencapai target, lalu HHI dengan sebutannya. Catatan ditambahkan
    kalau kategorinya terlalu sedikit untuk disebut tersebar, atau ada data yang dilewati."""
    ukuran = label_ukuran(k.ukuran, k.angka).lower()
    cakupan = float(k.tabel["kumulatif"].iloc[k.kunci - 1])
    teks = (f"{format_angka(k.kunci)} dari {format_angka(k.jumlah)} {k.kategori} sudah mencakup {format_pangsa(cakupan)} "
            f"dari {ukuran}; yang terbesar {k.tabel['kategori'].iloc[0]} ({format_pangsa(k.tabel['pangsa'].iloc[0])}). "
            f"HHI {format_angka(round(k.hhi))} ({k.tingkat}), setara dibagi rata ke {format_setara(k.setara)} {k.kategori}")
    terendah = 10_000 / k.jumlah
    if terendah >= TINGKAT[-1][0]:
        teks += f"; dengan {k.jumlah} {k.kategori} saja, HHI terendah yang mungkin sudah {format_angka(round(terendah))}"
    if k.negatif:
        teks += f"; {format_angka(k.negatif)} {k.kategori} bernilai negatif dilewati"
    if k.kosong:
        teks += f"; {format_angka(k.kosong)} baris tanpa {k.kategori} diabaikan"
    return teks + "."


def format_setara(nilai: float) -> str:
    """Satu angka di belakang koma: ``4,3`` · ``12,0``."""
    return f"{nilai:.1f}".replace(".", ",")


def tabel_kunci(k: Konsentrasi) -> list[dict]:
    """Kategori yang bersama-sama mencapai target, siap tampil dengan angka berformat."""
    label = label_ukuran(k.ukuran, k.angka)
    return [{"#": i, k.kategori: b.kategori, label: format_angka(b.nilai), "Pangsa": format_pangsa(b.pangsa),
             "Kumulatif": format_pangsa(b.kumulatif)}
            for i, b in enumerate(k.tabel.head(k.kunci).itertuples(), start=1)]


def grafik(k: Konsentrasi, template: str | None = None) -> go.Figure:
    """Diagram Pareto: batang pangsa tiap kategori, garis pangsa kumulatif, dan garis putus-putus di target. Keduanya
    memakai satu sumbu persen. Paling banyak :data:`MAKS_BATANG` kategori teratas yang digambar."""
    isi = k.tabel.head(MAKS_BATANG)
    warna = ["#F39C12" if i < k.kunci else "#5B9BD5" for i in range(len(isi))]
    fig = go.Figure(go.Bar(
        x=isi["kategori"], y=isi["pangsa"], name="pangsa", marker={"color": warna}, showlegend=False,
        hovertemplate="%{x}<br>pangsa %{y:.1f} %<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=isi["kategori"], y=isi["kumulatif"], mode="lines+markers", name="pangsa kumulatif", showlegend=False,
        line={"color": "#2ECC71", "width": 2}, marker={"size": 5},
        hovertemplate="sampai %{x}<br>kumulatif %{y:.1f} %<extra></extra>",
    ))
    fig.add_hline(y=k.target, line={"color": "#95A5A6", "width": 1, "dash": "dash"},
                  annotation={"text": f"target {k.target:g} %", "font": {"size": 11}}, annotation_position="bottom right")
    judul = f"Pangsa {label_ukuran(k.ukuran, k.angka).lower()} per {k.kategori}"
    if len(isi) < k.jumlah:
        judul += f"<br><sup>{len(isi)} teratas dari {format_angka(k.jumlah)}</sup>"
    # Label sumbu dipotong supaya nama panjang tidak memakan tinggi grafik; nama lengkapnya tetap ada di hover.
    label = [n if len(n) <= MAKS_LABEL else n[:MAKS_LABEL - 1].rstrip() + "…" for n in isi["kategori"]]
    fig.update_layout(title=judul, height=440, margin={"l": 10, "r": 10, "t": 70, "b": 36}, bargap=0.25,
                      xaxis={"type": "category", "tickmode": "array", "tickvals": list(isi["kategori"]),
                             "ticktext": label, "title": k.kategori},
                      yaxis={"range": [0, 105], "ticksuffix": " %", "title": "Pangsa dari total"})
    if template:
        fig.update_layout(template=template)
    return fig


def deskripsi(k: Konsentrasi) -> str:
    """Isi diagram Pareto dalam kalimat untuk pembaca layar."""
    atas = k.tabel.head(3)
    sebut = ", ".join(f"{b.kategori} {format_pangsa(b.pangsa)}" for b in atas.itertuples())
    return (f"Grafik batang pangsa {format_angka(min(k.jumlah, MAKS_BATANG))} {k.kategori} dengan garis kumulatif. "
            f"Teratas: {sebut}. Garisnya melewati target {k.target:g} % di {k.kategori} ke-{k.kunci}.")


def csv_konsentrasi(k: Konsentrasi) -> str:
    """Semua kategori sebagai CSV dengan angka mentah (titik desimal), urut dari yang terbesar."""
    return k.tabel.rename(columns={"kategori": k.kategori}).to_csv(index=False)


def bawaan(df: pd.DataFrame) -> tuple[str, str, str | None]:
    """``(kategori, ukuran, angka)`` awal, sama dengan yang dipakai klasemen."""
    return klasemen.bawaan(df)


def muat_berkas_konsentrasi(folder: Path = FOLDER_DATA) -> dict[str, pd.DataFrame]:
    """Berkas data di ``folder`` yang punya kolom kategori, dipetakan dari jalur relatifnya."""
    return klasemen.muat_berkas_kategori(folder)


def main(argv: list[str] | None = None) -> int:
    """``python -m src.konsentrasi [berkas [kategori [angka]]] [--target persen]``. Tanpa ``angka`` yang dihitung adalah
    ukuran bawaan berkasnya, atau jumlah baris kalau kategorinya dipilih sendiri."""
    pengurai = argparse.ArgumentParser(prog="python -m src.konsentrasi", description="Konsentrasi satu berkas data.")
    pengurai.add_argument("berkas", nargs="?", default=BERKAS_CONTOH)
    pengurai.add_argument("kategori", nargs="?")
    pengurai.add_argument("angka", nargs="?")
    pengurai.add_argument("--target", type=float, default=TARGET, help="pangsa kumulatif yang dikejar, dalam persen")
    arg = pengurai.parse_args(argv)
    berkas = arg.berkas.removeprefix("data/")
    tabel = muat_tabel(FOLDER_DATA / berkas)
    if tabel is None:
        print(f"Gagal: berkas {berkas!r} tidak bisa dibaca sebagai tabel", file=sys.stderr)
        return 1
    try:
        kategori, ukuran, angka = bawaan(tabel)
        if arg.kategori:
            if arg.kategori not in tabel.columns:
                raise ValueError(f"kolom {arg.kategori!r} tidak ada; kolom kategori: {klasemen.kolom_kategori(tabel)}")
            kategori, ukuran, angka = arg.kategori, TOTAL if arg.angka else BARIS, arg.angka
        hasil = hitung(tabel, kategori, ukuran, angka, arg.target)
    except ValueError as e:
        print(f"Gagal: {e}", file=sys.stderr)
        return 1
    print(f"{JUDUL} {berkas}")
    print(teks_ringkasan(hasil))
    print(pd.DataFrame(tabel_kunci(hasil)).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
