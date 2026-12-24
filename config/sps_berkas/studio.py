"""Lembar kerja & dashboard di berkas (folder studio/, buatan ALDs) -> chart dan dashboard Superset.

    studio/lembar-001.json   spesifikasi lembar (`Lembar.ke_dict`) + "dataset_uuid"
    studio/dasbor.json       {"judul": ..., "kartu": [{"lembar": "lembar-001", "lebar": 6}, {"teks": ..., "lebar": 12}]}

Isi berkas adalah masukan dari luar: tiap lembar divalidasi Studio (dari_dict) terhadap dataset hasil impor,
dengan izin pengimpor. Lembar yang tidak sah dilewati dengan alasan, tidak menggagalkan impor datanya.
"""

from __future__ import annotations

import json
import logging
import uuid as _uuid

log = logging.getLogger(__name__)

MAKS_LEMBAR = 50
MAKS_BYTE = 64 * 1024
MAKS_KARTU = 100
DASBOR = "studio/dasbor.json"


def nama_lembar(berkas: dict[str, bytes]) -> list[str]:
    return sorted(n for n in berkas if n.startswith("studio/lembar-") and n.endswith(".json"))


def buat_chart(berkas: dict[str, bytes], ganti: dict[str, str]) -> tuple[list[dict], list[str]]:
    """Kembalikan (chart yang dibuat, alasan yang dilewati). `ganti` = peta UUID lama -> baru."""
    from superset import db
    from superset.connectors.sqla.models import SqlaTable

    from sps_studio import lembar

    dibuat, lewati = [], []
    semua = nama_lembar(berkas)
    if len(semua) > MAKS_LEMBAR:
        lewati.append(f"Hanya {MAKS_LEMBAR} lembar pertama yang dibuat.")
    for nama in semua[:MAKS_LEMBAR]:
        judul = nama.rsplit("/", 1)[-1]
        try:
            if len(berkas[nama]) > MAKS_BYTE:
                raise ValueError("lembar terlalu besar")
            d = json.loads(berkas[nama])
            judul = str(d.get("judul") or judul)[:250]
            asal = str(d.get("dataset_uuid") or "")
            t = db.session.query(SqlaTable).filter_by(uuid=_uuid.UUID(ganti.get(asal, asal))).one_or_none()
            if t is None:
                raise ValueError("datasetnya tidak ikut diimpor")
            tabel, spek = lembar.dari_dict({**d, "dataset_id": t.id})
            hasil = lembar.simpan(tabel, spek)
            if not hasil.get("disimpan"):
                raise ValueError(hasil.get("catatan") or "tidak boleh menyimpan chart")
            dibuat.append({"id": hasil["id"], "nama": hasil["judul"], "alamat": hasil["url"], "baru": True,
                           "lembar": nama.rsplit("/", 1)[-1].removesuffix(".json")})
        except Exception as exc:  # noqa: BLE001 - satu lembar gagal tidak membatalkan yang lain
            log.warning("ALDx berkas: lembar '%s' dilewati: %s", judul, exc)
            db.session.rollback()
            lewati.append(f"{judul}: {str(exc)[:200]}")
    return dibuat, lewati


def _baris(kartu: list, chart: dict) -> list[list[dict]]:
    """Kartu berurutan -> baris grid 12 kolom, mengalir ke baris baru seperti tampilan di ALDs."""
    baris, terisi = [], 12
    for k in kartu:
        if not isinstance(k, dict):
            continue
        lebar = k.get("lebar")
        lebar = lebar if type(lebar) is int and 1 <= lebar <= 12 else 6
        if str(k.get("teks") or "").strip():
            kotak = {"jenis": "teks", "teks": str(k["teks"]), "lebar": lebar}
        elif str(k.get("lembar")) in chart:
            kotak = {"chart_id": chart.pop(str(k["lembar"])), "lebar": lebar}     # satu chart sekali saja
        else:
            continue                               # lembar tidak dikirim atau dilewati
        if terisi + lebar > 12:
            baris.append([])
            terisi = 0
        baris[-1].append(kotak)
        terisi += lebar
    return baris


def buat_dashboard(berkas: dict[str, bytes], charts: list[dict], judul: str) -> tuple[list[dict], list[str]]:
    """(dashboard yang dibuat: 0 atau 1, alasan bila dilewati). Dipanggil sesudah `buat_chart`."""
    if DASBOR not in berkas or not charts:
        return [], []
    from superset import db

    from sps_studio import dasbor

    try:
        if len(berkas[DASBOR]) > MAKS_BYTE:
            raise ValueError("susunan terlalu besar")
        d = json.loads(berkas[DASBOR])
        kartu = d.get("kartu") if isinstance(d, dict) else None
        if not isinstance(kartu, list) or len(kartu) > MAKS_KARTU:
            raise ValueError("susunan tidak sah")
        baris = _baris(kartu, {c["lembar"]: c["id"] for c in charts})
        if not baris:
            return [], []
        hasil = dasbor.simpan({"judul": str(d.get("judul") or judul), "baris": baris})
        return [{"id": hasil["id"], "nama": hasil["judul"], "alamat": hasil["url"], "baru": True}], []
    except Exception as exc:  # noqa: BLE001 - chart tetap ada walau dashboard gagal
        log.warning("ALDx berkas: dashboard dilewati: %s", exc)
        db.session.rollback()
        return [], [f"Dashboard: {str(exc)[:200]}"]
