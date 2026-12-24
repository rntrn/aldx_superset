"""Uji alur v2: PK 3.1 - 3.3 tanpa database Superset (`jalankan`, SQLite sementara) dan PK 3.4 matriks hak akses terhadap
Superset sungguhan (`jalankan_nyata`: role/user/RLS asli, data di SQLite sementara). Dipakai sps_uji.py; bisa dijalankan sendiri:

    docker exec <kontainer> python -m sps_studio.alur_uji      (di folder /app/pythonpath, dalam konteks aplikasi Superset)
"""

from __future__ import annotations

import numpy as np
from sqlalchemy import column, table

from sps_ai import alat

from . import alur, prep, profil, saran_ai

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
    # ml_prediksi (PK B, "Coba Prediksi"): hanya boleh tersambung dari hasil, tanpa sisi keluar, field wajib ada
    mlp = {**g, "node": g["node"] + [{"id": "m1", "jenis": "ml_prediksi", "kolom_target": "total",
                                      "pendekatan_terpilih": "p", "ringkasan_ai": "perkiraan x"}],
           "sisi": g["sisi"] + [{"dari": "h1", "ke": "m1"}]}
    alur.periksa(mlp)                                         # sah: hasil -> ml_prediksi
    dua_keluar = {**mlp, "node": mlp["node"] + [{"id": "m2", "jenis": "ml_prediksi", "kolom_target": "total",
                                                 "pendekatan_terpilih": "p", "ringkasan_ai": "perkiraan y"}],
                 "sisi": mlp["sisi"] + [{"dari": "h1", "ke": "m2"}]}
    _salah(dua_keluar, "tidak boleh punya sisi keluar (kecuali satu node ml_prediksi)")
    bukan_hasil = {**mlp, "sisi": [e for e in mlp["sisi"] if e != {"dari": "h1", "ke": "m1"}] + [{"dari": "s1", "ke": "m1"}]}
    _salah(bukan_hasil, "harus tersambung dari node hasil")
    tanpa_target = {**mlp, "node": [n for n in mlp["node"] if n["id"] != "m1"] +
                    [{"id": "m1", "jenis": "ml_prediksi", "ringkasan_ai": "perkiraan x"}]}
    _salah(tanpa_target, "butuh kolom_target")
    tanpa_ringkasan = {**mlp, "node": [n for n in mlp["node"] if n["id"] != "m1"] +
                       [{"id": "m1", "jenis": "ml_prediksi", "kolom_target": "total"}]}
    _salah(tanpa_ringkasan, "butuh ringkasan_ai")
    ganda = alur.dari_langkah(1, [])
    ganda["node"].append({"id": "h2", "jenis": "hasil", "nama": "kedua"})
    ganda["sisi"].append({"dari": "s1", "ke": "h2"})
    alur.periksa(ganda)                                       # hasil ganda sah
    if alur.urutan_topologis(g)[0] != "s1" or alur.urutan_topologis(g)[-1] != "h1":
        raise RuntimeError("urutan topologis salah")
    # zona (PK D): pengelompokan visual node, murni opsional dan tidak ikut dikompilasi
    alur.periksa(g)                                           # graf tanpa 'zona' sama sekali tetap sah (kompatibel mundur)
    zg = {**g, "zona": [{"id": "z1", "nama": "Zona A", "warna": "#2B5DB0"}],
          "node": [{**n, "zona_id": "z1"} if n["id"] == "s1" else n for n in g["node"]]}
    ind = alur.periksa(zg)
    if "z1" not in ind["zona"]:
        raise RuntimeError("zona sah tidak masuk indeks periksa()")
    _salah({**zg, "node": [{**n, "zona_id": "tak_ada"} if n["id"] == "s1" else n for n in zg["node"]]}, "zona 'tak_ada' tidak ada")
    _salah({**zg, "zona": [{"id": "z1", "nama": "", "warna": "#2B5DB0"}]}, "belum diberi nama")
    _salah({**zg, "zona": [{"id": "z1", "nama": "Zona A", "warna": "biru"}]}, "kode heksa")
    _salah({**zg, "zona": [{"id": "z1", "nama": "Zona A", "warna": "#2B5DB0"}, {"id": "z1", "nama": "Lain", "warna": "#111111"}]}, "dipakai dua kali")
    n3 = _uji_node()
    n3b = _uji_node_sql()
    n4 = _uji_api()
    n5 = _uji_profil()
    n6 = _uji_saran()
    n7 = _uji_berkas()
    n8 = _uji_ml_prediksi()
    n9 = _uji_besar()
    return (f"{len(kasus)} alur lama identik via graf, 7 aturan validasi + 4 aturan zona (PK D), hasil ganda sah; "
            f"{n3}; {n3b}; {n4}; {n5}; {n6}; {n7}; {n8}; {n9}")


# --- PK 3.3: cabang kanan, union, pivot, unpivot ---------------------------------------------------
class _Kol:
    def __init__(self, nama):
        self.column_name, self.is_active, self.expression = nama, True, None


class _DbTiruan:
    def get_dialect(self):
        return None            # dialek generik: cukup untuk menyusun teks SQL (node sql) tanpa database Superset


class _Ds:
    """Dataset tiruan: cukup untuk jalur data mentah (pakai_rls=False) tanpa database Superset."""
    def __init__(self, id_, kolom):
        self.id, self.database_id, self.table_name, self.schema, self.sql, self.catalog = id_, 1, f"t{id_}", None, None, None
        self.columns = [_Kol(k) for k in kolom]
        self.database = _DbTiruan()


DS = {1: ["kd", "total", "tgl"], 7: ["KD", "NM"], 8: ["kd", "tag"], 9: ["KD", "total"]}
BARIS = {
    1: [("A", 10, "2026-01-01"), ("B", 20, "2026-01-02"), ("A", 5, "2026-01-03")],
    7: [("A", "Alfa"), ("B", "Beta")],
    8: [("A", "x"), ("A", "y"), ("C", "z")],
    9: [("B", 7), ("C", 9)],
}


def _graf(node, sisi):
    return {"versi": 2, "node": node, "sisi": sisi}


def _jalankan(graf, id_hasil=None, t=1):
    """Susun graf (data mentah, tanpa RLS) dan jalankan di SQLite; kembalikan (Alur, SQL, baris)."""
    import sqlite3
    lama = alat._dataset
    alat._dataset = lambda i: _Ds(i, DS[i])
    try:
        a = alur.susun(_Ds(t, DS[t]), graf, id_hasil, pakai_rls=False)
    finally:
        alat._dataset = lama
    sql = _sql(a)
    db = sqlite3.connect(":memory:")
    for i, k in DS.items():
        db.execute(f"create table t{i} ({', '.join(k)})")
        db.executemany(f"insert into t{i} values ({', '.join('?' * len(k))})", BARIS[i])
    return a, sql, db.execute(sql).fetchall()


def _kenal(graf, kata: str):
    lama = alat._dataset
    alat._dataset = lambda i: _Ds(i, DS[i])
    try:
        alur.susun(_Ds(1, DS[1]), graf, pakai_rls=False)
    except alat.InputSalah as exc:
        if kata not in str(exc):
            raise RuntimeError(f"galat tak terduga: {exc} (harap memuat '{kata}')") from None
        return
    finally:
        alat._dataset = lama
    raise RuntimeError(f"seharusnya ditolak: {kata}")


def _yakin(kondisi, pesan):
    if not kondisi:
        raise RuntimeError(pesan)


