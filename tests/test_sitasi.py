"""Tes kutipan: format APA dan BibTeX, kunci unik, pemeriksaan metadata, dan isi CITATION.cff."""
import re
from datetime import date
from pathlib import Path

import pytest

from src import sitasi
from src.sitasi import Proyek, Sumber

AKSES = date(2026, 12, 8)
CONTOH = Sumber("contoh2025", "Data #1 & 50% hal_baru", "Lembaga Contoh", "https://contoh.org/data", 2025,
                "CC BY 4.0")
TANPA_TAHUN = Sumber("tanpatahun", "Katalog", "J. C. Penulis.", "https://contoh.org/katalog", jenis="API data")


def kurung_seimbang(teks: str) -> bool:
    tingkat = 0
    for c in re.sub(r"\\[{}]", "", teks):
        tingkat += {"{": 1, "}": -1}.get(c, 0)
        if tingkat < 0:
            return False
    return tingkat == 0


def test_metadata_sumber_rapi():
    assert sitasi.SUMBER
    assert sitasi.periksa_sumber() == []


def test_periksa_sumber_menangkap_kesalahan():
    buruk = (
        Sumber("Kunci Salah", "", "X", "ftp://contoh", 1800),
        Sumber("dobel", "A", "B", "https://a.org"),
        Sumber("dobel", "A", "B", "https://b.org"),
    )
    teks = " | ".join(sitasi.periksa_sumber(buruk))
    for potongan in ("huruf kecil", "wajib diisi", "http", "rentang wajar", "lebih dari sekali"):
        assert potongan in teks


def test_buat_kunci_ascii_tanpa_spasi():
    assert sitasi.buat_kunci("Badan Pusat Statistik", 2025) == "badanpusatstatistik2025"
    assert sitasi.buat_kunci("Pérez & Co.") == "perezco"
    assert sitasi.buat_kunci("!!!") == "sumber"


def test_escape_bibtex():
    assert sitasi.escape_bibtex("#1 & 50% $x_y") == r"\#1 \& 50\% \$x\_y"
    assert sitasi.escape_bibtex("{a}~^\\") == r"\{a\}\textasciitilde{}\textasciicircum{}\textbackslash{}"


def test_tanggal_panjang():
    assert sitasi.tanggal_panjang(AKSES) == "8 Desember 2026"
    assert sitasi.tanggal_panjang(date(2027, 1, 31)) == "31 Januari 2027"


def test_apa_sumber_dengan_dan_tanpa_tahun():
    assert sitasi.apa_sumber(CONTOH, AKSES) == (
        "Lembaga Contoh. (2025). Data #1 & 50% hal_baru [Dataset]. Diakses 8 Desember 2026, dari https://contoh.org/data"
    )
    assert sitasi.apa_sumber(TANPA_TAHUN) == "J. C. Penulis. (t.t.). Katalog [API data]. https://contoh.org/katalog"


def test_apa_proyek_memuat_repo_dan_aplikasi():
    p = sitasi.PROYEK
    teks = sitasi.sitasi_proyek("APA", AKSES)
    assert teks.startswith(f"{p.penulis}. ({p.tahun}). {p.judul}")
    assert p.repo in teks and p.aplikasi in teks
    assert teks.endswith("(diakses 8 Desember 2026).")
    assert "diakses" not in sitasi.sitasi_proyek("APA")


def test_bibtex_sumber():
    entri = sitasi.bibtex_sumber(CONTOH, AKSES)
    assert entri.startswith("@misc{contoh2025,\n")
    assert "author = {{Lembaga Contoh}}" in entri
    assert r"title = {Data \#1 \& 50\% hal\_baru}" in entri
    assert "howpublished = {\\url{https://contoh.org/data}}" in entri
    assert "note = {Dataset. Lisensi: CC BY 4.0. Diakses 2026-12-08}" in entri
    assert kurung_seimbang(entri)
    assert "year" not in sitasi.bibtex_sumber(TANPA_TAHUN)


def test_bibtex_proyek():
    entri = sitasi.sitasi_proyek("BibTeX", AKSES)
    assert entri.startswith(f"@misc{{{sitasi.buat_kunci(sitasi.PROYEK.judul, sitasi.PROYEK.tahun)},")
    assert f"\\url{{{sitasi.PROYEK.repo}}}" in entri
    assert kurung_seimbang(entri)


def test_berkas_bib_lengkap_dan_kunci_unik():
    isi = sitasi.berkas_bib(AKSES)
    kunci = re.findall(r"^@misc\{([^,]+),", isi, flags=re.M)
    assert len(kunci) == 1 + len(sitasi.SUMBER)
    assert len(set(kunci)) == len(kunci)
    assert kurung_seimbang(isi)
    assert isi.startswith("% ") and isi.endswith("}\n")
    nama = sitasi.nama_berkas_bib()
    assert nama.startswith("sitasi_") and nama.endswith(".bib")
    assert nama[len("sitasi_"):-len(".bib")] in sitasi.PROYEK.repo


def test_sitasi_sumber_per_gaya():
    assert sitasi.sitasi_sumber("APA", AKSES).count("\n\n") == len(sitasi.SUMBER) - 1
    assert sitasi.sitasi_sumber("BibTeX", sumber=(CONTOH, TANPA_TAHUN)).count("@misc{") == 2
    assert sitasi.bahasa_kode("BibTeX") == "bibtex"
    assert sitasi.bahasa_kode("APA") is None


def test_gaya_tidak_dikenal_ditolak():
    with pytest.raises(ValueError, match="Gaya kutipan"):
        sitasi.sitasi_proyek("MLA")


def test_tabel_sumber():
    baris = sitasi.tabel_sumber((CONTOH, TANPA_TAHUN))
    assert [b["Tahun"] for b in baris] == ["2025", "–"]
    assert baris[1]["Lisensi"] == "Lihat situs sumber"
    assert len(sitasi.tabel_sumber()) == len(sitasi.SUMBER)


def test_teks_cff_aman_untuk_tanda_kutip():
    proyek = Proyek(judul='Uji "kutip"', ringkasan="Satu\\dua", repo="https://github.com/a/b",
                    aplikasi="https://b.app", tahun=2026, rilis="2026-11-01", kata_kunci=("data",))
    teks = sitasi.teks_cff(proyek, (CONTOH,))
    assert teks.startswith("cff-version: 1.2.0\n")
    assert 'title: "Uji \\"kutip\\""' in teks
    assert 'abstract: "Satu\\\\dua"' in teks
    assert '  - alias: "Avalon2222"' in teks
    assert 'date-released: "2026-11-01"' in teks
    assert "references:\n  - type: data\n" in teks
    assert "    year: 2025" in teks
    assert teks.endswith("\n")


AKAR = Path(__file__).resolve().parents[1]


def test_citation_cff_sinkron_dengan_modul():
    assert (AKAR / "CITATION.cff").read_text(encoding="utf-8") == sitasi.teks_cff()


def test_readme_memuat_kutipan_dan_semua_sumber():
    readme = (AKAR / "README.md").read_text(encoding="utf-8")
    assert "## 📚 Cara mengutip" in readme
    assert sitasi.sitasi_proyek("APA") in readme
    for sumber in sitasi.SUMBER:
        assert sumber.url in readme, sumber.kunci
