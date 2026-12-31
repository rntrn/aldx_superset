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
<h2>Set (daftar nilai untuk dipakai ulang)</h2>
<table><thead><tr><th>Nama</th><th>Kolom</th><th>Isi</th><th>Pemilik</th><th></th></tr></thead><tbody>
{% for s in sets %}<tr><td><code>{{ s.nama }}</code></td><td>{{ s.kolom }}</td><td>{{ s.jumlah }} nilai</td><td>{{ s.pemilik }}</td>
<td>{% if admin or s.pemilik == saya %}<form method="post" action="/metrik/set/hapus"><input type="hidden" name="csrf_token" value="{{ csrf }}"><input type="hidden" name="nama" value="{{ s.nama }}"><button>Hapus</button></form>{% endif %}</td></tr>
{% else %}<tr><td colspan="5"><small>Belum ada set.</small></td></tr>{% endfor %}</tbody></table>
<form method="post" action="/metrik/set" class="bar"><input type="hidden" name="csrf_token" value="{{ csrf }}">
<input name="nama" placeholder="nama_set" required pattern="[A-Za-z][A-Za-z0-9_]{1,39}"><input name="kolom" placeholder="kolom, mis. kd_cabang">
<input name="nilai" placeholder="nilai dipisah koma: C01, C02" size="40" required><button>Simpan set</button></form>
<small>Pakai di filter Studio: nilai <code>{"set": "nama_set"}</code> (operator IN).</small>
<h2>Parameter dashboard</h2>
<form class="bar" id="fParam"><select id="pDash" aria-label="Dashboard">{% for d in dashboard_milik %}<option value="{{ d.id }}">{{ d.judul }}</option>{% endfor %}</select>
<input id="pNama" placeholder="nama_param" pattern="[A-Za-z][A-Za-z0-9_]{1,39}" required><input id="pLabel" placeholder="label, mis. Target (%)" required>
<input id="pMin" type="number" step="any" placeholder="min" size="5" required><input id="pMaks" type="number" step="any" placeholder="maks" size="5" required>
<input id="pLangkah" type="number" step="any" placeholder="langkah" value="1" size="5"><input id="pNilai" type="number" step="any" placeholder="nilai awal" size="5" required>
<button>Simpan parameter</button> <button type="button" id="pPasang">Pasang panel di dashboard</button> <button type="button" id="pCabut">Cabut panel</button></form>
<div id="hParam" role="status"></div>
<small>Panel = kotak di atas dashboard dengan tautan ke penggeser. Dataset membaca nilai lewat <code>url_param</code>.</small>
<h2>Jejak kolom</h2>
<form class="bar" id="fJejak"><select id="jejakDs">{% for d in semua_dataset %}<option value="{{ d.id }}">{{ d.nama }}</option>{% endfor %}</select><button>Lihat</button></form>
<div id="hJejak"></div>
{% if admin %}<h2>Keluar-masuk data (30 hari terakhir)</h2>
<table><thead><tr><th>Waktu</th><th>Siapa</th><th>Alamat</th><th>Jenis</th><th>Aksi</th><th>Objek</th></tr></thead><tbody>
{% for k in keluar_masuk %}<tr><td>{{ k.waktu }}</td><td>{{ k.oleh }}</td><td>{{ k.alamat }}</td><td>{{ k.kelompok }}</td><td>{{ k.aksi }}</td><td>{{ k.objek }}</td></tr>
{% else %}<tr><td colspan="6"><small>Tidak ada catatan.</small></td></tr>{% endfor %}</tbody></table>{% endif %}
<script nonce="{{ csp_nonce() }}">
(() => { const $ = i => document.getElementById(i), csrf = "{{ csrf }}";
  const tulis = (t, g) => { $("hParam").textContent = t; $("hParam").style.color = g ? "#9b1c1c" : "#14532d"; };
  const kirim = async (url, metode, isi) => { const r = await fetch(url, {method: metode, headers: {"Content-Type": "application/json", "X-CSRFToken": csrf}, body: JSON.stringify(isi || {})});
    const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || ("Galat " + r.status)); return j; };
  const dash = () => $("pDash").value;
  $("fParam").onsubmit = async e => { e.preventDefault(); try {
    await kirim("/metrik/api/parameter/" + dash(), "POST", {nama: $("pNama").value, label: $("pLabel").value, minimum: $("pMin").value, maksimum: $("pMaks").value, langkah: $("pLangkah").value || 1, nilai: $("pNilai").value});
    tulis("Parameter tersimpan. Pasang panel agar tampil di dashboard."); } catch (x) { tulis(x.message, true); } };
  $("pPasang").onclick = async () => { try { await kirim("/metrik/api/panel-parameter/" + dash(), "POST"); tulis("Panel terpasang di bagian atas dashboard."); } catch (x) { tulis(x.message, true); } };
  $("pCabut").onclick = async () => { try { await kirim("/metrik/api/panel-parameter/" + dash(), "DELETE"); tulis("Panel dicabut."); } catch (x) { tulis(x.message, true); } };
})();
document.getElementById("fJejak").onsubmit = async e => { e.preventDefault();
  const r = await fetch("/metrik/api/jejak-kolom/" + document.getElementById("jejakDs").value); const d = await r.json(); const h = document.getElementById("hJejak");
  h.textContent = ""; const tb = document.createElement("table");
  tb.innerHTML = "<thead><tr><th>Kolom</th><th>Chart</th><th>Dashboard</th><th>Aturan baris</th><th>Samaran</th></tr></thead>";
  const body = document.createElement("tbody");
  (d.kolom || []).forEach(k => { const tr = body.insertRow(); [k.kolom, k.chart.join(", "), k.dashboard.join(", "), k.aturan_baris ? "ya" : "", k.samaran].forEach(v => { tr.insertCell().textContent = v; }); });
  tb.appendChild(body); h.appendChild(tb); };
