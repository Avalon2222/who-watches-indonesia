"""Bandingkan dua periode: angka satu berkas data pada dua rentang waktu, berdampingan.

Hampir semua berkas di folder ``data/`` punya kolom waktu (tanggal, tahun, atau stempel waktu), dan pertanyaan
yang paling sering muncul juga sederhana: "dibanding periode sebelumnya, naik atau turun?". Modul ini mendeteksi
kolom waktu dan kolom angka, memotong data menjadi periode (tahun, bulan, minggu, atau hari) yang benar-benar
ada isinya, lalu meringkas jumlah baris serta total dan rata-rata tiap kolom angka untuk dua periode pilihan,
lengkap dengan selisih dan persentase perubahannya. Semua fungsi murni (tanpa Streamlit) supaya mudah dites;
``app.py`` cukup memanggil :func:`muat_berkas_waktu` sekali (di-cache) lalu :func:`bandingkan` setiap kali
pilihannya berubah.

Dari terminal::

    python -m src.dua_periode                                  # berkas contoh, dua periode terakhir
    python -m src.dua_periode data/berkas.csv kolom bulan 2026-10 2026-11
"""

from __future__ import annotations

import gzip
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.cuplikan import FOLDER_DATA, daftar_berkas, ekstensi

JUDUL = "📆 Bandingkan dua periode"
PENGANTAR = (
    "Pilih satu berkas data, kolom waktunya, dan satuan periode (tahun, bulan, minggu, atau hari). Dua periode "
    "lalu ditampilkan berdampingan: jumlah baris serta total dan rata-rata tiap kolom angka, dengan selisih dan "
    "persentase perubahannya. Bawaannya dua periode terakhir yang ada datanya."
)
TANPA_DATA = "Tidak ada berkas data dengan kolom waktu yang bisa dibandingkan."
BERKAS_CONTOH = "katalog_satelit.csv"
SATUAN = ("tahun", "bulan", "minggu", "hari", "jam")
BULAN = ("Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des")
MIN_COCOK = 0.8
MAKS_KOLOM_ANGKA = 8
METRIK_BARIS = "Jumlah baris"
_FREQ = {"tahun": "Y", "bulan": "M", "minggu": "W-SUN", "hari": "D", "jam": "h"}
_NAMA_TAHUN = re.compile(r"tahun|year|\bthn\b", re.IGNORECASE)
_NAMA_WAKTU = re.compile(r"waktu|time|epoch|tanggal|date|stamp", re.IGNORECASE)
_NAMA_KOORDINAT = re.compile(r"^(lat|lon|lng|latitude|longitude|lintang|bujur)(_.*)?$", re.IGNORECASE)
_NAMA_PENGENAL = re.compile(r"(^|_)(id|kode|imo|mmsi|norad|icao24|nomor|no|squawk|tinggi_blok|kuartal|tingkat)($|_)", re.IGNORECASE)
_POLA_TANGGAL = re.compile(r"^\s*(\d{4}-\d{1,2}(-\d{1,2})?|\d{1,2}[/-]\d{1,2}[/-]\d{4})")


@dataclass(frozen=True)
class Periode:
    """Satu periode yang ada isinya: kunci stabil (``2026-11``), label untuk manusia (``Nov 2026``), batasnya, dan jumlah baris."""

    kunci: str
    label: str
    awal: pd.Timestamp
    akhir: pd.Timestamp
    baris: int


@dataclass(frozen=True)
class Banding:
    """Satu metrik pada periode A dan B; ``selisih`` = B - A, ``persen`` relatif terhadap A (``None`` kalau A nol/kosong)."""

    metrik: str
    a: float | None
    b: float | None
    selisih: float | None
    persen: float | None


def _rasio(cocok: pd.Series) -> float:
    return float(cocok.mean()) if len(cocok) else 0.0


