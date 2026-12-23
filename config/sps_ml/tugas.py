"""Tugas backgrounder (antrean "ekstrak"): simpan hasil ML & latih ulang terjadwal (tiap hari 04:00)."""

from __future__ import annotations

from superset.extensions import celery_app

from sps_ml import simpan

BATAS_DETIK = 3 * 3600


@celery_app.task(name="sps.ml.simpan", soft_time_limit=BATAS_DETIK)
def jalankan(nomor: int) -> None:
    simpan.jalankan_sebagai_pemilik(nomor)


@celery_app.task(name="sps.ml.jadwal")
def jadwal() -> int:
    ids = simpan.jatuh_tempo()
    for i in ids:
        kirim(i)
    return len(ids)


def kirim(nomor: int) -> None:
    jalankan.apply_async(args=[nomor], queue="ekstrak")
