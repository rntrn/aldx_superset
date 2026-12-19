"""Profil kolom pada node mana pun di alur v2 (PK 3.5): jumlah baris, null, unik, min/maks, 5 nilai teratas, tipe.

Dihitung dari SELECT node yang sama dengan pratinjau (`alur._alur_node(..., pakai_rls=True)`), jadi tiap sumber dibaca
lewat RLS pengguna yang membuka: pengguna tidak pernah melihat angka dari baris yang tidak boleh dilihatnya.

Batas supaya satu klik tidak membebani database:
  BATAS_BARIS  profil dihitung atas paling banyak sekian baris pertama node (`terpotong` = true bila mungkin lebih banyak)
  MAKS_KOLOM   paling banyak sekian kolom per permintaan (minta kolom tertentu lewat `kolom`)
  BATAS_DETIK  anggaran waktu; nilai teratas kolom yang tidak sempat dihitung dilaporkan lewat `tidak_lengkap`

    profil(graf, node=None, kolom=None) -> {"node", "baris", "terpotong", "batas_baris", "tidak_lengkap", "kolom": [...]}
    profil_alur(t, alur, kolom=None)    -> sama, untuk SELECT yang sudah disusun (dipakai uji)
"""

from __future__ import annotations

import datetime
import decimal
import time
from typing import Any

from sqlalchemy import Boolean, Date, DateTime, Integer, Numeric, String, func, literal_column, select

from sps_ai import alat

from . import alur, prep

BATAS_BARIS = 100_000
MAKS_KOLOM = 60
BATAS_DETIK = 20
TOP = 5
PANJANG_NILAI = 60


def _aman(v: Any) -> Any:
    """Nilai sel -> nilai yang aman di JSON (tanggal/desimal jadi teks/angka, teks panjang dipotong)."""
    if v is None or isinstance(v, bool):
        return v
    if isinstance(v, decimal.Decimal):
        return float(v)
    if isinstance(v, (int, float)):
        return None if v != v else v                                    # NaN -> null
    if isinstance(v, (datetime.datetime, datetime.date)):
        return v.isoformat()
    t = str(v)
    return t if len(t) <= PANJANG_NILAI else t[:PANJANG_NILAI - 1] + "…"


def _tipe(sa_tipe: Any, contoh: Any) -> str:
    """angka | tanggal | teks | boolean | lain. Kolom dataset belum bertipe di SQLAlchemy -> ditebak dari nilai nyata."""
    if isinstance(sa_tipe, Boolean):
        return "boolean"
    if isinstance(sa_tipe, (Integer, Numeric)):
        return "angka"
    if isinstance(sa_tipe, (Date, DateTime)):
        return "tanggal"
    if isinstance(sa_tipe, String):
        return "teks"
    if isinstance(contoh, bool):
        return "boolean"
    if isinstance(contoh, (int, float, decimal.Decimal)):
        return "angka"
    if isinstance(contoh, (datetime.date, datetime.datetime)):
        return "tanggal"
    if isinstance(contoh, str):
        return "teks"
    return "lain" if contoh is not None else "kosong"


def _jalankan(t, query) -> list[tuple]:
    sql = str(query.compile(dialect=t.database.get_dialect(), compile_kwargs={"literal_binds": True}))
    df = t.database.get_df(sql, catalog=t.catalog, schema=t.schema)
    df = df.astype(object).where(df.notna(), None)
    return [tuple(r) for r in df.itertuples(index=False, name=None)]


