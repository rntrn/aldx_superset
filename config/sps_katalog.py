"""Katalog data: jelajahi & cari SEMUA dataset yang boleh dilihat pengguna, lintas proyek/alur/dashboard.

Ringan (ala "Catalog" Dataiku, tanpa sistem baru): hanya indeks pencarian atas metadata yang sudah ada
(dataset Superset + lineage alur persiapan data v2 + chart/dashboard), dibaca lewat jalur RLS yang SAMA
dengan Explore/Studio (`security_manager.can_access_datasource`, dipakai juga oleh `sps_ai.alat.daftar_dataset`
dan `sps_jejak`) — dataset yang tidak boleh diakses pengguna TIDAK PERNAH muncul atau dihitung sebagai turunan.

    GET /katalog/                   halaman (wajib login)
    GET /katalog/api/daftar?q=&pemilik=&koneksi=&diubah=     dataset + metadata + pemakaian
    GET /katalog/api/filter         pilihan pemilik & koneksi untuk dropdown filter

Kolom "dipakai di mana": jumlah chart & dashboard (lewat Slice.dashboards, sama seperti sps_jejak) + apakah
dataset ini sendiri DIBUAT dari alur persiapan data v2 (extra.aldx_alur, lihat sps_studio/alur.py) + berapa
dataset lain yang dibuat DARI dataset ini sebagai sumber alur ("turunan"). Klik dataset: bila dibuat dari alur,
membuka Studio Persiapan Data dengan graf itu dimuat (?tab=prep&alur=graf&muat=<id>); kalau tidak, Explore biasa.
"""

from __future__ import annotations

from pathlib import Path

from flask import Blueprint, current_app, jsonify, redirect, render_template_string, request

FOLDER = Path(__file__).resolve().parent
bp = Blueprint("sps_katalog", __name__, url_prefix="/katalog")
MAKS_DAFTAR = 300
HARI_DIUBAH = {"7": 7, "30": 30, "90": 90}


@bp.before_request
def _wajib_login():
    from flask_login import current_user
    if not current_user.is_authenticated:
        return (jsonify(error="Silakan login"), 401) if "/api/" in request.path else redirect(f"/login/?next={request.path}")
    return None


@bp.route("/")
def halaman():
    html = (FOLDER / "sps_katalog.html").read_text(encoding="utf-8")
    return render_template_string(html, app_name=current_app.config.get("APP_NAME", "ALDx"))


def _waktu(v) -> str:
    return v.isoformat(sep=" ", timespec="minutes") if v else ""


def _pemilik(t) -> list[str]:
    return sorted(f"{o.first_name or ''} {o.last_name or ''}".strip() or o.username for o in t.owners)


def _graf_dari(t) -> dict | None:
    """Graf alur v2 yang dicatat di extra dataset saat dibuat lewat Studio (persiapan data), atau None."""
    import json

    from sps_studio import alur
    try:
        graf = (json.loads(t.extra or "{}") or {}).get(alur.KUNCI_EKSTRA)
    except ValueError:
        return None
    return graf if alur.adalah_graf(graf) else None


def _sumber_alur(graf: dict) -> set[int]:
    return {int(n["dataset_id"]) for n in (graf.get("node") or []) if n.get("jenis") == "sumber" and n.get("dataset_id")}


def pilihan_filter() -> dict:
    """Pemilik & koneksi (database) dari dataset yang boleh diakses pengguna, untuk dropdown filter."""
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import SqlaTable

    pemilik, koneksi = set(), {}
    for t in db.session.query(SqlaTable):
        if not sm.can_access_datasource(t):
            continue
        pemilik.update(_pemilik(t))
        koneksi[t.database_id] = t.database.database_name
    return {"pemilik": sorted(pemilik),
            "koneksi": [{"id": i, "nama": n} for i, n in sorted(koneksi.items(), key=lambda x: x[1].lower())]}


def daftar(q: str = "", pemilik: str = "", koneksi: str = "", diubah: str = "") -> list[dict]:
    """Dataset yang boleh diakses pengguna (RLS: lewat jalur sama dengan Explore/Studio), dengan metadata &
    jumlah pemakaian (chart/dashboard/alur turunan). Dataset turunan hanya dihitung bila pengguna juga boleh
    melihatnya (tidak membocorkan keberadaan dataset orang lain yang tersembunyi)."""
    from datetime import datetime, timedelta

    from sqlalchemy import func
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import SqlaTable
    from superset.models.slice import Slice

    kata, pem = (q or "").lower().strip(), (pemilik or "").strip().lower()
    db_id = int(koneksi) if str(koneksi or "").strip().isdigit() else None
    batas_hari = HARI_DIUBAH.get(str(diubah or "").strip())
    sejak = datetime.now() - timedelta(days=batas_hari) if batas_hari else None

    jml_chart: dict[int, int] = {}
    dash_id: dict[int, set[int]] = {}
    for c in db.session.query(Slice).filter(Slice.datasource_type == "table"):
        if c.datasource_id is None:
            continue
        jml_chart[c.datasource_id] = jml_chart.get(c.datasource_id, 0) + 1
        dash_id.setdefault(c.datasource_id, set()).update(d.id for d in c.dashboards)

    semua = list(db.session.query(SqlaTable))
    aksesibel = {t.id: t for t in semua if sm.can_access_datasource(t)}
    asal_graf: dict[int, dict] = {}
    turunan: dict[int, int] = {}
    for t in semua:
        graf = _graf_dari(t)
        if not graf:
            continue
        asal_graf[t.id] = graf
        if t.id not in aksesibel:
            continue                           # dataset turunan tidak boleh diakses -> jangan dihitung sbg turunan siapa pun
        for sid in _sumber_alur(graf):
            turunan[sid] = turunan.get(sid, 0) + 1

    try:
        import sps_resmi
        resmi = set(sps_resmi.dataset_resmi())
    except Exception:  # noqa: BLE001 - tabel penanda belum ada
        resmi = set()
    hasil = []
    for t in aksesibel.values():
        nama_pemilik = _pemilik(t)
        teks = f"{t.table_name} {t.description or ''} {' '.join(nama_pemilik)}".lower()
        if kata and kata not in teks:
            continue
        if pem and pem not in {p.lower() for p in nama_pemilik}:
            continue
        if db_id is not None and t.database_id != db_id:
            continue
        if sejak and (t.changed_on is None or t.changed_on < sejak):
            continue
        hasil.append({
            "id": t.id, "nama": t.table_name, "keterangan": t.description or "",
            "pemilik": nama_pemilik, "koneksi": t.database.database_name, "database_id": t.database_id,
            "diubah": _waktu(t.changed_on), "virtual": bool(t.sql),
            "chart": jml_chart.get(t.id, 0), "dashboard": len(dash_id.get(t.id, ())),
            "dari_alur": t.id in asal_graf, "turunan": turunan.get(t.id, 0), "resmi": t.id in resmi,
            "url": f"/explore/?datasource_type=table&datasource_id={t.id}",
            "url_alur": f"/studio/?tab=prep&alur=graf&muat={t.id}" if t.id in asal_graf else None,
        })
    hasil.sort(key=lambda d: d["nama"])
    return hasil[:MAKS_DAFTAR]


@bp.route("/api/daftar")
def api_daftar():
    return jsonify(dataset=daftar(request.args.get("q", ""), request.args.get("pemilik", ""),
                                   request.args.get("koneksi", ""), request.args.get("diubah", "")))


@bp.route("/api/filter")
def api_filter():
    return jsonify(pilihan_filter())


def daftarkan(app) -> None:
    app.register_blueprint(bp)
