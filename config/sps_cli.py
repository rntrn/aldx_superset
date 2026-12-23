"""Perintah aplikasi untuk `aldx` (scripts/aldx.ps1), dijalankan di dalam container web.

    python /app/pythonpath/sps_cli.py <perintah> [argumen]

Tidak pernah menampilkan atau menerima password (itu lewat scripts/atur-password.ps1 yang menanyakannya).
"""

from __future__ import annotations

import logging
import re
import sys

RAHASIA = re.compile(r"password|sandi|secret|rahasia|token|kunci_api|api_key", re.I)


class Keliru(ValueError):
    pass


def tabel(judul: list[str], baris: list[list]) -> None:
    isi = [["" if v is None else str(v) for v in b] for b in baris]
    lebar = [min(60, max([len(j)] + [len(b[i]) for b in isi])) for i, j in enumerate(judul)]
    cetak = lambda b: print("  ".join(v[:lebar[i]].ljust(lebar[i]) for i, v in enumerate(b)).rstrip())
    cetak(judul)
    cetak(["-" * n for n in lebar])
    for b in isi:
        cetak(b)
    print(f"({len(isi)} baris)")


def _pengguna(akun: str):
    from superset import security_manager as sm
    u = sm.find_user(username=akun) or sm.find_user(email=akun)
    if u is None:
        raise Keliru(f"Akun '{akun}' tidak ditemukan. Lihat: aldx pengguna-daftar")
    return u


def _sisa_pengelola(kecuali) -> int:
    from superset import db, security_manager as sm
    return sum(1 for u in db.session.query(sm.user_model).all()
               if u.id != kecuali.id and u.is_active and {r.name for r in u.roles} & {"Admin", "Superadmin"})


def pengguna_daftar(cari: str = "") -> None:
    from superset import db, security_manager as sm
    tabel(["Akun", "Nama", "Aktif", "Peran", "Login terakhir"],
          [[u.username, f"{u.first_name} {u.last_name}", "ya" if u.is_active else "TIDAK", ", ".join(r.name for r in u.roles),
            u.last_login.strftime("%Y-%m-%d %H:%M") if u.last_login else "-"]
           for u in db.session.query(sm.user_model).order_by(sm.user_model.username)
           if cari.lower() in f"{u.username} {u.first_name} {u.last_name}".lower()])


def pengguna_aktif(akun: str, ya: str) -> None:
    from superset import db
    u = _pengguna(akun)
    if ya != "1" and not _sisa_pengelola(u) and {r.name for r in u.roles} & {"Admin", "Superadmin"}:
        raise Keliru("Ini satu-satunya pengelola aktif; tidak dinonaktifkan.")
    u.active = ya == "1"
    db.session.commit()
    _audit("Aktifkan akun" if ya == "1" else "Nonaktifkan akun", akun)
    print(f"OK: {u.username} {'diaktifkan' if u.active else 'dinonaktifkan'}.")


def peran_daftar() -> None:
    from superset import security_manager as sm
    tabel(["Peran", "Jumlah izin"], [[r.name, len(r.permissions)] for r in sorted(sm.get_all_roles(), key=lambda r: r.name)])


def peran_ubah(akun: str, peran: str, aksi: str) -> None:
    from superset import db, security_manager as sm
    u, r = _pengguna(akun), sm.find_role(peran)
    if r is None:
        raise Keliru(f"Peran '{peran}' tidak ada. Lihat: aldx peran-daftar")
    if aksi == "beri":
        if r not in u.roles:
            u.roles.append(r)
    elif r in u.roles:
        if peran in ("Admin", "Superadmin") and not _sisa_pengelola(u):
            raise Keliru("Ini satu-satunya pengelola aktif; perannya tidak dicabut.")
        if len(u.roles) == 1:
            raise Keliru("Akun harus punya minimal satu peran.")
        u.roles.remove(r)
    db.session.commit()
    _audit(f"Peran {aksi}: {peran}", akun, "keamanan")
    print(f"OK: peran {u.username} = {', '.join(x.name for x in u.roles)}")


def _audit(aksi: str, objek: str, kelompok: str = "keamanan") -> None:
    import sps_audit
    sps_audit.catat(kelompok, aksi + " (baris perintah)", objek, oleh="aldx-cli")


def dataset_daftar(cari: str = "") -> None:
    from superset import db
    from superset.connectors.sqla.models import SqlaTable
    tabel(["ID", "Dataset", "Koneksi", "Pemilik"],
          [[t.id, t.table_name, t.database.database_name, ", ".join(o.username for o in t.owners)]
           for t in db.session.query(SqlaTable).order_by(SqlaTable.table_name) if cari.lower() in t.table_name.lower()])


def dashboard_daftar(cari: str = "") -> None:
    from superset import db
    from superset.models.dashboard import Dashboard
    tabel(["ID", "Judul", "Terbit", "Chart", "Diubah"],
          [[d.id, d.dashboard_title, "ya" if d.published else "draf", len(d.slices), d.changed_on.strftime("%Y-%m-%d")]
           for d in db.session.query(Dashboard).order_by(Dashboard.dashboard_title)
           if cari.lower() in (d.dashboard_title or "").lower()])


def chart_daftar(cari: str = "") -> None:
    from superset import db
    from superset.models.slice import Slice
    tabel(["ID", "Chart", "Jenis", "Diubah"],
          [[c.id, c.slice_name, c.viz_type, c.changed_on.strftime("%Y-%m-%d")]
           for c in db.session.query(Slice).order_by(Slice.slice_name) if cari.lower() in (c.slice_name or "").lower()])


