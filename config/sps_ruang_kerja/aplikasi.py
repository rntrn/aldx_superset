"""Mode Aplikasi: ParameterAplikasi per dashboard + render dashboard dengan filter terkunci.

Satu dashboard = satu baris sps_parameter_aplikasi (1+ parameter). Pemilik dashboard (atau Admin) yang
menentukan parameter; parameter dipetakan ke filter NATIVE yang sudah ada di dashboard itu (filter dibangun
lewat sps_filter_global.native_filters yang sudah ada — tidak ada mesin filter baru). Penonton formulir
tidak pernah melihat Studio/editor: tautannya hanya merender dashboard (standalone) dengan filter terkunci.
"""

from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, Text, select

from sps_ai import alat
from sps_ruang_kerja import akses, model

_meta = MetaData()
TABEL = Table("sps_parameter_aplikasi", _meta,
              Column("id", Integer, primary_key=True, autoincrement=True),
              Column("dashboard_id", Integer, index=True, unique=True), Column("pemilik", String(128), index=True),
              Column("parameter", Text), Column("peran_boleh", Text), Column("pengguna_boleh", Text),
              Column("dibuat", DateTime), Column("diubah", DateTime))


def _db():
    from superset import db
    TABEL.create(bind=db.engine, checkfirst=True)
    return db


def _pengguna():
    from flask import g
    return getattr(g.user, "username", "")


def ambil_dashboard(dashboard_id: int):
    from superset import db
    from superset.models.dashboard import Dashboard
    dash = db.session.get(Dashboard, int(dashboard_id))
    if dash is None:
        raise alat.InputSalah("Dashboard tidak ditemukan.")
    return dash


def _baris(dashboard_id: int):
    db = _db()
    r = db.session.execute(select(TABEL).where(TABEL.c.dashboard_id == int(dashboard_id))).first()
    return db, r


def _ke_dict(r) -> dict:
    return {"dashboard_id": r.dashboard_id, "pemilik": r.pemilik, "parameter": json.loads(r.parameter or "[]"),
            "peran_boleh": json.loads(r.peran_boleh or "[]"), "pengguna_boleh": json.loads(r.pengguna_boleh or "[]")}


def buka_pengaturan(dashboard_id: int) -> dict | None:
    """Pengaturan Mode Aplikasi dashboard ini, untuk pemiliknya mengisi ulang formulir (atau None bila belum ada)."""
    from superset import security_manager as sm
    sm.raise_for_ownership(ambil_dashboard(dashboard_id))
    _, r = _baris(dashboard_id)
    return _ke_dict(r) if r else None


def simpan_pengaturan(dashboard_id: int, d: dict) -> dict:
    from superset import security_manager as sm
    dash = ambil_dashboard(dashboard_id)
    sm.raise_for_ownership(dash)             # hanya pemilik dashboard / Admin boleh mengatur Mode Aplikasi
    try:
        k = model.bersihkan_parameter_aplikasi(d)
    except model.DataSalah as exc:
        raise alat.InputSalah(str(exc)) from None
    _periksa_kolom(dash, k["parameter"])
    sekarang = datetime.now()
    nilai = dict(parameter=json.dumps(k["parameter"]), peran_boleh=json.dumps(k["peran_boleh"]),
                 pengguna_boleh=json.dumps(k["pengguna_boleh"]), diubah=sekarang)
    db, r = _baris(dashboard_id)
    if r:
        db.session.execute(TABEL.update().where(TABEL.c.dashboard_id == int(dashboard_id)).values(**nilai))
    else:
        db.session.execute(TABEL.insert().values(**nilai, dashboard_id=int(dashboard_id), pemilik=_pengguna(), dibuat=sekarang))
    db.session.commit()
    _audit("Atur Mode Aplikasi", dashboard_id)
    return {"dashboard_id": int(dashboard_id)}


def hapus_pengaturan(dashboard_id: int) -> None:
    from superset import security_manager as sm
    sm.raise_for_ownership(ambil_dashboard(dashboard_id))
    db, r = _baris(dashboard_id)
    if r is None:
        raise alat.InputSalah("Mode Aplikasi belum diatur untuk dashboard ini.")
    db.session.execute(TABEL.delete().where(TABEL.c.dashboard_id == int(dashboard_id)))
    db.session.commit()
    _audit("Hapus Mode Aplikasi", dashboard_id)