def _uji_node() -> str:
    s1 = {"id": "s1", "jenis": "sumber", "dataset_id": 1}
    s8 = {"id": "s8", "jenis": "sumber", "dataset_id": 8}
    s9 = {"id": "s9", "jenis": "sumber", "dataset_id": 9}
    s7 = {"id": "s7", "jenis": "sumber", "dataset_id": 7}
    h = {"id": "h1", "jenis": "hasil", "nama": "hasil"}

    # (a) gabung dengan cabang di sisi kanan: sumber 8 difilter lalu digabung; hasil dijalankan
    f8 = {"id": "b8", "jenis": "bersihkan", "langkah": [{"jenis": "filter", "kolom": "tag", "op": "==", "nilai": "x"}]}
    g = {"id": "g1", "jenis": "gabung", "tipe": "left", "kunci": [{"kiri": "kd", "kanan": "kd"}], "kolom": ["tag"]}
    graf = _graf([s1, s8, f8, g, h], [{"dari": "s1", "ke": "g1", "sisi": "kiri"}, {"dari": "s8", "ke": "b8"},
                                      {"dari": "b8", "ke": "g1", "sisi": "kanan"}, {"dari": "g1", "ke": "h1"}])
    a, sql, baris = _jalankan(graf)
    _yakin(a.kolom == ["kd", "total", "tgl", "tag"], f"kolom gabung cabang salah: {a.kolom}")
    _yakin(sorted(baris) == sorted([("A", 10, "2026-01-01", "x"), ("A", 5, "2026-01-03", "x"), ("B", 20, "2026-01-02", None)]),
           f"baris gabung cabang salah: {baris}")
    _yakin(a.gabung == [(8, "left", {"kd": "kd"})] and a.asal["tag"] == "#8:tag", f"catatan akses gabung cabang: {a.gabung} {a.asal}")

    # (b) gabung cabang yang berisi gabung lagi (3 sumber): semua dataset cabang tercatat & ikut 'left'
    g78 = {"id": "g78", "jenis": "gabung", "tipe": "inner", "kunci": [{"kiri": "kd", "kanan": "KD"}], "kolom": ["NM"]}
    graf = _graf([s1, s8, s7, g78, g, h], [
        {"dari": "s8", "ke": "g78", "sisi": "kiri"}, {"dari": "s7", "ke": "g78", "sisi": "kanan"},
        {"dari": "s1", "ke": "g1", "sisi": "kiri"}, {"dari": "g78", "ke": "g1", "sisi": "kanan"}, {"dari": "g1", "ke": "h1"}])
    graf["node"][4] = {**g, "kolom": ["tag", "NM"]}
    a, sql, baris = _jalankan(graf)
    _yakin({i for i, _, _ in a.gabung} == {7, 8} and all(t == "left" for _, t, _ in a.gabung), f"akses cabang bersarang: {a.gabung}")
    _yakin(len(baris) == 5 and ("A", 10, "2026-01-01", "y", "Alfa") in baris and ("B", 20, "2026-01-02", None, None) in baris and a.kolom == ["kd", "total", "tgl", "tag", "NM"], f"hasil cabang bersarang: {baris}")

    # (c) union: kolom dicocokkan nama (huruf besar/kecil diabaikan), hanya kolom bersama; tipe disamakan
    u = {"id": "u1", "jenis": "union", "tipe": {"total": "angka"}}
    pk = {"id": "p9", "jenis": "bersihkan", "langkah": [{"jenis": "ganti_nama", "dari": "KD", "ke": "kd"}]}
    graf = _graf([s1, s9, pk, u, h], [{"dari": "s1", "ke": "u1", "sisi": "kiri"}, {"dari": "s9", "ke": "p9"},
                                      {"dari": "p9", "ke": "u1", "sisi": "kanan"}, {"dari": "u1", "ke": "h1"}])
    a, sql, baris = _jalankan(graf)
    _yakin(a.kolom == ["kd", "total"] and len(baris) == 5 and "UNION ALL" in sql, f"union salah: {a.kolom} {baris}")
    _yakin(("C", 9.0) in baris and a.asal["total"] is None and a.asal["kd"] == "kd", f"asal union salah: {a.asal}")
    _yakin(a.gabung == [(9, "union", {"kd": "kd", "total": "total"})], f"catatan akses union: {a.gabung}")
    graf["node"][3] = {**u, "semua": False}
    a, sql, baris = _jalankan(graf)
    _yakin("UNION ALL" not in sql and "UNION" in sql, "union tanpa ALL harus memakai UNION")
    # union tanpa ganti nama: KD (sumber 9) dan kd (sumber 1) tetap cocok
    graf2 = _graf([s1, s9, u, h], [{"dari": "s1", "ke": "u1", "sisi": "kiri"}, {"dari": "s9", "ke": "u1", "sisi": "kanan"},
                                   {"dari": "u1", "ke": "h1"}])
    a, _, baris = _jalankan(graf2)
    _yakin(a.kolom == ["kd", "total"] and len(baris) == 5, f"union beda huruf besar/kecil: {a.kolom}")
    # union tanpa kolom sama ditolak
    graf3 = _graf([s1, s7, {"id": "u1", "jenis": "union"}, h], [
        {"dari": "s1", "ke": "u1", "sisi": "kiri"}, {"dari": "s7", "ke": "u1", "sisi": "kanan"}, {"dari": "u1", "ke": "h1"}])
    graf3["node"][1] = {"id": "s7", "jenis": "sumber", "dataset_id": 7}
    DS_lama = DS[7]
    DS[7] = ["NM2", "X"]
    try:
        _kenal(graf3, "kolom bernama sama")
    finally:
        DS[7] = DS_lama

    # (d) pivot: nilai kolom pivot -> kolom baru
    pv = {"id": "pv", "jenis": "pivot", "kelompok": ["tgl"], "kolom": "kd", "nilai": ["A", "B"],
          "ukuran": {"kolom": "total", "agg": "SUM"}}
    graf = _graf([s1, pv, h], [{"dari": "s1", "ke": "pv"}, {"dari": "pv", "ke": "h1"}])
    a, sql, baris = _jalankan(graf)
    _yakin(a.kolom == ["tgl", "A", "B"] and sorted(baris) == [("2026-01-01", 10, None), ("2026-01-02", None, 20), ("2026-01-03", 5, None)],
           f"pivot salah: {a.kolom} {baris}")
    _yakin(a.asal == {"tgl": "tgl", "A": None, "B": None}, "pivot: kolom baru harus turunan")
    _kenal(_graf([s1, {**pv, "nilai": ["A", "a"]}, h], graf["sisi"]), "bentrok")

    # (e) unpivot: kolom -> baris
    up = {"id": "up", "jenis": "unpivot", "tetap": ["kd"], "kolom": ["total", "tgl"], "nama_kolom": "ukuran", "nama_nilai": "isi"}
    graf = _graf([s1, up, h], [{"dari": "s1", "ke": "up"}, {"dari": "up", "ke": "h1"}])
    a, sql, baris = _jalankan(graf)
    _yakin(a.kolom == ["kd", "ukuran", "isi"] and len(baris) == 6 and ("A", "total", "10") in baris, f"unpivot salah: {baris}")
    _yakin(a.asal == {"kd": "kd", "ukuran": None, "isi": None}, "unpivot: asal salah")

    # (f) pivot membuang kolom hak akses -> penyimpanan harus ditolak oleh pemetaan hak akses yang sama dengan alur lama
    class _T:
        table_name = "t1"
    pv_ok = {**pv, "kelompok": ["kd"], "kolom": "tgl", "nilai": ["2026-01-01"]}
    a, _, _ = _jalankan(_graf([s1, pv_ok, h], [{"dari": "s1", "ke": "pv"}, {"dari": "pv", "ke": "h1"}]))
    _yakin(prep._petakan(_T, {"cabang": "kd"}, a.asal, lambda k: k) == {"cabang": "kd"}, "kolom akses kelompok pivot harus tetap")
    a, _, _ = _jalankan(_graf([s1, pv, h], [{"dari": "s1", "ke": "pv"}, {"dari": "pv", "ke": "h1"}]))
    try:
        prep._petakan(_T, {"cabang": "kd"}, a.asal, lambda k: k)
    except alat.InputSalah:
        pass
    else:
        raise RuntimeError("pivot yang membuang kolom akses harus ditolak")

    # (g) RLS cabang & union: aturan akses dataset kanan terpenuhi lewat kolom pasangan (kunci / nama sama)
    class _K:
        table_name = "t8"
    graf = _graf([s1, s8, g, h], [{"dari": "s1", "ke": "g1", "sisi": "kiri"}, {"dari": "s8", "ke": "g1", "sisi": "kanan"},
                                  {"dari": "g1", "ke": "h1"}])
    graf["node"][2] = {**g, "tipe": "inner"}
    a, _, _ = _jalankan(graf)
    (id8, t8, pas8), = a.gabung
    _yakin(prep._petakan(_K, {"cabang": "kd"}, a.asal, lambda k: prep.asal_kanan(8, k), pas8) == {"cabang": "kd"},
           "akses sisi kanan lewat kunci gabung")
    class _U:
        table_name = "t9"
    graf = _graf([s1, s9, u, h], [{"dari": "s1", "ke": "u1", "sisi": "kiri"}, {"dari": "s9", "ke": "u1", "sisi": "kanan"},
                                  {"dari": "u1", "ke": "h1"}])
    a, _, _ = _jalankan(graf)
    (id9, t9, pas9), = a.gabung
    _yakin(prep._petakan(_U, {"cabang": "KD"}, a.asal, lambda k: prep.asal_kanan(9, k), pas9) == {"cabang": "kd"},
           "akses sisi kanan union lewat kolom bernama sama")
    # kolom akses dataset kanan tidak punya pasangan di hasil -> ditolak
    graf_b = _graf([s1, s9, {"id": "p", "jenis": "bersihkan", "langkah": [{"jenis": "pilih", "kolom": ["total"]}]}, u, h], [
        {"dari": "s1", "ke": "u1", "sisi": "kiri"}, {"dari": "s9", "ke": "p"}, {"dari": "p", "ke": "u1", "sisi": "kanan"},
        {"dari": "u1", "ke": "h1"}])
    a, _, _ = _jalankan(graf_b)
    _yakin(a.kolom == ["total"], "union setelah pilih harus hanya memuat kolom bersama")
    try:
        prep._petakan(_T, {"cabang": "kd"}, a.asal, lambda k: k)
    except alat.InputSalah:
        pass
    else:
        raise RuntimeError("hasil tanpa kolom akses harus ditolak")

    # (h) validasi baru: union 1 sisi, siklus lewat cabang, pivot tanpa nilai, batas ekspansi, langkah terlarang
    _salah(_graf([s1, {"id": "u1", "jenis": "union"}, h], [{"dari": "s1", "ke": "u1", "sisi": "kiri"}, {"dari": "u1", "ke": "h1"}]),
           "tepat 2 sisi masuk")
    _salah(_graf([s1, {"id": "g1", "jenis": "gabung"}, {"id": "u1", "jenis": "union"}, h], [
        {"dari": "s1", "ke": "g1", "sisi": "kiri"}, {"dari": "u1", "ke": "g1", "sisi": "kanan"},
        {"dari": "g1", "ke": "u1", "sisi": "kiri"}, {"dari": "s1", "ke": "u1", "sisi": "kanan"}, {"dari": "u1", "ke": "h1"}]), "siklus")
    _salah(_graf([s1, {"id": "pv", "jenis": "pivot", "nilai": []}, h], [{"dari": "s1", "ke": "pv"}, {"dari": "pv", "ke": "h1"}]), "daftar nilai")
    _salah(_graf([s1, {"id": "up", "jenis": "unpivot"}, h], [{"dari": "s1", "ke": "up"}, {"dari": "up", "ke": "h1"}]), "minimal satu kolom")
    _salah(_graf([s1, {"id": "b", "jenis": "bersihkan", "langkah": [{"jenis": "union"}]}, h], [{"dari": "s1", "ke": "b"}, {"dari": "b", "ke": "h1"}]),
           "node sendiri")
    # 7 gabung berantai yang memakai sisi sebelumnya di kiri DAN kanan: 2^7 salinan -> ditolak
    node, sisi, sebelum = [s1], [], "s1"
    for i in range(8):
        nid = f"u{i}"
        node.append({"id": nid, "jenis": "union"})
        sisi += [{"dari": sebelum, "ke": nid, "sisi": "kiri"}, {"dari": sebelum, "ke": nid, "sisi": "kanan"}]
        sebelum = nid
    _salah(_graf(node + [h], sisi + [{"dari": sebelum, "ke": "h1"}]), "terlalu rumit")
    # sumber di database lain ditolak (sisi kanan cabang ikut diperiksa)
    graf = _graf([s1, s9, u, h], [{"dari": "s1", "ke": "u1", "sisi": "kiri"}, {"dari": "s9", "ke": "u1", "sisi": "kanan"},
                                  {"dari": "u1", "ke": "h1"}])
    _salah(graf, "database yang sama", lambda i: f"db{i}")
    # dua hasil dari satu cabang yang dipakai bersama
    ganda = _graf([s1, s9, u, h, {"id": "h2", "jenis": "hasil", "nama": "dua"}], [
        {"dari": "s1", "ke": "u1", "sisi": "kiri"}, {"dari": "s9", "ke": "u1", "sisi": "kanan"},
        {"dari": "u1", "ke": "h1"}, {"dari": "s9", "ke": "h2"}])
    a2, _, b2 = _jalankan(ganda, "h2", t=9)
    _yakin(a2.kolom == ["KD", "total"] and len(b2) == 2, "hasil kedua dari cabang bersama salah")
    return "gabung cabang (bersarang), union, pivot, unpivot dijalankan di SQLite + RLS cabang/union + batas ekspansi"


