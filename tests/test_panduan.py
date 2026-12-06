"""Tes tips per tab (src/panduan.py)."""
import datetime as dt

import pytest

from src import panduan
from src.panduan import (
    TIPS,
    kunci_halaman,
    periksa_tips,
    teks_tip,
    tip_hari_ini,
    tips_untuk,
)

CONTOH = {"Peta": ["Satu.", "Dua.", "Tiga."], "Data & Sumber": ["Unduh CSV."]}


@pytest.mark.parametrize("label, kunci", [
    ("🗺️ Peta dunia", "peta dunia"),
    ("🇮🇩  Indonesia", "indonesia"),
    ("⚔️ Shutdown vs konflik", "shutdown vs konflik"),
    ("  Data   &  Sumber ", "data & sumber"),
    ("SQL", "sql"),
    ("", ""),
])
def test_kunci_halaman_buang_emoji_dan_rapikan_spasi(label, kunci):
    assert kunci_halaman(label) == kunci


def test_tips_untuk_cocok_meski_label_berikon():
    assert tips_untuk("🗺️ Peta", CONTOH) == ["Satu.", "Dua.", "Tiga."]
    assert tips_untuk("📋 data & sumber", CONTOH) == ["Unduh CSV."]


def test_tips_untuk_tab_tak_dikenal_kosong():
    assert tips_untuk("🔮 Ramalan", CONTOH) == []


def test_tips_untuk_buang_tips_kosong():
    assert tips_untuk("Peta", {"Peta": ["", "  ", "Isi."]}) == ["Isi."]


def test_tip_hari_ini_stabil_untuk_tanggal_sama():
    hari = dt.date(2026, 12, 6)
    assert tip_hari_ini("Peta", hari, CONTOH) == tip_hari_ini("🗺️ Peta", hari, CONTOH)


def test_tip_hari_ini_bergilir_semua_tips():
    awal = dt.date(2026, 1, 1)
    terlihat = {tip_hari_ini("Peta", awal + dt.timedelta(days=i), CONTOH) for i in range(3)}
    assert terlihat == set(CONTOH["Peta"])


def test_tip_hari_ini_berganti_besok():
    hari = dt.date(2026, 12, 6)
    assert tip_hari_ini("Peta", hari, CONTOH) != tip_hari_ini("Peta", hari + dt.timedelta(days=1), CONTOH)


def test_tip_hari_ini_tab_tanpa_tips_none():
    assert tip_hari_ini("Lainnya", dt.date(2026, 12, 6), CONTOH) is None


def test_tip_hari_ini_terima_datetime_dan_pakai_wib():
    # 6 Des 18:00 UTC = 7 Des 01:00 WIB, jadi tipsnya sama dengan tanggal 7 Des
    waktu = dt.datetime(2026, 12, 6, 18, 0, tzinfo=dt.timezone.utc)
    assert tip_hari_ini("Peta", waktu, CONTOH) == tip_hari_ini("Peta", dt.date(2026, 12, 7), CONTOH)
    assert tip_hari_ini("Peta", dt.datetime(2026, 12, 6, 23, 0), CONTOH) == tip_hari_ini("Peta", dt.date(2026, 12, 6), CONTOH)


def test_tip_hari_ini_tanpa_tanggal_pakai_hari_ini(monkeypatch):
    monkeypatch.setattr(panduan, "hari_ini", lambda: dt.date(2026, 12, 6))
    assert tip_hari_ini("Peta", tips=CONTOH) == tip_hari_ini("Peta", dt.date(2026, 12, 6), CONTOH)


def test_teks_tip_berikon():
    assert teks_tip("  Coba klik peta. ") == "💡 **Tips:** Coba klik peta."


def test_periksa_tips_bersih():
    assert periksa_tips(CONTOH, ["🗺️ Peta", "📋 Data & Sumber"]) == []


def test_periksa_tips_temukan_masalah():
    tips = {"Peta": ["Sama.", "sama.", "", "x" * 161], "Hantu": ["Ada."]}
    masalah = periksa_tips(tips, ["🗺️ Peta", "🧭 Cara kerja"])
    assert "Tab '🧭 Cara kerja' belum punya tips" in masalah
    assert "Tips 'Hantu' tidak cocok dengan tab mana pun" in masalah
    assert any(m.startswith("Tips ganda di 'Peta'") for m in masalah)
    assert "Tips kosong di 'Peta'" in masalah
    assert "Tips terlalu panjang di 'Peta' (161 karakter)" in masalah


def test_tips_aplikasi_rapi():
    assert periksa_tips(TIPS, list(TIPS)) == []
    for nama, daftar in TIPS.items():
        assert len(daftar) >= 2, nama
        for tip in daftar:
            assert tip[0].isupper() or not tip[0].isalpha(), tip
            assert tip.endswith("."), tip


def test_tips_markdown_ikut_urutan_tab():
    from src.panduan import tips_markdown
    md = tips_markdown(["📋 Data & Sumber", "🗺️ Peta", "🔮 Ramalan"], CONTOH)
    assert md.index("**📋 Data & Sumber**") < md.index("**🗺️ Peta**")
    assert "- Unduh CSV." in md
    assert "Ramalan" not in md
    assert md.count("\n- ") == 4


def test_tips_markdown_kosong():
    from src.panduan import tips_markdown
    assert tips_markdown([], CONTOH) == ""
