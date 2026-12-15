"""Tes paket data lengkap: daftar isi, ukuran, ZIP yang deterministik, manifest, dan pemeriksaannya."""
import csv
import hashlib
import io
import zipfile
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


def test_manifest_satu_baris_per_berkas(repo):
    isi = paket_data.daftar_isi(repo)
    baris = list(csv.DictReader(io.StringIO(paket_data.teks_manifest(isi))))
    assert tuple(baris[0]) == paket_data.KOLOM_MANIFEST
    assert [b["berkas"] for b in baris] == [i.arsip for i in isi]
    assert [b["baris"] for b in baris] == ["2", "3", "", ""]
    assert [b["sha256"] for b in baris] == [i.sha256 for i in isi]


def test_zip_berisi_baca_manifest_dan_semua_berkas(repo):
    isi = paket_data.daftar_isi(repo)
    with zipfile.ZipFile(io.BytesIO(paket_data.buat_zip(isi))) as zf:
        assert zf.namelist() == [paket_data.NAMA_BACA, paket_data.NAMA_MANIFEST] + [i.arsip for i in isi]
        assert zf.read("data/sub/titik.json") == (repo / "data" / "sub" / "titik.json").read_bytes()
        baca = zf.read(paket_data.NAMA_BACA).decode("utf-8")
        assert all(i.arsip in baca for i in isi)
        assert paket_data.teks_manifest(isi) == zf.read(paket_data.NAMA_MANIFEST).decode("utf-8")


def test_zip_deterministik(repo):
    pertama = paket_data.buat_zip(paket_data.daftar_isi(repo))
    (repo / "data" / "harga.csv").touch()
    assert paket_data.buat_zip(paket_data.daftar_isi(repo)) == pertama, "waktu ubah berkas tidak memengaruhi ZIP"


def test_tanda_isi_berubah_kalau_berkas_berubah(repo):
    awal = paket_data.tanda_isi(repo)
    assert [t[0] for t in awal] == [i.arsip for i in paket_data.daftar_isi(repo)]
    (repo / "data" / "harga.csv").write_text("tanggal,harga\n2026-01-01,1\n", encoding="utf-8")
    assert paket_data.tanda_isi(repo) != awal


def test_nama_berkas_zip_dari_nama_repo():
    assert paket_data.nama_berkas_zip() == f"{paket_data.NAMA_REPO}-paket-data.zip"
    assert paket_data.NAMA_REPO and "/" not in paket_data.NAMA_REPO


def _ubah_zip(data: bytes, ganti: dict[str, bytes | None]) -> bytes:
    """Salin ZIP sambil mengganti (atau menghapus, kalau ``None``) beberapa entri."""
    keluaran = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as lama, zipfile.ZipFile(keluaran, "w") as baru:
        for nama in lama.namelist():
            if nama in ganti:
                if ganti[nama] is not None:
                    baru.writestr(nama, ganti.pop(nama))
                continue
            baru.writestr(nama, lama.read(nama))
        for nama, isi in ganti.items():
            if isi is not None:
                baru.writestr(nama, isi)
    return keluaran.getvalue()


def test_zip_utuh_lolos_pemeriksaan(repo):
    assert paket_data.periksa_zip(paket_data.buat_zip(paket_data.daftar_isi(repo))) == []


def test_pemeriksaan_menemukan_berkas_yang_diubah_hilang_atau_asing(repo):
    asli = paket_data.buat_zip(paket_data.daftar_isi(repo))
    rusak = _ubah_zip(asli, {"data/harga.csv": b"tanggal,harga\n", "LICENSE": None, "data/baru.csv": b"x\n"})
    masalah = paket_data.periksa_zip(rusak)
    assert any(m.startswith("data/harga.csv: ukuran") for m in masalah)
    assert "data/harga.csv: sidik SHA-256 tidak cocok" in masalah
    assert "LICENSE: tercatat di manifest tetapi tidak ada di ZIP" in masalah
    assert "data/baru.csv: ada di ZIP tetapi tidak tercatat di manifest" in masalah


def test_pemeriksaan_zip_tanpa_manifest_atau_bukan_zip(repo):
    asli = paket_data.buat_zip(paket_data.daftar_isi(repo))
    assert paket_data.periksa_zip(_ubah_zip(asli, {paket_data.NAMA_MANIFEST: None})) == ["MANIFEST.csv tidak ada"]
    assert paket_data.periksa_zip(b"bukan zip") == ["bukan berkas ZIP yang valid"]


def test_cli_tulis_lalu_cek(tmp_path, capsys):
    tujuan = tmp_path / "paket.zip"
    assert paket_data.main(["--keluar", str(tujuan)]) == 0
    assert tujuan.read_bytes() == paket_data.buat_zip(paket_data.daftar_isi())
    assert str(tujuan) in capsys.readouterr().out
    assert paket_data.main(["--cek", str(tujuan)]) == 0
    assert "✅" in capsys.readouterr().out


def test_cli_cek_zip_rusak_keluar_satu(tmp_path, repo, capsys):
    rusak = tmp_path / "rusak.zip"
    rusak.write_bytes(_ubah_zip(paket_data.buat_zip(paket_data.daftar_isi(repo)), {"data/harga.csv": b"ubah\n"}))
    assert paket_data.main(["--cek", str(rusak)]) == 1
    assert "data/harga.csv: sidik SHA-256 tidak cocok" in capsys.readouterr().out


def test_zip_hasil_cli_diabaikan_git():
    aturan = (AKAR / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "*-paket-data.zip" in aturan


def test_readme_menjelaskan_paket_data():
    readme = (AKAR / "README.md").read_text(encoding="utf-8")
    assert f"## {paket_data.JUDUL}" in readme
    assert "MANIFEST.csv" in readme
    assert "python -m src.paket_data --cek" in readme
    assert readme.index(f"## {paket_data.JUDUL}") < readme.index("## 📚 Cara mengutip")
