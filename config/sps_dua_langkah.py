"""Verifikasi dua langkah (TOTP, RFC 6238) untuk Admin yang masuk dengan sandi (cetak biru W16, K06).

Cara kerja
    - Pusat Kendali › Pengaturan › Keamanan › "Verifikasi dua langkah untuk Admin" (bawaan MATI, agar tidak ada
      yang terkunci tanpa sengaja). Bila menyala, Admin/Superadmin yang masuk dengan SANDI harus memasukkan kode 6 angka
      dari aplikasi autentikator (Google/Microsoft Authenticator, Aegis, dll.) sekali per sesi.
    - Admin yang belum mendaftar diarahkan ke pendaftaran dulu; 8 kode cadangan sekali pakai ditampilkan satu kali.
    - Masuk lewat SSO atau passkey tidak diminta lagi (keduanya sudah faktor kuat; sps_sso & passkey menandai sesi).
    - Tanpa pustaka tambahan: TOTP dihitung di sini. Rahasia disimpan terenkripsi di tabel sps_dua_langkah.
    - Salah 5 kali berturut-turut = sesi dikeluarkan. Setiap pendaftaran, kegagalan, dan reset tercatat di jejak audit.
Lupa perangkat dan kode cadangan habis:  python /app/pythonpath/sps_dua_langkah.py reset <username>  (di container superset)
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import secrets
import struct
import sys
import time
from datetime import datetime
from urllib.parse import quote

from sqlalchemy import Boolean, Column, DateTime, MetaData, String, Table, Text, delete, insert, select, update

log = logging.getLogger(__name__)
LANGKAH, DIGIT, JENDELA = 30, 6, 1
MAKS_SALAH = 5
KODE_CADANGAN = 8
BEBAS = ("/akses/dua-langkah", "/logout", "/static/", "/health", "/login", "/favicon", "/resetmypassword/")

_meta = MetaData()
TABEL = Table("sps_dua_langkah", _meta, Column("username", String(128), primary_key=True),
              Column("rahasia", Text, nullable=False), Column("aktif", Boolean, default=False),
              Column("cadangan", Text, default="[]"), Column("dibuat", DateTime, default=datetime.now))


# --- TOTP (RFC 6238) ----------------------------------------------------------------------------------
def rahasia_baru() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def totp(rahasia: str, waktu: float | None = None, digit: int = DIGIT) -> str:
    kunci = base64.b32decode(rahasia.upper() + "=" * (-len(rahasia) % 8))
    hitung = int((time.time() if waktu is None else waktu) // LANGKAH)
    h = hmac.new(kunci, struct.pack(">Q", hitung), hashlib.sha1).digest()
    o = h[-1] & 15
    return str((struct.unpack(">I", h[o:o + 4])[0] & 0x7FFFFFFF) % 10 ** digit).zfill(digit)


def cocok(rahasia: str, kode: str, waktu: float | None = None) -> bool:
    kode = "".join(c for c in str(kode) if c.isdigit())
    if len(kode) != DIGIT:
        return False
    sekarang = time.time() if waktu is None else waktu
    return any(hmac.compare_digest(totp(rahasia, sekarang + d * LANGKAH), kode) for d in range(-JENDELA, JENDELA + 1))


def uri(username: str, rahasia: str, penerbit: str = "ALDx") -> str:
    return f"otpauth://totp/{quote(penerbit)}:{quote(username)}?secret={rahasia}&issuer={quote(penerbit)}&digits={DIGIT}&period={LANGKAH}"


# --- Penyimpanan --------------------------------------------------------------------------------------
def _fernet():
    from cryptography.fernet import Fernet
    from flask import current_app
    kunci = hashlib.sha256(b"sps-dua-langkah:" + str(current_app.config["SECRET_KEY"]).encode()).digest()
    return Fernet(base64.urlsafe_b64encode(kunci))


def _mesin():
    from superset import db
    _meta.create_all(bind=db.engine, checkfirst=True)
    return db.engine


def _sidik(kode: str) -> str:
    return hashlib.sha256(("sps-cadangan:" + kode.strip().lower().replace("-", "")).encode()).hexdigest()


def ambil(username: str) -> dict | None:
    with _mesin().connect() as c:
        r = c.execute(select(TABEL).where(TABEL.c.username == username)).mappings().first()
    if r is None:
        return None
    return {"username": r["username"], "aktif": bool(r["aktif"]), "rahasia": _fernet().decrypt(r["rahasia"].encode()).decode(),
            "cadangan": json.loads(r["cadangan"] or "[]")}


def mulai_daftar(username: str) -> str:
    """Rahasia baru (belum aktif) untuk dipindai/disalin ke aplikasi autentikator."""
    rahasia = rahasia_baru()
    with _mesin().begin() as c:
        c.execute(delete(TABEL).where(TABEL.c.username == username))
        c.execute(insert(TABEL).values(username=username, rahasia=_fernet().encrypt(rahasia.encode()).decode(),
                                       aktif=False, cadangan="[]", dibuat=datetime.now()))
    return rahasia


def aktifkan(username: str, kode: str) -> list[str] | None:
    """Kode benar -> aktif, kembalikan kode cadangan (tampil sekali). Salah -> None."""
    d = ambil(username)
    if d is None or not cocok(d["rahasia"], kode):
        return None
    kode_cadangan = [secrets.token_hex(5) for _ in range(KODE_CADANGAN)]
    with _mesin().begin() as c:
        c.execute(update(TABEL).where(TABEL.c.username == username)
                  .values(aktif=True, cadangan=json.dumps([_sidik(k) for k in kode_cadangan])))
    return [f"{k[:5]}-{k[5:]}" for k in kode_cadangan]


def periksa_kode(username: str, kode: str) -> bool:
    """Kode TOTP, atau salah satu kode cadangan (dipakai sekali)."""
    d = ambil(username)
    if d is None or not d["aktif"]:
        return False
    if cocok(d["rahasia"], kode):
        return True
    sidik = _sidik(kode)
    if sidik in d["cadangan"]:
        sisa = [s for s in d["cadangan"] if s != sidik]
        with _mesin().begin() as c:
            c.execute(update(TABEL).where(TABEL.c.username == username).values(cadangan=json.dumps(sisa)))
        return True
    return False


def reset(username: str) -> bool:
    with _mesin().begin() as c:
        return c.execute(delete(TABEL).where(TABEL.c.username == username)).rowcount > 0


# --- Aturan & halaman ---------------------------------------------------------------------------------
def nyala() -> bool:
    try:
        from sps_server import penyimpanan
        return bool(penyimpanan.nilai_semua().get("keamanan.dua_langkah_admin"))
    except Exception:  # noqa: BLE001 - pengaturan tak terbaca: jangan mengunci siapa pun
        return False


def wajib_untuk(user) -> bool:
    return bool(user and any(r.name in ("Admin", "Superadmin") for r in user.roles))


def tandai_lolos(user) -> None:
    from flask import session
    session["sps_2fa_ok"] = user.id


_KEPALA = """<!doctype html><html lang="id"><meta charset="utf-8"><title>Verifikasi dua langkah</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><style nonce="{{ csp_nonce() }}">body{font:15px system-ui;margin:0;
display:grid;place-items:center;min-height:100vh;background:#f4f6f9}main{background:#fff;padding:28px;border-radius:12px;max-width:460px;
box-shadow:0 2px 14px #0002}h1{font-size:20px;margin:0 0 10px}input,button{font:inherit;padding:9px 12px;margin:6px 0;width:100%;box-sizing:border-box}
code{background:#eef;padding:2px 6px;border-radius:4px;word-break:break-all}.salah{color:#b42318}small{color:#555}ul{columns:2;padding-left:18px}</style><main>"""

DAFTAR = _KEPALA + """<h1>Daftarkan verifikasi dua langkah</h1>
<p>Admin wajib memakai kode 6 angka dari aplikasi autentikator (Google Authenticator, Microsoft Authenticator, Aegis, dll.).</p>
<ol><li>Di aplikasi autentikator pilih <b>Tambah akun › Masukkan kunci</b> (atau buka alamat di bawah di ponsel).</li>
<li>Nama akun: <code>{{ username }}</code>, kunci: <code>{{ rahasia }}</code> (berbasis waktu, 6 angka)</li></ol>
<p><small>Alamat otpauth: <code>{{ uri }}</code></small></p>
{% if salah %}<p class="salah">Kode salah. Periksa jam ponsel Anda lalu coba lagi.</p>{% endif %}
<form method="post"><input type="hidden" name="csrf_token" value="{{ csrf }}"><input name="kode" inputmode="numeric" autocomplete="one-time-code"
placeholder="Kode 6 angka" required autofocus><button>Aktifkan</button></form></main></html>"""

CADANGAN = _KEPALA + """<h1>Verifikasi dua langkah aktif</h1><p>Simpan <b>kode cadangan</b> ini di tempat aman. Masing-masing bisa dipakai <b>sekali</b> bila ponsel hilang.
Kode ini <b>tidak akan ditampilkan lagi</b>.</p><ul>{% for k in kode %}<li><code>{{ k }}</code></li>{% endfor %}</ul>
<a href="/">Lanjut ke ALDx</a></main></html>"""

MASUK = _KEPALA + """<h1>Verifikasi dua langkah</h1><p>Masukkan kode 6 angka dari aplikasi autentikator Anda, atau satu kode cadangan.</p>
{% if salah %}<p class="salah">Kode salah ({{ sisa }} kesempatan lagi).</p>{% endif %}
<form method="post"><input type="hidden" name="csrf_token" value="{{ csrf }}"><input name="kode" autocomplete="one-time-code" placeholder="Kode" required autofocus>
<button>Masuk</button></form><p><small>Perangkat hilang dan kode cadangan habis? Minta Superadmin menjalankan reset dua langkah untuk akun Anda.</small></p>
<p><a href="/logout/">Keluar</a></p></main></html>"""


def daftarkan(app) -> None:
    from flask import Blueprint, redirect, render_template_string, request, session, g
    from flask_login import current_user
    from flask_wtf.csrf import generate_csrf

    bp = Blueprint("sps_dua_langkah", __name__, url_prefix="/akses/dua-langkah")

    def _masuk():
        return current_user if getattr(current_user, "is_authenticated", False) else None

    @bp.route("/daftar", methods=["GET", "POST"])
    def daftar():
        u = _masuk()
        if u is None:
            return redirect("/login/?next=/akses/dua-langkah/daftar")
        sudah = ambil(u.username)
        if sudah and sudah["aktif"]:
            return redirect("/akses/dua-langkah/verifikasi")
        salah = False
        if request.method == "POST":
            kode = aktifkan(u.username, request.form.get("kode", ""))
            if kode:
                import sps_audit
                sps_audit.catat("keamanan", "Verifikasi dua langkah didaftarkan", u.username, {}, u.username)
                tandai_lolos(u)
                return render_template_string(CADANGAN, kode=kode)
            salah = True
            rahasia = (ambil(u.username) or {}).get("rahasia") or mulai_daftar(u.username)
        else:
            rahasia = mulai_daftar(u.username)
        return render_template_string(DAFTAR, username=u.username, rahasia=rahasia, uri=uri(u.username, rahasia),
                                      csrf=generate_csrf(), salah=salah)

    @bp.route("/verifikasi", methods=["GET", "POST"])
    def verifikasi():
        u = _masuk()
        if u is None:
            return redirect("/login/?next=/")
        d = ambil(u.username)
        if d is None or not d["aktif"]:
            return redirect("/akses/dua-langkah/daftar")
        salah = False
        if request.method == "POST":
            if periksa_kode(u.username, request.form.get("kode", "")):
                tandai_lolos(u)
                session.pop("sps_2fa_salah", None)
                return redirect(request.args.get("next") or "/")
            session["sps_2fa_salah"] = session.get("sps_2fa_salah", 0) + 1
            salah = True
            import sps_audit
            sps_audit.catat("login", "Kode dua langkah salah", u.username, {"ke": session["sps_2fa_salah"]}, u.username)
            if session["sps_2fa_salah"] >= MAKS_SALAH:
                from flask_login import logout_user
                logout_user()
                session.clear()
                return redirect("/login/")
        return render_template_string(MASUK, salah=salah, csrf=generate_csrf(),
                                      sisa=MAKS_SALAH - session.get("sps_2fa_salah", 0))

    app.register_blueprint(bp)

    @app.before_request
    def _wajib_dua_langkah():
        if not getattr(current_user, "is_authenticated", False) or session.get("sps_2fa_ok") == current_user.id:
            return None
        if request.path.startswith(BEBAS) or request.method == "OPTIONS" or not wajib_untuk(current_user) or not nyala():
            return None
        try:
            d = ambil(current_user.username)
        except Exception as exc:  # noqa: BLE001 - tabel/enkripsi bermasalah: jangan mengunci semua Admin
            log.warning("ALDx dua langkah: pemeriksaan gagal (%s)", exc)
            return None
        tujuan = "/akses/dua-langkah/verifikasi" if d and d["aktif"] else "/akses/dua-langkah/daftar"
        if request.path.startswith("/api/") or "application/json" in (request.headers.get("Accept") or ""):
            from flask import jsonify
            return jsonify(message="Verifikasi dua langkah diperlukan.", kode="dua_langkah", tujuan=tujuan), 403
        return redirect(tujuan)


def main() -> None:
    if len(sys.argv) != 3 or sys.argv[1] != "reset":
        print("Pakai: python sps_dua_langkah.py reset <username>")
        sys.exit(2)
    from superset.app import create_app
    with create_app().app_context():
        ok = reset(sys.argv[2])
        import sps_audit
        sps_audit.catat("keamanan", "Verifikasi dua langkah di-reset", sys.argv[2], {"lewat": "baris perintah"}, "sistem")
    print("OK: dihapus, pengguna mendaftar ulang saat masuk berikutnya." if ok else "Akun itu tidak punya verifikasi dua langkah.")


if __name__ == "__main__":
    main()