def jenis_kolom(seri: pd.Series, nama: str | None = None) -> str | None:
    """``"tahun"`` (angka 1800-2100 dengan nama berbau tahun), ``"epoch"`` (detik/milidetik Unix dengan nama berbau
    waktu), ``"tanggal"`` (teks tanggal ISO atau d/m/Y), atau ``None`` kalau bukan kolom waktu."""
    nama = str(seri.name if nama is None else nama)
    isi = seri.dropna()
    if isi.empty:
        return None
    angka = pd.to_numeric(isi, errors="coerce")
    if _rasio(angka.notna()) >= MIN_COCOK:
        angka = angka.dropna()
        if _NAMA_TAHUN.search(nama) and _rasio(angka.between(1800, 2100) & (angka == angka.round())) >= MIN_COCOK:
            return "tahun"
        if _NAMA_WAKTU.search(nama) and _rasio(angka.between(1e9, 2e9) | angka.between(1e12, 2e12)) >= MIN_COCOK:
            return "epoch"
        return None
    teks = isi.astype("string")
    if _rasio(teks.str.match(_POLA_TANGGAL.pattern)) < MIN_COCOK:
        return None
    return "tanggal" if _rasio(_ke_tanggal(teks).notna()) >= MIN_COCOK else None


def _ke_tanggal(teks: pd.Series) -> pd.Series:
    """Teks -> datetime UTC naif; bentuk ``d/m/Y`` (mayoritas bergaris miring) dibaca tanggal-dulu."""
    hari_dulu = _rasio(teks.dropna().str.contains("/", regex=False)) > 0.5
    waktu = pd.to_datetime(teks, errors="coerce", utc=True, format="mixed", dayfirst=hari_dulu)
    return waktu.dt.tz_localize(None)


def ke_waktu(seri: pd.Series, jenis: str) -> pd.Series:
    """Ubah kolom waktu menjadi ``datetime64`` naif (UTC); nilai yang tidak terbaca menjadi ``NaT``."""
    if jenis == "tahun":
        angka = pd.to_numeric(seri, errors="coerce").round()
        return pd.to_datetime(angka.astype("Int64").astype(str).replace("<NA>", None), format="%Y", errors="coerce")
    if jenis == "epoch":
        angka = pd.to_numeric(seri, errors="coerce")
        satuan = "ms" if angka.dropna().median() > 1e11 else "s"
        return pd.to_datetime(angka, unit=satuan, errors="coerce")
    return _ke_tanggal(seri.astype("string"))


def kolom_waktu(df: pd.DataFrame) -> dict[str, str]:
    """Semua kolom waktu di ``df`` beserta jenisnya, urut seperti di berkas."""
    hasil = {}
    for nama in df.columns:
        jenis = jenis_kolom(df[nama], str(nama))
        if jenis:
            hasil[str(nama)] = jenis
    return hasil


def kolom_angka(df: pd.DataFrame, kecuali: tuple[str, ...] | list[str] = ()) -> list[str]:
    """Kolom yang hampir seluruhnya angka dan layak dijumlahkan: tanpa kolom waktu, koordinat, pengenal
    (id, kode, IMO, MMSI, ...), dan ``kecuali``; paling banyak :data:`MAKS_KOLOM_ANGKA` supaya tabelnya tetap terbaca."""
    waktu = kolom_waktu(df)
    hasil = []
    for nama in df.columns:
        nama = str(nama)
        if (nama in waktu or nama in kecuali or _NAMA_KOORDINAT.match(nama) or _NAMA_TAHUN.search(nama)
                or _NAMA_PENGENAL.search(nama)):
            continue
        isi = df[nama].dropna()
        if isi.empty or pd.api.types.is_bool_dtype(isi):
            continue
        if _rasio(pd.to_numeric(isi, errors="coerce").notna()) >= MIN_COCOK:
            hasil.append(nama)
        if len(hasil) >= MAKS_KOLOM_ANGKA:
            break
    return hasil


def satuan_bawaan(waktu: pd.Series, jenis: str = "tanggal") -> str:
    """Satuan periode yang paling masuk akal untuk rentang datanya: tahun (>3 tahun atau kolom tahun), bulan (>60 hari),
    minggu (>14 hari), hari (>2 hari), selain itu jam."""
    if jenis == "tahun":
        return "tahun"
    isi = waktu.dropna()
    if isi.empty:
        return "hari"
    rentang = isi.max() - isi.min()
    if rentang.days > 3 * 365:
        return "tahun"
    if rentang.days > 60:
        return "bulan"
    if rentang.days > 14:
        return "minggu"
    if rentang > pd.Timedelta(days=2):
        return "hari"
    return "jam"


