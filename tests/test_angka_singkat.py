"""Tes format angka ringkas gaya Indonesia."""
import math

import pytest

from src import angka_singkat as aks


@pytest.mark.parametrize(
    "nilai, harapan",
    [
        (0, "0"),
        (7, "7"),
        (999, "999"),
        (12.5, "12,5"),
        (1234, "1,2 rb"),
        (2_500_000, "2,5 jt"),
        (3_000_000_000, "3,0 M"),
        (7.8e12, "7,8 T"),
        (-4_200, "-4,2 rb"),
    ],
)
def test_singkat_umum(nilai, harapan):
    assert aks.singkat(nilai) == harapan


def test_singkat_naik_satuan_saat_dibulatkan():
    assert aks.singkat(999_960) == "1,0 jt"
    assert aks.singkat(999.96) == "1,0 rb"


def test_singkat_desimal_bisa_diatur():
    assert aks.singkat(1_234_567, desimal=2) == "1,23 jt"
    assert aks.singkat(1_234_567, desimal=0) == "1 jt"


@pytest.mark.parametrize("nilai", [None, math.nan, "abc"])
def test_singkat_kosong(nilai):
    assert aks.singkat(nilai) == "–"


@pytest.mark.parametrize(
    "nilai, desimal, harapan",
    [
        (1_234_567, 0, "1.234.567"),
        (1234.5, 2, "1.234,50"),
        (-98765, 0, "-98.765"),
        (0.25, 1, "0,2"),
        (None, 0, "–"),
    ],
)
def test_ribuan(nilai, desimal, harapan):
    assert aks.ribuan(nilai, desimal) == harapan


def test_persen_dari():
    assert aks.persen_dari(25, 200) == "12,5%"
    assert aks.persen_dari(1, 3, desimal=2) == "33,33%"
    assert aks.persen_dari(-5, 10) == "-50,0%"


@pytest.mark.parametrize("bagian, total", [(5, 0), (None, 10), (5, None), (5, math.nan)])
def test_persen_dari_kosong(bagian, total):
    assert aks.persen_dari(bagian, total) == "–"


def test_format_tabel_semua_kolom_angka():
    import pandas as pd

    df = pd.DataFrame({"nama": ["a", "b"], "nilai": [1500, 2_000_000], "aktif": [True, False]})
    hasil = aks.format_tabel(df)
    assert list(hasil["nilai"]) == ["1,5 rb", "2,0 jt"]
    assert list(hasil["nama"]) == ["a", "b"]
    assert list(hasil["aktif"]) == [True, False]
    assert list(df["nilai"]) == [1500, 2_000_000]


def test_format_tabel_gaya_ribuan_dan_kolom_pilihan():
    import pandas as pd

    df = pd.DataFrame({"x": [1234, None], "y": [5, 6]})
    hasil = aks.format_tabel(df, kolom=["x"], gaya="ribuan", desimal=0)
    assert list(hasil["x"]) == ["1.234", "–"]
    assert list(hasil["y"]) == [5, 6]


def test_format_tabel_gaya_salah():
    import pandas as pd

    with pytest.raises(ValueError):
        aks.format_tabel(pd.DataFrame({"x": [1]}), gaya="aneh")


def test_cli(capsys):
    assert aks.main(["1234567"]) == 0
    assert capsys.readouterr().out.strip() == "1,2 jt\t1.234.567"
    assert aks.main(["1234.5", "2"]) == 0
    assert capsys.readouterr().out.strip() == "1,23 rb\t1.234,50"


def test_cli_salah(capsys):
    assert aks.main([]) == 2
    assert aks.main(["abc"]) == 2