# --- PK A: node sql (query bebas atas node sumber, dirujuk lewat id node sebagai nama tabel) -----------
def _uji_node_sql() -> str:
    s1 = {"id": "s1", "jenis": "sumber", "dataset_id": 1}
    s7 = {"id": "s7", "jenis": "sumber", "dataset_id": 7}
    h = {"id": "h1", "jenis": "hasil", "nama": "hasil"}

    # (a) satu sumber: filter + ganti nama lewat SQL bebas; kolom yang tidak diubah tetap mewarisi asal (passthrough)
    q1 = {"id": "q1", "jenis": "sql", "node_masuk": ["s1"], "sql_teks": "SELECT kd, total AS jumlah FROM s1 WHERE total > 5"}
    graf = _graf([s1, q1, h], [{"dari": "s1", "ke": "q1"}, {"dari": "q1", "ke": "h1"}])
    a, sql, baris = _jalankan(graf)
    _yakin(a.kolom == ["kd", "jumlah"] and sorted(baris) == [("A", 10), ("B", 20)], f"sql node satu sumber salah: {baris}")
    _yakin(a.asal == {"kd": "kd", "jumlah": "total"}, f"asal node sql (passthrough kolom apa adanya) salah: {a.asal}")

    # (b) dua sumber: gabung lewat SQL bebas, dirujuk sebagai id node masing-masing; tanpa passthrough (turunan semua)
    q2 = {"id": "q2", "jenis": "sql", "node_masuk": ["s1", "s7"],
          "sql_teks": "SELECT s1.kd AS kd, s7.NM AS nama FROM s1 JOIN s7 ON s1.kd = s7.KD"}
    graf2 = _graf([s1, s7, q2, h], [{"dari": "s1", "ke": "q2"}, {"dari": "s7", "ke": "q2"}, {"dari": "q2", "ke": "h1"}])
    a, sql, baris = _jalankan(graf2)
    _yakin(a.kolom == ["kd", "nama"] and sorted(baris) == [("A", "Alfa"), ("A", "Alfa"), ("B", "Beta")], f"sql node dua sumber salah: {baris}")
    _yakin(a.asal == {"kd": None, "nama": None}, f"sql node dua sumber: kolom harus turunan (tanpa passthrough): {a.asal}")
    _yakin(a.gabung == [(7, "inner", {})], f"sql node dua sumber: cabang tambahan harus tercatat sebagai gabung: {a.gabung}")

    # (c) kolom akses sisi tambahan (sumber 7) yang tidak dipertahankan apa adanya -> ditolak saat pemetaan hak akses
    class _K:
        table_name = "t7"
    try:
        prep._petakan(_K, {"cabang": "NM"}, a.asal, lambda k: prep.asal_kanan(7, k))
    except alat.InputSalah:
        pass
    else:
        raise RuntimeError("sql node dua sumber: kolom akses sisi tambahan yang tidak dipertahankan harus ditolak")

    # (d) sql node BUKAN simpul akhir: diikuti langkah bersihkan biasa
    q3 = {"id": "q3", "jenis": "sql", "node_masuk": ["s1"], "sql_teks": "SELECT kd, total FROM s1"}
    b3 = {"id": "b3", "jenis": "bersihkan", "langkah": [{"jenis": "filter", "kolom": "total", "op": ">", "nilai": 10}]}
    graf3 = _graf([s1, q3, b3, h], [{"dari": "s1", "ke": "q3"}, {"dari": "q3", "ke": "b3"}, {"dari": "b3", "ke": "h1"}])
    a, sql, baris = _jalankan(graf3)
    _yakin(a.kolom == ["kd", "total"] and baris == [("B", 20)], f"sql node diikuti bersihkan salah: {baris}")

    # (e) validasi: tabel di luar node_masuk, DDL/DML, node_masuk dobel, node_masuk bukan sumber, sisi masuk tak sesuai
    _salah(_graf([s1, {"id": "q4", "jenis": "sql", "node_masuk": ["s1"], "sql_teks": "SELECT a FROM zzz"}, h],
                 [{"dari": "s1", "ke": "q4"}, {"dari": "q4", "ke": "h1"}]), "tidak ada di daftar node sumber")
    _salah(_graf([s1, {"id": "q5", "jenis": "sql", "node_masuk": ["s1"], "sql_teks": "DROP TABLE s1"}, h],
                 [{"dari": "s1", "ke": "q5"}, {"dari": "q5", "ke": "h1"}]), "DDL/DML")
    _salah(_graf([s1, {"id": "q6", "jenis": "sql", "node_masuk": ["s1"], "sql_teks": "SELECT a FROM s1; DROP TABLE s1"}, h],
                 [{"dari": "s1", "ke": "q6"}, {"dari": "q6", "ke": "h1"}]), "satu pernyataan")
    _salah(_graf([s1, {"id": "q7", "jenis": "sql", "node_masuk": ["s1"], "sql_teks": "SELECT * FROM s1"}, h],
                 [{"dari": "s1", "ke": "q7"}, {"dari": "q7", "ke": "h1"}]), "tanpa SELECT *")
    _salah(_graf([s1, {"id": "q8", "jenis": "sql", "node_masuk": ["s1", "s1"], "sql_teks": "SELECT kd FROM s1"}, h],
                 [{"dari": "s1", "ke": "q8"}, {"dari": "q8", "ke": "h1"}]), "dua kali")
    b9 = {"id": "b9", "jenis": "bersihkan", "langkah": []}
    _salah(_graf([s1, b9, {"id": "q9", "jenis": "sql", "node_masuk": ["b9"], "sql_teks": "SELECT kd FROM b9"}, h],
                 [{"dari": "s1", "ke": "b9"}, {"dari": "b9", "ke": "q9"}, {"dari": "q9", "ke": "h1"}]), "harus berjenis sumber")
    _salah(_graf([s1, {"id": "q10", "jenis": "sql", "node_masuk": ["s1"], "sql_teks": "SELECT kd FROM s1"}, h], []),
           "sisi masuk harus persis sama")
    _salah(_graf([s1, {"id": "q11", "jenis": "sql", "node_masuk": [], "sql_teks": "SELECT kd FROM s1"}, h],
                 [{"dari": "s1", "ke": "q11"}, {"dari": "q11", "ke": "h1"}]), "minimal satu node sumber")
    return "node sql (PK A): satu & dua sumber dijalankan di SQLite (passthrough akses hanya satu sumber), tabel/DDL/dobel/bukan-sumber/sisi ditolak"


# --- PK 3.7: lapisan API (pilih node/hasil, muat) ---------------------------------------------------
def _uji_api() -> str:
    import json
    s1 = {"id": "s1", "jenis": "sumber", "dataset_id": 1}
    b = {"id": "b1", "jenis": "bersihkan", "langkah": [{"jenis": "filter", "kolom": "total", "op": ">", "nilai": 5}]}
    h = {"id": "h1", "jenis": "hasil", "nama": "hasil"}
    graf = _graf([s1, b, h], [{"dari": "s1", "ke": "b1"}, {"dari": "b1", "ke": "h1"}])
    lama = alat._dataset
    alat._dataset = lambda i: _Ds(i, DS[i])
    try:
        g, ind, nid, t = alur._siapkan(graf, None, hanya_hasil=True)
        _yakin(nid == "h1" and t.id == 1, "hasil bawaan salah")
        g, ind, nid, t = alur._siapkan(graf, "b1", hanya_hasil=False)      # pratinjau boleh sampai node tengah
        a = alur._alur_node(t, ind, "b1", False, [0])
        _yakin(a.kolom == ["kd", "total", "tgl"], "kolom node tengah salah")
        for node, hanya, kata in (("b1", True, "Hasil 'b1' tidak ada"), ("zz", False, "Node 'zz' tidak ada")):
            try:
                alur._siapkan(graf, node, hanya)
            except alat.InputSalah as exc:
                _yakin(kata in str(exc), f"pesan salah: {exc}")
            else:
                raise RuntimeError("node yang tidak sah harus ditolak")
        try:
            alur._siapkan([{"jenis": "filter"}], None, True)
        except alat.InputSalah:
            pass
        else:
            raise RuntimeError("alur lama (daftar) harus ditolak oleh API v2")
        # muat: graf kembali utuh; dataset biasa / extra rusak -> None
        d = _Ds(5, DS[1])
        d.extra = json.dumps({alur.KUNCI_EKSTRA: graf})
        alat._dataset = lambda i: d
        _yakin(alur.muat(5)["graf"] == graf, "muat tidak mengembalikan graf")
        d.extra = "bukan json"
        _yakin(alur.muat(5)["graf"] is None, "extra rusak harus jadi None")
        d.extra = json.dumps({alur.KUNCI_EKSTRA: {"versi": 1}})
        _yakin(alur.muat(5)["graf"] is None, "versi lain harus jadi None")
        d.extra = None
        _yakin(alur.muat(5)["graf"] is None, "tanpa extra harus None")
    finally:
        alat._dataset = lama
    return "API alur: pilih hasil/node, tolak alur lama, muat graf"
# --- PK 3.5: profil kolom; PK 3.6: saran AI -------------------------------------------------------------------------------
class _Db:
    """Database tiruan: menjalankan SQL di SQLite memori berisi tabel uji (get_df seperti Superset)."""
    def __init__(self, tabel: dict):
        import sqlite3
        self.sambungan = sqlite3.connect(":memory:")
        for nama, (kolom, baris) in tabel.items():
            self.sambungan.execute(f"create table {nama} ({', '.join(kolom)})")
            self.sambungan.executemany(f"insert into {nama} values ({', '.join('?' * len(kolom))})", baris)
        self.sql = []

    def get_dialect(self):
        from sqlalchemy.dialects import sqlite
        return sqlite.dialect()

    def get_df(self, sql, catalog=None, schema=None):
        import pandas as pd
        self.sql.append(sql)
        return pd.read_sql_query(sql, self.sambungan)