def _tanggal(t: pd.Timestamp) -> str:
    return f"{t.day} {BULAN[t.month - 1]} {t.year}"


def label_periode(p: pd.Period, satuan: str) -> str:
    """``2026`` · ``Nov 2026`` · ``30 Nov–6 Des 2026`` · ``5 Des 2026`` · ``5 Des 2026 14:00``."""
    awal, akhir = p.start_time, p.end_time
    if satuan == "jam":
        return f"{_tanggal(awal)} {awal:%H:%M}"
    if satuan == "tahun":
        return str(awal.year)
    if satuan == "bulan":
        return f"{BULAN[awal.month - 1]} {awal.year}"
    if satuan == "minggu":
        if awal.year != akhir.year:
            return f"{_tanggal(awal)}–{_tanggal(akhir)}"
        kiri = f"{awal.day} {BULAN[awal.month - 1]}" if awal.month != akhir.month else str(awal.day)
        return f"{kiri}–{_tanggal(akhir)}"
    return _tanggal(awal)


def daftar_periode(waktu: pd.Series, satuan: str) -> list[Periode]:
    """Periode yang benar-benar ada barisnya, urut dari yang paling lama."""
    if satuan not in _FREQ:
        raise ValueError(f"satuan harus salah satu dari {SATUAN}, bukan {satuan!r}")
    isi = waktu.dropna()
    if isi.empty:
        return []
    hitung = isi.dt.to_period(_FREQ[satuan]).value_counts().sort_index()
    return [
        Periode(str(p), label_periode(p, satuan), p.start_time, p.end_time, int(n))
        for p, n in hitung.items()
    ]


def periode_bawaan(daftar: list[Periode]) -> tuple[Periode, Periode] | None:
    """Dua periode terakhir (A = sebelumnya, B = terbaru); satu periode dibanding dirinya sendiri kalau hanya ada satu."""
    if not daftar:
        return None
    if len(daftar) == 1:
        return daftar[0], daftar[0]
    return daftar[-2], daftar[-1]


def cari_periode(daftar: list[Periode], kunci_atau_label: str) -> Periode | None:
    """Ambil periode dari kunci (``2026-11``) atau labelnya (``Nov 2026``)."""
    for p in daftar:
        if kunci_atau_label in (p.kunci, p.label):
            return p
    return None


def potong(df: pd.DataFrame, waktu: pd.Series, periode: Periode) -> pd.DataFrame:
    """Baris ``df`` yang waktunya jatuh di dalam ``periode`` (batas awal dan akhir ikut)."""
    return df[(waktu >= periode.awal) & (waktu <= periode.akhir)]


def ringkas(df: pd.DataFrame, waktu: pd.Series, periode: Periode, kolom: list[str]) -> dict:
    """``{"baris": n, "total": {kolom: jumlah}, "rata": {kolom: rata-rata atau None}}`` untuk satu periode."""
    bagian = potong(df, waktu, periode)
    total, rata = {}, {}
    for nama in kolom:
        angka = pd.to_numeric(bagian[nama], errors="coerce").dropna()
        total[nama] = float(angka.sum()) if len(angka) else 0.0
        rata[nama] = float(angka.mean()) if len(angka) else None
    return {"baris": int(len(bagian)), "total": total, "rata": rata}


def persen_perubahan(a: float | None, b: float | None) -> float | None:
    """Perubahan B relatif terhadap A dalam persen; ``None`` kalau A nol atau salah satunya kosong."""
    if a is None or b is None or a == 0:
        return None
    return (b - a) / abs(a) * 100


def _banding(metrik: str, a: float | None, b: float | None) -> Banding:
    selisih = None if a is None or b is None else b - a
    return Banding(metrik, a, b, selisih, persen_perubahan(a, b))


