"""Aturan mutu data dan karantina untuk ekstrak (D08, W22).

Aturan ditulis per ekstrak, satu per baris, di Pusat Kendali › Ekstrak › Mutu:

    tidak_kosong: nip
    unik: nip
    rentang: gaji 0 100000000
    daftar: status aktif,nonaktif
    pola: npwp ^\\d{15,16}$
    batas: 1                      (persen baris ditolak yang masih diterima; bawaan 1)

Pada penyegaran PENUH, data dimuat dulu ke tabel sementara lalu diperiksa. Baris yang melanggar aturan dipindah ke tabel
`<ekstrak>__ditolak` (kolom asli + `_alasan` + `_waktu`) dan TIDAK masuk ke hasil. Bila yang ditolak lebih dari batas, penyegaran
GAGAL dan hasil lama tetap dipakai (hasil lama tidak pernah diganti hasil yang gagal). Selalu berlaku:
    masuk = keluar + ditolak + disaring        (disaring = 0 untuk ekstrak; kolom itu ada agar rumusnya sama di Persiapan data)
Catatan jujur: ekstrak INKREMENTAL belum diperiksa aturan mutu (rentang waktunya digantikan sebagian, bukan seluruh tabel).
Baris dengan kunci ganda pada aturan `unik` ditolak SEMUANYA (bukan hanya salinannya) agar dipilah manusia di tabel ditolak.
"""
from __future__ import annotations

import re
from datetime import datetime

from sps_engine import tabel as T

JENIS = {"tidak_kosong": 1, "unik": 1, "rentang": 3, "daftar": 2, "pola": 2}
BATAS_BAWAAN = 1.0
MAKS_ATURAN = 30


class AturanSalah(ValueError):
    """Teks aturan tidak sah."""


class MutuGagal(ValueError):
    """Baris yang ditolak melebihi batas: penyegaran dibatalkan, hasil lama tetap."""


def _angka(teks: str, nama: str) -> float:
    try:
        return float(teks.replace(",", "."))
    except ValueError as exc:
        raise AturanSalah(f"{nama} harus angka: '{teks}'") from exc


def parse_teks(teks: str) -> dict:
    aturan, batas = [], BATAS_BAWAAN
    for no, baris in enumerate((teks or "").splitlines(), 1):
        baris = baris.strip()
        if not baris or baris.startswith("#"):
            continue
        jenis, _, sisa = baris.partition(":")
        jenis, sisa = jenis.strip().lower(), sisa.strip()
        if jenis == "batas":
            batas = _angka(sisa, "batas")
            if not 0 <= batas <= 100:
                raise AturanSalah("batas harus 0–100 (persen)")
            continue
        if jenis not in JENIS:
            raise AturanSalah(f"Baris {no}: jenis '{jenis}' tidak dikenal (pakai {', '.join(JENIS)}, batas)")
        kolom, _, param = sisa.partition(" ")
        kolom, param = kolom.strip(), param.strip()
        if not kolom:
            raise AturanSalah(f"Baris {no}: sebut nama kolomnya")
        a = {"jenis": jenis, "kolom": kolom}
        if jenis == "rentang":
            bagian = param.split()
            if len(bagian) != 2:
                raise AturanSalah(f"Baris {no}: rentang: kolom minimum maksimum")
            a["min"], a["maks"] = _angka(bagian[0], "minimum"), _angka(bagian[1], "maksimum")
            if a["min"] > a["maks"]:
                raise AturanSalah(f"Baris {no}: minimum lebih besar dari maksimum")
        elif jenis == "daftar":
            a["nilai"] = [x.strip() for x in param.split(",") if x.strip()]
            if not a["nilai"]:
                raise AturanSalah(f"Baris {no}: daftar nilai kosong")
        elif jenis == "pola":
            try:
                re.compile(param)
            except re.error as exc:
                raise AturanSalah(f"Baris {no}: pola tidak sah ({exc})") from exc
            if not param:
                raise AturanSalah(f"Baris {no}: pola kosong")
            a["pola"] = param
        aturan.append(a)
    if len(aturan) > MAKS_ATURAN:
        raise AturanSalah(f"Terlalu banyak aturan (maksimum {MAKS_ATURAN})")
    return {"aturan": aturan, "batas": batas}


