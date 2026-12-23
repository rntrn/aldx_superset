"""/saya/ : semua yang menjadi milik pengguna dan yang dibagikan/bisa ia buka."""

from __future__ import annotations

from pathlib import Path

from flask import Blueprint, current_app, g, jsonify, redirect, render_template_string, request, send_from_directory

FOLDER = Path(__file__).resolve().parent
bp = Blueprint("sps_saya", __name__, url_prefix="/saya")
MAKS = 500


@bp.before_request
def _wajib_login():
    from flask_login import current_user
    if not current_user.is_authenticated:
        return (jsonify(error="Silakan login"), 401) if "/api/" in request.path else redirect("/login/?next=/saya/")
    return None


@bp.route("/")
def halaman():
    from flask_wtf.csrf import generate_csrf
    from sps_saya import passkey
    return render_template_string((FOLDER / "halaman.html").read_text(encoding="utf-8"), csrf=generate_csrf(),
                                  app_name=current_app.config.get("APP_NAME", "ALDx"), cepat=passkey.tersedia())


@bp.route("/static/<path:nama>")
def statis(nama):
    return send_from_directory(FOLDER / "static", nama)


def _butir(jenis, o_id, nama, alamat, milik, suka, **lain):
    return {"jenis": jenis, "id": o_id, "nama": nama, "alamat": alamat, "milik": milik,
            "suka": suka.get((jenis, o_id), 0), **lain}


def isi_saya() -> dict:
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import SqlaTable
    from superset.models.dashboard import Dashboard
    from superset.models.slice import Slice
    from sps_ai import story
    from sps_ulasan import model
    suka, admin, saya = model.jumlah_suka(), sm.is_admin(), g.user.id

    def punya(o):
        return any(p.id == saya for p in o.owners) or o.created_by_fk == saya

    hasil = {"dashboard": [], "chart": [], "dataset": [], "story": []}
    for d in db.session.query(Dashboard).order_by(Dashboard.changed_on.desc()).limit(MAKS):
        milik = punya(d)
        if milik or admin or sm.can_access_dashboard(d):
            hasil["dashboard"].append(_butir("dashboard", d.id, d.dashboard_title, f"/superset/dashboard/{d.id}/", milik, suka,
                                             terbit=bool(d.published), bagikan=milik or admin))
    for c in db.session.query(Slice).order_by(Slice.changed_on.desc()).limit(MAKS):
        milik = punya(c)
        if milik or admin or sm.can_access_chart(c):
            hasil["chart"].append(_butir("chart", c.id, c.slice_name, f"/explore/?slice_id={c.id}", milik, suka))
    for t in db.session.query(SqlaTable).order_by(SqlaTable.changed_on.desc()).limit(MAKS):
        milik = punya(t)
        if milik or admin or sm.can_access_datasource(t):
            hasil["dataset"].append(_butir("dataset", t.id, t.table_name, f"/explore/?datasource_type=table&datasource_id={t.id}",
                                           milik, suka))
    for s in story.daftar():
        milik = s["pemilik"] == g.user.username
        hasil["story"].append(_butir("story", s["id"], s["judul"], f"/asisten/story/{s['id']}", milik, suka,
                                     bagikan=milik or admin))
    return hasil


@bp.route("/api/isi")
def api_isi():
    return jsonify(isi_saya())
