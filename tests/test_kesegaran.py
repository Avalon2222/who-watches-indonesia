import pandas as pd
import pytest

from src import kesegaran as k

SEKARANG = pd.Timestamp("2026-12-05 03:00")


def test_ke_waktu_buang_zona_waktu_dan_teks_rusak():
    hasil = k.ke_waktu(["2026-12-04T10:00:00+07:00", "bukan tanggal", None])
    assert hasil.dt.tz is None
    assert hasil.iloc[0] == pd.Timestamp("2026-12-04 03:00")
    assert hasil.iloc[1:].isna().all()


def test_ke_waktu_tahun_jadi_akhir_tahun():
    hasil = k.ke_waktu([2023, "2024", None, "x"], jenis="tahun")
    assert list(hasil.iloc[:2]) == [pd.Timestamp("2023-12-31"), pd.Timestamp("2024-12-31")]
    assert hasil.iloc[2:].isna().all()


def test_ke_waktu_kuartal_jadi_akhir_kuartal():
    hasil = k.ke_waktu(["2026Q3", "2025q1", "2026Q5", None], jenis="kuartal")
    assert list(hasil.iloc[:2]) == [pd.Timestamp("2026-09-30"), pd.Timestamp("2025-03-31")]
    assert hasil.iloc[2:].isna().all()
    assert k.rentang_tanggal(["2014Q1", "2026Q3"], jenis="kuartal") == "Q1 2014 – Q3 2026"


def test_ke_waktu_kolom_kosong():
    assert k.ke_waktu([], jenis="tahun").empty
    assert k.tanggal_terakhir([]) is None


def test_tanggal_terakhir_abaikan_nat():
    assert k.tanggal_terakhir(["2026-01-01", None, "2026-03-02"]) == pd.Timestamp("2026-03-02")


def test_umur_hari_dan_tanggal_masa_depan():
    assert k.umur_hari(pd.Timestamp("2026-12-03 03:00"), SEKARANG) == pytest.approx(2)
    assert k.umur_hari(pd.Timestamp("2026-12-07 03:00"), SEKARANG) == pytest.approx(-2)
    assert k.umur_hari(None, SEKARANG) is None


def test_umur_hari_campur_zona_waktu():
    terakhir = pd.Timestamp("2026-12-05 09:00", tz="Asia/Jakarta")  # = 02:00 UTC
    assert k.umur_hari(terakhir, SEKARANG) == pytest.approx(1 / 24)


@pytest.mark.parametrize("hari, label", [
    (0.01, "baru saja"), (0.5, "12 jam lalu"), (1.2, "kemarin"), (5, "5 hari lalu"),
    (20, "2 minggu lalu"), (100, "3 bulan lalu"), (800, "2 tahun lalu"), (None, "tidak diketahui"),
    (-0.01, "baru saja"), (-9, "dijadwalkan"),
])
def test_label_umur(hari, label):
    assert k.label_umur(hari) == label


def test_status_mengikuti_irama():
    assert k.status_kesegaran(1, "harian") == "segar"
    assert k.status_kesegaran(5, "harian") == "agak lama"
    assert k.status_kesegaran(30, "harian") == "lama"
    assert k.status_kesegaran(30, "bulanan") == "segar"
    assert k.status_kesegaran(3000, "statis") == "statis"
    assert k.status_kesegaran(None, "harian") == "kosong"
    assert k.status_kesegaran(-3, "harian") == "segar"


def test_status_irama_salah():
    with pytest.raises(ValueError, match="Irama"):
        k.status_kesegaran(1, "sebulan sekali")


def test_format_dan_rentang():
    assert k.format_tanggal(pd.Timestamp("2026-12-04")) == "4 Des 2026"
    assert k.format_tanggal(None) == "-"
    assert k.rentang_tanggal(["2014-01-01", "2026-12-04"]) == "1 Jan 2014 – 4 Des 2026"
    assert k.rentang_tanggal([1989, 2024, 2000], jenis="tahun") == "1989–2024"
    assert k.rentang_tanggal(["2026-05-01"]) == "1 Mei 2026"
    assert k.rentang_tanggal([None]) == "-"


def test_ringkas_dataset():
    baris = k.ringkas_dataset("Harga", ["2026-12-01", "2026-12-04 03:00"], "harian", sekarang=SEKARANG)
    assert baris == {
        "Dataset": "Harga", "Baris": 2, "Cakupan": "1 Des 2026 – 4 Des 2026", "Terakhir": "4 Des 2026",
        "Umur": "kemarin", "Diperbarui": "harian", "Status": "🟢 segar",
    }


def test_ringkas_dataset_dari_tanggal_snapshot():
    baris = k.ringkas_dataset("Graf", ["2026-11-05 10:55 UTC"], "bulanan", baris=84735, sekarang=SEKARANG)
    assert (baris["Baris"], baris["Terakhir"], baris["Umur"]) == (84735, "5 Nov 2026", "4 minggu lalu")
    assert baris["Status"] == "🟢 segar"


def test_ringkas_dataset_periode_berjalan():
    tahun = k.ringkas_dataset("UCDP", [2024, 2026], "tahunan", jenis="tahun", sekarang=SEKARANG)
    assert (tahun["Terakhir"], tahun["Umur"], tahun["Status"]) == ("2026", "tahun berjalan", "🟢 segar")
    kuartal = k.ringkas_dataset("Iklim", ["2026Q4"], "kuartalan", jenis="kuartal", sekarang=SEKARANG)
    assert (kuartal["Terakhir"], kuartal["Umur"]) == ("Q4 2026", "kuartal berjalan")
    lalu = k.ringkas_dataset("APBD", [2024], "tahunan", jenis="tahun", sekarang=SEKARANG)
    assert (lalu["Umur"], lalu["Status"]) == ("23 bulan lalu", "🟡 agak lama")


def test_ringkas_dataset_tanpa_tanggal():
    baris = k.ringkas_dataset("Kosong", [None, "x"], "mingguan", sekarang=SEKARANG)
    assert (baris["Terakhir"], baris["Umur"], baris["Status"]) == ("-", "-", "⚪ tanpa tanggal")
    assert "belum ada tanggal" in k.teks_lencana(baris)


def test_tabel_urutkan_yang_bermasalah_dulu():
    tabel = k.tabel_kesegaran([
        k.ringkas_dataset("A", ["2026-12-05"], "harian", sekarang=SEKARANG),
        k.ringkas_dataset("B", ["2020-01-01"], "harian", sekarang=SEKARANG),
        k.ringkas_dataset("C", [2020], "statis", jenis="tahun", sekarang=SEKARANG),
    ])
    assert list(tabel["Dataset"]) == ["B", "A", "C"]
    assert k.tabel_kesegaran([]).columns.tolist()[0] == "Dataset"


def test_teks_lencana():
    baris = k.ringkas_dataset("Data terbaru", ["2026-12-04 03:00"], "harian", sekarang=SEKARANG)
    assert k.teks_lencana(baris) == "🕒 Data terbaru: 4 Des 2026 (kemarin) · 🟢 segar"
