"""Layanan filter dashboard (dulu "filter global"; tombol filter global di bilah atas sudah dihapus).

Dipakai oleh: telusuri ke dashboard lain, tampilan tersimpan, tombol "Tambah filter" di dashboard, sematan, dan formulir
ruang kerja. Nama modul dan alamat /filter-global/ dipertahankan agar pemanggil lama tidak berubah.

Aman: ini hanya mengisi nilai filter. Hak akses & RLS tetap berlaku; pengguna tidak bisa melihat lebih banyak data.

    GET  /filter-global/api/sasaran    ?asal=id|slug&filter={...} -> dashboard LAIN yang bisa menerima filter itu
    GET|POST /filter-global/api/tampilan       tampilan tersimpan (bookmark) per akun per dashboard
    GET  /filter-global/api/kolom-dashboard    kolom yang bisa dijadikan filter baru
    POST /filter-global/api/tambah             pratinjau tambah filter dashboard (lalu simpan / urungkan / batal)
"""

from __future__ import annotations

import json
import logging

from flask import Blueprint, jsonify, request

log = logging.getLogger(__name__)
bp = Blueprint("sps_filter_global", __name__, url_prefix="/filter-global")
JENIS_DIDUKUNG = {"filter_select", "filter_range", "filter_time"}
WAKTU = "__waktu__"            # kunci khusus: rentang waktu (filter_time), mis. "Last month" atau "2025-01-01 : 2025-12-31"
MAKS_NILAI = 200
MAKS_SASARAN = 30


def _filter_native(dashboard) -> list[dict]:
    try:
        meta = json.loads(dashboard.json_metadata or "{}")
    except ValueError:
        return []
    return [f for f in meta.get("native_filter_configuration") or []
            if f.get("type") == "NATIVE_FILTER" and f.get("filterType") in JENIS_DIDUKUNG and f.get("targets")]


def _kolom(f: dict) -> str:
    if f.get("filterType") == "filter_time":
        return WAKTU
    return str((f["targets"][0].get("column") or {}).get("name") or "").lower()


def _angka(v):
    try:
        f = float(str(v).replace(",", "."))
        return int(f) if f.is_integer() else f
    except (TypeError, ValueError):
        return None


def _sesuaikan_tipe(dataset_id, kolom: str, nilai: list) -> list:
    """Nilai diketik sebagai teks; untuk kolom angka (mis. tahun) ubah ke angka agar cocok dengan data."""
    from superset import db
    from superset.connectors.sqla.models import SqlaTable
    from superset.utils.core import GenericDataType
    t = db.session.get(SqlaTable, dataset_id) if dataset_id else None
    c = next((c for c in (t.columns if t else []) if c.column_name == kolom), None)
    if c is None or c.type_generic != GenericDataType.NUMERIC:
        return nilai
    hasil = []
    for v in nilai:
        try:
            f = float(str(v).replace(",", "."))
            hasil.append(int(f) if f.is_integer() else f)
        except ValueError:
            hasil.append(v)
    return hasil


