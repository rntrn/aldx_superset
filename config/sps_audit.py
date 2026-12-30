"""Jejak audit ALDx: satu tabel untuk semua aksi penting (K5).

Dicatat otomatis:
    buka        membuka dashboard / chart (halaman, bukan tiap permintaan data)  (after_request)
    login       berhasil, gagal, akun dikunci, kunci dibuka           (sps_security, sps_kunci)
    data        unduh/ekspor data chart & SQL Lab (CSV, Excel, ...)     (after_request, tabel ATURAN)
    objek       ekspor/impor dashboard, chart, dataset bawaan Superset  (after_request)
    keamanan    ubah pengguna, role, aturan hak akses data (RLS)        (after_request)
    koneksi     tambah/ubah/hapus koneksi database                       (after_request)
    berkas      ekspor/impor berkas .ald / .aldx                         (sps_berkas)
    ulasan      moderasi komentar                                        (sps_ulasan)
Perubahan pengaturan Pusat Kendali tetap di sps_server_riwayat; tab Riwayat menampilkan keduanya.

Tabel sps_audit (database metadata): waktu, oleh, alamat (IP), kelompok, aksi, objek, rincian (JSON).
Pencatatan TIDAK PERNAH menggagalkan permintaan: galat ditulis ke log dan ke berkas gagal.log (terbaca di Kesiapan produksi).

Rantai HMAC (S17): setiap baris menyimpan `rantai` = HMAC(kunci, rantai baris sebelumnya + isi baris + id). Baris yang diubah
atau dihapus memutus rantai dan ditemukan oleh `periksa()`. Kunci berasal dari SECRET_KEY, jadi pemegang database saja
tidak bisa menulis ulang rantai. Baris TERAKHIR yang dihapus hanya terlihat lewat salinan di luar database: tiap hari
`salin_kepala()` menambahkan {id, rantai, jumlah} ke server/audit-salinan/kepala.jsonl (ikut ke -Salin cadangan).
Pembersihan menurut masa simpan menyimpan jangkar (rantai baris terakhir yang dibuang) agar rantai tetap terverifikasi.

Pakai dari kode lain:
    import sps_audit
    sps_audit.catat("berkas", "Ekspor berkas", "Dashboard Penjualan", {"format": "aldx"})
"""

from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import logging
import os
import re
from datetime import datetime, timedelta

from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, Text, delete, func, insert, select, update

log = logging.getLogger(__name__)

_meta = MetaData()
AUDIT = Table("sps_audit", _meta,
              Column("id", Integer, primary_key=True, autoincrement=True),
              Column("waktu", DateTime, index=True), Column("oleh", String(128)), Column("alamat", String(64)),
              Column("kelompok", String(20), index=True), Column("aksi", String(80)),
              Column("objek", String(250)), Column("rincian", Text), Column("rantai", String(64)))
JANGKAR = Table("sps_audit_jangkar", _meta, Column("kunci", Integer, primary_key=True),
                Column("id_terakhir", Integer), Column("rantai", String(64)))
MASA_PERALIHAN_MENIT = 30      # baris tanpa rantai sesudah rantai dimulai ditoleransi selama ini (pekerja versi lama)
KUNCI_KUNCI = 7340117          # kunci advisory lock PostgreSQL: satu penulis rantai pada satu waktu

KELOMPOK = {"buka": "Buka dashboard/chart", "login": "Login", "data": "Unduh data", "objek": "Ekspor/impor objek", "keamanan": "Pengguna & hak akses",
            "koneksi": "Koneksi data", "berkas": "Berkas .ald/.aldx", "ulasan": "Moderasi ulasan",
            "ai": "Asisten AI"}