def ke_teks(cfg: dict | None) -> str:
    if not cfg or not cfg.get("aturan"):
        return ""
    baris = []
    for a in cfg["aturan"]:
        if a["jenis"] == "rentang":
            baris.append(f"rentang: {a['kolom']} {a['min']:g} {a['maks']:g}")
        elif a["jenis"] == "daftar":
            baris.append(f"daftar: {a['kolom']} {','.join(a['nilai'])}")
        elif a["jenis"] == "pola":
            baris.append(f"pola: {a['kolom']} {a['pola']}")
        else:
            baris.append(f"{a['jenis']}: {a['kolom']}")
    baris.append(f"batas: {cfg.get('batas', BATAS_BAWAAN):g}")
    return "\n".join(baris)


def periksa_kolom(cfg: dict, kolom_ada: set[str]) -> None:
    hilang = sorted({a["kolom"] for a in cfg["aturan"]} - kolom_ada)
    if hilang:
        raise AturanSalah(f"Kolom tidak ada di ekstrak: {', '.join(hilang)}")


def _pelanggaran(a: dict, dup: dict[str, str]) -> str:
    c = T.kutip(a["kolom"])
    if a["jenis"] == "tidak_kosong":
        return f"(isNull({c}) OR toString({c}) = '')"
    if a["jenis"] == "rentang":
        return f"({c} < {a['min']!r} OR {c} > {a['maks']!r})"
    if a["jenis"] == "daftar":
        daftar = ", ".join(T.literal_ch("String", v) for v in a["nilai"])
        return f"(NOT (ifNull(toString({c}), '') IN ({daftar})))"
    if a["jenis"] == "pola":
        return f"(NOT match(ifNull(toString({c}), ''), {T.literal_ch('String', a['pola'])}))"
    return f"({c} IN (SELECT {c} FROM {dup[a['kolom']]}))"        # unik


def _alasan(a: dict) -> str:
    k = a["kolom"]
    if a["jenis"] == "rentang":
        return f"{k} di luar {a['min']:g}–{a['maks']:g}"
    return {"tidak_kosong": f"{k} kosong", "unik": f"{k} ganda", "daftar": f"{k} bukan nilai yang dibolehkan",
            "pola": f"{k} tidak cocok pola"}[a["jenis"]]