def bandingkan(df: pd.DataFrame, nama_waktu: str, a: Periode, b: Periode, kolom: list[str] | None = None) -> list[Banding]:
    """Jumlah baris lalu total dan rata-rata tiap kolom angka pada periode A dan B, urutan tetap."""
    jenis = jenis_kolom(df[nama_waktu], nama_waktu)
    if jenis is None:
        raise ValueError(f"kolom {nama_waktu!r} bukan kolom waktu")
    waktu = ke_waktu(df[nama_waktu], jenis)
    if kolom is None:
        kolom = kolom_angka(df, kecuali=(nama_waktu,))
    ra, rb = ringkas(df, waktu, a, kolom), ringkas(df, waktu, b, kolom)
    hasil = [_banding(METRIK_BARIS, ra["baris"], rb["baris"])]
    for nama in kolom:
        hasil.append(_banding(f"Total {nama}", ra["total"][nama], rb["total"][nama]))
        hasil.append(_banding(f"Rata-rata {nama}", ra["rata"][nama], rb["rata"][nama]))
    return hasil


def format_angka(nilai: float | None) -> str:
    """Gaya Indonesia: ``1.234.567`` untuk bilangan bulat, ``1.234,57`` untuk pecahan, ``–`` untuk kosong."""
    if nilai is None or nilai != nilai:
        return "–"
    teks = f"{nilai:,.0f}" if float(nilai).is_integer() else f"{nilai:,.2f}"
    return teks.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def format_persen(persen: float | None) -> str:
    """``+12,5 %`` · ``-3,0 %`` · ``0,0 %`` · ``–`` kalau tidak bisa dihitung."""
    if persen is None or persen != persen:
        return "–"
    tanda = "+" if persen > 0 else ""
    return f"{tanda}{persen:.1f} %".replace(".", ",")


def teks_selisih(selisih: float | None) -> str:
    """Selisih bertanda: ``+1.200`` · ``-3,5`` · ``0`` · ``–`` kalau kosong."""
    if selisih is None or selisih != selisih:
        return "–"
    return ("+" if selisih > 0 else "") + format_angka(selisih)


def tabel_banding(baris: list[Banding], label_a: str, label_b: str) -> list[dict]:
    """Baris tabel siap tampil: Metrik, A, B, Selisih, Perubahan (%) sebagai teks berformat."""
    return [
        {
            "Metrik": r.metrik,
            f"A: {label_a}": format_angka(r.a),
            f"B: {label_b}": format_angka(r.b),
            "Selisih": teks_selisih(r.selisih),
            "Perubahan (%)": format_persen(r.persen),
        }
        for r in baris
    ]


def hitung_arah(baris: list[Banding]) -> dict[str, int]:
    """Berapa metrik (selain jumlah baris) yang naik, turun, dan tetap dari A ke B."""
    arah = {"naik": 0, "turun": 0, "tetap": 0}
    for r in baris:
        if r.metrik == METRIK_BARIS or r.selisih is None:
            continue
        arah["naik" if r.selisih > 0 else "turun" if r.selisih < 0 else "tetap"] += 1
    return arah


def teks_ringkasan(baris: list[Banding], label_a: str, label_b: str) -> str:
    """Satu kalimat: ``Nov 2026 → Des 2026: 120 → 150 baris (+25,0 %); 3 metrik naik, 1 turun, 0 tetap.``"""
    utama = baris[0] if baris else _banding(METRIK_BARIS, 0, 0)
    arah = hitung_arah(baris)
    return (
        f"{label_a} → {label_b}: {format_angka(utama.a)} → {format_angka(utama.b)} baris "
        f"({format_persen(utama.persen)}); {arah['naik']} metrik naik, {arah['turun']} turun, {arah['tetap']} tetap."
    )


def _tabel_dari_json(isi: object) -> pd.DataFrame | None:
    """GeoJSON -> properti fitur; daftar objek -> satu baris per objek; objek lain -> daftar objek pertama di dalamnya."""
    if isinstance(isi, dict) and isi.get("type") == "FeatureCollection":
        baris = [f.get("properties") or {} for f in isi.get("features", []) if isinstance(f, dict)]
        return pd.DataFrame(baris) if baris else None
    if isinstance(isi, list):
        baris = [b for b in isi if isinstance(b, dict)]
        return pd.DataFrame(baris) if baris and len(baris) == len(isi) else None
    if isinstance(isi, dict):
        for nilai in isi.values():
            tabel = _tabel_dari_json(nilai) if isinstance(nilai, (dict, list)) else None
            if tabel is not None:
                return tabel
    return None


