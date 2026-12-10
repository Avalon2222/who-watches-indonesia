"""Cari di semua data: satu kotak pencarian untuk seluruh berkas tabel di folder ``data/``.

Aplikasi ini membawa banyak berkas CSV dan JSON, dan pertanyaan yang paling sering muncul sederhana:
"kata ini ada di berkas mana?". Modul ini memuat semua berkas tabel sebagai teks, mencari kata kunci di
setiap kolom tanpa peka huruf besar dan aksen, lalu merangkum berkas, kolom, dan contoh baris yang cocok.
Semua fungsi murni (tanpa Streamlit) supaya mudah dites; ``app.py`` cukup memanggil :func:`muat_semua`
sekali (di-cache) lalu :func:`cari` setiap kali kata kuncinya berubah.

Dari terminal::

    python -c "from src import pencarian; print(pencarian.tabel_hasil(pencarian.cari_di_data('Indonesia')))"
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd

from src.cuplikan import AKAR, FOLDER_DATA, WIB, daftar_berkas, ekstensi

JUDUL = "🔍 Cari di semua data"
PENGANTAR = (
    "Ketik kata atau angka, dan semua berkas CSV/JSON di folder `data/` diperiksa sekaligus. Hasilnya "
    "menunjukkan berkas, kolom, dan contoh baris yang cocok, jadi tidak perlu membuka berkas satu per satu."
)
CONTOH = "Indonesia"
MIN_PANJANG = 2
MAKS_CONTOH = 5
TERLALU_PENDEK = f"Ketik minimal {MIN_PANJANG} karakter."
EKSTENSI_TABEL = (".csv", ".csv.gz", ".json", ".geojson")
_AKSEN = re.compile(r"[̀-ͯ]")


def rapikan(teks: object) -> str:
    """Huruf kecil, tanpa aksen, spasi berlebih dipadatkan: ``"  JÁKARTA  Pusat"`` -> ``"jakarta pusat"``."""
    teks = unicodedata.normalize("NFKD", "" if teks is None else str(teks))
    return re.sub(r"\s+", " ", _AKSEN.sub("", teks)).strip().lower()


def rapikan_seri(seri: pd.Series) -> pd.Series:
    """Versi :func:`rapikan` untuk satu kolom sekaligus (vektor, jauh lebih cepat dari ``map``)."""
    return (
        seri.fillna("").astype(str)
        .str.normalize("NFKD")
        .str.replace(_AKSEN.pattern, "", regex=True)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
        .str.lower()
    )


def _teks(nilai: object) -> str:
    if nilai is None or (isinstance(nilai, float) and nilai != nilai):
        return ""
    if isinstance(nilai, (dict, list)):
        return json.dumps(nilai, ensure_ascii=False)
    return str(nilai)


def _tabel_dari_json(isi: object) -> pd.DataFrame | None:
    """GeoJSON -> properti tiap fitur; daftar objek -> satu baris per objek; bentuk lain bukan tabel."""
    if isinstance(isi, dict) and isi.get("type") == "FeatureCollection":
        baris = [fitur.get("properties") or {} for fitur in isi.get("features", []) if isinstance(fitur, dict)]
    elif isinstance(isi, list) and isi and all(isinstance(b, dict) for b in isi):
        baris = isi
    else:
        return None
    if not baris:
        return None
    return pd.DataFrame(baris).map(_teks)


def muat_tabel(path: Path) -> pd.DataFrame | None:
    """Baca satu berkas sebagai tabel teks (semua sel ``str``); ``None`` kalau bukan tabel atau rusak."""
    path = Path(path)
    eks = ekstensi(path.name)
    try:
        if eks in (".csv", ".csv.gz"):
            df = pd.read_csv(path, dtype=str, keep_default_na=False, on_bad_lines="skip")
        elif eks in (".json", ".geojson"):
            with open(path, encoding="utf-8") as f:
                df = _tabel_dari_json(json.load(f))
        else:
            return None
    except (OSError, ValueError, UnicodeDecodeError):
        # EmptyDataError, ParserError, dan JSONDecodeError semuanya turunan ValueError.
        return None
    if df is None or df.empty:
        return None
    df.columns = [str(k) for k in df.columns]
    return df


def muat_semua(folder: Path = FOLDER_DATA) -> dict[str, pd.DataFrame]:
    """Semua berkas tabel di ``folder`` (termasuk subfolder) sebagai ``{nama_relatif: DataFrame}``, urut nama."""
    folder = Path(folder)
    tabel: dict[str, pd.DataFrame] = {}
    for path in daftar_berkas(folder):
        df = muat_tabel(path)
        if df is not None:
            tabel[path.relative_to(folder).as_posix()] = df
    return tabel


@dataclass(frozen=True)
class Cocokan:
    """Hasil pencarian di satu berkas."""

    berkas: str
    total_baris: int
    baris_cocok: int
    #: (nama kolom, jumlah baris yang cocok di kolom itu), urut jumlah menurun lalu nama.
    kolom: tuple[tuple[str, int], ...]
    #: Beberapa baris pertama yang cocok, semua nilai sebagai teks.
    contoh: tuple[dict[str, str], ...]

    @property
    def nama_kolom(self) -> list[str]:
        return [nama for nama, _ in self.kolom]


def cari_tabel(df: pd.DataFrame, kata: str, berkas: str = "", maks_contoh: int = MAKS_CONTOH) -> Cocokan | None:
    """Cari ``kata`` di semua kolom ``df``; ``None`` kalau kata terlalu pendek atau tidak ada yang cocok."""
    kunci = rapikan(kata)
    if len(kunci) < MIN_PANJANG or df.empty:
        return None
    per_kolom: dict[str, int] = {}
    cocok_baris = pd.Series(False, index=df.index)
    for nama in df.columns:
        kena = rapikan_seri(df[nama]).str.contains(kunci, regex=False)
        jumlah = int(kena.sum())
        if jumlah:
            per_kolom[nama] = jumlah
            cocok_baris |= kena
    if not per_kolom:
        return None
    kolom = tuple(sorted(per_kolom.items(), key=lambda kv: (-kv[1], kv[0])))
    contoh = tuple({str(k): _teks(v) for k, v in b.items()}
                   for b in df[cocok_baris].head(max(0, maks_contoh)).to_dict("records"))
    return Cocokan(berkas, int(len(df)), int(cocok_baris.sum()), kolom, contoh)


def cari(tabel: dict[str, pd.DataFrame], kata: str, maks_contoh: int = MAKS_CONTOH) -> list[Cocokan]:
    """Cari di semua tabel; berkas dengan baris cocok terbanyak di atas, seri diurutkan menurut nama."""
    hasil = [c for nama, df in tabel.items() if (c := cari_tabel(df, kata, nama, maks_contoh)) is not None]
    return sorted(hasil, key=lambda c: (-c.baris_cocok, c.berkas))


def cari_di_data(kata: str, folder: Path = FOLDER_DATA, maks_contoh: int = MAKS_CONTOH) -> list[Cocokan]:
    """Jalan pintas tanpa cache: muat semua berkas di ``folder`` lalu cari."""
    return cari(muat_semua(folder), kata, maks_contoh)


def _angka(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def teks_ringkasan(hasil: list[Cocokan], kata: str, jumlah_berkas: int | None = None) -> str:
    """Satu kalimat untuk ditampilkan di atas tabel hasil."""
    if len(rapikan(kata)) < MIN_PANJANG:
        return TERLALU_PENDEK
    kata = kata.strip()
    cakupan = f" dari {jumlah_berkas} berkas data" if jumlah_berkas is not None else ""
    if not hasil:
        return f"Tidak ada baris yang memuat “{kata}”{cakupan}."
    baris = sum(c.baris_cocok for c in hasil)
    return f"Ditemukan {_angka(baris)} baris di {len(hasil)} berkas{cakupan} untuk “{kata}”."


def tabel_hasil(hasil: list[Cocokan]) -> list[dict]:
    """Satu baris per berkas untuk ``st.dataframe``."""
    return [
        {"Berkas": c.berkas, "Baris cocok": c.baris_cocok, "Total baris": c.total_baris,
         "Kolom cocok": ", ".join(c.nama_kolom)}
        for c in hasil
    ]


def sorot(teks: str, kata: str) -> str:
    """Tebalkan setiap kemunculan ``kata`` (tidak peka huruf besar) dengan penanda Markdown."""
    kunci = kata.strip()
    if not kunci:
        return teks
    return re.sub(re.escape(kunci), lambda m: f"**{m.group(0)}**", teks, flags=re.IGNORECASE)


def contoh_markdown(cocokan: Cocokan, kata: str) -> str:
    """Contoh baris satu berkas sebagai daftar Markdown; hanya kolom yang cocok yang ditampilkan."""
    judul = f"**`{cocokan.berkas}`** · {_angka(cocokan.baris_cocok)} dari {_angka(cocokan.total_baris)} baris"
    baris = []
    for contoh in cocokan.contoh:
        isi = " · ".join(f"{nama}: {sorot(contoh.get(nama, ''), kata)}" for nama in cocokan.nama_kolom)
        baris.append(f"- {isi}")
    return "\n".join([judul, *baris])