</script>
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
    from sps_resmi import perkakas as P
    sets = P.daftar_set()
    semua_dataset = [{"id": i, "nama": x.table_name} for i, x in sorted(tabel.items(), key=lambda a: a[1].table_name) if sm.can_access_datasource(x)]
    keluar_masuk = P.keluar_masuk(30, 50) if admin else []
    from sps_studio import dasbor as _dasbor
    try:
        dashboard_milik = _dasbor.daftar()
    except Exception:  # noqa: BLE001 - daftar dashboard tidak boleh menjatuhkan halaman
        dashboard_milik = []
    return render_template_string(HALAMAN, dashboard_milik=dashboard_milik, sets=sets, semua_dataset=semua_dataset, keluar_masuk=keluar_masuk, usulan=usulan, metrik=metrik, kandidat=kandidat, dataset=dataset, tandai_dataset=tandai_dataset,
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


@bp.route("/set", methods=["POST"])
def set_simpan():
    from flask_login import current_user
    from sps_ai import alat
    from sps_resmi import perkakas as P
    nilai = [v for v in (request.form.get("nilai") or "").replace("\n", ",").split(",")]
    try:
        P.simpan_set((request.form.get("nama") or "").strip(), (request.form.get("kolom") or "").strip(), nilai, current_user.username)
    except alat.InputSalah as exc:
        return _kembali(str(exc), True)
    return _kembali("Set tersimpan.")


@bp.route("/set/hapus", methods=["POST"])
def set_hapus():
    from flask_login import current_user
    from superset import security_manager as sm
    from sps_resmi import perkakas as P
    P.hapus_set((request.form.get("nama") or ""), current_user.username, sm.is_admin())
    return _kembali("Set dihapus.")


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


PANEL_PARAMETER = """<!doctype html><html lang="id"><meta charset="utf-8"><title>Parameter dashboard</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style nonce="{{ csp_nonce() }}">body{font:14px system-ui;margin:24px;max-width:640px}label{display:block;margin:14px 0 4px;font-weight:600}input[type=range]{width:100%}
output{font-variant-numeric:tabular-nums}button{font:inherit;padding:8px 16px;margin-top:18px}small{color:#555}</style>
<h1 style="font-size:20px">{{ judul }}</h1><small>Geser, lalu buka dashboard dengan nilai itu. Nilai dibaca dataset lewat <code>url_param</code>.</small>
{% for p in parameter %}<label for="p_{{ p.nama }}">{{ p.label }} <output id="o_{{ p.nama }}">{{ "%g" % p.nilai }}</output></label>
<input type="range" id="p_{{ p.nama }}" data-nama="{{ p.nama }}" min="{{ p.minimum }}" max="{{ p.maksimum }}" step="{{ p.langkah }}" value="{{ p.nilai }}">
{% else %}<p>Dashboard ini belum punya parameter.</p>{% endfor %}
<button id="buka" type="button">Buka dashboard</button>
<script nonce="{{ csp_nonce() }}">
const q = {}; document.querySelectorAll("input[data-nama]").forEach(i => { q[i.dataset.nama] = i.value;
  i.oninput = () => { q[i.dataset.nama] = i.value; document.getElementById("o_" + i.dataset.nama).textContent = +i.value; }; });
document.getElementById("buka").onclick = async () => {
  const r = await fetch("/metrik/api/parameter/{{ dashboard_id }}?" + new URLSearchParams(q)); const d = await r.json(); if (d.alamat) location.href = d.alamat; };
</script></html>"""


@bp.route("/parameter/<int:dashboard_id>")
def halaman_parameter(dashboard_id: int):
    from superset import db
    from superset.models.dashboard import Dashboard
    from sps_resmi import perkakas as P
    dash = db.session.get(Dashboard, dashboard_id)
    if dash is None:
        abort(404)
    return render_template_string(PANEL_PARAMETER, judul=dash.dashboard_title, parameter=P.daftar_parameter(dashboard_id), dashboard_id=dashboard_id)


def _json_masuk() -> dict:
    return request.get_json(silent=True) or {}


@bp.route("/api/set", methods=["GET", "POST", "DELETE"])
def api_set():
    from flask_login import current_user
    from superset import security_manager as sm
    from sps_resmi import perkakas as P
    if request.method == "GET":
        nama = request.args.get("nama")
        return jsonify(set=P.ambil_set(nama)) if nama else jsonify(set=P.daftar_set())
    d = _json_masuk()
    if request.method == "DELETE":
        P.hapus_set(str(d.get("nama") or request.args.get("nama") or ""), current_user.username, sm.is_admin())
        return jsonify(ok=True)
    P.simpan_set(str(d.get("nama") or ""), str(d.get("kolom") or ""), list(d.get("nilai") or []), current_user.username)
    return jsonify(ok=True)


@bp.route("/api/parameter/<int:dashboard_id>", methods=["GET", "POST", "DELETE"])
def api_parameter(dashboard_id: int):
    from flask_login import current_user
    from superset import db, security_manager as sm
    from superset.models.dashboard import Dashboard
    from sps_resmi import perkakas as P
    dash = db.session.get(Dashboard, dashboard_id)
    if dash is None or not sm.can_access_dashboard(dash) if hasattr(sm, "can_access_dashboard") else dash is None:
        abort(404)
    if request.method == "GET":
        return jsonify(parameter=P.daftar_parameter(dashboard_id),
                       alamat=P.alamat_dashboard(dashboard_id, {k: v for k, v in request.args.items() if k != "x"}) if request.args else None)
    if not (sm.is_admin() or current_user in (dash.owners or [])):
        abort(403)
    d = _json_masuk()
    if request.method == "DELETE":
        P.hapus_parameter(dashboard_id, str(d.get("nama") or ""))
        return jsonify(ok=True)
    P.simpan_parameter(dashboard_id, str(d.get("nama") or ""), str(d.get("label") or ""), float(d.get("minimum")), float(d.get("maksimum")),
                       float(d.get("langkah") or 1), float(d.get("nilai")), current_user.username)
    return jsonify(ok=True)


@bp.route("/api/panel-parameter/<int:dashboard_id>", methods=["POST", "DELETE"])
def api_panel_parameter(dashboard_id: int):
    """Pasang/cabut kotak tautan penggeser parameter di dashboard (pemilik atau Admin)."""
    from flask_login import current_user
    from superset import db, security_manager as sm
    from superset.models.dashboard import Dashboard
    from sps_ai import alat
    from sps_resmi import perkakas as P
    dash = db.session.get(Dashboard, dashboard_id)
    if dash is None:
        abort(404)
    if not (sm.is_admin() or current_user in (dash.owners or [])):
        abort(403)
    try:
        return jsonify(P.pasang_panel(dashboard_id) if request.method == "POST" else P.cabut_panel(dashboard_id))
    except alat.InputSalah as exc:
        return jsonify(error=str(exc)), 400


@bp.route("/api/rantai", methods=["GET", "POST"])
def api_rantai():
    from flask_login import current_user
    from superset import security_manager as sm
    from sps_resmi import perkakas as P
    if not sm.is_admin():
        abort(403)
    if request.method == "POST":
        d = _json_masuk()
        return jsonify(id=P.buat_rantai(str(d.get("nama") or ""), [int(i) for i in d.get("langkah") or []], str(d.get("jadwal") or "manual"),
                                        current_user.username))
    with P._mesin().connect() as c:
        return jsonify(rantai=[{k: (str(v) if k == "terakhir" and v else v) for k, v in r.items()} for r in c.execute(P.RANTAI.select()).mappings()])


@bp.route("/api/jejak-kolom/<int:dataset_id>")
def api_jejak_kolom(dataset_id: int):
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import SqlaTable
    from sps_resmi import perkakas as P
    t = db.session.get(SqlaTable, dataset_id)
    if t is None or not sm.can_access_datasource(t):
        abort(404)
    return jsonify(kolom=P.jejak_kolom(dataset_id))


@bp.route("/api/keluar-masuk")
def api_keluar_masuk():
    from superset import security_manager as sm
    from sps_resmi import perkakas as P
    if not sm.is_admin():
        abort(403)
    return jsonify(catatan=P.keluar_masuk(int(request.args.get("hari") or 30), int(request.args.get("batas") or 200)))


@bp.route("/api/ringkas")
def api_ringkas():
    import sps_resmi as R
    return jsonify(metrik=R.daftar_metrik(), usulan=R.daftar_usulan("menunggu"), dataset=sorted(R.dataset_resmi()))