# (metode, pola alamat, kelompok, aksi). Dicatat bila jawaban sukses (status < 400).
ATURAN = [
    ("GET", r"^/api/v1/dashboard/export/", "objek", "Ekspor dashboard"),
    ("GET", r"^/api/v1/chart/export/", "objek", "Ekspor chart"),
    ("GET", r"^/api/v1/dataset/export/", "objek", "Ekspor dataset"),
    ("POST", r"^/api/v1/(dashboard|chart|dataset|assets)/import/", "objek", "Impor objek"),
    ("GET", r"^/api/v1/sqllab/export/", "data", "Unduh hasil SQL Lab"),
    ("POST", r"^/api/v1/sqllab/export_streaming/", "data", "Unduh hasil SQL Lab"),
    ("POST", r"^/api/v1/security/users/?$", "keamanan", "Tambah pengguna"),
    ("PUT", r"^/api/v1/security/users/\d+", "keamanan", "Ubah pengguna"),
    ("DELETE", r"^/api/v1/security/users/\d+", "keamanan", "Hapus pengguna"),
    ("POST", r"^/api/v1/security/roles/?$", "keamanan", "Tambah role"),
    ("PUT", r"^/api/v1/security/roles/\d+", "keamanan", "Ubah role"),
    ("POST", r"^/api/v1/security/roles/\d+/(permissions|users)", "keamanan", "Ubah isi role"),
    ("DELETE", r"^/api/v1/security/roles/\d+", "keamanan", "Hapus role"),
    ("POST", r"^/api/v1/rowlevelsecurity/?$", "keamanan", "Tambah aturan hak akses data"),
    ("PUT", r"^/api/v1/rowlevelsecurity/\d+", "keamanan", "Ubah aturan hak akses data"),
    ("DELETE", r"^/api/v1/rowlevelsecurity/", "keamanan", "Hapus aturan hak akses data"),
    ("POST", r"^/api/v1/database/?$", "koneksi", "Tambah koneksi"),
    ("PUT", r"^/api/v1/database/\d+$", "koneksi", "Ubah koneksi"),
    ("DELETE", r"^/api/v1/database/\d+$", "koneksi", "Hapus koneksi"),
    ("POST", r"^/hubungkan/api/simpan$", "koneksi", "Tambah koneksi (Hubungkan data)"),
]
_ATURAN = [(m, re.compile(p), k, a) for m, p, k, a in ATURAN]


def _engine():
    from sps_server import penyimpanan
    return penyimpanan.engine()


_migrasi_selesai = False


def pastikan_tabel() -> None:
    global _migrasi_selesai
    mesin = _engine()
    _meta.create_all(bind=mesin, checkfirst=True)
    if not _migrasi_selesai:
        from sqlalchemy import inspect, text
        if "rantai" not in {c["name"] for c in inspect(mesin).get_columns("sps_audit")}:      # instalasi lama
            with mesin.begin() as c:
                c.execute(text("ALTER TABLE sps_audit ADD COLUMN rantai VARCHAR(64)"))
        _migrasi_selesai = True


# --- Rantai HMAC --------------------------------------------------------------------------------------
def _rahasia() -> bytes:
    kunci = os.environ.get("SUPERSET_SECRET_KEY", "")
    try:
        from flask import current_app
        kunci = str(current_app.config.get("SECRET_KEY") or kunci)
    except RuntimeError:
        pass
    return hashlib.sha256(b"sps-audit-rantai:" + kunci.encode()).digest()


def _isi(nomor: int, b: dict) -> str:
    waktu = b["waktu"].isoformat(timespec="microseconds") if hasattr(b["waktu"], "isoformat") else str(b["waktu"])
    return json.dumps([nomor, waktu, b["oleh"] or "", b["alamat"] or "", b["kelompok"] or "", b["aksi"] or "",
                       b["objek"] or "", b["rincian"] or ""], ensure_ascii=False, separators=(",", ":"))


def hitung_rantai(sebelum: str, nomor: int, baris: dict, rahasia: bytes | None = None) -> str:
    return hmac.new(rahasia or _rahasia(), f"{sebelum}|{_isi(nomor, baris)}".encode(), hashlib.sha256).hexdigest()


def _salin_dir() -> str:
    return os.environ.get("SPS_AUDIT_SALINAN") or "/app/server/audit-salinan"


def _tulis_gagal(kelompok: str, aksi: str, galat) -> None:
    """Pencatatan gagal: jejaknya disimpan di berkas agar Kesiapan produksi bisa memperingatkan Admin."""
    try:
        os.makedirs(_salin_dir(), exist_ok=True)
        with open(os.path.join(_salin_dir(), "gagal.log"), "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}\t{kelompok}/{aksi}\t{str(galat)[:160]}\n")
    except OSError:
        pass


def _alamat() -> str:
    from flask import has_request_context, request
    if not has_request_context():
        return ""
    # Hanya remote_addr: ProxyFix (konfig.py) sudah mengambilnya dari entri X-Forwarded-For yang ditambahkan
    # gateway kita. Header yang dikirim klien sendiri bisa dipalsukan, jadi tidak pernah dibaca langsung.
    return (request.remote_addr or "")[:64]


def _pengguna() -> str:
    from flask import g, has_request_context
    if not has_request_context():
        return "sistem"
    u = getattr(g, "user", None)
    return getattr(u, "username", None) or "anonim"