def _baris_komentar(path: Path) -> int:
    """Jumlah baris ``#`` di awal berkas CSV (catatan sumber), supaya tajuk aslinya yang dipakai."""
    buka = gzip.open if path.name.lower().endswith(".gz") else open
    n = 0
    with buka(path, "rt", encoding="utf-8", errors="replace") as f:
        for baris in f:
            if not baris.startswith("#"):
                break
            n += 1
    return n


def muat_tabel(path: Path) -> pd.DataFrame | None:
    """Baca satu berkas CSV/CSV.gz/JSON/GeoJSON sebagai tabel; ``None`` kalau bukan tabel atau rusak."""
    path = Path(path)
    eks = ekstensi(path.name)
    try:
        if eks in (".csv", ".csv.gz"):
            tabel = pd.read_csv(path, low_memory=False, skiprows=_baris_komentar(path))
        elif eks in (".json", ".geojson"):
            with open(path, encoding="utf-8") as f:
                tabel = _tabel_dari_json(json.load(f))
        else:
            return None
    except (OSError, ValueError, pd.errors.ParserError):
        return None
    if tabel is None or tabel.empty or not len(tabel.columns):
        return None
    tabel.columns = [str(k) for k in tabel.columns]
    return tabel


def muat_berkas_waktu(folder: Path = FOLDER_DATA) -> dict[str, pd.DataFrame]:
    """Semua berkas data di ``folder`` yang punya kolom waktu, dipetakan dari jalur relatifnya (urut nama)."""
    folder = Path(folder)
    hasil = {}
    for path in daftar_berkas(folder):
        tabel = muat_tabel(path)
        if tabel is not None and kolom_waktu(tabel):
            hasil[path.relative_to(folder).as_posix()] = tabel
    return hasil


def bandingkan_berkas(
    berkas: str = BERKAS_CONTOH,
    nama_waktu: str | None = None,
    satuan: str | None = None,
    kunci_a: str | None = None,
    kunci_b: str | None = None,
    folder: Path = FOLDER_DATA,
) -> tuple[Periode, Periode, list[Banding]]:
    """Jalan pintas untuk terminal dan tes: pilih berkas, kolom (bawaan: kolom waktu pertama), satuan, dan dua periode."""
    tabel = muat_tabel(Path(folder) / berkas)
    if tabel is None:
        raise FileNotFoundError(f"berkas {berkas!r} tidak bisa dibaca sebagai tabel")
    jenis = kolom_waktu(tabel)
    if not jenis:
        raise ValueError(f"berkas {berkas!r} tidak punya kolom waktu")
    nama_waktu = nama_waktu or next(iter(jenis))
    waktu = ke_waktu(tabel[nama_waktu], jenis[nama_waktu])
    satuan = satuan or satuan_bawaan(waktu, jenis[nama_waktu])
    daftar = daftar_periode(waktu, satuan)
    bawaan = periode_bawaan(daftar)
    if bawaan is None:
        raise ValueError(f"kolom {nama_waktu!r} tidak punya nilai waktu yang terbaca")
    a = cari_periode(daftar, kunci_a) if kunci_a else bawaan[0]
    b = cari_periode(daftar, kunci_b) if kunci_b else bawaan[1]
    if a is None or b is None:
        raise ValueError(f"periode tidak ditemukan; yang ada: {[p.kunci for p in daftar]}")
    return a, b, bandingkan(tabel, nama_waktu, a, b)






def main(argv: list[str] | None = None) -> int:
    """``python -m src.dua_periode [berkas [kolom [satuan [periode_a periode_b]]]]``: cetak tabel perbandingan."""
    arg = list(sys.argv[1:] if argv is None else argv)
    berkas = arg[0] if arg else BERKAS_CONTOH
    if berkas.startswith("data/"):
        berkas = berkas[len("data/"):]
    try:
        a, b, baris = bandingkan_berkas(
            berkas, arg[1] if len(arg) > 1 else None, arg[2] if len(arg) > 2 else None,
            arg[3] if len(arg) > 3 else None, arg[4] if len(arg) > 4 else None,
        )
    except (FileNotFoundError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
    print(f"{berkas}: {teks_ringkasan(baris, a.label, b.label)}")
    print(pd.DataFrame(tabel_banding(baris, a.label, b.label)).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
