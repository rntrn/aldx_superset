"""Uji alur v2 (PK 3.1 - 3.3) tanpa database Superset (hasil node dijalankan di SQLite sementara): dipakai sps_uji.py dan bisa dijalankan sendiri di container."""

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
    n3 = _uji_node()
    n4 = _uji_api()
    return f"{len(kasus)} alur lama identik via graf, 7 aturan validasi, hasil ganda sah; {n3}; {n4}"


# --- PK 3.3: cabang kanan, union, pivot, unpivot ---------------------------------------------------
class _Kol:
    def __init__(self, nama):
        self.column_name, self.is_active, self.expression = nama, True, None


class _Ds:
    """Dataset tiruan: cukup untuk jalur data mentah (pakai_rls=False) tanpa database Superset."""
    def __init__(self, id_, kolom):
        self.id, self.database_id, self.table_name, self.schema, self.sql, self.catalog = id_, 1, f"t{id_}", None, None, None
        self.columns = [_Kol(k) for k in kolom]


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
