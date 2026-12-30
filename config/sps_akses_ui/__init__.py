"""Halaman Akses (L06): siapa, peran, baris, lalu uji, dalam SATU halaman.

    GET /akses/              halaman (khusus Admin)
    GET /akses/api/ringkas   {kalimat, dataset:[...], pengguna:[...], dua_langkah}
Menggabungkan lima layar yang tersebar (Pengguna, Role, Aturan baris, Izin unduh, Lihat sebagai) menjadi satu ringkasan
dengan tautan ke masing-masing; hanya membaca.
"""
from __future__ import annotations

import re

PRIBADI = re.compile(r"npwp|nik\b|nip\b|ktp|passport|paspor|telepon|phone|hp\b|email|alamat_rumah|gaji|salary|rekening|tgl_lahir|lahir", re.I)
WILAYAH = re.compile(r"cabang|wilayah|regional|region|kantor|provinsi|kota|unit_kerja|satker|branch|kanwil", re.I)


def pembaca(ds) -> int:
    """Pengguna aktif yang bisa membaca dataset: pemilik, Admin, dan role yang memegang hak dataset itu."""
    from superset import security_manager as sm
    ada = set()
    for r in sm.get_all_roles():
        izin = {(p.permission.name, p.view_menu.name) for p in r.permissions}
        if (("all_datasource_access", "all_datasource_access") in izin or ("datasource_access", ds.perm) in izin
                or r.name == "Admin"):
            ada.update(u.id for u in r.user if u.is_active)
    ada.update(u.id for u in (ds.owners or []) if u.is_active)
    return len(ada)


def ringkas() -> dict:
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import RowLevelSecurityFilter, SqlaTable
    import sps_dua_langkah as DL
    import sps_sandi_pertama as SP
    aturan: dict[int, list[str]] = {}
    for a in db.session.query(RowLevelSecurityFilter).all():
        for t in a.tables:
            aturan.setdefault(t.id, []).append(a.name)
    dataset = []
    for t in db.session.query(SqlaTable).order_by(SqlaTable.table_name).all():
        if t.table_name.startswith(("ramalan__", "uji_")):
            continue
        kolom = [c.column_name for c in t.columns]
        wilayah = [k for k in kolom if WILAYAH.search(k or "")]
        pribadi = [k for k in kolom if PRIBADI.search(k or "")]
        dataset.append({"id": t.id, "nama": t.table_name, "kolom": kolom, "wilayah": wilayah[:3], "pribadi": pribadi[:4],
                        "aturan": aturan.get(t.id, [])[:3], "pembaca": pembaca(t)})
    terbuka = [d for d in dataset if not d["aturan"] and (d["wilayah"] or d["pribadi"])]
    pengguna = []
    wajib = set()
    try:
        from sqlalchemy import select
        SP._tabel(db.engine)
        with db.engine.connect() as c:
            wajib = {r[0] for r in c.execute(select(SP.WAJIB.c.username))}
    except Exception:  # noqa: BLE001 - kolom informasi tambahan
        pass
    for u in sm.get_all_users():
        d = None
        try:
            d = DL.ambil(u.username)
        except Exception:  # noqa: BLE001
            pass
        pengguna.append({"nama": u.username, "peran": sorted(r.name for r in u.roles if not r.name.startswith(("Bagikan dashboard ", "Kiriman dataset ")))[:6],
                         "aktif": bool(u.is_active), "terakhir": u.last_login.isoformat(sep=" ", timespec="minutes") if u.last_login else "belum pernah",
                         "wajib_ganti": u.username in wajib, "sandi_bawaan": SP.pakai_sandi_bawaan_lama(u),
                         "dua_langkah": bool(d and d["aktif"])})
    orang = max((d["pembaca"] for d in terbuka), default=0)
    kalimat = (f"{len(terbuka)} dataset berkolom wilayah atau pribadi belum punya aturan baris (terbaca sampai {orang} orang). Periksa satu per satu."
               if terbuka else "Semua dataset berkolom wilayah atau pribadi sudah punya aturan baris.")
    import sps_samar
    return {"samar": sps_samar.daftar(), "kalimat": kalimat, "dataset": dataset, "pengguna": pengguna, "dua_langkah": {"nyala": DL.nyala()},
            "tautan": [{"nama": "Pengguna", "url": "/users/list/"}, {"nama": "Role", "url": "/roles/list/"},
                       {"nama": "Aturan baris (RLS)", "url": "/rowlevelsecurity/list/"}, {"nama": "Izin unduh", "url": "/izin/"},
                       {"nama": "Uji sebagai (Lihat sebagai)", "url": "/lihat-sebagai/"}, {"nama": "Kiriman data", "url": "/kiriman/"},
                       {"nama": "Sambungan ALDs", "url": "/desktop/"}]}


def daftarkan(app) -> None:
    from sps_akses_ui.tampilan import bp
    app.register_blueprint(bp)
