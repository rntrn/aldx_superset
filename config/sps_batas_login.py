"""Batas percobaan login per alamat IP pada jalur yang benar-benar menerima sandi.

Flask-AppBuilder hanya memasang AUTH_RATE_LIMIT pada view login milik Superset (GET saja). Sandi dikirim ke
POST /login/ (view bawaan FAB) dan POST /api/v1/security/login, yang tanpa modul ini tidak dibatasi. Hanya
percobaan GAGAL yang dihitung, supaya banyak orang di balik satu alamat IP tidak saling memblokir.
"""
from __future__ import annotations


def daftarkan(app) -> None:
    if not app.config.get("AUTH_RATE_LIMITED"):
        return
    from flask_login import current_user

    limiter = app.appbuilder.sm.limiter
    batas = app.config["AUTH_RATE_LIMIT"]
    for aturan in list(app.url_map.iter_rules()):
        if aturan.rule == "/login/" and "POST" in aturan.methods:
            nama = aturan.endpoint.rsplit(".", 1)[0]
            limiter.limit(batas, methods=["POST"],
                          deduct_when=lambda _r: not current_user.is_authenticated)(app.blueprints[nama])
        elif aturan.rule == "/api/v1/security/login":
            app.view_functions[aturan.endpoint] = limiter.limit(
                batas, deduct_when=lambda r: r.status_code != 200)(app.view_functions[aturan.endpoint])
