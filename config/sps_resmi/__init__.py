"""Dataset dan metrik resmi (D10, D11; W21): satu definisi untuk satu angka, dengan pemilik, versi, dan persetujuan.

    - Dataset resmi: tanda di Katalog; ditandai Admin atau pemilik dataset; punya pemilik yang bertanggung jawab.
    - Metrik resmi: metrik dataset (SqlMetric) yang ditandai resmi punya versi (v1, v2, ...), pemilik, dan riwayat rumus.
      Mengubah rumus atau menghapus metrik resmi LEWAT MANA PUN (editor dataset, API, impor) DITOLAK dan otomatis menjadi usulan
      yang menunjukkan angka sebelum dan sesudah. Pemilik metrik (atau Admin) menyetujui atau menolak di halaman Metrik resmi;
      pengusul tidak bisa menyetujui usulannya sendiri kecuali ia Admin dan pemilik tak ada. Persetujuan menaikkan versi.
Semua keputusan tercatat di jejak audit.
"""
from __future__ import annotations

import contextvars
import json
import logging
from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, Text, delete, event, insert, select, update

log = logging.getLogger(__name__)
_meta = MetaData()
DATASET = Table("sps_dataset_resmi", _meta, Column("dataset_id", Integer, primary_key=True), Column("pemilik", String(128)),
                Column("oleh", String(128)), Column("waktu", DateTime))
METRIK = Table("sps_metrik_resmi", _meta, Column("metrik_id", Integer, primary_key=True), Column("dataset_id", Integer, index=True),
               Column("nama", String(250)), Column("versi", Integer, default=1), Column("pemilik", String(128)),
               Column("rumus", Text), Column("waktu", DateTime))
VERSI = Table("sps_metrik_versi", _meta, Column("id", Integer, primary_key=True, autoincrement=True), Column("metrik_id", Integer, index=True),
              Column("versi", Integer), Column("rumus", Text), Column("oleh", String(128)), Column("waktu", DateTime), Column("catatan", Text))
USULAN = Table("sps_metrik_usulan", _meta, Column("id", Integer, primary_key=True, autoincrement=True), Column("metrik_id", Integer, index=True),
               Column("rumus_lama", Text), Column("rumus_baru", Text), Column("oleh", String(128)), Column("waktu", DateTime),
               Column("status", String(12), default="menunggu"), Column("pemutus", String(128)), Column("diputus", DateTime),
               Column("catatan", Text), Column("sebelum", String(60)), Column("sesudah", String(60)))
_siap = False
_izin_ubah = contextvars.ContextVar("sps_resmi_izin", default=False)


class DilarangResmi(ValueError):
    """Metrik resmi tidak boleh diubah langsung."""


def _mesin():
    from superset import db
    global _siap
    if not _siap:
        _meta.create_all(bind=db.engine, checkfirst=True)
        _siap = True
    return db.engine


def _audit(aksi: str, objek: str, rincian: dict | None, oleh: str) -> None:
    try:
        import sps_audit
        sps_audit.catat("keamanan", aksi, objek, rincian, oleh)
    except Exception:  # noqa: BLE001
        pass


# --- Dataset resmi ------------------------------------------------------------------------------------
def boleh_kelola(dataset, user) -> bool:
    from superset import security_manager as sm
    return bool(sm.is_admin() or (user is not None and user in (dataset.owners or [])))


def tandai_dataset(dataset_id: int, pemilik: str, oleh: str) -> None:
    with _mesin().begin() as c:
        c.execute(delete(DATASET).where(DATASET.c.dataset_id == dataset_id))
        c.execute(insert(DATASET).values(dataset_id=dataset_id, pemilik=pemilik, oleh=oleh, waktu=datetime.now()))
    _audit("Dataset ditandai resmi", f"#{dataset_id}", {"pemilik": pemilik}, oleh)


def cabut_dataset(dataset_id: int, oleh: str) -> None:
    with _mesin().begin() as c:
        c.execute(delete(DATASET).where(DATASET.c.dataset_id == dataset_id))
    _audit("Tanda dataset resmi dicabut", f"#{dataset_id}", None, oleh)


def dataset_resmi() -> dict[int, dict]:
    try:
        with _mesin().connect() as c:
            return {r["dataset_id"]: dict(r) for r in c.execute(select(DATASET)).mappings()}
    except Exception:  # noqa: BLE001 - tabel belum ada
        return {}


# --- Metrik resmi -------------------------------------------------------------------------------------
def resmi_dari(metrik_id: int) -> dict | None:
    if metrik_id is None:
        return None
    with _mesin().connect() as c:
        r = c.execute(select(METRIK).where(METRIK.c.metrik_id == metrik_id)).mappings().first()
    return dict(r) if r else None


