"""Butir pemeriksaan kesiapan produksi. Tiap fungsi mengembalikan satu butir; galat satu butir tidak merusak yang lain."""
from __future__ import annotations

import logging
import os
import re
from datetime import datetime

log = logging.getLogger(__name__)
WILAYAH = re.compile(r"cabang|wilayah|regional|region|kantor|provinsi|kota|unit_kerja|satker|branch", re.I)
MAKS_CADANGAN_JAM = 48


def _butir(kode: str, judul: str, ok: bool, detail: str, akibat: str, tautan: str = "", tindakan: str = "") -> dict:
    return {"kode": kode, "judul": judul, "ok": bool(ok), "detail": detail, "akibat": akibat, "tautan": tautan,
            "tindakan": tindakan}


def https() -> dict:
    aktif = os.environ.get("SPS_HTTPS", "").strip() in ("1", "ya", "true")
    return _butir("O03", "Sambungan terenkripsi (HTTPS)", aktif,
                  "HTTPS menyala." if aktif else "HTTPS mati: sandi dan data lewat jaringan tanpa enkripsi.",
                  "Siapa pun di jaringan yang sama bisa membaca sandi dan data.",
                  "/pusat-kendali/", "Nyalakan: Pusat Kendali › Identitas, atau SPS_HTTPS=1 di .env lalu terapkan.")


def sandi_bawaan() -> dict:
    from superset import security_manager as sm
    import sps_sandi_pertama as SP
    daftar = [u.username for u in sm.get_all_users() if u.is_active and SP.pakai_sandi_bawaan_lama(u)]
    return _butir("S04", "Tidak ada akun bersandi bawaan", not daftar,
                  "Tidak ada." if not daftar else f"{len(daftar)} akun aktif masih memakai sandi bawaan lama: "
                  + ", ".join(daftar[:6]) + (" ..." if len(daftar) > 6 else ""),
                  "Sandi bawaan diketahui semua orang yang pernah melihat panduan.", "/users/list/",
                  "Minta pemiliknya mengganti sandi (Info pengguna › Ganti sandi), atau atur ulang di Kelola › Pengguna.")


def sandi_sementara() -> dict:
    from superset import db
    from sqlalchemy import func, select
    import sps_sandi_pertama as SP
    SP._tabel(db.engine)
    with db.engine.connect() as c:
        n = c.execute(select(func.count()).select_from(SP.WAJIB)).scalar() or 0
    return _butir("S04", "Sandi sementara sudah diganti", n == 0,
                  "Semua sudah diganti." if not n else f"{n} akun belum mengganti sandi sementara dari installer.",
                  "Sandi sementara tampil di layar pemasangan; yang melihatnya bisa masuk sebagai pemilik akun.",
                  "/users/list/", "Ingatkan pemilik akun masuk dan mengganti sandi, atau hapus akun yang tidak dipakai.")


def aturan_baris() -> dict:
    """Dataset yang punya kolom bernuansa wilayah/cabang tetapi tidak dicakup aturan baris mana pun (S08)."""
    from superset import db
    from superset.connectors.sqla.models import RowLevelSecurityFilter, SqlaTable
    ditutup = {t.id for a in db.session.query(RowLevelSecurityFilter).all() for t in a.tables}
    rawan = [t.table_name for t in db.session.query(SqlaTable).all()
             if t.id not in ditutup and not t.table_name.startswith(("ramalan__", "uji_"))
             and any(WILAYAH.search(c.column_name or "") for c in t.columns)]
    return _butir("S08", "Data per wilayah punya aturan baris", not rawan,
                  "Semua dataset berkolom wilayah/cabang dicakup aturan baris." if not rawan else
                  f"{len(rawan)} dataset berkolom wilayah/cabang tanpa aturan baris: " + ", ".join(rawan[:5])
                  + (" ..." if len(rawan) > 5 else ""),
                  "Setiap orang yang boleh membaca dataset itu melihat seluruh baris, semua wilayah.",
                  "/rowlevelsecurity/list/", "Buat aturan baris untuk dataset itu (Kelola › Hak akses data).")


def cadangan() -> dict:
    from sps_server import monitor
    c = monitor.cadangan() or {}
    ada = c.get("cadangan") or {}
    umur = ada.get("umur_jam")
    ok = umur is not None and umur <= MAKS_CADANGAN_JAM and ada.get("ok", True) is not False
    pulih = c.get("uji-pulih") or {}
    detail = ("Belum ada cadangan tercatat." if umur is None else
              f"Cadangan terakhir {umur:.0f} jam lalu." + (" Uji pulih tercatat." if pulih.get("waktu") else " Belum pernah diuji pulih."))
    return _butir("O04", "Cadangan terjadwal", ok, detail, "Disk rusak atau salah hapus = data hilang.", "/pusat-kendali/?tab=cadangan",
                  "Jalankan scripts\\cadangkan.ps1 dan jadwalkan; uji pulih berkala.")


def jejak_audit() -> dict:
    """Rantai HMAC jejak audit utuh dan pencatatan tidak gagal (S17)."""
    import sps_audit
    h = sps_audit.periksa()
    gagal = sps_audit.gagal_terakhir(24)
    ok = h["ok"] and gagal == 0
    detail = h["pesan"] + (f" ({h['diperiksa']} baris diperiksa.)" if h["ok"] else "")
    if gagal:
        detail += f" {gagal} pencatatan audit gagal dalam 24 jam terakhir."
    return _butir("S17", "Jejak audit utuh", ok, detail,
                  "Jejak yang bisa diubah diam-diam tidak bisa dijadikan bukti.", "/pusat-kendali/?tab=riwayat",
                  "Selidiki baris yang disebut; pulihkan dari cadangan bila perlu. Periksa juga database yang menolak penulisan.")


