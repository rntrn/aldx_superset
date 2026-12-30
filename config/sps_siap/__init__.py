"""Kesiapan produksi (L10): bolehkah server ini dipakai untuk data asli?

Satu kalimat di atas, bukan skor. Tiap baris punya akibat dan tautan untuk memperbaikinya. Isinya diambil dari
docs/27 (daftar periksa audit keamanan), tetapi DIPERIKSA OTOMATIS dari keadaan server saat ini.

    GET /kesiapan/                halaman (khusus Admin)
    GET /kesiapan/api/periksa     {kalimat, siap, perlu, total, butir:[...]}
    GET /kesiapan/api/laporan     sama, sebagai berkas JSON untuk diunduh
Hanya membaca.
"""
from __future__ import annotations

from sps_siap.periksa import periksa, ringkas  # noqa: F401


def daftarkan(app) -> None:
    from sps_siap.tampilan import bp
    app.register_blueprint(bp)
