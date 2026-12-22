"""Halaman /ml/ dan API-nya. Data selalu dibaca sebagai pengguna yang login (izin dataset + RLS)."""

from __future__ import annotations

from pathlib import Path

from flask import Blueprint, current_app, g, jsonify, redirect, render_template_string, request, send_from_directory

import sps_audit
from sps_ml import model, pelari

FOLDER = Path(__file__).resolve().parent
bp = Blueprint("sps_ml", __name__, url_prefix="/ml")
MAKS_BARIS = 20_000
MAKS_KODE = 20_000


@bp.before_request
def _wajib_login():
    from flask_login import current_user
    if not current_user.is_authenticated:
        return (jsonify(error="Silakan login"), 401) if "/api/" in request.path else redirect("/login/?next=/ml/")
    return None


@bp.errorhandler(model.Salah)
def _salah(e):
    return jsonify(error=str(e)), 400


def boleh_skrip() -> bool:
    """Menjalankan kode sendiri: fitur harus dinyalakan Superadmin, dan peran pengguna termasuk yang diizinkan."""
    from sps_server import penyimpanan
    atur = penyimpanan.nilai_semua()
    peran = set(atur.get("ml.skrip_peran") or ["Admin"])
    return bool(atur.get("ml.skrip_aktif", False)) and bool({r.name for r in g.user.roles} & peran)


def _dataset(dataset_id):
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import SqlaTable
    t = db.session.get(SqlaTable, int(dataset_id)) if str(dataset_id or "").isdigit() else None
    if t is None or not sm.can_access_datasource(t):
        raise model.Salah("Dataset tidak ditemukan atau tidak boleh Anda akses.")
    return t


def baca(t, kolom: list[str]):
    """Baris dataset lewat jalur kueri Superset, sehingga RLS pengguna berlaku."""
    ada = {c.column_name for c in t.columns}
    kolom = [c for c in dict.fromkeys(kolom) if c in ada] or [c.column_name for c in t.columns]
    r = t.query({"columns": kolom, "metrics": [], "row_limit": MAKS_BARIS, "is_timeseries": False, "filter": [],
                 "from_dttm": None, "to_dttm": None, "extras": {}, "orderby": []})
    if r.error_message:
        raise model.Salah("Data tidak bisa dibaca: " + str(r.error_message)[:200])
    return r.df


def _tabel(df, batas=100) -> dict:
    potong = df.head(batas)
    return {"kolom": [str(c) for c in potong.columns],
            "baris": potong.astype(object).where(potong.notna(), None).astype(str).values.tolist(), "total": len(df)}


@bp.route("/")
def halaman():
    from flask_wtf.csrf import generate_csrf
    return render_template_string((FOLDER / "halaman.html").read_text(encoding="utf-8"), csrf=generate_csrf(),
                                  app_name=current_app.config.get("APP_NAME", "ALDx"))


@bp.route("/static/<path:nama>")
def statis(nama):
    return send_from_directory(FOLDER / "static", nama)


@bp.route("/api/awal")
def api_awal():
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import SqlaTable
    dataset = [{"id": t.id, "nama": t.table_name, "kolom": [c.column_name for c in t.columns]}
               for t in db.session.query(SqlaTable).order_by(SqlaTable.table_name).limit(500) if sm.can_access_datasource(t)]
    return jsonify(dataset=dataset, algoritme=model.ALGORITME, skrip={"boleh": boleh_skrip(), **pelari.keadaan()})


@bp.route("/api/latih", methods=["POST"])
def api_latih():
    d = request.get_json(silent=True)
    d = d if isinstance(d, dict) else {}
    t = _dataset(d.get("dataset_id"))
    fitur = d.get("fitur") if isinstance(d.get("fitur"), list) else []
    fitur = [f for f in fitur if isinstance(f, str)][:50]
    target = str(d.get("target") or "")
    if not fitur:
        raise model.Salah("Pilih minimal satu fitur.")
    df = baca(t, fitur + ([target] if target else []))
    r = model.jalankan(df, str(d.get("algoritme") or ""), target, fitur, int(d["k"]) if str(d.get("k", "")).isdigit() else 5)
    hasil = r.pop("hasil")
    ringkasan = r.pop("ringkasan")
    return jsonify(**r, contoh=_tabel(hasil), csv=hasil.to_csv(index=False),
                   ringkasan=None if ringkasan is None else _tabel(ringkasan), baris_dibaca=len(df), batas_baris=MAKS_BARIS)


@bp.route("/api/skrip", methods=["POST"])
def api_skrip():
    if not boleh_skrip():
        return jsonify(error="Menjalankan skrip dimatikan atau peran Anda belum diizinkan (Pusat Kendali)."), 403
    d = request.get_json(silent=True)
    d = d if isinstance(d, dict) else {}
    bahasa = "r" if d.get("bahasa") == "r" else "python"
    kode = str(d.get("kode") or "")
    if not kode.strip() or len(kode) > MAKS_KODE:
        raise model.Salah("Skrip kosong atau terlalu panjang.")
    keadaan = pelari.keadaan()
    if not keadaan["hidup"] or (bahasa == "r" and not keadaan["r"]):
        raise model.Salah("R belum terpasang." if keadaan["hidup"] else "Wadah ml belum menyala (docker compose up -d ml).")
    t = _dataset(d.get("dataset_id"))
    df = baca(t, [])
    sps_audit.catat("data", f"Jalankan skrip {bahasa}", t.table_name, {"baris": len(df), "kode": kode[:2000]})
    return jsonify(**pelari.jalankan(bahasa, kode, df.to_csv(index=False)), baris_dibaca=len(df))
