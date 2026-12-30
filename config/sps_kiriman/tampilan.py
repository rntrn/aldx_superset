"""/kiriman/: persetujuan unggahan, kirim ke pengguna, lacak, dan kotak masuk."""

from __future__ import annotations

from pathlib import Path

from flask import Blueprint, Response, abort, g, jsonify, redirect, render_template_string, request

from sps_kiriman import data

bp = Blueprint("sps_kiriman", __name__)
FOLDER = Path(__file__).resolve().parent

_KEPALA = """<!doctype html><html lang="id"><meta charset="utf-8"><title>Kiriman data</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style nonce="{{ csp_nonce() }}">body{font:14px system-ui;margin:24px}table{border-collapse:collapse;width:100%}
td,th{border-bottom:1px solid #ddd;padding:7px;text-align:left;vertical-align:top}form{display:inline}
input,select,button,textarea{font:inherit;padding:5px 8px;margin:2px}select[multiple]{min-width:200px;height:130px;vertical-align:top}
small{color:#555}.gulir{overflow-x:auto}.ya{color:#166534}.tidak{color:#9a3412}</style>"""

HALAMAN = _KEPALA + """
<h2>Kiriman data</h2>
<h3>Diterima</h3><div class="gulir"><table><tr><th>Waktu</th><th>Dari</th><th>Isi</th><th>Pesan</th></tr>
{% for k in diterima %}<tr><td>{{ k.dibuat.strftime("%d-%m-%Y %H:%M") }}</td><td>{{ k.pengirim }}</td>
<td><a href="{{ k.alamat }}" target="_top">{{ k.judul }}</a> <small>{{ k.jenis }}{% if not k.dibuka %} · baru{% endif %}</small></td>
<td>{{ k.pesan or "" }}</td></tr>{% else %}<tr><td colspan="4">Belum ada.</td></tr>{% endfor %}</table></div>

{% if penyetuju %}<h3>Menunggu persetujuan ({{ antrean|length }})</h3>
<div class="gulir"><table><tr><th>Waktu</th><th>Pengunggah</th><th>Berkas</th><th>Dari</th><th>Tindakan</th></tr>
{% for u in antrean %}<tr><td>{{ u.dibuat.strftime("%d-%m-%Y %H:%M") }}</td><td>{{ u.oleh }}</td>
<td><a href="/kiriman/unggahan/{{ u.id }}">{{ u.nama }}</a><br><small>ke-{{ u.versi }} · {{ (u.ukuran/1024)|round|int }} KB · sidik {{ u.sidik[:12] }}
{% if u.status == "gagal" %}<br><span class="tidak">{{ u.alasan }}</span>{% endif %}</small></td>
<td>{{ u.aplikasi }} <small>{{ u.perangkat or "" }} {{ u.alamat }}</small></td><td>
{% if u.oleh == saya %}<small>menunggu penyetuju lain</small>{% else %}<a href="/kiriman/unggahan/{{ u.id }}">Periksa &amp; putuskan</a>{% endif %}</td></tr>
{% else %}<tr><td colspan="5">Tidak ada yang menunggu.</td></tr>{% endfor %}</table></div>{% endif %}

<h3>{{ "Riwayat unggahan" if penyetuju else "Unggahan saya" }}</h3>
<div class="gulir"><table><tr><th>Waktu</th><th>Pengunggah</th><th>Berkas</th><th>Dari</th><th>Status</th></tr>
{% for u in riwayat %}<tr><td>{{ u.dibuat.strftime("%d-%m-%Y %H:%M") }}</td><td>{{ u.oleh }}</td><td>{{ u.nama }} <small>ke-{{ u.versi }}</small></td>
<td>{{ u.aplikasi }}</td><td>{{ u.status }}{% if u.diputus_oleh %} <small>oleh {{ u.diputus_oleh }}</small>{% endif %}
{% if u.alasan %}<br><small>{{ u.alasan }}</small>{% endif %}</td></tr>{% else %}<tr><td colspan="5">Belum ada.</td></tr>{% endfor %}</table></div>

<h3>Kirim</h3>
{% if pilihan %}<form method="post" action="/kiriman/kirim"><input type="hidden" name="csrf_token" value="{{ csrf }}">
<select name="objek" required><option value="">yang dikirim…</option>{% for grup, isi in pilihan %}<optgroup label="{{ grup }}">
{% for nilai, label in isi %}<option value="{{ nilai }}">{{ label }}</option>{% endfor %}</optgroup>{% endfor %}</select>
<select name="orang" multiple title="Penerima (orang)">{% for n in orang %}<option>{{ n }}</option>{% endfor %}</select>
<select name="peran" multiple title="Penerima (role)">{% for n in peran %}<option>{{ n }}</option>{% endfor %}</select>
<input name="pesan" size="36" maxlength="500" placeholder="Pesan (opsional)"><button>Kirim</button></form>
<p><small>Penerima mendapat hak baca data di objek itu (aturan per baris/RLS tetap berlaku). Unduhan tetap perlu
<a href="/izin/">izin unduh</a>.</small></p>{% else %}<p><small>Belum ada dashboard, chart, atau story milik Anda untuk dikirim.</small></p>{% endif %}

<h3>Terkirim dan pelacakan</h3>
{% for k in terkirim %}<p><b>{{ k.judul }}</b> <small>{{ k.jenis }} · {{ k.pengirim }} · {{ k.dibuat.strftime("%d-%m-%Y %H:%M") }}</small>
{% if k.dicabut %}<span class="tidak">dicabut</span>{% else %}<form method="post" action="/kiriman/cabut"><input type="hidden" name="csrf_token" value="{{ csrf }}">
<input type="hidden" name="id" value="{{ k.id }}"><button>Cabut</button></form>{% endif %}</p>
<div class="gulir"><table><tr><th>Penerima</th><th>Dibuka</th><th>Diunduh</th><th>Boleh unduh data</th></tr>
{% for p in k.penerima %}<tr><td>{{ p.username }}</td>
<td>{% if p.dibuka %}<span class="ya">{{ p.dibuka.strftime("%d-%m %H:%M") }}</span> <small>{{ p.jumlah_buka }}×</small>{% else %}<span class="tidak">belum</span>{% endif %}</td>
<td>{% if p.diunduh %}{{ p.diunduh.strftime("%d-%m %H:%M") }} <small>{{ p.jumlah_unduh }}×</small>{% else %}belum{% endif %}</td>
<td>{{ "ya" if izin.get(p.username) else "tidak" }}</td></tr>{% endfor %}</table></div>
{% else %}<p><small>Belum ada.</small></p>{% endfor %}
<p><small>Yang terlacak: dibuka, unduhan data lewat ALDx, ekspor definisi, dan pengambilan data oleh aplikasi. Foto layar
dan salin tangan tidak bisa dilacak.</small></p>
{% if admin %}<p><small>Penyetuju = Admin dan peran <b>Pengatur Data</b>. Tunjuk di bagian bawah <a href="/izin/">Izin unduh</a>.
Mode rahasia: Pusat Kendali › Pengaturan.</small></p>{% endif %}"""

