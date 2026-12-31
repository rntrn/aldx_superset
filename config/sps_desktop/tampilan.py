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


DITOLAK = ("Sambungan belum disetujui, sudah dicabut, atau token habis (30 hari). "
           "Buka menu pengguna › Server ALDx › Periksa persetujuan.")


def _bearer() -> str:
    jenis, _, nilai = request.headers.get("Authorization", "").partition(" ")
    return nilai.strip() if jenis == "Bearer" else ""


@bp.route("/api/daftar", methods=["POST"])
def api_daftar():
    if (request.content_length or 0) > 4096 or len(request.get_data()) > 4096:
        return jsonify(error="Permintaan tidak sah."), 400
    d = request.get_json(silent=True)
    if not isinstance(d, dict):
        return jsonify(error="Permintaan tidak sah."), 400
    try:
        pid, kunci = data.daftar_baru(d, request.remote_addr or "")
    except data.Penuh as exc:
        return jsonify(error=str(exc)), 429
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    sps_audit.catat("desktop", "Minta sambungan ALDs", d.get("username"),
                    {"perangkat": str(d.get("perangkat"))[:128], "aplikasi": str(d.get("aplikasi") or "ALDs")[:20]},
                    oleh=str(d.get("username")))
    return jsonify(id=pid, kunci=kunci), 202


@bp.route("/api/daftar/<pid>")
def api_status(pid: str):
    hasil = data.status(pid[:32], _bearer())
    if hasil is None:
        return jsonify(error="Permintaan tidak dikenal."), 401
    return jsonify(hasil)


@bp.route("/api/daftar/<pid>", methods=["DELETE"])
def api_putus(pid: str):
    """ALDs memutus sambungannya sendiri: token mati dan peran ALDs dilepas, tanpa menunggu Admin."""
    r = data.satu(pid[:32])
    if r is None or data.status(pid[:32], _bearer()) is None:
        return jsonify(error="Permintaan tidak dikenal."), 401
    data.putuskan(r.id, "dicabut", r.username)
    sps_audit.catat("desktop", "Putus sambungan dari ALDs", r.username, {"perangkat": r.perangkat}, oleh=r.username)
    return jsonify(status="dicabut")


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
        return jsonify(error=DITOLAK), 403
    maks = (_maks_mb() or 200) * 1024 * 1024
    if (request.content_length or 0) > maks:
        return jsonify(error="Berkas terlalu besar."), 413
    isi = request.get_data(cache=False)
    if len(isi) > maks:                      # kiriman tanpa Content-Length
        return jsonify(error="Berkas terlalu besar."), 413
    with override_user(user):
        g._login_user = user  # sebagian modul ALDx membaca current_user (flask_login)
        from sps_kiriman import jalur
        sandi = request.headers.get("X-ALDs-Sandi") or None
        aplikasi = "ALDm" if jalur.aplikasi_pengirim() == "ALDm" else "ALDs"
        try:
            isian = {"peta": {}, "mode": "salinan", "data": True}
            if tunda := jalur.gerbang_berkas(user, isi, "unggahan.aldx", sandi, isian, aplikasi, r.perangkat):
                return tunda
            hasil = paket.impor(isi, sandi, {}, "salinan", True)
            jalur.riwayat_berkas(user, isi, hasil, aplikasi, r.perangkat)
            from sps_desktop import terbitan
            if tid := terbitan.id_sah(request.headers.get("X-ALDs-Terbitan")):
                hasil["diperbarui"] = terbitan.ganti(user, tid, hasil)        # W23: terbitan yang sama diganti, bukan digandakan
        except (GalatBerkas, ValueError) as exc:
            return jsonify(error=str(exc)), 400
        sps_audit.catat("desktop", "Unggah dari ALDs", hasil["judul"], {"perangkat": r.perangkat}, oleh=user.username)
    return jsonify(hasil)


