"""/akses/: halaman Akses (khusus Admin)."""
from __future__ import annotations

from flask import Blueprint, jsonify, redirect, render_template_string, request

bp = Blueprint("sps_akses_ui", __name__, url_prefix="/akses")

HALAMAN = """<!doctype html><html lang="id"><meta charset="utf-8"><title>Akses</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style nonce="{{ csp_nonce() }}">body{font:14px system-ui;margin:24px;max-width:1100px}h1{font-size:20px;margin:0 0 6px}h2{font-size:16px;margin:26px 0 6px}
.kal{font-size:17px;font-weight:600;padding:12px 14px;border-radius:8px;margin:12px 0;background:#FFF6DB;color:#8A6D00}.kal.ok{background:#E3F6EE;color:#0B7A52}
table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #ddd;padding:7px;text-align:left;vertical-align:top}small{color:#555}
.no{color:#B42318;font-weight:600}.ok{color:#0B7A52}.tautan a{margin-right:14px}</style>
<h1>Akses</h1><small>Siapa, peran, baris, lalu uji: satu halaman. Hanya membaca; ubahnya di halaman tujuan.</small>
<div id="kal" class="kal">Memeriksa…</div><p class="tautan" id="tautan"></p>
<h2>Dataset dan aturan baris</h2>
<table><thead><tr><th>Dataset</th><th>Kolom wilayah</th><th>Aturan baris</th><th>Kolom pribadi</th><th>Pembaca</th></tr></thead><tbody id="ds"></tbody></table>
<h2>Pengguna</h2>
<table><thead><tr><th>Nama</th><th>Peran</th><th>Masuk terakhir</th><th>Status</th></tr></thead><tbody id="pg"></tbody></table>
<h2>Verifikasi dua langkah Admin</h2><p id="dl"></p>
<script nonce="{{ csp_nonce() }}">
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
fetch("/akses/api/ringkas", {credentials: "same-origin"}).then(r => r.json()).then(j => {
  const k = document.getElementById("kal"); k.textContent = j.kalimat; k.className = "kal" + (j.kalimat.startsWith("Semua") ? " ok" : "");
  document.getElementById("tautan").innerHTML = j.tautan.map(t => `<a href="${esc(t.url)}" target="_top">${esc(t.nama)}</a>`).join("");
  document.getElementById("ds").innerHTML = j.dataset.map(d => `<tr><td>${esc(d.nama)}</td><td>${esc(d.wilayah.join(", ") || "-")}</td>
    <td>${d.aturan.length ? '<span class="ok">' + esc(d.aturan.join(", ")) + "</span>" : (d.wilayah.length || d.pribadi.length ? '<span class="no">Belum ada</span>' : "<small>Terbuka</small>")}</td>
    <td>${esc(d.pribadi.join(", ") || "-")}</td><td>${d.pembaca}</td></tr>`).join("");
  document.getElementById("pg").innerHTML = j.pengguna.map(u => `<tr><td>${esc(u.nama)}</td><td>${esc(u.peran.join(", "))}</td><td>${esc(u.terakhir)}</td>
    <td>${u.aktif ? "Aktif" : "Nonaktif"}${u.wajib_ganti ? ' <span class="no">wajib ganti sandi</span>' : ""}${u.sandi_bawaan ? ' <span class="no">sandi bawaan</span>' : ""}${u.dua_langkah ? " · dua langkah" : ""}</td></tr>`).join("");
  document.getElementById("dl").innerHTML = j.dua_langkah.nyala ? "Menyala: Admin yang masuk dengan sandi diminta kode autentikator." :
    'Mati. Nyalakan di Pusat Kendali › Pengaturan › Keamanan agar Admin yang masuk dengan sandi diminta kode autentikator.';
});
</script></html>"""


@bp.before_request
def _khusus_admin():
    if request.path.startswith("/akses/dua-langkah"):
        return None
    from flask_login import current_user
    from superset import security_manager as sm
    if not current_user.is_authenticated:
        return (jsonify(error="Silakan login"), 401) if "/api/" in request.path else redirect(f"/login/?next={request.path}")
    if not sm.is_admin():
        if "/api/" in request.path:
            return jsonify(error="Khusus Admin"), 403
        from sps_tolak import halaman_tolak
        return halaman_tolak("Halaman Akses khusus Admin.")
    return None


@bp.route("/")
def halaman():
    return render_template_string(HALAMAN)


@bp.route("/api/ringkas")
def api_ringkas():
    from sps_akses_ui import ringkas
    return jsonify(ringkas())
