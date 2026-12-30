"""Penyamaran kolom pribadi menurut peran (K09) dan pewarisan aturan baris ke dataset baru (S18).

PENYAMARAN
    Admin menandai kolom sebuah dataset sebagai pribadi (halaman Akses › Kolom pribadi): `samar` (****1234, empat
    karakter terakhir) atau `sembunyi` (selalu "(disembunyikan)"), plus daftar peran yang BOLEH melihat isi aslinya.
    Admin selalu boleh. Semua orang lain, termasuk pengguna tanpa peran, tamu sematan, dan tugas tanpa pengguna,
    hanya melihat nilai samaran. Cara kerjanya: `TableColumn.get_sqla_col` mengembalikan ekspresi samaran dan bukan kolom
    aslinya untuk pengguna yang tidak berhak, jadi samarannya dihitung di database dan nilai asli TIDAK pernah sampai ke
    peramban, cache, ekspor, maupun jawaban AI. Kunci cache ikut memuat status samaran per pengguna.
    Batas yang jujur: SQL Lab membaca tabel fisik langsung. Jangan beri akses SQL Lab ke peran yang dimaksudkan hanya
    melihat samaran. Metrik berekspresi SQL mentah (mis. COUNT(DISTINCT npwp)) tidak disamarkan; itu agregat, bukan baris.

PEWARISAN ATURAN BARIS
    Dataset BARU (kueri tersimpan, SQL Lab, hubungkan data, ekstrak) dari tabel yang sudah punya aturan baris pada dataset lain
    otomatis dimasukkan ke aturan yang sama. Dataset virtual membaca tabel yang disebut di SQL-nya. Hasilnya tercatat di jejak audit.
"""
from __future__ import annotations

import json
import logging
import time
from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, Text, delete, event, insert, select

log = logging.getLogger(__name__)

_meta = MetaData()
KOLOM = Table("sps_kolom_pribadi", _meta,
              Column("id", Integer, primary_key=True, autoincrement=True), Column("dataset_id", Integer, index=True),
              Column("kolom", String(250)), Column("mode", String(12)), Column("boleh", Text), Column("dibuat", DateTime),
              Column("oleh", String(128)))
MODE = {"samar": "Samarkan (****1234)", "sembunyi": "Sembunyikan"}
DIALEK_RIGHT = {"postgresql", "mysql", "mssql", "clickhouse", "clickhousedb", "redshift", "mariadb", "starrocks", "doris"}
TEKS_SEMBUNYI = "(disembunyikan)"
SIMPAN_DETIK = 15

_tembolok: dict = {"waktu": 0.0, "data": {}}
_siap = False


def _mesin():
    from superset import db
    global _siap
    if not _siap:
        _meta.create_all(bind=db.engine, checkfirst=True)
        _siap = True
    return db.engine


def aturan(segarkan: bool = False) -> dict[int, dict[str, dict]]:
    """{dataset_id: {kolom: {mode, boleh:[peran]}}}, disimpan di memori beberapa detik."""
    if not segarkan and time.monotonic() - _tembolok["waktu"] < SIMPAN_DETIK:
        return _tembolok["data"]
    data: dict = {}
    with _mesin().connect() as c:
        for r in c.execute(select(KOLOM)).mappings():
            data.setdefault(r["dataset_id"], {})[r["kolom"]] = {"id": r["id"], "mode": r["mode"], "boleh": json.loads(r["boleh"] or "[]")}
    _tembolok.update(waktu=time.monotonic(), data=data)
    return data


def daftar() -> list[dict]:
    from superset import db
    from superset.connectors.sqla.models import SqlaTable
    nama = {t.id: t.table_name for t in db.session.query(SqlaTable.id, SqlaTable.table_name)}
    with _mesin().connect() as c:
        return [{**r, "dataset": nama.get(r["dataset_id"], f"#{r['dataset_id']}"), "boleh": json.loads(r["boleh"] or "[]"),
                 "dibuat": r["dibuat"].isoformat(sep=" ", timespec="minutes") if r["dibuat"] else ""}
                for r in c.execute(select(KOLOM).order_by(KOLOM.c.dataset_id, KOLOM.c.kolom)).mappings()]


def tambah(dataset_id: int, kolom: str, mode: str, boleh: list[str], oleh: str) -> None:
    from superset import db
    from superset.connectors.sqla.models import SqlaTable
    from sps_ai import alat
    t = db.session.get(SqlaTable, int(dataset_id))
    if t is None or kolom not in {c.column_name for c in t.columns}:
        raise alat.InputSalah("Dataset atau kolom tidak ditemukan.")
    if mode not in MODE:
        raise alat.InputSalah("Mode harus samar atau sembunyi.")
    bersih = sorted({b.strip() for b in boleh if b and b.strip()})
    with _mesin().begin() as c:
        c.execute(delete(KOLOM).where((KOLOM.c.dataset_id == t.id) & (KOLOM.c.kolom == kolom)))
        c.execute(insert(KOLOM).values(dataset_id=t.id, kolom=kolom, mode=mode, boleh=json.dumps(bersih), dibuat=datetime.now(), oleh=oleh))
    aturan(True)
    import sps_audit
    sps_audit.catat("keamanan", "Kolom pribadi disamarkan", f"{t.table_name}.{kolom}", {"mode": mode, "boleh": bersih}, oleh)