@bp.route("/api/versi")
def api_versi():
    """Versi ALDx terpasang dan versi terbaru yang diketahui (untuk pemberitahuan versi baru di ALDs/ALDm)."""
    if _penyambung() is None:
        return jsonify(error=DITOLAK), 403
    from sps_versi_aplikasi import VERSI, terbaru
    try:
        t = terbaru()
    except Exception:  # noqa: BLE001 - tanpa internet tidak boleh menggagalkan
        t = {}
    return jsonify(versi=VERSI, terbaru=t.get("versi") if isinstance(t, dict) else None,
                   ada_pembaruan=bool(isinstance(t, dict) and t.get("versi") and t.get("versi") != VERSI))


@bp.route("/api/metrik")
def api_metrik():
    """Metrik resmi yang bisa dipakai ALDs: hanya dari dataset yang boleh dibaca akun yang dipautkan."""
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import SqlaTable
    from superset.utils.core import override_user
    s = _penyambung()
    if s is None:
        return jsonify(error=DITOLAK), 403
    _r, user = s
    import sps_resmi
    with override_user(user):
        g._login_user = user
        hasil = []
        for m in sps_resmi.daftar_metrik():
            t = db.session.get(SqlaTable, m["dataset_id"])
            if t is not None and sm.can_access_datasource(t):
                hasil.append({"id": m["metrik_id"], "nama": m["nama"], "dataset_id": m["dataset_id"], "dataset": m["dataset"],
                              "rumus": m["rumus"], "versi": m["versi"], "pemilik": m["pemilik"]})
        resmi = [i for i in sps_resmi.dataset_resmi()]
    return jsonify(metrik=hasil, dataset_resmi=resmi)


# --- Ambil data ke ALDs -------------------------------------------------------
MAKS_DAFTAR = 500


def _penyambung():
    """(baris perangkat, akun ALDx) untuk token yang sah, atau None."""
    from superset import security_manager as sm
    r = data.pemilik_token(_bearer()) if _bearer() else None
    user = sm.get_user_by_id(r.user_id) if r else None
    return (r, user) if user is not None and user.is_active else None


@bp.route("/api/data")
def api_data():
    """Dataset yang boleh dibaca akun yang dipautkan (nama saja; baris disaring saat diambil)."""
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import SqlaTable
    from superset.utils.core import override_user

    s = _penyambung()
    if s is None:
        return jsonify(error=DITOLAK), 403
    with override_user(s[1]):
        g._login_user = s[1]
        boleh = [{"id": t.id, "nama": t.table_name, "sumber": t.database.database_name}
                 for t in db.session.query(SqlaTable).order_by(SqlaTable.table_name)
                 # ramalan__* = tabel bantu chart analitik, bukan data untuk dianalisis
                 if not t.table_name.startswith("ramalan__") and sm.can_access_datasource(t)]
    from sps_kiriman import jalur
    return jsonify(data=boleh[:MAKS_DAFTAR], terpotong=len(boleh) > MAKS_DAFTAR, rahasia=jalur.mode_rahasia())


@bp.route("/api/terima")
def api_terima():
    """Kiriman dari atas untuk akun yang dipautkan."""
    from sps_kiriman import data as kiriman, jalur

    s = _penyambung()
    if s is None:
        return jsonify(error=DITOLAK), 403
    baris = [{"id": k["id"], "jenis": k["jenis"], "objek_id": k["objek_id"], "judul": k["judul"],
              "pesan": k["pesan"], "pengirim": k["pengirim"], "dibuat": k["dibuat"].isoformat(timespec="seconds"),
              "dibuka": bool(k["dibuka"]), "alamat": k["alamat"]} for k in kiriman.daftar_diterima(s[1].username)]
    return jsonify(kiriman=baris, rahasia=jalur.mode_rahasia())