PERIKSA = _KEPALA + """
<p><a href="/kiriman/">← Kiriman data</a></p><h2>{{ u.nama }}</h2>
<p>{{ u.oleh }} · {{ u.aplikasi }} {{ u.perangkat or "" }} · {{ u.dibuat.strftime("%d-%m-%Y %H:%M") }} · status <b>{{ u.status }}</b><br>
<small>sidik SHA-256 {{ u.sidik }}</small></p>
{% if p.catatan %}<p>{{ p.catatan }}</p>{% elif p.kolom %}<p>Tabel tujuan <b>{{ p.tabel }}</b>; bila sudah ada: <b>{{ p.bila_sudah_ada }}</b></p>
<div class="gulir"><table><tr>{% for k in p.kolom %}<th>{{ k }}</th>{% endfor %}</tr>
{% for b in p.baris %}<tr>{% for v in b %}<td>{{ v }}</td>{% endfor %}</tr>{% endfor %}</table></div>
{% else %}<p>Jenis <b>{{ p.jenis }}</b>: {{ p.judul }} <small>(dibuat {{ p.dibuat_oleh }})</small></p>
<p>Dataset: {{ p.dataset|join(", ") or "-" }}</p><p><small>{{ p.isi_berkas|join(" · ") }}</small></p>{% endif %}
{% if putus %}<form method="post" action="/kiriman/putuskan"><input type="hidden" name="csrf_token" value="{{ csrf }}">
<input type="hidden" name="id" value="{{ u.id }}"><input name="alasan" size="40" maxlength="500" placeholder="Catatan (wajib bila menolak)">
<button name="apa" value="setuju">Setujui</button><button name="apa" value="tolak">Tolak</button></form>{% endif %}"""

