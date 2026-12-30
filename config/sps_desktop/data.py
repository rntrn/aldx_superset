"""Tabel sps_desktop (metadb) dan aturan pendaftaran, token, serta persetujuan."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from difflib import SequenceMatcher
from datetime import datetime, timedelta

from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, func, select

MAKS_MENUNGGU = 30          # seluruh server
MAKS_PER_ALAMAT = 5         # per alamat IP per jam
UMUR_TOKEN = timedelta(days=30)
# Disetujui = boleh mengunggah: akun yang dipautkan mendapat peran ini, dan kehilangannya saat tidak ada lagi
# komputer yang disetujui. Izin lain tetap dari perannya sendiri; data unggahan dikunci ke pengunggah (RLS).
PERAN_ALDS = "ALDs"
IZIN_PERAN = (("can_write", "Dataset"), ("can_write", "Chart"), ("can_write", "Dashboard"))
_NAMA = re.compile(r"^[A-Za-z0-9._@-]{1,64}$")

_meta = MetaData()
PERANGKAT = Table("sps_desktop", _meta,
                  Column("id", String(32), primary_key=True), Column("username", String(64)),
                  Column("nama", String(256)), Column("surel", String(256)), Column("perangkat", String(128)),
                  Column("alamat", String(64)), Column("kunci_hash", String(64)), Column("status", String(16)),
                  Column("user_id", Integer), Column("token_hash", String(64), index=True),
                  Column("token_habis", DateTime), Column("dibuat", DateTime), Column("diputus_oleh", String(128)))


class Penuh(ValueError):
    """Terlalu banyak permintaan menunggu."""


def _db():
    from superset import db
    PERANGKAT.create(bind=db.engine, checkfirst=True)
    return db


def _hash(teks: str) -> str:
    return hashlib.sha256(teks.encode()).hexdigest()


def _teks(v, maks: int) -> str:
    return "".join(c for c in str(v or "") if c.isprintable())[:maks]


APLIKASI = ("ALDs", "ALDm", "Alira")                              # aplikasi pendamping yang dikenal kontrak sambungan


def daftar_baru(d: dict, alamat: str) -> tuple[str, str]:
    """Catat permintaan. Tidak membuat akun atau hak apa pun sebelum disetujui Admin."""
    username = str(d.get("username") or "")
    if not _NAMA.match(username):
        raise ValueError("Nama pengguna tidak sah.")
    aplikasi = str(d.get("aplikasi") or "ALDs")                  # X1: Alira mengenalkan diri sebagai dirinya sendiri
    if aplikasi not in APLIKASI:
        raise ValueError("Nama aplikasi tidak dikenal.")
    db = _db()
    jumlah = select(func.count()).select_from(PERANGKAT)
    sejam = datetime.now() - timedelta(hours=1)
    if (db.session.execute(jumlah.where(PERANGKAT.c.status == "menunggu")).scalar() >= MAKS_MENUNGGU
            or db.session.execute(jumlah.where(PERANGKAT.c.alamat == alamat, PERANGKAT.c.dibuat > sejam)).scalar()
            >= MAKS_PER_ALAMAT):
        raise Penuh("Terlalu banyak permintaan. Hubungi admin atau coba lagi nanti.")
    pid, kunci = secrets.token_hex(16), secrets.token_urlsafe(32)
    db.session.execute(PERANGKAT.insert().values(
        id=pid, username=username, kunci_hash=_hash(kunci), status="menunggu", alamat=alamat[:64],
        nama=_teks(f"{d.get('first_name') or ''} {d.get('last_name') or ''}".strip(), 256),
        surel=_teks(d.get("email"), 256), perangkat=_teks(f"[{aplikasi}] {d.get('perangkat') or ''}".strip(), 128), dibuat=datetime.now()))
    db.session.commit()
    return pid, kunci


def _baku(teks) -> str:
    return " ".join(str(teks or "").lower().split())


def mirip(r, pengguna: list) -> list[tuple[int, object, str]]:
    """Akun ALDx yang mirip dengan pemohon: [(skor, akun, alasan)], paling mirip dulu.

    Isian pemohon tidak diverifikasi, jadi ini hanya bantuan memilih; keputusan tetap di Admin."""
    surel, nama_akun, nama = _baku(r.surel), _baku(r.username), _baku(r.nama)
    hasil = []
    for u in pengguna:
        lain = _baku(u.username)
        lengkap = _baku(f"{u.first_name or ''} {u.last_name or ''}")
        alasan = []
        skor = 0
        if surel and surel == _baku(u.email):
            alasan.append("surel sama")
            skor += 100
        if nama_akun == lain:
            alasan.append("nama pengguna sama")
            skor += 80
        elif SequenceMatcher(None, nama_akun, lain).ratio() >= 0.8:
            alasan.append("nama pengguna mirip")
            skor += 30
        if nama and nama == lengkap:
            alasan.append("nama lengkap sama")
            skor += 50
        elif nama and SequenceMatcher(None, nama, lengkap).ratio() >= 0.8:
            alasan.append("nama lengkap mirip")
            skor += 25
        if skor:
            hasil.append((skor, u, ", ".join(alasan)))
    return sorted(hasil, key=lambda x: (-x[0], x[1].username.lower()))[:3]


def satu(pid: str):
    return _db().session.execute(select(PERANGKAT).where(PERANGKAT.c.id == pid)).first()


def semua() -> list:
    return list(_db().session.execute(select(PERANGKAT).order_by(PERANGKAT.c.dibuat.desc()).limit(200)))


def _ubah(pid: str, **nilai) -> None:
    db = _db()
    db.session.execute(PERANGKAT.update().where(PERANGKAT.c.id == pid).values(**nilai))
    db.session.commit()


def status(pid: str, kunci: str) -> dict | None:
    """Status untuk pemegang kunci. Bila disetujui, token baru diterbitkan (yang lama mati)."""
    r = satu(pid)
    if r is None or not hmac.compare_digest(r.kunci_hash, _hash(kunci)):
        return None
    if r.status != "disetujui":
        return {"status": r.status}
    token = secrets.token_urlsafe(32)
    _ubah(pid, token_hash=_hash(token), token_habis=datetime.now() + UMUR_TOKEN)
    return {"status": r.status, "token": token}


def pemilik_token(token: str):
    """Baris perangkat untuk token yang masih berlaku, atau None."""
    r = _db().session.execute(select(PERANGKAT).where(PERANGKAT.c.token_hash == _hash(token))).first()
    if r is None or r.status != "disetujui" or r.token_habis is None or r.token_habis < datetime.now():
        return None
    return r


def atur_peran(user_id: int) -> None:
    """Samakan peran ALDs akun dengan keadaan sambungannya."""
    from superset import security_manager as sm

    akun = sm.get_user_by_id(user_id)
    if akun is None:
        return
    tersambung = _db().session.execute(select(func.count()).select_from(PERANGKAT).where(
        PERANGKAT.c.user_id == user_id, PERANGKAT.c.status == "disetujui")).scalar()
    peran = sm.find_role(PERAN_ALDS)
    if tersambung:
        peran = peran or sm.add_role(PERAN_ALDS)
        for izin, menu in IZIN_PERAN:
            sm.add_permission_role(peran, sm.add_permission_view_menu(izin, menu))
        if peran not in akun.roles:
            akun.roles.append(peran)
            sm.update_user(akun)
    elif peran in akun.roles:
        akun.roles.remove(peran)
        sm.update_user(akun)


def putuskan(pid: str, status_baru: str, oleh: str, user_id: int | None = None) -> None:
    if status_baru not in ("disetujui", "ditolak", "dicabut"):
        raise ValueError("Tindakan tidak dikenal.")
    if status_baru == "disetujui" and not user_id:
        raise ValueError("Pilih pengguna ALDx yang dipautkan.")
    lama = satu(pid)
    baru = user_id if status_baru == "disetujui" else None
    _ubah(pid, status=status_baru, diputus_oleh=oleh[:128], user_id=baru, token_hash=None, token_habis=None)
    for uid in {lama.user_id if lama else None, baru} - {None}:
        atur_peran(uid)
