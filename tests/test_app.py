"""Smoke test aplikasi: berjalan tanpa error dan setiap tab menampilkan tips hari ini."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")


@pytest.fixture(scope="module")
def app():
    at = AppTest.from_file(APP, default_timeout=180)
    at.run()
    return at


def test_app_jalan_tanpa_error(app):
    assert not app.exception, [e.value for e in app.exception]


def tips_di(blok) -> list[str]:
    return [c.value for c in blok.caption if c.value.startswith("💡")]


def test_setiap_tab_punya_tips_hari_ini(app):
    from src import panduan
    tab_utama = [t for t in app.tabs if panduan.tips_untuk(t.label)]
    assert len(tab_utama) >= 4
    for tab in tab_utama:
        assert tips_di(tab) == [panduan.teks_tip(panduan.tip_hari_ini(tab.label))], tab.label


def test_semua_tips_terkumpul_di_satu_expander(app):
    from src import panduan
    ekspander = [e for e in app.expander if e.label == "💡 Semua tips"]
    assert len(ekspander) == 1
    label = [t.label for t in app.tabs if panduan.tips_untuk(t.label)]
    assert ekspander[0].markdown[0].value == panduan.tips_markdown(label)


def test_mulai_dari_sini_menunjuk_tab_yang_ada(app):
    from src import mulai_cepat
    ekspander = [e for e in app.expander if e.label == mulai_cepat.JUDUL]
    assert len(ekspander) == 1
    harapan = mulai_cepat.teks_mulai([t.label for t in app.tabs])
    assert harapan
    assert ekspander[0].markdown[0].value == harapan


def test_tips_bisa_dimatikan(app):
    # sengaja tes terakhir: mengubah fixture app yang dipakai bersama
    saklar = next(t for t in app.sidebar.toggle if t.label == "💡 Tips per tab")
    saklar.set_value(False).run()
    assert not app.exception
    assert tips_di(app) == []


def test_cara_mengutip_tampil_dengan_sumber_lengkap(app):
    from src import sitasi
    ekspander = [e for e in app.expander if e.label == sitasi.JUDUL]
    assert len(ekspander) == 1
    kode = [c.value for c in ekspander[0].code]
    assert kode[0] == sitasi.sitasi_proyek("APA", sitasi.hari_ini())
    assert kode[1] == sitasi.sitasi_sumber("APA", sitasi.hari_ini())
    assert len(ekspander[0].dataframe[0].value) == len(sitasi.SUMBER)


def test_kutipan_bisa_diunduh_sebagai_bib(app):
    from src import sitasi
    ekspander = [e for e in app.expander if e.label == sitasi.JUDUL][0]
    tombol = ekspander.download_button
    assert len(tombol) == 1
    assert tombol[0].label == "⬇️ Unduh semua kutipan (.bib)"


def test_apa_yang_berubah_membandingkan_dengan_cuplikan(app):
    from src import cuplikan
    ekspander = [e for e in app.expander if e.label == cuplikan.JUDUL]
    assert len(ekspander) == 1
    blok = ekspander[0]
    assert blok.caption[0].value == cuplikan.PENGANTAR
    tersimpan = cuplikan.muat_cuplikan()
    hasil = cuplikan.bandingkan(tersimpan, cuplikan.buat_cuplikan())
    pesan = (blok.warning if cuplikan.ada_perubahan(hasil) else blok.success)
    assert pesan[0].value == cuplikan.teks_ringkasan(hasil, tersimpan["dibuat"])
    assert len(blok.dataframe) == 1
    assert list(blok.dataframe[0].value["Berkas"]) == [p.nama for p in hasil]


def test_cari_di_semua_data_menemukan_kata_contoh(app):
    from src import pencarian
    blok = next(e for e in app.expander if e.label == pencarian.JUDUL)
    assert blok.caption[0].value == pencarian.PENGANTAR
    assert not blok.dataframe, "belum ada pencarian sebelum kata kunci diketik"
    app.text_input(key="cari_data").set_value(pencarian.CONTOH).run()
    blok = next(e for e in app.expander if e.label == pencarian.JUDUL)
    tabel = pencarian.muat_semua()
    hasil = pencarian.cari(tabel, pencarian.CONTOH)
    assert hasil
    assert blok.success[0].value == pencarian.teks_ringkasan(hasil, pencarian.CONTOH, len(tabel))
    assert list(blok.dataframe[0].value["Berkas"]) == [c.berkas for c in hasil]
    assert [m.value for m in blok.markdown] == [pencarian.contoh_markdown(c, pencarian.CONTOH) for c in hasil]
    app.text_input(key="cari_data").set_value("q").run()
    blok = next(e for e in app.expander if e.label == pencarian.JUDUL)
    assert blok.info[0].value == pencarian.TERLALU_PENDEK


def test_kamus_data_merangkum_semua_berkas(app):
    from src import kamus_data
    blok = next(e for e in app.expander if e.label == kamus_data.JUDUL)
    kamus = kamus_data.buat_kamus()
    assert kamus
    assert blok.caption[0].value == kamus_data.PENGANTAR
    assert blok.caption[1].value == kamus_data.teks_ringkasan(kamus)
    assert list(blok.dataframe[0].value["Berkas"]) == [b.nama for b in kamus]
    assert blok.selectbox[0].options == [b.nama for b in kamus]
    assert list(blok.dataframe[1].value["Kolom"]) == [k.nama for k in kamus[0].kolom]
    assert blok.download_button[0].label == "⬇️ Unduh kamus data (.md)"
    blok.selectbox[0].set_value(kamus[-1].nama).run()
    blok = next(e for e in app.expander if e.label == kamus_data.JUDUL)
    assert list(blok.dataframe[1].value["Kolom"]) == [k.nama for k in kamus[-1].kolom]


def test_bandingkan_dua_periode_terakhir_dari_berkas_contoh(app):
    from src import dua_periode
    blok = next(e for e in app.expander if e.label == dua_periode.JUDUL)
    assert blok.caption[0].value == dua_periode.PENGANTAR
    tabel = dua_periode.muat_berkas_waktu()
    assert app.selectbox(key="periode_berkas").options == list(tabel)
    assert app.selectbox(key="periode_berkas").value == dua_periode.BERKAS_CONTOH
    df = tabel[dua_periode.BERKAS_CONTOH]
    jenis = dua_periode.kolom_waktu(df)
    kolom = app.selectbox(key="periode_kolom").value
    assert kolom == next(iter(jenis))
    waktu = dua_periode.ke_waktu(df[kolom], jenis[kolom])
    satuan = app.radio(key="periode_satuan").value
    assert satuan == dua_periode.satuan_bawaan(waktu, jenis[kolom])
    daftar = dua_periode.daftar_periode(waktu, satuan)
    a, b = dua_periode.periode_bawaan(daftar)
    assert (app.selectbox(key="periode_a").value, app.selectbox(key="periode_b").value) == (a.label, b.label)
    baris = dua_periode.bandingkan(df, kolom, a, b)
    assert blok.caption[1].value == dua_periode.teks_ringkasan(baris, a.label, b.label)
    assert list(blok.dataframe[0].value["Metrik"]) == [r.metrik for r in baris]
    app.selectbox(key="periode_a").select(daftar[0].label).run()
    blok = next(e for e in app.expander if e.label == dua_periode.JUDUL)
    baris = dua_periode.bandingkan(df, kolom, daftar[0], b)
    assert blok.caption[1].value == dua_periode.teks_ringkasan(baris, daftar[0].label, b.label), "periode A bisa diganti"


def test_klasemen_bawaan_dari_berkas_contoh(app):
    from src import klasemen
    blok = next(e for e in app.expander if e.label == klasemen.JUDUL)
    assert blok.caption[0].value == klasemen.PENGANTAR
    tabel = klasemen.muat_berkas_kategori()
    assert app.selectbox(key="klasemen_berkas").options == list(tabel)
    assert app.selectbox(key="klasemen_berkas").value == klasemen.BERKAS_CONTOH
    df = tabel[klasemen.BERKAS_CONTOH]
    kategori, ukuran, angka = klasemen.bawaan(df)
    assert app.selectbox(key="klasemen_kategori").value == kategori
    assert app.selectbox(key="klasemen_ukuran").value == ukuran
    if angka is not None:
        assert app.selectbox(key="klasemen_angka").value == angka
    assert app.radio(key="klasemen_n").value == klasemen.N_BAWAAN
    assert app.radio(key="klasemen_arah").value == klasemen.TERATAS
    hasil = klasemen.susun(df, kategori, ukuran, angka)
    assert blok.caption[1].value == klasemen.teks_ringkasan(hasil)
    assert list(blok.dataframe[0].value[kategori]) == [b[kategori] for b in klasemen.tabel_klasemen(hasil)]
    app.radio(key="klasemen_arah").set_value(klasemen.TERBAWAH).run()
    blok = next(e for e in app.expander if e.label == klasemen.JUDUL)
    hasil = klasemen.susun(df, kategori, ukuran, angka, arah=klasemen.TERBAWAH)
    assert blok.caption[1].value == klasemen.teks_ringkasan(hasil), "urutan bisa dibalik"


def test_paket_data_lengkap_bisa_diunduh(app):
    from src import paket_data
    blok = next(e for e in app.expander if e.label == paket_data.JUDUL)
    isi = paket_data.daftar_isi()
    assert [c.value for c in blok.caption] == [paket_data.PENGANTAR, paket_data.teks_ringkasan(isi)]
    assert list(blok.dataframe[0].value["Berkas"]) == [i.arsip for i in isi]
    assert [b.label for b in blok.download_button] == ["⬇️ Unduh paket data (.zip)"]


def test_saring_tabel_bawaan_lalu_satu_syarat_contoh(app):
    from src import penyaring
    blok = next(e for e in app.expander if e.label == penyaring.JUDUL)
    assert blok.caption[0].value == penyaring.PENGANTAR
    tabel = penyaring.muat_berkas_tabel()
    assert app.selectbox(key="saring_berkas").options == list(tabel)
    assert app.selectbox(key="saring_berkas").value == penyaring.BERKAS_CONTOH
    df = tabel[penyaring.BERKAS_CONTOH]
    jenis = penyaring.jenis_kolom(df)
    assert app.multiselect(key="saring_kolom").options == list(jenis)
    assert app.multiselect(key="saring_kolom").value == []
    assert blok.caption[1].value == penyaring.teks_ringkasan(len(df), len(df), [])
    assert len(blok.dataframe) == 1 and len(blok.dataframe[0].value) == min(len(df), penyaring.MAKS_TAMPIL)
    assert [b.label for b in blok.download_button] == ["⬇️ Unduh hasil saringan (.csv)"]
    syarat = penyaring.urai(penyaring.CONTOH[0], df)
    assert syarat.jenis == jenis[syarat.kolom], "syarat contoh harus memakai jenis kolom yang sama dengan widget-nya"
    app.multiselect(key="saring_kolom").select(syarat.kolom).run()
    if syarat.jenis == penyaring.KATEGORI:
        for nilai in syarat.nilai:
            app.multiselect(key=f"saring_nilai_{syarat.kolom}").select(nilai).run()
    else:
        assert syarat.jenis == penyaring.TEKS
        app.text_input(key=f"saring_nilai_{syarat.kolom}").set_value(syarat.nilai[0]).run()
    blok = next(e for e in app.expander if e.label == penyaring.JUDUL)
    hasil = penyaring.terapkan(df, [syarat])
    assert 0 < len(hasil) < len(df)
    assert blok.caption[1].value == penyaring.teks_ringkasan(len(df), len(hasil), [syarat])
    assert list(blok.dataframe[0].value["Syarat"]) == [penyaring.keterangan(syarat)]
    assert len(blok.dataframe[1].value) == min(len(hasil), penyaring.MAKS_TAMPIL)


def test_ekspor_excel_semua_tabel_bisa_diunduh(app):
    from src import ekspor_excel
    blok = next(e for e in app.expander if e.label == ekspor_excel.JUDUL)
    daftar = ekspor_excel.daftar_isi(ekspor_excel.muat_tabel_semua())
    assert [c.value for c in blok.caption] == [ekspor_excel.PENGANTAR, ekspor_excel.teks_ringkasan(daftar)]
    assert list(blok.dataframe[0].value["berkas"]) == [d["berkas"] for d in daftar]
    assert [b.label for b in blok.download_button] == ["⬇️ Unduh semua tabel (.xlsx)"]


def test_tabel_silang_bawaan_lalu_pasangan_contoh(app):
    from src import tabel_silang
    blok = next(e for e in app.expander if e.label == tabel_silang.JUDUL)
    assert blok.caption[0].value == tabel_silang.PENGANTAR
    tabel = tabel_silang.muat_berkas_silang()
    assert app.selectbox(key="silang_berkas").options == list(tabel)
    assert app.selectbox(key="silang_berkas").value == tabel_silang.BERKAS_CONTOH
    df = tabel[tabel_silang.BERKAS_CONTOH]
    baris, kolom, ukuran, angka = tabel_silang.bawaan(df)
    assert app.selectbox(key="silang_baris").options == tabel_silang.kolom_silang(df)
    assert app.selectbox(key="silang_baris").value == baris
    assert app.selectbox(key="silang_kolom").value == kolom
    assert baris not in app.selectbox(key="silang_kolom").options
    assert app.selectbox(key="silang_ukuran").value == ukuran
    if angka is not None:
        assert app.selectbox(key="silang_angka").value == angka
    assert app.radio(key="silang_maks").value == tabel_silang.MAKS_KATEGORI
    assert app.radio(key="silang_tampilan").value == tabel_silang.ANGKA
    hasil = tabel_silang.hitung(df, baris, kolom, ukuran, angka)
    assert blok.caption[1].value == tabel_silang.teks_ringkasan(hasil)
    teks = tabel_silang.tabel_teks(hasil)
    assert list(blok.dataframe[0].value.columns) == list(teks.columns)
    assert list(blok.dataframe[0].value[baris]) == list(teks[baris])
    assert blok.download_button[-1].label == "⬇️ Unduh tabel silang (.csv)"
    app.selectbox(key="silang_baris").select(tabel_silang.CONTOH[0]).run()
    app.selectbox(key="silang_kolom").select(tabel_silang.CONTOH[1]).run()
    app.radio(key="silang_tampilan").set_value(tabel_silang.tampilan_tersedia(hasil)[-1]).run()
    blok = next(e for e in app.expander if e.label == tabel_silang.JUDUL)
    hasil = tabel_silang.hitung(df, *tabel_silang.CONTOH, ukuran, angka)
    assert blok.caption[1].value == tabel_silang.teks_ringkasan(hasil), "pasangan kolom bisa diganti"
    mode = tabel_silang.tampilan_tersedia(hasil)[-1]
    teks = tabel_silang.tabel_teks(hasil, mode)
    assert list(blok.dataframe[0].value[tabel_silang.CONTOH[0]]) == list(teks[tabel_silang.CONTOH[0]])
    assert list(blok.dataframe[0].value.iloc[-1]) == list(teks.iloc[-1]), "tampilan persen ikut berganti"


def test_sebaran_bawaan_lalu_ganti_pengali(app):
    from src import sebaran
    blok = next(e for e in app.expander if e.label == sebaran.JUDUL)
    assert blok.caption[0].value == sebaran.PENGANTAR
    tabel = sebaran.muat_berkas_sebaran()
    assert app.selectbox(key="sebaran_berkas").options == list(tabel)
    assert app.selectbox(key="sebaran_berkas").value == sebaran.BERKAS_CONTOH
    df = tabel[sebaran.BERKAS_CONTOH]
    assert app.selectbox(key="sebaran_kolom").options == sebaran.kolom_angka(df)
    assert app.selectbox(key="sebaran_kolom").value == sebaran.kolom_bawaan(df)
    assert app.radio(key="sebaran_pengali").value == sebaran.PENGALI
    hasil = sebaran.ringkas(df, sebaran.kolom_bawaan(df))
    assert blok.caption[1].value == sebaran.teks_ringkasan(hasil)
    statistik = blok.dataframe[0].value
    assert list(statistik["nilai"]) == [b["nilai"] for b in sebaran.tabel_statistik(hasil)]
    app.selectbox(key="sebaran_kolom").select(sebaran.CONTOH).run()
    app.radio(key="sebaran_pengali").set_value(sebaran.PILIHAN_PENGALI[-1]).run()
    blok = next(e for e in app.expander if e.label == sebaran.JUDUL)
    hasil = sebaran.ringkas(df, sebaran.CONTOH, sebaran.PILIHAN_PENGALI[-1])
    assert blok.caption[1].value == sebaran.teks_ringkasan(hasil), "kolom dan pengali bisa diganti"
    if hasil.pencilan:
        assert len(blok.dataframe[1].value) == hasil.pencilan
        assert blok.download_button[-1].label == "⬇️ Unduh baris pencilan (.csv)"
    else:
        assert blok.info[0].value == sebaran.TANPA_PENCILAN


def test_konsentrasi_bawaan_lalu_ganti_target(app):
    from src import konsentrasi
    blok = next(e for e in app.expander if e.label == konsentrasi.JUDUL)
    assert blok.caption[0].value == konsentrasi.PENGANTAR
    tabel = konsentrasi.muat_berkas_konsentrasi()
    assert app.selectbox(key="konsentrasi_berkas").options == list(tabel)
    df = tabel[konsentrasi.BERKAS_CONTOH]
    pilihan = konsentrasi.bawaan(df)
    assert (app.selectbox(key="konsentrasi_kategori").value, app.selectbox(key="konsentrasi_ukuran").value) == pilihan[:2]
    assert app.radio(key="konsentrasi_target").value == konsentrasi.TARGET
    hasil = konsentrasi.hitung(df, *pilihan)
    assert blok.caption[1].value == konsentrasi.teks_ringkasan(hasil)
    assert len(blok.dataframe[0].value) == hasil.kunci
    app.radio(key="konsentrasi_target").set_value(50).run()
    assert not app.exception
    blok = next(e for e in app.expander if e.label == konsentrasi.JUDUL)
    hasil = konsentrasi.hitung(df, *pilihan, target=50)
    assert blok.caption[1].value == konsentrasi.teks_ringkasan(hasil), "ringkasan mengikuti target terpilih"
    assert len(blok.dataframe[0].value) == hasil.kunci


def test_tren_per_periode_bawaan_lalu_ganti_jendela(app):
    from src import dua_periode, tren_periode
    blok = next(e for e in app.expander if e.label == tren_periode.JUDUL)
    assert blok.caption[0].value == tren_periode.PENGANTAR
    tabel = dua_periode.muat_berkas_waktu()
    assert app.selectbox(key="tren_berkas").options == list(tabel)
    df = tabel[tren_periode.BERKAS_CONTOH]
    waktu = next(iter(dua_periode.kolom_waktu(df)))
    ukuran, angka = tren_periode.bawaan(df)
    assert (app.selectbox(key="tren_waktu").value, app.selectbox(key="tren_ukuran").value) == (waktu, ukuran)
    if tren_periode.BERKAS_CONTOH in tren_periode.KELOMPOK_BAWAAN:
        df = tren_periode.pilih_kelompok(df, *tren_periode.KELOMPOK_BAWAAN[tren_periode.BERKAS_CONTOH])
    hasil = tren_periode.susun(df, waktu, ukuran=ukuran, angka=angka)
    assert blok.caption[1].value == tren_periode.teks_ringkasan(hasil)
    assert app.radio(key="tren_satuan").value == hasil.satuan
    assert len(blok.dataframe[0].value) == len(hasil.tabel)
    assert f"Rata-rata {tren_periode.JENDELA} {hasil.satuan}" in blok.dataframe[0].value.columns
    app.radio(key="tren_jendela").set_value(1).run()
    assert not app.exception
    blok = next(e for e in app.expander if e.label == tren_periode.JUDUL)
    assert not [k for k in blok.dataframe[0].value.columns if k.startswith("Rata-rata 1 ")]


def test_tren_per_periode_bisa_dipersempit(app):
    from src import dua_periode, klasemen, tren_periode
    df = dua_periode.muat_berkas_waktu()[tren_periode.BERKAS_CONTOH]
    kolom = klasemen.kolom_kategori(df)[0]
    app.selectbox(key="tren_kelompok").set_value(kolom).run()
    assert not app.exception
    nilai = tren_periode.nilai_kelompok(df, kolom)
    assert app.selectbox(key="tren_isi").value == nilai[0], "yang barisnya paling banyak tampil lebih dulu"
    blok = next(e for e in app.expander if e.label == tren_periode.JUDUL)
    bagian = tren_periode.pilih_kelompok(df, kolom, nilai[0])
    hasil = tren_periode.susun(bagian, app.selectbox(key="tren_waktu").value, None, *tren_periode.bawaan(df))
    assert blok.caption[1].value == tren_periode.teks_ringkasan(hasil)


def test_halaman_cetak_bawaan_lalu_tanpa_kolom(app):
    from src import ekspor_excel, halaman_cetak
    blok = next(e for e in app.expander if e.label == halaman_cetak.JUDUL)
    tabel = ekspor_excel.muat_tabel_semua()
    assert blok.caption[0].value == halaman_cetak.PENGANTAR
    assert app.selectbox(key="cetak_berkas").options == list(tabel)
    df = tabel[app.selectbox(key="cetak_berkas").value]
    kolom = halaman_cetak.kolom_bawaan(df)
    assert app.multiselect(key="cetak_kolom").value == kolom
    cetak = halaman_cetak.siapkan(df, kolom)
    assert blok.caption[1].value == halaman_cetak.teks_ringkasan(df, cetak)
    assert [b.label for b in blok.download_button] == ["⬇️ Unduh halaman cetak (.html)"]
    app.multiselect(key="cetak_kolom").set_value([]).run()
    assert not app.exception
    blok = next(e for e in app.expander if e.label == halaman_cetak.JUDUL)
    assert not blok.download_button and "minimal satu kolom" in blok.info[0].value
    app.multiselect(key="cetak_kolom").set_value(kolom).run()


def test_gabung_dua_berkas_bawaan_lalu_irisan(app):
    from src import ekspor_excel, gabung_berkas
    blok = next(e for e in app.expander if e.label == gabung_berkas.JUDUL)
    tabel = ekspor_excel.muat_tabel_semua()
    assert blok.caption[0].value == gabung_berkas.PENGANTAR
    assert app.selectbox(key="gabung_utama").options == list(tabel)
    assert app.selectbox(key="gabung_pelengkap").value == gabung_berkas.BERKAS_KANAN
    kiri, kanan = tabel[gabung_berkas.BERKAS_KIRI], tabel[gabung_berkas.BERKAS_KANAN]
    saran = gabung_berkas.saran_kunci(kiri, kanan)
    assert app.selectbox(key="gabung_kunci").options == [k.label for k in saran]
    hasil = gabung_berkas.gabung(kiri, kanan, saran[0].kiri, saran[0].kanan)
    assert blok.caption[1].value == gabung_berkas.teks_ringkasan(hasil)
    assert [b.label for b in blok.download_button] == ["⬇️ Unduh hasil gabungan (.csv)"]
    app.radio(key="gabung_cara").set_value(gabung_berkas.IRISAN).run()
    assert not app.exception
    blok = next(e for e in app.expander if e.label == gabung_berkas.JUDUL)
    assert len(blok.dataframe[0].value) == min(hasil.berpasangan + hasil.baris_tambahan, gabung_berkas.MAKS_TAMPIL)
    app.radio(key="gabung_cara").set_value(gabung_berkas.SEMUA).run()
