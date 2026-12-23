"""Ekspor & impor alur ML sebagai berkas .ald (wadah terenkripsi yang sama dengan .ald lain).

Berkas hanya berisi susunan kotak dan pengaturannya, tanpa data dan tanpa koneksi. `dataset_id` di berkas
tidak dipercaya: saat impor, dataset dicocokkan lewat NAMA di antara dataset yang boleh diakses pengimpor.
"""

from __future__ import annotations

import io
import json
import re
import zipfile

import sps_audit
from sps_berkas import sandi
from sps_berkas.sandi import GalatBerkas
from sps_ml import alur

JENIS = "alur_ml"
MAKS_ISI = 1024 * 1024


def ekspor(graf: dict, judul: str, nama_dataset: str, pengguna: str, kata_sandi: str | None = None) -> tuple[str, bytes]:
    alur.periksa(graf)
    if kata_sandi and len(kata_sandi) < sandi.SANDI_MIN:
        raise GalatBerkas(f"Kata sandi minimal {sandi.SANDI_MIN} karakter.")
    judul = (judul or "alur-ml").strip()[:100] or "alur-ml"
    isi = {"format": "ald", "jenis": JENIS, "versi": 1, "judul": judul, "dataset": nama_dataset,
           "dibuat_oleh": pengguna, "graf": {"node": graf["node"], "sisi": graf["sisi"]}}
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as arsip:
        arsip.writestr("alur_ml.json", json.dumps(isi, ensure_ascii=False))
    sps_audit.catat("berkas", "Ekspor alur ML", judul, {"sandi": bool(kata_sandi)}, oleh=pengguna)
    nama = re.sub(r"[^A-Za-z0-9._-]+", "-", judul).strip("-") or "alur-ml"
    return f"{nama}.ald", sandi.bungkus(z.getvalue(), "ald", kata_sandi or None)


def impor(data: bytes, kata_sandi: str | None, dataset_boleh: dict[str, int], pengguna: str) -> dict:
    """`dataset_boleh`: {nama dataset: id} yang boleh diakses pengimpor."""
    _, isi, terverifikasi = sandi.buka(data, kata_sandi)
    try:
        with zipfile.ZipFile(io.BytesIO(isi)) as arsip:
            if "alur_ml.json" not in arsip.namelist() or arsip.getinfo("alur_ml.json").file_size > MAKS_ISI:
                raise GalatBerkas("Berkas ini bukan alur ML.")
            d = json.loads(arsip.read("alur_ml.json"))
    except (zipfile.BadZipFile, ValueError) as exc:
        if isinstance(exc, GalatBerkas):
            raise
        raise GalatBerkas("Isi berkas rusak.") from exc
    if not isinstance(d, dict) or d.get("jenis") != JENIS:
        raise GalatBerkas("Berkas ini bukan alur ML.")
    graf = d.get("graf")
    alur.periksa(graf)
    tujuan = dataset_boleh.get(str(d.get("dataset") or ""))
    for n in graf["node"]:
        if n.get("jenis") == "data":
            n["atur"] = {**(n.get("atur") or {}), "dataset_id": tujuan}
    sps_audit.catat("berkas", "Impor alur ML", str(d.get("judul") or ""), {"terverifikasi": terverifikasi}, oleh=pengguna)
    return {"graf": graf, "judul": str(d.get("judul") or ""), "dataset": str(d.get("dataset") or ""),
            "cocok": tujuan is not None, "terverifikasi": terverifikasi}
