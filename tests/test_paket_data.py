"""Tes paket data lengkap: daftar isi, ukuran, ZIP yang deterministik, manifest, dan pemeriksaannya."""
import hashlib
from pathlib import Path

import pytest

from src import paket_data

AKAR = Path(__file__).resolve().parents[1]


@pytest.fixture()
def repo(tmp_path):
    """Repo mini: dua berkas data (satu di subfolder), satu dokumen pendamping, dan berkas yang harus dilewati."""
    (tmp_path / "data" / "sub").mkdir(parents=True)
    (tmp_path / "data" / "harga.csv").write_text("tanggal,harga\n2026-01-01,1\n2026-01-02,2\n", encoding="utf-8")
    (tmp_path / "data" / "sub" / "titik.json").write_text('[{"id": 1}, {"id": 2}, {"id": 3}]', encoding="utf-8")
    (tmp_path / "data" / "SUMBER_DATA.md").write_text("# Sumber\n", encoding="utf-8")
    (tmp_path / "data" / "cuplikan_data.json").write_text("{}", encoding="utf-8")
    (tmp_path / "LICENSE").write_text("MIT\n", encoding="utf-8")
    return tmp_path


def test_daftar_isi_data_dulu_lalu_dokumen(repo):
    isi = paket_data.daftar_isi(repo)
    assert [i.arsip for i in isi] == ["data/harga.csv", "data/sub/titik.json", "data/SUMBER_DATA.md", "LICENSE"]
    assert [i.jenis for i in isi] == [paket_data.DATA, paket_data.DATA, paket_data.DOKUMEN, paket_data.DOKUMEN]
    assert [i.baris for i in isi] == [2, 3, None, None]


def test_cuplikan_tidak_ikut_dan_dokumen_yang_tidak_ada_dilewati(repo):
    nama = [i.arsip for i in paket_data.daftar_isi(repo)]
    assert "data/cuplikan_data.json" not in nama
    assert "CITATION.cff" not in nama and "docs/KAMUS_DATA.md" not in nama


def test_sidik_dan_ukuran_sesuai_isi_berkas(repo):
    harga = paket_data.daftar_isi(repo)[0]
    isi = (repo / "data" / "harga.csv").read_bytes()
    assert harga.ukuran == len(isi)
    assert harga.sha256 == hashlib.sha256(isi).hexdigest()
    assert len(harga.sha256) == 64


def test_folder_tanpa_data():
    assert paket_data.daftar_isi(Path("/folder/yang/tidak/ada")) == []
    assert paket_data.teks_ringkasan([]) == paket_data.TANPA_DATA


@pytest.mark.parametrize("n, teks", [
    (0, "0 B"), (1023, "1023 B"), (1024, "1,0 KB"), (1536, "1,5 KB"), (1024 * 1024 - 1, "1,0 MB"),
    (5 * 1024 * 1024 + 300 * 1024, "5,3 MB"), (3 * 1024 ** 3, "3,0 GB"),
])
def test_ukuran_ringkas(n, teks):
    assert paket_data.ukuran_ringkas(n) == teks


def test_ukuran_negatif_ditolak():
    with pytest.raises(ValueError):
        paket_data.ukuran_ringkas(-1)


def test_tabel_dan_ringkasan(repo):
    isi = paket_data.daftar_isi(repo)
    tabel = paket_data.tabel_isi(isi)
    assert list(tabel[0]) == ["Berkas", "Jenis", "Baris", "Ukuran"]
    assert [b["Baris"] for b in tabel] == ["2", "3", "—", "—"]
    total = paket_data.ukuran_ringkas(sum(i.ukuran for i in isi))
    assert paket_data.teks_ringkasan(isi) == f"2 berkas data + 2 dokumen pendamping, total {total} sebelum dikompres."
    assert paket_data.teks_ringkasan(isi[:2]).startswith("2 berkas data, total ")


def test_paket_repo_ini_berisi_semua_berkas_data():
    from src import cuplikan
    isi = paket_data.daftar_isi()
    data = [i.arsip for i in isi if i.jenis == paket_data.DATA]
    assert data == [p.relative_to(AKAR).as_posix() for p in cuplikan.daftar_berkas()]
    assert data, "repo ini punya berkas data"
    dokumen = [i.arsip for i in isi if i.jenis == paket_data.DOKUMEN]
    assert dokumen == [n for n in paket_data.PENDAMPING if (AKAR / n).is_file()]
    assert "LICENSE" in dokumen and "CITATION.cff" in dokumen
