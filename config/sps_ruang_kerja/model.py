"""Bentuk & pembersihan masukan dari browser untuk RuangKerja dan ParameterAplikasi."""

from __future__ import annotations

from typing import Any

from sps_ruang_kerja import akses

MAKS_NAMA = 120
MAKS_CATATAN = 20_000
MAKS_DASHBOARD = 30
MAKS_PARAMETER = 10
MAKS_LABEL = 80
TIPE_PARAMETER = ("dropdown", "tanggal", "teks")


class DataSalah(ValueError):
    """Masukan tidak sah (pesan untuk pengguna)."""


def _teks(v: Any, maks: int) -> str:
    return str(v if v is not None else "").replace("\x00", "").strip()[:maks]


def _id_list(v: Any, maks: int) -> list[int]:
    if not isinstance(v, list):
        return []
    hasil: list[int] = []
    for x in v:
        try:
            n = int(x)
        except (TypeError, ValueError):
            continue
        if n > 0 and n not in hasil:
            hasil.append(n)
    return hasil[:maks]


def bersihkan_ruang_kerja(d: dict) -> dict:
    nama = _teks(d.get("nama"), MAKS_NAMA)
    if not nama:
        raise DataSalah("Nama ruang kerja wajib diisi.")
    dashboard_ids = _id_list(d.get("dashboard_ids"), MAKS_DASHBOARD)
    if not dashboard_ids:
        raise DataSalah("Pilih minimal satu dashboard untuk ruang kerja ini.")
    return {
        "nama": nama,
        "catatan": _teks(d.get("catatan"), MAKS_CATATAN),
        "dashboard_ids": dashboard_ids,
        "peran_boleh": akses.bersihkan_daftar(d.get("peran_boleh")),
        "pengguna_boleh": akses.bersihkan_daftar(d.get("pengguna_boleh")),
    }


def bersihkan_parameter(p: Any) -> dict:
    if not isinstance(p, dict):
        raise DataSalah("Parameter aplikasi tidak sah.")
    nama = _teks(p.get("nama"), MAKS_LABEL)
    kolom = _teks(p.get("kolom"), MAKS_LABEL).lower()
    tipe = p.get("tipe")
    if not nama or not kolom:
        raise DataSalah("Setiap parameter butuh nama & kolom filter.")
    if tipe not in TIPE_PARAMETER:
        raise DataSalah(f"Tipe parameter harus salah satu dari {', '.join(TIPE_PARAMETER)}.")
    return {"nama": nama, "kolom": kolom, "tipe": tipe}


def bersihkan_parameter_aplikasi(d: dict) -> dict:
    daftar = d.get("parameter")
    if not isinstance(daftar, list) or not daftar:
        raise DataSalah("Mode Aplikasi butuh minimal satu parameter.")
    parameter = [bersihkan_parameter(p) for p in daftar[:MAKS_PARAMETER]]
    return {
        "parameter": parameter,
        "peran_boleh": akses.bersihkan_daftar(d.get("peran_boleh")),
        "pengguna_boleh": akses.bersihkan_daftar(d.get("pengguna_boleh")),
    }
