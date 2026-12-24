"""/desktop/: halaman persetujuan (Admin) dan API yang dipanggil ALDs."""

from __future__ import annotations

import logging
from collections import Counter

from flask import Blueprint, abort, g, jsonify, redirect, render_template_string, request

import sps_audit
from sps_berkas.sandi import GalatBerkas
from sps_desktop import data

log = logging.getLogger(__name__)
bp = Blueprint("sps_desktop", __name__, url_prefix="/desktop")


def _bearer() -> str:
    jenis, _, nilai = request.headers.get("Authorization", "").partition(" ")
    return nilai.strip() if jenis == "Bearer" else ""


@bp.route("/api/daftar", methods=["POST"])
def api_daftar():
    d = request.get_json(silent=True)
    if not isinstance(d, dict) or (request.content_length or 0) > 4096:
        return jsonify(error="Permintaan tidak sah."), 400
    try:
        pid, kunci = data.daftar_baru(d, request.remote_addr or "")
    except data.Penuh as exc:
        return jsonify(error=str(exc)), 429
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    sps_audit.catat("desktop", "Minta sambungan ALDs", d.get("username"), {"perangkat": str(d.get("perangkat"))[:128]},
                    oleh=str(d.get("username")))
    return jsonify(id=pid, kunci=kunci), 202


@bp.route("/api/daftar/<pid>")
def api_status(pid: str):
    hasil = data.status(pid[:32], _bearer())
    if hasil is None:
        return jsonify(error="Permintaan tidak dikenal."), 401
    return jsonify(hasil)


@bp.route("/api/terbit", methods=["POST"])
def api_terbit():
    """Impor .aldx sebagai pengguna ALDx yang dipautkan Admin."""
    from superset import security_manager as sm
    from superset.utils.core import override_user

    from sps_berkas import paket
    from sps_berkas.tampilan import _maks_mb

    r = data.pemilik_token(_bearer()) if _bearer() else None
    user = sm.get_user_by_id(r.user_id) if r else None
    if user is None or not user.is_active:
        return jsonify(error="Sambungan belum disetujui atau sudah dicabut."), 403
    maks = (_maks_mb() or 200) * 1024 * 1024
    if (request.content_length or 0) > maks:
        return jsonify(error="Berkas terlalu besar."), 413
    isi = request.get_data(cache=False)
    with override_user(user):
        g._login_user = user  # sebagian modul ALDx membaca current_user (flask_login)
        try:
            hasil = paket.impor(isi, request.headers.get("X-ALDs-Sandi") or None, {}, "salinan", True)
        except GalatBerkas as exc:
            return jsonify(error=str(exc)), 400
        sps_audit.catat("desktop", "Unggah dari ALDs", hasil["judul"], {"perangkat": r.perangkat}, oleh=user.username)
    return jsonify(hasil)


