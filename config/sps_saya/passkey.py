"""Login cepat dengan passkey (WebAuthn): Windows Hello, sidik jari, wajah di perangkat, atau kunci keamanan.

Sidik jari/wajah tidak pernah dikirim: perangkat hanya menandatangani tantangan sekali pakai dengan kunci privatnya.
Server menyimpan kunci publik. Hanya akun lokal; dimatikan bila login LDAP aktif. Perlu HTTPS atau localhost
(aturan browser; alamat berupa angka IP tidak bisa dipakai). Mendaftar harus memasukkan password lagi.
"""

from __future__ import annotations

import base64
import hashlib
import ipaddress
import json
import secrets
from datetime import datetime
from urllib.parse import urlsplit

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from flask import Blueprint, current_app, g, jsonify, request, session
from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, Text, select

import sps_audit
import sps_kunci

bp = Blueprint("sps_passkey", __name__, url_prefix="/passkey")
UMUR_TANTANGAN = 180
MAKS_PER_AKUN = 5

_meta = MetaData()
PASSKEY = Table("sps_passkey", _meta,
                Column("id", Integer, primary_key=True, autoincrement=True),
                Column("user_id", Integer, nullable=False, index=True),
                Column("kredensial", String(512), nullable=False, unique=True),
                Column("kunci_publik", Text, nullable=False),
                Column("hitung", Integer, nullable=False, default=0),
                Column("nama", String(80)),
                Column("dibuat", DateTime, nullable=False),
                Column("dipakai", DateTime))


def _isi() -> dict:
    """Badan JSON yang bukan objek diperlakukan kosong (bukan error 500)."""
    d = request.get_json(silent=True)
    return d if isinstance(d, dict) else {}


def _daftar(x) -> list:
    return x if isinstance(x, list) else []


def _db():
    from superset import db
    PASSKEY.create(bind=db.engine, checkfirst=True)
    return db


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _bytes(teks) -> bytes:
    teks = str(teks or "")[:8000]
    return base64.urlsafe_b64decode(teks + "=" * (-len(teks) % 4))


def alamat_sah(host_url: str) -> str | None:
    """rpId untuk alamat ini, atau None bila browser tidak mengizinkan passkey di sana."""
    u = urlsplit(host_url)
    nama = (u.hostname or "").lower()
    try:
        ipaddress.ip_address(nama)
        return None                                   # alamat angka tidak boleh jadi rpId
    except ValueError:
        pass
    lokal = nama == "localhost" or nama.endswith(".localhost")
    return nama if nama and (lokal or u.scheme == "https" or request.headers.get("X-Forwarded-Proto") == "https") else None


def tersedia() -> bool:
    from flask_appbuilder.security.manager import AUTH_DB
    from sps_server import penyimpanan
    return current_app.config.get("AUTH_TYPE") == AUTH_DB and bool(penyimpanan.nilai_semua().get("login.passkey", True))


def periksa_klien(data: bytes, jenis: str, tantangan: str, host_url: str) -> None:
    """clientDataJSON: jenis, tantangan sekali pakai, dan asal (origin) harus cocok."""
    d = json.loads(data)
    asal, ini = urlsplit(str(d.get("origin"))), urlsplit(host_url)
    if d.get("type") != jenis or not secrets.compare_digest(str(d.get("challenge")), tantangan):
        raise ValueError("Permintaan tidak cocok. Ulangi.")
    if asal.netloc.lower() != ini.netloc.lower() or (asal.scheme != "https" and not alamat_sah(host_url)):
        raise ValueError("Alamat halaman tidak cocok.")


def periksa_autentikator(data: bytes, rp_id: str) -> int:
    """authenticatorData: milik situs ini, pengguna hadir & terverifikasi. Kembalikan penghitung."""
    if len(data) < 37 or data[:32] != hashlib.sha256(rp_id.encode()).digest():
        raise ValueError("Passkey bukan untuk alamat ini.")
    if data[32] & 0x05 != 0x05:                       # UP + UV
        raise ValueError("Perangkat tidak memverifikasi Anda (PIN/sidik jari/wajah).")
    return int.from_bytes(data[33:37], "big")


def periksa_tanda(kunci_publik: str, tanda: bytes, pesan: bytes) -> None:
    kunci = serialization.load_der_public_key(_bytes(kunci_publik))
    try:
        if isinstance(kunci, ec.EllipticCurvePublicKey):
            kunci.verify(tanda, pesan, ec.ECDSA(hashes.SHA256()))
        elif isinstance(kunci, rsa.RSAPublicKey):
            kunci.verify(tanda, pesan, padding.PKCS1v15(), hashes.SHA256())
        else:
            raise ValueError("Jenis kunci tidak didukung.")
    except InvalidSignature:
        raise ValueError("Tanda tangan passkey tidak sah.") from None


def _tantangan(nama: str) -> str:
    t = _b64(secrets.token_bytes(32))
    session[nama] = [t, datetime.now().timestamp()]
    return t


def _ambil_tantangan(nama: str) -> str:
    t = session.pop(nama, None)                        # sekali pakai
    if not t or datetime.now().timestamp() - t[1] > UMUR_TANTANGAN:
        raise ValueError("Waktu habis. Ulangi.")
    return t[0]


@bp.errorhandler(ValueError)
def _galat(e):
    return jsonify(error=str(e)), 400


@bp.before_request
def _syarat():
    from flask_login import current_user
    if not request.path.startswith("/passkey/masuk/") and not current_user.is_authenticated:
        return jsonify(error="Silakan login"), 401
    if request.method == "POST" and not (tersedia() and alamat_sah(request.host_url)):
        return jsonify(error="Login cepat tidak tersedia di alamat ini atau dimatikan."), 403
    return None