def catat(kelompok: str, aksi: str, objek: str = "", rincian: dict | None = None, oleh: str | None = None) -> None:
    """Tulis satu baris audit. Tidak pernah melempar galat."""
    baris = dict(waktu=datetime.now(), oleh=(oleh or _pengguna())[:128], alamat=_alamat(), kelompok=kelompok[:20],
                 aksi=aksi[:80], objek=str(objek or "")[:250],
                 rincian=json.dumps(rincian, ensure_ascii=False, default=str) if rincian else None)
    for percobaan in (1, 2):
        try:
            with _engine().begin() as c:
                if c.dialect.name == "postgresql":
                    from sqlalchemy import text
                    c.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": KUNCI_KUNCI})
                sebelum = c.execute(select(AUDIT.c.rantai).where(AUDIT.c.rantai.isnot(None))
                                    .order_by(AUDIT.c.id.desc()).limit(1)).scalar() or ""
                nomor = c.execute(insert(AUDIT).values(**baris)).inserted_primary_key[0]
                c.execute(update(AUDIT).where(AUDIT.c.id == nomor).values(rantai=hitung_rantai(sebelum, nomor, baris)))
                if not sebelum and c.execute(select(JANGKAR.c.kunci).where(JANGKAR.c.kunci == 2)).first() is None:
                    # rantai dimulai: pekerja versi lama yang belum dimuat ulang masih menulis tanpa rantai selama masa peralihan
                    c.execute(insert(JANGKAR).values(kunci=2, id_terakhir=nomor, rantai=f"{baris['waktu']:%Y-%m-%d %H:%M:%S}"))
            _salin_bila_perlu()
            return
        except Exception as exc:  # noqa: BLE001
            if percobaan == 1:
                try:
                    pastikan_tabel()          # tabel belum ada (instalasi lama): buat lalu coba sekali lagi
                    continue
                except Exception:  # noqa: BLE001
                    pass
            log.warning("ALDx audit: gagal mencatat %s/%s (%s)", kelompok, aksi, exc)
            _tulis_gagal(kelompok, aksi, exc)
            return


def daftar(batas: int = 300, kelompok: str = "", cari: str = "", hari: int = 0) -> list[dict]:
    q = select(AUDIT).order_by(AUDIT.c.id.desc()).limit(max(1, min(int(batas), 5000)))
    if kelompok:
        q = q.where(AUDIT.c.kelompok == kelompok)
    if cari:
        pola = f"%{cari}%"
        q = q.where(AUDIT.c.oleh.ilike(pola) | AUDIT.c.objek.ilike(pola) | AUDIT.c.aksi.ilike(pola))
    if hari:
        q = q.where(AUDIT.c.waktu >= datetime.now() - timedelta(days=int(hari)))
    with _engine().connect() as c:
        return [{**r, "waktu": r["waktu"].isoformat(sep=" ", timespec="seconds"),
                 "kelompok_label": KELOMPOK.get(r["kelompok"], r["kelompok"])} for r in c.execute(q).mappings()]


def ke_csv(baris: list[dict]) -> str:
    from sps_csv import aman
    keluar = io.StringIO()
    w = csv.writer(keluar, delimiter=";")
    w.writerow(["Waktu", "Oleh", "Alamat IP", "Kelompok", "Aksi", "Objek", "Rincian"])
    for r in baris:
        w.writerow([aman(x) for x in (r["waktu"], r["oleh"], r["alamat"], r["kelompok_label"], r["aksi"], r["objek"], r["rincian"] or "")])
    return "﻿" + keluar.getvalue()          # BOM: Excel membaca UTF-8 dengan benar


def bersihkan(hari: int) -> int:
    """Hapus baris lebih tua dari `hari` hari. Kembalikan jumlah baris terhapus. Rantai baris terakhir yang dibuang
    disimpan sebagai jangkar agar sisa rantai tetap bisa diperiksa."""
    batas = datetime.now() - timedelta(days=hari)
    with _engine().begin() as c:
        terakhir = c.execute(select(AUDIT.c.id, AUDIT.c.rantai).where(AUDIT.c.waktu < batas)
                             .order_by(AUDIT.c.id.desc()).limit(1)).first()
        if terakhir is None:
            return 0
        # semua baris sampai id terakhir yang tua, agar rantai tetap berurutan tanpa lubang di tengah
        n = c.execute(delete(AUDIT).where(AUDIT.c.id <= terakhir.id)).rowcount
        if terakhir.rantai:
            c.execute(delete(JANGKAR).where(JANGKAR.c.kunci == 1))
            c.execute(insert(JANGKAR).values(kunci=1, id_terakhir=terakhir.id, rantai=terakhir.rantai))
        return n


