"""Cara mengutip aplikasi ini beserta sumber datanya.

APA: metadata proyek dan daftar sumber data di satu tempat, plus fungsi murni yang mengubahnya menjadi kutipan
gaya APA, entri BibTeX, berkas .bib, dan isi CITATION.cff. MENGAPA: siapa pun yang memakai angka atau grafik dari
aplikasi ini bisa menyebut sumber aslinya dengan benar, dan GitHub otomatis menampilkan tombol "Cite this
repository" dari CITATION.cff.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

JUDUL = "📚 Cara mengutip"
GAYA = ("APA", "BibTeX")
WIB = ZoneInfo("Asia/Jakarta")
BULAN = ("Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober",
         "November", "Desember")
PENGANTAR = ("Memakai angka atau grafik dari aplikasi ini untuk tulisan, presentasi, atau laporan? Sebutkan "
             "aplikasinya, dan yang lebih penting, sumber data aslinya. Pilih gaya kutipan lalu salin teks di bawah.")
PESAN_CFF = ("If you use this app, its code, or its numbers, please cite it as below and credit the original "
             "data sources listed in references.")


@dataclass(frozen=True)
class Proyek:
    judul: str
    ringkasan: str
    repo: str
    aplikasi: str
    tahun: int
    rilis: str
    penulis: str = "Avalon2222"
    lisensi: str = "MIT"
    kata_kunci: tuple[str, ...] = ()


@dataclass(frozen=True)
class Sumber:
    kunci: str
    judul: str
    penerbit: str
    url: str
    tahun: int | None = None
    lisensi: str = ""
    jenis: str = "Dataset"


PROYEK = Proyek(
    judul="Who Watches Indonesia",
    ringkasan=(
        "Look up. Someone is already looking down. Peta live satelit di atas Indonesia: satelit Indonesia vs "
        "asing, siapa yang paling sering mengintai, dan jam berapa. Python · sgp4 · Plotly · Streamlit"
    ),
    repo="https://github.com/Avalon2222/who-watches-indonesia",
    aplikasi="https://who-watches-indonesia.streamlit.app",
    tahun=2026,
    rilis="2026-11-02",
    kata_kunci=(
        "defense",
        "geospatial",
        "indonesia",
        "open-data",
        "orbital-mechanics",
        "plotly",
        "python",
        "satellite",
    ),
)

SUMBER: tuple[Sumber, ...] = (
    Sumber(
        "celestrak",
        "CelesTrak GP element sets, grup active",
        "CelesTrak",
        "https://celestrak.org/NORAD/elements/",
        lisensi="Bebas dengan atribusi CelesTrak",
        jenis="Dataset",
    ),
    Sumber(
        "gcat",
        "General Catalog of Artificial Space Objects (GCAT)",
        "Jonathan C. McDowell",
        "https://planet4589.org/space/gcat/",
        lisensi="CC BY 4.0",
        jenis="Dataset",
    ),
)


def hari_ini() -> date:
    """Tanggal hari ini menurut WIB (server Streamlit Cloud berjalan dalam UTC)."""
    return datetime.now(WIB).date()


def tanggal_panjang(tgl: date) -> str:
    """``date(2026, 12, 8)`` -> ``"8 Desember 2026"``."""
    return f"{tgl.day} {BULAN[tgl.month - 1]} {tgl.year}"


def buat_kunci(teks: str, tahun: int | None = None) -> str:
    """Kunci BibTeX: huruf kecil ASCII tanpa spasi dan tanda baca, ditambah tahun bila ada."""
    ascii_saja = unicodedata.normalize("NFKD", teks).encode("ascii", "ignore").decode()
    dasar = re.sub(r"[^a-z0-9]+", "", ascii_saja.lower()) or "sumber"
    return f"{dasar}{tahun}" if tahun else dasar


_KHUSUS_BIBTEX = {
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "&": r"\&", "%": r"\%", "$": r"\$",
    "#": r"\#", "_": r"\_", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
}


def escape_bibtex(teks: str) -> str:
    """Lindungi karakter khusus LaTeX agar entri BibTeX tetap bisa dikompilasi."""
    return "".join(_KHUSUS_BIBTEX.get(c, c) for c in teks)


def _titik(teks: str) -> str:
    teks = teks.strip()
    return teks if teks.endswith((".", "?", "!")) else f"{teks}."


def _tahun_apa(tahun: int | None) -> str:
    return str(tahun) if tahun else "t.t."  # t.t. = tanpa tahun


def _cek_gaya(gaya: str) -> str:
    if gaya not in GAYA:
        raise ValueError(f"Gaya kutipan tidak dikenal: {gaya!r}. Pilihan: {', '.join(GAYA)}")
    return gaya


def apa_sumber(sumber: Sumber, diakses: date | None = None) -> str:
    """Kutipan gaya APA (versi Indonesia) untuk satu sumber data."""
    teks = f"{_titik(sumber.penerbit)} ({_tahun_apa(sumber.tahun)}). {_titik(f'{sumber.judul} [{sumber.jenis}]')}"
    if diakses:
        return f"{teks} Diakses {tanggal_panjang(diakses)}, dari {sumber.url}"
    return f"{teks} {sumber.url}"


def apa_proyek(diakses: date | None = None, proyek: Proyek | None = None) -> str:
    """Kutipan gaya APA untuk aplikasi ini sendiri (kode di GitHub + aplikasi web)."""
    p = proyek or PROYEK
    teks = (f"{_titik(p.penulis)} ({p.tahun}). {_titik(f'{p.judul} [Perangkat lunak]')} GitHub. {p.repo}. "
            f"Aplikasi web: {p.aplikasi}")
    return f"{teks} (diakses {tanggal_panjang(diakses)})." if diakses else f"{teks}."


def _entri_bibtex(kunci: str, kolom: list[tuple[str, str]]) -> str:
    isi = ",\n".join(f"  {nama} = {{{nilai}}}" for nama, nilai in kolom)
    return f"@misc{{{kunci},\n{isi}\n}}"


def bibtex_sumber(sumber: Sumber, diakses: date | None = None) -> str:
    """Entri BibTeX ``@misc`` untuk satu sumber data. Penerbit lembaga dibungkus kurung ganda."""
    kolom = [("author", f"{{{escape_bibtex(sumber.penerbit)}}}"), ("title", escape_bibtex(sumber.judul))]
    if sumber.tahun:
        kolom.append(("year", str(sumber.tahun)))
    kolom.append(("howpublished", f"\\url{{{sumber.url}}}"))
    catatan = [escape_bibtex(sumber.jenis)]
    if sumber.lisensi:
        catatan.append(f"Lisensi: {escape_bibtex(sumber.lisensi)}")
    if diakses:
        catatan.append(f"Diakses {diakses.isoformat()}")
    kolom.append(("note", ". ".join(catatan)))
    return _entri_bibtex(sumber.kunci, kolom)


def bibtex_proyek(diakses: date | None = None, proyek: Proyek | None = None) -> str:
    """Entri BibTeX untuk aplikasi ini sendiri."""
    p = proyek or PROYEK
    catatan = f"Perangkat lunak, lisensi {escape_bibtex(p.lisensi)}. Aplikasi web: \\url{{{p.aplikasi}}}"
    if diakses:
        catatan += f". Diakses {diakses.isoformat()}"
    return _entri_bibtex(buat_kunci(p.judul, p.tahun), [
        ("author", escape_bibtex(p.penulis)),
        ("title", escape_bibtex(p.judul)),
        ("year", str(p.tahun)),
        ("howpublished", f"\\url{{{p.repo}}}"),
        ("note", catatan),
    ])


def sitasi_proyek(gaya: str = "APA", diakses: date | None = None) -> str:
    """Kutipan aplikasi ini dalam gaya yang dipilih."""
    return apa_proyek(diakses) if _cek_gaya(gaya) == "APA" else bibtex_proyek(diakses)


def sitasi_sumber(gaya: str = "APA", diakses: date | None = None, sumber: tuple[Sumber, ...] | None = None) -> str:
    """Kutipan semua sumber data, satu per paragraf, dalam gaya yang dipilih."""
    fungsi = apa_sumber if _cek_gaya(gaya) == "APA" else bibtex_sumber
    return "\n\n".join(fungsi(s, diakses) for s in (SUMBER if sumber is None else sumber))


def bahasa_kode(gaya: str) -> str | None:
    """Bahasa penyorotan untuk ``st.code``: BibTeX disorot, APA tampil sebagai teks biasa."""
    return "bibtex" if _cek_gaya(gaya) == "BibTeX" else None


def berkas_bib(diakses: date | None = None) -> str:
    """Isi berkas ``.bib`` siap unduh: aplikasi ini lalu seluruh sumber datanya."""
    kepala = f"% Kutipan {PROYEK.judul} dan sumber datanya ({PROYEK.repo})"
    bagian = [kepala, bibtex_proyek(diakses), sitasi_sumber("BibTeX", diakses)]
    return "\n\n".join(bagian) + "\n"


def nama_berkas_bib() -> str:
    """Nama berkas unduhan, diambil dari nama repo: ``sitasi_<repo>.bib``."""
    return f"sitasi_{PROYEK.repo.rstrip('/').rsplit('/', 1)[-1]}.bib"


def tabel_sumber(sumber: tuple[Sumber, ...] | None = None) -> list[dict[str, str]]:
    """Baris tabel ringkas sumber data untuk ``st.dataframe``."""
    return [
        {
            "Sumber": s.judul,
            "Penerbit": s.penerbit,
            "Jenis": s.jenis,
            "Tahun": str(s.tahun) if s.tahun else "–",
            "Lisensi": s.lisensi or "Lihat situs sumber",
            "Tautan": s.url,
        }
        for s in (SUMBER if sumber is None else sumber)
    ]


def periksa_sumber(sumber: tuple[Sumber, ...] | None = None) -> list[str]:
    """Daftar masalah pada metadata sumber (kosong berarti rapi)."""
    masalah: list[str] = []
    terlihat: set[str] = set()
    for s in SUMBER if sumber is None else sumber:
        if not re.fullmatch(r"[a-z0-9]+", s.kunci):
            masalah.append(f"kunci {s.kunci!r} harus huruf kecil/angka tanpa spasi")
        if s.kunci in terlihat:
            masalah.append(f"kunci {s.kunci!r} dipakai lebih dari sekali")
        terlihat.add(s.kunci)
        if not s.judul.strip() or not s.penerbit.strip():
            masalah.append(f"{s.kunci}: judul dan penerbit wajib diisi")
        if not re.match(r"https?://\S+$", s.url):
            masalah.append(f"{s.kunci}: tautan harus diawali http:// atau https://")
        if s.tahun is not None and not 1900 <= s.tahun <= 2100:
            masalah.append(f"{s.kunci}: tahun {s.tahun} di luar rentang wajar")
    return masalah


def _yaml(teks: str) -> str:
    """String YAML berkutip ganda yang aman untuk tanda kutip dan garis miring terbalik."""
    return '"' + teks.replace("\\", "\\\\").replace('"', '\\"') + '"'


def teks_cff(proyek: Proyek | None = None, sumber: tuple[Sumber, ...] | None = None) -> str:
    """Isi ``CITATION.cff`` (Citation File Format 1.2.0) yang dibaca GitHub untuk tombol *Cite this repository*."""
    p = proyek or PROYEK
    baris = [
        "cff-version: 1.2.0",
        f"message: {_yaml(PESAN_CFF)}",
        "type: software",
        f"title: {_yaml(p.judul)}",
        f"abstract: {_yaml(p.ringkasan)}",
        "authors:",
        f"  - alias: {_yaml(p.penulis)}",
        f"repository-code: {_yaml(p.repo)}",
        f"url: {_yaml(p.aplikasi)}",
        f"license: {p.lisensi}",
        f"date-released: {_yaml(p.rilis)}",
    ]
    if p.kata_kunci:
        baris.append("keywords:")
        baris += [f"  - {_yaml(k)}" for k in p.kata_kunci]
    daftar = SUMBER if sumber is None else sumber
    if daftar:
        baris.append("references:")
        for s in daftar:
            baris += [
                "  - type: data",
                f"    title: {_yaml(s.judul)}",
                "    authors:",
                f"      - name: {_yaml(s.penerbit)}",
                f"    url: {_yaml(s.url)}",
            ]
            if s.tahun:
                baris.append(f"    year: {s.tahun}")
    return "\n".join(baris) + "\n"
