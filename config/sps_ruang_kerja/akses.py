"""Cek "siapa boleh akses": dipakai Ruang Kerja (simpanan.py) & Mode Aplikasi (aplikasi.py).

Default TIDAK PUBLIK: tanpa peran/pengguna yang cocok, hanya pemilik & Admin yang boleh. Tidak ada sistem
izin baru - hanya daftar nama role FAB (yang sama dipakai Settings > List Roles) dan username biasa.
"""

from __future__ import annotations

MAKS_DAFTAR = 50
MAKS_PANJANG = 128


def bersihkan_daftar(nilai, maks: int = MAKS_DAFTAR) -> list[str]:
    if not isinstance(nilai, list):
        return []
    hasil: list[str] = []
    for v in nilai:
        teks = str(v or "").strip()[:MAKS_PANJANG]
        if teks and teks not in hasil:
            hasil.append(teks)
    return hasil[:maks]


def boleh_lihat(pemilik: str, peran_boleh: list[str], pengguna_boleh: list[str], user) -> bool:
    """True bila `user` (objek current_user) boleh melihat entitas milik `pemilik` dengan daftar izin ini."""
    from superset import security_manager as sm
    username = getattr(user, "username", None)
    if sm.is_admin() or username == pemilik:
        return True
    if username and username in pengguna_boleh:
        return True
    if peran_boleh:
        nama_peran = {r.name for r in getattr(user, "roles", None) or []}
        if nama_peran & set(peran_boleh):
            return True
    return False


def daftar_peran() -> list[str]:
    """Nama role FAB yang ada (untuk dropdown pemilik memilih siapa boleh akses)."""
    from superset import security_manager as sm
    return sorted(r.name for r in sm.get_all_roles() if not r.name.startswith("Bagikan dashboard "))


def cari_pengguna(q: str, batas: int = 20) -> list[dict]:
    from flask_appbuilder.security.sqla.models import User
    from superset import db
    query = db.session.query(User).filter(User.active.is_(True))
    q = (q or "").strip()
    if q:
        pola = f"%{q}%"
        query = query.filter(User.username.ilike(pola) | User.first_name.ilike(pola) | User.last_name.ilike(pola))
    return [{"username": u.username, "nama": f"{u.first_name or ''} {u.last_name or ''}".strip()}
            for u in query.order_by(User.username).limit(batas)]
