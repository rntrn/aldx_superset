"""Pintu unggahan dan hook pelacakan.

    /desktop/api/terbit            ALDs & ALDm (.aldx)     -> dipanggil langsung oleh sps_desktop
    /berkas/api/impor              web (.ald/.aldx)        -> dipanggil langsung oleh sps_berkas
    /api/v1/database/<id>/upload/  web CSV/Excel, SwarmAI  -> ditahan di before_request (API bawaan Superset)

Unggahan yang ditahan dijawab 202 dengan status "menunggu": bukan galat, datanya belum masuk ALDx.
"""

from __future__ import annotations

import json
import logging
import re

from flask import jsonify, request
from markupsafe import escape

import sps_audit
from sps_kiriman import data

log = logging.getLogger(__name__)
_UNGGAH_TABEL = re.compile(r"^/api/v1/database/(\d+)/upload/$")
_BUKA = (("dashboard", re.compile(r"^/(?:superset/dashboard|mulus)/([^/]+)/?$")),
         ("story", re.compile(r"^/asisten/story/(\d+)/?$")))
# Perayap dan bot pengumpul. Klien resmi (ALDs, ALDm, SwarmAI) tidak cocok dengan pola ini.
_PERAYAP = re.compile(r"(bot\b|bot/|crawler|spider|scrapy|wget|GPTBot|CCBot|ClaudeBot|Bytespider|facebookexternalhit)",
                      re.I)


def mode_rahasia() -> bool:
    from sps_server import penyimpanan
    try:
        return bool(penyimpanan.nilai_semua().get("keamanan.mode_rahasia"))
    except Exception:  # noqa: BLE001 - database belum siap
        return False


def aplikasi_pengirim() -> str:
    nama = f"{request.headers.get('X-Sps-Aplikasi', '')} {request.headers.get('User-Agent', '')}".lower()
    for kunci, label in (("aldm", "ALDm"), ("alds", "ALDs"), ("swarm", "SwarmAI")):
        if kunci in nama:
            return label
    return "web" if "mozilla" in nama else "lain"


def jawaban_menunggu(kid: int, judul: str, jenis: str):
    """Bentuknya mengikuti balasan impor supaya klien lama tidak galat saat membacanya."""
    pesan = f"Diterima, menunggu persetujuan Admin atau Pengatur Data (nomor {kid}). Data belum masuk ALDx."
    return jsonify(status="menunggu", id=kid, pesan=pesan, message=pesan, judul=judul, jenis=jenis, objek=[],
                   tabel_data=0, dataset_dipakai=0, dikunci_pengimpor=0, dilewati=[], chart_studio=0,
                   dashboard_studio=0), 202


def gerbang_berkas(user, isi: bytes, nama: str, sandi: str | None, isian: dict, aplikasi: str, perangkat: str):
    """Untuk impor .aldx: kembalikan balasan 202 bila harus menunggu, None bila boleh langsung."""
    if not data.perlu_persetujuan_berkas(user):
        return None
    from sps_berkas import paket
    _, manifest, _, _ = paket._buka_zip(isi, sandi)        # berkas rusak/sandi salah ditolak sekarang juga
    judul = str(manifest.get("judul") or nama)
    kid = data.antre(user, aplikasi, perangkat, sps_audit._alamat(), "berkas", judul, isi,
                     {**isian, "sandi": sandi})
    return jawaban_menunggu(kid, judul, manifest.get("jenis"))


def riwayat_berkas(user, isi: bytes, hasil: dict, aplikasi: str, perangkat: str) -> None:
    data.catat_langsung(user, aplikasi, perangkat, sps_audit._alamat(), "berkas", str(hasil.get("judul")), isi, hasil)


def _pengguna():
    """Pengguna dari cookie sesi atau token Bearer (API)."""
    from flask_login import current_user
    if current_user.is_authenticated:
        return current_user._get_current_object()
    try:
        from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
        from superset import security_manager as sm
        verify_jwt_in_request(optional=True)
        uid = get_jwt_identity()
        return sm.get_user_by_id(int(uid)) if uid else None
    except Exception:  # noqa: BLE001 - token rusak: biarkan API bawaan yang menolak
        return None


def _tahan_unggahan_tabel():
    m = _UNGGAH_TABEL.match(request.path)
    if not m or request.method != "POST":
        return None
    user = _pengguna()
    if user is None or not data.perlu_persetujuan(user):
        return None
    from superset import security_manager as sm
    from superset.utils.core import override_user
    with override_user(user):
        boleh = sm.can_access("can_upload", "Database")
    if not boleh:
        return None                                        # API bawaan akan menjawab 403
    berkas = request.files.get("file")
    formulir = request.form.to_dict()
    if berkas is None or not formulir.get("table_name"):
        return None                                        # API bawaan akan menjawab 400
    from superset.databases.schemas import UploadPostSchema
    from marshmallow import ValidationError
    isi = berkas.read()
    berkas.stream.seek(0)
    try:
        UploadPostSchema().load({**formulir, "file": berkas})
    except ValidationError:
        return None
    finally:
        berkas.stream.seek(0)
    try:
        kid = data.antre(user, aplikasi_pengirim(), "", sps_audit._alamat(), "tabel",
                         berkas.filename or formulir["table_name"], isi,
                         {"database": int(m.group(1)), "formulir": formulir})
    except ValueError as exc:
        return jsonify(message=str(exc)), 429
    return jawaban_menunggu(kid, formulir["table_name"], "dataset")