def tandai_metrik(metrik, pemilik: str, oleh: str) -> dict:
    """Jadikan `metrik` (SqlMetric) resmi v1 (atau pindah pemilik bila sudah resmi)."""
    from sps_ai import alat
    if not pemilik:
        raise alat.InputSalah("Sebut pemilik metrik resmi.")
    ada = resmi_dari(metrik.id)
    with _mesin().begin() as c:
        if ada:
            c.execute(update(METRIK).where(METRIK.c.metrik_id == metrik.id).values(pemilik=pemilik))
        else:
            c.execute(insert(METRIK).values(metrik_id=metrik.id, dataset_id=metrik.table_id, nama=metrik.metric_name, versi=1,
                                            pemilik=pemilik, rumus=metrik.expression, waktu=datetime.now()))
            c.execute(insert(VERSI).values(metrik_id=metrik.id, versi=1, rumus=metrik.expression, oleh=oleh, waktu=datetime.now(),
                                           catatan="ditandai resmi"))
    _audit("Metrik ditandai resmi", f"{metrik.metric_name} (#{metrik.id})", {"pemilik": pemilik}, oleh)
    return resmi_dari(metrik.id)


def _angka(dataset, rumus: str) -> str:
    """Nilai total metrik dengan `rumus` pada seluruh dataset, sebagai teks (untuk ditunjukkan sebelum/sesudah)."""
    try:
        qo = {"columns": [], "metrics": [{"expressionType": "SQL", "sqlExpression": rumus, "label": "nilai"}], "is_timeseries": False,
              "row_limit": 1, "granularity": None, "from_dttm": None, "to_dttm": None, "filter": [], "extras": {}, "orderby": []}
        df = dataset.query(qo).df
        v = df["nilai"].iloc[0]
        return f"{v:,.2f}".rstrip("0").rstrip(".") if isinstance(v, (int, float)) or hasattr(v, "item") else str(v)
    except Exception as exc:  # noqa: BLE001 - rumus baru boleh salah; itu justru informasi bagi pemilik
        return "galat: " + str(exc).split("\n")[0][:50]


def lengkapi_angka() -> None:
    """Isi angka sebelum/sesudah usulan yang menunggu (dihitung di luar flush sesi, jadi tidak di dalam penjaga)."""
    from superset import db
    from superset.connectors.sqla.models import SqlMetric
    with _mesin().connect() as c:
        kosong = [dict(u) for u in c.execute(select(USULAN).where((USULAN.c.status == "menunggu") & (USULAN.c.sebelum.is_(None)))).mappings()]
    for u in kosong:
        m = db.session.get(SqlMetric, u["metrik_id"])
        if m is None:
            continue
        s, d = _angka(m.table, u["rumus_lama"]), _angka(m.table, u["rumus_baru"])
        with _mesin().begin() as c:
            c.execute(update(USULAN).where(USULAN.c.id == u["id"]).values(sebelum=s, sesudah=d))


def usul(metrik, rumus_baru: str, oleh: str, hitung: bool = True) -> int:
    """Buat usulan perubahan rumus metrik resmi. Dipakai juga otomatis saat ada upaya ubah langsung (hitung=False: angkanya menyusul)."""
    resmi = resmi_dari(metrik.id)
    lama = resmi["rumus"] if resmi else metrik.expression
    sebelum = sesudah = None
    if hitung:
        sebelum, sesudah = _angka(metrik.table, lama), _angka(metrik.table, rumus_baru)
    with _mesin().begin() as c:
        nomor = c.execute(insert(USULAN).values(metrik_id=metrik.id, rumus_lama=lama, rumus_baru=rumus_baru, oleh=oleh, waktu=datetime.now(),
                                                status="menunggu", sebelum=sebelum, sesudah=sesudah)).inserted_primary_key[0]
    _audit("Usulan ubah metrik resmi", f"{metrik.metric_name} (#{metrik.id})", {"usulan": nomor}, oleh)
    return nomor


def boleh_putuskan(usulan: dict, resmi: dict, user, admin: bool) -> bool:
    if user is None:
        return False
    if user.username == resmi["pemilik"]:
        return True
    if admin:
        return user.username != usulan["oleh"] or not resmi["pemilik"]       # Admin tidak menyetujui usulannya sendiri
    return False


def setujui(nomor: int, pemutus: str) -> dict:
    from superset import db
    from superset.connectors.sqla.models import SqlMetric
    from sps_ai import alat
    with _mesin().connect() as c:
        u = c.execute(select(USULAN).where(USULAN.c.id == nomor)).mappings().first()
    if u is None or u["status"] != "menunggu":
        raise alat.InputSalah("Usulan tidak ada atau sudah diputuskan.")
    m = db.session.get(SqlMetric, u["metrik_id"])
    resmi = resmi_dari(u["metrik_id"])
    if m is None or resmi is None:
        raise alat.InputSalah("Metrik tidak ditemukan atau tidak lagi resmi.")
    token = _izin_ubah.set(True)
    try:
        m.expression = u["rumus_baru"]
        db.session.commit()
    finally:
        _izin_ubah.reset(token)
    versi = int(resmi["versi"]) + 1
    with _mesin().begin() as c:
        c.execute(update(METRIK).where(METRIK.c.metrik_id == m.id).values(versi=versi, rumus=u["rumus_baru"], waktu=datetime.now()))
        c.execute(insert(VERSI).values(metrik_id=m.id, versi=versi, rumus=u["rumus_baru"], oleh=pemutus, waktu=datetime.now(),
                                       catatan=f"usulan #{nomor} oleh {u['oleh']}"))
        c.execute(update(USULAN).where(USULAN.c.id == nomor).values(status="disetujui", pemutus=pemutus, diputus=datetime.now()))
    _audit("Perubahan metrik resmi disetujui", f"{m.metric_name} (#{m.id})", {"usulan": nomor, "versi": versi}, pemutus)
    return {"versi": versi}