def koneksi_daftar() -> None:
    from superset import db
    from superset.models.core import Database
    tabel(["ID", "Nama", "Jenis"], [[d.id, d.database_name, d.backend] for d in db.session.query(Database).order_by(Database.id)])


def koneksi_tes(nomor: str) -> None:
    from superset import db
    from superset.models.core import Database
    d = db.session.get(Database, int(nomor))
    if d is None:
        raise Keliru("Koneksi tidak ditemukan. Lihat: aldx koneksi-daftar")
    with d.get_raw_connection() as c:
        kursor = c.cursor()
        kursor.execute("SELECT 1")
        kursor.fetchall()
    print(f"OK: koneksi '{d.database_name}' menjawab.")


def statistik() -> None:
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import SqlaTable
    from superset.models.core import Database
    from superset.models.dashboard import Dashboard
    from superset.models.slice import Slice
    semua = db.session.query(sm.user_model)
    tabel(["Objek", "Jumlah"], [["Pengguna aktif", sum(1 for u in semua if u.is_active)],
                                ["Koneksi", db.session.query(Database).count()], ["Dataset", db.session.query(SqlaTable).count()],
                                ["Chart", db.session.query(Slice).count()], ["Dashboard", db.session.query(Dashboard).count()]])


def pengaturan_daftar(cari: str = "") -> None:
    from sps_server import penyimpanan, skema
    nilai = penyimpanan.nilai_semua()
    tabel(["Kunci", "Nilai", "Keterangan"],
          [[k, "(rahasia)" if RAHASIA.search(k) and nilai.get(k) else nilai.get(k), a.label] for k, a in sorted(skema.PETA.items())
           if cari.lower() in f"{k} {a.label}".lower()])


def pengaturan_ubah(kunci: str, nilai: str) -> None:
    from sps_server import penyimpanan
    if RAHASIA.search(kunci):
        raise Keliru("Pengaturan rahasia diubah lewat Pusat Kendali, bukan baris perintah.")
    berubah = penyimpanan.simpan({kunci: nilai}, "aldx-cli")
    _audit(f"Ubah pengaturan {kunci} = {nilai}", kunci)
    print("OK: diubah. Jalankan 'aldx terapkan' bila pengaturan bertanda 'Perlu diterapkan'." if berubah else "Tidak ada perubahan.")


def audit(batas: str = "30", cari: str = "") -> None:
    import sps_audit
    tabel(["Waktu (UTC)", "Oleh", "Aksi", "Objek"],
          [[r["waktu"], r["oleh"], r["aksi"], r["objek"]] for r in sps_audit.daftar(int(batas), cari=cari)])


def ekstrak_daftar() -> None:
    from sps_engine import ekstrak
    tabel(["ID", "Nama", "Status", "Baris"], [[e["id"], e["nama"], e.get("status"), e.get("baris_terakhir")] for e in ekstrak.daftar()])


def ekstrak_segarkan(nomor: str) -> None:
    from sps_engine import ekstrak, tugas
    ekstrak.ambil(int(nomor))
    tugas.segarkan.apply_async(args=[int(nomor), "manual"], queue="ekstrak")
    print("OK: penyegaran dikirim ke antrean.")


def ml_daftar() -> None:
    from sqlalchemy import select
    from sps_ml import simpan
    with simpan._db().connect() as c:
        rows = c.execute(select(simpan.TUGAS).order_by(simpan.TUGAS.c.id)).mappings().all()
    tabel(["ID", "Nama", "Pemilik", "Jadwal", "Status", "Baris"],
          [[r["id"], r["nama"], r["oleh"], r["jadwal"], r["status"], r["baris"]] for r in rows])


def ml_latih(nomor: str) -> None:
    from sps_ml import simpan, tugas
    if simpan._satu(simpan.TUGAS.c.id == int(nomor)) is None:
        raise Keliru("Tidak ditemukan. Lihat: aldx ml-daftar")
    simpan.ubah(int(nomor), status="antre", pesan=None)
    tugas.kirim(int(nomor))
    print("OK: latih ulang dikirim ke antrean.")


def cache_kosongkan() -> None:
    from superset.extensions import cache_manager
    for c in (cache_manager.cache, cache_manager.data_cache):
        c.clear()
    print("OK: cache chart dikosongkan.")


def antrean() -> None:
    from superset.extensions import celery_app
    aktif = celery_app.control.inspect(timeout=5).active() or {}
    tabel(["Pekerja", "Tugas berjalan"], [[w, ", ".join(t["name"] for t in daftar) or "-"] for w, daftar in aktif.items()])


PERINTAH = {f.__name__.replace("_", "-"): f for f in (
    pengguna_daftar, pengguna_aktif, peran_daftar, peran_ubah, dataset_daftar, dashboard_daftar, chart_daftar, koneksi_daftar,
    koneksi_tes, statistik, pengaturan_daftar, pengaturan_ubah, audit, ekstrak_daftar, ekstrak_segarkan, ml_daftar, ml_latih,
    cache_kosongkan, antrean)}


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in PERINTAH:
        print("Perintah tidak dikenal. Pakai: aldx bantuan", file=sys.stderr)
        return 2
    logging.disable(logging.WARNING)
    from superset.app import create_app
    with create_app().app_context():
        try:
            PERINTAH[argv[0]](*argv[1:])
        except TypeError:
            print(f"Argumen kurang atau berlebih. Pakai: aldx bantuan {argv[0]}", file=sys.stderr)
            return 2
        except Exception as exc:  # noqa: BLE001 - pesan singkat, bukan jejak galat
            print("GAGAL: " + (str(exc).splitlines() or [type(exc).__name__])[0][:300], file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
