"""Laporan dan pemeriksaan kualitas katalog satelit.

Fungsi murni (tanpa Streamlit) supaya mudah diuji: memeriksa kesehatan tabel satelit aktif, menyusun laporan
Markdown dari hasil lintasan, dan membuat teks ringkas yang siap dibagikan.
"""
from __future__ import annotations

import pandas as pd

from src import ringkasan


def cek_kualitas(df: pd.DataFrame, sekarang: pd.Timestamp | None = None) -> pd.DataFrame:
    """Pemeriksaan kualitas tabel satelit aktif: kolom pemeriksaan, nilai, status ("ok" / "perhatian")."""
    baris: list[tuple[str, str, str]] = []

    def catat(nama: str, nilai: int | float | str, bermasalah: bool) -> None:
        baris.append((nama, str(nilai), "perhatian" if bermasalah else "ok"))

    catat("Jumlah satelit", len(df), len(df) == 0)
    if df.empty:
        return pd.DataFrame(baris, columns=["pemeriksaan", "nilai", "status"])

    dobel = int(df["norad"].duplicated().sum())
    catat("NORAD ganda", dobel, dobel > 0)

    nama_kosong = int(df["nama"].fillna("").astype(str).str.strip().eq("").sum())
    catat("Nama kosong", nama_kosong, nama_kosong > 0)

    inklinasi = pd.to_numeric(df["inklinasi_deg"], errors="coerce")
    inklinasi_aneh = int((inklinasi.isna() | (inklinasi < 0) | (inklinasi > 180)).sum())
    catat("Inklinasi kosong atau di luar 0–180°", inklinasi_aneh, inklinasi_aneh > 0)

    periode = pd.to_numeric(df["periode_menit"], errors="coerce")
    periode_aneh = int((periode.isna() | (periode <= 0)).sum())
    catat("Periode orbit kosong atau ≤ 0", periode_aneh, periode_aneh > 0)

    epoch = pd.to_datetime(df["epoch"], errors="coerce", utc=True)
    acuan = pd.Timestamp.now(tz="UTC") if sekarang is None else pd.Timestamp(sekarang)
    acuan = acuan.tz_localize("UTC") if acuan.tzinfo is None else acuan.tz_convert("UTC")
    tua = int((epoch < acuan - pd.Timedelta(days=30)).sum())
    catat("TLE lebih tua dari 30 hari", f"{tua} ({tua / len(df) * 100:.0f}%)", tua / len(df) > 0.1)

    if "kelompok" in df.columns:
        belum = int((df["kelompok"] == "Belum terkatalog").sum())
        catat("Belum terkatalog di GCAT", f"{belum} ({belum / len(df) * 100:.0f}%)", belum / len(df) > 0.2)

    return pd.DataFrame(baris, columns=["pemeriksaan", "nilai", "status"])


def laporan_markdown(df_lewat: pd.DataFrame, jam: float, n_teratas: int = 5) -> str:
    """Laporan Markdown: angka utama lintasan, negara dan kelompok teratas, satelit paling sering lewat."""
    baris = [f"# Who Watches Indonesia: lintasan satelit pengamat dalam {jam:g} jam", ""]
    if df_lewat.empty:
        baris.append("_Tidak ada satelit yang melintas sesuai filter._")
        return "\n".join(baris)
    total = int(df_lewat["jumlah_lintasan"].sum())
    asing = df_lewat[df_lewat["kelompok"] != "Indonesia"]
    baris += [
        f"- Satelit melintas: **{len(df_lewat):,}** dengan **{total:,}** lintasan",
        f"- Satelit asing: **{len(asing):,}**; satelit Indonesia: **{len(df_lewat) - len(asing):,}**",
    ]
    for kalimat in ringkasan.temuan_cepat(df_lewat, jam):
        baris.append(f"- {kalimat}")
    negara = df_lewat.groupby("negara")["jumlah_lintasan"].agg(["count", "sum"]).sort_values("sum", ascending=False, kind="mergesort").head(n_teratas)
    baris += ["", "## Negara teratas", "", "| Negara | Satelit | Lintasan |", "|---|---|---|"]
    baris += [f"| {nama} | {int(r['count'])} | {int(r['sum'])} |" for nama, r in negara.iterrows()]
    kelompok = df_lewat.groupby("kelompok")["jumlah_lintasan"].agg(["count", "sum"]).sort_values("sum", ascending=False, kind="mergesort")
    baris += ["", "## Per kelompok", "", "| Kelompok | Satelit | Lintasan |", "|---|---|---|"]
    baris += [f"| {nama} | {int(r['count'])} | {int(r['sum'])} |" for nama, r in kelompok.iterrows()]
    if "nama" in df_lewat.columns:
        sering = df_lewat.sort_values(["jumlah_lintasan", "nama"], ascending=[False, True], kind="mergesort").head(n_teratas)
        baris += ["", "## Paling sering melintas", "", "| Satelit | Negara | Misi | Lintasan |", "|---|---|---|---|"]
        baris += [f"| {s.nama} | {s.negara} | {s.misi} | {int(s.jumlah_lintasan)} |" for s in sering.itertuples()]
    baris += ["", "_Sumber: TLE CelesTrak dan katalog GCAT; propagasi SGP4 di Who Watches Indonesia._"]
    return "\n".join(baris)


def teks_bagikan(df_lewat: pd.DataFrame, jam: float, batas: int = 280) -> str:
    """Satu paragraf pendek (maks. `batas` karakter) yang merangkum lintasan saat ini, siap ditempel ke media sosial."""
    if df_lewat.empty:
        return f"Who Watches Indonesia: tidak ada satelit pengamat yang melintas dalam {jam:g} jam sesuai filter."
    asing = df_lewat[df_lewat["kelompok"] != "Indonesia"]
    total = int(df_lewat["jumlah_lintasan"].sum())
    teks = f"Who Watches Indonesia: {len(df_lewat):,} satelit pengamat melintas di atas Indonesia dalam {jam:g} jam ({total:,} lintasan)"
    if not asing.empty:
        per_negara = asing.groupby("negara")["jumlah_lintasan"].sum().sort_values(ascending=False, kind="mergesort")
        militer = int((asing["operator"] == "Militer").sum())
        teks += f", {len(asing):,} di antaranya asing dan {militer} milik militer. Terbanyak: {per_negara.index[0]}"
    teks += ". #satelit #OSINT"
    if len(teks) > batas:
        teks = teks[: batas - 1].rstrip() + "…"
    return teks
