"""Batas wilayah buatan sendiri (V10): unggah GeoJSON, dipakai chart "Peta batas sendiri" di Studio.

Berkas dibersihkan: hanya Polygon/MultiPolygon, hanya satu properti nama yang disimpan (bukan seluruh properti), koordinat dibulatkan
(4 desimal, ~11 m) dan harus berada dalam rentang bumi. Batas ukuran dijaga agar peramban tetap lancar.

    simpan(nama, geojson, properti, pemilik) -> {"id", "nama", "jumlah", "properti"}
    daftar() / ambil(id) / hapus(id, pengguna, admin)
    kandidat_properti(geojson) -> daftar nama properti bertipe teks (untuk dipilih pengguna)
"""
from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, Text, delete, insert, select

_meta = MetaData()
BATAS = Table("sps_batas", _meta, Column("id", Integer, primary_key=True, autoincrement=True), Column("nama", String(80)),
              Column("properti", String(80)), Column("jumlah", Integer), Column("geojson", Text), Column("pemilik", String(128)),
              Column("dibuat", DateTime))
MAKS_BYTE = 8 * 1024 * 1024
MAKS_FITUR = 3000
MAKS_TITIK = 400_000
MAKS_BATAS = 30
_siap = False


def _salah(pesan: str):
    from sps_ai import alat
    raise alat.InputSalah(pesan)


def _mesin():
    global _siap
    from superset import db
    if not _siap:
        _meta.create_all(bind=db.engine, checkfirst=True)
        _siap = True
    return db.engine


def _fitur(geo) -> list[dict]:
    if not isinstance(geo, dict):
        _salah("Berkas bukan GeoJSON yang sah.")
    if geo.get("type") == "FeatureCollection" and isinstance(geo.get("features"), list):
        return [f for f in geo["features"] if isinstance(f, dict)]
    if geo.get("type") == "Feature":
        return [geo]
    _salah("GeoJSON harus berupa FeatureCollection (kumpulan wilayah).")