def serangan_sandi() -> dict:
    """Akun yang dikunci atau diserang dari banyak alamat dalam 24 jam terakhir (S20): Admin diberi tahu di sini."""
    from datetime import timedelta
    import sps_audit
    from sqlalchemy import func, select
    batas = datetime.now() - timedelta(hours=24)
    with sps_audit._engine().connect() as c:
        banyak = c.execute(select(func.count()).select_from(sps_audit.AUDIT).where(
            (sps_audit.AUDIT.c.aksi == "Akun diserang dari banyak alamat") & (sps_audit.AUDIT.c.waktu >= batas))).scalar() or 0
        kunci = c.execute(select(func.count()).select_from(sps_audit.AUDIT).where(
            (sps_audit.AUDIT.c.aksi == "Akun dikunci") & (sps_audit.AUDIT.c.waktu >= batas))).scalar() or 0
    ok = banyak == 0 and kunci < 5
    return _butir("S20", "Tidak ada serangan sandi", ok,
                  "Tidak ada kejadian mencurigakan dalam 24 jam." if ok else
                  f"24 jam terakhir: {kunci} penguncian akun, {banyak} akun diserang dari banyak alamat.",
                  "Salah sandi berulang dari banyak alamat biasanya tebakan otomatis.", "/pusat-kendali/?tab=riwayat",
                  "Lihat Jejak audit (kelompok Login). Batasi alamat di firewall; nyalakan verifikasi dua langkah untuk Admin.")


def rahasia() -> dict:
    kunci = os.environ.get("SUPERSET_SECRET_KEY", "")
    lemah = len(kunci) < 32 or kunci.upper().startswith(("GANTI", "CHANGE", "THISISAN", "SECRET"))
    return _butir("S03", "Kunci rahasia aplikasi kuat", not lemah,
                  "Kunci rahasia panjang dan acak." if not lemah else "Kunci rahasia pendek atau masih contoh.",
                  "Sesi dan berkas terkunci bisa dipalsukan.", "", "Buat ulang SUPERSET_SECRET_KEY (acak, 48 karakter) di .env.")


def batas_login() -> dict:
    from flask import current_app
    ok = bool(current_app.config.get("AUTH_RATE_LIMITED"))
    return _butir("S17", "Batas percobaan login aktif", ok, "Aktif." if ok else "Tidak aktif.",
                  "Sandi bisa ditebak tanpa batas.", "/pusat-kendali/", "Pusat Kendali › Pengaturan › Keamanan.")


def ekstrak_sehat() -> dict:
    from sps_engine import ekstrak
    bermasalah = [e["nama"] for e in ekstrak.daftar() if e.get("status") in ("gagal", "terputus")
                  or (e.get("status") == "berjalan" and not ekstrak.masih_berjalan(e))]
    return _butir("S02", "Ekstrak data berjalan normal", not bermasalah,
                  "Semua ekstrak sehat." if not bermasalah else "Perlu dilihat: " + ", ".join(bermasalah[:5]),
                  "Dashboard bisa menampilkan data basi.", "/pusat-kendali/?tab=ekstrak", "Buka Ekstrak, baca pesannya, lalu Segarkan.")


def pekerja() -> dict:
    from sps_server import lingkungan, penyimpanan
    mati = [n["nama"] for n in penyimpanan.daftar_node() if not n.get("online")]
    redis_ok = lingkungan.redis().aktif
    ok = redis_ok and not mati
    detail = ("Redis dan semua layanan merespons." if ok else
              ("Redis tidak aktif. " if not redis_ok else "") + (("Tidak merespons: " + ", ".join(mati[:5])) if mati else ""))
    return _butir("O06", "Layanan latar dan antrean hidup", ok, detail.strip(),
                  "Ekstrak terjadwal dan laporan tidak berjalan.", "/pusat-kendali/?tab=status", "Buka Status, nyalakan ulang layanan yang mati.")


PEMERIKSA = (https, sandi_bawaan, sandi_sementara, aturan_baris, cadangan, jejak_audit, serangan_sandi, rahasia, batas_login, ekstrak_sehat, pekerja)


def periksa() -> list[dict]:
    hasil = []
    for fungsi in PEMERIKSA:
        try:
            hasil.append(fungsi())
        except Exception as exc:  # noqa: BLE001 - butir yang tak bisa diperiksa dihitung belum beres, bukan diam-diam lulus
            log.warning("ALDx kesiapan: %s gagal diperiksa (%s)", fungsi.__name__, exc)
            hasil.append(_butir(fungsi.__name__, fungsi.__name__.replace("_", " ").capitalize(), False,
                                "Tidak bisa diperiksa: " + str(exc)[:160], "Tidak diketahui.", "", "Periksa log server."))
    return hasil


def ringkas() -> dict:
    butir = periksa()
    perlu = [b for b in butir if not b["ok"]]
    kalimat = ("Siap untuk data asli." if not perlu else
               f"Belum siap untuk data asli. {len(perlu)} dari {len(butir)} hal perlu dibereskan.")
    return {"kalimat": kalimat, "siap": not perlu, "perlu": len(perlu), "total": len(butir), "butir": butir,
            "waktu": datetime.now().isoformat(sep=" ", timespec="seconds")}
