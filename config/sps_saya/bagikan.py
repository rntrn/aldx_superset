"""Siapa boleh membuka dashboard atau story.

Mode:  bawaan   (dashboard saja) terbit, mengikuti hak data Superset
       pribadi  hanya pemilik & Admin
       tertentu peran dan/atau orang yang dipilih
       semua    semua pengguna

Dashboard memakai DASHBOARD_RBAC bawaan Superset: penerima mendapat hak baca data dashboard itu (aturan baris/RLS
tetap berlaku). Untuk orang per orang dibuat satu peran tanpa izin "Bagikan dashboard <id>".
Chart dan dataset tidak dibagikan sendiri: aksesnya mengikuti hak data yang diatur Admin.
"""

from __future__ import annotations

from flask import Blueprint, g, jsonify, redirect, request
from sqlalchemy import Column, Integer, MetaData, String, Table, and_, select

import sps_audit

bp = Blueprint("sps_bagikan", __name__, url_prefix="/bagikan")
PERAN_SEMUA = ("Pengguna", "Gamma", "Alpha")
PERAN_DIKECUALIKAN = ("Public", "Penonton Sematan")
AWALAN = "Bagikan dashboard "

_meta = MetaData()
BAGI = Table("sps_bagikan", _meta,                     # khusus story (dashboard memakai peran Superset)
             Column("jenis", String(16), primary_key=True),
             Column("objek_id", Integer, primary_key=True),
             Column("tipe", String(8), primary_key=True),        # peran | orang
             Column("nama", String(128), primary_key=True))


_siap = False


def _isi() -> dict:
    """Badan JSON yang bukan objek diperlakukan kosong (bukan error 500)."""
    d = request.get_json(silent=True)
    return d if isinstance(d, dict) else {}


def _sebagai_list(x) -> list:
    return x if isinstance(x, list) else []


def _db():
    global _siap
    from superset import db
    if not _siap:
        BAGI.create(bind=db.engine, checkfirst=True)
        _siap = True
    return db


def _milik(jenis: str, objek_id: int):
    return and_(BAGI.c.jenis == jenis, BAGI.c.objek_id == objek_id)


def _daftar(jenis: str, objek_id: int) -> dict:
    q = select(BAGI.c.tipe, BAGI.c.nama).where(_milik(jenis, objek_id))
    hasil = {"peran": [], "orang": []}
    for tipe, nama in _db().session.execute(q):
        hasil[tipe].append(nama)
    return hasil


def dibagikan_ke_saya(jenis: str, objek_id: int, user) -> bool:
    d = _daftar(jenis, objek_id)
    return user.username in d["orang"] or bool({r.name for r in user.roles} & set(d["peran"]))


@bp.before_request
def _wajib_login():
    from flask_login import current_user
    if not current_user.is_authenticated:
        return (jsonify(error="Silakan login"), 401) if "/api/" in request.path else redirect("/login/")
    return None


def _dashboard(objek_id: str):
    """(dashboard, boleh_membagikan). Hanya Admin atau pemilik yang juga boleh membaca semua datanya."""
    from superset import db, security_manager as sm
    from superset.models.dashboard import Dashboard
    q = db.session.query(Dashboard)
    d = q.get(int(objek_id)) if objek_id.isdigit() else q.filter_by(slug=objek_id).one_or_none()
    if d is None:
        return None, False
    if sm.is_admin():
        return d, True
    boleh = any(p.id == g.user.id for p in d.owners) and all(
        s.datasource is None or sm.can_access_datasource(s.datasource) for s in d.slices)
    return d, boleh


def _peran_tersedia() -> list[str]:
    from superset import security_manager as sm
    return sorted(r.name for r in sm.get_all_roles()
                  if r.name not in PERAN_DIKECUALIKAN and not r.name.startswith(AWALAN))


def _anggota(peran) -> list[str]:
    return sorted(u.username for u in peran.user) if peran is not None else []


def _keadaan_dashboard(d) -> dict:
    from superset import security_manager as sm
    nama = {r.name for r in d.roles}
    bagi = sm.find_role(f"{AWALAN}{d.id}")
    semua = {r for r in PERAN_SEMUA if sm.find_role(r)}
    if not d.published:
        mode = "pribadi"
    elif not nama:
        mode = "bawaan"
    elif nama == semua:
        mode = "semua"
    else:
        mode = "tertentu"
    return {"mode": mode, "judul": d.dashboard_title,
            "peran": sorted(n for n in nama if not n.startswith(AWALAN)) if mode == "tertentu" else [],
            "orang": _anggota(bagi) if mode == "tertentu" else []}