def _uji_profil() -> str:
    import json
    kolom = ["kd", "nm", "total", "tgl"]
    baris = [("A", "Alfa", 10, "2026-01-01"), ("A", " alfa", 20, "2026-01-02"), ("B", None, None, "2026-01-02"),
             ("C", "Beta", 5, None), ("A", "Alfa", 10, "2026-01-03"), ("D", "Gama", 7, "2026-01-03")]
    db = _Db({"u1": (kolom, baris)})
    t = _Ds(1, kolom)
    t.database, t.catalog = db, None
    dasar = table("u1", *[column(x) for x in kolom]).alias("dasar")
    a = prep.terapkan(dasar, kolom, [])
    p = profil.profil_alur(t, a)
    _yakin(p["baris"] == 6 and not p["terpotong"] and not p["tidak_lengkap"], f"baris/terpotong salah: {p}")
    k = {x["nama"]: x for x in p["kolom"]}
    _yakin(k["kd"]["unik"] == 4 and k["kd"]["null"] == 0 and k["kd"]["tipe"] == "teks", f"kd salah: {k['kd']}")
    _yakin(k["kd"]["teratas"][0] == {"nilai": "A", "jumlah": 3}, f"nilai teratas kd salah: {k['kd']['teratas']}")
    _yakin(len(k["kd"]["teratas"]) <= profil.TOP, "teratas melebihi batas")
    _yakin(k["nm"]["null"] == 1 and k["nm"]["persen_null"] == 16.7 and k["nm"]["unik"] == 4, f"nm salah: {k['nm']}")
    _yakin(k["total"]["min"] == 5 and k["total"]["maks"] == 20 and k["total"]["tipe"] == "angka" and k["total"]["null"] == 1,
           f"total salah: {k['total']}")
    _yakin(k["tgl"]["min"] == "2026-01-01" and k["tgl"]["maks"] == "2026-01-03", f"tgl salah: {k['tgl']}")
    json.dumps(p)                                                 # harus aman di JSON
    # kolom tertentu saja; nama tak ada ditolak
    p2 = profil.profil_alur(t, a, ["TOTAL"])
    _yakin([x["nama"] for x in p2["kolom"]] == ["total"], "pilihan kolom tidak dihormati")
    try:
        profil.profil_alur(t, a, ["tidak_ada"])
    except alat.InputSalah:
        pass
    else:
        raise RuntimeError("kolom tak ada harus ditolak")
    # batas baris: hanya sekian baris pertama dihitung dan ditandai terpotong
    p3 = profil.profil_alur(t, a, batas_baris=3)
    _yakin(p3["baris"] == 3 and p3["terpotong"], f"batas baris tidak jalan: {p3['baris']}")
    # profil node setelah langkah (filter) memakai SQL node itu; kolom serba unik tidak mengisi nilai teratas
    a2 = prep.terapkan(dasar, kolom, [{"jenis": "filter", "kolom": "total", "op": ">", "nilai": 6}])
    p4 = profil.profil_alur(t, a2)
    _yakin(p4["baris"] == 4, f"profil node bersaring salah: {p4['baris']}")
    _yakin({x["nama"]: x for x in p4["kolom"]}["total"]["min"] == 7, "min setelah filter salah")
    # anggaran waktu habis: nilai teratas dilewati dan dilaporkan jujur
    p5 = profil.profil_alur(t, a, batas_detik=-1)
    _yakin(p5["tidak_lengkap"] and all(not x["teratas"] for x in p5["kolom"]), "anggaran waktu habis harus tidak_lengkap")
    # API: hanya graf v2 & kolom daftar teks
    for buruk in ([{"jenis": "filter"}], None):
        try:
            profil.profil(buruk)
        except alat.InputSalah:
            pass
        else:
            raise RuntimeError("alur lama/kosong harus ditolak profil")
    try:
        profil.profil(alur.dari_langkah(1, []), None, "total")
    except alat.InputSalah:
        pass
    else:
        raise RuntimeError("'kolom' bukan daftar harus ditolak")
    return "profil kolom: baris/null/unik/min/maks/5 teratas/tipe benar, node bersaring, batas baris & waktu jujur, kolom tak ada ditolak"


def _uji_saran() -> str:
    from sps_ai import llm, pengaturan
    p = {"baris": 100, "kolom": [
        {"nama": "nm", "tipe": "teks", "terisi": 90, "null": 10, "persen_null": 10.0, "unik": 5, "teratas": [{"nilai": "Alfa", "jumlah": 40}]},
        {"nama": "total", "tipe": "teks", "terisi": 100, "null": 0, "persen_null": 0.0, "unik": 50, "teratas": []},
        {"nama": "n", "tipe": "angka", "terisi": 100, "null": 0, "persen_null": 0.0, "unik": 9, "teratas": []}]}
    sah = [
        {"langkah": {"jenis": "bersihkan", "kolom": "NM", "aksi": "trim"}, "alasan": "Spasi berlebih."},
        {"langkah": {"jenis": "bersihkan", "kolom": "nm", "aksi": "isi_kosong", "nilai": "Tanpa nama"}, "alasan": "10% kosong."},
        {"langkah": {"jenis": "ubah_tipe", "kolom": "total", "tipe": "angka"}, "alasan": "Teks berisi angka."},
        {"langkah": {"jenis": "filter", "kolom": "nm", "op": "tidak kosong"}, "alasan": "Buang kosong."},
        {"langkah": {"jenis": "filter", "kolom": "nm", "op": "==", "nilai": "Alfa"}, "alasan": "Hanya Alfa."},
    ]
    ok = saran_ai.periksa_saran(sah, p, True)
    _yakin(len(ok) == 5 and ok[0]["langkah"] == {"jenis": "bersihkan", "kolom": "nm", "aksi": "trim"}, f"saran sah ditolak: {ok}")
    _yakin(ok[3]["langkah"]["op"] == "TIDAK KOSONG", "op harus dinormalkan")
    tanpa_nilai = saran_ai.periksa_saran(sah, p, False)
    _yakin(len(tanpa_nilai) == 4 and all(s["langkah"].get("op") != "==" for s in tanpa_nilai), "filter nilai harus ditolak bila nilai tak dikirim")
    buruk = [
        {"langkah": {"jenis": "hitung", "nama": "x", "rumus": "1"}},                                  # jenis di luar daftar putih
        {"langkah": {"jenis": "agregasi", "kelompok": ["nm"], "ukuran": []}},
        {"langkah": {"jenis": "bersihkan", "kolom": "gaji", "aksi": "trim"}},                          # kolom karangan
        {"langkah": {"jenis": "bersihkan", "kolom": "n", "aksi": "trim"}},                              # trim pada angka
        {"langkah": {"jenis": "bersihkan", "kolom": "total", "aksi": "isi_kosong", "nilai": "0"}},      # tidak ada yang kosong
        {"langkah": {"jenis": "bersihkan", "kolom": "nm", "aksi": "isi_kosong", "nilai": "x" * 60}},
        {"langkah": {"jenis": "ubah_tipe", "kolom": "n", "tipe": "angka"}},                             # tipe sama
        {"langkah": {"jenis": "ubah_tipe", "kolom": "nm", "tipe": "json"}},
        {"langkah": {"jenis": "filter", "kolom": "nm", "op": "==", "nilai": "Mars"}},                   # nilai karangan
        {"langkah": {"jenis": "filter", "kolom": "nm", "op": "LIKE", "nilai": "%"}},
        {"langkah": "bukan dict"}, "bukan dict", None,
    ]
    _yakin(saran_ai.periksa_saran(buruk, p, True) == [], f"usulan tak sah lolos: {saran_ai.periksa_saran(buruk, p, True)}")
    _yakin(saran_ai.periksa_saran("x", p, True) == [] and len(saran_ai.periksa_saran(sah * 5, p, True)) == 5, "dobel harus disaring")
    # jalur model (stub): hanya nama+statistik dikirim; nilai hanya bila diminta DAN model lokal
    dikirim = []
    asli = (pengaturan.muat, llm.chat)
    lokal = pengaturan.ModelAI("m", "Stub", "http://x", "x", "", True)
    pengaturan.muat = lambda *a, **k: type("A", (), {"model": [lokal], "batas_untuk": lambda s, m: 5})()
    try:
        def jawab(*a, **k):
            dikirim.append(a[1][1]["content"])
            return {"content": '```json\n{"saran": [{"langkah": {"jenis": "bersihkan", "kolom": "nm", "aksi": "trim"}, "alasan": "Rapikan."},'
                               ' {"langkah": {"jenis": "bersihkan", "kolom": "ngawur", "aksi": "trim"}}]}\n```'}
        llm.chat = jawab
        h = saran_ai.sarankan(p, "uji")
        _yakin(h and len(h["saran"]) == 1 and h["model"] == "Stub" and h["nilai_dikirim"] is False, f"jalur AI stub gagal: {h}")
        _yakin("Alfa" not in dikirim[-1], "nilai sel terkirim padahal tidak diminta")
        h = saran_ai.sarankan(p, "uji", kirim_nilai=True)
        _yakin(h["nilai_dikirim"] is True and "Alfa" in dikirim[-1], "nilai harus terkirim ke model lokal bila diminta")
        awan = pengaturan.ModelAI("c", "Awan", "http://x", "x", "kunci", True)
        pengaturan.muat = lambda *a, **k: type("A", (), {"model": [awan], "batas_untuk": lambda s, m: 5})()
        h = saran_ai.sarankan(p, "uji", kirim_nilai=True)
        _yakin(h["nilai_dikirim"] is False and "Alfa" not in dikirim[-1], "nilai sel tidak boleh keluar ke model cloud")
        for jw in ("bukan json", '{"saran": []}', '{"saran": [{"langkah": {"jenis": "hitung"}}]}'):
            llm.chat = lambda *a, _j=jw, **k: {"content": _j}
            _yakin(saran_ai.sarankan(p, "uji") is None, f"jawaban buruk harus None: {jw}")

        def mati(*a, **k):
            raise llm.GagalModel("timeout")
        llm.chat = mati
        _yakin(saran_ai.sarankan(p, "uji") is None, "model gagal harus None")
        pengaturan.muat = lambda *a, **k: type("A", (), {"model": [], "batas_untuk": lambda s, m: 5})()
        _yakin(saran_ai.sarankan(p, "uji") is None, "tanpa model harus None")
    finally:
        pengaturan.muat, llm.chat = asli
    return "saran AI: daftar putih + validasi, nilai sel hanya ke model lokal bila diminta, JSON rusak/model gagal/tanpa model -> None"


