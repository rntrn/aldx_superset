"""/metrik/: halaman Metrik resmi (dataset resmi, metrik resmi, usulan perubahan). Semua pengguna login boleh melihat."""
from __future__ import annotations

from flask import Blueprint, abort, jsonify, redirect, render_template_string, request

bp = Blueprint("sps_resmi", __name__, url_prefix="/metrik")

HALAMAN = """<!doctype html><html lang="id"><meta charset="utf-8"><title>Metrik resmi</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style nonce="{{ csp_nonce() }}">body{font:14px system-ui;margin:24px;max-width:1100px}h1{font-size:20px;margin:0 0 6px}h2{font-size:16px;margin:26px 0 6px}
table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #ddd;padding:7px;text-align:left;vertical-align:top}small{color:#555}
code{background:#eef;padding:1px 5px;border-radius:4px}.pesan{padding:10px 14px;border-radius:8px;background:#E3F6EE;color:#0B7A52;margin:10px 0}
.salah{background:#FFE4E1;color:#B42318}.bar select,.bar input,.bar button,td button{font:inherit;padding:5px 8px;margin:2px 4px 2px 0}.lama{color:#B42318}.baru{color:#0B7A52}</style>
<h1>Metrik resmi</h1><small>Satu definisi untuk satu angka, dengan pemilik, versi, dan persetujuan perubahan.</small>
{% if pesan %}<div class="pesan {{ 'salah' if galat else '' }}">{{ pesan }}</div>{% endif %}
<h2>Usulan perubahan menunggu</h2>
<table><thead><tr><th>Metrik</th><th>Rumus</th><th>Angka</th><th>Pengusul</th><th></th></tr></thead><tbody>
{% for u in usulan %}<tr><td>{{ u.nama }}<br><small>{{ u.dataset }}</small></td>
<td><code class="lama">{{ u.rumus_lama }}</code><br>→ <code class="baru">{{ u.rumus_baru }}</code></td>
<td>{{ u.sebelum }} → <b>{{ u.sesudah }}</b></td><td>{{ u.oleh }}<br><small>{{ u.waktu }}</small></td>
<td>{% if u.boleh %}<form method="post" action="/metrik/putuskan"><input type="hidden" name="csrf_token" value="{{ csrf }}"><input type="hidden" name="id" value="{{ u.id }}">
<button name="aksi" value="setuju">Setujui</button><button name="aksi" value="tolak">Tolak</button></form>{% else %}<small>menunggu pemilik: {{ u.pemilik }}</small>{% endif %}</td></tr>
{% else %}<tr><td colspan="5"><small>Tidak ada usulan.</small></td></tr>{% endfor %}</tbody></table>
<h2>Metrik resmi</h2>
<table><thead><tr><th>Metrik</th><th>Dataset</th><th>Rumus</th><th>Versi</th><th>Pemilik</th><th>Dipakai</th><th></th></tr></thead><tbody>
{% for m in metrik %}<tr><td>{{ m.nama }}</td><td>{{ m.dataset }}</td><td><code>{{ m.rumus }}</code></td><td>v{{ m.versi }}</td><td>{{ m.pemilik }}</td><td>{{ m.dipakai }} chart</td>
<td>{% if admin %}<form method="post" action="/metrik/cabut"><input type="hidden" name="csrf_token" value="{{ csrf }}"><input type="hidden" name="id" value="{{ m.metrik_id }}"><button>Cabut</button></form>{% endif %}</td></tr>
{% else %}<tr><td colspan="7"><small>Belum ada metrik resmi.</small></td></tr>{% endfor %}</tbody></table>
{% if bisa_kelola %}
<h2>Tandai metrik resmi</h2>
<form method="post" action="/metrik/tandai" class="bar"><input type="hidden" name="csrf_token" value="{{ csrf }}">
<select name="metrik_id" required>{% for k in kandidat %}<option value="{{ k.id }}">{{ k.dataset }} · {{ k.nama }}</option>{% endfor %}</select>
<input name="pemilik" value="{{ saya }}" placeholder="username pemilik" required><button>Jadikan resmi</button></form>
<h2>Usulkan perubahan rumus</h2>
<form method="post" action="/metrik/usul" class="bar"><input type="hidden" name="csrf_token" value="{{ csrf }}">
<select name="metrik_id" required>{% for m in metrik %}<option value="{{ m.metrik_id }}">{{ m.dataset }} · {{ m.nama }}</option>{% endfor %}</select>
<input name="rumus" placeholder="rumus baru, mis. SUM(jumlah)" size="45" required><button>Usulkan</button></form>
{% endif %}
<h2>Dataset resmi</h2>
<table><thead><tr><th>Dataset</th><th>Pemilik</th><th>Ditandai oleh</th><th></th></tr></thead><tbody>
{% for d in dataset %}<tr><td>{{ d.nama }}</td><td>{{ d.pemilik }}</td><td>{{ d.oleh }}</td><td>{% if d.boleh %}<form method="post" action="/metrik/dataset"><input type="hidden" name="csrf_token" value="{{ csrf }}"><input type="hidden" name="id" value="{{ d.id }}"><button name="aksi" value="cabut">Cabut</button></form>{% endif %}</td></tr>
{% else %}<tr><td colspan="4"><small>Belum ada dataset resmi.</small></td></tr>{% endfor %}</tbody></table>
{% if tandai_dataset %}<form method="post" action="/metrik/dataset" class="bar"><input type="hidden" name="csrf_token" value="{{ csrf }}">
<select name="id" required>{% for d in tandai_dataset %}<option value="{{ d.id }}">{{ d.nama }}</option>{% endfor %}</select>
<input name="pemilik" value="{{ saya }}" placeholder="username pemilik" required><button name="aksi" value="tandai">Jadikan resmi</button></form>{% endif %}
</html>"""