def _statistik(t, dasar, nama: list[str]) -> tuple[int, dict[str, dict]]:
    """(jumlah baris, {kolom: {terisi, unik, min, maks}}). Satu kueri; bila gagal (mis. min() pada boolean) per kolom."""
    def kolom_stat(k):
        c = dasar.c[k]
        return [func.count(c), func.count(func.distinct(c)), func.min(c), func.max(c)]

    def baca(baris, urut):
        hasil = {}
        for i, k in enumerate(urut):
            terisi, unik, kecil, besar = baris[1 + 4 * i: 5 + 4 * i]
            hasil[k] = {"terisi": int(terisi or 0), "unik": int(unik or 0), "min": kecil, "maks": besar}
        return hasil

    try:
        q = select(func.count(literal_column("*")), *[e for k in nama for e in kolom_stat(k)]).select_from(dasar)
        baris = _jalankan(t, q)[0]
        return int(baris[0] or 0), baca(baris, nama)
    except Exception:  # noqa: BLE001 - satu kolom bermasalah tidak boleh menggagalkan semuanya
        total, hasil = 0, {}
        for k in nama:
            try:
                baris = _jalankan(t, select(func.count(literal_column("*")), *kolom_stat(k)).select_from(dasar))[0]
                total = int(baris[0] or 0)
                hasil.update(baca(baris, [k]))
            except Exception as exc:  # noqa: BLE001
                hasil[k] = {"galat": str(exc).split("\n")[0][:160]}
        return total, hasil


def profil_alur(t, a: prep.Alur, kolom: list[str] | None = None, batas_baris: int = BATAS_BARIS,
                batas_detik: float = BATAS_DETIK) -> dict:
    mulai = time.time()
    if kolom:
        nama = [prep._cari(a.kolom, k) for k in kolom]
    else:
        nama = list(a.kolom)
    kena_batas = len(nama) > MAKS_KOLOM
    nama = nama[:MAKS_KOLOM]
    dasar = a.query.limit(batas_baris).subquery("profil")
    total, stat = _statistik(t, dasar, nama) if nama else (0, {})
    hasil, tidak_lengkap = [], kena_batas
    for k in nama:
        s = stat.get(k, {})
        if "galat" in s:
            hasil.append({"nama": k, "tipe": "lain", "galat": s["galat"]})
            continue
        terisi, unik = s["terisi"], s["unik"]
        teratas, semua_unik = [], terisi > 0 and unik == terisi
        if terisi and not semua_unik:                                 # kolom serba unik (kunci/id): nilai teratas tak berguna
            if time.time() - mulai > batas_detik:
                tidak_lengkap = True
            else:
                try:
                    c = dasar.c[k]
                    jml = func.count(literal_column("*")).label("n")
                    q = select(c, jml).where(c.isnot(None)).group_by(c).order_by(jml.desc(), c).limit(TOP)
                    teratas = [{"nilai": _aman(v), "jumlah": int(n)} for v, n in _jalankan(t, q)]
                except Exception:  # noqa: BLE001
                    tidak_lengkap = True
        contoh = s["min"] if s["min"] is not None else (teratas[0]["nilai"] if teratas else None)
        hasil.append({
            "nama": k, "tipe": _tipe(getattr(dasar.c[k], "type", None), contoh),
            "terisi": terisi, "null": total - terisi, "persen_null": round(100 * (total - terisi) / total, 1) if total else 0.0,
            "unik": unik, "semua_unik": semua_unik, "min": _aman(s["min"]), "maks": _aman(s["maks"]), "teratas": teratas})
    return {"baris": total, "terpotong": total >= batas_baris, "batas_baris": batas_baris, "tidak_lengkap": tidak_lengkap,
            "kolom": hasil, "detik": round(time.time() - mulai, 2)}


def profil(graf: Any, node: str | None = None, kolom: list[str] | None = None) -> dict:
    """Profil kolom keluaran SATU node (sumber/bersihkan/gabung/.../hasil), dibaca lewat RLS pengguna yang membuka."""
    if kolom is not None and (not isinstance(kolom, list) or not all(isinstance(k, str) for k in kolom)):
        raise alat.InputSalah("'kolom' harus berupa daftar nama kolom.")
    graf, ind, node, t = alur._siapkan(graf, node, hanya_hasil=False)
    a = alur._alur_node(t, ind, node, True, [0])
    return {**profil_alur(t, a, kolom or None), "node": node}