def _atur_anggota(d, orang: list[str]):
    """Peran tanpa izin khusus dashboard ini; anggotanya = orang yang dipilih. Dibuang bila kosong."""
    from superset import db, security_manager as sm
    nama = f"{AWALAN}{d.id}"
    peran = sm.find_role(nama)
    if not orang:
        if peran is not None:
            d.roles = [r for r in d.roles if r.id != peran.id]
            for u in list(peran.user):
                u.roles = [r for r in u.roles if r.id != peran.id]
            db.session.flush()
            db.session.delete(peran)
        return None
    peran = peran or sm.add_role(nama)
    pilih = {u.id: u for u in (sm.find_user(username=n) for n in orang) if u is not None}
    for u in list(peran.user):
        if u.id not in pilih:
            u.roles = [r for r in u.roles if r.id != peran.id]
    for u in pilih.values():
        if all(r.id != peran.id for r in u.roles):
            u.roles = list(u.roles) + [peran]
    return peran


def _simpan_dashboard(d, mode: str, peran: list[str], orang: list[str]) -> None:
    from superset import db, security_manager as sm
    if mode == "tertentu":
        bagi = _atur_anggota(d, orang)
        d.roles = [r for r in (sm.find_role(n) for n in peran) if r] + ([bagi] if bagi else [])
    else:
        _atur_anggota(d, [])
        d.roles = [r for r in (sm.find_role(n) for n in PERAN_SEMUA) if r] if mode == "semua" else []
    d.published = mode != "pribadi"
    db.session.commit()


def _masukan():
    d = _isi()
    peran = [p for p in _sebagai_list(d.get("peran")) if isinstance(p, str) and p in _peran_tersedia()][:50]
    orang = [o.strip()[:128] for o in _sebagai_list(d.get("orang")) if isinstance(o, str) and o.strip()][:100]
    return str(d.get("mode") or ""), peran, orang


@bp.route("/api/<jenis>/<objek_id>", methods=["GET", "POST"])
def api(jenis: str, objek_id: str):
    from superset import security_manager as sm
    if jenis == "dashboard":
        d, boleh = _dashboard(objek_id)
        modes = ("bawaan", "pribadi", "tertentu", "semua")
    elif jenis == "story" and objek_id.isdigit():
        from sps_ai import story
        pemilik = story.pemilik(int(objek_id))
        d, boleh, modes = pemilik, pemilik is not None and (sm.is_admin() or pemilik == g.user.username), ("pribadi", "tertentu", "semua")
    else:
        d, boleh = None, False
    if d is None or not boleh:
        return jsonify(error="Hanya Admin atau pemilik yang boleh membagikan ini"), 403
    if request.method == "POST":
        mode, peran, orang = _masukan()
        tak_dikenal = [o for o in orang if sm.find_user(username=o) is None]
        if mode not in modes:
            return jsonify(error="Pilihan tidak dikenal"), 400
        if tak_dikenal:
            return jsonify(error="Pengguna tidak ditemukan: " + ", ".join(tak_dikenal[:5])), 400
        if mode == "tertentu" and not (peran or orang):
            return jsonify(error="Pilih minimal satu orang atau peran"), 400
        if jenis == "dashboard":
            _simpan_dashboard(d, mode, peran, orang)
        else:
            from sps_ai import story
            db = _db()
            with db.engine.begin() as c:
                c.execute(BAGI.delete().where(_milik("story", int(objek_id))))
                if mode == "tertentu":
                    for tipe, daftar in (("peran", set(peran)), ("orang", set(orang))):
                        for nama in daftar:
                            c.execute(BAGI.insert().values(jenis="story", objek_id=int(objek_id), tipe=tipe, nama=nama))
            story.atur_publik(int(objek_id), mode == "semua")
        sps_audit.catat("keamanan", "Ubah pembagian", f"{jenis} {objek_id}", {"mode": mode, "peran": peran, "orang": orang})
    if jenis == "dashboard":
        keadaan = _keadaan_dashboard(d)
    else:
        from sps_ai import story
        terpilih = _daftar("story", int(objek_id))
        publik = bool(story._baris(int(objek_id))["publik"])
        keadaan = {"mode": "semua" if publik else "tertentu" if (terpilih["peran"] or terpilih["orang"]) else "pribadi",
                   "judul": story.judul(int(objek_id)), **terpilih}
    return jsonify(**keadaan, jenis=jenis, daftar_peran=_peran_tersedia())
