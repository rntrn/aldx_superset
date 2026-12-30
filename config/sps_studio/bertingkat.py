"""Kalkulasi bertingkat (setara LOD FIXED Tableau): agregat per kelompok yang TIDAK ikut filter lembar (V03, W20).

Spesifikasi di lembar kerja (kunci `bertingkat`, daftar):
    {"nama": "Total cabang", "field": "total", "agg": "SUM", "kelompok": ["kd_cabang"], "ikut_filter": false}

Nilai dihitung dengan kueri terpisah per kelompok di database (aturan baris/RLS berlaku), lalu ditempelkan ke tiap baris hasil
lembar menurut nilai kelompoknya. `kelompok` harus bagian dari dimensi lembar; kosong = total seluruh data.
Berguna untuk persen terhadap induk: ukuran biasa dibagi kolom bertingkat.
"""
from __future__ import annotations

from sps_ai import alat

MAKS = 5
BATAS_KELOMPOK = 10000


def parse(t, daftar, dimensi: list[str], agregat: tuple[str, ...]) -> list[dict]:
    hasil: list[dict] = []
    for d in daftar or []:
        if not isinstance(d, dict):
            continue
        nama = str(d.get("nama") or "").strip()[:60]
        if not nama:
            raise alat.InputSalah("Kalkulasi bertingkat butuh nama.")
        agg = str(d.get("agg") or "SUM").upper()
        if agg not in agregat:
            raise alat.InputSalah(f"Agregasi '{agg}' tidak dikenal.")
        kolom = str(d.get("field") or "")
        if kolom != "__baris__":
            kolom = alat._kolom_sah(t, kolom)
        kelompok = [alat._kolom_sah(t, str(k)) for k in d.get("kelompok") or []]
        if len(set(kelompok)) != len(kelompok):
            raise alat.InputSalah("Kelompok bertingkat berisi kolom ganda.")
        asing = [k for k in kelompok if k not in dimensi]
        if asing:
            raise alat.InputSalah(f"Kelompok bertingkat harus bagian dari dimensi lembar (tidak ada: {', '.join(asing)}).")
        if nama in dimensi or any(h["nama"] == nama for h in hasil):
            raise alat.InputSalah(f"Nama '{nama}' sudah dipakai.")
        hasil.append({"nama": nama, "field": kolom, "agg": "COUNT" if kolom == "__baris__" else agg, "kelompok": kelompok,
                      "ikut_filter": bool(d.get("ikut_filter"))})
        if len(hasil) > MAKS:
            raise alat.InputSalah(f"Paling banyak {MAKS} kalkulasi bertingkat per lembar.")
    return hasil


def _metrik(b: dict) -> dict:
    if b["field"] == "__baris__":
        return {"expressionType": "SQL", "sqlExpression": "COUNT(*)", "label": "nilai"}
    return {"expressionType": "SIMPLE", "column": {"column_name": b["field"]}, "aggregate": b["agg"], "label": "nilai"}


def terapkan(t, daftar: list[dict], baris: list[dict], saring: list[dict]) -> list[str]:
    """Tambahkan kolom bertingkat ke `baris` (diubah di tempat). Kembalikan nama kolom yang ditambahkan."""
    for b in daftar:
        peta = {}
        semua = alat.jalankan_objek(t, [_metrik(b)], b["kelompok"], saring if b["ikut_filter"] else [], [], BATAS_KELOMPOK)
        for r in semua["baris"]:
            peta[tuple(r.get(k) for k in b["kelompok"])] = r.get("nilai")
        for r in baris:
            r[b["nama"]] = peta.get(tuple(r.get(k) for k in b["kelompok"]))
    return [b["nama"] for b in daftar]
