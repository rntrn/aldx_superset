"""Laporan paginasi: tabel panjang dipecah menjadi halaman A4 dengan kepala, nomor halaman, subtotal, dan total akhir.

Server yang menghitung pemisahan halaman (agar hasil sama di layar dan di cetak/PDF); browser hanya menggambar.
Data lewat kueri Studio yang sama, jadi hak akses dan RLS tetap berlaku."""

from __future__ import annotations

from sps_ai import alat
from sps_studio import lembar

MAKS_BARIS = 5000
PER_HALAMAN = {"tegak": 38, "lintang": 22}
AGREGAT_TOTAL = ("SUM", "COUNT")      # hanya ukuran ini yang masuk akal dijumlahkan


def _angka(v) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def susun(spec: dict, arah: str = "tegak", per_halaman: int = 0, pecah: str = "") -> dict:
    """spec: spesifikasi tabel Studio {dataset_id, baris:[dimensi], kolom:[ukuran], filter?, judul?}.
    pecah: nama dimensi (label) yang memulai halaman baru tiap nilainya (dengan subtotal), atau ''."""
    arah = arah if arah in PER_HALAMAN else "tegak"
    per = max(5, min(int(per_halaman or PER_HALAMAN[arah]), 80))
    d = {**spec, "tanda": "tabel", "batas": MAKS_BARIS}
    t, lb = lembar.dari_dict(d)
    if not lb.dimensi:
        raise alat.InputSalah("Laporan butuh minimal satu kolom (dimensi) untuk baris.")
    lembar.periksa_tanda(lb)
    hasil = lembar.jalankan(t, lb)
    dim, uk = list(hasil["dimensi"]), list(hasil["ukuran"])
    kolom = dim + [u for u in uk if u not in dim]
    jumlahkan = [p.label for p in lb.ukuran_semua if not p.metrik and p.agg in AGREGAT_TOTAL]
    baris = hasil["baris"][:MAKS_BARIS]
    if pecah and pecah not in dim:
        raise alat.InputSalah(f"Kolom pemecah halaman '{pecah}' bukan salah satu kolom baris.")
    if pecah:
        baris = sorted(baris, key=lambda b: str(b.get(pecah)))
    kelompok: list[tuple[str, list[dict]]] = []
    if pecah:
        for b in baris:
            k = str(b.get(pecah))
            if not kelompok or kelompok[-1][0] != k:
                kelompok.append((k, []))
            kelompok[-1][1].append(b)
    else:
        kelompok = [("", baris)]

    def jumlah(rows: list[dict]) -> dict:
        return {c: round(sum(_angka(r.get(c)) or 0 for r in rows), 2) for c in jumlahkan}

    halaman: list[dict] = []
    for nama, rows in kelompok:
        potongan = [rows[i:i + per] for i in range(0, len(rows), per)] or [[]]
        for j, bagian in enumerate(potongan):
            halaman.append({"kelompok": nama, "baris": [[b.get(c) for c in kolom] for b in bagian],
                            "subtotal": jumlah(rows) if pecah and j == len(potongan) - 1 else None})
    return {"judul": lb.judul or "Laporan", "kolom": kolom, "jumlahkan": jumlahkan, "arah": arah, "per_halaman": per,
            "pecah": pecah, "halaman": halaman, "total": jumlah(baris) if jumlahkan else {},
            "jumlah_baris": len(baris), "terpotong": len(hasil["baris"]) > MAKS_BARIS,
            "dimensi": dim, "ukuran": uk}