def native_filters(dashboard, pilihan: dict) -> tuple[str | None, list[str], list[str]]:
    """Bangun nilai parameter URL `native_filters` (rison) -> (rison | None, kolom berlaku, kolom tidak berlaku).

    pilihan per kunci:
        kolom pilihan  -> [nilai, ...]                    (filter_select, operator IN)
        kolom angka    -> {"min": a, "max": b}             (filter_range, salah satu boleh kosong)
        "__waktu__"    -> "Last month" | "2025-01-01 : 2025-12-31"   (filter_time)
    """
    import prison
    bersih: dict = {}
    for k, n in (pilihan or {}).items():
        k = str(k).lower()
        if k == WAKTU:
            if isinstance(n, str) and n.strip():
                bersih[k] = n.strip()[:80]
        elif isinstance(n, dict):
            rentang = {b: _angka(n.get(b)) for b in ("min", "max")}
            if any(v is not None for v in rentang.values()):
                bersih[k] = rentang
        else:
            daftar = [v for v in (n if isinstance(n, list) else [n]) if v not in (None, "")][:MAKS_NILAI]
            if daftar:
                bersih[k] = daftar
    hasil, berlaku = {}, set()
    for f in _filter_native(dashboard):
        kolom, jenis = _kolom(f), f.get("filterType")
        if kolom not in bersih:
            continue
        v = bersih[kolom]
        if jenis == "filter_time" and isinstance(v, str):
            hasil[f["id"]] = {"id": f["id"], "extraFormData": {"time_range": v},
                              "filterState": {"value": v}, "ownState": {}}
        elif jenis == "filter_range" and isinstance(v, dict):
            asli = f["targets"][0]["column"]["name"]
            syarat = ([{"col": asli, "op": ">=", "val": v["min"]}] if v["min"] is not None else []) + \
                     ([{"col": asli, "op": "<=", "val": v["max"]}] if v["max"] is not None else [])
            hasil[f["id"]] = {"id": f["id"], "extraFormData": {"filters": syarat},
                              "filterState": {"value": [v["min"], v["max"]]}, "ownState": {}}
        elif jenis == "filter_select" and isinstance(v, list):
            asli = f["targets"][0]["column"]["name"]
            nilai = _sesuaikan_tipe(f["targets"][0].get("datasetId"), asli, v)
            hasil[f["id"]] = {"id": f["id"],
                              "extraFormData": {"filters": [{"col": asli, "op": "IN", "val": nilai}]},
                              "filterState": {"value": nilai, "label": ", ".join(map(str, nilai))}, "ownState": {}}
        else:
            continue
        berlaku.add(kolom)
    tidak = sorted(set(bersih) - berlaku)
    return (prison.dumps(hasil) if hasil else None), sorted(berlaku), tidak


def _dashboard(kunci):
    from superset import db, security_manager as sm
    from superset.models.dashboard import Dashboard
    q = db.session.query(Dashboard)
    d = q.get(int(kunci)) if str(kunci).isdigit() else q.filter_by(slug=str(kunci)).one_or_none()
    if d is None or not (sm.is_admin() or sm.can_access_dashboard(d)):
        return None
    return d


@bp.before_request
def _wajib_login():
    from flask_login import current_user
    if not current_user.is_authenticated:
        return jsonify(error="Silakan login"), 401
    return None


@bp.route("/api/sasaran")
def api_sasaran():
    """Dashboard lain (yang boleh dibuka pengguna) dengan filter di kolom yang sama -> tujuan drill-through."""
    from superset import db, security_manager as sm
    from superset.models.dashboard import Dashboard
    try:
        pilihan = json.loads(request.args.get("filter") or "{}")
    except ValueError:
        return jsonify(error="Filter tidak valid"), 400
    if not isinstance(pilihan, dict) or not pilihan:
        return jsonify(sasaran=[])
    asal = _dashboard(request.args.get("asal", ""))
    hasil = []
    for d in db.session.query(Dashboard).order_by(Dashboard.dashboard_title):
        if (asal is not None and d.id == asal.id) or not (sm.is_admin() or sm.can_access_dashboard(d)):
            continue
        rison, berlaku, _ = native_filters(d, pilihan)
        if rison:
            hasil.append({"id": d.id, "judul": d.dashboard_title, "url": f"/superset/dashboard/{d.slug or d.id}/",
                          "berlaku": berlaku, "native_filters": rison})
    hasil.sort(key=lambda x: -len(x["berlaku"]))
    return jsonify(sasaran=hasil[:MAKS_SASARAN])


def _bersihkan_filter(filter_) -> dict:
    """Filter dari browser -> bentuk aman untuk disimpan: {kolom: [nilai] | {min, max} | "rentang waktu"}."""
    bersih = {}
    for k, nilai in list((filter_ if isinstance(filter_, dict) else {}).items())[:30]:
        if isinstance(nilai, dict):
            bersih[str(k)[:120]] = {b: _angka(nilai.get(b)) for b in ("min", "max")}
        elif isinstance(nilai, str):
            bersih[str(k)[:120]] = nilai[:80]
        else:
            bersih[str(k)[:120]] = [v for v in (nilai if isinstance(nilai, list) else [nilai])][:MAKS_NILAI]
    return bersih


