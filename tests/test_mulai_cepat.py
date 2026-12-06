"""Test panduan "Mulai dari sini" (src/mulai_cepat.py)."""
import ast
from pathlib import Path

from src import mulai_cepat as mulai

AKAR = Path(__file__).resolve().parents[1]


def label_dari_app() -> list[str]:
    """Daftar tab (LABEL_TAB atau HALAMAN) dibaca langsung dari app.py tanpa menjalankan Streamlit."""
    pohon = ast.parse((AKAR / "app.py").read_text(encoding="utf-8"))
    for simpul in pohon.body:
        if isinstance(simpul, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id in ("LABEL_TAB", "HALAMAN") for t in simpul.targets):
            return ast.literal_eval(simpul.value)
    raise AssertionError("LABEL_TAB/HALAMAN tidak ditemukan di app.py")


LABEL = label_dari_app()


def test_semua_langkah_siap_ditampilkan():
    assert mulai.periksa_langkah(LABEL) == []


def test_tiga_langkah_menunjuk_tab_berbeda():
    tujuan = [mulai.cari_label(kunci, LABEL) for kunci, _ in mulai.LANGKAH]
    assert len(tujuan) == 3
    assert len(set(tujuan)) == 3


def test_cari_label_abaikan_emoji_dan_huruf_besar():
    assert mulai.cari_label("peta dunia", ["📈 Tren", "🗺️ Peta  Dunia"]) == "🗺️ Peta  Dunia"
    assert mulai.cari_label("Tidak ada", ["🗺️ Peta"]) is None


def test_langkah_yang_tabnya_hilang_dilewati():
    langkah = [("Peta", "Lihat peta."), ("Hilang", "Tidak tampil."), ("Tren", "   ")]
    assert mulai.langkah_mulai(["🗺️ Peta", "📈 Tren"], langkah) == [("🗺️ Peta", "Lihat peta.")]


def test_periksa_langkah_menemukan_setiap_masalah():
    langkah = [("Peta", "x" * 200 + "."), ("Hilang", "Lihat."), ("Peta", "tanpa titik")]
    masalah = mulai.periksa_langkah(["🗺️ Peta"], langkah, "Bukan pertanyaan")
    assert len(masalah) == 4
    assert "tanda tanya" in masalah[0]
    assert "Langkah 1: teks terlalu panjang" in masalah[1]
    assert "'Hilang' tidak ditemukan" in masalah[2]
    assert "Langkah 3: teks harus diakhiri titik" in masalah[3]


def test_periksa_langkah_kosong_dan_terlalu_banyak():
    assert mulai.periksa_langkah(["🗺️ Peta"], [], "Apa?") == ["Belum ada langkah."]
    banyak = [("Peta", "Lihat peta.")] * (mulai.MAKS_LANGKAH + 1)
    assert mulai.periksa_langkah(["🗺️ Peta"], banyak, "Apa?") == [
        f"Terlalu banyak langkah ({mulai.MAKS_LANGKAH + 1}), maksimal {mulai.MAKS_LANGKAH}."]


def test_teks_mulai_bernomor_dan_memakai_label_lengkap():
    teks = mulai.teks_mulai(["🗺️ Peta", "📈 Tren"], [("Tren", "Lihat tren."), ("Peta", "Lihat peta.")],
                            "Apa isinya?", kata="tab")
    assert teks.splitlines() == [
        "**Apa isinya?** Coba dua langkah ini:",
        "",
        "1. **📈 Tren**: Lihat tren.",
        "2. **🗺️ Peta**: Lihat peta.",
        "",
        "Tips singkat di atas setiap tab bisa dimatikan lewat **💡 Tips per tab** di sidebar.",
    ]


def test_teks_mulai_kosong_kalau_tidak_ada_yang_cocok():
    assert mulai.teks_mulai(["🗺️ Peta"], [("Hilang", "Lihat.")]) == ""


def test_teks_mulai_aplikasi_ini():
    teks = mulai.teks_mulai(LABEL)
    assert teks.startswith(f"**{mulai.PERTANYAAN}** Coba tiga langkah ini:")
    for kunci, isi in mulai.LANGKAH:
        assert f"**{mulai.cari_label(kunci, LABEL)}**: {isi}" in teks


def test_readme_memuat_langkah_yang_sama():
    readme = (AKAR / "README.md").read_text(encoding="utf-8")
    assert "## 🚀 Mulai dari sini" in readme
    assert f"**{mulai.PERTANYAAN}**" in readme
    for i, (label, isi) in enumerate(mulai.langkah_mulai(LABEL), start=1):
        assert f"{i}. **{label}**: {isi}" in readme
