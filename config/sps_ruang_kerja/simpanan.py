"""Penyimpanan Ruang Kerja: tabel sps_ruang_kerja di metadb Superset (ikut cadangan).

Membuat/mengubah butuh pemilik dashboard yang disertakan (security_manager.raise_for_ownership per
dashboard). Melihat: pemilik, Admin, atau peran/pengguna di daftar izin (akses.boleh_lihat) — DAN
(untuk tiap dashboard di dalamnya) hak akses dashboard Superset yang sudah ada tidak pernah dilewati.
"""

from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, Text, select

from sps_ai import alat
from sps_ruang_kerja import akses, model

_meta = MetaData()
TABEL = Table("sps_ruang_kerja", _meta,
              Column("id", Integer, primary_key=True, autoincrement=True), Column("nama", String(model.MAKS_NAMA)),
              Column("pemilik", String(128), index=True), Column("catatan", Text),
              Column("dashboard_ids", Text), Column("peran_boleh", Text), Column("pengguna_boleh", Text),
              Column("dibuat", DateTime), Column("diubah", DateTime))


def _db():
    from superset import db
    TABEL.create(bind=db.engine, checkfirst=True)
    return db


def _pengguna():
    from flask import g
    return getattr(g.user, "username", "")


def _baris(id_: int):
    db = _db()
    r = db.session.execute(select(TABEL).where(TABEL.c.id == id_)).first()
    if r is None:
        raise alat.InputSalah("Ruang kerja tidak ditemukan.")
    return db, r


def _ke_dict(r) -> dict:
    return {"id": r.id, "nama": r.nama, "pemilik": r.pemilik, "catatan": r.catatan or "",
            "dashboard_ids": json.loads(r.dashboard_ids or "[]"),
            "peran_boleh": json.loads(r.peran_boleh or "[]"), "pengguna_boleh": json.loads(r.pengguna_boleh or "[]"),
            "diubah": r.diubah.isoformat(timespec="seconds") if r.diubah else ""}


def _periksa_kepemilikan_dashboard(dashboard_ids: list[int]) -> list[dict]:
    """Hanya pemilik dashboard (atau Admin) boleh menyertakannya. Kembalikan info ringkas tiap dashboard."""
    from superset import db, security_manager as sm
    from superset.models.dashboard import Dashboard
    info = []
    for did in dashboard_ids:
        dash = db.session.get(Dashboard, did)
        if dash is None:
            raise alat.InputSalah(f"Dashboard #{did} tidak ditemukan.")
        sm.raise_for_ownership(dash)
        info.append({"id": dash.id, "judul": dash.dashboard_title, "slug": dash.slug})
    return info


def daftar_boleh_dilihat(user) -> list[dict]:
    """Ruang kerja yang boleh dilihat user ini (pemilik, Admin, atau cocok peran/pengguna)."""
    from superset import security_manager as sm
    db = _db()
    hasil = []
    for r in db.session.execute(select(TABEL).order_by(TABEL.c.diubah.desc())):
        peran = json.loads(r.peran_boleh or "[]")
        pengguna = json.loads(r.pengguna_boleh or "[]")
        if akses.boleh_lihat(r.pemilik, peran, pengguna, user) or sm.is_admin():
            hasil.append({"id": r.id, "nama": r.nama, "pemilik": r.pemilik,
                          "jumlah_dashboard": len(json.loads(r.dashboard_ids or "[]")),
                          "diubah": r.diubah.isoformat(timespec="seconds") if r.diubah else ""})
    return hasil


def milik_saya(username: str) -> list[dict]:
    db = _db()
    q = select(TABEL).where(TABEL.c.pemilik == username).order_by(TABEL.c.diubah.desc())
    return [{**_ke_dict(r), "jumlah_dashboard": len(json.loads(r.dashboard_ids or "[]"))} for r in db.session.execute(q)]


def buka(id_: int, user) -> dict:
    from superset import db, security_manager as sm
    from superset.models.dashboard import Dashboard
    _, r = _baris(id_)
    peran, pengguna = json.loads(r.peran_boleh or "[]"), json.loads(r.pengguna_boleh or "[]")
    if not akses.boleh_lihat(r.pemilik, peran, pengguna, user):
        raise alat.IzinDitolak("Anda tidak diberi akses ke ruang kerja ini.")
    d = _ke_dict(r)
    dashboard = []
    for did in d["dashboard_ids"]:
        dash = db.session.get(Dashboard, did)
        if dash is None:
            continue
        boleh = sm.is_admin() or sm.can_access_dashboard(dash)
        dashboard.append({"id": dash.id, "judul": dash.dashboard_title, "slug": dash.slug, "boleh_lihat": bool(boleh)})
    d["dashboard"] = dashboard
    return d


def simpan(d: dict, id_: int | None = None) -> dict:
    from superset import security_manager as sm
    if not sm.can_access("can_write", "Dashboard"):
        raise alat.IzinDitolak("Membuat ruang kerja butuh izin membuat dashboard.")
    try:
        k = model.bersihkan_ruang_kerja(d)
    except model.DataSalah as exc:
        raise alat.InputSalah(str(exc)) from None
    _periksa_kepemilikan_dashboard(k["dashboard_ids"])          # lempar bila bukan pemilik salah satu dashboard
    sekarang = datetime.now()
    nilai = dict(nama=k["nama"], catatan=k["catatan"], dashboard_ids=json.dumps(k["dashboard_ids"]),
                 peran_boleh=json.dumps(k["peran_boleh"]), pengguna_boleh=json.dumps(k["pengguna_boleh"]), diubah=sekarang)
    if id_:
        db, r = _baris(int(id_))
        if r.pemilik != _pengguna() and not sm.is_admin():
            raise alat.IzinDitolak("Ruang kerja ini milik pengguna lain.")
        db.session.execute(TABEL.update().where(TABEL.c.id == int(id_)).values(**nilai))
    else:
        db = _db()
        id_ = db.session.execute(TABEL.insert().values(**nilai, pemilik=_pengguna(), dibuat=sekarang)).inserted_primary_key[0]
    db.session.commit()
    _audit("Simpan ruang kerja", id_)
    return {"id": int(id_)}


def hapus(id_: int) -> None:
    from superset import security_manager as sm
    db, r = _baris(id_)
    if r.pemilik != _pengguna() and not sm.is_admin():
        raise alat.IzinDitolak("Ruang kerja ini milik pengguna lain.")
    db.session.execute(TABEL.delete().where(TABEL.c.id == id_))
    db.session.commit()
    _audit("Hapus ruang kerja", id_)


def _audit(aksi: str, id_) -> None:
    import sps_audit
    sps_audit.catat("studio", aksi, str(id_))