def periksa(koneksi=None) -> dict:
    """Periksa seluruh rantai. {ok, diperiksa, belum_berantai, rusak: [{id, alasan}], salinan: True|False|None, pesan}.
    Mendeteksi baris yang diubah, baris di tengah yang dihapus/disisipkan, dan (lewat salinan harian) baris akhir yang dihapus."""
    rahasia = _rahasia()
    rusak, diperiksa, belum, sebelum = [], 0, 0, None
    from contextlib import nullcontext
    with (nullcontext(koneksi) if koneksi is not None else _engine().connect()) as c:
        jangkar = c.execute(select(JANGKAR).where(JANGKAR.c.kunci == 1)).mappings().first()
        mulai = c.execute(select(JANGKAR.c.rantai).where(JANGKAR.c.kunci == 2)).scalar()
        akhir_peralihan = (datetime.strptime(mulai, "%Y-%m-%d %H:%M:%S") + timedelta(minutes=MASA_PERALIHAN_MENIT)) if mulai else None
        for r in c.execute(select(AUDIT).order_by(AUDIT.c.id)).mappings():
            if r["rantai"] is None and sebelum is None:
                belum += 1                                  # baris lama sebelum rantai dipasang
                continue
            if r["rantai"] is None and akhir_peralihan and r["waktu"] <= akhir_peralihan:
                belum += 1                                  # ditulis pekerja versi lama saat peralihan
                continue
            if sebelum is None:
                sebelum = jangkar["rantai"] if jangkar and jangkar["id_terakhir"] < r["id"] else ""
            diperiksa += 1
            if r["rantai"] is None:
                rusak.append({"id": r["id"], "alasan": "tanpa rantai (disisipkan)"})
            elif r["rantai"] != hitung_rantai(sebelum, r["id"], r, rahasia):
                rusak.append({"id": r["id"], "alasan": "isi diubah atau baris sebelumnya dihapus"})
            if len(rusak) >= 50:
                break
            sebelum = r["rantai"] or sebelum
        salinan = None if rusak else _cocok_salinan(c)
    ok = not rusak and salinan is not False
    if ok:
        pesan = "Rantai utuh."
    elif not rusak:
        pesan = "Baris terakhir yang pernah disalin tidak ada lagi di tabel: ada baris akhir yang dihapus."
    else:
        pesan = f"{len(rusak)} baris rusak; yang pertama id {rusak[0]['id']} ({rusak[0]['alasan']})."
    return {"ok": ok, "diperiksa": diperiksa, "belum_berantai": belum, "rusak": rusak, "salinan": salinan, "pesan": pesan}


def _cocok_salinan(c) -> bool | None:
    """Setiap kepala yang pernah disalin harus masih ada di tabel dengan rantai yang sama (kecuali sudah dibersihkan)."""
    berkas = os.path.join(_salin_dir(), "kepala.jsonl")
    try:
        baris = [json.loads(x) for x in open(berkas, encoding="utf-8") if x.strip()]
    except (OSError, ValueError):
        return None
    if not baris:
        return None
    jangkar = c.execute(select(JANGKAR.c.id_terakhir).where(JANGKAR.c.kunci == 1)).scalar() or 0
    for k in baris[-30:]:
        if k["id"] <= jangkar:
            continue                                         # sudah dibersihkan menurut masa simpan
        if c.execute(select(AUDIT.c.rantai).where(AUDIT.c.id == k["id"])).scalar() != k["rantai"]:
            return False
    return True


_salin_terakhir = 0.0


