"""Mulai dari sini: beberapa langkah pertama untuk pengunjung baru.

APA: satu pertanyaan yang dijawab aplikasi ini, ditambah tiga langkah pendek yang menunjuk tab
yang tepat. MENGAPA: aplikasi ini punya banyak tab; pengunjung yang baru datang langsung tahu harus
mulai dari mana tanpa membaca README dulu. Daftar yang sama dipakai di app.py dan README, jadi
keduanya tidak bisa saling berbeda tanpa ketahuan oleh test.
"""
from __future__ import annotations

from collections.abc import Sequence

from src.panduan import kunci_halaman

IKON = "🚀"
JUDUL = f"{IKON} Mulai dari sini"
MAKS_LANGKAH = 5
BATAS_PANJANG = 160
KATA = "tab"
ANGKA = {1: "satu", 2: "dua", 3: "tiga", 4: "empat", 5: "lima"}

PERTANYAAN = 'Satelit negara mana saja yang melintas di atas Indonesia?'

# APA: (nama tab tanpa emoji, apa yang dilakukan di sana). MENGAPA: ikon tab boleh berganti
# tanpa perlu menyentuh daftar ini; pencocokan memakai panduan.kunci_halaman.
LANGKAH: list[tuple[str, str]] = [
    ('Live map', 'Lihat posisi satelit terkini, lalu nyalakan 🔄 Auto-refresh di sidebar supaya posisinya bergerak.'),
    ("Who's watching", 'Lihat negara pemilik satelit yang paling sering lewat dan bandingkan dua negara.'),
    ('Track a satellite', 'Pilih satu satelit untuk melihat jejak daratnya dan ke mana satelit itu akan lewat.'),
]


def cari_label(kunci: str, label_tab: Sequence[str]) -> str | None:
    """Label lengkap (dengan emoji) yang cocok dengan kunci, atau None kalau tidak ada."""
    target = kunci_halaman(kunci)
    for label in label_tab:
        if kunci_halaman(label) == target:
            return label
    return None


def langkah_mulai(label_tab: Sequence[str],
                  langkah: Sequence[tuple[str, str]] = LANGKAH) -> list[tuple[str, str]]:
    """Pasangan (label lengkap, teks) untuk langkah yang tab-nya ada. Langkah yang hilang dilewati."""
    hasil = []
    for kunci, teks in langkah:
        label = cari_label(kunci, label_tab)
        if label is not None and teks.strip():
            hasil.append((label, teks.strip()))
    return hasil


def periksa_langkah(label_tab: Sequence[str], langkah: Sequence[tuple[str, str]] = LANGKAH,
                    pertanyaan: str = PERTANYAAN) -> list[str]:
    """Daftar masalah pada pertanyaan dan langkah. List kosong berarti siap ditampilkan."""
    masalah = []
    if not pertanyaan.strip().endswith("?"):
        masalah.append("Pertanyaan pembuka harus diakhiri tanda tanya.")
    if not langkah:
        masalah.append("Belum ada langkah.")
    if len(langkah) > MAKS_LANGKAH:
        masalah.append(f"Terlalu banyak langkah ({len(langkah)}), maksimal {MAKS_LANGKAH}.")
    for i, (kunci, teks) in enumerate(langkah, start=1):
        if cari_label(kunci, label_tab) is None:
            masalah.append(f"Langkah {i}: {KATA} '{kunci}' tidak ditemukan.")
        if not teks.strip():
            masalah.append(f"Langkah {i}: teks kosong.")
        elif len(teks) > BATAS_PANJANG:
            masalah.append(f"Langkah {i}: teks terlalu panjang ({len(teks)} > {BATAS_PANJANG} karakter).")
        elif not teks.rstrip().endswith("."):
            masalah.append(f"Langkah {i}: teks harus diakhiri titik.")
    return masalah


def teks_mulai(label_tab: Sequence[str], langkah: Sequence[tuple[str, str]] = LANGKAH,
               pertanyaan: str = PERTANYAAN, kata: str = KATA) -> str:
    """Markdown untuk expander "Mulai dari sini": pertanyaan, daftar bernomor, dan catatan tips."""
    daftar = langkah_mulai(label_tab, langkah)
    if not daftar:
        return ""
    jumlah = ANGKA.get(len(daftar), str(len(daftar)))
    baris = [f"**{pertanyaan.strip()}** Coba {jumlah} langkah ini:", ""]
    baris += [f"{i}. **{label}**: {teks}" for i, (label, teks) in enumerate(daftar, start=1)]
    baris += ["", f"Tips singkat di atas setiap {kata} bisa dimatikan lewat **💡 Tips per tab** di sidebar."]
    return "\n".join(baris)
