"""Halaman yang sedang dibuka -> id menu (NAV di sps_app/static/app.js) + isi panduannya.

Dipakai Asisten AI agar tahu halaman apa yang dilihat pengguna: nama halaman di konteks dan ringkasan
panduan di instruksi. Urutan pola penting: yang khusus lebih dulu (/studio-bebas sebelum /studio).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

FOLDER_BANTUAN = Path(__file__).resolve().parent.parent / "sps_app" / "static" / "bantuan"

POLA: tuple[tuple[str, str], ...] = (
    (r"/(app/?)?($|\?)|/superset/welcome", "beranda"),
    (r"/pusat-kendali/\?tab=hubungkan|/databaseview", "hubungkan"),
    (r"/pusat-kendali/\?tab=ekstrak", "ekstrak"),
    (r"/pusat-kendali/\?tab=ai\b", "sambungai"),
    (r"/pusat-kendali/\?tab=riwayat|/actionlog", "log"),
    (r"/pusat-kendali", "pusat"),
    (r"/tablemodelview", "dataset"),
    (r"/jejak-data", "jejak"),
    (r"/katalog", "katalog"),
    (r"/metrik", "metrik"),
    (r"/saya", "saya"),
    (r"/ml", "ml"),
    (r"/studio-bebas", "studiobebas"),
    (r"/studio/?\?(.*&)?tab=prep", "prep"),
    (r"/studio", "studio"),
    (r"/chart/", "studio"),
    (r"/explore", "explore"),
    (r"/kueri", "kueri"),
    (r"/sqllab/history", "riwayat"),
    (r"/sqllab", "sqllab"),
    (r"/savedqueryview", "tersimpan"),
    (r"/dashboard/list", "dashboard"),
    (r"/superset/dashboard/", "lihat-dashboard"),
    (r"/ruang-kerja", "ruangkerja"),
    (r"/kiriman", "kiriman"),
    (r"/asisten/?\?(.*&)?tab=story", "story"),
    (r"/asisten", "asisten"),
    (r"/report/", "langganan"),
    (r"/alert/", "peringatan"),
    (r"/berkas", "berkas"),
    (r"/sematkan", "sematkan"),
    (r"/desktop", "desktop"),
    (r"/izin", "izin"),
    (r"/panduan", "panduan"),
    (r"/users", "pengguna"),
    (r"/roles", "role"),
    (r"/lihat-sebagai", "lihatsebagai"),
    (r"/rowlevelsecurity", "rls"),
    (r"/kesehatan-kueri", "kesehatan"),
    (r"/kesiapan", "siap"),
    (r"/akses", "akses"),
    (r"/ulasan/moderasi", "moderasi"),
)
_POLA = tuple((re.compile(p), r) for p, r in POLA)
# Halaman tanpa entri panduan sendiri
CADANGAN = {"panduan": {"judul": "Panduan", "ringkas": "Kumpulan panduan cara memakai aplikasi."}}


def dari_alamat(alamat: str) -> str | None:
    return next((r for p, r in _POLA if p.match(str(alamat or ""))), None)


def bantuan(rute: str | None, bahasa: str = "id") -> dict:
    if not rute:
        return {}
    berkas = FOLDER_BANTUAN / f"{bahasa}.json"
    if not berkas.exists():
        berkas = FOLDER_BANTUAN / "id.json"
    try:
        data = json.loads(berkas.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data.get(rute) or CADANGAN.get(rute) or {}


def tentang(alamat: str, bahasa: str = "id") -> str:
    """Blok instruksi sistem tentang halaman aktif (teks aplikasi sendiri, bukan data pengguna)."""
    b = bantuan(dari_alamat(alamat), bahasa)
    if not b:
        return ""
    teks = f"TENTANG HALAMAN INI (dari panduan aplikasi): {b.get('judul', '')}. {b.get('ringkas', '')}"
    langkah = b.get("langkah") or []
    if langkah:
        teks += "\nLangkah di halaman ini: " + " ".join(f"{i}) {l}" for i, l in enumerate(langkah[:5], 1))
    return teks[:900] + ("\nBila yang diminta tidak bisa Anda kerjakan dengan alat yang ada, jelaskan caranya "
                         "menurut panduan ini; jangan mengaku bisa mengubah halaman.")