@bp.before_request
def _wajib_login():
    from flask_login import current_user
    if not current_user.is_authenticated:
        return (jsonify(error="Silakan login"), 401) if "/api/" in request.path else redirect(f"/login/?next={request.path}")
    return None


def _kembali(pesan: str, galat: bool = False):
    from urllib.parse import quote
    return redirect(f"/metrik/?p={quote(pesan)}{'&g=1' if galat else ''}")


@bp.route("/")
def halaman():
    from flask_login import current_user
    from flask_wtf.csrf import generate_csrf
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import SqlMetric, SqlaTable
    import sps_resmi as R
    admin = sm.is_admin()
    metrik = R.daftar_metrik()
    resmi = {m["metrik_id"]: m for m in metrik}
    nama_metrik = {m.id: m for m in db.session.query(SqlMetric).filter(SqlMetric.id.in_(list(resmi) or [0]))}
    tabel = {t.id: t for t in db.session.query(SqlaTable)}
    usulan = []
    for u in R.daftar_usulan("menunggu"):
        r = resmi.get(u["metrik_id"])
        if r is None:
            continue
        usulan.append({**u, "nama": r["nama"], "dataset": r["dataset"], "pemilik": r["pemilik"],
                       "boleh": R.boleh_putuskan(u, r, current_user, admin)})
    kelola = {tid: t for tid, t in tabel.items() if sm.can_access_datasource(t) and R.boleh_kelola(t, current_user)}
    kandidat = [{"id": m.id, "nama": m.metric_name, "dataset": kelola[m.table_id].table_name}
                for m in db.session.query(SqlMetric).order_by(SqlMetric.table_id, SqlMetric.metric_name)
                if m.table_id in kelola and m.id not in resmi]
    ditandai = R.dataset_resmi()
    dataset = [{"id": i, "nama": tabel[i].table_name if i in tabel else f"#{i}", "pemilik": d["pemilik"], "oleh": d["oleh"],
                "boleh": i in kelola} for i, d in ditandai.items()]
    tandai_dataset = [{"id": i, "nama": t.table_name} for i, t in sorted(kelola.items(), key=lambda x: x[1].table_name) if i not in ditandai]
    return render_template_string(HALAMAN, usulan=usulan, metrik=metrik, kandidat=kandidat, dataset=dataset, tandai_dataset=tandai_dataset,
                                  admin=admin, bisa_kelola=bool(kelola), saya=current_user.username, csrf=generate_csrf(),
                                  pesan=request.args.get("p", ""), galat=bool(request.args.get("g")))