def filter_native_map(dash) -> dict[str, dict]:
    from sps_filter_global import _filter_native, _kolom
    return {_kolom(f): f for f in _filter_native(dash)}


_JENIS_UNTUK_TIPE = {"dropdown": "filter_select", "tanggal": "filter_time", "teks": "filter_select"}


def _periksa_kolom(dash, parameter: list[dict]) -> None:
    peta = filter_native_map(dash)
    for p in parameter:
        f = peta.get(p["kolom"])
        if f is None or f.get("filterType") != _JENIS_UNTUK_TIPE[p["tipe"]]:
            raise alat.InputSalah(
                f"Kolom '{p['kolom']}' tidak cocok dengan filter {p['tipe']} yang ada di dashboard ini.")


def formulir(dashboard_id: int, user) -> dict:
    """Bentuk formulir (nama, kolom, tipe, pilihan utk dropdown) untuk ditampilkan ke penonton."""
    dash = ambil_dashboard(dashboard_id)
    _, r = _baris(dashboard_id)
    if r is None:
        raise alat.InputSalah("Mode Aplikasi belum diaktifkan untuk dashboard ini.")
    d = _ke_dict(r)
    if not akses.boleh_lihat(d["pemilik"], d["peran_boleh"], d["pengguna_boleh"], user):
        raise alat.IzinDitolak("Anda tidak diberi akses ke aplikasi ini.")
    from superset import security_manager as sm
    if not (sm.is_admin() or sm.can_access_dashboard(dash)):
        raise alat.IzinDitolak("Anda tidak memiliki akses ke dashboard ini.")
    peta = filter_native_map(dash)
    parameter = []
    for p in d["parameter"]:
        satu = dict(p)
        if p["tipe"] == "dropdown":
            satu["pilihan"] = _nilai_kolom(peta.get(p["kolom"]))
        parameter.append(satu)
    return {"judul": dash.dashboard_title, "parameter": parameter}


def _nilai_kolom(f: dict | None, batas: int = 200) -> list:
    if not f:
        return []
    from superset import db
    from superset.connectors.sqla.models import SqlaTable
    t = f["targets"][0]
    ds = db.session.get(SqlaTable, t.get("datasetId"))
    if ds is None:
        return []
    try:
        return sorted((v for v in ds.values_for_column(t["column"]["name"], limit=batas) if v is not None),
                      key=lambda v: str(v))[:batas]
    except Exception:  # noqa: BLE001 - dataset tak terbaca: formulir tetap tampil tanpa pilihan siap pakai
        return []


def render(dashboard_id: int, nilai: dict, user) -> dict:
    """Validasi akses lalu kembalikan URL dashboard (standalone) dengan filter terkunci."""
    dash = ambil_dashboard(dashboard_id)
    _, r = _baris(dashboard_id)
    if r is None:
        raise alat.InputSalah("Mode Aplikasi belum diaktifkan untuk dashboard ini.")
    d = _ke_dict(r)
    if not akses.boleh_lihat(d["pemilik"], d["peran_boleh"], d["pengguna_boleh"], user):
        raise alat.IzinDitolak("Anda tidak diberi akses ke aplikasi ini.")
    from superset import security_manager as sm
    if not (sm.is_admin() or sm.can_access_dashboard(dash)):
        raise alat.IzinDitolak("Anda tidak memiliki akses ke dashboard ini.")

    from sps_filter_global import WAKTU, native_filters
    pilihan: dict = {}
    for p in d["parameter"]:
        v = (nilai or {}).get(p["nama"])
        if v in (None, ""):
            continue
        if p["tipe"] == "tanggal":
            pilihan[WAKTU] = str(v)[:80]
        else:
            pilihan[p["kolom"]] = [str(v)[:200]]
    rison, _, _ = native_filters(dash, pilihan)
    alamat = f"/superset/dashboard/{dash.slug or dash.id}/?standalone=1"
    if rison:
        from urllib.parse import quote
        alamat += "&native_filters=" + quote(rison, safe="")
    _audit("Jalankan sebagai Aplikasi", dashboard_id)
    return {"url": alamat, "judul": dash.dashboard_title}


def _audit(aksi: str, dashboard_id) -> None:
    import sps_audit
    sps_audit.catat("studio", aksi, str(dashboard_id))