def _engine():
    from sps_server import penyimpanan
    return penyimpanan.engine()


# --- Tampilan tersimpan (bookmark) ------------------------------------------------
# Keadaan filter sebuah dashboard disimpan dengan nama, per akun. Membuka tampilan = membuka dashboard yang sama
# dengan filter itu terpasang (parameter URL native_filters), jadi hak akses & RLS tetap berlaku seperti biasa.
MAKS_TAMPILAN = 20          # per akun per dashboard


def _tabel_tampilan():
    from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, Text
    meta = MetaData()
    return Table("sps_tampilan", meta, Column("id", Integer, primary_key=True, autoincrement=True),
                 Column("pengguna", String(128), index=True), Column("dashboard_id", Integer, index=True),
                 Column("nama", String(80)), Column("isi", Text), Column("dibuat", DateTime)), meta


def daftar_tampilan(dash, pengguna: str) -> list[dict]:
    from sqlalchemy import select
    t, meta = _tabel_tampilan()
    meta.create_all(bind=_engine(), checkfirst=True)
    with _engine().connect() as c:
        rows = c.execute(select(t.c.id, t.c.nama, t.c.isi).where(t.c.pengguna == pengguna, t.c.dashboard_id == dash.id)
                         .order_by(t.c.nama)).fetchall()
    hasil = []
    for r in rows:
        filter_ = json.loads(r.isi or "{}")
        rison, berlaku, _ = native_filters(dash, filter_)
        hasil.append({"id": r.id, "nama": r.nama, "filter": filter_, "berlaku": berlaku, "native_filters": rison})
    return hasil


def simpan_tampilan(dash, pengguna: str, nama: str, filter_) -> None:
    from datetime import datetime

    from sqlalchemy import delete, func, insert, select
    nama, bersih = " ".join(str(nama or "").split())[:80], _bersihkan_filter(filter_)
    if not nama:
        raise ValueError("Beri nama tampilan dulu.")
    if not bersih:
        raise ValueError("Belum ada filter aktif untuk disimpan.")
    t, meta = _tabel_tampilan()
    meta.create_all(bind=_engine(), checkfirst=True)
    milik = (t.c.pengguna == pengguna) & (t.c.dashboard_id == dash.id)
    with _engine().begin() as c:
        c.execute(delete(t).where(milik & (t.c.nama == nama)))               # nama sama = timpa
        if c.execute(select(func.count()).select_from(t).where(milik)).scalar() >= MAKS_TAMPILAN:
            raise ValueError(f"Maksimal {MAKS_TAMPILAN} tampilan per dashboard. Hapus yang tidak dipakai.")
        c.execute(insert(t).values(pengguna=pengguna, dashboard_id=dash.id, nama=nama,
                                   isi=json.dumps(bersih, ensure_ascii=False), dibuat=datetime.now()))


def hapus_tampilan(pengguna: str, tampilan_id: int) -> None:
    from sqlalchemy import delete
    t, meta = _tabel_tampilan()
    meta.create_all(bind=_engine(), checkfirst=True)
    with _engine().begin() as c:                                             # hanya milik sendiri
        c.execute(delete(t).where(t.c.id == int(tampilan_id), t.c.pengguna == pengguna))


@bp.route("/api/tampilan")
def api_tampilan():
    from flask import g
    dash = _dashboard(request.args.get("dashboard", ""))
    if dash is None:
        return jsonify(error="Dashboard tidak ditemukan atau tidak boleh Anda akses"), 404
    return jsonify(tampilan=daftar_tampilan(dash, g.user.username), url=f"/superset/dashboard/{dash.slug or dash.id}/")


