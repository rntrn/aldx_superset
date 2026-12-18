"""Model data kanvas Studio Bebas + pembersihan masukan dari browser.

Bentuk berkas (JSON, versi 1):
    {"versi": 1, "nama": "Penjualan Nusantara", "templat": "laporan",
     "tema": {"suasana": "biru", "varian": "terang"},
     "lebar": 900, "tinggi": 600,
     "objek": [{"id": "a", "jenis": "teks", "x": 30, "y": 20, "w": 840, "h": 66, "z": 1, ...properti jenis...}]}

Koordinat & ukuran memakai satuan kanvas (900 x 600 bawaan); browser menskalakan ke layar. Tanpa grid kaku:
letakkan di mana saja. z = lapisan (besar = di depan).

Jenis & propertinya (semua teks dipotong; di browser selalu ditulis sebagai teks biasa, tidak pernah HTML):
    teks    teks, peran ("judul" | "isi")
    kpi     judul, nilai, ket                (angka utama; isi manual di paket ini)
    chart   judul, bentuk ("garis"|"batang"), chart_id (0 = contoh; >0 = chart Studio yang disematkan)
    peta    judul, chart_id
    filter  judul, pilihan [teks...], aktif (indeks)
    gambar  gambar (id 32 hex dari /studio/api/gambar), alt
"""

from __future__ import annotations

import re
from typing import Any

VERSI = 1
LEBAR, TINGGI = 900, 600
MAKS_OBJEK = 60
MAKS_NAMA = 80
MAKS_TEKS = 2000
MAKS_PILIHAN = 12
JENIS = ("teks", "kpi", "chart", "peta", "filter", "gambar")
NAMA_JENIS = {"teks": "Teks", "kpi": "Angka (KPI)", "chart": "Chart", "peta": "Peta", "filter": "Filter", "gambar": "Gambar"}
MIN_UKURAN = {"teks": (60, 30), "kpi": (90, 60), "chart": (120, 80), "peta": (120, 80), "filter": (100, 50), "gambar": (40, 40)}
BENTUK = ("garis", "batang")
PERAN = ("judul", "isi")
_ID = re.compile(r"^[A-Za-z0-9_-]{1,24}$")
_GAMBAR = re.compile(r"^[0-9a-f]{32}$")


class DataSalah(ValueError):
    """Masukan kanvas tidak sah (pesan untuk pengguna)."""


def _teks(v: Any, maks: int) -> str:
    return str(v if v is not None else "").replace("\x00", "").strip()[:maks]


def _angka(v: Any, bawah: int, atas: int, bawaan: int) -> int:
    try:
        n = round(float(v))
    except (TypeError, ValueError):
        return bawaan
    return max(bawah, min(atas, n))


def _int_pos(v: Any) -> int:
    try:
        n = int(v)
    except (TypeError, ValueError):
        return 0
    return n if 0 < n < 2_000_000_000 else 0


def bersihkan_objek(o: Any, dipakai: set[str]) -> dict:
    if not isinstance(o, dict):
        raise DataSalah("Objek kanvas tidak terbaca.")
    jenis = o.get("jenis")
    if jenis not in JENIS:
        raise DataSalah(f"Jenis objek tidak dikenal: {_teks(jenis, 20) or '(kosong)'}.")
    oid = str(o.get("id") or "")
    if not _ID.match(oid) or oid in dipakai:
        raise DataSalah("Id objek tidak sah atau ganda.")
    dipakai.add(oid)
    mw, mh = MIN_UKURAN[jenis]
    b = {"id": oid, "jenis": jenis,
         "x": _angka(o.get("x"), 0, LEBAR * 4, 0), "y": _angka(o.get("y"), 0, TINGGI * 4, 0),
         "w": _angka(o.get("w"), mw, LEBAR * 4, 240), "h": _angka(o.get("h"), mh, TINGGI * 4, 120),
         "z": _angka(o.get("z"), 0, 9999, 1)}
    if jenis == "teks":
        b.update(teks=_teks(o.get("teks"), MAKS_TEKS), peran=o.get("peran") if o.get("peran") in PERAN else "isi")
    elif jenis == "kpi":
        b.update(judul=_teks(o.get("judul"), 80), nilai=_teks(o.get("nilai"), 40), ket=_teks(o.get("ket"), 120))
    elif jenis in ("chart", "peta"):
        b.update(judul=_teks(o.get("judul"), 80), chart_id=_int_pos(o.get("chart_id")))
        if jenis == "chart":
            b["bentuk"] = o.get("bentuk") if o.get("bentuk") in BENTUK else "garis"
    elif jenis == "filter":
        pil = o.get("pilihan")
        pil = [_teks(p, 40) for p in pil] if isinstance(pil, list) else []
        pil = [p for p in pil if p][:MAKS_PILIHAN]
        b.update(judul=_teks(o.get("judul"), 80), pilihan=pil, aktif=_angka(o.get("aktif"), 0, max(len(pil) - 1, 0), 0))
    elif jenis == "gambar":
        g = str(o.get("gambar") or "")
        b.update(gambar=g if _GAMBAR.match(g) else "", alt=_teks(o.get("alt"), 120))
    return b


def bersihkan(d: Any) -> dict:
    """Validasi seluruh kanvas dari browser -> bentuk baku. Melempar DataSalah bila tidak sah."""
    from sps_studio_bebas import tema as _tema
    if not isinstance(d, dict):
        raise DataSalah("Berkas kanvas tidak terbaca.")
    daftar = d.get("objek")
    if not isinstance(daftar, list):
        raise DataSalah("Kanvas tidak punya daftar objek.")
    if len(daftar) > MAKS_OBJEK:
        raise DataSalah(f"Terlalu banyak objek (maksimal {MAKS_OBJEK}).")
    dipakai: set[str] = set()
    t = d.get("tema") if isinstance(d.get("tema"), dict) else {}
    suasana = t.get("suasana") if t.get("suasana") in _tema.SUASANA else _tema.BAWAAN["suasana"]
    varian = t.get("varian") if t.get("varian") in _tema.VARIAN else _tema.BAWAAN["varian"]
    from sps_studio_bebas import templat as _templat
    return {"versi": VERSI, "nama": _teks(d.get("nama"), MAKS_NAMA) or "Kanvas tanpa judul",
            "templat": d.get("templat") if d.get("templat") in _templat.TEMPLAT else "",
            "tema": {"suasana": suasana, "varian": varian}, "lebar": LEBAR, "tinggi": TINGGI,
            "objek": [bersihkan_objek(o, dipakai) for o in daftar]}


def kosong(nama: str = "") -> dict:
    return bersihkan({"nama": nama, "objek": []})
