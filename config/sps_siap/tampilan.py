"""/kesiapan/: halaman Kesiapan produksi (khusus Admin)."""
from __future__ import annotations

import json

from flask import Blueprint, Response, jsonify, redirect, render_template_string, request

bp = Blueprint("sps_siap", __name__, url_prefix="/kesiapan")

HALAMAN = """<!doctype html><html lang="id"><meta charset="utf-8"><title>Kesiapan produksi</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style nonce="{{ csp_nonce() }}">body{font:14px system-ui;margin:24px;max-width:980px}h1{font-size:20px;margin:0 0 6px}
.kal{font-size:18px;font-weight:600;padding:12px 14px;border-radius:8px;margin:12px 0}.kal.ya{background:#E3F6EE;color:#0B7A52}
.kal.tidak{background:#FFF6DB;color:#8A6D00}table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #ddd;padding:8px;text-align:left;vertical-align:top}
.ok{color:#0B7A52;font-weight:600}.no{color:#B42318;font-weight:600}small{color:#555}a.tombol{display:inline-block;padding:6px 10px;border:1px solid #999;border-radius:6px;text-decoration:none;color:inherit}</style>
<h1>Kesiapan produksi</h1><small>Bolehkah server ini dipakai untuk data asli? Diperiksa otomatis dari keadaan server sekarang.</small>
<div id="kal" class="kal">Memeriksa…</div>
<p><a class="tombol" href="/kesiapan/api/laporan">Unduh laporan</a> <small id="waktu"></small></p>
<table><thead><tr><th>Kode</th><th>Hal</th><th>Status</th><th>Keterangan</th><th>Perbaikan</th></tr></thead><tbody id="isi"></tbody></table>
<script nonce="{{ csp_nonce() }}">
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
fetch("/kesiapan/api/periksa", {credentials: "same-origin"}).then(r => r.json()).then(j => {
  const k = document.getElementById("kal"); k.textContent = j.kalimat; k.className = "kal " + (j.siap ? "ya" : "tidak");
  document.getElementById("waktu").textContent = "Diperiksa " + j.waktu;
  document.getElementById("isi").innerHTML = j.butir.map(b => `<tr><td>${esc(b.kode)}</td><td>${esc(b.judul)}</td>
    <td class="${b.ok ? "ok" : "no"}">${b.ok ? "Beres" : "Perlu dibereskan"}</td>
    <td>${esc(b.detail)}${b.ok ? "" : "<br><small>Akibat: " + esc(b.akibat) + "</small>"}</td>
    <td>${b.ok ? "" : esc(b.tindakan) + (b.tautan ? ` <a href="${esc(b.tautan)}" target="_top">Buka</a>` : "")}</td></tr>`).join("");
});
</script></html>"""


@bp.before_request
def _khusus_admin():
    from flask_login import current_user
    from superset import security_manager as sm
    if not current_user.is_authenticated:
        return (jsonify(error="Silakan login"), 401) if "/api/" in request.path else redirect(f"/login/?next={request.path}")
    if not sm.is_admin():
        if "/api/" in request.path:
            return jsonify(error="Khusus Admin"), 403
        from sps_tolak import halaman_tolak
        return halaman_tolak("Kesiapan produksi khusus Admin.")
    return None


@bp.route("/")
def halaman():
    return render_template_string(HALAMAN)


@bp.route("/api/periksa")
def api_periksa():
    from sps_siap import ringkas
    return jsonify(ringkas())


@bp.route("/api/laporan")
def api_laporan():
    from sps_siap import ringkas
    isi = json.dumps(ringkas(), ensure_ascii=False, indent=2)
    return Response(isi, mimetype="application/json",
                    headers={"Content-Disposition": 'attachment; filename="kesiapan-produksi.json"'})
