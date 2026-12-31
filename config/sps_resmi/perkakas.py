"""Perkakas pakai-ulang: Set (V09/W30), Parameter dashboard (V05), Rantai ekstrak berurutan (D13/W32), Jejak kolom (D12/W34).

Set        daftar nilai bernama untuk satu kolom, dipakai di banyak chart: filter Studio {"field": "kd_cabang", "op": "IN", "nilai": {"set": "<nama>"}}.
Parameter  nilai yang disimpan per dashboard dan bisa digeser pembaca; dashboard dibuka dengan ?<nama>=<nilai> (dibaca {{ url_param('nama') }}).
Rantai     ekstrak disegarkan berurutan; bila satu gagal, langkah sesudahnya dilewati (ketergantungan) dan dicatat.
"""
from __future__ import annotations

import json
import re
from datetime import datetime

from sqlalchemy import Column, DateTime, Float, Integer, MetaData, String, Table, Text, delete, insert, select, update

_meta = MetaData()
SET = Table("sps_set", _meta, Column("nama", String(80), primary_key=True), Column("kolom", String(250)), Column("nilai", Text),
            Column("pemilik", String(128)), Column("diubah", DateTime))
PARAMETER = Table("sps_parameter", _meta, Column("dashboard_id", Integer, primary_key=True), Column("nama", String(40), primary_key=True),
                  Column("label", String(80)), Column("minimum", Float), Column("maksimum", Float), Column("langkah", Float),
                  Column("nilai", Float), Column("pemilik", String(128)))
RANTAI = Table("sps_rantai", _meta, Column("id", Integer, primary_key=True, autoincrement=True), Column("nama", String(80)), Column("langkah", Text),
               Column("jadwal", String(10)), Column("pemilik", String(128)), Column("terakhir", DateTime), Column("hasil", Text))
_NAMA = re.compile(r"^[A-Za-z][A-Za-z0-9_]{1,39}$")
MAKS_SET = 5000
JADWAL = {"manual": None, "harian": 20 * 3600, "mingguan": (6 * 24 + 20) * 3600}
_siap = False


def _mesin():
    global _siap
    from superset import db
    if not _siap:
        _meta.create_all(bind=db.engine, checkfirst=True)
        _siap = True
    return db.engine


def _salah(pesan: str):
    from sps_ai import alat
    raise alat.InputSalah(pesan)


# --- Set -----------------------------------------------------------------------------------------------
def simpan_set(nama: str, kolom: str, nilai: list, pemilik: str) -> None:
    if not _NAMA.match(nama or ""):
        _salah("Nama set: huruf, angka, garis bawah; 2-40 karakter, diawali huruf.")
    bersih = list(dict.fromkeys(str(v).strip() for v in nilai if str(v).strip()))
    if not bersih:
        _salah("Set kosong.")
    if len(bersih) > MAKS_SET:
        _salah(f"Set terlalu besar (maks. {MAKS_SET} nilai).")
    with _mesin().begin() as c:
        ada = c.execute(select(SET.c.pemilik).where(SET.c.nama == nama)).scalar()
        if ada and ada != pemilik:
            _salah("Set itu milik orang lain.")
        c.execute(delete(SET).where(SET.c.nama == nama))
        c.execute(insert(SET).values(nama=nama, kolom=kolom[:250], nilai=json.dumps(bersih, ensure_ascii=False), pemilik=pemilik, diubah=datetime.now()))


def ambil_set(nama: str) -> dict | None:
    with _mesin().connect() as c:
        r = c.execute(select(SET).where(SET.c.nama == nama)).mappings().first()
    return {**r, "nilai": json.loads(r["nilai"])} if r else None


def daftar_set() -> list[dict]:
    with _mesin().connect() as c:
        return [{"nama": r["nama"], "kolom": r["kolom"], "jumlah": len(json.loads(r["nilai"])), "pemilik": r["pemilik"]}
                for r in c.execute(select(SET).order_by(SET.c.nama)).mappings()]


def hapus_set(nama: str, oleh: str, admin: bool) -> None:
    with _mesin().begin() as c:
        c.execute(delete(SET).where((SET.c.nama == nama) & ((SET.c.pemilik == oleh) | admin)))