# --- Halaman Admin -----------------------------------------------------------
HALAMAN = """<!doctype html><html lang="id"><meta charset="utf-8"><title>Sambungan ALDs</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style nonce="{{ csp_nonce() }}">body{font:14px system-ui;margin:24px}table{border-collapse:collapse;width:100%}
td,th{border-bottom:1px solid #ddd;padding:8px;text-align:left;vertical-align:top}form{display:inline}
small{display:block;color:#555}.awas{color:#9a3412}.gulir{overflow-x:auto}</style>
<h2>Sambungan ALDs</h2>
<p>Setujui hanya permintaan yang Anda kenal. Unggahan berjalan dengan hak akses pengguna ALDx yang dipilih.</p>
<div class="gulir"><table><tr><th>Diminta</th><th>Pengguna ALDs (isian sendiri)</th><th>Komputer</th><th>Status</th><th>Akun ALDx yang mirip</th><th>Tindakan</th></tr>
{% for r in baris %}<tr><td>{{ r.dibuat.strftime("%d-%m-%Y %H:%M") }}<br>{{ r.alamat }}</td>
<td><b>{{ r.username }}</b><br>{{ r.nama }} {{ r.surel }}</td><td>{{ r.perangkat }}</td>
<td>{{ r.status }}{% if r.user_id %} → {{ nama_user.get(r.user_id, "?") }}{% endif %}</td>
<td>{% if r.status != "disetujui" %}{% for skor, u, alasan in saran[r.id] %}<div><b>{{ u.username }}</b> ({{ peran[u.id] }})
<small>{{ alasan }}{% if tersambung.get(u.id) %}; sudah punya {{ tersambung[u.id] }} komputer tersambung{% endif %}</small>
{% if u.id not in bisa_unggah %}<small class="awas">peran ini belum boleh mengunggah data</small>{% endif %}</div>
{% else %}<span class="awas">Tidak ada yang mirip. Bila orangnya benar pegawai, buat akunnya dulu di Kelola › Pengguna.</span>
{% endfor %}{% endif %}</td><td>
<form method="post" action="/desktop/tindakan"><input type="hidden" name="csrf_token" value="{{ csrf }}">
<input type="hidden" name="id" value="{{ r.id }}">
{% if r.status != "disetujui" %}<select name="user_id"><option value="">pilih pengguna ALDx…</option>
{% for u in pengguna %}<option value="{{ u.id }}" {% if pilih[r.id] == u.id %}selected{% endif %}>{{ u.username }}</option>{% endfor %}</select>
<button name="tindakan" value="disetujui">Setujui</button>{% endif %}
{% if r.status == "menunggu" %}<button name="tindakan" value="ditolak">Tolak</button>{% endif %}
{% if r.status == "disetujui" %}<button name="tindakan" value="dicabut">Cabut</button>{% endif %}
</form></td></tr>{% else %}<tr><td colspan="6">Belum ada permintaan.</td></tr>{% endfor %}</table></div>"""


def _harus_admin() -> None:
    from flask_login import current_user
    from superset import security_manager as sm
    if not current_user.is_authenticated or not sm.is_admin():
        abort(403)


@bp.route("/")
def beranda():
    from flask_login import current_user
    from flask_wtf.csrf import generate_csrf
    from superset import security_manager as sm
    if not current_user.is_authenticated:
        return redirect("/login/?next=/desktop/")
    _harus_admin()
    pengguna = sorted((u for u in sm.get_all_users() if u.is_active), key=lambda u: u.username.lower())
    baris = data.semua()
    saran = {r.id: data.mirip(r, pengguna) for r in baris}
    tersambung = Counter(r.user_id for r in baris if r.status == "disetujui")
    return render_template_string(
        HALAMAN, baris=baris, pengguna=pengguna, csrf=generate_csrf(), nama_user={u.id: u.username for u in pengguna},
        saran=saran, tersambung=tersambung, pilih={pid: _pilihan(s) for pid, s in saran.items()},
        peran={u.id: ", ".join(p.name for p in u.roles) for u in pengguna},
        bisa_unggah={u.id for u in pengguna if _bisa_unggah(u)})


def _pilihan(saran: list) -> int | None:
    """Akun yang terpilih lebih dulu: hanya bila jelas satu yang cocok, dan tidak pernah akun Admin
    (isian pemohon tidak diverifikasi; siapa pun bisa mengaku bernama "admin")."""
    if not saran or saran[0][0] < 80 or (len(saran) > 1 and saran[1][0] == saran[0][0]):
        return None
    akun = saran[0][1]
    return None if any(p.name == "Admin" for p in akun.roles) else akun.id


def _bisa_unggah(akun) -> bool:
    """Peran akun termasuk yang boleh memuat data berkas (Pengaturan berkas.peran_muat_data)."""
    from sps_server import penyimpanan
    izinkan = set(penyimpanan.nilai_semua().get("berkas.peran_muat_data") or ["Admin"])
    return any(p.name in izinkan for p in akun.roles)


@bp.route("/tindakan", methods=["POST"])
def tindakan():
    _harus_admin()
    pid, apa = request.form.get("id", "")[:32], request.form.get("tindakan", "")
    r = data.satu(pid)
    if r is None:
        abort(404)
    try:
        data.putuskan(pid, apa, g.user.username, request.form.get("user_id", type=int))
    except ValueError as exc:
        return str(exc), 400
    sps_audit.catat("desktop", f"Sambungan ALDs {apa}", r.username, {"perangkat": r.perangkat})
    return redirect("/desktop/")
