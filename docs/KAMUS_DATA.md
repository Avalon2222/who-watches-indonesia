# 📒 Kamus data · Who Watches Indonesia

Dibuat otomatis dari isi folder `data/` pada 11 Des 2026 20:08 WIB dengan `python -m src.kamus_data`. 3 berkas data, 15 kolom, 27.424 baris. Jenis kolom: 1 angka bulat, 1 tanggal, 13 teks.

| Berkas | Baris | Kolom | Jenis kolom |
|---|---:|---:|---|
| `katalog_satelit.csv` | 27.294 | 2 | 2 teks |
| `kode_negara.csv` | 121 | 4 | 4 teks |
| `satelit_indonesia.csv` | 9 | 9 | 1 angka bulat, 1 tanggal, 7 teks |

## `katalog_satelit.csv`

27.294 baris · 2 kolom

| Kolom | Jenis | Terisi | Unik | Min | Maks | Contoh |
|---|---|---:|---:|---|---|---|
| `# Sumber: GCAT (planet4589.org/space/gcat)` | teks | 27.294 | 5.943 |  |  | tanggal_luncur · 1957-10-04 · 1957-11-03 |
| ` CC BY 4.0. Dibangun 2026-11-02.` | teks | 27.294 | 1.935 |  |  | massa_kg · 84.0 · 508.0 |

## `kode_negara.csv`

121 baris · 4 kolom

| Kolom | Jenis | Terisi | Unik | Min | Maks | Contoh |
|---|---|---:|---:|---|---|---|
| `kode_gcat` | teks | 121 | 121 |  |  | AM · AO · AR |
| `iso2` | teks | 116 (95.9%) | 107 |  |  | AM · AO · AR |
| `negara` | teks | 121 | 119 |  |  | Armenia · Angola · Argentina |
| `bendera` | teks | 121 | 108 |  |  | 🇦🇲 · 🇦🇴 · 🇦🇷 |

## `satelit_indonesia.csv`

9 baris · 9 kolom

| Kolom | Jenis | Terisi | Unik | Min | Maks | Contoh |
|---|---|---:|---:|---|---|---|
| `norad` | angka bulat | 9 | 9 | 29709 | 65588 | 29709 · 41591 · 41603 |
| `nama` | teks | 9 | 9 |  |  | LAPAN-TUBSAT (LAPAN-A1) · BRIsat · LAPAN-A3 / LAPAN-IPB |
| `operator` | teks | 9 | 7 |  |  | LAPAN (kini BRIN) · PT Bank Rakyat Indonesia · LAPAN (kini BRIN) & IPB |
| `fungsi` | teks | 9 | 8 |  |  | Observasi Bumi & uji teknologi · Komunikasi (perbankan) · Observasi Bumi (kamera multispektral) &… |
| `orbit` | teks | 9 | 8 |  |  | LEO sun-synchronous ~630 km · GEO 150.5° BT · LEO sun-synchronous ~500 km |
| `diluncurkan` | tanggal | 9 | 9 | 2007-01-10 | 2025-09-12 | 2007-01-10 · 2016-06-18 · 2016-06-22 |
| `catatan` | teks | 9 | 9 |  |  | Satelit mikro pertama Indonesia; dibuat… · Satelit pertama di dunia yang dimiliki… · Pemantauan pertanian dan lalu lintas ka… |
| `sumber` | teks | 9 | 9 |  |  | Wikipedia: LAPAN-TUBSAT · Wikipedia: BRIsat · Wikipedia: LAPAN-A3 |
| `url_sumber` | teks | 9 | 9 |  |  | https://id.wikipedia.org/wiki/LAPAN-TUB… · https://id.wikipedia.org/wiki/BRIsat · https://id.wikipedia.org/wiki/LAPAN-A3 |