def pecah_set(nilai):
    """Dipakai filter Studio: {"set": nama} -> daftar nilainya; selain itu dikembalikan apa adanya."""
    if isinstance(nilai, dict) and "set" in nilai:
        s = ambil_set(str(nilai["set"]))
        if s is None:
            _salah(f"Set '{nilai['set']}' tidak ada.")
        return s["nilai"]
    return nilai


# --- Parameter dashboard ---------------------------------------------------------------------------------
def simpan_parameter(dashboard_id: int, nama: str, label: str, minimum: float, maksimum: float, langkah: float, nilai: float, pemilik: str) -> None:
    if not _NAMA.match(nama or ""):
        _salah("Nama parameter: huruf, angka, garis bawah.")
    if not minimum < maksimum or langkah <= 0 or not minimum <= nilai <= maksimum:
        _salah("Rentang parameter tidak masuk akal (minimum < nilai < maksimum, langkah > 0).")
    with _mesin().begin() as c:
        c.execute(delete(PARAMETER).where((PARAMETER.c.dashboard_id == dashboard_id) & (PARAMETER.c.nama == nama)))
        c.execute(insert(PARAMETER).values(dashboard_id=dashboard_id, nama=nama, label=(label or nama)[:80], minimum=minimum, maksimum=maksimum,
                                           langkah=langkah, nilai=nilai, pemilik=pemilik))


def daftar_parameter(dashboard_id: int) -> list[dict]:
    with _mesin().connect() as c:
        return [dict(r) for r in c.execute(select(PARAMETER).where(PARAMETER.c.dashboard_id == dashboard_id).order_by(PARAMETER.c.nama)).mappings()]


def hapus_parameter(dashboard_id: int, nama: str) -> None:
    with _mesin().begin() as c:
        c.execute(delete(PARAMETER).where((PARAMETER.c.dashboard_id == dashboard_id) & (PARAMETER.c.nama == nama)))


def alamat_dashboard(dashboard_id: int, nilai: dict[str, float]) -> str:
    """URL dashboard dengan nilai parameter (dibatasi ke rentangnya; nama tak dikenal dibuang)."""
    from urllib.parse import urlencode
    ada = {p["nama"]: p for p in daftar_parameter(dashboard_id)}
    q = {}
    for k, v in nilai.items():
        p = ada.get(k)
        if p is not None:
            q[k] = f"{min(max(float(v), p['minimum']), p['maksimum']):g}"
    return f"/superset/dashboard/{dashboard_id}/" + ("?" + urlencode(q) if q else "")


PANEL_ID, PANEL_BARIS = "MARKDOWN-spsparam", "ROW-spsparam"


def pasang_panel(dashboard_id: int) -> dict:
    """Tambah kotak teks di bagian atas dashboard berisi tautan ke halaman penggeser parameter (idempoten). Superset tidak punya
    tempat bagi komponen buatan sendiri; tautan membuka penggeser, lalu dashboard dimuat ulang dengan nilai baru."""
    from superset import db
    from superset.models.dashboard import Dashboard
    if not daftar_parameter(dashboard_id):
        _salah("Dashboard ini belum punya parameter; buat parameter dulu.")
    dash = db.session.get(Dashboard, dashboard_id)
    if dash is None:
        _salah("Dashboard tidak ada.")
    pos = json.loads(dash.position_json or "{}")
    if "GRID_ID" not in pos:
        _salah("Susunan dashboard ini tidak dikenali (tanpa GRID_ID).")
    nama = ", ".join(p["label"] for p in daftar_parameter(dashboard_id))
    kode = f"**Parameter:** {nama}. [Ubah dengan penggeser](/metrik/parameter/{dashboard_id})"
    pos[PANEL_ID] = {"type": "MARKDOWN", "id": PANEL_ID, "children": [], "parents": ["ROOT_ID", "GRID_ID", PANEL_BARIS],
                     "meta": {"width": 12, "height": 12, "code": kode}}
    pos[PANEL_BARIS] = {"type": "ROW", "id": PANEL_BARIS, "children": [PANEL_ID], "parents": ["ROOT_ID", "GRID_ID"],
                        "meta": {"background": "BACKGROUND_TRANSPARENT"}}
    anak = [i for i in pos["GRID_ID"].get("children", []) if i != PANEL_BARIS]
    pos["GRID_ID"]["children"] = [PANEL_BARIS, *anak]
    dash.position_json = json.dumps(pos)
    db.session.commit()
    return {"id": dashboard_id, "terpasang": True}