@bp.route("/api/terima/<int:kiriman_id>", methods=["POST"])
def api_dibuka(kiriman_id: int):
    """Aplikasi melapor kirimannya dibuka (atau disimpan: {"unduh": true}) supaya pengirim bisa melacak."""
    from sps_kiriman import data as kiriman

    s = _penyambung()
    if s is None:
        return jsonify(error=DITOLAK), 403
    k = next((k for k in kiriman.daftar_diterima(s[1].username) if k["id"] == kiriman_id), None)
    if k is None:
        return jsonify(error="Kiriman tidak ditemukan."), 404
    unduh = bool((request.get_json(silent=True) or {}).get("unduh"))
    kiriman.tandai(s[1].username, [(k["jenis"], k["objek_id"])], unduh)
    return jsonify(status="dicatat")


@bp.route("/api/kiriman")
def api_kiriman():
    """Status unggahan akun yang dipautkan: menunggu, disetujui, ditolak (dengan alasan)."""
    from sps_kiriman import data as kiriman

    s = _penyambung()
    if s is None:
        return jsonify(error=DITOLAK), 403
    return jsonify(unggahan=[{k: (str(v) if v is not None else "") for k, v in r.items()
                              if k in ("id", "dibuat", "nama", "aplikasi", "status", "alasan", "diputus", "versi")}
                             for r in kiriman.daftar_unggahan(s[1].id, 50)])


@bp.route("/api/data/<int:dataset_id>")
def api_ambil(dataset_id: int):
    """Isi dataset (Parquet) sebagai akun yang dipautkan. Menyalin ke laptop = mengunduh data: perlu izin."""
    from flask import Response
    from superset import db
    from superset.connectors.sqla.models import SqlaTable
    from superset.utils.core import override_user

    from sps_berkas import paket
    from sps_izin import data as izin

    s = _penyambung()
    if s is None:
        return jsonify(error=DITOLAK), 403
    r, user = s
    with override_user(user):
        g._login_user = user
        if pesan := izin.tolak("data"):
            return jsonify(error=pesan), 403
        t = db.session.get(SqlaTable, dataset_id)
        if t is None:
            return jsonify(error="Data tidak ditemukan."), 404
        maks = int(paket._atur().get("berkas.baris_snapshot") or 0)
        try:                                                    # X5: pengambilan bertahap ?awal=&jumlah= (bila jumlah diisi)
            awal = max(int(request.args.get("awal") or 0), 0)
            jumlah = max(int(request.args.get("jumlah") or 0), 0)
        except ValueError:
            return jsonify(error="awal dan jumlah harus angka."), 400
        if jumlah:
            jumlah = min(jumlah, maks) if maks else jumlah
        try:
            isi, info = paket._salin_data({"uuid": str(t.uuid)}, maks, awal, jumlah)
        except (ValueError, TypeError, OverflowError) as exc:          # kolom bertipe campuran dsb.
            log.warning("ALDs ambil dataset %s: %s", dataset_id, exc)
            return jsonify(error="Data ini tidak bisa disalin (tipe kolom tidak didukung)."), 400
        if isi is None:
            return jsonify(error=f"Data tidak bisa diambil: {info['lewati']}."), 403
        from sps_kiriman import data as kiriman
        kiriman.tandai(user.username, [("dataset", dataset_id)], True)
        sps_audit.catat("desktop", "Ambil data ke ALDs", t.table_name,
                        {"perangkat": r.perangkat, "baris": info["baris"]}, oleh=user.username)
    kepala = {"X-ALDs-Baris": str(info["baris"]), "X-ALDs-Terpotong": "1" if info["terpotong"] else "0",
              "X-ALDs-Total-Baris": str(info["total"]) if info.get("total") is not None else "",   # X2
              "X-ALDs-Diperbarui": _diperbarui(t),                                                  # X3
              "X-ALDs-Awal": str(awal), "X-ALDs-Ada-Lagi": "1" if info["terpotong"] else "0",       # X5
              "Cache-Control": "no-store"}
    return Response(isi, mimetype="application/octet-stream", headers=kepala)


def _diperbarui(t) -> str:
    """Waktu data dataset terakhir diperbarui (ISO) bila diketahui (hasil ekstrak); kosong = membaca sumber langsung."""
    try:
        from sps_engine import ekstrak
        for e in ekstrak.daftar():
            if e.get("dataset_id") == t.id and e.get("selesai"):
                return str(e["selesai"])
    except Exception:  # noqa: BLE001
        pass
    return ""