# --- PK B: "Coba Prediksi" (model sederhana numpy-saja, murni fungsi matematika -- tanpa Superset/RLS) ---------------
def _uji_ml_prediksi() -> str:
    import random

    from . import ml_prediksi as mlp

    rnd = random.Random(1)
    n = 60
    x1 = np.array([float(i) for i in range(n)])
    x2 = np.array([rnd.random() * 100 for _ in range(n)])                        # murni acak: tidak terkait target
    y_angka = 3 * x1 + np.array([rnd.uniform(-2, 2) for _ in range(n)])          # nyaris linear terhadap x1
    y_kat = np.array(["atas" if v >= 30 else "bawah" for v in x1])
    X = np.column_stack([x1, x2])

    _yakin(mlp._skor(x1, y_angka, "angka") > mlp._skor(x2, y_angka, "angka"), "skor keterkaitan regresi salah urut")
    _yakin(mlp._skor(x1, y_kat, "kategori") > mlp._skor(x2, y_kat, "kategori"), "skor keterkaitan klasifikasi salah urut")

    koef, r2 = mlp._latih_regresi(X, y_angka)
    urut = mlp._urutan_fitur(["x1", "x2"], np.abs(koef), None)
    _yakin(urut[0] == "x1" and r2 >= 0.9 and mlp._mutu_regresi(r2) == "baik", f"regresi (data nyaris linear) salah: {urut}, r2={r2}")

    kelas2 = sorted(set(y_kat.tolist()))
    koef2, akurasi = mlp._latih_klasifikasi(X, y_kat, kelas2)
    urut2 = mlp._urutan_fitur(["x1", "x2"], np.abs(koef2), None)
    _yakin(urut2[0] == "x1" and akurasi >= 0.9, f"klasifikasi biner (kelas terpisah jelas) salah: {urut2}, akurasi={akurasi}")

    y_kat3 = np.array(["bawah" if v < 20 else ("tengah" if v < 40 else "atas") for v in x1])     # 3+ kelas: satu-lawan-semua
    _, akurasi3 = mlp._latih_klasifikasi(X, y_kat3, sorted(set(y_kat3.tolist())))
    _yakin(akurasi3 >= 0.7, f"klasifikasi satu-lawan-semua (3 kelas) akurasinya terlalu rendah: {akurasi3}")

    Xk, nama_k = mlp._bangun_x(["x1"], "grp", {"x1": x1}, {"grp": ["A", "B", "C"] * (n // 3)})
    _yakin(Xk.shape == (n, 3) and nama_k[1:] == ["grp=B", "grp=C"], f"satu-hot kategori salah: {nama_k}")
    _yakin(mlp._urutan_fitur(nama_k, np.array([5.0, 1.0, 1.0]), "grp") == ["x1", "grp"],
          "agregasi nama fitur kategori (dummy -> nama kolom asli) salah")

    for jt, mutu in (("angka", "baik"), ("angka", "lemah"), ("kategori", "sedang")):
        teks = mlp._ringkasan_dasar("penjualan", ["diskon", "hari_libur"], jt, mutu)
        _yakin(mlp.KATA_KEYAKINAN.search(teks), f"ringkasan templat tanpa kata keyakinan ({jt}/{mutu}): {teks}")
        _yakin(not mlp.KATA_METRIK.search(teks), f"ringkasan templat membocorkan metrik mentah ({jt}/{mutu}): {teks}")

    kolom_profil = [
        {"nama": "id", "tipe": "angka", "semua_unik": True},                     # serba unik: dibuang
        {"nama": "rusak", "tipe": "angka", "galat": "x"},                        # galat profil: dibuang
        {"nama": "x1", "tipe": "angka", "persen_null": 10},
        {"nama": "kosong_banyak", "tipe": "angka", "persen_null": 80},          # terlalu banyak kosong: dibuang
        {"nama": "grp", "tipe": "teks", "unik": 3},
        {"nama": "nama_orang", "tipe": "teks", "unik": 59},                      # kategori terlalu ramai: dibuang
        {"nama": "target", "tipe": "angka"},
    ]
    fa, fk = mlp._siapkan_fitur(kolom_profil, "target")
    _yakin(fa == ["x1"] and fk == ["grp"], f"pemilihan fitur kandidat dari profil salah: angka={fa} kategori={fk}")
    return ("ml_prediksi (PK B): regresi/klasifikasi (numpy saja) memilih fitur paling berpengaruh dengan benar, "
           "klasifikasi 3+ kelas (satu-lawan-semua), satu-hot kategori teragregasi ke nama kolom asli, ringkasan "
           "templat selalu berkata keyakinan tanpa metrik mentah, pemilihan fitur kandidat dari profil benar")


# --- PK 3.10: ekspor & impor berkas .ald alur v2 -----------------------------------------------------------------------
def _bungkus_palsu(info_sumber: dict | None, graf: dict, jenis: str = "alur") -> bytes:
    """Berkas .ald "tangan sendiri" (tanpa lewat `ekspor()`) untuk uji keamanan: manifest/graf berisi apa pun --
    mewakili berkas dari mesin lain / pengguna jahat. `impor()`/`periksa()` tidak boleh mempercayainya begitu saja."""
    import io
    import json
    import zipfile

    from sps_berkas import alur as alur_berkas
    from sps_berkas import sandi

    manifest = {"format": alur_berkas.FORMAT, "jenis": jenis, "versi_format": 1, "judul": "jahat",
                "sumber": [info_sumber] if info_sumber else []}
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(manifest))
        z.writestr("graf.json", json.dumps(graf))
    return sandi.bungkus(zbuf.getvalue(), alur_berkas.FORMAT)


def _uji_berkas() -> str:
    from sps_berkas import alur as alur_berkas
    from sps_berkas.sandi import GalatBerkas

    s1 = {"id": "s1", "jenis": "sumber", "dataset_id": 1}
    h1 = {"id": "h1", "jenis": "hasil", "nama": "hasil"}
    graf = _graf([s1, h1], [{"dari": "s1", "ke": "h1"}])

    def _dataset_aman(i):
        if i not in DS:
            raise alat.InputSalah(f"Dataset {i} tidak ada.")
        return _Ds(i, DS[i])

    lama_dataset, lama_daftar = alat._dataset, alat.daftar_dataset
    alat._dataset = _dataset_aman
    alat.daftar_dataset = lambda *a, **k: [{"id": i, "nama": f"t{i}"} for i in DS]
    try:
        # 1. ekspor -> .ald sah, ditandatangani, info sumber benar (HANYA info, lihat (4))
        nama, isi, manifest = alur_berkas.ekspor(graf, "alur contoh", "tester")
        _yakin(nama == "alur-contoh.ald" and manifest["jenis"] == "alur" and manifest["jumlah_node"] == 2,
               f"manifest ekspor salah: {manifest}")
        _yakin(manifest["sumber"] == [{"id_node": "s1", "dataset_id": 1, "nama": "t1", "skema": None}],
               f"info sumber ekspor salah: {manifest['sumber']}")
        ring = alur_berkas.periksa(isi)
        _yakin(ring["terverifikasi"] and ring["jumlah_node"] == 2, f"periksa() salah: {ring}")

        # 2. impor tanpa peta: belum selesai, tidak ada yang diubah, saran dataset ikut (tetap hanya saran)
        belum = alur_berkas.impor(isi, None, {}, "tester")
        _yakin(belum["selesai"] is False and len(belum["sumber"]) == 1 and belum["sumber"][0]["id_node"] == "s1"
               and belum["sumber"][0]["saran_dataset_id"] == 1, f"pratinjau impor salah: {belum}")

        # 3. impor dengan peta lengkap (sumber -> dataset ASAL, server yang sama): bolak-balik identik
        selesai = alur_berkas.impor(isi, None, {"s1": 1}, "tester")
        _yakin(selesai["selesai"] is True and selesai["graf"] == graf,
               f"impor-ekspor tidak identik: {selesai['graf']} vs {graf}")

        # 3b. node sql (PK A) ikut bolak-balik identik: sql_teks/node_masuk tidak disentuh (rujuk id node, bukan dataset_id)
        qsql = {"id": "q1", "jenis": "sql", "node_masuk": ["s1"], "sql_teks": "SELECT kd FROM s1"}
        graf_sql = _graf([s1, qsql, h1], [{"dari": "s1", "ke": "q1"}, {"dari": "q1", "ke": "h1"}])
        _, isi_sql, _ = alur_berkas.ekspor(graf_sql, "alur sql", "tester")
        selesai_sql = alur_berkas.impor(isi_sql, None, {"s1": 1}, "tester")
        _yakin(selesai_sql["selesai"] is True and selesai_sql["graf"] == graf_sql,
               f"impor-ekspor node sql tidak identik: {selesai_sql['graf']} vs {graf_sql}")

        # 4. KEAMANAN: dataset_id (bahkan nama) yang tercatat DI BERKAS tidak pernah dipakai untuk memilih dataset --
        #    hanya peta_dataset (pilihan eksplisit pengimpor, diverifikasi ulang) yang dipercaya.
        palsu = _bungkus_palsu({"id_node": "s1", "dataset_id": 1, "nama": "t1"},
                               {**graf, "node": [{**s1, "dataset_id": 999}, h1]})
        hasil_palsu = alur_berkas.impor(palsu, None, {"s1": 7}, "tester")      # peta ke dataset 7 (bukan 1 atau 999)
        node_sumber = next(n for n in hasil_palsu["graf"]["node"] if n["jenis"] == "sumber")
        _yakin(node_sumber["dataset_id"] == 7, f"dataset_id di berkas seharusnya diabaikan: {node_sumber}")

        # 5. KEAMANAN: dataset tujuan yang tidak ada / tidak boleh diakses pengimpor -> ditolak
        try:
            alur_berkas.impor(isi, None, {"s1": 404}, "tester")
        except alat.InputSalah:
            pass
        else:
            raise RuntimeError("dataset tujuan yang tidak ada seharusnya ditolak")

        # 6. KEAMANAN: graf di berkas melebihi batas node ditolak sebelum diproses sama sekali
        besar = {**graf, "node": [s1, h1] + [{"id": f"x{i}", "jenis": "bersihkan", "langkah": []} for i in range(25)]}
        try:
            alur_berkas.periksa(_bungkus_palsu(None, besar))
        except GalatBerkas as exc:
            _yakin("tidak sah" in str(exc), f"pesan galat tak terduga: {exc}")
        else:
            raise RuntimeError("graf melebihi batas node seharusnya ditolak")

        # 7. KEAMANAN: berkas jenis lain (mis. .ald dashboard) ditolak sebagai berkas alur
        try:
            alur_berkas.periksa(_bungkus_palsu(None, graf, jenis="dashboard"))
        except GalatBerkas as exc:
            _yakin("bukan berkas alur" in str(exc), f"pesan galat tak terduga: {exc}")
        else:
            raise RuntimeError("berkas jenis lain seharusnya ditolak")

        # 8. KEAMANAN: berkas yang diubah (satu byte) ditolak lewat tanda tangan (sandi.py)
        rusak = bytearray(isi)
        rusak[len(rusak) // 2] ^= 0xFF
        try:
            alur_berkas.periksa(bytes(rusak))
        except GalatBerkas:
            pass
        else:
            raise RuntimeError("berkas yang diubah seharusnya ditolak")

        # 9. PK D: graf dengan zona bolak-balik identik (zona/zona_id ikut terekspor+terimpor apa adanya);
        #    berkas LAMA tanpa field ini (`graf` di atas) sudah diimpor tanpa galat di langkah 3 -- kompatibel mundur.
        graf_zona = {**graf, "zona": [{"id": "z1", "nama": "Zona A", "warna": "#2B5DB0"}],
                     "node": [{**s1, "zona_id": "z1"}, h1]}
        _, isi_zona, _ = alur_berkas.ekspor(graf_zona, "alur zona", "tester")
        selesai_zona = alur_berkas.impor(isi_zona, None, {"s1": 1}, "tester")
        _yakin(selesai_zona["selesai"] is True and selesai_zona["graf"] == graf_zona,
               f"impor-ekspor zona tidak identik: {selesai_zona['graf']} vs {graf_zona}")
    finally:
        alat._dataset, alat.daftar_dataset = lama_dataset, lama_daftar
    return ("ekspor/impor .ald alur: bolak-balik identik, dataset_id/nama di berkas tidak pernah dipercaya, "
           "dataset tak ada/batas node/jenis salah/berkas diubah ditolak; zona (PK D) ikut bolak-balik & berkas lama tanpa zona tetap sah")


# --- PK 3.11: regresi graf besar (batas MAKS_NODE) + kinerja --------------------------------------------------------
def _uji_besar() -> str:
    """Graf persis di batas `alur.MAKS_NODE` (20): 5 sumber, chain bersihkan + 4 gabung (tiap kanan = cabang kecil
    dari sumber berbeda) + pivot + unpivot + hasil. Kanvas/kompilator dan .ald ekspor/impor harus tetap benar pada
    ukuran maksimum ini, dan tidak lambat tak wajar. Tiap cabang kanan punya kunci UNIK (tidak menggandakan baris
    kiri lewat left join) supaya jumlah baris akhir tetap bisa dihitung dengan tangan."""
    import time

    s1 = {"id": "s1", "jenis": "sumber", "dataset_id": 1}                     # kd, total, tgl
    b1 = {"id": "b1", "jenis": "bersihkan", "langkah": [{"jenis": "bersihkan", "kolom": "kd", "aksi": "trim"}]}
    b2 = {"id": "b2", "jenis": "bersihkan", "langkah": [{"jenis": "pilih", "kolom": ["kd", "total", "tgl"]}]}

    sA1 = {"id": "sA1", "jenis": "sumber", "dataset_id": 8}                   # kd, tag ("A","x")("A","y")("C","z")
    fA1 = {"id": "fA1", "jenis": "bersihkan", "langkah": [{"jenis": "filter", "kolom": "tag", "op": "==", "nilai": "x"}]}
    fA2 = {"id": "fA2", "jenis": "bersihkan", "langkah": [{"jenis": "pilih", "kolom": ["kd", "tag"]}]}
    g1 = {"id": "g1", "jenis": "gabung", "tipe": "left", "kunci": [{"kiri": "kd", "kanan": "kd"}], "kolom": ["tag"]}

    sB1 = {"id": "sB1", "jenis": "sumber", "dataset_id": 9}                   # KD, total ("B",7)("C",9)
    fB1 = {"id": "fB1", "jenis": "bersihkan", "langkah": [{"jenis": "ganti_nama", "dari": "total", "ke": "totalB"}]}
    fB2 = {"id": "fB2", "jenis": "bersihkan", "langkah": [{"jenis": "pilih", "kolom": ["KD", "totalB"]}]}
    g2 = {"id": "g2", "jenis": "gabung", "tipe": "left", "kunci": [{"kiri": "kd", "kanan": "KD"}], "kolom": ["totalB"]}

    sC1 = {"id": "sC1", "jenis": "sumber", "dataset_id": 7}                   # KD, NM ("A","Alfa")("B","Beta")
    fC1 = {"id": "fC1", "jenis": "bersihkan", "langkah": [{"jenis": "bersihkan", "kolom": "NM", "aksi": "trim"}]}
    g3 = {"id": "g3", "jenis": "gabung", "tipe": "left", "kunci": [{"kiri": "kd", "kanan": "KD"}], "kolom": ["NM"]}

    sD1 = {"id": "sD1", "jenis": "sumber", "dataset_id": 8}                   # kd, tag kembali -> hanya "A","y" tersisa
    fD = {"id": "fD", "jenis": "bersihkan", "langkah": [{"jenis": "filter", "kolom": "tag", "op": "==", "nilai": "y"},
                                                        {"jenis": "ganti_nama", "dari": "tag", "ke": "tagD"}]}
    g4 = {"id": "g4", "jenis": "gabung", "tipe": "left", "kunci": [{"kiri": "kd", "kanan": "kd"}], "kolom": ["tagD"]}

    pv = {"id": "pv", "jenis": "pivot", "kelompok": ["tgl"], "kolom": "kd", "nilai": ["A", "B"],
          "ukuran": {"kolom": "total", "agg": "SUM"}}
    up = {"id": "up", "jenis": "unpivot", "tetap": ["tgl"], "kolom": ["A", "B"], "nama_kolom": "grp", "nama_nilai": "jml"}
    h1 = {"id": "h1", "jenis": "hasil", "nama": "besar"}

    node = [s1, b1, b2, sA1, fA1, fA2, g1, sB1, fB1, fB2, g2, sC1, fC1, g3, sD1, fD, g4, pv, up, h1]
    _yakin(len(node) == alur.MAKS_NODE, f"uji graf besar harus persis {alur.MAKS_NODE} node (sekarang {len(node)})")
    sisi = [
        {"dari": "s1", "ke": "b1"}, {"dari": "b1", "ke": "b2"}, {"dari": "b2", "ke": "g1", "sisi": "kiri"},
        {"dari": "sA1", "ke": "fA1"}, {"dari": "fA1", "ke": "fA2"}, {"dari": "fA2", "ke": "g1", "sisi": "kanan"},
        {"dari": "g1", "ke": "g2", "sisi": "kiri"},
        {"dari": "sB1", "ke": "fB1"}, {"dari": "fB1", "ke": "fB2"}, {"dari": "fB2", "ke": "g2", "sisi": "kanan"},
        {"dari": "g2", "ke": "g3", "sisi": "kiri"},
        {"dari": "sC1", "ke": "fC1"}, {"dari": "fC1", "ke": "g3", "sisi": "kanan"},
        {"dari": "g3", "ke": "g4", "sisi": "kiri"},
        {"dari": "sD1", "ke": "fD"}, {"dari": "fD", "ke": "g4", "sisi": "kanan"},
        {"dari": "g4", "ke": "pv"}, {"dari": "pv", "ke": "up"}, {"dari": "up", "ke": "h1"},
    ]
    graf = _graf(node, sisi)

    mulai = time.monotonic()
    a, sql, baris = _jalankan(graf)
    detik_susun = time.monotonic() - mulai
    # Tiap cabang kanan (A/B/C/D) punya kunci unik -> left join tidak menggandakan 3 baris kiri (dataset1).
    # g4 akhir: (A,10,01-01,tag=x,totalB=None,NM=Alfa,tagD=y), (B,20,01-02,tag=None,totalB=7,NM=Beta,tagD=None),
    # (A,5,01-03,tag=x,totalB=None,NM=Alfa,tagD=y) -> pivot kelompok tgl, SUM(total) per kd A/B -> 3 baris
    # (01-01: A=10,B=None; 01-02: A=None,B=20; 01-03: A=5,B=None) -> unpivot A/B -> 2 baris per tetap -> 6 baris.
    _yakin(a.kolom == ["tgl", "grp", "jml"], f"kolom graf besar salah: {a.kolom}")
    _yakin(len(baris) == 6, f"jumlah baris graf besar salah: {baris}")
    _yakin(detik_susun < 5.0, f"kompilasi graf besar terlalu lambat: {detik_susun:.1f} dtk")

    from sps_berkas import alur as alur_berkas
    lama_dataset, lama_daftar = alat._dataset, alat.daftar_dataset
    alat._dataset = lambda i: _Ds(i, DS[i])
    alat.daftar_dataset = lambda *a, **k: [{"id": i, "nama": f"t{i}"} for i in DS]
    try:
        mulai = time.monotonic()
        _, isi, manifest = alur_berkas.ekspor(graf, "alur besar", "tester")
        _yakin(manifest["jumlah_node"] == alur.MAKS_NODE, f"manifest graf besar salah: {manifest}")
        peta = {"s1": 1, "sA1": 8, "sB1": 9, "sC1": 7, "sD1": 8}
        selesai = alur_berkas.impor(isi, None, peta, "tester")
        detik_berkas = time.monotonic() - mulai
        _yakin(selesai["selesai"] is True and selesai["graf"] == graf, "ekspor/impor graf besar tidak bolak-balik identik")
        _yakin(detik_berkas < 5.0, f"ekspor/impor .ald graf besar terlalu lambat: {detik_berkas:.1f} dtk")
    finally:
        alat._dataset, alat.daftar_dataset = lama_dataset, lama_daftar
    return (f"graf {alur.MAKS_NODE} node (batas maksimum, 5 sumber, 4 gabung bercabang, pivot, unpivot) disusun benar "
            f"({detik_susun:.1f} dtk) dan .ald ekspor/impor bolak-balik identik ({detik_berkas:.1f} dtk)")


# --- PK 3.4: matriks hak akses terhadap Superset sungguhan --------------------------------------------------------------
JUAL = ["kd_cabang", "total", "tgl"]
_DATA_NYATA = {                      # nama dataset -> (kolom, baris, aturan akses sps_akses {atribut: kolom} | None)
    "jual": (JUAL, [("C01", 10, "2026-01-01"), ("C01", 5, "2026-01-02"), ("C02", 20, "2026-01-01"),
                    ("C02", 7, "2026-01-02"), ("C03", 30, "2026-01-01")], {"cabang": "kd_cabang"}),
    "jual2": (JUAL, [("C02", 1, "2026-01-03"), ("C03", 2, "2026-01-03")], {"cabang": "kd_cabang"}),
    "cabang": (["kd_cabang", "nm"], [("C01", "Alfa"), ("C02", "Beta"), ("C03", "Gama")], {"cabang": "kd_cabang"}),
    "target": (["KD", "tgt"], [("C01", 100), ("C02", 200), ("C03", 300)], None),          # hanya aturan RLS biasa per role
    "ref": (["id", "kd_cabang", "ket"], [(10, "C01", "a"), (20, "C02", "b"), (7, "C03", "c")], {"cabang": "kd_cabang"}),
    "kode": (["kode", "kd_cabang", "ket"], [("k1", "C01", "p"), ("k2", "C02", "q")], {"cabang": "kd_cabang"}),
    "jual3": (JUAL + ["kode_x"], [("C02", 4, "2026-01-04", "C02"), ("C03", 6, "2026-01-04", "C03")], {"cabang": "kode_x"}),
}
_ALUR_KOSONG = {"versi": 2, "node": [], "sisi": []}


def _bentuk(i: dict) -> list[tuple]:
    """Bentuk graf yang diuji: (nama, graf, id hasil, dataset utama, {pengguna: jumlah baris dataset tersimpan}).

    Pengguna: admin (semua), c02 & alpha_c02 (profil cabang C02; alpha_c02 = role Alpha), c01, tanpa_profil (tanpa profil -> 0 baris)."""
    def s(n, d):
        return {"id": n, "jenis": "sumber", "dataset_id": i[d]}

    h = {"id": "h1", "jenis": "hasil", "nama": "hasil"}
    e = lambda a, b, **x: {"dari": a, "ke": b, **x}          # noqa: E731
    gab = lambda **x: {"id": "g1", "jenis": "gabung", "tipe": "inner", **x}      # noqa: E731
    k_cab = [{"kiri": "kd_cabang", "kanan": "kd_cabang"}]
    nol = {"tanpa_profil": 0}

    def uji(c02, c01, admin):
        return {"admin": admin, "c02": c02, "alpha_c02": c02, "c01": c01, **nol}

    f_total = {"id": "b1", "jenis": "bersihkan", "langkah": [{"jenis": "filter", "kolom": "total", "op": ">", "nilai": 6}]}
    f_nm = {"id": "b8", "jenis": "bersihkan", "langkah": [{"jenis": "filter", "kolom": "nm", "op": "!=", "nilai": "Gama"}]}
    bentuk = [
        ("sumber langsung", _graf([s("s1", "jual"), h], [e("s1", "h1")]), None, "jual", uji(2, 2, 5)),
        ("bersihkan (filter)", _graf([s("s1", "jual"), f_total, h], [e("s1", "b1"), e("b1", "h1")]), None, "jual", uji(2, 1, 4)),
        ("gabung inner, kanan sumber", _graf([s("s1", "jual"), s("s2", "cabang"), gab(kolom=["nm"], kunci=k_cab), h],
                                              [e("s1", "g1", sisi="kiri"), e("s2", "g1", sisi="kanan"), e("g1", "h1")]), None, "jual", uji(2, 2, 5)),
        ("gabung left ke dataset beraturan RLS biasa", _graf([s("s1", "jual"), s("s3", "target"),
                                                             gab(tipe="left", kolom=["tgt"], kunci=[{"kiri": "kd_cabang", "kanan": "KD"}]), h],
                                                            [e("s1", "g1", sisi="kiri"), e("s3", "g1", sisi="kanan"), e("g1", "h1")]),
         None, "jual", uji(2, 0, 5)),
        ("gabung left, kolom akses kanan bukan kunci", _graf([s("s1", "jual"), s("s5", "ref"),
                                                              gab(tipe="left", kolom=["kd_cabang", "ket"], kunci=[{"kiri": "total", "kanan": "id"}]), h],
                                                             [e("s1", "g1", sisi="kiri"), e("s5", "g1", sisi="kanan"), e("g1", "h1")]),
         None, "jual", uji(1, 2, 5)),
        ("gabung, kanan cabang (bersihkan)", _graf([s("s1", "jual"), s("s2", "cabang"), f_nm, gab(kolom=["nm"], kunci=k_cab), h],
                                                   [e("s1", "g1", sisi="kiri"), e("s2", "b8"), e("b8", "g1", sisi="kanan"), e("g1", "h1")]),
         None, "jual", uji(2, 2, 4)),
        ("gabung, kanan cabang bersarang (gabung di cabang)", _graf(
            [s("s1", "jual"), s("s2", "cabang"), s("s3", "target"),
             {"id": "g2", "jenis": "gabung", "tipe": "inner", "kunci": [{"kiri": "kd_cabang", "kanan": "KD"}], "kolom": ["tgt"]},
             gab(kolom=["nm", "tgt"], kunci=k_cab), h],
            [e("s2", "g2", sisi="kiri"), e("s3", "g2", sisi="kanan"), e("s1", "g1", sisi="kiri"), e("g2", "g1", sisi="kanan"), e("g1", "h1")]),
         None, "jual", uji(2, 0, 5)),
        ("union dua dataset", _graf([s("s1", "jual"), s("s4", "jual2"), {"id": "u1", "jenis": "union"}, h],
                                    [e("s1", "u1", sisi="kiri"), e("s4", "u1", sisi="kanan"), e("u1", "h1")]), None, "jual", uji(3, 2, 7)),
        ("pivot", _graf([s("s1", "jual"), {"id": "pv", "jenis": "pivot", "kelompok": ["kd_cabang"], "kolom": "tgl",
                                           "nilai": ["2026-01-01", "2026-01-02"], "ukuran": {"kolom": "total", "agg": "SUM"}}, h],
                        [e("s1", "pv"), e("pv", "h1")]), None, "jual", uji(1, 1, 3)),
        ("unpivot", _graf([s("s1", "jual"), {"id": "up", "jenis": "unpivot", "tetap": ["kd_cabang"], "kolom": ["total"],
                                             "nama_kolom": "ukuran", "nama_nilai": "isi"}, h],
                          [e("s1", "up"), e("up", "h1")]), None, "jual", uji(2, 2, 5)),
    ]
    ganda = _graf([s("s1", "jual"), s("s2", "cabang"), gab(kolom=["nm"], kunci=k_cab), h, {"id": "h2", "jenis": "hasil", "nama": "dua"}],
                  [e("s1", "g1", sisi="kiri"), e("s2", "g1", sisi="kanan"), e("g1", "h1"), e("s1", "h2")])
    bentuk.append(("hasil ganda: hasil pertama (gabung)", ganda, "h1", "jual", uji(2, 2, 5)))
    bentuk.append(("hasil ganda: hasil kedua (sumber langsung)", ganda, "h2", "jual", uji(2, 2, 5)))
    return bentuk


def _tolak_nyata(i: dict) -> list[tuple]:
    """Graf yang HARUS ditolak saat disimpan karena kolom hak akses sebuah dataset sumber tidak terbawa ke hasil."""
    def s(n, d):
        return {"id": n, "jenis": "sumber", "dataset_id": i[d]}
    h = {"id": "h1", "jenis": "hasil", "nama": "hasil"}
    e = lambda a, b, **x: {"dari": a, "ke": b, **x}          # noqa: E731
    k_cab = [{"kiri": "kd_cabang", "kanan": "kd_cabang"}]
    return [
        ("pivot membuang kolom akses", _graf([s("s1", "jual"), {"id": "pv", "jenis": "pivot", "kelompok": ["tgl"], "kolom": "kd_cabang",
                                                                "nilai": ["C01"], "ukuran": {"kolom": "total", "agg": "SUM"}}, h],
                                             [e("s1", "pv"), e("pv", "h1")]), "kd_cabang"),
        ("unpivot tanpa kolom akses di kolom tetap", _graf([s("s1", "jual"), {"id": "up", "jenis": "unpivot", "tetap": ["tgl"], "kolom": ["total"]}, h],
                                                           [e("s1", "up"), e("up", "h1")]), "kd_cabang"),
        ("bersihkan mengubah kolom akses sisi kiri", _graf([s("s1", "jual"), {"id": "b", "jenis": "bersihkan", "langkah": [
            {"jenis": "bersihkan", "kolom": "kd_cabang", "aksi": "besar"}]}, h], [e("s1", "b"), e("b", "h1")]), "kd_cabang"),
        ("union: kolom akses dataset kanan tidak ikut hasil", _graf([s("s1", "jual"), s("s7", "jual3"), {"id": "u1", "jenis": "union"}, h],
                                                                  [e("s1", "u1", sisi="kiri"), e("s7", "u1", sisi="kanan"), e("u1", "h1")]), "kode_x"),
        ("gabung, kanan cabang membuang kolom akses", _graf(
            [s("s1", "jual"), s("s6", "kode"), {"id": "p", "jenis": "bersihkan", "langkah": [{"jenis": "pilih", "kolom": ["kode", "ket"]}]},
             {"id": "g1", "jenis": "gabung", "tipe": "inner", "kunci": [{"kiri": "tgl", "kanan": "kode"}], "kolom": ["ket"]}, h],
            [e("s1", "g1", sisi="kiri"), e("s6", "p"), e("p", "g1", sisi="kanan"), e("g1", "h1")]), "kd_cabang"),
        ("gabung, kanan cabang mengubah kolom akses", _graf(
            [s("s1", "jual"), s("s2", "cabang"), {"id": "p", "jenis": "bersihkan", "langkah": [{"jenis": "bersihkan", "kolom": "kd_cabang", "aksi": "besar"}]},
             {"id": "g1", "jenis": "gabung", "tipe": "inner", "kunci": k_cab, "kolom": ["nm"]}, h],
            [e("s1", "g1", sisi="kiri"), e("s2", "p"), e("p", "g1", sisi="kanan"), e("g1", "h1")]), "kd_cabang"),
    ]


def jalankan_nyata() -> str:
    """Matriks PK 3.4 di Superset sungguhan. Harus dipanggil di dalam konteks aplikasi Superset (create_app().app_context()).

    Membuat database SQLite sementara, 7 dataset sumber (aturan sps_akses + satu aturan RLS biasa), 3 role dan 5 pengguna,
    menyusun tiap bentuk graf lewat `alur.susun`, menyimpannya persis seperti `prep.simpan` (klausa_akses + aturan_salinan +
    _salin_akses), lalu membaca dataset tersimpan SEBAGAI tiap pengguna dan membandingkannya:
      1. jumlah baris sesuai hitungan tangan, 2. baris tersimpan tidak pernah lebih banyak dari pratinjau pengguna itu
      (pratinjau = tiap sumber dibaca lewat RLS pengguna), 3. role tanpa akses sebuah sumber (juga di cabang kanan) ditolak,
      4. role yang tidak punya SEMUA sumber tidak diberi dataset hasil, 5. graf yang membuang/mengubah kolom akses ditolak."""
    import os
    import tempfile
    from sqlalchemy import create_engine, text

    from flask import g
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import RowLevelSecurityFilter, SqlaTable
    from superset.models.core import Database
    from superset.utils.core import RowLevelSecurityFilterType, override_user

    import sps_akses
    from sps_dashboard_builder import rls_clause

    akhiran = os.urandom(3).hex()
    berkas = os.path.join(tempfile.gettempdir(), f"uji_alur_pk34_{akhiran}.db")
    nama_db, awalan = f"uji_alur_pk34_{akhiran}", f"uji34{akhiran}_"
    dibuat: dict[str, list] = {"dataset": [], "rls": [], "user": [], "role": [], "profil": []}
    aturan_lama, g_lama = sps_akses.muat_aturan, getattr(g, "user", None)
    sps_akses.muat_aturan = lambda: {"aturan": [{"nama": "uji", "kapan": {}, "lingkup": ["cabang"], "peran": []}]}
    try:
        admin = sm.find_user(username=os.environ.get("ADMIN_USERNAME", "admin"))
        _yakin(admin is not None, "pengguna admin tidak ditemukan")
        g.user = admin
        # --- data, database, dataset, aturan RLS
        eng = create_engine(f"sqlite:///{berkas}")
        with eng.begin() as c:
            for nama, (kolom, baris, _) in _DATA_NYATA.items():
                c.execute(text(f"create table {awalan}{nama} ({', '.join(kolom)})"))
                for b in baris:
                    c.execute(text(f"insert into {awalan}{nama} values ({', '.join(':p%d' % n for n in range(len(kolom)))})"),
                              {f"p{n}": v for n, v in enumerate(b)})
        database = Database(database_name=nama_db, sqlalchemy_uri=f"sqlite:///{berkas}")
        db.session.add(database)
        db.session.flush()
        ds: dict[str, SqlaTable] = {}
        for nama, (kolom, _, akses) in _DATA_NYATA.items():
            t = SqlaTable(table_name=f"{awalan}{nama}", database=database, owners=[admin])
            db.session.add(t)
            db.session.flush()
            t.fetch_metadata()
            ds[nama] = t
            if akses:
                r = RowLevelSecurityFilter(name=f"{awalan}akses_{nama}", filter_type=RowLevelSecurityFilterType.BASE, roles=[],
                                           tables=[t], clause=rls_clause(akses))
                db.session.add(r)
        db.session.flush()
        # --- role & pengguna
        role_penuh = sm.add_role(f"{awalan}penuh")
        role_sebagian = sm.add_role(f"{awalan}sebagian")
        role_nol = sm.add_role(f"{awalan}nol")
        for nama, t in ds.items():
            pv = sm.add_permission_view_menu("datasource_access", t.get_perm())
            sm.add_permission_role(role_penuh, pv)
            if nama == "jual":
                sm.add_permission_role(role_sebagian, pv)
        db.session.add(RowLevelSecurityFilter(name=f"{awalan}aturan_target", filter_type=RowLevelSecurityFilterType.REGULAR,
                                              roles=[role_penuh], tables=[ds["target"]], clause="KD = 'C02'"))
        gamma, alpha = sm.find_role("Pengguna"), sm.find_role("Penyusun Data")
        pengguna = {}
        for nama, peran, cabang in (("c02", [gamma, role_penuh], "C02"), ("c01", [gamma, role_penuh], "C01"),
                                    ("alpha_c02", [alpha, role_penuh], "C02"), ("tanpa_profil", [gamma, role_penuh], None),
                                    ("sebagian", [gamma, role_sebagian], "C02"), ("tanpa_akses", [gamma, role_nol], "C02")):
            u = sm.add_user(f"{awalan}{nama}", nama, "uji", f"{awalan}{nama}@uji.local", peran[0], password=os.urandom(8).hex())
            for r in peran[1:]:
                u.roles.append(r)
            if cabang:
                sps_akses._simpan(u.username, {"username": u.username, "cabang": cabang})
                dibuat["profil"].append(u.username)
            pengguna[nama] = u
        pengguna["admin"] = admin
        db.session.commit()
        i = {nama: t.id for nama, t in ds.items()}

        def sebagai(nama: str):
            g.user = pengguna[nama]
            g._sps_akses = None
            return override_user(pengguna[nama])

        def baca_dataset(t, kolom: list[str], nama: str) -> list[tuple]:
            with sebagai(nama):
                q = t.get_sqla_query(columns=kolom, is_timeseries=False, metrics=[], filter=[], extras={}, row_limit=None, groupby=None)
                sql = t.database.compile_sqla_query(q.sqla_query, catalog=t.catalog, schema=t.schema)
                df = t.database.get_df(sql, catalog=t.catalog, schema=t.schema)
            return [tuple(None if v != v else v for v in r) for r in df.itertuples(index=False, name=None)]

        def pratinjau(t, graf, id_hasil, nama):
            with sebagai(nama):
                a = alur.susun(t, graf, id_hasil, pakai_rls=True)
                df = t.database.get_df(prep._sql(t, a.query), catalog=t.catalog, schema=t.schema)
            return a.kolom, [tuple(None if v != v else v for v in r) for r in df.itertuples(index=False, name=None)]

        def simpan_hasil(t, graf, id_hasil, nomor: str):
            """Persis tahapan prep.simpan (tanpa cek izin): susun mentah -> klausa -> salinan -> dataset virtual -> RLS -> izin role."""
            with sebagai("admin"):
                a = alur.susun(t, graf, id_hasil, pakai_rls=False)
                klausa, salinan = prep.klausa_akses(t, a), prep.aturan_salinan(t, a)
                baru = SqlaTable(table_name=f"{awalan}hasil{nomor}", database=t.database, sql=prep._sql(t, a.query), owners=[admin])
                db.session.add(baru)
                db.session.flush()
                baru.fetch_metadata()
                if klausa:
                    prep._pasang_rls(baru, klausa)
                prep._pasang_salinan(baru, salinan)
                prep._salin_akses([t] + [db.session.get(SqlaTable, k) for k, _, _ in a.gabung], baru)
                db.session.flush()
            return baru, a, klausa

        # --- 1. matriks: bentuk graf x pengguna
        total_sel, tanpa_izin = 0, 0
        for n, (nama, graf, id_hasil, utama, harapan) in enumerate(_bentuk(i)):
            graf = _graf(graf["node"], graf["sisi"])
            baru, a, klausa = simpan_hasil(ds[utama], graf, id_hasil, str(n))
            dibuat["dataset"].append(baru)
            for peng, jumlah in harapan.items():
                tersimpan = baca_dataset(baru, a.kolom, peng)
                _yakin(len(tersimpan) == jumlah, f"[{nama}] {peng}: dataset tersimpan {len(tersimpan)} baris, seharusnya {jumlah} (klausa: {klausa})")
                if peng not in ("tanpa_profil",):
                    kolom_p, lihat = pratinjau(ds[utama], graf, id_hasil, peng)
                    _yakin(kolom_p == a.kolom, f"[{nama}] kolom pratinjau beda: {kolom_p} vs {a.kolom}")
                    kelebihan = [b for b in tersimpan if b not in lihat]
                    _yakin(not kelebihan, f"[{nama}] {peng}: dataset tersimpan memuat baris yang tidak terlihat di pratinjau: {kelebihan[:3]}")
                    with sebagai(peng):             # PK 3.5: profil kolom dibaca lewat RLS pengguna yang sama dengan pratinjau
                        pr = profil.profil_alur(ds[utama], alur.susun(ds[utama], graf, id_hasil, pakai_rls=True))
                    _yakin(pr["baris"] == len(lihat) and [x["nama"] for x in pr["kolom"]] == a.kolom,
                           f"[{nama}] {peng}: profil {pr['baris']} baris, pratinjau {len(lihat)} (RLS tidak dihormati)")
                total_sel += 1
            # role yang tidak memegang SEMUA sumber tidak diberi dataset hasil; role penuh diberi
            perm = sm.find_permission_view_menu("datasource_access", baru.get_perm())
            _yakin(perm in role_penuh.permissions, f"[{nama}] role dengan semua sumber tidak diberi akses dataset hasil")
            jumlah_sumber = len({k for k, _, _ in a.gabung} | {ds[utama].id})
            _yakin((perm in role_sebagian.permissions) is (jumlah_sumber == 1), f"[{nama}] role sebagian salah diberi/ditolak dataset hasil")
            _yakin(perm not in role_nol.permissions, f"[{nama}] role tanpa akses diberi dataset hasil")
            # pengguna tanpa akses sumber (juga yang ada di cabang kanan) ditolak saat menyusun
            for peng in ("tanpa_akses", "sebagian"):
                if peng == "sebagian" and jumlah_sumber == 1:
                    continue
                with sebagai(peng):
                    try:
                        alur.susun(ds[utama], graf, id_hasil, pakai_rls=True)
                    except alat.IzinDitolak:
                        tanpa_izin += 1
                    else:
                        raise RuntimeError(f"[{nama}] {peng} seharusnya ditolak (tidak punya akses ke sumber)")
        # --- 2. penyimpanan ditolak bila kolom akses tak terbawa
        with sebagai("admin"):
            for nama, graf, kata in _tolak_nyata(i):
                a = alur.susun(ds["jual"], graf, None, pakai_rls=False)
                try:
                    prep.klausa_akses(ds["jual"], a)
                    prep.aturan_salinan(ds["jual"], a)
                except alat.InputSalah as exc:
                    _yakin(kata in str(exc), f"[{nama}] galat tak terduga: {exc}")
                else:
                    raise RuntimeError(f"[{nama}] penyimpanan seharusnya ditolak")
        return (f"{len(_bentuk(i))} bentuk graf x 5 pengguna ({total_sel} sel) di Superset sungguhan: jumlah baris sesuai, tidak ada baris di luar "
                f"pratinjau pengguna; {tanpa_izin} penolakan tanpa akses sumber; {len(_tolak_nyata(i))} graf tanpa kolom akses ditolak")
    finally:
        sps_akses.muat_aturan = aturan_lama
        db.session.rollback()
        _bersihkan(awalan, nama_db, berkas)
        g.user = g_lama


def _bersihkan(awalan: str, nama_db: str, berkas: str) -> None:
    """Hapus semua yang dibuat jalankan_nyata (dataset, aturan RLS, pengguna, role, profil, database, berkas)."""
    import os
    from sqlalchemy import delete

    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import RowLevelSecurityFilter, SqlaTable
    from superset.models.core import Database

    import sps_akses

    for r in db.session.query(RowLevelSecurityFilter).filter(RowLevelSecurityFilter.name.like(f"{awalan}%")).all():
        db.session.delete(r)
    for r in db.session.query(RowLevelSecurityFilter).all():
        if r.name.endswith(f"› {awalan}hasil") or any(t.table_name.startswith(awalan) for t in r.tables):
            db.session.delete(r)
    db.session.flush()
    for t in db.session.query(SqlaTable).filter(SqlaTable.table_name.like(f"{awalan}%")).all():
        pv = sm.find_permission_view_menu("datasource_access", t.get_perm())
        for role in sm.get_all_roles():
            if pv in role.permissions:
                role.permissions.remove(pv)
        db.session.delete(t)
    for u in db.session.query(sm.user_model).filter(sm.user_model.username.like(f"{awalan}%")).all():
        db.session.execute(delete(sps_akses.PROFIL_TABLE).where(sps_akses.PROFIL_TABLE.c.username == u.username))
        db.session.delete(u)
    for r in sm.get_all_roles():
        if r.name.startswith(awalan):
            db.session.delete(r)
    d = db.session.query(Database).filter_by(database_name=nama_db).one_or_none()
    if d is not None:
        db.session.delete(d)
    db.session.commit()
    try:
        os.remove(berkas)
    except OSError:
        pass


if __name__ == "__main__":
    from superset.app import create_app
    with create_app().app_context():
        print(jalankan())
        print(jalankan_nyata())
