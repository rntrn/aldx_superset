"""Simpan hasil alur ML sebagai dataset, nilai seluruh baris, dan latih ulang terjadwal.

Model dilatih dengan sampel (sesuai kotak Data), lalu SEMUA baris dataset dinilai per potongan dan ditulis ke
tabel engine `ml__<nama>_<kode>`. Dibaca sebagai pemiliknya, jadi izin dataset & aturan baris (RLS) berlaku.
Dataset hasil diberi aturan baris "sidik": hanya terlihat oleh pengguna dengan lingkup akses yang sama.
"""

from __future__ import annotations

import json
import logging
import uuid
from contextlib import closing
from datetime import datetime, timedelta, timezone

from sqlalchemy import Column, DateTime, Float, Integer, MetaData, String, Table, Text, insert, select, update

from sps_ml import alur
from sps_ml.model import Salah

log = logging.getLogger(__name__)

MAKS_SKOR, POTONGAN, MAKS_PER_PENGGUNA = 5_000_000, 50_000, 20
JADWAL = {"manual": None, "harian": timedelta(hours=20), "mingguan": timedelta(days=6, hours=20)}
NAMA_RLS = "ALDx ML (lingkup pembuat)"

_meta = MetaData()
TUGAS = Table(
    "sps_ml_tersimpan", _meta,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("nama", String(80)), Column("oleh", String(64)), Column("graf", Text), Column("jadwal", String(10)),
    Column("status", String(10)), Column("dataset_id", Integer), Column("tabel", String(160)),
    Column("baris", Integer), Column("ringkas", String(400)), Column("pesan", Text), Column("diperbarui", DateTime))


MUTU = Table("sps_ml_mutu", _meta, Column("id", Integer, primary_key=True, autoincrement=True), Column("tugas_id", Integer, index=True),
             Column("waktu", DateTime), Column("metrik", String(20)), Column("nilai", Float))
BATAS_TURUN = 0.05          # penurunan mutlak terhadap catatan sebelumnya yang dianggap memburuk (akurasi/R2 skala 0-1)


def catat_mutu(tugas_id: int, nama: str, metrik: str, nilai: float, oleh: str) -> str | None:
    """Catat mutu model tiap latih ulang (W41). Bila turun lebih dari BATAS_TURUN dari catatan sebelumnya: audit + kembalikan peringatan."""
    import sps_audit
    with _db().begin() as c:
        sebelum = c.execute(select(MUTU.c.nilai).where((MUTU.c.tugas_id == tugas_id) & (MUTU.c.metrik == metrik))
                            .order_by(MUTU.c.id.desc()).limit(1)).scalar()
        c.execute(insert(MUTU).values(tugas_id=tugas_id, waktu=_kini(), metrik=metrik, nilai=float(nilai)))
    if sebelum is not None and float(nilai) < float(sebelum) - BATAS_TURUN:
        pesan = f"Mutu model '{nama}' turun: {metrik} {sebelum:.3f} -> {float(nilai):.3f}. Periksa data terbaru sebelum dipakai."
        sps_audit.catat("data", "Mutu model turun", nama, {"metrik": metrik, "sebelum": float(sebelum), "sesudah": float(nilai)}, oleh=oleh)
        return pesan
    return None


def riwayat_mutu(tugas_id: int) -> list[dict]:
    with _db().connect() as c:
        return [{"waktu": r["waktu"].isoformat(sep=" ", timespec="minutes"), "metrik": r["metrik"], "nilai": r["nilai"]}
                for r in c.execute(select(MUTU).where(MUTU.c.tugas_id == tugas_id).order_by(MUTU.c.id)).mappings()]


