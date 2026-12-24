"""/izin/: minta izin unduh (semua pengguna), memutuskan dan membagikan data (Pengatur Data dan Admin)."""

from __future__ import annotations

from flask import Blueprint, abort, g, jsonify, redirect, render_template_string, request

import sps_audit
from sps_izin import data

bp = Blueprint("sps_izin", __name__, url_prefix="/izin")

HALAMAN = """<!doctype html><html lang="id"><meta charset="utf-8"><title>Izin unduh</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style nonce="{{ csp_nonce() }}">body{font:14px system-ui;margin:24px}table{border-collapse:collapse;width:100%}
td,th{border-bottom:1px solid #ddd;padding:8px;text-align:left;vertical-align:top}form{display:inline}
input,select,button{font:inherit;padding:5px 8px;margin:2px}small{color:#555}.gulir{overflow-x:auto}
.ya{color:#166534}.tidak{color:#9a3412}label{margin-right:10px;white-space:nowrap}</style>
<h2>Izin unduh</h2>
<p>Semua orang boleh melihat, mengolah, membagikan, dan menayangkan di dalam ALDx sesuai hak datanya.
Membawa data keluar perlu izin.</p>
<p>Izin Anda sekarang: {% for j, label in jenis.items() %}<br><b>{{ label }}</b>:
<span class="{{ 'ya' if punya[j] else 'tidak' }}">{{ "boleh" if punya[j] else "belum boleh" }}</span>{% endfor %}</p>
<h3>Minta izin</h3>
<form method="post" action="/izin/minta"><input type="hidden" name="csrf_token" value="{{ csrf }}">
<select name="jenis">{% for j, label in jenis.items() %}<option value="{{ j }}">{{ label }}</option>{% endfor %}</select>
<input name="alasan" size="40" maxlength="250" required placeholder="Untuk keperluan apa?">
<button>Kirim permintaan</button></form>
<h3>{{ "Permintaan dan izin" if pengatur else "Permintaan saya" }}</h3>
<div class="gulir"><table><tr><th>Untuk</th><th>Jenis</th><th>Alasan</th><th>Status</th><th>Berlaku sampai</th><th></th></tr>
{% for r in baris %}<tr><td>{{ nama.get(r.user_id, "?") if r.user_id else "role " ~ r.peran }}</td><td>{{ r.jenis }}</td>
<td>{{ r.alasan or "" }}</td><td>{{ r.status }}{% if r.diputus_oleh %} <small>oleh {{ r.diputus_oleh }}</small>{% endif %}</td>
<td>{% if r.status == "disetujui" %}{{ r.berlaku_sampai.strftime("%d-%m-%Y %H:%M") if r.berlaku_sampai else "tanpa batas" }}{% endif %}</td>
<td>{% if pengatur and r.status in ("menunggu", "disetujui") %}<form method="post" action="/izin/putuskan">
<input type="hidden" name="csrf_token" value="{{ csrf }}"><input type="hidden" name="id" value="{{ r.id }}">
{% if r.status == "menunggu" %}<select name="hari">{% for h, l in masa.items() %}<option value="{{ h }}" {{ "selected" if h == 7 }}>{{ l }}</option>{% endfor %}</select>
<button name="status" value="disetujui">Setujui</button><button name="status" value="ditolak">Tolak</button>
{% else %}<button name="status" value="dicabut">Cabut</button>{% endif %}</form>{% endif %}</td></tr>
{% else %}<tr><td colspan="6">Belum ada.</td></tr>{% endfor %}</table></div>
{% if pengatur %}
<h3>Beri izin langsung</h3>
<form method="post" action="/izin/beri"><input type="hidden" name="csrf_token" value="{{ csrf }}">
<select name="untuk" required><option value="">pengguna atau role…</option>
<optgroup label="Pengguna">{% for i, n in nama.items() %}<option value="u:{{ i }}">{{ n }}</option>{% endfor %}</optgroup>
<optgroup label="Semua anggota role">{% for p in peran_beri %}<option value="p:{{ p }}">{{ p }}</option>{% endfor %}</optgroup></select>
<select name="jenis">{% for j, label in jenis.items() %}<option value="{{ j }}">{{ label }}</option>{% endfor %}</select>
<select name="hari">{% for h, l in masa.items() %}<option value="{{ h }}" {{ "selected" if h == 7 }}>{{ l }}</option>{% endfor %}</select>
<button>Beri izin</button></form>
<h3>Data unggahan: siapa boleh melihat</h3>
<p><small>Data hasil unggahan (.aldx atau ALDs) awalnya hanya terlihat pengunggah dan Admin. Centang role yang boleh
melihat seluruh barisnya. Pembatasan per baris yang lebih rinci diatur di Kelola › Hak akses data (RLS).</small></p>
<div class="gulir"><table><tr><th>Data</th><th>Boleh dilihat oleh</th></tr>
{% for aturan, ds, boleh in unggahan %}<tr><td>{{ ds.table_name }}<br><small>{{ aturan.name }}</small></td><td>
<form method="post" action="/izin/bagikan"><input type="hidden" name="csrf_token" value="{{ csrf }}">
<input type="hidden" name="id" value="{{ aturan.id }}">
{% for p in peran_data %}<label><input type="checkbox" name="role" value="{{ p }}" {{ "checked" if p in boleh }}> {{ p }}</label>{% else %}
<small>Belum ada role tujuan. Buat dulu di Kelola › Role (mis. per bagian).</small>{% endfor %}
<button>Simpan</button></form></td></tr>{% else %}<tr><td colspan="2">Belum ada data unggahan.</td></tr>{% endfor %}</table></div>
{% endif %}
{% if admin %}<h3>Pengatur Data</h3><p>Sekarang: {{ petugas|join(", ") or "belum ada" }}.</p>
<form method="post" action="/izin/petugas"><input type="hidden" name="csrf_token" value="{{ csrf }}">
<select name="user_id" required><option value="">pengguna…</option>{% for i, n in nama.items() %}<option value="{{ i }}">{{ n }}</option>{% endfor %}</select>
<button name="apa" value="tambah">Jadikan Pengatur Data</button><button name="apa" value="lepas">Lepas</button></form>{% endif %}"""