def cabut_panel(dashboard_id: int) -> dict:
    from superset import db
    from superset.models.dashboard import Dashboard
    dash = db.session.get(Dashboard, dashboard_id)
    if dash is None:
        _salah("Dashboard tidak ada.")
    pos = json.loads(dash.position_json or "{}")
    pos.pop(PANEL_ID, None)
    pos.pop(PANEL_BARIS, None)
    if "GRID_ID" in pos:
        pos["GRID_ID"]["children"] = [i for i in pos["GRID_ID"].get("children", []) if i != PANEL_BARIS]
    dash.position_json = json.dumps(pos)
    db.session.commit()
    return {"id": dashboard_id, "terpasang": False}


# --- Rantai ekstrak ------------------------------------------------------------------------------------------
def urutkan_langkah(langkah: list[int], butuh: dict[int, set[int]]) -> list[int]:
    """Urutan topologis yang stabil: langkah yang menjadi sumber langkah lain dijalankan lebih dulu (persiapan berantai, D13).
    `butuh[i]` = ekstrak yang harus selesai sebelum i. Ketergantungan melingkar ditolak. Yang tak saling bergantung menjaga urutan awal."""
    sisa = list(dict.fromkeys(langkah))
    ada = set(sisa)
    hasil: list[int] = []
    while sisa:
        siap = next((i for i in sisa if not ((butuh.get(i) or set()) & ada - set(hasil)) - {i}), None)
        if siap is None:
            _salah("Ketergantungan melingkar antar langkah rantai: " + ", ".join(str(i) for i in sisa) + ".")
        hasil.append(siap)
        sisa.remove(siap)
    return hasil


def ketergantungan(daftar_ekstrak: list[dict]) -> dict[int, set[int]]:
    """Ekstrak B bergantung pada A bila sumber B adalah dataset hasil A, atau SQL dataset sumber B menyebut tabel hasil A."""
    from superset import db
    from superset.connectors.sqla.models import SqlaTable
    hasil: dict[int, set[int]] = {}
    for e in daftar_ekstrak:
        asal = db.session.get(SqlaTable, e.get("dataset_asal_id") or 0)
        sql = (getattr(asal, "sql", None) or "").lower()
        hasil[e["id"]] = {x["id"] for x in daftar_ekstrak if x["id"] != e["id"] and (
            (x.get("dataset_id") and x.get("dataset_id") == e.get("dataset_asal_id")) or (sql and x.get("tabel") and str(x["tabel"]).lower() in sql))}
    return hasil


def buat_rantai(nama: str, langkah: list[int], jadwal: str, pemilik: str) -> int:
    from sps_engine import ekstrak
    if not nama.strip() or not langkah or len(langkah) > 20:
        _salah("Rantai butuh nama dan 1-20 langkah.")
    semua = ekstrak.daftar()
    ada = {e["id"] for e in semua}
    asing = [i for i in langkah if i not in ada]
    if asing:
        _salah(f"Ekstrak tidak ada: {asing}.")
    langkah = urutkan_langkah(langkah, ketergantungan([e for e in semua if e["id"] in set(langkah)]))
    with _mesin().begin() as c:
        return c.execute(insert(RANTAI).values(nama=nama[:80], langkah=json.dumps(langkah), jadwal=jadwal if jadwal in JADWAL else "manual",
                                               pemilik=pemilik)).inserted_primary_key[0]