def _metrik(mid: int):
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import SqlMetric
    import sps_resmi as R
    from flask_login import current_user
    m = db.session.get(SqlMetric, mid)
    if m is None or not sm.can_access_datasource(m.table):
        abort(404)
    return m, R.boleh_kelola(m.table, current_user)


@bp.route("/tandai", methods=["POST"])
def tandai():
    from flask_login import current_user
    import sps_resmi as R
    m, boleh = _metrik(int(request.form.get("metrik_id") or 0))
    if not boleh:
        return _kembali("Hanya Admin atau pemilik dataset yang boleh menandai metrik resmi.", True)
    R.tandai_metrik(m, (request.form.get("pemilik") or "").strip(), current_user.username)
    return _kembali(f"Metrik {m.metric_name} kini resmi (v1).")


@bp.route("/usul", methods=["POST"])
def usul():
    from flask_login import current_user
    import sps_resmi as R
    m, _boleh = _metrik(int(request.form.get("metrik_id") or 0))
    if R.resmi_dari(m.id) is None:
        return _kembali("Metrik ini belum resmi.", True)
    rumus = (request.form.get("rumus") or "").strip()
    if not rumus:
        return _kembali("Isi rumus baru.", True)
    nomor = R.usul(m, rumus, current_user.username)
    return _kembali(f"Usulan #{nomor} dibuat; menunggu persetujuan pemilik.")


@bp.route("/putuskan", methods=["POST"])
def putuskan():
    from flask_login import current_user
    from superset import security_manager as sm
    import sps_resmi as R
    nomor = int(request.form.get("id") or 0)
    usulan = next((u for u in R.daftar_usulan("menunggu") if u["id"] == nomor), None)
    resmi = R.resmi_dari(usulan["metrik_id"]) if usulan else None
    if not usulan or not resmi:
        return _kembali("Usulan tidak ditemukan atau sudah diputuskan.", True)
    if not R.boleh_putuskan(usulan, resmi, current_user, sm.is_admin()):
        return _kembali("Hanya pemilik metrik (atau Admin lain, bukan pengusul) yang boleh memutuskan.", True)
    if request.form.get("aksi") == "setuju":
        hasil = R.setujui(nomor, current_user.username)
        return _kembali(f"Disetujui: metrik kini v{hasil['versi']}.")
    R.tolak(nomor, current_user.username)
    return _kembali("Usulan ditolak.")


@bp.route("/cabut", methods=["POST"])
def cabut():
    from flask_login import current_user
    from superset import security_manager as sm
    import sps_resmi as R
    if not sm.is_admin():
        abort(403)
    R.cabut_metrik(int(request.form.get("id") or 0), current_user.username)
    return _kembali("Tanda metrik resmi dicabut.")


@bp.route("/dataset", methods=["POST"])
def dataset():
    from flask_login import current_user
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import SqlaTable
    import sps_resmi as R
    t = db.session.get(SqlaTable, int(request.form.get("id") or 0))
    if t is None or not sm.can_access_datasource(t) or not R.boleh_kelola(t, current_user):
        return _kembali("Hanya Admin atau pemilik dataset yang boleh mengubah tanda resmi.", True)
    if request.form.get("aksi") == "cabut":
        R.cabut_dataset(t.id, current_user.username)
        return _kembali(f"Tanda resmi {t.table_name} dicabut.")
    R.tandai_dataset(t.id, (request.form.get("pemilik") or current_user.username).strip(), current_user.username)
    return _kembali(f"Dataset {t.table_name} kini resmi.")


@bp.route("/api/ringkas")
def api_ringkas():
    import sps_resmi as R
    return jsonify(metrik=R.daftar_metrik(), usulan=R.daftar_usulan("menunggu"), dataset=sorted(R.dataset_resmi()))
