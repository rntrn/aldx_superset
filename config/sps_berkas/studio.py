"""Lembar kerja di berkas (studio/lembar-*.json, buatan ALDs) -> chart Superset.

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


def nama_lembar(berkas: dict[str, bytes]) -> list[str]:
    return sorted(n for n in berkas if n.startswith("studio/") and n.endswith(".json"))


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
            dibuat.append({"id": hasil["id"], "nama": hasil["judul"], "alamat": hasil["url"], "baru": True})
        except Exception as exc:  # noqa: BLE001 - satu lembar gagal tidak membatalkan yang lain
            log.warning("ALDx berkas: lembar '%s' dilewati: %s", judul, exc)
            db.session.rollback()
            lewati.append(f"{judul}: {str(exc)[:200]}")
    return dibuat, lewati
