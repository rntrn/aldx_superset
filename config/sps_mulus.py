"""Mode Halus: penampil dashboard yang filternya seketika, beranimasi, dan kartunya bisa disusun sendiri.

    GET /mulus/<id atau slug>

Halaman ini hanya KERANGKA: seluruh data diambil browser lewat API resmi Superset (/api/v1/dashboard/...
dan /api/v1/chart/data) sebagai pengguna yang login, jadi hak akses dashboard, dataset, dan aturan per baris
(RLS) berlaku persis seperti di dashboard biasa. Tidak ada tabel, API, atau format berkas baru.
"""
from __future__ import annotations

from flask import Blueprint, Flask, abort, g, redirect, render_template_string, request

bp = Blueprint("sps_mulus", __name__)

HALAMAN = """<!doctype html>
<html lang="{{ bahasa }}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Mode Halus</title>
<link rel="stylesheet" href="/static/assets/images/sps/fonts/fonts.css">
<link rel="stylesheet" href="/app/static/mulus.css?v={{ v }}">
</head>
<body data-dashboard="{{ dashboard }}" data-csrf="{{ csrf_token() }}" data-pengguna="{{ pengguna }}" data-bahasa="{{ bahasa }}">
<header>
  <div><a id="kembali" href="/superset/dashboard/{{ dashboard }}/">←</a><h1 id="judul">…</h1><span id="status"></span></div>
  <div id="alat"></div>
</header>
<div id="filter"></div>
<main id="papan"></main>
<script nonce="{{ csp_nonce() }}" src="/studio/static/echarts.min.js?v={{ v }}"></script>
<script nonce="{{ csp_nonce() }}" src="/app/static/mulus.js?v={{ v }}"></script>
</body>
</html>"""


@bp.route("/mulus/<dashboard>")
def halaman(dashboard: str):
    from flask_babel import get_locale
    from superset import security_manager
    from superset.daos.dashboard import DashboardDAO

    from sps_versi_aplikasi import VERSI

    if not getattr(g, "user", None) or not g.user.is_authenticated:
        return redirect("/login/?next=" + request.path)
    try:
        dash = DashboardDAO.get_by_id_or_slug(dashboard)   # menolak yang tidak boleh dilihat pengguna
        security_manager.raise_for_access(dashboard=dash)
    except Exception:  # noqa: BLE001 - tidak ada dan tidak berhak dijawab sama, agar tidak bisa ditebak
        abort(404)
    return render_template_string(HALAMAN, dashboard=dash.slug or dash.id, v=VERSI, pengguna=g.user.id,
                                  bahasa=str(get_locale() or "id")[:2])


def daftarkan(app: Flask) -> None:
    app.register_blueprint(bp)
