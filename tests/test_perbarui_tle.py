"""Tes skrip perbarui_tle.py: perilaku saat CelesTrak tidak terjangkau, tanpa internet."""

import importlib.util
from datetime import datetime, timezone
from pathlib import Path

import requests

PATH = Path(__file__).resolve().parents[1] / "scripts" / "perbarui_tle.py"
spec = importlib.util.spec_from_file_location("perbarui_tle", PATH)
pt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pt)

SEKARANG = datetime(2026, 12, 6, 6, 0, tzinfo=timezone.utc)


def _cadangan(tmp_path, waktu):
    p = tmp_path / "tle.txt"
    p.write_text(f"# CelesTrak GROUP=active, diunduh {waktu}. Cadangan.\nISS\n1 x\n2 y\n", encoding="utf-8")
    return p


def test_umur_cadangan_dari_baris_kepala(tmp_path):
    p = _cadangan(tmp_path, "2026-12-05T06:00Z")
    assert pt.umur_cadangan(p, SEKARANG).total_seconds() == 24 * 3600


def test_umur_cadangan_none_bila_kepala_aneh_atau_file_hilang(tmp_path):
    p = tmp_path / "tle.txt"
    p.write_text("ISS\n", encoding="utf-8")
    assert pt.umur_cadangan(p, SEKARANG) is None
    assert pt.umur_cadangan(tmp_path / "tidak_ada.txt", SEKARANG) is None


def test_cadangan_layak_sampai_tiga_hari(tmp_path):
    assert pt.cadangan_masih_layak(_cadangan(tmp_path, "2026-12-03T06:00Z"), SEKARANG)
    assert not pt.cadangan_masih_layak(_cadangan(tmp_path, "2026-12-03T05:59Z"), SEKARANG)


def _gagal(*args, **kwargs):
    raise requests.ConnectionError("timeout")


def test_main_tetap_hijau_bila_celestrak_down_dan_cadangan_segar(tmp_path, monkeypatch):
    p = _cadangan(tmp_path, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"))
    isi_awal = p.read_text(encoding="utf-8")
    monkeypatch.setattr(pt, "TUJUAN", p)
    monkeypatch.setattr(pt.requests, "get", _gagal)
    monkeypatch.setattr(pt.time, "sleep", lambda s: None)
    assert pt.main() == 0
    assert p.read_text(encoding="utf-8") == isi_awal


def test_main_merah_bila_cadangan_sudah_basi(tmp_path, monkeypatch):
    p = _cadangan(tmp_path, "2020-01-01T00:00Z")
    monkeypatch.setattr(pt, "TUJUAN", p)
    monkeypatch.setattr(pt.requests, "get", _gagal)
    monkeypatch.setattr(pt.time, "sleep", lambda s: None)
    assert pt.main() == 1