def tolak(nomor: int, pemutus: str, catatan: str = "") -> None:
    with _mesin().begin() as c:
        c.execute(update(USULAN).where((USULAN.c.id == nomor) & (USULAN.c.status == "menunggu"))
                  .values(status="ditolak", pemutus=pemutus, diputus=datetime.now(), catatan=catatan[:500]))
    _audit("Perubahan metrik resmi ditolak", f"usulan #{nomor}", {"catatan": catatan[:100]}, pemutus)


def cabut_metrik(metrik_id: int, oleh: str) -> None:
    with _mesin().begin() as c:
        c.execute(delete(METRIK).where(METRIK.c.metrik_id == metrik_id))
    _audit("Tanda metrik resmi dicabut", f"#{metrik_id}", None, oleh)


def daftar_metrik() -> list[dict]:
    from superset import db
    from superset.connectors.sqla.models import SqlaTable
    from superset.models.slice import Slice
    nama = {t.id: t.table_name for t in db.session.query(SqlaTable.id, SqlaTable.table_name)}
    with _mesin().connect() as c:
        baris = [dict(r) for r in c.execute(select(METRIK).order_by(METRIK.c.dataset_id, METRIK.c.nama)).mappings()]
    pakai: dict[int, int] = {}
    for b in baris:
        n = 0
        for s in db.session.query(Slice.params).filter(Slice.datasource_id == b["dataset_id"], Slice.datasource_type == "table"):
            if f'"{b["nama"]}"' in (s[0] or ""):
                n += 1
        pakai[b["metrik_id"]] = n
    return [{**b, "dataset": nama.get(b["dataset_id"], f"#{b['dataset_id']}"), "dipakai": pakai[b["metrik_id"]],
             "waktu": b["waktu"].isoformat(sep=" ", timespec="minutes") if b["waktu"] else ""} for b in baris]


def daftar_usulan(status: str = "menunggu") -> list[dict]:
    if status == "menunggu":
        try:
            lengkapi_angka()
        except Exception:  # noqa: BLE001
            log.exception("angka usulan metrik gagal dihitung")
    with _mesin().connect() as c:
        q = select(USULAN).order_by(USULAN.c.id.desc()).limit(100)
        if status:
            q = q.where(USULAN.c.status == status)
        return [{**r, "waktu": r["waktu"].isoformat(sep=" ", timespec="minutes") if r["waktu"] else ""} for r in c.execute(q).mappings()]


def riwayat(metrik_id: int) -> list[dict]:
    with _mesin().connect() as c:
        return [dict(r) for r in c.execute(select(VERSI).where(VERSI.c.metrik_id == metrik_id).order_by(VERSI.c.versi.desc())).mappings()]


# --- Penjaga: metrik resmi tidak bisa diubah/dihapus langsung -----------------------------------------
def _nama_pengguna() -> str:
    try:
        from flask import g
        return getattr(getattr(g, "user", None), "username", None) or "sistem"
    except RuntimeError:
        return "sistem"


def _sebelum_ubah(mapper, koneksi, metrik) -> None:
    if _izin_ubah.get():
        return
    from sqlalchemy.orm import attributes
    h = attributes.get_history(metrik, "expression")
    if not h.has_changes():
        return
    resmi = resmi_dari(metrik.id)
    if resmi is None:
        return
    if (metrik.expression or "").strip() == (resmi["rumus"] or "").strip():
        return
    nomor = usul(metrik, metrik.expression, _nama_pengguna(), hitung=False)
    raise DilarangResmi(f"Metrik resmi '{metrik.metric_name}' tidak bisa diubah langsung. Usulan perubahan #{nomor} dibuat; "
                        f"pemilik ({resmi['pemilik']}) menyetujuinya di halaman Metrik resmi.")


def _sebelum_hapus(mapper, koneksi, metrik) -> None:
    if _izin_ubah.get():
        return
    resmi = resmi_dari(metrik.id)
    if resmi is not None:
        raise DilarangResmi(f"Metrik resmi '{metrik.metric_name}' tidak bisa dihapus. Cabut tanda resminya dulu di halaman Metrik resmi.")


def pasang(app) -> None:
    from superset.connectors.sqla.models import SqlMetric
    event.listen(SqlMetric, "before_update", _sebelum_ubah)
    event.listen(SqlMetric, "before_delete", _sebelum_hapus)
    from sps_resmi.tampilan import bp
    app.register_blueprint(bp)