def _kini() -> datetime:
    """Waktu disimpan sebagai UTC; peramban yang menampilkannya menurut zona pengguna."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _db():
    from superset import db
    _meta.create_all(bind=db.engine, checkfirst=True)
    return db.engine


def _satu(syarat) -> dict | None:
    with _db().connect() as c:
        r = c.execute(select(TUGAS).where(syarat)).mappings().first()
    return dict(r) if r else None


def milik(nomor: int, oleh: str) -> dict:
    r = _satu(TUGAS.c.id == int(nomor))
    if r is None or r["oleh"] != oleh:
        raise Salah("Hasil tersimpan tidak ditemukan.")
    return r


def ubah(nomor: int, **nilai) -> None:
    with _db().begin() as c:
        c.execute(update(TUGAS).where(TUGAS.c.id == nomor).values(**nilai))


def hapus(nomor: int) -> None:
    """Menghentikan jadwal & menghapus catatan. Dataset hasilnya dibiarkan (dihapus lewat menu Dataset)."""
    with _db().begin() as c:
        c.execute(TUGAS.delete().where(TUGAS.c.id == nomor))


def daftar(oleh: str) -> list[dict]:
    with _db().connect() as c:
        hasil = [dict(r) for r in c.execute(select(TUGAS).where(TUGAS.c.oleh == oleh).order_by(TUGAS.c.id.desc())).mappings()]
    for r in hasil:
        r.pop("graf")
        r["diperbarui"] = r["diperbarui"].isoformat(timespec="seconds") + "Z" if r["diperbarui"] else ""
    return hasil


def catat(graf, nama: str, jadwal: str, oleh: str) -> int:
    """Daftarkan permintaan simpan. Nama yang sama milik pengguna yang sama menimpa hasil lama."""
    alur.periksa(graf)
    nama = " ".join(nama.split())[:80]
    if not nama:
        raise Salah("Beri nama hasilnya.")
    if jadwal not in JADWAL:
        jadwal = "manual"
    if not any(n.get("jenis") in ("model", "klaster", "anomali") for n in graf["node"]):
        raise Salah("Alur belum punya Model, Kelompokkan, atau Cari anomali.")
    nilai = {"graf": json.dumps({"node": graf["node"], "sisi": graf["sisi"]}), "jadwal": jadwal, "status": "antre",
             "pesan": None, "diperbarui": _kini()}
    lama = _satu((TUGAS.c.oleh == oleh) & (TUGAS.c.nama == nama))
    if lama:
        ubah(lama["id"], **nilai)
        return lama["id"]
    if len(daftar(oleh)) >= MAKS_PER_PENGGUNA:
        raise Salah(f"Maksimal {MAKS_PER_PENGGUNA} hasil tersimpan per pengguna. Hapus yang tidak dipakai.")
    with _db().begin() as c:
        return c.execute(insert(TUGAS).values(nama=nama, oleh=oleh, **nilai)).inserted_primary_key[0]


def _potongan(t):
    """Seluruh baris dataset (dengan RLS pengguna saat ini), per potongan."""
    import pandas as pd

    kolom = [c.column_name for c in t.columns]
    sql = t.get_query_str({"columns": kolom, "metrics": None, "row_limit": MAKS_SKOR, "is_timeseries": False,
                           "filter": [], "from_dttm": None, "to_dttm": None, "extras": {}, "orderby": []})
    sql = sql.strip().rstrip(";")
    with t.database.get_raw_connection(catalog=t.catalog, schema=t.schema) as sambungan:
        # PostgreSQL: kursor di sisi server, agar jutaan baris tidak dimuat sekaligus ke memori.
        args = {"name": f"sps_ml_{uuid.uuid4().hex[:8]}"} if t.database.backend == "postgresql" else {}
        with closing(sambungan.cursor(**args)) as kursor:
            kursor.execute(sql)
            while True:
                baris = kursor.fetchmany(POTONGAN)
                if not baris:
                    return
                yield pd.DataFrame([tuple(b) for b in baris], columns=[d[0] for d in kursor.description])


def _daftarkan(tabel: str, nama: str, asal, tipe: dict, ds_id: int | None):
    from superset import db
    from superset.connectors.sqla.models import RowLevelSecurityFilter, SqlaTable, TableColumn
    from superset.utils.core import RowLevelSecurityFilterType

    from sps_engine import klien as K
    from sps_engine.ekstrak import _salin_akses, _tipe_superset, database_engine

    t = db.session.get(SqlaTable, ds_id) if ds_id else None
    if t is None:
        t = SqlaTable(table_name=tabel, schema=K.nama_db(), database=database_engine(), owners=list(asal.owners or []),
                      description=f"Hasil Lab ML '{nama}' dari '{asal.table_name}'. Diperbarui otomatis; jangan diubah.")
        db.session.add(t)
    baru = {k: _tipe_superset(v) for k, v in tipe.items()}
    for c in [c for c in t.columns if c.column_name not in baru and not c.expression]:
        t.columns.remove(c)                                   # alur diubah: kolom lama tidak ada lagi
    ada = {c.column_name: c for c in t.columns}
    for kolom, (jenis, waktu) in baru.items():
        c = ada.get(kolom)
        if c is None:
            t.columns.append(TableColumn(column_name=kolom, type=jenis, is_dttm=waktu, groupby=True, filterable=True))
        else:
            c.type, c.is_dttm = jenis, waktu
    db.session.flush()
    r = db.session.query(RowLevelSecurityFilter).filter_by(name=NAMA_RLS).one_or_none()
    if r is None:
        r = RowLevelSecurityFilter(name=NAMA_RLS, filter_type=RowLevelSecurityFilterType.BASE,
                                   clause="sidik = '{{ sps_sidik() }}'",
                                   description="Dibuat Lab ML: hasil model hanya terlihat oleh pengguna dengan "
                                               "lingkup akses sama dengan pembuatnya.")
        db.session.add(r)
    if t not in r.tables:
        r.tables.append(t)
    _salin_akses(asal, t)
    db.session.commit()
    return t


def proses(nomor: int) -> dict:
    """Latih dengan sampel lalu nilai seluruh baris. Harus dipanggil sebagai pemiliknya (override_user)."""
    import pandas as pd

    import sps_akses
    import sps_audit
    from sps_engine import klien as K, tabel as T
    from sps_ml.tampilan import _dataset, baca
    from sps_server import batas, penyimpanan

    r = _satu(TUGAS.c.id == nomor)
    if r is None:
        raise Salah("Hasil tersimpan sudah dihapus.")
    ubah(nomor, status="jalan", pesan=None, diperbarui=_kini())
    batas.periksa_kuota_engine(penyimpanan.nilai_semua())
    sumber, model = [], {}

    def ambil(dataset_id, maks):
        sumber.append(_dataset(dataset_id))
        return baca(sumber[-1], [], maks)

    alur.jalankan(json.loads(r["graf"]), ambil, model)
    if "nilai" not in model:
        raise Salah("Alur belum punya model yang bisa dipakai.")
    asal, sidik, jumlah = sumber[0], sps_akses.sidik_akses(), [0]

    def hasil():
        for df in _potongan(asal):
            tambahan = model["nilai"](df)
            df = df.rename(columns={c: T.nama_aman(c) for c in df.columns})
            for k, v in tambahan.items():
                df[f"ml_{k}" if k in df.columns else k] = v
            df["sidik"] = sidik
            jumlah[0] += len(df)
            yield df

    tabel = r["tabel"] or f"ml__{T.nama_aman(r['nama']).lower()[:40]}_{uuid.uuid4().hex[:8]}"
    k, nama_db = K.klien(), K.nama_db()
    k.perintah(f"CREATE DATABASE IF NOT EXISTS {nama_db}")
    baris, tipe = T.isi_penuh(k, nama_db, tabel, hasil(), [])
    ds = _daftarkan(tabel, r["nama"], asal, tipe, r["dataset_id"])
    utama = next((f"{k_} {v}" for k_, v in model["metrik"].items() if k_ in ("akurasi", "R2")), "")
    ringkas = f"{model['apa']} dari {asal.table_name}" + (f", {utama}" if utama else "") + (
        f" (dibatasi {MAKS_SKOR} baris)" if baris >= MAKS_SKOR else "")
    peringatan = None
    angka = next(((k_, v) for k_, v in model["metrik"].items() if k_ in ("akurasi", "R2") and isinstance(v, (int, float))), None)
    if angka:
        peringatan = catat_mutu(nomor, r["nama"], angka[0], angka[1], r["oleh"])
    if peringatan:
        ringkas = "PERINGATAN: " + peringatan + " " + ringkas
    ubah(nomor, status="selesai", dataset_id=ds.id, tabel=tabel, baris=baris, ringkas=ringkas[:400], pesan=None,
         diperbarui=_kini())
    sps_audit.catat("data", "Simpan hasil ML sebagai dataset", r["nama"], {"baris": baris, "tabel": tabel}, oleh=r["oleh"])
    return {"dataset_id": ds.id, "baris": baris}


def jalankan_sebagai_pemilik(nomor: int) -> None:
    from superset import db, security_manager as sm
    from superset.utils.core import override_user

    r = _satu(TUGAS.c.id == nomor)
    if r is None:
        return
    try:
        user = sm.find_user(username=r["oleh"])
        if user is None or not user.is_active:
            raise Salah(f"Akun '{r['oleh']}' tidak aktif.")
        with override_user(user):
            if not sm.can_access("can_write", "Dataset"):
                raise Salah("Peran pemilik tidak lagi boleh membuat dataset.")
            proses(nomor)
    except Exception as exc:  # noqa: BLE001 - kegagalan dicatat di daftar tersimpan
        db.session.rollback()
        log.warning("ALDx ML tersimpan %s gagal: %s", nomor, exc)
        ubah(nomor, status="gagal", pesan=(str(exc).splitlines() or ["gagal"])[0][:300], diperbarui=_kini())


def pulihkan_macet() -> int:
    """Status "jalan" yang tidak berubah lebih dari batas waktu tugas (3 jam) + 30 menit = prosesnya sudah mati."""
    with _db().begin() as c:
        return c.execute(update(TUGAS).where(TUGAS.c.status == "jalan", TUGAS.c.diperbarui < _kini() - timedelta(hours=3, minutes=30))
                         .values(status="gagal", pesan="Terputus sebelum selesai (server berhenti?). Jalankan lagi.")).rowcount


def jatuh_tempo() -> list[int]:
    try:
        pulihkan_macet()
    except Exception as exc:  # noqa: BLE001 - tidak boleh menghentikan jadwal lain
        log.warning("ALDx ML: pemulihan tugas macet gagal (%s)", exc)
    with _db().connect() as c:
        semua = c.execute(select(TUGAS.c.id, TUGAS.c.jadwal, TUGAS.c.diperbarui)).all()
    kini = _kini()
    return [i for i, j, w in semua if JADWAL.get(j) and (w is None or kini - w >= JADWAL[j])]