M06 = _KEPALA + """
<h2>Semua penerima akan melihat seluruh data</h2>
<p>{{ pesan }}</p>
<form method="post" action="/kiriman/kirim"><input type="hidden" name="csrf_token" value="{{ csrf }}">
<input type="hidden" name="objek" value="{{ f.objek }}">{% for n in f.orang %}<input type="hidden" name="orang" value="{{ n }}">{% endfor %}
{% for n in f.peran %}<input type="hidden" name="peran" value="{{ n }}">{% endfor %}<input type="hidden" name="pesan" value="{{ f.pesan }}">
<p><label>Alasan tetap mengirim (masuk jejak audit)<br><input name="alasan" size="60" maxlength="500" required></label></p>
<a href="/rowlevelsecurity/list/">Buat aturan</a> &nbsp; <a href="/kiriman/">Batal</a> &nbsp; <button>Tetap kirim</button></form>"""

_GALAT = '<!doctype html><meta charset="utf-8"><p>{{ pesan }}</p><a href="/kiriman/">Kembali</a>'


def _masuk():
    from flask_login import current_user
    if not current_user.is_authenticated:
        abort(401)
    return g.user


def _pilihan(user) -> list:
    """[(grup, [(nilai, label)])] objek yang boleh dikirim pengguna ini."""
    from superset import db
    from superset.connectors.sqla.models import SqlaTable
    from superset.models.dashboard import Dashboard
    from superset.models.slice import Slice
    semua = data.penyetuju(user)

    def milik(model):
        q = db.session.query(model)
        if not semua:
            q = q.filter(model.owners.any(id=user.id))
        return q.order_by(model.id.desc()).limit(300)
    hasil = [("Dashboard", [(f"dashboard:{d.id}", d.dashboard_title) for d in milik(Dashboard)]),
             ("Chart", [(f"chart:{s.id}", s.slice_name) for s in milik(Slice)])]
    try:
        from sps_ai import story
        with story._db().engine.connect() as c:
            baris = c.execute(story.STORY.select()).mappings().all()
        hasil.append(("Story", [(f"story:{r['id']}", r["judul"]) for r in baris
                                if semua or story.pemilik(r["id"]) == user.username]))
    except Exception:  # noqa: BLE001 - story tidak wajib ada
        pass
    if semua:
        hasil.append(("Dataset", [(f"dataset:{t.id}", t.table_name)
                                  for t in db.session.query(SqlaTable).order_by(SqlaTable.table_name).limit(500)
                                  if not t.table_name.startswith("ramalan__")]))
    return [(n, i) for n, i in hasil if i]


@bp.route("/kiriman/")
def beranda():
    from flask_login import current_user
    from flask_wtf.csrf import generate_csrf
    from superset import security_manager as sm
    from sps_izin import data as izin_data
    if not current_user.is_authenticated:
        return redirect("/login/?next=/kiriman/")
    user = g.user
    boleh = data.penyetuju(user)
    riwayat = data.daftar_unggahan(None if boleh else user.id)
    terkirim = data.daftar_terkirim(user)
    pilihan = _pilihan(user)
    nama = sorted(u.username for u in sm.get_all_users() if u.is_active and u.id != user.id)
    peran = sorted(r.name for r in sm.get_all_roles()
                   if r.name not in {"Public", "Penonton Sematan", "ALDs"}
                   and not r.name.startswith(("Bagikan dashboard ", data.AWALAN_PERAN)))
    penerima = {p["username"] for k in terkirim for p in k["penerima"]}
    akun = {n: sm.find_user(username=n) for n in penerima}
    return render_template_string(
        HALAMAN, penyetuju=boleh, admin=sm.is_admin(), saya=user.username, csrf=generate_csrf(),
        diterima=data.daftar_diterima(user.username),
        antrean=[u for u in riwayat if u["status"] in ("menunggu", "gagal")],
        riwayat=[u for u in riwayat if u["status"] != "menunggu"],
        pilihan=pilihan, orang=nama if pilihan else [], peran=peran if pilihan else [], terkirim=terkirim,
        izin={n: izin_data.boleh("data", a) for n, a in akun.items() if a})


