"""Halaman & API Studio Bebas (/studio-bebas/). Semua pengguna yang login boleh membuka; menyimpan butuh izin
membuat dashboard; kanvas hanya terlihat oleh pemilik & Admin (lihat simpanan.py)."""

from __future__ import annotations

import logging
from functools import wraps
from pathlib import Path

from flask import Blueprint, g, jsonify, redirect, render_template_string, request

from sps_studio_bebas import direktur, model, simpanan, tema, templat

log = logging.getLogger(__name__)
FOLDER = Path(__file__).resolve().parent
MENU = "Studio Bebas"

bp = Blueprint("sps_studio_bebas", __name__, url_prefix="/studio-bebas",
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


def _dengan_hitung(j: dict) -> dict:
    """Tema kustom (AI Direktur Kreatif) dihitung server (kontras dijamin) dan dikirim bersama kanvas."""
    k = j["kanvas"]["tema"].get("kustom")
    return {**j, "hitung": tema.semua_kustom(k) if k else None}


def _kolom_chart(chart_ids: list[int]) -> list[str]:
    """Nama kolom NYATA dari dataset chart yang dipasang di kanvas (hanya yang boleh dibuka pengguna ini)."""
    from sps_ai import alat
    from sps_studio import lembar
    hasil: dict[str, str] = {}
    dataset_dilihat: set[int] = set()
    for cid in chart_ids[:20]:
        try:
            did = int(lembar.buka(int(cid)).get("dataset_id") or 0)
            if not did or did in dataset_dilihat:
                continue
            dataset_dilihat.add(did)
            t = alat._dataset(did)
            for c in t.columns:
                hasil.setdefault(c.column_name.lower(), c.column_name)
            for m in t.metrics:
                hasil.setdefault(m.metric_name.lower(), m.metric_name)
        except Exception:  # noqa: BLE001 - chart tak terbaca/tanpa akses: lewati, jangan bocorkan
            continue
    return sorted(hasil.values())[:direktur.MAKS_KOLOM * 2]


@bp.route("/")
@_login(halaman=True)
def beranda():
    from flask import current_app
    from flask_wtf.csrf import generate_csrf
    html = (FOLDER / "halaman.html").read_text(encoding="utf-8")
    return render_template_string(html, csrf=generate_csrf(), app_name=current_app.config.get("APP_NAME", "ALDx"))


@bp.route("/api/awal")
@_login()
def api_awal():
    from superset import security_manager as sm
    from sps_studio import lembar
    return jsonify(tema=tema.semua(), templat={k: {"nama": v[0], "ket": v[1], "suasana": v[2], "varian": v[3]}
                                                for k, v in templat.TEMPLAT.items()},
                   jenis=model.NAMA_JENIS, kanvas=simpanan.daftar(), chart=[{"id": c["id"], "judul": c["judul"]} for c in lembar.daftar()],
                   izin={"simpan": bool(sm.can_access("can_write", "Dashboard"))}, user=g.user.username)


@bp.route("/api/templat/<kunci>")
@_login()
def api_templat(kunci: str):
    from sps_ai import alat
    try:
        return jsonify(_dengan_hitung({"kanvas": templat.buat(kunci)}))
    except model.DataSalah as exc:
        raise alat.InputSalah(str(exc)) from None


@bp.route("/api/direktur", methods=["POST"])
@_login()
def api_direktur():
    """{"cerita": "tenang seperti laut", "chart_ids": [..]} -> usulan tema (palet, huruf, headline, 3 varian). Tidak menyimpan apa pun."""
    from sps_ai import alat
    d = _data()
    ids = [int(x) for x in (d.get("chart_ids") if isinstance(d.get("chart_ids"), list) else []) if str(x).isdigit()]
    try:
        cerita = str(d.get("cerita") or "").strip()
        if d.get("cepat") and cerita:      # seketika, tanpa model: tampil selagi AI menyusun
            return jsonify(direktur.usulkan_kata_kunci(cerita, "Usulan cepat; AI sedang menyusun usulan yang lebih pas…"))
        return jsonify(direktur.usulkan(cerita, _kolom_chart(ids), g.user.username))
    except ValueError as exc:
        raise alat.InputSalah(str(exc)) from None


@bp.route("/api/kanvas")
@_login()
def api_daftar():
    return jsonify(simpanan.daftar())


@bp.route("/api/kanvas", methods=["POST"])
@_login()
def api_simpan():
    d = _data()
    return jsonify(simpanan.simpan(d.get("kanvas") or {}, d.get("id")))


@bp.route("/api/jadikan-dashboard", methods=["POST"])
@_login()
def api_jadikan_dashboard():
    """V07: kanvas bebas -> dashboard Superset lewat penyusun grid yang sama (Studio > Susun dashboard)."""
    from sps_ai import alat
    from sps_studio import dasbor, satu
    d = _data()
    try:
        susunan = satu.kanvas_ke_susunan(d.get("kanvas") or {})
        if not susunan["baris"]:
            return jsonify(error="Kanvas belum punya chart/teks/gambar yang bisa dijadikan dashboard.", catatan=susunan["catatan"]), 400
        hasil = dasbor.simpan({k: susunan[k] for k in ("judul", "keterangan", "baris")}, d.get("dashboard_id"))
    except (model.DataSalah, alat.InputSalah, alat.IzinDitolak) as exc:
        return jsonify(error=str(exc)), 400
    return jsonify(**hasil, catatan=susunan["catatan"])


@bp.route("/api/dari-dashboard/<int:dashboard_id>")
@_login()
def api_dari_dashboard(dashboard_id: int):
    """V07: dashboard (grid) -> kanvas bebas, supaya bisa ditata ulang di kanvas lalu dijadikan dashboard lagi."""
    from sps_ai import alat
    from sps_studio import dasbor, satu
    try:
        return jsonify(satu.susunan_ke_kanvas(dasbor.buka(dashboard_id)))
    except (model.DataSalah, alat.InputSalah, alat.IzinDitolak) as exc:
        return jsonify(error=str(exc)), 400


@bp.route("/api/kanvas/<int:kanvas_id>")
@_login()
def api_buka(kanvas_id: int):
    return jsonify(_dengan_hitung(simpanan.buka(kanvas_id)))


@bp.route("/api/kanvas/<int:kanvas_id>/hapus", methods=["POST"])
@_login()
def api_hapus(kanvas_id: int):
    simpanan.hapus(kanvas_id)
    return jsonify(ok=True)


def daftarkan(app) -> None:
    """FLASK_APP_MUTATOR: halaman /studio-bebas/. Menu navbar lewat sps_menu (item tambahan, izin mengikuti Studio Visual)."""
    app.register_blueprint(bp)
