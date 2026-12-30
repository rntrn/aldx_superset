"""Dataset baru mewarisi aturan baris tabel sumbernya (S18).

Dataset baru dari tabel yang sudah punya aturan baris pada dataset lain dimasukkan ke aturan yang sama. Pemasangan dilakukan
SETELAH commit (kolom dataset sudah ada) lewat SQL inti pada koneksi sendiri, dan sebuah aturan DILEWATI bila klausanya menyebut kolom yang tidak ada di dataset baru
(mis. hasil Persiapan data yang sengaja membuang kolom itu; Persiapan data memetakan aturannya sendiri). Hasilnya terlihat
di halaman Akses: dataset berkolom wilayah tanpa aturan ditandai merah."""
from __future__ import annotations

import logging
import re

log = logging.getLogger(__name__)
_JINJA = re.compile(r"\{\{.*?\}\}|\{%.*?%\}", re.S)


def tabel_sumber(dataset) -> set[tuple[str | None, str]]:
    """Tabel yang dibaca dataset: dirinya sendiri (fisik) atau tabel yang disebut di SQL-nya (virtual). (schema, tabel)."""
    sql = (getattr(dataset, "sql", None) or "").strip()
    if not sql:
        return {(dataset.schema or None, dataset.table_name)}
    import sqlglot
    from sqlglot import exp
    try:
        pohon = sqlglot.parse(_JINJA.sub("1", sql))
    except Exception:  # noqa: BLE001 - SQL tak terbaca: tidak bisa menyimpulkan sumber
        return set()
    hasil = set()
    for p in pohon:
        if p is None:
            continue
        cte = {c.alias_or_name for c in p.find_all(exp.CTE)}
        for t in p.find_all(exp.Table):
            if t.name and t.name not in cte:
                hasil.add((t.db or None, t.name))
    return hasil


def kolom_klausa(klausa: str) -> set[str] | None:
    """Nama kolom (huruf kecil) yang disebut klausa aturan baris; None bila tak terbaca."""
    import sqlglot
    from sqlglot import exp
    try:
        return {c.name.lower() for c in sqlglot.parse_one(_JINJA.sub("1", f"SELECT 1 WHERE {klausa}")).find_all(exp.Column)}
    except Exception:  # noqa: BLE001
        return None


def _inti(koneksi, d: dict) -> list[int]:
    """Pasang aturan baris tabel sumber ke dataset baru `d` memakai SQL inti (di luar sesi ORM yang baru commit)."""
    from sqlalchemy import insert, select
    from superset.connectors.sqla.models import RLSFilterTables as A, SqlaTable, TableColumn
    from superset.connectors.sqla.models import RowLevelSecurityFilter as R
    t, k, f = SqlaTable.__table__, TableColumn.__table__, R.__table__
    if koneksi.execute(select(t.c.id).where(t.c.id == d["id"])).first() is None:
        return []
    ada = {n.lower() for (n,) in koneksi.execute(select(k.c.column_name).where(k.c.table_id == d["id"]))}
    sudah = {x for (x,) in koneksi.execute(select(A.c.rls_filter_id).where(A.c.table_id == d["id"]))}
    kandidat: dict[int, str] = {}
    for skema, nama in tabel_sumber_dari(d):
        q = select(t.c.id).where((t.c.database_id == d["database_id"]) & (t.c.table_name == nama) & (t.c.id != d["id"])
                                 & ((t.c.sql.is_(None)) | (t.c.sql == "")))
        if skema:
            q = q.where(t.c.schema == skema)
        for (lain,) in koneksi.execute(q).fetchall():
            for fid, klausa in koneksi.execute(select(f.c.id, f.c.clause).join(A, A.c.rls_filter_id == f.c.id).where(A.c.table_id == lain)):
                kandidat[fid] = klausa or ""
    dipasang = []
    for fid, klausa in kandidat.items():
        if fid in sudah:
            continue
        perlu = kolom_klausa(klausa)
        if perlu is not None and ada and not perlu <= ada:
            log.info("ALDx RLS: aturan #%s dilewati untuk %s (kolom %s tidak ada)", fid, d["table_name"], sorted(perlu - ada))
            continue
        koneksi.execute(insert(A).values(rls_filter_id=fid, table_id=d["id"]))
        dipasang.append(fid)
    return dipasang


def tabel_sumber_dari(d: dict) -> set[tuple[str | None, str]]:
    import types
    return tabel_sumber(types.SimpleNamespace(sql=d["sql"], schema=d["schema"], table_name=d["table_name"]))


def setelah_dataset_dibuat(mapper, koneksi, dataset) -> None:
    """after_insert SqlaTable: catat ciri dataset; pemasangan setelah commit (kolom dataset sudah terisi)."""
    from sqlalchemy.orm import object_session
    sesi = object_session(dataset)
    if sesi is not None and dataset.database_id:
        sesi.info.setdefault("sps_warisan", []).append({"id": dataset.id, "database_id": dataset.database_id, "schema": dataset.schema,
                                                       "table_name": dataset.table_name, "sql": dataset.sql})


def sesudah_rollback(sesi) -> None:
    sesi.info.pop("sps_warisan", None)


def sesudah_commit(sesi) -> None:
    baru = sesi.info.pop("sps_warisan", None)
    if not baru:
        return
    from superset import db
    for d in baru:
        try:
            with db.engine.begin() as c:
                dipasang = _inti(c, d)
            if dipasang:
                log.info("ALDx RLS: dataset %s mewarisi %d aturan baris", d["table_name"], len(dipasang))
                try:
                    import sps_audit
                    sps_audit.catat("keamanan", "Dataset baru mewarisi aturan baris", d["table_name"], {"aturan": dipasang}, "sistem")
                except Exception:  # noqa: BLE001
                    pass
        except Exception as exc:  # noqa: BLE001 - tidak boleh menggagalkan pembuatan dataset
            log.warning("ALDx RLS: pewarisan aturan untuk %s gagal (%s)", d.get("table_name", "?"), exc)
