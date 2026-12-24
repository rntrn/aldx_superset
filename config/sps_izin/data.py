"""Pemberian izin unduh (tabel sps_izin_unduh di database metadata) dan akses data unggahan."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, or_, select

PERAN_PENGATUR = "Pengatur Data"
JENIS = {"data": "Data (CSV, Excel, salin, kirim lewat langganan)",
         "tampilan": "Tampilan (gambar, PDF, PowerPoint, berkas .ald/.aldx)"}
MASA = {1: "1 hari", 7: "7 hari", 30: "30 hari", 0: "tanpa batas"}

# Izin Superset yang berarti "membawa keluar": hanya berlaku bila pengguna juga punya izin unduh.
IZIN_SUPERSET = {
    ("can_csv", "Superset"): "data",
    ("can_export_csv", "SQLLab"): "data",
    ("can_export_streaming_csv", "SQLLab"): "data",
    ("can_write", "ReportSchedule"): "data",
    ("can_export", "Chart"): "tampilan",
    ("can_export", "Dashboard"): "tampilan",
    ("can_export", "Dataset"): "tampilan",
    ("can_export", "SavedQuery"): "tampilan",
    ("can_export", "ImportExportRestApi"): "tampilan",
    ("can_export_as_example", "Dashboard"): "tampilan",
}
# Peran teknis: tidak dipilih sebagai tujuan berbagi data.
ROLE_BUKAN_TUJUAN = {"Admin", "Superadmin", "Public", "Penonton Sematan", "ALDs"}

_metadata = MetaData()
IZIN = Table(
    "sps_izin_unduh", _metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("user_id", Integer, index=True),          # salah satu: user_id atau peran
    Column("peran", String(64), index=True),
    Column("jenis", String(8), nullable=False),      # data | tampilan
    Column("alasan", String(250)),
    Column("status", String(12), nullable=False),    # menunggu | disetujui | ditolak | dicabut
    Column("dibuat", DateTime, nullable=False),
    Column("diputus_oleh", String(128)),
    Column("diputus", DateTime),
    Column("berlaku_sampai", DateTime),              # kosong = tanpa batas
)


_siap = False


def _db():
    global _siap
    from superset import db
    if not _siap:
        IZIN.create(db.engine, checkfirst=True)
        _siap = True
    return db


def _peran(user) -> set[str]:
    return {r.name for r in (getattr(user, "roles", None) or [])}


def pengatur(user) -> bool:
    return bool(_peran(user) & {"Admin", PERAN_PENGATUR})


def boleh(jenis: str, user=None) -> bool:
    """Bolehkah pengguna membawa keluar `jenis`? Gagal = tidak."""
    if user is None:
        from flask import g
        user = getattr(g, "user", None)
    if "Admin" in _peran(user):
        return True
    uid = getattr(user, "id", None)
    if not uid:
        return False
    return _db().session.execute(select(IZIN.c.id).where(
        IZIN.c.jenis == jenis, IZIN.c.status == "disetujui",
        or_(IZIN.c.user_id == uid, IZIN.c.peran.in_(_peran(user) or {""})),
        or_(IZIN.c.berlaku_sampai.is_(None), IZIN.c.berlaku_sampai > datetime.now())).limit(1)).first() is not None


def tolak(jenis: str) -> str | None:
    """Pesan penolakan bila pengguna yang sedang login tidak boleh mengunduh `jenis`."""
    return None if boleh(jenis) else f"Anda belum diizinkan mengunduh {jenis}. Minta izin di menu Izin unduh."


def _sampai(hari: int):
    if hari not in MASA:
        raise ValueError("Masa berlaku tidak dikenal.")
    return datetime.now() + timedelta(days=hari) if hari else None


def minta(user_id: int, jenis: str, alasan: str) -> None:
    if jenis not in JENIS:
        raise ValueError("Jenis izin tidak dikenal.")
    alasan = (alasan or "").strip()[:250]
    if not alasan:
        raise ValueError("Tulis alasannya.")
    db = _db()
    if db.session.execute(select(IZIN.c.id).where(IZIN.c.user_id == user_id, IZIN.c.jenis == jenis,
                                                  IZIN.c.status == "menunggu")).first():
        raise ValueError("Permintaan yang sama masih menunggu keputusan.")
    db.session.execute(IZIN.insert().values(user_id=user_id, jenis=jenis, alasan=alasan, status="menunggu",
                                            dibuat=datetime.now()))
    db.session.commit()


def beri(jenis: str, hari: int, oleh, user_id: int | None = None, peran: str | None = None) -> None:
    """Izin langsung (tanpa permintaan). Pengatur yang bukan Admin tidak boleh memberi dirinya sendiri."""
    if jenis not in JENIS or bool(user_id) == bool(peran):
        raise ValueError("Pilih jenis, dan satu pengguna atau satu role.")
    if "Admin" not in _peran(oleh):
        if user_id == oleh.id:
            raise ValueError("Tidak boleh memberi izin kepada diri sendiri.")
        if peran in _peran(oleh):
            raise ValueError("Anda juga anggota role itu; izin untuk role tersebut diberikan oleh Admin.")
    db = _db()
    db.session.execute(IZIN.insert().values(
        user_id=user_id, peran=peran, jenis=jenis, status="disetujui", dibuat=datetime.now(),
        diputus_oleh=oleh.username[:128], diputus=datetime.now(), berlaku_sampai=_sampai(hari)))
    db.session.commit()


def putuskan(iid: int, status: str, oleh, hari: int = 7) -> None:
    db = _db()
    r = db.session.execute(select(IZIN).where(IZIN.c.id == iid)).first()
    sah = {"menunggu": ("disetujui", "ditolak"), "disetujui": ("dicabut",)}
    if r is None or status not in sah.get(r.status, ()):
        raise ValueError("Permintaan itu sudah tidak bisa diubah.")
    if "Admin" not in _peran(oleh) and status == "disetujui" and r.user_id == oleh.id:
        raise ValueError("Tidak boleh menyetujui permintaan sendiri.")
    db.session.execute(IZIN.update().where(IZIN.c.id == iid).values(
        status=status, diputus_oleh=oleh.username[:128], diputus=datetime.now(),
        berlaku_sampai=_sampai(hari) if status == "disetujui" else r.berlaku_sampai))
    db.session.commit()


def daftar(user_id: int | None = None) -> list:
    q = select(IZIN).order_by(IZIN.c.status != "menunggu", IZIN.c.id.desc()).limit(300)
    if user_id is not None:
        q = q.where(IZIN.c.user_id == user_id)
    return list(_db().session.execute(q))


# --- Data unggahan: siapa boleh melihat ---------------------------------------
AWALAN_RLS = "ALDx berkas: "


def data_unggahan() -> list:
    """[(aturan RLS, dataset, {role yang boleh melihat})] untuk dataset hasil unggahan yang masih terkunci."""
    from superset import db
    from superset.connectors.sqla.models import RowLevelSecurityFilter
    hasil = []
    for r in db.session.query(RowLevelSecurityFilter).filter(RowLevelSecurityFilter.name.like(AWALAN_RLS + "%")):
        if r.tables:
            utama = next((t for t in r.tables if not t.table_name.startswith("ramalan__")), r.tables[0])
            hasil.append((r, utama, {x.name for x in r.roles} - {"Admin"}))
    return sorted(hasil, key=lambda h: h[0].id, reverse=True)


def data_sendiri(username: str) -> set[str]:
    """Izin dataset unggahan milik `username` (termasuk turunannya): pengunggah melihatnya sebelum dibagikan."""
    from superset import db
    from superset.connectors.sqla.models import RowLevelSecurityFilter
    akhiran = f"(khusus {username})"
    aturan = db.session.query(RowLevelSecurityFilter).filter(RowLevelSecurityFilter.name.like(AWALAN_RLS + "%"))
    return {t.perm for r in aturan if r.name.endswith(akhiran) for t in r.tables}


def bagikan_data(rls_id: int, nama_role: list[str]) -> str:
    """Samakan role yang boleh melihat sebuah data unggahan: dikecualikan dari RLS + akses dataset."""
    from superset import db, security_manager as sm
    cocok = next((h for h in data_unggahan() if h[0].id == rls_id), None)
    if cocok is None:
        raise ValueError("Data itu tidak ditemukan.")
    aturan, dataset, lama = cocok
    baru = set(nama_role)
    if baru & ROLE_BUKAN_TUJUAN or not all(sm.find_role(n) for n in baru):
        raise ValueError("Role tidak bisa dipilih.")
    for t in list(aturan.tables):        # termasuk dataset ramalan/tren turunannya
        pvm = sm.add_permission_view_menu("datasource_access", t.perm)
        for nama in baru - lama:
            sm.add_permission_role(sm.find_role(nama), pvm)
        for nama in lama - baru:
            role = sm.find_role(nama)
            if role:
                sm.del_permission_role(role, pvm)
    admin = sm.find_role("Admin")
    aturan.roles = [admin, *[sm.find_role(n) for n in sorted(baru)]]
    db.session.commit()
    return dataset.table_name
