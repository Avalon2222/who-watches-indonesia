"""
perbarui_tle.py - Mengunduh TLE terbaru dari CelesTrak dan menyimpannya ke data/tle_cadangan.txt.

Dijalankan setiap hari oleh GitHub Actions (.github/workflows/perbarui-tle.yml), sehingga aplikasi
selalu punya snapshot yang paling lama berumur sehari, meskipun server tempatnya berjalan tidak bisa
menjangkau CelesTrak. Bisa juga dijalankan manual:

    python scripts/perbarui_tle.py
"""

from __future__ import annotations

import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

URL = "https://celestrak.org/NORAD/elements/gp.php?GROUP=active&FORMAT=tle"
TUJUAN = Path(__file__).resolve().parent.parent / "data" / "tle_cadangan.txt"
MINIMAL_SATELIT = 5000   # jaga-jaga: jangan menimpa cadangan dengan respons yang terpotong
BATAS_UMUR = timedelta(days=3)   # cadangan selama ini masih dianggap cukup segar bila CelesTrak lagi down
HEADERS = {"User-Agent": "who-watches-indonesia/1.0 (+https://github.com/Avalon2222/who-watches-indonesia)"}


def umur_cadangan(path: Path | None = None, sekarang: datetime | None = None) -> timedelta | None:
    """Umur file cadangan berdasarkan baris kepala "diunduh ...Z". None bila tidak terbaca."""
    try:
        with (path or TUJUAN).open(encoding="utf-8") as f:
            kepala = f.readline()
    except OSError:
        return None
    cocok = re.search(r"diunduh (\d{4}-\d{2}-\d{2}T\d{2}:\d{2})Z", kepala)
    if not cocok:
        return None
    waktu = datetime.strptime(cocok.group(1), "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
    return (sekarang or datetime.now(timezone.utc)) - waktu


def cadangan_masih_layak(path: Path | None = None, sekarang: datetime | None = None) -> bool:
    umur = umur_cadangan(path, sekarang)
    return umur is not None and umur <= BATAS_UMUR


def main() -> int:
    for percobaan in range(1, 4):
        try:
            r = requests.get(URL, headers=HEADERS, timeout=90)
            r.raise_for_status()
            teks = r.text.replace("\r\n", "\n")
            jumlah = teks.count("\n1 ") + teks.startswith("1 ")
            if jumlah < MINIMAL_SATELIT:
                raise ValueError(f"hanya {jumlah} satelit, kemungkinan respons tidak lengkap")
            waktu = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
            kepala = f"# CelesTrak GROUP=active, diunduh {waktu}. Cadangan bila server tidak terjangkau.\n"
            TUJUAN.write_text(kepala + teks.strip() + "\n", encoding="utf-8")
            print(f"{jumlah} satelit disimpan ke {TUJUAN}")
            return 0
        except (requests.RequestException, ValueError) as e:
            print(f"percobaan {percobaan} gagal: {e}")
            time.sleep(20 * percobaan)
    # CelesTrak kadang timeout atau membalas 403 (rate limit). Selama cadangan lama masih segar,
    # biarkan saja dan coba lagi besok, jangan bikin workflow merah.
    if cadangan_masih_layak():
        print(f"::warning::CelesTrak tidak terjangkau, cadangan lama dipakai dulu (umur {umur_cadangan()}).")
        return 0
    print("::error::CelesTrak tidak terjangkau dan cadangan sudah lebih dari 3 hari.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