def jalankan_rantai(rantai_id: int, penyegar=None) -> list[dict]:
    """Jalankan berurutan. `penyegar(ekstrak_id)` -> dict hasil (bawaan: ekstrak.segarkan penuh sinkron); galat = langkah gagal, sisanya dilewati."""
    from sps_engine import ekstrak
    def _bawaan(i):
        h = ekstrak.segarkan(i, "rantai")
        if h.get("status") not in ("siap", "berhasil"):
            raise RuntimeError(f"status {h.get('status')}: {h.get('galat') or h.get('pesan') or ''}")
    penyegar = penyegar or _bawaan
    with _mesin().connect() as c:
        r = c.execute(select(RANTAI).where(RANTAI.c.id == rantai_id)).mappings().first()
    if r is None:
        _salah("Rantai tidak ada.")
    with _mesin().begin() as c:                         # tandai mulai agar penjadwal tidak mengantre ganda
        c.execute(update(RANTAI).where(RANTAI.c.id == rantai_id).values(terakhir=datetime.now()))
    hasil, gagal = [], False
    for i in json.loads(r["langkah"]):
        if gagal:
            hasil.append({"ekstrak": i, "status": "dilewati", "alasan": "langkah sebelumnya gagal"})
            continue
        try:
            penyegar(i)
            hasil.append({"ekstrak": i, "status": "berhasil"})
        except Exception as exc:  # noqa: BLE001
            gagal = True
            hasil.append({"ekstrak": i, "status": "gagal", "alasan": str(exc)[:200]})
    with _mesin().begin() as c:
        c.execute(update(RANTAI).where(RANTAI.c.id == rantai_id).values(terakhir=datetime.now(), hasil=json.dumps(hasil)))
    return hasil


def rantai_jatuh_tempo(sekarang: datetime | None = None) -> list[int]:
    sekarang = sekarang or datetime.now()
    with _mesin().connect() as c:
        baris = c.execute(select(RANTAI.c.id, RANTAI.c.jadwal, RANTAI.c.terakhir)).all()
    return [i for i, j, t in baris if JADWAL.get(j) and (t is None or (sekarang - t).total_seconds() >= JADWAL[j])]


def hapus_rantai(rantai_id: int) -> None:
    with _mesin().begin() as c:
        c.execute(delete(RANTAI).where(RANTAI.c.id == rantai_id))


# --- Jejak kolom & catatan keluar-masuk ------------------------------------------------------------------------
def jejak_kolom(dataset_id: int) -> list[dict]:
    """Per kolom dataset: chart & dashboard yang memakainya, aturan baris yang menyebutnya, status samaran."""
    from superset import db
    from superset.connectors.sqla.models import SqlaTable
    from superset.models.slice import Slice
    t = db.session.get(SqlaTable, dataset_id)
    if t is None:
        _salah("Dataset tidak ada.")
    kolom = [c.column_name for c in t.columns]
    pakai = {k: {"chart": [], "dashboard": set()} for k in kolom}
    for s in db.session.query(Slice).filter(Slice.datasource_id == dataset_id, Slice.datasource_type == "table"):
        teks = s.params or ""
        for k in kolom:
            if re.search(r'"' + re.escape(k) + r'"', teks):
                pakai[k]["chart"].append(s.slice_name)
                pakai[k]["dashboard"].update(d.dashboard_title for d in s.dashboards)
    aturan = [f.clause for f in getattr(t, "row_level_security_filters", []) or []]
    try:
        import sps_samar
        samar = {r["kolom"]: r["mode"] for r in sps_samar.daftar() if r["dataset_id"] == dataset_id}
    except Exception:  # noqa: BLE001
        samar = {}
    return [{"kolom": k, "chart": sorted(set(pakai[k]["chart"])), "dashboard": sorted(pakai[k]["dashboard"]),
             "aturan_baris": any(re.search(r"\b" + re.escape(k) + r"\b", a or "") for a in aturan), "samaran": samar.get(k, "")} for k in kolom]


KATEGORI_KELUAR_MASUK = ("berkas", "desktop", "kiriman", "data")


def keluar_masuk(hari: int = 30, batas: int = 200) -> list[dict]:
    """Catatan keluar-masuk data dari audit: berkas, ALDs/ALDm/Alira (desktop), kiriman, ekspor, unduhan."""
    import sps_audit
    hasil = []
    for kel in KATEGORI_KELUAR_MASUK:
        hasil += sps_audit.daftar(batas=batas, kelompok=kel, hari=hari)
    hasil.sort(key=lambda r: r["waktu"], reverse=True)
    return [{"waktu": r["waktu"], "oleh": r["oleh"], "alamat": r["alamat"], "kelompok": r["kelompok"], "aksi": r["aksi"], "objek": r["objek"]}
            for r in hasil[:batas]]
