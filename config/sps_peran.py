"""Peran ALDx, pengganti peran bawaan Superset (Gamma, Alpha, sql_lab).

    Pengguna        melihat, mengolah, membuat, membagikan, menayangkan      (dulu Gamma)
    Analis          tambahan: SQL Lab & Kueri Visual                         (dulu sql_lab)
    Penyusun Data   tambahan: koneksi, dataset dari tabel mana pun           (dulu Alpha)
    Pengatur Data   izin unduh & siapa boleh melihat data (sps_izin)
    Admin           semua; namanya wajib bagi Superset

`superset init` selalu membuat ulang peran lama; `terapkan()` memindahkan izinnya, anggotanya, dan
pemakaiannya (akses dashboard, RLS) ke peran ALDx lalu menghapusnya. Aman dijalankan berulang.
"""

from __future__ import annotations

import logging
import os

log = logging.getLogger(__name__)

PENGGUNA = os.environ.get("SPS_ROLE_PENGGUNA") or "Pengguna"
ANALIS = "Analis"
PENYUSUN = "Penyusun Data"
LAMA = {"Gamma": PENGGUNA, "sql_lab": ANALIS, "Alpha": PENYUSUN}


def nama(peran: str) -> str:
    """Nama peran ALDx untuk nama lama yang masih tertulis di .env atau Pengaturan."""
    return LAMA.get(peran, peran)


def selamatkan_akses_data() -> None:
    """Salin akses data peran lama ke peran ALDx; `superset init` menghapusnya dari peran lama."""
    from superset import db, security_manager as sm

    for lama, baru in LAMA.items():
        asal = sm.find_role(lama)
        data = [p for p in asal.permissions if p.permission.name.endswith("_access")
                and p.view_menu.name.startswith("[")] if asal else []
        if data:
            tujuan = sm.find_role(baru) or sm.add_role(baru)
            tujuan.permissions = list({p.id: p for p in [*tujuan.permissions, *data]}.values())
    db.session.commit()


def terapkan() -> list[str]:
    from superset import db, security_manager as sm

    hasil = []
    for lama, baru in LAMA.items():
        asal = sm.find_role(lama)
        tujuan = sm.find_role(baru) or sm.add_role(baru)
        if asal is None:
            continue
        # Gabung, bukan timpa: akses data yang sudah diberikan ke peran ALDx tetap ada.
        tujuan.permissions = list({p.id: p for p in [*tujuan.permissions, *asal.permissions]}.values())
        anggota = list(asal.user)
        for u in anggota:
            u.roles = [r for r in u.roles if r.id not in (asal.id, tujuan.id)] + [tujuan]
        _pindahkan(asal, tujuan)
        db.session.flush()
        asal.permissions = []
        db.session.delete(asal)
        db.session.commit()
        hasil.append(f"peran {lama} -> {baru} ({len(anggota)} akun)")

    for peran, tolak in ((PENGGUNA, lambda p: sm._is_admin_only(p) or sm._is_alpha_only(p)),
                         (PENYUSUN, sm._is_admin_only)):
        role = sm.find_role(peran)
        cabut = [p for p in role.permissions if p.permission.name != "datasource_access" and tolak(p)]
        for p in cabut:
            role.permissions.remove(p)
        hasil.append(f"peran {peran}: {len(cabut)} izin khusus admin/analis dicabut")
    db.session.commit()
    return hasil


def _pindahkan(asal, tujuan) -> None:
    """Akses dashboard dan aturan RLS yang menyebut peran lama."""
    from superset import db
    from superset.connectors.sqla.models import RowLevelSecurityFilter
    from superset.models.dashboard import Dashboard

    for model in (Dashboard, RowLevelSecurityFilter):
        for objek in db.session.query(model).filter(model.roles.any(id=asal.id)):
            objek.roles = [r for r in objek.roles if r.id not in (asal.id, tujuan.id)] + [tujuan]
