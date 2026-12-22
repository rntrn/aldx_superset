"""Halaman & API Ruang Kerja + Mode Aplikasi (/ruang-kerja/).

    GET  /ruang-kerja/                         daftar ruang kerja (yang boleh dilihat) + buat baru
    GET  /ruang-kerja/a/<id>                    satu ruang kerja, baca-saja
    GET  /ruang-kerja/aplikasi/<dashboard_id>   Mode Aplikasi: formulir pengaturan (pemilik) / formulir penonton

    GET  /ruang-kerja/api/awal                  dashboard milik saya, ruang kerja saya + yang boleh saya lihat, role
    POST /ruang-kerja/api/simpan                {ruang_kerja: {...}, id?}
    GET  /ruang-kerja/api/ruang-kerja/<id>
    POST /ruang-kerja/api/ruang-kerja/<id>/hapus
    GET  /ruang-kerja/api/pengguna?q=

    GET  /ruang-kerja/api/aplikasi/<id>/kolom          kolom filter native dashboard ini (utk pemilik memilih)
    GET  /ruang-kerja/api/aplikasi/<id>/pengaturan     (pemilik) pengaturan tersimpan (atau null)
    POST /ruang-kerja/api/aplikasi/<id>/pengaturan     (pemilik) simpan parameter + izin
    POST /ruang-kerja/api/aplikasi/<id>/hapus          (pemilik)
    GET  /ruang-kerja/api/aplikasi/<id>/formulir       (penonton) bentuk formulir
    POST /ruang-kerja/api/aplikasi/<id>/jalankan       (penonton) {nilai: {...}} -> {url}
"""

from __future__ import annotations

import logging
from functools import wraps
from pathlib import Path

from flask import Blueprint, g, jsonify, redirect, render_template_string, request

from sps_ruang_kerja import akses, aplikasi, simpanan

log = logging.getLogger(__name__)
FOLDER = Path(__file__).resolve().parent
MENU = "Ruang Kerja"

bp = Blueprint("sps_ruang_kerja", __name__, url_prefix="/ruang-kerja",
               static_folder=str(FOLDER / "static"), static_url_path="/static")


def _login(halaman: bool = False):
    def dekor(fungsi):
        @wraps(fungsi)
        def bungkus(*args, **kwargs):
            from flask_login import current_user
            from sps_ai.tampilan import _aman
            if not current_user.is_authenticated:
                return redirect(f"/login/?next={request.path}") if halaman else (jsonify(error="Belum login"), 401)
            g.user = current_user._get_current_object()
            return _aman(fungsi, *args, **kwargs)
        return bungkus
    return dekor


def _data() -> dict:
    return request.get_json(silent=True) or {}


# --- Halaman ---------------------------------------------------------------------------------------
@bp.route("/")
@_login(halaman=True)
def beranda():
    from flask import current_app
    from flask_wtf.csrf import generate_csrf
    html = (FOLDER / "halaman.html").read_text(encoding="utf-8")
    return render_template_string(html, csrf=generate_csrf(), app_name=current_app.config.get("APP_NAME", "ALDx"))


@bp.route("/a/<int:id_>")
@_login(halaman=True)
def halaman_ruang_kerja(id_: int):
    from flask import current_app
    from flask_wtf.csrf import generate_csrf
    html = (FOLDER / "halaman.html").read_text(encoding="utf-8")
    return render_template_string(html, csrf=generate_csrf(), app_name=current_app.config.get("APP_NAME", "ALDx"),
                                  ruang_kerja_id=id_)


@bp.route("/aplikasi/<int:dashboard_id>")
@_login(halaman=True)
def halaman_aplikasi(dashboard_id: int):
    from flask import current_app
    from flask_wtf.csrf import generate_csrf
    html = (FOLDER / "aplikasi.html").read_text(encoding="utf-8")
    return render_template_string(html, csrf=generate_csrf(), app_name=current_app.config.get("APP_NAME", "ALDx"),
                                  dashboard_id=dashboard_id)


# --- Ruang kerja -------------------------------------------------------------------------------------
@bp.route("/api/awal")
@_login()
def api_awal():
    from superset import db, security_manager as sm
    from superset.models.dashboard import Dashboard
    dashboard_saya = [{"id": d.id, "judul": d.dashboard_title} for d in db.session.query(Dashboard)
                      if sm.is_admin() or g.user in (d.owners or [])]
    return jsonify(dashboard_saya=dashboard_saya, ruang_kerja=simpanan.daftar_boleh_dilihat(g.user),
                   milik_saya=simpanan.milik_saya(g.user.username), peran=akses.daftar_peran(),
                   izin={"buat": bool(sm.can_access("can_write", "Dashboard"))}, user=g.user.username)


@bp.route("/api/pengguna")
@_login()
def api_pengguna():
    return jsonify(pengguna=akses.cari_pengguna(request.args.get("q", "")))


@bp.route("/api/simpan", methods=["POST"])
@_login()
def api_simpan():
    d = _data()
    return jsonify(simpanan.simpan(d.get("ruang_kerja") or {}, d.get("id")))


@bp.route("/api/ruang-kerja/<int:id_>")
@_login()
def api_buka(id_: int):
    return jsonify(simpanan.buka(id_, g.user))


@bp.route("/api/ruang-kerja/<int:id_>/hapus", methods=["POST"])
@_login()
def api_hapus(id_: int):
    simpanan.hapus(id_)
    return jsonify(ok=True)


# --- Mode Aplikasi -------------------------------------------------------------------------------------
@bp.route("/api/aplikasi/<int:dashboard_id>/kolom")
@_login()
def api_kolom(dashboard_id: int):
    from superset import security_manager as sm
    dash = aplikasi.ambil_dashboard(dashboard_id)
    sm.raise_for_ownership(dash)
    kolom = [{"kolom": k, "jenis": f.get("filterType"), "label": f.get("name") or k}
             for k, f in aplikasi.filter_native_map(dash).items()]
    return jsonify(kolom=kolom, judul=dash.dashboard_title)


@bp.route("/api/aplikasi/<int:dashboard_id>/pengaturan")
@_login()
def api_pengaturan_buka(dashboard_id: int):
    return jsonify(pengaturan=aplikasi.buka_pengaturan(dashboard_id), peran=akses.daftar_peran())


@bp.route("/api/aplikasi/<int:dashboard_id>/pengaturan", methods=["POST"])
@_login()
def api_pengaturan_simpan(dashboard_id: int):
    return jsonify(aplikasi.simpan_pengaturan(dashboard_id, _data()))


@bp.route("/api/aplikasi/<int:dashboard_id>/hapus", methods=["POST"])
@_login()
def api_aplikasi_hapus(dashboard_id: int):
    aplikasi.hapus_pengaturan(dashboard_id)
    return jsonify(ok=True)


@bp.route("/api/aplikasi/<int:dashboard_id>/formulir")
@_login()
def api_formulir(dashboard_id: int):
    return jsonify(aplikasi.formulir(dashboard_id, g.user))


@bp.route("/api/aplikasi/<int:dashboard_id>/jalankan", methods=["POST"])
@_login()
def api_jalankan(dashboard_id: int):
    return jsonify(aplikasi.render(dashboard_id, _data().get("nilai") or {}, g.user))


def daftarkan(app) -> None:
    """FLASK_APP_MUTATOR: halaman /ruang-kerja/. Menu navbar lewat sps_menu (izin mengikuti Dashboards)."""
    app.register_blueprint(bp)