def salin_kepala() -> bool:
    """Tambahkan kepala rantai (id terakhir, rantai, jumlah) ke berkas di luar database."""
    with _engine().connect() as c:
        k = c.execute(select(AUDIT.c.id, AUDIT.c.rantai).where(AUDIT.c.rantai.isnot(None)).order_by(AUDIT.c.id.desc()).limit(1)).first()
        n = c.execute(select(func.count()).select_from(AUDIT)).scalar()
    if k is None:
        return False
    os.makedirs(_salin_dir(), exist_ok=True)
    with open(os.path.join(_salin_dir(), "kepala.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"waktu": f"{datetime.now():%Y-%m-%d %H:%M:%S}", "id": k.id, "rantai": k.rantai, "jumlah": n}) + "\n")
    return True


def _salin_bila_perlu() -> None:
    """Dipanggil tiap pencatatan: salin kepala bila berkas salinan lebih tua dari sehari (dicek paling sering tiap 10 menit)."""
    global _salin_terakhir
    sekarang = datetime.now().timestamp()
    if sekarang - _salin_terakhir < 600:
        return
    _salin_terakhir = sekarang
    try:
        berkas = os.path.join(_salin_dir(), "kepala.jsonl")
        if not os.path.exists(berkas) or sekarang - os.path.getmtime(berkas) > 86400:
            salin_kepala()
    except Exception as exc:  # noqa: BLE001 - salinan tidak boleh menggagalkan pencatatan
        log.warning("ALDx audit: salinan kepala rantai gagal (%s)", exc)
        _tulis_gagal("audit", "salinan kepala", exc)


def gagal_terakhir(jam: int = 24) -> int:
    """Jumlah kegagalan mencatat dalam `jam` jam terakhir (dari gagal.log)."""
    try:
        batas = f"{datetime.now() - timedelta(hours=jam):%Y-%m-%d %H:%M:%S}"
        return sum(1 for x in open(os.path.join(_salin_dir(), "gagal.log"), encoding="utf-8") if x[:19] >= batas)
    except OSError:
        return 0


# --- Pencatatan otomatis dari permintaan HTTP ----------------------------------------------------
def _format_unduh() -> str:
    """Format unduhan pada /api/v1/chart/data, '' bila hanya menampilkan chart.

    Menampilkan chart = body JSON dengan result_format "json". Unduhan dari menu chart dikirim sebagai formulir
    (field form_data) atau ber-format csv/xlsx. Jadi json hanya dihitung unduhan bila lewat formulir.
    """
    from flask import request
    try:
        isi = request.form.get("form_data") if request.form else None
        data = json.loads(isi) if isi else (request.get_json(silent=True) or {})
        f = str(data.get("result_format") or "").lower()
        if f in ("csv", "xlsx") or (f == "json" and isi):
            return f
        return ""
    except Exception:  # noqa: BLE001
        return ""


_BUKA_DASHBOARD = re.compile(r"^/(?:superset/dashboard|mulus)/([^/]+)/?$")     # termasuk Mode Halus


def _judul_dashboard(kunci: str) -> str:
    from superset import db
    from superset.models.dashboard import Dashboard
    q = db.session.query(Dashboard.dashboard_title)
    r = (q.filter(Dashboard.id == int(kunci)) if kunci.isdigit() else q.filter(Dashboard.slug == kunci)).first()
    return r[0] if r else kunci


def _judul_chart(kunci: str) -> str:
    from superset import db
    from superset.models.slice import Slice
    r = db.session.query(Slice.slice_name).filter(Slice.id == int(kunci)).first() if kunci.isdigit() else None
    return r[0] if r else kunci


def _setelah(resp):
    from flask import request
    try:
        if resp.status_code >= 400:
            return resp
        if request.method == "GET" and resp.mimetype == "text/html":     # siapa membuka apa (halaman saja)
            m = _BUKA_DASHBOARD.match(request.path)
            if m:
                catat("buka", "Buka dashboard", _judul_dashboard(m.group(1)))
            elif request.path.rstrip("/") == "/explore" and request.args.get("slice_id"):
                catat("buka", "Buka chart", _judul_chart(request.args.get("slice_id", "")))
            return resp
        if request.method in ("GET", "HEAD", "OPTIONS") and "/export" not in request.path:
            return resp
        path = request.path
        if request.method == "POST" and path.startswith("/api/v1/chart/data"):
            f = _format_unduh()
            if f:
                catat("data", "Unduh data chart", request.args.get("slice_id", "") or "chart", {"format": f})
            return resp
        for metode, pola, kelompok, aksi in _ATURAN:
            if request.method == metode and pola.search(path):
                objek = path.rstrip("/").rsplit("/", 1)[-1]
                rincian = {"q": request.args.get("q")} if request.args.get("q") else None
                catat(kelompok, aksi, objek if objek.isdigit() else "", rincian)
                break
    except Exception as exc:  # noqa: BLE001
        log.warning("ALDx audit: %s", exc)
    return resp


def pasang(app) -> None:
    """Dipanggil FLASK_APP_MUTATOR."""
    with app.app_context():
        try:
            pastikan_tabel()
            import sps_kunci
            sps_kunci.pastikan_tabel()
            from sps_server import penyimpanan
            hari = int(penyimpanan.nilai_semua().get("keamanan.audit_simpan_hari", 365))
            terhapus = bersihkan(hari)
            if terhapus:
                log.info("ALDx audit: %d catatan lebih tua dari %d hari dihapus", terhapus, hari)
        except Exception as exc:  # noqa: BLE001 - database belum siap: dicoba lagi saat pencatatan pertama
            log.warning("ALDx audit: tabel belum dibuat (%s)", exc)
    app.after_request(_setelah)