@bp.route("/api/daftar")
def api_daftar():
    baris = _db().session.execute(select(PASSKEY).where(PASSKEY.c.user_id == g.user.id).order_by(PASSKEY.c.id)).mappings()
    return jsonify(tersedia=tersedia(), alamat_cocok=alamat_sah(request.host_url) is not None,
                   daftar=[{"id": r["id"], "nama": r["nama"], "dibuat": r["dibuat"].isoformat(),
                            "dipakai": r["dipakai"].isoformat() if r["dipakai"] else None} for r in baris])


@bp.route("/api/daftar/mulai", methods=["POST"])
def api_daftar_mulai():
    from superset import security_manager as sm
    sandi = str((_isi()).get("sandi") or "")
    if sps_kunci.terkunci_sampai(g.user.username) or not sm.auth_user_db(g.user.username, sandi):
        return jsonify(error="Password salah."), 403
    lama = [r.kredensial for r in _db().session.execute(select(PASSKEY.c.kredensial).where(PASSKEY.c.user_id == g.user.id))]
    if len(lama) >= MAKS_PER_AKUN:
        return jsonify(error=f"Maksimal {MAKS_PER_AKUN} perangkat. Hapus salah satu dulu."), 400
    session["passkey_siap"] = g.user.id
    return jsonify(challenge=_tantangan("passkey_daftar"), rpId=alamat_sah(request.host_url),
                   user={"id": _b64(f"aldx-{g.user.id}".encode()), "name": g.user.username,
                         "displayName": " ".join(x for x in (g.user.first_name, g.user.last_name) if x) or g.user.username},
                   sudah=lama)


@bp.route("/api/daftar/selesai", methods=["POST"])
def api_daftar_selesai():
    d = _isi()
    if session.pop("passkey_siap", None) != g.user.id:
        return jsonify(error="Masukkan password dulu."), 403
    periksa_klien(_bytes(d.get("clientDataJSON")), "webauthn.create", _ambil_tantangan("passkey_daftar"), request.host_url)
    hitung = periksa_autentikator(_bytes(d.get("authenticatorData")), alamat_sah(request.host_url))
    kunci = serialization.load_der_public_key(_bytes(d.get("publicKey")))
    if not isinstance(kunci, (ec.EllipticCurvePublicKey, rsa.RSAPublicKey)):
        raise ValueError("Jenis kunci tidak didukung.")
    kredensial = _b64(_bytes(d.get("id")))
    if not kredensial or len(kredensial) > 512:
        raise ValueError("Passkey tidak sah.")
    db = _db()
    with db.engine.begin() as c:
        c.execute(PASSKEY.delete().where(PASSKEY.c.kredensial == kredensial, PASSKEY.c.user_id == g.user.id))
        c.execute(PASSKEY.insert().values(user_id=g.user.id, kredensial=kredensial, kunci_publik=_b64(_bytes(d.get("publicKey"))),
                                          hitung=hitung, nama=str(d.get("nama") or "Perangkat")[:80], dibuat=datetime.now()))
    sps_audit.catat("keamanan", "Daftarkan login cepat", g.user.username)
    return jsonify(ok=True)


@bp.route("/api/<int:passkey_id>", methods=["DELETE"])
def api_hapus(passkey_id: int):
    db = _db()
    with db.engine.begin() as c:
        c.execute(PASSKEY.delete().where(PASSKEY.c.id == passkey_id, PASSKEY.c.user_id == g.user.id))
    sps_audit.catat("keamanan", "Hapus login cepat", g.user.username)
    return jsonify(ok=True)


@bp.route("/masuk/mulai", methods=["POST"])
def masuk_mulai():
    return jsonify(challenge=_tantangan("passkey_masuk"), rpId=alamat_sah(request.host_url))


@bp.route("/masuk/selesai", methods=["POST"])
def masuk_selesai():
    from flask_login import login_user
    from superset import security_manager as sm
    d = _isi()
    tantangan = _ambil_tantangan("passkey_masuk")
    db = _db()
    r = db.session.execute(select(PASSKEY).where(PASSKEY.c.kredensial == _b64(_bytes(d.get("id"))))).mappings().first()
    if r is None:
        raise ValueError("Passkey ini belum terdaftar.")
    user = sm.get_user_by_id(r["user_id"])
    if user is None or not user.is_active or sps_kunci.terkunci_sampai(user.username):
        raise ValueError("Akun tidak bisa dipakai. Hubungi Admin.")
    klien, auth = _bytes(d.get("clientDataJSON")), _bytes(d.get("authenticatorData"))
    periksa_klien(klien, "webauthn.get", tantangan, request.host_url)
    hitung = periksa_autentikator(auth, alamat_sah(request.host_url))
    periksa_tanda(r["kunci_publik"], _bytes(d.get("signature")), auth + hashlib.sha256(klien).digest())
    if (hitung or r["hitung"]) and hitung <= r["hitung"]:
        raise ValueError("Passkey ditolak (kemungkinan tiruan). Hapus dan daftarkan ulang.")
    with db.engine.begin() as c:
        c.execute(PASSKEY.update().where(PASSKEY.c.id == r["id"]).values(hitung=hitung, dipakai=datetime.now()))
    session.clear()
    login_user(user, remember=False)
    session["sps_2fa_ok"] = user.id          # passkey sudah faktor kuat (tahan phishing)
    sm.update_user_auth_stat(user, True)
    sps_audit.catat("login", "Login berhasil (passkey)", user.username, oleh=user.username)
    return jsonify(ok=True, tujuan=current_app.config["SPS_IDENTITAS"]["halaman_depan"])