def _masuk():
    from flask_login import current_user
    if not current_user.is_authenticated:
        abort(401)
    return g.user


def _pengatur():
    user = _masuk()
    if not data.pengatur(user):
        abort(403)
    return user


@bp.route("/api/saya")
def api_saya():
    user = _masuk()
    return jsonify({j: data.boleh(j, user) for j in data.JENIS})


@bp.route("/")
def beranda():
    from flask_login import current_user
    from flask_wtf.csrf import generate_csrf
    from superset import security_manager as sm
    if not current_user.is_authenticated:
        return redirect("/login/?next=/izin/")
    user = g.user
    atur, admin = data.pengatur(user), sm.is_admin()
    if admin:
        sm.add_role(data.PERAN_PENGATUR)
    pengguna = sorted((u for u in sm.get_all_users() if u.is_active), key=lambda u: u.username.lower()) if atur else [user]
    role = sorted(r.name for r in sm.get_all_roles()) if atur else []
    return render_template_string(
        HALAMAN, jenis=data.JENIS, masa=data.MASA, csrf=generate_csrf(), pengatur=atur, admin=admin,
        punya={j: data.boleh(j, user) for j in data.JENIS}, baris=data.daftar(None if atur else user.id),
        nama={u.id: u.username if u.is_active else f"{u.username} (nonaktif)"
              for u in (sm.get_all_users() if atur else pengguna)},
        peran_beri=[r for r in role if r not in {"Admin", "Superadmin", "Public", "Penonton Sematan"}],
        peran_data=[r for r in role if r not in data.ROLE_BUKAN_TUJUAN],
        unggahan=data.data_unggahan() if atur else [],
        petugas=[u.username for u in pengguna if any(r.name == data.PERAN_PENGATUR for r in u.roles)])


def _lakukan(aksi: str, objek: str, kerja):
    try:
        kerja()
    except ValueError as exc:
        return render_template_string('<meta charset="utf-8"><p>{{ pesan }}</p><a href="/izin/">Kembali</a>',
                                      pesan=str(exc)), 400
    sps_audit.catat("izin", aksi, objek)
    return redirect("/izin/")


@bp.route("/minta", methods=["POST"])
def minta():
    user, f = _masuk(), request.form
    return _lakukan("Minta izin unduh", f.get("jenis", ""),
                    lambda: data.minta(user.id, f.get("jenis", ""), f.get("alasan", "")))


@bp.route("/putuskan", methods=["POST"])
def putuskan():
    user, f = _pengatur(), request.form
    return _lakukan(f"Izin unduh {f.get('status', '')[:12]}", f.get("id", ""),
                    lambda: data.putuskan(f.get("id", 0, type=int), f.get("status", ""), user,
                                          f.get("hari", 7, type=int)))


@bp.route("/beri", methods=["POST"])
def beri():
    user, f = _pengatur(), request.form
    jenis_untuk, _, isi = f.get("untuk", "").partition(":")
    return _lakukan("Beri izin unduh", f"{f.get('jenis', '')} untuk {f.get('untuk', '')}", lambda: data.beri(
        f.get("jenis", ""), f.get("hari", 7, type=int), user,
        user_id=int(isi) if jenis_untuk == "u" and isi.isdigit() else None,
        peran=isi if jenis_untuk == "p" else None))


@bp.route("/bagikan", methods=["POST"])
def bagikan():
    _pengatur()
    rid, role = request.form.get("id", 0, type=int), request.form.getlist("role")
    return _lakukan("Bagikan data unggahan", f"{rid}: {', '.join(role) or 'hanya pengunggah'}",
                    lambda: data.bagikan_data(rid, role))


@bp.route("/petugas", methods=["POST"])
def petugas():
    from superset import security_manager as sm
    _masuk()
    if not sm.is_admin():
        abort(403)
    akun = sm.get_user_by_id(request.form.get("user_id", 0, type=int))
    apa = request.form.get("apa", "")

    def kerja():
        if akun is None or apa not in ("tambah", "lepas"):
            raise ValueError("Pilih pengguna.")
        role = sm.add_role(data.PERAN_PENGATUR) or sm.find_role(data.PERAN_PENGATUR)
        akun.roles = [r for r in akun.roles if r.name != data.PERAN_PENGATUR] + ([role] if apa == "tambah" else [])
        sm.update_user(akun)
    return _lakukan(f"Pengatur Data {apa[:8]}", getattr(akun, "username", ""), kerja)