def kandidat_properti(geo) -> list[str]:
    hitung: dict[str, int] = {}
    fitur = _fitur(geo)
    for f in fitur[:500]:
        for k, v in (f.get("properties") or {}).items():
            if isinstance(v, str) and v.strip():
                hitung[str(k)] = hitung.get(str(k), 0) + 1
    return [k for k, n in sorted(hitung.items(), key=lambda a: -a[1]) if n >= max(1, len(fitur[:500]) // 2)]


def _bulat(titik) -> list[float]:
    if not isinstance(titik, (list, tuple)) or len(titik) < 2 or not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in titik[:2]):
        _salah("Koordinat tidak sah (harus angka [bujur, lintang]).")
    x, y = float(titik[0]), float(titik[1])
    if not (-180 <= x <= 180 and -90 <= y <= 90):
        _salah("Koordinat di luar rentang bumi. Gunakan lintang/bujur (WGS84), bukan UTM.")
    return [round(x, 4), round(y, 4)]


def bersihkan(geo, properti: str | None) -> tuple[dict, str, int]:
    """-> (GeoJSON bersih dengan properti NAMA, nama properti yang dipakai, jumlah wilayah)."""
    fitur = _fitur(geo)
    if not fitur:
        _salah("Tidak ada wilayah di berkas ini.")
    if len(fitur) > MAKS_FITUR:
        _salah(f"Terlalu banyak wilayah ({len(fitur)}); maksimal {MAKS_FITUR}. Sederhanakan berkas.")
    cand = kandidat_properti(geo)
    prop = properti or (cand[0] if cand else "")
    if not prop or (cand and prop not in cand):
        _salah("Pilih properti yang berisi nama wilayah" + (f" (tersedia: {', '.join(cand[:8])})." if cand else ": berkas ini tidak punya properti teks."))
    titik, hasil, nama_ada = 0, [], set()
    for f in fitur:
        g = f.get("geometry") or {}
        jenis = g.get("type")
        if jenis not in ("Polygon", "MultiPolygon"):
            _salah(f"Hanya Polygon/MultiPolygon yang diterima (ditemukan {jenis or 'tanpa geometri'}).")
        polis = [g.get("coordinates")] if jenis == "Polygon" else g.get("coordinates")
        baru = []
        for poli in polis or []:
            cincin = []
            for ring in poli or []:
                r = []
                for t in ring or []:
                    b = _bulat(t)
                    if not r or r[-1] != b:
                        r.append(b)
                    titik += 1
                    if titik > MAKS_TITIK:
                        _salah(f"Terlalu rinci (lebih dari {MAKS_TITIK:,} titik). Sederhanakan batasnya dulu (mis. mapshaper.org).".replace(",", "."))
                if len(r) >= 4:
                    cincin.append(r)
            if cincin:
                baru.append(cincin)
        nama = str((f.get("properties") or {}).get(prop) or "").strip()[:120]
        if not nama:
            _salah(f"Ada wilayah tanpa nama di properti '{prop}'.")
        if nama in nama_ada:
            _salah(f"Nama wilayah ganda: '{nama}'. Nama harus unik agar data bisa dicocokkan.")
        nama_ada.add(nama)
        if baru:
            hasil.append({"type": "Feature", "properties": {"NAMA": nama}, "geometry": {"type": "MultiPolygon", "coordinates": baru}})
    if not hasil:
        _salah("Tidak ada bentuk wilayah yang bisa dipakai (cincin kurang dari 4 titik).")
    return {"type": "FeatureCollection", "features": hasil}, prop, len(hasil)


def simpan(nama: str, geo, properti: str | None, pemilik: str) -> dict:
    nama = (nama or "").strip()[:80]
    if not nama:
        _salah("Beri nama untuk batas wilayah ini.")
    bersih, prop, n = bersihkan(geo, properti)
    teks = json.dumps(bersih, separators=(",", ":"), ensure_ascii=False)
    if len(teks.encode("utf-8")) > MAKS_BYTE:
        _salah("Berkas hasil pembersihan masih terlalu besar (maksimal 8 MB). Sederhanakan batasnya.")
    with _mesin().begin() as c:
        if len(c.execute(select(BATAS.c.id)).all()) >= MAKS_BATAS:
            _salah(f"Sudah ada {MAKS_BATAS} batas wilayah; hapus yang tak dipakai dulu.")
        rid = c.execute(insert(BATAS).values(nama=nama, properti=prop, jumlah=n, geojson=teks, pemilik=pemilik, dibuat=datetime.now())).inserted_primary_key[0]
    return {"id": int(rid), "nama": nama, "jumlah": n, "properti": prop}


def daftar() -> list[dict]:
    with _mesin().connect() as c:
        return [{"id": r.id, "nama": r.nama, "jumlah": r.jumlah, "pemilik": r.pemilik, "dibuat": r.dibuat.strftime("%Y-%m-%d %H:%M")}
                for r in c.execute(select(BATAS.c.id, BATAS.c.nama, BATAS.c.jumlah, BATAS.c.pemilik, BATAS.c.dibuat).order_by(BATAS.c.nama))]


def ambil(batas_id: int) -> dict:
    with _mesin().connect() as c:
        r = c.execute(select(BATAS.c.geojson).where(BATAS.c.id == batas_id)).first()
    if r is None:
        _salah("Batas wilayah tidak ada.")
    return json.loads(r[0])


def hapus(batas_id: int, pengguna: str, admin: bool) -> None:
    from sps_ai import alat
    with _mesin().begin() as c:
        r = c.execute(select(BATAS.c.pemilik).where(BATAS.c.id == batas_id)).first()
        if r is None:
            _salah("Batas wilayah tidak ada.")
        if not (admin or r[0] == pengguna):
            raise alat.IzinDitolak("Hanya pemilik atau Admin yang boleh menghapus.")
        c.execute(delete(BATAS).where(BATAS.c.id == batas_id))