@bp.route("/api/tampilan", methods=["POST"])
def api_simpan_tampilan():
    from flask import g
    d = request.get_json(silent=True) or {}
    dash = _dashboard(d.get("dashboard", ""))
    if dash is None:
        return jsonify(error="Dashboard tidak ditemukan atau tidak boleh Anda akses"), 404
    try:
        simpan_tampilan(dash, g.user.username, d.get("nama"), d.get("filter"))
    except ValueError as e:
        return jsonify(error=str(e)), 400
    return jsonify(tampilan=daftar_tampilan(dash, g.user.username))


@bp.route("/api/tampilan/hapus", methods=["POST"])
def api_hapus_tampilan():
    from flask import g
    d = request.get_json(silent=True) or {}
    nomor = str(d.get("id") or "0")
    if not nomor.isdigit():
        return jsonify(error="Tampilan tidak dikenal."), 400
    hapus_tampilan(g.user.username, int(nomor))
    return jsonify(ok=True)


# --- Tambah filter dashboard langsung dari halaman dashboard (tombol "Tambah filter", bingkai.js) ----------
# Memakai ALDx Rencana (sps_ai/rencana.py): pratinjau "berlaku di N dari M chart" -> Simpan -> Urungkan, hanya
# pemilik/Admin. Tidak butuh akses Asisten AI.
def _galat_rencana(fungsi):
    from sps_ai import alat, rencana
    from superset.exceptions import SupersetSecurityException
    try:
        return jsonify(fungsi())
    except rencana.Butuh as e:
        return jsonify(error=str(e), pilihan=e.pilihan), 400
    except (alat.IzinDitolak, SupersetSecurityException) as e:
        return jsonify(error=str(e)), 403
    except (alat.InputSalah, LookupError, ValueError) as e:
        return jsonify(error=str(e)), 400


@bp.route("/api/kolom-dashboard")
def api_kolom_dashboard():
    """Kolom yang bisa jadi filter untuk SATU dashboard, paling cocok dulu: {kolom: [{kolom, label, chart, total, waktu}]}."""
    from sps_ai import rencana
    d = _dashboard(request.args.get("dashboard", ""))
    if d is None:
        return jsonify(error="Dashboard tidak ditemukan."), 404
    semua = rencana.kolom_dashboard(d)
    urut = rencana.saran_kolom(d, n=len(semua))
    ada = {((f.get("targets") or [{}])[0].get("column") or {}).get("name") for f in _filter_native(d)}
    total = len(d.slices)
    return jsonify(dashboard=d.id, total=total, kolom=[
        {"kolom": k, "label": semua[k]["label"] or k, "chart": len(semua[k]["charts"]), "total": total,
         "waktu": semua[k]["dttm"], "sudah": k in ada} for k in urut])


@bp.route("/api/tambah", methods=["POST"])
def api_tambah_filter():
    """{dashboard, kolom, jenis?} -> pratinjau rencana {id, baris, peringatan} (belum disimpan)."""
    from flask import g
    from sps_ai import rencana
    d = request.get_json(silent=True) or {}
    dash = _dashboard(d.get("dashboard", ""))
    if dash is None:
        return jsonify(error="Dashboard tidak ditemukan."), 404
    op = {"op": "tambah_filter", "dashboard": str(dash.id), "kolom": str(d.get("kolom") or "")}
    if d.get("jenis") in ("pilihan", "rentang", "waktu"):
        op["jenis"] = d["jenis"]
    return _galat_rencana(lambda: rencana.susun([op], g.user.username))


@bp.route("/api/rencana/<rid>/<aksi>", methods=["POST"])
def api_rencana_filter(rid: str, aksi: str):
    from flask import g
    from sps_ai import rencana
    fungsi = {"simpan": rencana.simpan, "urungkan": rencana.urungkan, "batal": rencana.batal}.get(aksi)
    if fungsi is None:
        return jsonify(error="Aksi tidak dikenal."), 404
    return _galat_rencana(lambda: fungsi(rid, g.user.username))


def daftarkan(app) -> None:
    app.register_blueprint(bp)
