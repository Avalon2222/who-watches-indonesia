# 🛰️ Who Watches Indonesia

[![tests](https://github.com/Avalon2222/who-watches-indonesia/actions/workflows/tests.yml/badge.svg)](https://github.com/Avalon2222/who-watches-indonesia/actions/workflows/tests.yml) [![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/) [![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE) [![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://who-watches-indonesia.streamlit.app)

> Peta live satelit di atas Indonesia: **satelit Indonesia** vs **satelit asing**, siapa yang sedang lewat sekarang,
> dan negara mana yang satelit militer serta satelit pencitraannya paling sering melintas di atas wilayah kita.
> Dihitung langsung dari elemen orbit publik (TLE) dengan Python, sgp4, Plotly, dan Streamlit.

## 🇬🇧 In English

**Look up. Someone is already looking down.** A live satellite tracker over Indonesia that separates Indonesian satellites from foreign ones, counts how often each country's military and imaging satellites pass over the archipelago, and shows which geostationary satellites are parked above it permanently.

- **See** every satellite above Indonesia right now, grouped by owner and mission.
- **Rank** countries by reconnaissance passes over the next 6 to 48 hours, military vs commercial.
- **Track** any satellite: ground track, orbit data, and its next passes over Indonesia.

**Built with:** Python, sgp4, pandas, NumPy, Plotly, Streamlit  
**Data:** Public orbital elements (TLE) from CelesTrak and the GCAT catalog (Jonathan McDowell)  
**Engineering:** Orbit propagation computed in-app (TLE → SGP4 → lat/lon), pytest suite with CI, and a scheduled TLE refresh workflow

*The rest of this README is in Indonesian.*

**🚀 Coba langsung di browser:** [who-watches-indonesia.streamlit.app](https://who-watches-indonesia.streamlit.app)

![Live map](docs/screenshots/01_live_map.png)

> ℹ️ **Disclaimer.** Seluruh data berasal dari **sumber publik**: elemen orbit dari CelesTrak dan katalog GCAT
> (Jonathan McDowell) untuk negara, operator, dan misi setiap satelit. Label "militer" atau "pengintai" mengikuti
> klasifikasi GCAT, bukan penilaian sendiri. Batas wilayah adalah poligon sketsa, bukan batas resmi. Proyek ini
> bersifat edukatif dan portofolio pribadi, bukan dokumen resmi, serta tidak berafiliasi dengan instansi mana pun.

## Latar belakang

Setiap hari ratusan satelit melintas di atas Indonesia, dan hampir semuanya bukan milik Indonesia. Sebagian hanya
satelit komunikasi atau navigasi yang kebetulan lewat; sebagian lagi memang dibuat untuk memotret, merekam sinyal,
atau mengawasi permukaan Bumi. Pertanyaannya sederhana: **siapa saja mereka, seberapa sering, dan jam berapa?**

Data untuk menjawabnya ternyata terbuka. Elemen orbit setiap satelit yang dilacak jaringan radar Amerika dipublikasikan
lewat CelesTrak, dan katalog GCAT mencatat negara, operator, dan misi setiap objek. Dengan model propagasi SGP4
semua posisi bisa dihitung sendiri, tanpa API berbayar. Proyek ini sekaligus menjadi latihan mekanika orbit dasar,
vektorisasi numpy untuk jutaan titik, dan uji titik-di-dalam-poligon.

## 🚀 Mulai dari sini

**Satelit negara mana saja yang melintas di atas Indonesia?** Buka aplikasinya, lalu coba tiga langkah ini:

1. **🛰️ Live map**: Lihat posisi satelit terkini, lalu nyalakan 🔄 Auto-refresh di sidebar supaya posisinya bergerak.
2. **👁️ Who's watching**: Lihat negara pemilik satelit yang paling sering lewat dan bandingkan dua negara.
3. **📡 Track a satellite**: Pilih satu satelit untuk melihat jejak daratnya dan ke mana satelit itu akan lewat.

Langkah yang sama juga tampil di aplikasi, di expander **🚀 Mulai dari sini** di atas deretan tab.

## Fitur

| Tab | Isi |
|---|---|
| 🛰️ Live map | Posisi semua satelit yang sedang berada di atas Indonesia saat ini, warna per kelompok (Indonesia / militer asing / pengintai sipil & komersial / lainnya), tabel dan grafik per negara. Auto-refresh 30 detik opsional |
| 👁️ Who's watching | Papan skor negara: jumlah lintasan satelit pengintai (pencitraan optik, radar, SIGINT, peringatan dini) di atas Indonesia dalam 6-48 jam ke depan, dipecah militer vs sipil/komersial. Heatmap jam lintasan (WIB), daftar satelit GEO yang menetap di atas wilayah, rincian per satelit |
| 🇮🇩 Satelit Indonesia | Sembilan satelit Indonesia yang masih aktif beserta operator, fungsi, slot orbit, dan posisi saat ini, serta perbandingan jumlah satelit aktif dengan negara tetangga |
| 📡 Track a satellite | Pilih satu satelit: jejak darat beberapa jam ke depan, data orbit, dan jadwal lintasan di atas Indonesia |
| 📋 Data & Sources | Sumber data, arti setiap kelompok, keterbatasan, dan tombol download CSV |
| 🧭 How it works | Diagram alur TLE → SGP4 → GMST → lintang/bujur → poligon, beserta konsep yang dipakai |
| 🎓 Learning mode | Toggle di sidebar: setiap tab menampilkan expander berisi rumus, potongan kode, dan penjelasan |

![Who's watching](docs/screenshots/02_who_watching.png)
![Satelit Indonesia](docs/screenshots/04_satelit_indonesia.png)

## Cara menjalankan

```bash
git clone https://github.com/Avalon2222/who-watches-indonesia.git
cd who-watches-indonesia
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Buka `http://localhost:8501`. Jalankan pengujian dengan `python -m pytest tests/ -v` (20 tes, tanpa internet).
Saat dibuka, aplikasi mengunduh TLE terbaru dari CelesTrak (±2,7 MB). Bila CelesTrak tidak terjangkau, aplikasi
memakai snapshot `data/tle_cadangan.txt` yang diperbarui setiap hari oleh GitHub Actions
(`.github/workflows/perbarui-tle.yml`), sehingga data orbit paling lama berumur sehari.

## Cara kerja (ringkas)

```mermaid
flowchart LR
    T[CelesTrak<br/>TLE ±16.000 satelit aktif] --> M[src/muat_data.py<br/>gabung TLE + katalog]
    G[GCAT<br/>negara · operator · misi] --> M
    M --> K[src/klasifikasi.py<br/>kode GCAT → kelompok]
    M --> O[src/orbit.py<br/>SGP4 → TEME → GMST → lat/lon]
    O --> W[src/wilayah.py<br/>poligon Indonesia, ray casting]
    K --> A[app.py]
    W --> A
    A --> P[Peta live, papan skor, jadwal lintasan]
```

| Modul | Yang dilakukan |
|---|---|
| `src/orbit.py` | `parse_tle` membaca TLE; `propagasi` menghitung posisi (n satelit × m waktu) dengan `SatrecArray`; `teme_ke_geodetik` memutar kerangka TEME ke Bumi memakai GMST lalu konversi WGS84; `hitung_lintasan` menghitung jumlah lintasan dan menit di atas wilayah dari matriks boolean |
| `src/wilayah.py` | Poligon sketsa wilayah Indonesia (46 titik) dan uji titik-di-dalam-poligon *ray casting* tervektorisasi |
| `src/klasifikasi.py` | Kelas GCAT (A/B/C/D) → operator; kategori GCAT (IMG, IMG-R, SIG, EW, COM, ...) → misi; keduanya → empat kelompok warna |
| `src/muat_data.py` | Unduh TLE live (dengan cadangan), baca katalog, gabungkan jadi satu tabel |
| `scripts/bangun_katalog.py` | Unduh dua tabel GCAT dan simpan katalog ringkas (27.000 payload) ke `data/katalog_satelit.csv` |

Definisi yang dipakai:

- **Di atas Indonesia** = titik sub-satelit (proyeksi tegak lurus satelit ke permukaan) berada di dalam poligon.
- **Satu lintasan** = satu deret menit berturut-turut di dalam poligon. Analisis memakai langkah 1 menit.
- **Pengintai** = misi IMG (pencitraan optik), IMG-R (radar), SIG (intai sinyal), atau EW (peringatan dini) menurut GCAT, apa pun operatornya.
- **Militer** = kelas operator D (defense) menurut GCAT.

## Data

| Data | Sumber | Keterangan |
|---|---|---|
| TLE semua satelit aktif | [CelesTrak](https://celestrak.org/NORAD/elements/) grup *active* | Diunduh saat aplikasi dibuka, di-cache 3 jam. Snapshot harian: `data/tle_cadangan.txt` (GitHub Actions, 05:23 WIB) |
| Negara, operator, kelas, misi per NORAD | [GCAT](https://planet4589.org/space/gcat/) tabel *satcat* dan *psatcat* | `data/katalog_satelit.csv`, dibangun dengan `scripts/bangun_katalog.py`. Lisensi CC BY 4.0 |
| Nama negara dan bendera | `data/kode_negara.csv` | Pemetaan kode GCAT → nama Indonesia |
| Catatan satelit Indonesia | `data/satelit_indonesia.csv` | Operator, fungsi, slot orbit, tautan Wikipedia per baris |

Rincian, lisensi, dan keterbatasan setiap sumber ada di [`data/SUMBER_DATA.md`](data/SUMBER_DATA.md).

## Yang ditemukan (snapshot November 2026)

- Dari ±15.900 objek aktif, hanya **9** milik Indonesia: 7 satelit komunikasi GEO dan 2 satelit observasi LAPAN. Menurut GCAT tidak ada satelit Indonesia yang dioperasikan militer.
- Dalam 24 jam, satelit pengintai **China** dan **Amerika Serikat** masing-masing melintas lebih dari seribu kali di atas poligon Indonesia; China didominasi satelit militer (Yaogan), Amerika didominasi konstelasi komersial (Planet, BlackSky, Capella, Umbra).
- Beberapa satelit militer GEO Amerika (peringatan dini, komunikasi) menetap tepat di atas wilayah Indonesia karena posisi khatulistiwa Indonesia memang strategis untuk mengamati Asia.
- Heatmap jam lintasan menunjukkan dua gelombang pagi dan malam, ciri orbit *sun-synchronous* satelit pencitraan.

Angka berubah setiap hari seiring TLE diperbarui; buka aplikasi untuk nilai terkini.

## Struktur repo

```
who-watches-indonesia/
├── app.py                    # UI Streamlit (sidebar, tab, grafik)
├── src/
│   ├── orbit.py              # TLE → posisi → lintasan (sgp4 + numpy)
│   ├── wilayah.py            # poligon Indonesia + ray casting
│   ├── klasifikasi.py        # kode GCAT → operator/misi/kelompok
│   └── muat_data.py          # TLE live/cadangan + katalog
├── scripts/
│   ├── bangun_katalog.py     # bangun data/katalog_satelit.csv dari GCAT
│   └── perbarui_tle.py       # snapshot TLE harian (dijalankan GitHub Actions)
├── data/                     # katalog, kode negara, catatan satelit Indonesia, TLE cadangan, SUMBER_DATA.md
├── docs/                     # BELAJAR.md, LATIHAN.md, screenshots/
├── tests/                    # pytest: wilayah, orbit, klasifikasi
└── requirements.txt
```

## Belajar dari proyek ini

- [`docs/BELAJAR.md`](docs/BELAJAR.md): penjelasan langkah demi langkah tentang TLE, SGP4, kerangka koordinat, poligon, dan cara kode ini disusun.
- [`docs/LATIHAN.md`](docs/LATIHAN.md): latihan bertingkat, dari mengubah warna sampai menghitung satelit yang bisa "melihat" Indonesia dari samping.

## Rencana berikutnya

- Jangkauan sensor: hitung lintasan dengan lebar sapuan (swath) per satelit, bukan hanya titik sub-satelit.
- Poligon resmi: ganti sketsa dengan GeoJSON batas ZEE Indonesia.
- Riwayat: simpan papan skor harian untuk melihat tren bulanan.
- Jadwal visibilitas: kapan sebuah satelit bisa dilihat mata telanjang dari kota tertentu.

## 📒 Kamus data

Setiap kolom di berkas CSV dan JSON folder `data/` dirangkum otomatis: jenis (angka bulat, angka desimal, tanggal,
boolean, kategori, atau teks), jumlah baris terisi, nilai unik, nilai terkecil dan terbesar, serta beberapa contoh.
Bagian **📒 Kamus data** di tab penjelasan menampilkannya per berkas dan bisa diunduh sebagai Markdown; salinan
yang sudah dibuat tersimpan di [`docs/KAMUS_DATA.md`](docs/KAMUS_DATA.md). Jenisnya ditebak dari isinya, jadi
kolom berisi `ya/tidak` tercatat sebagai boolean dan kolom tanggal berformat ISO 8601 tercatat sebagai tanggal.

Setelah data berubah, perbarui kamusnya:

```bash
python -m src.kamus_data          # tulis ulang docs/KAMUS_DATA.md
python -m src.kamus_data --cek    # pastikan berkas dan kolomnya masih sama (keluar 1 kalau beda)
```

## 📐 Sebaran & pencilan

Di tab penjelasan ada ekspander **📐 Sebaran & pencilan**. Pilih satu berkas data dan satu kolom angka; ringkasannya
memakai minimum, kuartil 1, median, kuartil 3, dan maksimum, yang tidak mudah tergeser satu nilai ekstrem seperti
rata-rata. Baris yang nilainya di bawah `Q1 - k × IQR` atau di atas `Q3 + k × IQR` (aturan Tukey, `k` = 1,5 untuk
pencilan umum atau 3 untuk pencilan ekstrem) ditandai sebagai pencilan, diurutkan dari yang paling jauh dari median,
dan bisa diunduh sebagai CSV untuk dicek satu per satu. Histogramnya menandai median dan kedua pagar.

Dari terminal:

```bash
python -m src.sebaran                                   # berkas dan kolom contoh
python -m src.sebaran data/katalog_satelit.csv massa_kg   # kolom lain di berkas mana pun
python -m src.sebaran data/katalog_satelit.csv massa_kg --pengali 3
```

Semua logikanya murni di `src/sebaran.py` dan diuji di `tests/test_sebaran.py`. Kuartil dihitung dengan interpolasi
linear seperti bawaan pandas, nilai yang tepat di pagar tidak dihitung sebagai pencilan, dan sel yang kosong atau bukan
angka tidak ikut dihitung tetapi jumlahnya selalu disebut di ringkasan. Pencilan bukan berarti salah: bisa salah ketik,
kejadian luar biasa, atau memang begitu datanya.

## 🧮 Tabel silang

Di tab penjelasan ada ekspander **🧮 Tabel silang**. Pilih satu berkas data lalu dua kolom kategori, satu untuk baris
dan satu untuk kolom; tiap sel berisi jumlah baris, total, atau rata-rata satu kolom angka untuk pasangan kategori itu.
Kolom tanggal ikut ditawarkan sebagai sumbu tahun. Paling banyak 6, 12, atau 25 kategori per sumbu yang dipertahankan;
sisanya dilipat menjadi satu baris atau kolom "lainnya" supaya jumlah di tepi tabel tetap utuh. Angkanya bisa dibaca
sebagai persen dari total, per baris, atau per kolom, digambar sebagai peta panas, dan diunduh sebagai CSV.

Dari terminal:

```bash
python -m src.tabel_silang                      # berkas contoh dengan pasangan kolom contoh
python -m src.tabel_silang data/katalog_satelit.csv kelas orbit_gcat  # jumlah baris per pasangan kategori
python -m src.tabel_silang data/katalog_satelit.csv kelas orbit_gcat total massa_kg
python -m src.tabel_silang data/katalog_satelit.csv kelas orbit_gcat --persen baris
```

Semua logikanya murni di `src/tabel_silang.py` dan diuji di `tests/test_tabel_silang.py`. Sumbu kategori memakai
aturan yang sama dengan 🏆 Klasemen, ditambah kolom angka bulat dengan sedikit nilai berbeda (tahun, kuartal). Sumbu
angka diurutkan menaik dan yang dilipat adalah nilai-nilai paling awal; sumbu lain diurutkan dari jumlah terbesar.
Baris yang salah satu kategorinya kosong tidak dihitung, tetapi jumlahnya selalu disebut di ringkasan.

## 🎛️ Saring tabel per kolom

Di tab penjelasan ada ekspander **🎛️ Saring tabel per kolom**. Pilih satu berkas data lalu kolom yang ingin disaring:
kolom angka disaring dengan penggeser rentang, kolom kategori dengan daftar nilai, dan kolom teks dengan potongan kata.
Semua syarat berlaku sekaligus, jumlah baris yang lolos selalu dilaporkan (juga kalau nol), dan hasilnya bisa diunduh
sebagai CSV lengkap walau layar hanya menampilkan 200 baris pertama.

Dari terminal, syarat ditulis sebagai teks pendek: `kolom=a..b` (rentang angka), `kolom=a|b` (salah satu nilai), dan
`kolom~kata` (mengandung potongan teks):

```bash
python -m src.penyaring                           # berkas contoh dengan syarat contoh
python -m src.penyaring data/katalog_satelit.csv  # tanpa syarat: jenis dan isi tiap kolom
python -m src.penyaring data/katalog_satelit.csv "negara_kode~CN" "orbit_gcat~LEO"
```

Semua logikanya murni di `src/penyaring.py` dan diuji di `tests/test_penyaring.py`. Jenis kolom dikenali dari isinya
(angka kalau 80 % selnya terbaca sebagai angka, kategori kalau nilai berbedanya 30 atau kurang, selebihnya teks), sel
kosong tidak pernah lolos syarat, dan pencocokan teks tidak peka huruf besar maupun aksen, sama seperti pencarian
global.

## ⚖️ Konsentrasi

Di tab penjelasan ada ekspander **⚖️ Konsentrasi**. Klasemen menunjukkan siapa yang terbesar, bagian ini menjawab
seberapa besar kendalinya: berapa kelas yang cukup untuk mencapai 80 % dari total (targetnya bisa diganti 50 atau 90 %),
lengkap dengan diagram Pareto dan unduh CSV. Sebarannya dirangkum dengan indeks Herfindahl-Hirschman (HHI), yaitu jumlah
kuadrat pangsa, dari mendekati 0 (tersebar) sampai 10.000 (semuanya milik satu kategori).

Dari terminal:

```bash
python -m src.konsentrasi                                # berkas dan ukuran bawaan
python -m src.konsentrasi data/katalog_satelit.csv kelas   # menurut jumlah baris
python -m src.konsentrasi data/katalog_satelit.csv --target 50
```

Semua logikanya murni di `src/konsentrasi.py` dan diuji di `tests/test_konsentrasi.py`. Sebutan "tersebar" (di bawah
1.000), "cukup terpusat", dan "terpusat" (1.800 ke atas) mengikuti patokan pedoman merger Amerika Serikat edisi 2023,
jadi untuk data selain pasar anggap sebagai gambaran kasar. Angkanya hanya menggambarkan isi berkas data di repo ini:
kategori yang tidak tercatat tentu tidak ikut terhitung.

## 🏆 Klasemen

Di tab penjelasan ada ekspander **🏆 Klasemen**. Pilih satu berkas data, kolom kategorinya (misalnya negara atau
provinsi), dan ukurannya: total, rata-rata, atau maksimum satu kolom angka, atau sekadar jumlah baris. Kategori lalu
diurutkan dari yang terbesar (atau terkecil) dalam grafik batang dan tabel, lengkap dengan pangsanya terhadap total;
kategori di luar daftar dilipat menjadi satu baris supaya totalnya tetap utuh.
Bawaannya `kelas` menurut total `massa_kg` pada `katalog_satelit.csv`, sepuluh teratas.

Dari terminal:

```bash
python -m src.klasemen                       # berkas contoh, kategori dan ukuran bawaan, 10 teratas
python -m src.klasemen data/katalog_satelit.csv kelas "jumlah baris" - 5 terbawah
```

Semua logikanya murni di `src/klasemen.py` dan diuji di `tests/test_klasemen.py`. Kolom kategori dikenali dari isinya
(teks dengan 2–500 nilai berbeda; tautan, pengenal, dan keterangan panjang dilewati), peringkat memakai aturan
kompetisi (nilai sama berbagi posisi dan posisi berikutnya dilompati), dan baris tanpa kategori dihitung lalu
dilaporkan, bukan dibuang diam-diam.

## 📈 Tren per periode

Di tab penjelasan ada ekspander **📈 Tren per periode**. Membandingkan dua periode bisa menyesatkan kalau salah satunya
kebetulan ekstrem, jadi bagian ini menampilkan seluruh perjalanannya: total, rata-rata, atau jumlah baris untuk setiap
tahun, bulan, minggu, hari, atau jam, lengkap dengan rata-rata bergerak dan unduh CSV. Datanya bisa dipersempit ke satu
kelompok saja. Bawaannya total `massa_kg` per tahun pada `katalog_satelit.csv`.

Dari terminal:

```bash
python -m src.tren_periode                     # berkas dan ukuran bawaan
python -m src.tren_periode data/katalog_satelit.csv tanggal_luncur --ukuran "jumlah baris" --jendela 5
python -m src.tren_periode data/katalog_satelit.csv --hanya "kelas=B"
```

Semua logikanya murni di `src/tren_periode.py` dan diuji di `tests/test_tren_periode.py`. Periode tanpa baris tetap
ditampilkan: nilainya 0 untuk total dan jumlah baris, kosong untuk rata-rata. Kalau data periode terakhir belum sampai
ujung periodenya, periode itu digambar pucat dan tidak ikut dibandingkan, supaya tahun yang baru berjalan tidak terbaca
sebagai penurunan. Untuk kolom yang hanya berisi tahun, penuh tidaknya tahun terakhir tidak bisa diketahui dari datanya.

## 📆 Bandingkan dua periode

Di tab penjelasan ada ekspander **📆 Bandingkan dua periode**. Pilih satu berkas data, kolom waktunya, dan satuan
periode (tahun, bulan, minggu, hari, atau jam), lalu dua periode ditampilkan berdampingan: jumlah baris serta total
dan rata-rata tiap kolom angka, dengan selisih dan persentase perubahannya. Bawaannya dua periode terakhir yang ada
datanya, misalnya `2025` dan `2026` pada `katalog_satelit.csv`.

Dari terminal:

```bash
python -m src.dua_periode                      # berkas contoh, dua periode terakhir
python -m src.dua_periode data/katalog_satelit.csv tanggal_luncur tahun 2025 2026
```

Semua logikanya murni di `src/dua_periode.py` dan diuji di `tests/test_dua_periode.py`. Kolom waktu dikenali dari
isinya (tanggal ISO, tahun, atau stempel waktu Unix), kolom pengenal seperti id, kode, IMO, dan MMSI serta koordinat
sengaja tidak dijumlahkan, dan periode yang kosong tidak ditawarkan supaya perbandingannya selalu punya isi.

## 🔍 Cari di semua data

Pertanyaan yang paling sering muncul saat membuka folder `data/` adalah "kata ini ada di berkas mana?". Bagian
**🔍 Cari di semua data** di tab penjelasan menjawabnya dengan satu kotak: ketik kata atau angka (minimal 2
karakter), lalu semua berkas CSV dan JSON di `data/` diperiksa sekaligus tanpa peka huruf besar maupun aksen.
Hasilnya berupa tabel berkas yang cocok (jumlah baris cocok, total baris, kolom tempat kata itu muncul) dan
beberapa contoh baris dengan kata kuncinya ditebalkan.

Logikanya ada di `src/pencarian.py` dan bisa dipakai langsung dari Python:

```python
from src import pencarian

for cocokan in pencarian.cari_di_data("Indonesia"):
    print(cocokan.berkas, cocokan.baris_cocok, cocokan.nama_kolom)
```

## 🔄 Apa yang berubah sejak cuplikan terakhir

Berkas di `data/` bisa berubah tanpa terasa, apalagi yang diperbarui otomatis. `data/cuplikan_data.json`
menyimpan cuplikan setiap berkas data pada satu titik waktu: jumlah baris, daftar kolom, ukuran, dan sidik
SHA-256 isinya. Bagian **🔄 Apa yang berubah sejak cuplikan terakhir** di tab penjelasan membandingkan data
yang sedang dipakai aplikasi dengan cuplikan itu, lalu menandai berkas yang baru, hilang, bertambah atau
berkurang baris, dan kolom yang berubah.

Setelah data baru diperiksa, perbarui cuplikannya:

```bash
python -m src.cuplikan          # tulis cuplikan baru
python -m src.cuplikan --cek    # hanya tampilkan perbedaan (keluar 1 kalau ada yang berubah)
```

## 🧩 Gabung dua berkas

Data di folder `data/` terpecah ke beberapa berkas yang saling merujuk lewat kode. Bagian **🧩 Gabung dua berkas**
menambahkan kolom dari satu berkas ke berkas lain. Contoh bawaannya melengkapi setiap satelit di katalog dengan nama
negara dan benderanya. Pasangan kolom yang cocok dicari dari isinya, dan hasilnya bisa diunduh sebagai CSV.

Dari terminal:

```bash
python -m src.gabung_berkas data/katalog_satelit.csv data/kode_negara.csv
python -m src.gabung_berkas data/katalog_satelit.csv data/kode_negara.csv --kunci negara_kode=kode_gcat --irisan --keluar gabungan.csv
```

Perintah pertama hanya menampilkan ringkasannya:

```text
katalog_satelit.csv + kode_negara.csv lewat negara_kode = kode_gcat
27.293 dari 27.293 baris mendapat pasangan (100,0 %).
```

Ringkasannya selalu menyebutkan baris yang tidak mendapat pasangan dan baris yang berlipat karena kuncinya berulang,
dua hal yang mudah terlewat saat menggabungkan di spreadsheet. Kunci kosong tidak pernah dianggap cocok. Logikanya ada
di `src/gabung_berkas.py` dan diuji di `tests/test_gabung_berkas.py`.

## 🖨️ Halaman cetak

Mencetak aplikasinya langsung dari peramban ikut membawa menu dan tombol. Bagian **🖨️ Halaman cetak** menyusun satu
berkas data menjadi halaman A4 yang bersih: ringkasan setiap kolom, tabel dengan judul kolom yang berulang di setiap
lembar, dan sumber datanya. Kolom dan jumlah barisnya bisa dipilih, dan kertasnya otomatis mendatar untuk tabel lebar.
Unduh berkas `.html`-nya, buka di peramban, lalu cetak atau simpan sebagai PDF.

Dari terminal:

```bash
python -m src.halaman_cetak data/katalog_satelit.csv
python -m src.halaman_cetak data/katalog_satelit.csv --kolom "norad,nama_gcat,pemilik" --baris 50 --keluar cetak.html
```

Kalau hanya sebagian baris atau kolom yang dicetak, halamannya menyebutkan berapa dari keseluruhannya. Logikanya ada di
`src/halaman_cetak.py` dan diuji di `tests/test_halaman_cetak.py`.

## 📗 Ekspor ke Excel

Lebih nyaman mengolah angka di spreadsheet? Bagian **📗 Ekspor ke Excel** di aplikasi menyediakan satu buku kerja
`.xlsx` berisi semua berkas tabel di `data/`: lembar **Daftar isi** di depan (nama lembar, berkas asal, jumlah baris
dan kolom, lengkap dengan tautan ke tiap lembar), lalu satu lembar per berkas dengan baris judul yang dibekukan dan
lebar kolom yang disesuaikan. Isi JSON bersarang ditulis sebagai teks, dan tabel yang melebihi batas baris Excel
dipotong dengan catatan di daftar isi. Isi yang sama selalu menghasilkan berkas yang sama persis.

Buku kerja yang sama bisa dibuat dan diperiksa dari terminal:

```bash
python -m src.ekspor_excel                       # tulis who-watches-indonesia-semua-tabel.xlsx
python -m src.ekspor_excel --cek who-watches-indonesia-semua-tabel.xlsx   # cocokkan isi lembar dengan data/ saat ini
```

## 📦 Paket data lengkap

Ingin mengolah ulang angkanya sendiri? Bagian **📦 Paket data lengkap** di aplikasi menyediakan satu ZIP berisi
semua berkas di `data/`, ditambah `docs/KAMUS_DATA.md`, `data/SUMBER_DATA.md`, `CITATION.cff`, dan `LICENSE`.
Di dalamnya ada `BACA_DULU.txt` dan `MANIFEST.csv` yang mencatat jumlah baris, ukuran, dan sidik SHA-256 setiap
berkas. Isi yang sama selalu menghasilkan ZIP yang sama persis, jadi dua unduhan mudah dibandingkan.

Paket yang sama bisa dibuat dan diperiksa dari terminal:

```bash
python -m src.paket_data                     # tulis who-watches-indonesia-paket-data.zip
python -m src.paket_data --cek who-watches-indonesia-paket-data.zip   # cocokkan isi ZIP dengan MANIFEST.csv
```

## 📚 Cara mengutip

Kalau angka, grafik, atau kode dari proyek ini kamu pakai di tulisan, presentasi, atau laporan, kutip seperti ini (gaya APA):

> Avalon2222. (2026). Who Watches Indonesia [Perangkat lunak]. GitHub. https://github.com/Avalon2222/who-watches-indonesia. Aplikasi web: https://who-watches-indonesia.streamlit.app.

Versi BibTeX, kutipan untuk setiap sumber data, dan tombol unduh `.bib` ada di aplikasi, bagian **📚 Cara mengutip** (satu tempat dengan glosarium). GitHub juga membaca [`CITATION.cff`](CITATION.cff), jadi tombol **Cite this repository** di sidebar repo langsung memberi format APA dan BibTeX.

Yang paling penting tetap sumber aslinya. Sebutkan juga:

- [CelesTrak GP element sets, grup active](https://celestrak.org/NORAD/elements/), CelesTrak. Lisensi: Bebas dengan atribusi CelesTrak
- [General Catalog of Artificial Space Objects (GCAT)](https://planet4589.org/space/gcat/), Jonathan C. McDowell. Lisensi: CC BY 4.0

## 🔢 Format angka ringkas

Angka besar lebih enak dibaca dalam bentuk ringkas. Modul `src/angka_singkat.py` menyediakan helper kecil
yang bisa dipakai di mana saja:

| Fungsi | Contoh | Hasil |
|---|---|---|
| `singkat(nilai)` | `singkat(2_500_000)` | `2,5 jt` |
| `ribuan(nilai, desimal)` | `ribuan(1234.5, 2)` | `1.234,50` |
| `persen_dari(bagian, total)` | `persen_dari(25, 200)` | `12,5%` |
| `format_tabel(df)` | semua kolom angka | teks siap tampil |

Satuan yang dipakai: `rb` (ribu), `jt` (juta), `M` (miliar), `T` (triliun). Nilai kosong ditampilkan sebagai `–`.
Coba langsung dari terminal:

```bash
python -m src.angka_singkat 1234567
# 1,2 jt	1.234.567
```

## Lisensi

Kode: MIT. Data mengikuti lisensi sumber masing-masing (lihat `data/SUMBER_DATA.md`).
