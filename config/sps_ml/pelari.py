"""Sisi aplikasi: menaruh tugas skrip ke antrean dan menunggu hasil dari wadah "ml"."""

from __future__ import annotations

import os
import shutil
import time
import uuid

ANTRE = "/app/ml-kerja"
TUNGGU = 90


def keadaan() -> dict:
    """{"hidup": bool, "r": bool} dari denyut wadah ml."""
    try:
        with open(os.path.join(ANTRE, "denyut"), encoding="ascii") as f:
            isi = f.read().split()
        return {"hidup": time.time() - int(isi[0]) < 120, "r": "r" in isi[1:]}
    except (OSError, ValueError, IndexError):
        return {"hidup": False, "r": False}


def jalankan(bahasa: str, kode: str, data_csv: str) -> dict:
    tugas = os.path.join(ANTRE, uuid.uuid4().hex)
    os.mkdir(tugas, 0o700)
    try:
        for nama, isi in (("data.csv", data_csv), ("kode.r" if bahasa == "r" else "kode.py", kode), ("siap", "")):
            with open(os.path.join(tugas, nama), "w", encoding="utf-8", newline="") as f:
                f.write(isi)
        batas = time.monotonic() + TUNGGU
        while not os.path.exists(os.path.join(tugas, "selesai")):
            if time.monotonic() > batas:
                return {"keluaran": "Wadah ml tidak menjawab (antrean penuh atau mati). Coba lagi.", "hasil": None}
            time.sleep(0.4)

        def baca(nama):
            try:
                with open(os.path.join(tugas, nama), encoding="utf-8", errors="replace") as f:
                    return f.read()
            except OSError:
                return None
        return {"keluaran": baca("keluaran.txt") or "", "hasil": baca("hasil.csv")}
    finally:
        shutil.rmtree(tugas, ignore_errors=True)