@bp.route("/kiriman/unggahan/<int:kid>")
def periksa(kid: int):
    from flask_wtf.csrf import generate_csrf
    user = _masuk()
    u = data.satu(kid)
    if u is None or not (data.penyetuju(user) or u["user_id"] == user.id):
        abort(404)
    return render_template_string(
        PERIKSA, u=u, p=data.pratinjau(u), csrf=generate_csrf(),
        putus=data.penyetuju(user) and u["oleh"] != user.username and u["status"] in ("menunggu", "gagal"))


def _lakukan(kerja):
    try:
        kerja()
    except ValueError as exc:
        return render_template_string(_GALAT, pesan=str(exc)), 400
    return redirect("/kiriman/")


@bp.route("/kiriman/putuskan", methods=["POST"])
def putuskan():
    user = _masuk()
    if not data.penyetuju(user):
        abort(403)
    nama, f = user.username, request.form
    return _lakukan(lambda: data.putuskan(f.get("id", 0, type=int), f.get("apa") == "setuju", nama,
                                          f.get("alasan", "")))


@bp.route("/kiriman/kirim", methods=["POST"])
def kirim():
    user, f = _masuk(), request.form
    jenis, _, oid = f.get("objek", "").partition(":")
    try:
        data.kirim(user, jenis, int(oid) if oid.isdigit() else 0, f.getlist("orang")[:200], f.getlist("peran")[:30],
                   f.get("pesan", ""), f.get("alasan", ""))
    except data.PerluAlasan as exc:               # M06: dataset tanpa aturan baris, perlu alasan atau aturan dulu
        from flask_wtf.csrf import generate_csrf
        return render_template_string(M06, pesan=str(exc), csrf=generate_csrf(), f={
            "objek": f.get("objek", ""), "orang": f.getlist("orang")[:200], "peran": f.getlist("peran")[:30],
            "pesan": f.get("pesan", "")}), 409
    except ValueError as exc:
        return render_template_string(_GALAT, pesan=str(exc)), 400
    return redirect("/kiriman/")


@bp.route("/kiriman/cabut", methods=["POST"])
def cabut():
    user = _masuk()
    return _lakukan(lambda: data.cabut(user, request.form.get("id", 0, type=int)))


@bp.route("/kiriman/api/status/<int:kid>")
def api_status(kid: int):
    """Untuk aplikasi yang masuk dengan nama & sandi (SwarmAI): status unggahan miliknya."""
    from sps_kiriman.jalur import _pengguna
    user = _pengguna()
    if user is None:
        return jsonify(error="Silakan login"), 401
    u = data.satu(kid)
    if u is None or not (u["user_id"] == user.id or data.penyetuju(user)):
        return jsonify(error="Tidak ditemukan."), 404
    return jsonify(id=kid, status=u["status"], alasan=u["alasan"] or "", nama=u["nama"])


@bp.route("/kiriman/api/mode")
def api_mode():
    """Status Mode rahasia untuk klien yang masuk lewat web (cookie) atau token API."""
    from sps_kiriman.jalur import _pengguna, mode_rahasia
    if _pengguna() is None:
        return jsonify(error="Silakan login"), 401
    return jsonify(rahasia=mode_rahasia())


@bp.route("/kiriman/rahasia.js")
def skrip():
    return Response((FOLDER / "rahasia.js").read_bytes(), mimetype="application/javascript",
                    headers={"Cache-Control": "public, max-age=3600"})


@bp.route("/robots.txt")
def robots():
    return Response("User-agent: *\nDisallow: /\n", mimetype="text/plain")