def hapus(nomor: int, oleh: str) -> None:
    with _mesin().begin() as c:
        r = c.execute(select(KOLOM).where(KOLOM.c.id == int(nomor))).mappings().first()
        c.execute(delete(KOLOM).where(KOLOM.c.id == int(nomor)))
    aturan(True)
    if r:
        import sps_audit
        sps_audit.catat("keamanan", "Penyamaran kolom dicabut", f"#{r['dataset_id']}.{r['kolom']}", None, oleh)


def boleh_lihat(ketentuan: dict, pengguna=None) -> bool:
    """Admin dan peran yang disebut melihat nilai asli. Tanpa pengguna (tugas latar, tamu): samaran."""
    from flask import g
    from superset import security_manager as sm
    try:
        u = pengguna if pengguna is not None else getattr(g, "user", None)
    except RuntimeError:                                  # di luar konteks aplikasi: tanpa pengguna = samaran
        u = None
    if u is None or getattr(u, "is_anonymous", True):
        return False
    try:
        if sm.is_admin():
            return True
    except Exception:  # noqa: BLE001 - di luar permintaan: tidak ada admin implisit
        pass
    if any(r.name in ("Admin", "Superadmin") for r in getattr(u, "roles", []) or []):
        return True
    return bool({r.name for r in getattr(u, "roles", []) or []} & set(ketentuan["boleh"]))


def ekspresi_samar(basis, mode: str, dialek: str):
    import sqlalchemy as sa
    if mode == "sembunyi":
        return sa.literal(TEKS_SEMBUNYI)
    teks = sa.cast(basis, sa.String)
    if dialek in DIALEK_RIGHT:
        return sa.func.concat("****", sa.func.right(teks, 4))
    return sa.literal("****")


def sidik(dataset_id) -> str:
    """Untuk kunci cache: kolom yang disamarkan bagi pengguna ini pada dataset itu ('' bila tidak ada)."""
    ada = aturan().get(dataset_id)
    if not ada:
        return ""
    return ",".join(sorted(k for k, a in ada.items() if not boleh_lihat(a)))


def pasang(app) -> None:
    """FLASK_APP_MUTATOR: bungkus TableColumn.get_sqla_col dan daftarkan pewarisan aturan baris."""
    from superset.connectors.sqla.models import SqlaTable, TableColumn
    from superset.models.helpers import ExploreMixin
    if getattr(TableColumn.get_sqla_col, "_sps_samar", False):
        return

    def samarkan(kolom_tabel, kolom, label, database):
        """Ganti `kolom` dengan ekspresi samaran bila pengguna ini tidak berhak melihat isi aslinya."""
        try:
            ketentuan = aturan().get(getattr(kolom_tabel, "table_id", None), {}).get(kolom_tabel.column_name)
            if ketentuan and not boleh_lihat(ketentuan):
                basis = getattr(kolom, "element", kolom)
                samar = ekspresi_samar(basis, ketentuan["mode"], database.get_dialect().name)
                return database.make_sqla_column_compatible(samar, label or kolom_tabel.column_name)
        except Exception as exc:  # noqa: BLE001 - jangan jatuh ke nilai asli diam-diam: tolak kueri
            log.error("ALDx samar: gagal menyamarkan %s (%s)", getattr(kolom_tabel, "column_name", "?"), exc)
            raise
        return kolom

    asli_kolom = TableColumn.get_sqla_col

    def get_sqla_col(self, label=None, template_processor=None):
        return samarkan(self, asli_kolom(self, label, template_processor), label, self.database)

    get_sqla_col._sps_samar = True
    TableColumn.get_sqla_col = get_sqla_col

    asli_konversi = ExploreMixin.convert_tbl_column_to_sqla_col      # jalur utama Superset untuk kolom biasa, filter, dan pengelompokan

    def convert_tbl_column_to_sqla_col(self, tbl_column, label=None, template_processor=None):
        kolom = asli_konversi(self, tbl_column, label, template_processor)
        return samarkan(tbl_column, kolom, label, self.database) if hasattr(tbl_column, "table_id") else kolom

    ExploreMixin.convert_tbl_column_to_sqla_col = convert_tbl_column_to_sqla_col
    from sqlalchemy.orm import Session
    from sps_samar import warisan
    event.listen(SqlaTable, "after_insert", warisan.setelah_dataset_dibuat)
    event.listen(Session, "after_commit", warisan.sesudah_commit)
    event.listen(Session, "after_rollback", warisan.sesudah_rollback)