def _objek_chart(ids) -> list:
    from superset import db
    from superset.models.slice import Slice
    hasil = []
    for sid in ids:
        s = db.session.get(Slice, sid)
        if s is None:
            continue
        hasil.append(("chart", s.id))
        hasil += [("dashboard", d.id) for d in s.dashboards]
        if s.datasource_id:
            hasil.append(("dataset", s.datasource_id))
    return hasil


def _isi_chart() -> dict:
    try:
        isi = request.form.get("form_data") if request.form else None
        return json.loads(isi) if isi else (request.get_json(silent=True) or {})
    except ValueError:
        return {}


def _lacak(user) -> None:
    path = request.path
    if request.method == "GET":
        for jenis, pola in _BUKA:
            m = pola.match(path)
            if m:
                kunci = m.group(1)
                if jenis == "dashboard" and not kunci.isdigit():
                    from superset import db
                    from superset.models.dashboard import Dashboard
                    d = db.session.query(Dashboard.id).filter(Dashboard.slug == kunci).first()
                    kunci = str(d[0]) if d else ""
                if kunci.isdigit():
                    data.tandai(user.username, [(jenis, int(kunci))], False)
                return
        if path.rstrip("/") == "/explore":
            if request.args.get("slice_id", "").isdigit():
                data.tandai(user.username, [("chart", int(request.args["slice_id"]))], False)
            elif request.args.get("datasource_id", "").isdigit():
                data.tandai(user.username, [("dataset", int(request.args["datasource_id"]))], False)
            return
        m = re.match(r"^/api/v1/(dashboard|chart|dataset)/export/$", path)
        if m:
            ids = [int(x) for x in re.findall(r"\d+", request.args.get("q", ""))]
            data.tandai(user.username, [(m.group(1), i) for i in ids], True)
    elif request.method == "POST" and path.startswith("/api/v1/chart/data") and sps_audit._format_unduh():
        sid = request.args.get("form_data") or ""
        ids = {int(x) for x in re.findall(r'"slice_id"\s*:\s*(\d+)', sid)}
        isi = _isi_chart()
        if str((isi.get("form_data") or {}).get("slice_id", "")).isdigit():
            ids.add(int(isi["form_data"]["slice_id"]))
        objek = _objek_chart(ids)
        ds = str((isi.get("datasource") or {}).get("id", "")) if isinstance(isi.get("datasource"), dict) else ""
        if ds.isdigit():
            objek.append(("dataset", int(ds)))
        data.tandai(user.username, sorted(set(objek)), True)


def pasang(app) -> None:
    @app.before_request
    def jaga_rahasia_dan_unggahan():
        if mode_rahasia() and _PERAYAP.search(request.headers.get("User-Agent", "")) and request.path != "/robots.txt":
            return "Akses perayap ditolak.", 403
        return _tahan_unggahan_tabel()

    @app.after_request
    def lacak_dan_lindungi(resp):
        resp.headers["X-Robots-Tag"] = "noindex, nofollow, noarchive"
        try:
            rahasia = mode_rahasia()
            if rahasia and request.path.startswith(("/api/", "/desktop/api/", "/kiriman/api/")):
                resp.headers["Cache-Control"] = "no-store"
            from flask_login import current_user
            if resp.status_code < 400 and current_user.is_authenticated:
                _lacak(current_user._get_current_object())
                if (rahasia and resp.mimetype == "text/html" and resp.status_code == 200
                        and not resp.direct_passthrough and not resp.is_streamed):
                    html = resp.get_data(as_text=True)
                    if "<html" in html and "kiriman/rahasia.js" not in html:
                        nonce = getattr(request, "csp_nonce", "")
                        from sps_versi_aplikasi import VERSI
                        tag = (f'<script nonce="{nonce}" src="/kiriman/rahasia.js?v={VERSI}" '
                               f'data-siapa="{escape(current_user.username)}" defer></script></body>')
                        resp.set_data(html.replace("</body>", tag, 1) if "</body>" in html
                                      else html + tag.removesuffix("</body>"))
        except Exception:  # noqa: BLE001 - pelacakan tidak boleh merusak halaman
            log.exception("ALDx kiriman: hook balasan gagal")
        return resp
