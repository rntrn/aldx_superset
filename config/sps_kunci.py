"""Penguncian akun setelah salah password berulang (K4).

Aturan (Pusat Kendali › Pengaturan › Gateway & keamanan):
    keamanan.login_maks_gagal   salah password berturut-turut sebelum dikunci (bawaan 5; 0 = mati)
    keamanan.login_kunci_menit  lama terkunci (bawaan 15 menit)

Berlaku untuk akun lokal (email) DAN login LDAP (username jaringan). Selama terkunci, password yang benar pun ditolak.
Login berhasil = hitungan kembali 0. Kunci habis sendiri, dibuka Admin di Pusat Kendali › Riwayat,
atau darurat lewat scripts\\buka-kunci.ps1 (mis. Superadmin satu-satunya terkunci).

Orang lain tidak boleh mengunci akun Anda dari jauh (S20), jadi hitungannya per akun DAN alamat:
  1. Kunci per (akun, alamat): salah `maks` kali dari satu alamat mengunci akun itu hanya untuk alamat tersebut.
  2. Perlambatan bertahap: mulai salah ke-3 dari satu alamat, jawaban ditunda 1, 2, lalu 4 detik (tidak lebih).
  3. Alamat dikenal: alamat yang pernah berhasil masuk (60 hari terakhir, maksimum 10 per akun) TIDAK ikut terkunci oleh
     serangan dari alamat lain. Bila salah dari BANYAK alamat mencapai 3 x `maks`, akun dikunci hanya untuk alamat
     yang belum dikenal, dan kejadiannya dicatat sebagai "Akun diserang dari banyak alamat" (kelompok keamanan; terlihat
     di Kesiapan produksi).

Tabel sps_kunci_login (hitungan seluruh alamat), sps_kunci_alamat (per akun+alamat), sps_alamat_dikenal.
Setiap kejadian dicatat di jejak audit (sps_audit, kelompok "login").
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, delete, insert, select, update

import sps_audit

log = logging.getLogger(__name__)

_meta = MetaData()
KUNCI = Table("sps_kunci_login", _meta,
              Column("username", String(128), primary_key=True),
              Column("gagal", Integer, default=0),
              Column("terakhir_gagal", DateTime),
              Column("kunci_sampai", DateTime))

ALAMAT = Table("sps_kunci_alamat", _meta,
               Column("username", String(128), primary_key=True), Column("alamat", String(64), primary_key=True),
               Column("gagal", Integer, default=0), Column("terakhir_gagal", DateTime), Column("kunci_sampai", DateTime))
DIKENAL = Table("sps_alamat_dikenal", _meta,
                Column("username", String(128), primary_key=True), Column("alamat", String(64), primary_key=True),
                Column("terakhir", DateTime))

JENDELA_MENIT = 60          # salah password lebih lama dari ini tidak dihitung lagi
KALI_DARI_BANYAK_ALAMAT = 3    # salah dari seluruh alamat sebanyak ini x `maks` = dikunci untuk alamat yang belum dikenal
HARI_DIKENAL, MAKS_DIKENAL, TUNDA_MAKS_DETIK = 60, 10, 4


def _alamat_ini() -> str:
    return sps_audit._alamat()


def tunda_detik(gagal_beruntun: int) -> float:
    """Perlambatan bertahap: salah ke-3 -> 1 dtk, ke-4 -> 2 dtk, ke-5 dst -> 4 dtk."""
    return 0.0 if gagal_beruntun < 3 else float(min(2 ** (gagal_beruntun - 3), TUNDA_MAKS_DETIK))


def dikenal(username: str, alamat: str, c=None) -> bool:
    if not alamat:
        return False
    sql = select(DIKENAL.c.terakhir).where((DIKENAL.c.username == _kunci(username)) & (DIKENAL.c.alamat == alamat))
    if c is not None:
        r = c.execute(sql).scalar()
    else:
        with _engine().connect() as c2:
            r = c2.execute(sql).scalar()
    return bool(r and r > datetime.now() - timedelta(days=HARI_DIKENAL))


def _engine():
    from sps_server import penyimpanan
    return penyimpanan.engine()


def pastikan_tabel() -> None:
    _meta.create_all(bind=_engine(), checkfirst=True)


def _aturan() -> tuple[int, int]:
    from sps_server import penyimpanan
    atur = penyimpanan.nilai_semua()
    return int(atur.get("keamanan.login_maks_gagal", 5)), int(atur.get("keamanan.login_kunci_menit", 15))


def _kunci(username: str) -> str:
    return (username or "").strip().lower()[:128]


def terkunci_sampai(username: str, alamat: str | None = None) -> datetime | None:
    """Waktu kunci berakhir untuk (akun, alamat ini), atau None bila boleh mencoba login."""
    u, a, sekarang = _kunci(username), _alamat_ini() if alamat is None else alamat, datetime.now()
    try:
        with _engine().connect() as c:
            pasangan = c.execute(select(ALAMAT.c.kunci_sampai).where((ALAMAT.c.username == u) & (ALAMAT.c.alamat == a))).scalar()
            seluruh = c.execute(select(KUNCI.c.kunci_sampai).where(KUNCI.c.username == u)).scalar()
            kenal = dikenal(u, a, c)
    except Exception as exc:  # noqa: BLE001 - tabel belum ada / database sibuk: jangan halangi login
        log.warning("ALDx kunci: tidak terbaca (%s)", exc)
        return None
    if pasangan and pasangan > sekarang:
        return pasangan
    if seluruh and seluruh > sekarang and not kenal:
        return seluruh
    return None


def gagal(username: str, jalur: str) -> datetime | None:
    """Catat satu salah password. Kembalikan waktu kunci berakhir bila (akun, alamat ini) baru saja dikunci."""
    import time
    maks, menit = _aturan()
    u, a, sekarang = _kunci(username), _alamat_ini(), datetime.now()
    sps_audit.catat("login", f"Login gagal ({jalur})", u, oleh=u)
    if maks <= 0 or not u:
        return None
    sampai, hitung, banyak = None, 0, False
    try:
        with _engine().begin() as c:
            # Bersihkan catatan lama tanpa kunci aktif (mis. tebakan username acak) agar tabel tidak membengkak.
            for T in (KUNCI, ALAMAT):
                c.execute(delete(T).where((T.c.terakhir_gagal < sekarang - timedelta(days=1))
                                          & ((T.c.kunci_sampai.is_(None)) | (T.c.kunci_sampai < sekarang))))
            # 1) per (akun, alamat)
            r = c.execute(select(ALAMAT).where((ALAMAT.c.username == u) & (ALAMAT.c.alamat == a))).mappings().first()
            hitung = 1
            if r and r["terakhir_gagal"] and r["terakhir_gagal"] > sekarang - timedelta(minutes=JENDELA_MENIT):
                hitung = (r["gagal"] or 0) + 1
            sampai = sekarang + timedelta(minutes=menit) if hitung >= maks else None
            nilai = dict(gagal=0 if sampai else hitung, terakhir_gagal=sekarang, kunci_sampai=sampai)
            if r:
                c.execute(update(ALAMAT).where((ALAMAT.c.username == u) & (ALAMAT.c.alamat == a)).values(**nilai))
            else:
                c.execute(insert(ALAMAT).values(username=u, alamat=a, **nilai))
            # 2) seluruh alamat: serangan dari banyak tempat mengunci akun hanya bagi alamat yang belum dikenal
            k = c.execute(select(KUNCI).where(KUNCI.c.username == u)).mappings().first()
            semua = 1
            if k and k["terakhir_gagal"] and k["terakhir_gagal"] > sekarang - timedelta(minutes=JENDELA_MENIT):
                semua = (k["gagal"] or 0) + 1
            kunci_akun = sekarang + timedelta(minutes=menit) if semua >= maks * KALI_DARI_BANYAK_ALAMAT else None
            banyak = kunci_akun is not None and not (k and k["kunci_sampai"] and k["kunci_sampai"] > sekarang)
            nilai_k = dict(gagal=0 if kunci_akun else semua, terakhir_gagal=sekarang, kunci_sampai=kunci_akun)
            if k:
                c.execute(update(KUNCI).where(KUNCI.c.username == u).values(**nilai_k))
            else:
                c.execute(insert(KUNCI).values(username=u, **nilai_k))
    except Exception as exc:  # noqa: BLE001
        log.warning("ALDx kunci: gagal mencatat (%s)", exc)
        return None
    if banyak:
        log.warning("ALDx login %s: diserang dari banyak alamat; dikunci untuk alamat yang belum dikenal", u)
        sps_audit.catat("keamanan", "Akun diserang dari banyak alamat", u, {"salah": maks * KALI_DARI_BANYAK_ALAMAT}, oleh=u)
    if sampai:
        log.warning("ALDx login %s: DIKUNCI dari %s sampai %s (%d kali salah)", u, a or "-", sampai, hitung)
        sps_audit.catat("login", "Akun dikunci", u, {"sampai": f"{sampai:%Y-%m-%d %H:%M}", "salah": hitung, "alamat": a}, oleh=u)
    elif (jeda := tunda_detik(hitung)) > 0:
        time.sleep(jeda)                                    # perlambatan bertahap, paling lama TUNDA_MAKS_DETIK
    return sampai


def berhasil(username: str) -> None:
    u, a, sekarang = _kunci(username), _alamat_ini(), datetime.now()
    sps_audit.catat("login", "Login berhasil", u, oleh=u)
    try:
        with _engine().begin() as c:
            c.execute(delete(KUNCI).where(KUNCI.c.username == u))
            c.execute(delete(ALAMAT).where((ALAMAT.c.username == u) & (ALAMAT.c.alamat == a)))
            if a:
                if c.execute(update(DIKENAL).where((DIKENAL.c.username == u) & (DIKENAL.c.alamat == a))
                             .values(terakhir=sekarang)).rowcount == 0:
                    c.execute(insert(DIKENAL).values(username=u, alamat=a, terakhir=sekarang))
                lama = [r[0] for r in c.execute(select(DIKENAL.c.alamat).where(DIKENAL.c.username == u)
                                                .order_by(DIKENAL.c.terakhir.desc()).offset(MAKS_DIKENAL))]
                if lama:
                    c.execute(delete(DIKENAL).where((DIKENAL.c.username == u) & (DIKENAL.c.alamat.in_(lama))))
    except Exception as exc:  # noqa: BLE001
        log.warning("ALDx kunci: gagal mereset (%s)", exc)


def daftar_terkunci() -> list[dict]:
    sekarang = datetime.now()
    with _engine().connect() as c:
        akun = c.execute(select(KUNCI).where(KUNCI.c.kunci_sampai > sekarang)).mappings().all()
        pasangan = c.execute(select(ALAMAT).where(ALAMAT.c.kunci_sampai > sekarang)).mappings().all()
    hasil = [{"username": r["username"], "sampai": f"{r['kunci_sampai']:%Y-%m-%d %H:%M}", "alamat": r["alamat"] or "",
              "_t": r["kunci_sampai"]} for r in pasangan]
    hasil += [{"username": r["username"], "sampai": f"{r['kunci_sampai']:%Y-%m-%d %H:%M}", "alamat": "(semua alamat yang belum dikenal)",
               "_t": r["kunci_sampai"]} for r in akun]
    hasil.sort(key=lambda x: x["_t"], reverse=True)
    for x in hasil:
        del x["_t"]
    return hasil


def buka(username: str, oleh: str) -> None:
    u = _kunci(username)
    with _engine().begin() as c:
        c.execute(delete(KUNCI).where(KUNCI.c.username == u))
        c.execute(delete(ALAMAT).where(ALAMAT.c.username == u))
    sps_audit.catat("login", "Kunci akun dibuka", u, oleh=oleh)


def pesan(sampai: datetime) -> str:
    return (f"Akun dikunci sementara karena terlalu banyak salah password. "
            f"Coba lagi pukul {sampai:%H:%M}, atau minta Admin membukanya.")


if __name__ == "__main__":
    # Darurat (scripts\buka-kunci.ps1): python sps_kunci.py            -> daftar akun terkunci
    #                                   python sps_kunci.py <username> -> buka kunci akun itu
    import sys

    from superset.app import create_app
    with create_app().app_context():
        pastikan_tabel()
        if len(sys.argv) > 1:
            buka(sys.argv[1], "skrip buka-kunci")
            print(f"Kunci akun '{sys.argv[1]}' dibuka.")
        terkunci = daftar_terkunci()
        print("Akun terkunci: " + (", ".join(f"{x['username']} dari {x['alamat'] or '-'} (s.d. {x['sampai']})" for x in terkunci) or "tidak ada"))