def terapkan(klien, db: str, sementara: str, ditolak: str, cfg: dict, hasil: dict) -> int:
    """Periksa tabel sementara `db`.`sementara`; pindahkan yang melanggar ke `ditolak`. Mengisi `hasil` dan mengembalikan jumlah keluar.
    Melempar MutuGagal bila ditolak > batas (tabel sementara dibiarkan untuk dibuang pemanggil)."""
    s = f"{db}.{T.kutip(sementara)}"
    d = f"{db}.{T.kutip(ditolak)}"
    tipe = T.tipe_tabel(klien, db, sementara)
    periksa_kolom(cfg, set(tipe))
    masuk = int(klien.kueri_df(f"SELECT count() AS n FROM {s}")["n"].iloc[0])
    sementara_dup: list[str] = []
    dup: dict[str, str] = {}
    try:
        for a in cfg["aturan"]:
            if a["jenis"] == "unik" and a["kolom"] not in dup:
                nama = f"{db}.{T.kutip(sementara + '__dup' + str(len(dup)))}"
                klien.perintah(f"DROP TABLE IF EXISTS {nama}")
                klien.perintah(f"CREATE TABLE {nama} ENGINE = Memory AS SELECT {T.kutip(a['kolom'])} FROM {s} "
                               f"GROUP BY {T.kutip(a['kolom'])} HAVING count() > 1")
                dup[a["kolom"]] = nama
                sementara_dup.append(nama)
        syarat = [_pelanggaran(a, dup) for a in cfg["aturan"]]
        gabung = " OR ".join(syarat) or "0"
        n_tolak = int(klien.kueri_df(f"SELECT count() AS n FROM {s} WHERE {gabung}")["n"].iloc[0]) if cfg["aturan"] else 0
        batas = float(cfg.get("batas", BATAS_BAWAAN))
        persen = (n_tolak / masuk * 100) if masuk else 0.0
        hasil.update(masuk=masuk, ditolak=n_tolak, disaring=0, persen=round(persen, 3), batas=batas, waktu=f"{datetime.now():%Y-%m-%d %H:%M:%S}")
        if persen > batas:
            hasil.update(keluar=0, gagal=True)
            raise MutuGagal(f"{n_tolak} dari {masuk} baris ({persen:.2f}%) melanggar aturan mutu, melebihi batas {batas:g}%. "
                            "Hasil lama tetap dipakai.")
        if n_tolak:
            alasan = "multiIf(" + ", ".join(f"{sy}, {T.literal_ch('String', _alasan(a))}" for sy, a in zip(syarat, cfg["aturan"])) + ", 'lainnya')"
            klien.perintah(f"DROP TABLE IF EXISTS {d}")
            klien.perintah(f"CREATE TABLE {d} ENGINE = MergeTree ORDER BY tuple() AS SELECT *, {alasan} AS _alasan, now() AS _waktu "
                           f"FROM {s} WHERE {gabung}")
            klien.perintah(f"ALTER TABLE {s} DELETE WHERE {gabung} SETTINGS mutations_sync = 2")
        else:
            klien.perintah(f"DROP TABLE IF EXISTS {d}")
        keluar = int(klien.kueri_df(f"SELECT count() AS n FROM {s}")["n"].iloc[0])
        hasil["keluar"] = keluar
        if masuk != keluar + n_tolak:
            hasil["gagal"] = True
            raise MutuGagal(f"Jumlah tidak cocok: masuk {masuk} ≠ keluar {keluar} + ditolak {n_tolak}. Hasil lama tetap dipakai.")
        return keluar
    finally:
        for nama in sementara_dup:
            klien.perintah(f"DROP TABLE IF EXISTS {nama}")


def gabung_ditolak(klien, db: str, ditolak: str, baru: str, kolom: str, literal: str) -> int:
    """Ekstrak inkremental: karantina lama di luar rentang (kolom < mulai atau kosong) dipertahankan, bagian rentang diganti
    hasil putaran ini (`baru`, bisa tidak ada bila tak ada yang ditolak). Mengembalikan jumlah baris karantina sesudahnya."""
    k = T.kutip(kolom)
    d, b = f"{db}.{T.kutip(ditolak)}", f"{db}.{T.kutip(baru)}"
    lama, ada_baru = T.ada(klien, db, ditolak), T.ada(klien, db, baru)
    if ada_baru:
        if lama:
            klien.perintah(f"INSERT INTO {b} SELECT * FROM {d} WHERE {k} < {literal} OR {k} IS NULL")
            klien.perintah(f"DROP TABLE {d}")
        klien.perintah(f"RENAME TABLE {b} TO {d}")
    elif lama:
        klien.perintah(f"ALTER TABLE {d} DELETE WHERE {k} >= {literal} SETTINGS mutations_sync = 2")
    if not T.ada(klien, db, ditolak):
        return 0
    n = int(klien.kueri_df(f"SELECT count() AS n FROM {d}")["n"].iloc[0])
    if n == 0:
        klien.perintah(f"DROP TABLE {d}")
    return n


def ringkas_teks(r: dict | None) -> str:
    if not r or "masuk" not in r:
        return ""
    return f"masuk {r['masuk']:,} = keluar {r.get('keluar', 0):,} + ditolak {r['ditolak']:,} + disaring {r.get('disaring', 0):,}".replace(",", ".")
