"""Sandi sementara wajib diganti pada login pertama (cetak biru W04, isu S04).

- Akun yang dibuat installer dengan sandi sementara (acak, sekali pakai) dicatat di tabel sps_wajib_ganti bersama
  sidik hash sandinya. Selama hash di akun sama dengan sidik itu, semua halaman diarahkan ke "Ganti sandi saya".
  Begitu pengguna mengganti sandi, hash berubah dan catatan dihapus sendiri.
- Akun lama yang masih memakai sandi bawaan lama (P@ssw0rd) TIDAK dipaksa (bisa memutus alur kerja yang sudah ada);
  `pakai_sandi_bawaan_lama()` dipakai halaman Kesiapan produksi untuk menampilkannya sebagai peringatan.
- Data permintaan (API) dijawab 403 beserta pesan yang jelas, bukan dialihkan.
"""
from __future__ import annotations

import logging
import secrets
from datetime import datetime

from sqlalchemy import Column, DateTime, MetaData, String, Table, delete, insert, select

log = logging.getLogger(__name__)
SANDI_BAWAAN_LAMA = "P@ssw0rd"
ALAMAT_GANTI = "/resetmypassword/form"
BEBAS = ("/resetmypassword/", "/logout", "/static/", "/health", "/login", "/favicon", "/api/v1/security/csrf_token",
         "/sps-aset/", "/desktop/", "/panduan/")
PESAN = "Ganti sandi sementara Anda dulu (menu: Info pengguna > Ganti sandi)."
SANDI_ABJAD = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"   # tanpa huruf yang mudah tertukar

_meta = MetaData()
WAJIB = Table("sps_wajib_ganti", _meta, Column("username", String(128), primary_key=True),
              Column("sidik", String(255), nullable=False), Column("dibuat", DateTime, default=datetime.now))


def sandi_acak(panjang: int = 14) -> str:
    return "".join(secrets.choice(SANDI_ABJAD) for _ in range(panjang))


def _tabel(mesin) -> None:
    _meta.create_all(bind=mesin, checkfirst=True)


def tandai(username: str, hash_sandi: str, mesin=None) -> None:
    from superset import db
    mesin = mesin or db.engine
    _tabel(mesin)
    with mesin.begin() as c:
        c.execute(delete(WAJIB).where(WAJIB.c.username == username))
        c.execute(insert(WAJIB).values(username=username, sidik=hash_sandi, dibuat=datetime.now()))


def harus_ganti(user, mesin=None) -> bool:
    """True bila akun masih memakai sandi sementara dari installer. Membersihkan catatan yang sudah usang."""
    from superset import db
    mesin = mesin or db.engine
    _tabel(mesin)
    with mesin.begin() as c:
        sidik = c.execute(select(WAJIB.c.sidik).where(WAJIB.c.username == user.username)).scalar()
        if sidik is not None:
            if sidik == (user.password or ""):
                return True
            c.execute(delete(WAJIB).where(WAJIB.c.username == user.username))
    return False


def pakai_sandi_bawaan_lama(user) -> bool:
    from werkzeug.security import check_password_hash
    try:
        return bool(user.password) and check_password_hash(user.password, SANDI_BAWAAN_LAMA)
    except Exception:  # noqa: BLE001 - format hash yang tidak dikenal = bukan sandi bawaan
        return False


def daftarkan(app) -> None:
    from flask import jsonify, redirect, request, session
    from flask_login import current_user

    @app.before_request
    def _wajib_ganti_sandi():
        if not current_user or not getattr(current_user, "is_authenticated", False) or session.get("sps_sandi_ok") == current_user.id:
            return None
        if request.path.startswith(BEBAS) or request.method == "OPTIONS":
            return None
        try:
            perlu = harus_ganti(current_user)
        except Exception as exc:  # noqa: BLE001 - kegagalan pemeriksaan tidak boleh mengunci semua orang
            log.warning("ALDx sandi pertama: pemeriksaan gagal (%s)", exc)
            return None
        if not perlu:
            session["sps_sandi_ok"] = current_user.id
            return None
        if request.path.startswith("/api/") or request.is_json or "application/json" in (request.headers.get("Accept") or ""):
            return jsonify(message=PESAN, kode="ganti_sandi"), 403
        return redirect(ALAMAT_GANTI)
