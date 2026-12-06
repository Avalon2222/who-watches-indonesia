"""Tips singkat per tab.

APA: daftar tips pendek untuk setiap tab, plus fungsi murni untuk memilih tips yang tampil hari ini
dan memeriksa daftar tips. MENGAPA: pengunjung baru langsung tahu apa yang bisa dicoba di tab itu
tanpa membaca README dulu, dan tips berganti setiap hari supaya pengunjung lama tetap menemukan hal baru.
"""
from __future__ import annotations

import datetime as dt
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from zoneinfo import ZoneInfo

IKON = "💡"
BATAS_PANJANG = 160
ZONA = ZoneInfo("Asia/Jakarta")

# APA: kunci = nama tab tanpa emoji (huruf besar kecil bebas). MENGAPA: label tab boleh berganti ikon
# tanpa perlu menyentuh daftar ini.
TIPS: dict[str, list[str]] = {
    "Live map": [
        "Nyalakan 🔄 Auto-refresh di sidebar supaya posisi satelit bergerak setiap 30 detik.",
        "Ganti Area di sidebar untuk melihat satelit di atas Indonesia saja atau di kawasan sekitarnya.",
    ],
    "Who's watching": [
        "Pakai pilihan Negara pertama dan Negara kedua untuk membandingkan dua negara.",
        "Ubah Jendela analisis di sidebar untuk menghitung lintasan dalam rentang jam yang lain.",
    ],
    "Satelit Indonesia": [
        "Satelit GEO terlihat diam di peta karena ikut berputar bersama Bumi.",
        "Grafik perbandingan menunjukkan jumlah satelit aktif Indonesia dibanding negara tetangga.",
    ],
    "Track a satellite": [
        "Ketik nama satelit di kotak pilihan untuk mencarinya dengan cepat.",
        "Panjangkan jejak darat ke depan untuk melihat ke mana satelit itu akan lewat.",
    ],
    "Data & Sources": [
        "Unduh semua satelit aktif beserta klasifikasinya sebagai CSV.",
        "Tekan Refresh TLE di sidebar kalau ingin memakai elemen orbit terbaru.",
    ],
    "How it works": [
        "Bingung dengan satu istilah? Buka 📖 Glosarium istilah di tab ini dan ketik kata kuncinya.",
        "Buka 📅 Cakupan & kesegaran data untuk melihat rentang tanggal dan umur setiap dataset.",
    ],
}


def kunci_halaman(label: str) -> str:
    """Nama tab tanpa emoji atau simbol di depan, huruf kecil, spasi dirapikan.

    "🗺️ Peta dunia" -> "peta dunia", "🇮🇩  Indonesia" -> "indonesia".
    """
    teks = unicodedata.normalize("NFKC", str(label))
    awal = 0
    while awal < len(teks) and not teks[awal].isalnum():
        awal += 1
    return " ".join(teks[awal:].split()).casefold()


def tips_untuk(halaman: str, tips: Mapping[str, Sequence[str]] = TIPS) -> list[str]:
    """Daftar tips untuk satu tab (dicocokkan lewat kunci_halaman). Tab tanpa tips -> daftar kosong."""
    kunci = kunci_halaman(halaman)
    for nama, daftar in tips.items():
        if kunci_halaman(nama) == kunci:
            return [t for t in daftar if str(t).strip()]
    return []


def hari_ini() -> dt.date:
    """Tanggal sekarang menurut WIB, supaya tips berganti tengah malam WIB, bukan UTC."""
    return dt.datetime.now(ZONA).date()


def tip_hari_ini(halaman: str, tanggal: dt.date | dt.datetime | None = None,
                 tips: Mapping[str, Sequence[str]] = TIPS) -> str | None:
    """Satu tips untuk tab ini yang berganti setiap hari (urutan bergilir, bukan acak).

    Tanggal yang sama selalu memberi tips yang sama, jadi tips tidak berubah setiap kali halaman dimuat
    ulang. Setiap tab digeser berbeda supaya tidak semua tab menampilkan tips nomor sama.
    """
    daftar = tips_untuk(halaman, tips)
    if not daftar:
        return None
    if tanggal is None:
        tanggal = hari_ini()
    elif isinstance(tanggal, dt.datetime):
        tanggal = (tanggal.astimezone(ZONA) if tanggal.tzinfo else tanggal).date()
    geser = sum(map(ord, kunci_halaman(halaman)))
    return daftar[(tanggal.toordinal() + geser) % len(daftar)]


def teks_tip(tip: str) -> str:
    """Teks tips siap tampil di st.caption."""
    return f"{IKON} **Tips:** {tip.strip()}"


def periksa_tips(tips: Mapping[str, Sequence[str]], halaman: Iterable[str]) -> list[str]:
    """Daftar masalah: tab tanpa tips, tips untuk tab yang tidak ada, tips kosong, terlalu panjang, atau ganda."""
    masalah: list[str] = []
    kunci_tab = {kunci_halaman(h): h for h in halaman}
    kunci_tips = {kunci_halaman(n): n for n in tips}
    for kunci, label in kunci_tab.items():
        if kunci not in kunci_tips:
            masalah.append(f"Tab '{label}' belum punya tips")
    for kunci, nama in kunci_tips.items():
        if kunci not in kunci_tab:
            masalah.append(f"Tips '{nama}' tidak cocok dengan tab mana pun")
    for nama, daftar in tips.items():
        terlihat: set[str] = set()
        for tip in daftar:
            bersih = " ".join(str(tip).split())
            if not bersih:
                masalah.append(f"Tips kosong di '{nama}'")
            elif len(bersih) > BATAS_PANJANG:
                masalah.append(f"Tips terlalu panjang di '{nama}' ({len(bersih)} karakter)")
            elif bersih.casefold() in terlihat:
                masalah.append(f"Tips ganda di '{nama}': {bersih}")
            terlihat.add(bersih.casefold())
    return masalah


def tips_markdown(halaman: Sequence[str], tips: Mapping[str, Sequence[str]] = TIPS) -> str:
    """Semua tips dalam Markdown, satu judul per tab sesuai urutan dan label tab (lengkap dengan ikon)."""
    bagian = []
    for label in halaman:
        daftar = tips_untuk(label, tips)
        if daftar:
            bagian.append(f"**{label.strip()}**\n" + "\n".join(f"- {t}" for t in daftar))
    return "\n\n".join(bagian)
