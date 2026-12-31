"""Tabel dan aturan kiriman data.

Unggahan (bawah -> atas)
    Orang yang bukan penyetuju tidak langsung memasukkan data: berkasnya disimpan berstatus "menunggu".
    Penyetuju (Admin atau Pengatur Data) memeriksa lalu menyetujui -> baru diimpor SEBAGAI pengunggah.

Distribusi (atas -> bawah)
    Dashboard, chart, story, atau dataset dikirim ke orang/role. Per penerima dicatat: dibuka dan diunduh.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import logging
import os
from datetime import datetime

from sqlalchemy import (Boolean, Column, DateTime, Integer, LargeBinary, MetaData, String, Table, Text,
                        UniqueConstraint, delete, func, insert, select, update)

import sps_audit

log = logging.getLogger(__name__)

PERAN_PENYETUJU = "Pengatur Data"       # peran yang sama dengan pemberi izin unduh; ditunjuk Admin di /izin/
AWALAN_PERAN = "Kiriman dataset "
MAKS_MENUNGGU_PER_ORANG = 20
JENIS_DISTRIBUSI = ("dashboard", "chart", "story", "dataset")

_meta = MetaData()
UNGGAHAN = Table(
    "sps_kiriman", _meta,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("dibuat", DateTime, nullable=False),
    Column("user_id", Integer, index=True),
    Column("oleh", String(128)),
    Column("aplikasi", String(16)),             # web | ALDs | ALDm | SwarmAI
    Column("perangkat", String(128)),
    Column("alamat", String(64)),
    Column("jalur", String(8)),                 # berkas (.ald/.aldx) | tabel (CSV/Excel/Parquet)
    Column("nama", String(250)),
    Column("sidik", String(64), index=True),    # SHA-256 isi: asal-usul bisa dicocokkan
    Column("ukuran", Integer),
    Column("versi", Integer),                   # unggahan ke-n dengan nama sama oleh orang sama
    Column("isian", Text),                      # parameter impor (JSON); sandi disimpan terenkripsi
    Column("isi", LargeBinary),                 # dikosongkan setelah diputuskan
    Column("status", String(12), index=True),   # menunggu | disetujui | ditolak | gagal
    Column("diputus_oleh", String(128)),
    Column("diputus", DateTime),
    Column("alasan", String(500)),
    Column("hasil", Text),                      # JSON: objek & dataset yang terbentuk
)
DISTRIBUSI = Table(
    "sps_distribusi", _meta,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("dibuat", DateTime, nullable=False),
    Column("pengirim", String(128)),
    Column("jenis", String(12)),
    Column("objek_id", Integer),
    Column("judul", String(250)),
    Column("pesan", String(500)),
    Column("dicabut", Boolean),
)
PENERIMA = Table(
    "sps_distribusi_penerima", _meta,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("distribusi_id", Integer, index=True),
    Column("username", String(128), index=True),
    Column("dibuka", DateTime),
    Column("dibuka_akhir", DateTime),
    Column("jumlah_buka", Integer),
    Column("diunduh", DateTime),
    Column("jumlah_unduh", Integer),
    UniqueConstraint("distribusi_id", "username"),
)

_siap = False


def _db():
    global _siap
    from superset import db
    if not _siap:
        _meta.create_all(bind=db.engine, checkfirst=True)
        _siap = True
    return db


def aktif() -> bool:
    """Persetujuan unggahan menyala kecuali dimatikan lewat SPS_PERSETUJUAN_UNGGAH=0."""
    return (os.environ.get("SPS_PERSETUJUAN_UNGGAH") or "1").strip() != "0"


def penyetuju(user) -> bool:
    nama = {r.name for r in getattr(user, "roles", None) or []}
    return bool(nama & {"Admin", "Superadmin", PERAN_PENYETUJU})


def perlu_persetujuan(user) -> bool:
    return aktif() and not penyetuju(user)


def lingkungan() -> str:
    """'produksi' | 'uji' | '' (tidak diatur). Diisi SPS_LINGKUNGAN di .env tiap server (W25, O10)."""
    v = (os.environ.get("SPS_LINGKUNGAN") or "").strip().lower()
    return v if v in ("uji", "produksi") else ""


def perlu_persetujuan_berkas(user) -> bool:
    """Impor paket .ald/.aldx: di lingkungan Produksi SEMUA orang (termasuk Admin) menunggu persetujuan orang lain;
    di tempat lain mengikuti aturan unggahan biasa."""
    return aktif() and (lingkungan() == "produksi" or not penyetuju(user))


# --- Sandi berkas ---------------------------------------------------------------------------------
def _fernet():
    from cryptography.fernet import Fernet
    from flask import current_app
    kunci = hashlib.sha256(b"sps-kiriman:" + str(current_app.config["SECRET_KEY"]).encode()).digest()
    return Fernet(base64.urlsafe_b64encode(kunci))


def _kunci(teks: str) -> str:
    return _fernet().encrypt(teks.encode()).decode()


def _buka(teks: str) -> str:
    return _fernet().decrypt(teks.encode()).decode()


# --- Antrean unggahan -----------------------------------------------------------------------------
def antre(user, aplikasi: str, perangkat: str, alamat: str, jalur: str, nama: str, isi: bytes, isian: dict) -> int:
    db = _db()
    isian = dict(isian)
    if isian.get("sandi"):
        isian["sandi"] = _kunci(isian["sandi"])
    t = UNGGAHAN.c
    n = db.session.execute(select(func.count()).select_from(UNGGAHAN).where(t.user_id == user.id,
                                                                           t.status == "menunggu")).scalar()
    if n >= MAKS_MENUNGGU_PER_ORANG:
        raise ValueError(f"Masih ada {n} unggahan Anda yang menunggu persetujuan. Minta penyetuju memprosesnya dulu.")
    versi = 1 + db.session.execute(select(func.count()).select_from(UNGGAHAN).where(t.user_id == user.id,
                                                                                   t.nama == nama[:250])).scalar()
    kid = db.session.execute(insert(UNGGAHAN).values(
        dibuat=datetime.now(), user_id=user.id, oleh=user.username, aplikasi=aplikasi[:16],
        perangkat=perangkat[:128], alamat=alamat[:64], jalur=jalur, nama=nama[:250],
        sidik=hashlib.sha256(isi).hexdigest(), ukuran=len(isi), versi=versi,
        isian=json.dumps(isian), isi=isi, status="menunggu")).inserted_primary_key[0]
    db.session.commit()
    sps_audit.catat("kiriman", "Unggahan menunggu persetujuan", nama, {"id": kid, "aplikasi": aplikasi}, user.username)
    return kid


def catat_langsung(user, aplikasi: str, perangkat: str, alamat: str, jalur: str, nama: str, isi: bytes,
                   hasil: dict) -> None:
    """Unggahan penyetuju (tanpa antrean) tetap masuk riwayat."""
    try:
        db = _db()
        t = UNGGAHAN.c
        versi = 1 + db.session.execute(select(func.count()).select_from(UNGGAHAN).where(
            t.user_id == user.id, t.nama == nama[:250])).scalar()
        sekarang = datetime.now()
        db.session.execute(insert(UNGGAHAN).values(
            dibuat=sekarang, user_id=user.id, oleh=user.username, aplikasi=aplikasi[:16], perangkat=perangkat[:128],
            alamat=alamat[:64], jalur=jalur, nama=nama[:250], sidik=hashlib.sha256(isi).hexdigest(), ukuran=len(isi),
            versi=versi, isian="{}", status="disetujui", diputus_oleh=user.username, diputus=sekarang,
            alasan="langsung (penyetuju)", hasil=json.dumps(hasil, default=str)))
        db.session.commit()
    except Exception:  # noqa: BLE001 - riwayat tidak boleh menggagalkan unggahan yang sudah berhasil
        log.exception("ALDx kiriman: riwayat gagal dicatat")


def satu(kid: int):
    return _db().session.execute(select(UNGGAHAN).where(UNGGAHAN.c.id == kid)).mappings().first()


def daftar_unggahan(user_id: int | None = None, batas: int = 200) -> list:
    t = UNGGAHAN.c
    kolom = [c for c in UNGGAHAN.c if c.name not in ("isi", "isian")]
    q = select(*kolom).order_by(t.id.desc()).limit(batas)
    if user_id is not None:
        q = q.where(t.user_id == user_id)
    return [dict(r) for r in _db().session.execute(q).mappings()]


def jumlah_menunggu() -> int:
    return _db().session.execute(select(func.count()).select_from(UNGGAHAN)
                                 .where(UNGGAHAN.c.status == "menunggu")).scalar()


def _ubah(kid: int, **nilai) -> None:
    db = _db()
    db.session.execute(update(UNGGAHAN).where(UNGGAHAN.c.id == kid).values(**nilai))
    db.session.commit()


def putuskan(kid: int, setuju: bool, penyetuju_nama: str, alasan: str = "") -> None:
    """Setujui (impor sebagai pengunggah) atau tolak. ValueError berisi alasan yang bisa dibaca."""
    r = satu(kid)
    if r is None or r["status"] not in ("menunggu", "gagal"):
        raise ValueError("Unggahan itu tidak ada atau sudah diputuskan.")
    if r["oleh"] == penyetuju_nama:
        raise ValueError("Unggahan sendiri harus disetujui penyetuju lain.")
    if not setuju:
        if not alasan.strip():
            raise ValueError("Tulis alasan penolakan.")
        _ubah(kid, status="ditolak", diputus_oleh=penyetuju_nama, diputus=datetime.now(), alasan=alasan[:500], isi=None)
        sps_audit.catat("kiriman", "Unggahan ditolak", r["nama"], {"id": kid, "alasan": alasan[:200]})
        return
    # Diambil lebih dulu supaya dua penyetuju tidak mengimpor berkas yang sama.
    db = _db()
    ambil = db.session.execute(update(UNGGAHAN).where(UNGGAHAN.c.id == kid, UNGGAHAN.c.status == r["status"])
                               .values(status="disetujui", diputus_oleh=penyetuju_nama, diputus=datetime.now(),
                                       alasan=alasan[:500]))
    db.session.commit()
    if ambil.rowcount != 1:
        raise ValueError("Unggahan itu baru saja diputuskan orang lain.")
    try:
        hasil = _impor(r)
    except Exception as exc:  # noqa: BLE001
        log.warning("ALDx kiriman %s: impor gagal", kid, exc_info=True)
        db.session.rollback()
        _ubah(kid, status="gagal", alasan=f"Impor gagal: {exc}"[:500])
        raise ValueError(f"Impor gagal: {str(exc)[:300]}") from exc
    _ubah(kid, hasil=json.dumps(hasil, default=str), isi=None, isian="{}")
    sps_audit.catat("kiriman", "Unggahan disetujui", r["nama"], {"id": kid, "pengunggah": r["oleh"]})


def _impor(r) -> dict:
    """Jalankan impor yang tertunda sebagai pengunggahnya (izin & RLS akun itu berlaku)."""
    from flask import g
    from superset import security_manager as sm
    from superset.utils.core import override_user

    user = sm.get_user_by_id(r["user_id"])
    if user is None or not user.is_active:
        raise ValueError("Akun pengunggah sudah tidak aktif.")
    isian = json.loads(r["isian"] or "{}")
    lama = getattr(g, "_login_user", None)
    with override_user(user):
        g._login_user = user
        try:
            if r["jalur"] == "berkas":
                from sps_berkas import paket
                sandi = _buka(isian["sandi"]) if isian.get("sandi") else None
                return paket.impor(bytes(r["isi"]), sandi, isian.get("peta") or {}, isian.get("mode") or "salinan",
                                   isian.get("data", True))
            if r["jalur"] == "live":
                from sps_desktop import live
                return live.buat(json.loads(bytes(r["isi"])))
            return impor_tabel(isian["database"], isian["formulir"], r["nama"], bytes(r["isi"]))
        finally:
            if lama is None:
                g.pop("_login_user", None)
            else:
                g._login_user = lama


def impor_tabel(database_id: int, formulir: dict, nama: str, isi: bytes) -> dict:
    """Sama dengan /api/v1/database/<id>/upload/ bawaan, dijalankan belakangan."""
    from superset import db
    from superset.commands.database.uploaders.base import UploadCommand
    from superset.commands.database.uploaders.columnar_reader import ColumnarReader
    from superset.commands.database.uploaders.csv_reader import CSVReader
    from superset.commands.database.uploaders.excel_reader import ExcelReader
    from superset.connectors.sqla.models import SqlaTable
    from superset.databases.schemas import UploadPostSchema
    from werkzeug.datastructures import FileStorage

    p = UploadPostSchema().load({**formulir, "file": FileStorage(stream=io.BytesIO(isi), filename=nama)})
    jenis = str(getattr(p["type"], "value", p["type"]))
    pembaca = {"csv": CSVReader, "excel": ExcelReader, "columnar": ColumnarReader}[jenis](p)
    UploadCommand(database_id, p["table_name"], p["file"], p.get("schema"), pembaca).run()
    t = (db.session.query(SqlaTable).filter(SqlaTable.database_id == database_id,
                                            func.lower(SqlaTable.table_name) == p["table_name"].lower())
         .order_by(SqlaTable.id.desc()).first())
    return {"jenis": "dataset", "judul": p["table_name"],
            "objek": [{"id": t.id, "nama": t.table_name, "alamat": t.explore_url, "baru": True}] if t else [],
            "dataset": [t.id] if t else []}


def pratinjau(r, baris: int = 20) -> dict:
    """Isi ringkas untuk penyetuju. Tidak pernah mengimpor apa pun."""
    isian = json.loads(r["isian"] or "{}")
    isi = bytes(r["isi"] or b"")
    if not isi:
        return {"catatan": "Isi berkas sudah dibuang setelah diputuskan."}
    try:
        if r["jalur"] == "berkas":
            from sps_berkas import paket
            sandi = _buka(isian["sandi"]) if isian.get("sandi") else None
            _, m, berkas, _ = paket._buka_zip(isi, sandi)
            return {"jenis": m.get("jenis"), "judul": m.get("judul"), "dibuat_oleh": m.get("dibuat_oleh"),
                    "dataset": [str(d.get("nama") or d.get("uuid")) for d in m.get("dataset", [])],
                    "isi_berkas": sorted(berkas)[:60]}
        if r["jalur"] == "live":
            d = json.loads(isi)
            return {"jenis": "chart & dashboard di atas data server", "judul": d.get("judul"), "dibuat_oleh": r["oleh"],
                    "dataset": isian.get("dataset") or [],
                    "isi_berkas": [str((x.get("spek") or {}).get("judul") or x.get("id")) for x in d.get("lembar", [])]}
        import pandas as pd
        f = isian.get("formulir") or {}
        jenis = f.get("type")
        if jenis == "csv":
            t = pd.read_csv(io.BytesIO(isi), sep=f.get("delimiter") or ",", nrows=baris, dtype=str)
        elif jenis == "excel":
            t = pd.read_excel(io.BytesIO(isi), sheet_name=f.get("sheet_name") or 0, nrows=baris, dtype=str)
        else:
            t = pd.read_parquet(io.BytesIO(isi)).head(baris).astype(str)
        return {"tabel": f.get("table_name"), "bila_sudah_ada": f.get("already_exists", "fail"),
                "kolom": [str(k) for k in t.columns], "baris": t.fillna("").values.tolist()}
    except Exception as exc:  # noqa: BLE001 - berkas dari pengguna
        return {"catatan": f"Tidak bisa dipratinjau: {str(exc)[:200]}"}


def asal_dataset(dataset_id: int) -> list[dict]:
    """Riwayat unggahan yang membentuk/mengisi dataset ini (untuk Jejak data)."""
    hasil = []
    for r in daftar_unggahan(batas=1000):
        if r["status"] != "disetujui" or not r["hasil"]:
            continue
        h = json.loads(r["hasil"])
        if dataset_id in (h.get("dataset") or []):
            hasil.append({k: str(r[k] or "") for k in ("id", "dibuat", "oleh", "aplikasi", "perangkat", "nama",
                                                       "sidik", "versi", "diputus_oleh", "diputus")})
    return hasil


# --- Distribusi atas -> bawah ---------------------------------------------------------------------
def _beri_dataset(ds, pengguna: list) -> None:
    """Hak BACA satu dataset untuk orang-orang tertentu (lewat role khusus). RLS lain tetap berlaku."""
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import RowLevelSecurityFilter
    from sps_izin.data import AWALAN_RLS
    nama = f"{AWALAN_PERAN}{ds.id}"
    peran = sm.find_role(nama) or sm.add_role(nama)
    sm.add_permission_role(peran, sm.add_permission_view_menu("datasource_access", ds.perm))
    for u in pengguna:
        if all(r.id != peran.id for r in u.roles):
            u.roles = list(u.roles) + [peran]
    # Data unggahan terkunci ke pengunggahnya: penerima kiriman dikecualikan seperti role yang dicentang di /izin/.
    for aturan in db.session.query(RowLevelSecurityFilter).filter(RowLevelSecurityFilter.name.like(AWALAN_RLS + "%")):
        if any(t.id == ds.id for t in aturan.tables) and all(r.id != peran.id for r in aturan.roles):
            aturan.roles = list(aturan.roles) + [peran]


def objek(jenis: str, objek_id: int):
    """(objek, judul) atau (None, None)."""
    from superset import db
    if jenis == "dashboard":
        from superset.models.dashboard import Dashboard
        o = db.session.get(Dashboard, objek_id)
        return (o, o.dashboard_title) if o else (None, None)
    if jenis == "chart":
        from superset.models.slice import Slice
        o = db.session.get(Slice, objek_id)
        return (o, o.slice_name) if o else (None, None)
    if jenis == "dataset":
        from superset.connectors.sqla.models import SqlaTable
        o = db.session.get(SqlaTable, objek_id)
        return (o, o.table_name) if o else (None, None)
    if jenis == "story":
        from sps_ai import story
        j = story.judul(objek_id)
        return (j, j) if j else (None, None)
    return None, None


def boleh_mengirim(user, jenis: str, objek_id: int) -> bool:
    """Penyetuju boleh mengirim apa saja; pemilik boleh mengirim miliknya sendiri (bukan dataset)."""
    o, _ = objek(jenis, objek_id)
    if o is None:
        return False
    if penyetuju(user):
        return True
    if jenis == "story":
        from sps_ai import story
        return story.pemilik(objek_id) == user.username
    if jenis == "dataset":
        return False
    return any(p.id == user.id for p in o.owners)


def _beri_akses(jenis: str, o, objek_id: int, pengguna: list) -> None:
    from superset import db, security_manager as sm
    if jenis == "dataset":
        _beri_dataset(o, pengguna)
    elif jenis == "chart":
        if o.datasource is not None:
            _beri_dataset(o.datasource, pengguna)
    elif jenis == "dashboard":
        for ds in {s.datasource for s in o.slices if s.datasource is not None}:
            _beri_dataset(ds, pengguna)
        # Dashboard "bawaan" (terbit, tanpa role) diatur hak data saja; menambah role justru menutupnya bagi yang lain.
        if o.roles or not o.published:
            nama = f"Bagikan dashboard {o.id}"
            peran = sm.find_role(nama) or sm.add_role(nama)
            for u in pengguna:
                if all(r.id != peran.id for r in u.roles):
                    u.roles = list(u.roles) + [peran]
            if all(r.id != peran.id for r in o.roles):
                o.roles = list(o.roles) + [peran]
            o.published = True
    else:
        from sps_saya.bagikan import BAGI
        ada = {r[0] for r in db.session.execute(select(BAGI.c.nama).where(
            BAGI.c.jenis == "story", BAGI.c.objek_id == objek_id, BAGI.c.tipe == "orang"))}
        for u in pengguna:
            if u.username not in ada:
                db.session.execute(BAGI.insert().values(jenis="story", objek_id=objek_id, tipe="orang",
                                                        nama=u.username))
    db.session.commit()


class PerluAlasan(ValueError):
    """Dataset yang ikut terkirim belum punya aturan baris (M06): penerima akan melihat SELURUH barisnya."""

    def __init__(self, daftar: list[dict], jumlah_penerima: int):
        self.daftar, self.jumlah_penerima = daftar, jumlah_penerima
        super().__init__(pesan_m06(daftar, jumlah_penerima))


def pesan_m06(daftar: list[dict], jumlah_penerima: int) -> str:
    nama = ", ".join(d["nama"] for d in daftar[:5]) + (" dan lainnya" if len(daftar) > 5 else "")
    baris = [d["baris"] for d in daftar if d["baris"] is not None]
    seluruh = f" Semua penerima akan melihat seluruh {sum(baris):,} baris.".replace(",", ".") if baris else \
        " Semua penerima akan melihat seluruh barisnya."
    return (f"Dataset {nama} belum punya aturan baris. {jumlah_penerima} orang akan bisa membacanya.{seluruh} "
            "Buat aturan baris dulu, atau tulis alasan lalu tetap kirim.")


def tanpa_aturan(jenis: str, objek_id: int) -> list[dict]:
    """Dataset yang ikut terkirim tetapi belum dicakup aturan baris (RLS) mana pun: [{id, nama, baris}]."""
    from superset import db
    from superset.connectors.sqla.models import RowLevelSecurityFilter
    ditutup = {t.id for a in db.session.query(RowLevelSecurityFilter).all() for t in a.tables}
    hasil = []
    for ds in _dataset_kiriman(jenis, objek_id):
        if ds is None or ds.id in ditutup:
            continue
        hasil.append({"id": ds.id, "nama": ds.table_name, "baris": _hitung_baris(ds)})
    return hasil


def _hitung_baris(ds) -> int | None:
    try:
        from sps_engine import ekstrak
        return ekstrak._hitung_sumber(ds, ekstrak._query_sumber(ds))
    except Exception:  # noqa: BLE001 - jumlah baris hanya pelengkap peringatan
        return None


def kirim(user, jenis: str, objek_id: int, orang: list[str], peran: list[str], pesan: str, alasan: str = "") -> int:
    from superset import security_manager as sm
    if jenis not in JENIS_DISTRIBUSI:
        raise ValueError("Jenis kiriman tidak dikenal.")
    if not boleh_mengirim(user, jenis, objek_id):
        raise ValueError("Objek tidak ditemukan atau Anda tidak boleh mengirimnya.")
    tujuan = {}
    for n in orang:
        u = sm.find_user(username=n)
        if u is None:
            raise ValueError(f"Pengguna tidak ditemukan: {n}")
        tujuan[u.username] = u
    for n in peran:
        r = sm.find_role(n)
        if r is None:
            raise ValueError(f"Role tidak ditemukan: {n}")
        tujuan.update({u.username: u for u in r.user})
    tujuan = {n: u for n, u in tujuan.items() if u.is_active and n != user.username}
    if not tujuan:
        raise ValueError("Pilih minimal satu penerima aktif selain diri sendiri.")
    o, judul = objek(jenis, objek_id)
    terbuka = tanpa_aturan(jenis, objek_id)
    if terbuka and not alasan.strip():
        raise PerluAlasan(terbuka, len(tujuan))
    db = _db()
    _beri_akses(jenis, o, objek_id, list(tujuan.values()))
    did = db.session.execute(insert(DISTRIBUSI).values(
        dibuat=datetime.now(), pengirim=user.username, jenis=jenis, objek_id=objek_id, judul=(judul or "")[:250],
        pesan=pesan[:500], dicabut=False)).inserted_primary_key[0]
    for n in sorted(tujuan):
        db.session.execute(insert(PENERIMA).values(distribusi_id=did, username=n, jumlah_buka=0, jumlah_unduh=0))
    db.session.commit()
    rincian = {"id": did, "penerima": sorted(tujuan)[:50]}
    if terbuka:
        rincian.update(tanpa_aturan=[d["nama"] for d in terbuka], alasan=alasan.strip()[:500])
    sps_audit.catat("kiriman", f"Kirim {jenis}" + (" tanpa aturan baris" if terbuka else ""), judul, rincian, user.username)
    return did


def _dataset_kiriman(jenis: str, objek_id: int) -> list:
    """Dataset yang hak bacanya ikut diberikan oleh kiriman objek ini."""
    o, _ = objek(jenis, objek_id)
    if o is None:
        return []
    if jenis == "dataset":
        return [o]
    if jenis == "chart":
        return [o.datasource] if o.datasource is not None else []
    if jenis == "dashboard":
        return list({s.datasource for s in o.slices if s.datasource is not None})
    return []


def cabut(user, did: int) -> None:
    """Tandai dicabut dan lepas hak yang diberikan oleh kiriman, bila tidak ada kiriman aktif lain untuk objek itu."""
    from superset import security_manager as sm
    db = _db()
    r = db.session.execute(select(DISTRIBUSI).where(DISTRIBUSI.c.id == did)).mappings().first()
    if r is None or r["dicabut"] or not (penyetuju(user) or r["pengirim"] == user.username):
        raise ValueError("Kiriman itu tidak ada atau bukan milik Anda.")
    db.session.execute(update(DISTRIBUSI).where(DISTRIBUSI.c.id == did).values(dicabut=True))
    penerima = [x for (x,) in db.session.execute(select(PENERIMA.c.username).where(PENERIMA.c.distribusi_id == did))]
    # Role "Kiriman dataset N" dipakai bersama kiriman dataset, chart, dan dashboard di atasnya: pemegang yang
    # tersisa dihitung PER DATASET dari semua kiriman aktif, bukan hanya dari objek yang sama.
    aktif = db.session.execute(
        select(DISTRIBUSI.c.jenis, DISTRIBUSI.c.objek_id, PENERIMA.c.username)
        .join(PENERIMA, PENERIMA.c.distribusi_id == DISTRIBUSI.c.id)
        .where(DISTRIBUSI.c.dicabut.is_(False), DISTRIBUSI.c.id != did)).all()
    lain = {n for j, i, n in aktif if (j, i) == (r["jenis"], r["objek_id"])}
    lepas = set(penerima) - lain
    dipegang = {}                                  # id dataset -> penerima kiriman aktif lain
    for j, i, n in aktif:
        for d in _dataset_kiriman(j, i):
            dipegang.setdefault(d.id, set()).add(n)
    datasets = _dataset_kiriman(r["jenis"], r["objek_id"])
    for n in set(penerima):
        u = sm.find_user(username=n)
        if u is None:
            continue
        buang = {f"{AWALAN_PERAN}{d.id}" for d in datasets if n not in dipegang.get(d.id, ())}
        if r["jenis"] == "dashboard" and n in lepas:
            buang.add(f"Bagikan dashboard {r['objek_id']}")
        if buang:
            u.roles = [x for x in u.roles if x.name not in buang]
    if r["jenis"] == "story":
        from sps_saya.bagikan import BAGI
        db.session.execute(delete(BAGI).where(BAGI.c.jenis == "story", BAGI.c.objek_id == r["objek_id"],
                                              BAGI.c.tipe == "orang", BAGI.c.nama.in_(lepas or [""])))
    db.session.commit()
    sps_audit.catat("kiriman", "Cabut kiriman", r["judul"], {"id": did}, user.username)


def daftar_terkirim(user) -> list[dict]:
    db = _db()
    q = select(DISTRIBUSI).order_by(DISTRIBUSI.c.id.desc()).limit(200)
    if not penyetuju(user):
        q = q.where(DISTRIBUSI.c.pengirim == user.username)
    baris = [dict(r) for r in db.session.execute(q).mappings()]
    for b in baris:
        b["penerima"] = [dict(r) for r in db.session.execute(
            select(PENERIMA).where(PENERIMA.c.distribusi_id == b["id"]).order_by(PENERIMA.c.username)).mappings()]
    return baris


def daftar_diterima(username: str) -> list[dict]:
    q = (select(DISTRIBUSI, PENERIMA.c.dibuka).join(PENERIMA, PENERIMA.c.distribusi_id == DISTRIBUSI.c.id)
         .where(PENERIMA.c.username == username, DISTRIBUSI.c.dicabut.is_(False))
         .order_by(DISTRIBUSI.c.id.desc()).limit(200))
    return [{**dict(r), "alamat": alamat(r["jenis"], r["objek_id"])} for r in _db().session.execute(q).mappings()]


def alamat(jenis: str, objek_id: int) -> str:
    return {"dashboard": f"/superset/dashboard/{objek_id}/", "chart": f"/explore/?slice_id={objek_id}",
            "dataset": f"/explore/?datasource_type=table&datasource_id={objek_id}",
            "story": f"/asisten/story/{objek_id}"}[jenis]


def tandai(username: str, objek_list: list[tuple[str, int]], unduh: bool) -> None:
    """Catat penerima membuka/mengunduh objek yang dikirim kepadanya. Tidak pernah menggagalkan permintaan."""
    try:
        db = _db()
        sekarang = datetime.now()
        p, d = PENERIMA.c, DISTRIBUSI.c
        for jenis, oid in objek_list:
            ids = [i for (i,) in db.session.execute(
                select(p.id).join(DISTRIBUSI, d.id == p.distribusi_id)
                .where(p.username == username, d.jenis == jenis, d.objek_id == oid, d.dicabut.is_(False)))]
            if not ids:
                continue
            if unduh:
                nilai = {"diunduh": func.coalesce(p.diunduh, sekarang), "jumlah_unduh": p.jumlah_unduh + 1}
            else:
                nilai = {"dibuka": func.coalesce(p.dibuka, sekarang), "dibuka_akhir": sekarang,
                         "jumlah_buka": p.jumlah_buka + 1}
            db.session.execute(update(PENERIMA).where(p.id.in_(ids)).values(**nilai))
        db.session.commit()
    except Exception:  # noqa: BLE001
        log.exception("ALDx kiriman: pelacakan gagal")
