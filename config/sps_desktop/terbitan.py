"""Terbitan stabil dari ALDs (W23): terbit ulang dengan id yang sama MENGGANTI chart/dashboard lama milik pengunggah, bukan menggandakan.

ALDs mengirim `X-ALDs-Terbitan: <id stabil 8-64 huruf/angka/-_>`. Setelah impor baru berhasil, objek dari terbitan sebelumnya (id yang sama,
pengunggah yang sama) dihapus; objek baru dicatat sebagai isi terbitan. Dataset tidak dihapus. Impor yang ditahan menunggu persetujuan tidak
memakai jalur ini (tercatat sebagai terbitan baru saat disetujui bila ALDs mengirim ulang).
"""
from __future__ import annotations

import json
import re
from datetime import datetime

from sqlalchemy import Column, DateTime, MetaData, String, Table, Text, delete, insert, select

_meta = MetaData()
TERBITAN = Table("sps_terbitan", _meta, Column("id", String(64), primary_key=True), Column("username", String(128), primary_key=True),
                 Column("isi", Text), Column("diperbarui", DateTime))
_POLA = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
_siap = False


def _mesin():
    global _siap
    from superset import db
    if not _siap:
        _meta.create_all(bind=db.engine, checkfirst=True)
        _siap = True
    return db.engine


def id_sah(teks: str | None) -> str | None:
    return teks if teks and _POLA.match(teks) else None


def _objek_baru(hasil: dict) -> list[dict]:
    keluar = []
    for o in (hasil.get("objek") or []):
        if not o.get("baru") and "baru" in o:
            continue
        a = str(o.get("alamat") or "")
        jenis = "dashboard" if "/dashboard/" in a else "chart" if "/chart/" in a or "slice_id" in a or "/explore" in a else ""
        if jenis and o.get("id"):
            keluar.append({"jenis": jenis, "id": int(o["id"])})
    return keluar


def ganti(user, terbitan: str, hasil: dict) -> int:
    """Hapus objek terbitan lama (bila ada) dan catat yang baru. Kembalikan jumlah objek lama yang diganti."""
    from superset import db
    from superset.models.dashboard import Dashboard
    from superset.models.slice import Slice
    baru = _objek_baru(hasil)
    with _mesin().connect() as c:
        lama = c.execute(select(TERBITAN.c.isi).where((TERBITAN.c.id == terbitan) & (TERBITAN.c.username == user.username))).scalar()
    jumlah = 0
    ids_baru = {(o["jenis"], o["id"]) for o in baru}
    for o in json.loads(lama or "[]"):
        if (o["jenis"], o["id"]) in ids_baru:
            continue
        model = Dashboard if o["jenis"] == "dashboard" else Slice
        x = db.session.get(model, o["id"])
        if x is not None and user in (x.owners or []):
            db.session.delete(x)
            jumlah += 1
    db.session.commit()
    with _mesin().begin() as c:
        c.execute(delete(TERBITAN).where((TERBITAN.c.id == terbitan) & (TERBITAN.c.username == user.username)))
        c.execute(insert(TERBITAN).values(id=terbitan, username=user.username, isi=json.dumps(baru), diperbarui=datetime.now()))
    return jumlah