# --- Halaman Admin -----------------------------------------------------------
HALAMAN = """<!doctype html><html lang="id"><meta charset="utf-8"><title>Sambungan ALDs</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style nonce="{{ csp_nonce() }}">body{font:14px system-ui;margin:24px}table{border-collapse:collapse;width:100%}
td,th{border-bottom:1px solid #ddd;padding:8px;text-align:left;vertical-align:top}form{display:inline}
small{display:block;color:#555}.awas{color:#9a3412}.gulir{overflow-x:auto}</style>
<h2>Sambungan ALDs</h2>
<details><summary><b>Sertifikat HTTPS: agar komputer dan HP memercayai server ini</b></summary>
<p>ALDs dan ALDm menyambung lewat <code>https://</code>. Bila server memakai sertifikat buatan sendiri, tiap perangkat
harus memercayainya sekali.</p><ul>
<li><b>Komputer Windows:</b> salin berkas <code>server\\tls\\aldx.crt</code> dari folder ALDx di server, atau jalankan
di komputer yang memuat folder ALDx:<br><code>scripts\\percayai-sertifikat.ps1 -Alamat https://{{ alamat }}</code></li>
<li><b>HP Android:</b> kirim <code>aldx.crt</code> ke HP, lalu pasang sebagai <i>sertifikat CA</i> di Pengaturan.</li>
<li><b>Server belum HTTPS:</b> isi <code>SPS_HTTPS=1</code> dan <code>SPS_HTTPS_NAMA</code> di <code>.env</code>, lalu
jalankan <code>scripts\\terapkan-server.ps1</code>.</li></ul></details>
<p>Halaman ini berlaku untuk ALDs dan ALDm. Setujui hanya permintaan yang Anda kenal. Menyetujui berarti akun itu boleh mengunggah data, chart, dan dashboard dari ALDs (peran <b>ALDs</b>). Data unggahan hanya terlihat pengunggah dan Admin.</p>
<div class="gulir"><table><tr><th>Diminta</th><th>Pengguna ALDs (isian sendiri)</th><th>Komputer</th><th>Status</th><th>Akun ALDx yang mirip</th><th>Tindakan</th></tr>
{% for r in baris %}<tr><td>{{ r.dibuat.strftime("%d-%m-%Y %H:%M") }}<br>{{ r.alamat }}</td>
<td><b>{{ r.username }}</b><br>{{ r.nama }} {{ r.surel }}</td><td>{{ r.perangkat }}</td>
<td>{{ r.status }}{% if r.user_id %} → {{ nama_user.get(r.user_id, "?") }}{% endif %}</td>
<td>{% if r.status != "disetujui" %}{% for skor, u, alasan in saran[r.id] %}<div><b>{{ u.username }}</b> ({{ peran[u.id] }})
<small>{{ alasan }}{% if tersambung.get(u.id) %}; sudah punya {{ tersambung[u.id] }} komputer tersambung{% endif %}</small></div>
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
        HALAMAN, alamat=request.host, baris=baris, pengguna=pengguna, csrf=generate_csrf(), nama_user={u.id: u.username for u in pengguna},
        saran=saran, tersambung=tersambung, pilih={pid: _pilihan(s) for pid, s in saran.items()},
        peran={u.id: ", ".join(p.name for p in u.roles) for u in pengguna})


def _pilihan(saran: list) -> int | None:
    """Akun yang terpilih lebih dulu: hanya bila jelas satu yang cocok, dan tidak pernah akun Admin
    (isian pemohon tidak diverifikasi; siapa pun bisa mengaku bernama "admin")."""
    if not saran or saran[0][0] < 80 or (len(saran) > 1 and saran[1][0] == saran[0][0]):
        return None
    akun = saran[0][1]
    return None if any(p.name == "Admin" for p in akun.roles) else akun.id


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
