"""Penyimpanan kanvas: tabel sps_kanvas di metadb Superset (ikut cadangan, sama seperti gambar Studio sps_gambar).

Hak akses: pemilik & Admin boleh membuka/mengubah/menghapus; pengguna lain tidak melihatnya di daftar.
Menyimpan butuh izin membuat dashboard (can_write Dashboard), sama seperti mengunggah gambar Studio.
"""

from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, Text, select

from sps_ai import alat
from sps_studio_bebas import model

_meta = MetaData()
TABEL = Table("sps_kanvas", _meta,
              Column("id", Integer, primary_key=True, autoincrement=True), Column("nama", String(model.MAKS_NAMA)),
              Column("pemilik", String(128), index=True), Column("isi", Text),
              Column("dibuat", DateTime), Column("diubah", DateTime))
MAKS_BYTE = 512 * 1024


def _db():
    from superset import db
    TABEL.create(bind=db.engine, checkfirst=True)
    return db


def _pengguna() -> str:
    from flask import g
    return getattr(g.user, "username", "")


def _admin() -> bool:
    from superset import security_manager as sm
    return bool(sm.is_admin())


def _baris(id_: int, tulis: bool):
    db = _db()
    r = db.session.execute(select(TABEL).where(TABEL.c.id == id_)).first()
    if r is None:
        raise alat.InputSalah("Kanvas tidak ditemukan.")
    if r.pemilik != _pengguna() and not _admin():
        raise alat.IzinDitolak("Kanvas ini milik pengguna lain.")
    return db, r


def daftar() -> list[dict]:
    db = _db()
    q = select(TABEL.c.id, TABEL.c.nama, TABEL.c.pemilik, TABEL.c.diubah).order_by(TABEL.c.diubah.desc()).limit(200)
    if not _admin():
        q = q.where(TABEL.c.pemilik == _pengguna())
    return [{"id": r.id, "nama": r.nama, "pemilik": r.pemilik, "diubah": r.diubah.isoformat(timespec="seconds") if r.diubah else ""}
            for r in db.session.execute(q)]


def buka(id_: int) -> dict:
    _, r = _baris(id_, False)
    try:
        return {"id": r.id, "kanvas": model.bersihkan(json.loads(r.isi))}
    except (ValueError, model.DataSalah):
        raise alat.InputSalah("Isi kanvas rusak dan tidak bisa dibuka.") from None


def simpan(d: dict, id_: int | None = None) -> dict:
    from superset import security_manager as sm
    if not sm.can_access("can_write", "Dashboard"):
        raise alat.IzinDitolak("Menyimpan kanvas butuh izin membuat dashboard.")
    try:
        k = model.bersihkan(d)
    except model.DataSalah as exc:
        raise alat.InputSalah(str(exc)) from None
    isi = json.dumps(k, ensure_ascii=False, separators=(",", ":"))
    if len(isi.encode("utf-8")) > MAKS_BYTE:
        raise alat.InputSalah("Kanvas terlalu besar untuk disimpan.")
    sekarang = datetime.now()
    if id_:
        db, _ = _baris(int(id_), True)
        db.session.execute(TABEL.update().where(TABEL.c.id == int(id_)).values(nama=k["nama"], isi=isi, diubah=sekarang))
    else:
        db = _db()
        id_ = db.session.execute(TABEL.insert().values(nama=k["nama"], pemilik=_pengguna(), isi=isi, dibuat=sekarang,
                                                       diubah=sekarang)).inserted_primary_key[0]
    db.session.commit()
    _audit("Simpan kanvas (Studio Bebas)", id_)
    return {"id": int(id_), "kanvas": k}


def hapus(id_: int) -> None:
    db, _ = _baris(id_, True)
    db.session.execute(TABEL.delete().where(TABEL.c.id == id_))
    db.session.commit()
    _audit("Hapus kanvas (Studio Bebas)", id_)


def _audit(aksi: str, id_) -> None:
    import sps_audit
    sps_audit.catat("studio", aksi, str(id_))
