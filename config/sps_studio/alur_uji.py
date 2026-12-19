"""Uji alur v2 (PK 3.1 + 3.2) tanpa database: dipakai sps_uji.py dan bisa dijalankan sendiri di container."""

from __future__ import annotations

from sqlalchemy import column, table

from sps_ai import alat

from . import alur, prep

LAMA = [
    {"jenis": "bersihkan", "kolom": "kd", "aksi": "trim"},
    {"jenis": "filter", "kolom": "total", "op": ">", "nilai": 10},
    {"jenis": "gabung", "dataset_id": 7, "tipe": "left", "kunci": [{"kiri": "kd", "kanan": "KD"}], "kolom": ["NM"]},
    {"jenis": "hitung", "nama": "rasio", "rumus": "total / 2"},
    {"jenis": "gabung", "dataset_id": 8, "tipe": "inner", "kunci": [{"kiri": "kd", "kanan": "kd"}], "kolom": []},
    {"jenis": "agregasi", "kelompok": ["NM"], "ukuran": [{"kolom": "rasio", "agg": "SUM"}]},
]
KOLOM = {1: ["kd", "total"], 7: ["KD", "NM"], 8: ["kd", "tag"]}


def _sumber(dataset_id: int, alias: str):
    k = KOLOM[dataset_id]
    return table(f"t{dataset_id}", *[column(x) for x in k]).alias(alias), k


def _sql(a) -> str:
    return str(a.query.compile(compile_kwargs={"literal_binds": True}))


def _salah(graf, kata: str, db=None) -> None:
    try:
        alur.periksa(graf, db)
    except alat.InputSalah as exc:
        if kata not in str(exc):
            raise RuntimeError(f"pesan galat tak terduga: {exc} (harap memuat '{kata}')") from None
        return
    raise RuntimeError(f"graf seharusnya ditolak ({kata})")


def jalankan() -> str:
    # 1. alur lama -> graf -> langkah setara -> SQL IDENTIK
    dasar = table("t1", *[column(x) for x in KOLOM[1]]).alias("dasar")
    lama = prep.terapkan(dasar, KOLOM[1], LAMA, _sumber)
    kasus = [LAMA, LAMA[:2], LAMA[2:3], [], LAMA[:1] + LAMA[2:3] + [{"jenis": "agregasi", "kelompok": ["NM"], "ukuran": [{"kolom": "total", "agg": "SUM"}]}]]
    for l in kasus:
        graf = alur.dari_langkah(1, l)
        alur.periksa(graf)
        utama, setara = alur.jalur_hasil(graf)
        if utama != 1 or setara != l:
            raise RuntimeError(f"alur lama tidak kembali utuh: {l!r} -> {setara!r}")
        a = prep.terapkan(dasar, KOLOM[1], l, _sumber)
        b = prep.terapkan(dasar, KOLOM[1], setara, _sumber)
        if _sql(a) != _sql(b) or a.kolom != b.kolom or a.asal != b.asal or a.gabung != b.gabung:
            raise RuntimeError("SQL alur lama berbeda setelah lewat graf")
    if alur.langkah_setara(LAMA, 1) != (1, LAMA):
        raise RuntimeError("normalkan() gagal membaca alur lama")
    if len(alur.dari_langkah(1, LAMA)["node"]) != 9:
        raise RuntimeError("jumlah node konversi tidak sesuai")
    # 2. validasi
    g = alur.dari_langkah(1, LAMA)
    alur.periksa(g, lambda i: "db1")
    _salah(g, "database yang sama", lambda i: f"db{i}")
    siklus = {**g, "sisi": g["sisi"] + [{"dari": "g2", "ke": "b1"}]}
    _salah(siklus, "tepat 1 sisi masuk")                     # b1 kini punya dua sisi masuk
    kecil = {"versi": 2, "node": [{"id": "a", "jenis": "bersihkan"}, {"id": "b", "jenis": "bersihkan"},
                                  {"id": "s", "jenis": "sumber", "dataset_id": 1}, {"id": "h", "jenis": "hasil", "nama": "x"}],
             "sisi": [{"dari": "s", "ke": "a"}, {"dari": "a", "ke": "b"}, {"dari": "b", "ke": "a"}]}
    _salah(kecil, "tepat 1 sisi masuk")
    putar = {"versi": 2, "node": [{"id": "a", "jenis": "bersihkan"}, {"id": "b", "jenis": "bersihkan"},
                                  {"id": "h", "jenis": "hasil", "nama": "x"}],
             "sisi": [{"dari": "a", "ke": "b"}, {"dari": "b", "ke": "a"}, {"dari": "b", "ke": "h"}]}
    _salah(putar, "siklus")
    besar = alur.dari_langkah(1, [])
    besar["node"] = [{"id": f"b{i}", "jenis": "bersihkan"} for i in range(21)]
    _salah(besar, "1-20 node")
    _salah({"versi": 2, "node": [{"id": "s", "jenis": "sumber", "dataset_id": 1}], "sisi": []}, "minimal satu node hasil")
    tanpa_kanan = {**g, "sisi": [e for e in g["sisi"] if e.get("sisi") != "kanan" or e["ke"] != "g1"]}
    _salah(tanpa_kanan, "tepat 2 sisi masuk")
    ganda = alur.dari_langkah(1, [])
    ganda["node"].append({"id": "h2", "jenis": "hasil", "nama": "kedua"})
    ganda["sisi"].append({"dari": "s1", "ke": "h2"})
    alur.periksa(ganda)                                       # hasil ganda sah
    if alur.urutan_topologis(g)[0] != "s1" or alur.urutan_topologis(g)[-1] != "h1":
        raise RuntimeError("urutan topologis salah")
    return f"{len(kasus)} alur lama identik via graf, 7 aturan validasi, hasil ganda sah"
