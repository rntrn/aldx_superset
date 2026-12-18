"""Daftar periksa "Siapkan ALDx" di Beranda (khusus Admin): langkah sesudah instalasi.

GET /app/api/persiapan -> {langkah: [{id, selesai, ...}], selesai, total}
Setiap pemeriksaan berdiri sendiri: bila satu gagal dibaca, langkah itu dianggap belum selesai.
"""

from __future__ import annotations

import logging
import time

from flask import jsonify, request

log = logging.getLogger(__name__)


def _aman(fungsi) -> bool:
    try:
        return bool(fungsi())
    except Exception:  # noqa: BLE001
        log.debug("ALDx persiapan: pemeriksaan gagal", exc_info=True)
        return False


def _ada_ai() -> bool:
    from sps_ai import pengaturan
    return bool(pengaturan.muat().model)


def _ada_data() -> bool:
    """Ada dataset selain data latihan bawaan."""
    from superset import db
    from superset.connectors.sqla.models import SqlaTable
    return db.session.query(SqlaTable.id).filter(~SqlaTable.table_name.like("latihan%")).limit(1).count() > 0


def _ada_pengguna() -> bool:
    from superset import db, security_manager as sm
    return db.session.query(sm.user_model).count() > 1


def _ada_identitas() -> bool:
    from sps_identitas import penyimpanan
    return penyimpanan.ada_isian()


def _ada_cadangan() -> bool:
    from sps_server import monitor
    c = monitor.cadangan().get("cadangan") or {}
    return bool(c.get("waktu")) and c.get("umur_jam", 999) < 72


_tembolok: dict = {"waktu": 0.0, "data": None}
SIMPAN_DETIK = 300                # hasil pemeriksaan dipakai ulang 5 menit (per proses)


def api_persiapan():
    from flask_login import current_user
    from superset import security_manager as sm
    if not current_user.is_authenticated:
        return jsonify(error="Belum login"), 401
    if not sm.is_admin():
        return jsonify(langkah=[], selesai=0, total=0)
    if _tembolok["data"] and time.monotonic() - _tembolok["waktu"] < SIMPAN_DETIK and not request.args.get("segar"):
        return _jawab(_tembolok["data"])
    langkah = [
        {"id": "ai", "selesai": _aman(_ada_ai)},
        {"id": "data", "selesai": _aman(_ada_data)},
        {"id": "pengguna", "selesai": _aman(_ada_pengguna)},
        {"id": "identitas", "selesai": _aman(_ada_identitas)},
        {"id": "cadangan", "selesai": _aman(_ada_cadangan)},
    ]
    data = {"langkah": langkah, "selesai": sum(x["selesai"] for x in langkah), "total": len(langkah)}
    _tembolok.update(waktu=time.monotonic(), data=data)
    return _jawab(data)


def _jawab(data: dict):
    resp = jsonify(data)
    resp.headers["Cache-Control"] = "private, max-age=60"
    return resp
