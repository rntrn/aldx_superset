"""Alur persiapan data v2: graf node (Fase 3, PK 3.1 + 3.2).

Alur lama = daftar langkah linear (prep.py). Alur v2 = graf asiklik:

    {"versi": 2,
     "node": [{"id": "s1", "jenis": "sumber",    "dataset_id": 3},
              {"id": "b1", "jenis": "bersihkan", "langkah": [ ...langkah prep.py... ]},
              {"id": "s2", "jenis": "sumber",    "dataset_id": 7},
              {"id": "g1", "jenis": "gabung",    "tipe": "inner|left", "kunci": [{"kiri": "a", "kanan": "b"}], "kolom": []},
              {"id": "h1", "jenis": "hasil",     "nama": "hasil_saya"}],
     "sisi": [{"dari": "s1", "ke": "b1"},
              {"dari": "b1", "ke": "g1", "sisi": "kiri"},
              {"dari": "s2", "ke": "g1", "sisi": "kanan"},
              {"dari": "g1", "ke": "h1"}]}

Aturan: asiklik, maksimal 20 node, semua sumber di satu database, gabung menerima tepat dua sisi masuk
(kiri lalu kanan), node lain satu sisi masuk, sumber tanpa sisi masuk, hasil tanpa sisi keluar. Langkah di
dalam node bersihkan memakai format prep.py (jenis `gabung` dilarang di sini: pakai node gabung).

Node tambahan PK 3.3 (di samping sumber/bersihkan/gabung/hasil):
    union   2 sisi (kiri, kanan); "semua": true (UNION ALL, bawaan) | false; "tipe": {"kolom": "teks|angka|tanggal"}
            kolom dicocokkan NAMA (huruf besar/kecil diabaikan), hanya kolom yang ada di kedua sisi
    pivot   "kelompok": [..], "kolom": kolom pivot, "nilai": [daftar nilai -> kolom baru, maks. 30],
            "ukuran": {"kolom": .., "agg": "SUM"}
    unpivot "tetap": [..], "kolom": [kolom dilebur jadi baris], "nama_kolom", "nama_nilai", "tipe"
Sisi kanan gabung/union boleh berupa node apa saja (cabang: sumber, bersihkan, gabung lain, union, pivot...); sisi yang
sama boleh dipakai beberapa node (cabang) dan satu graf boleh punya beberapa hasil. Batas: 20 node per graf, dan
`MAKS_EKSPANSI` node yang disusun per hasil (sisi yang dipakai dua kali disusun dua kali).

Node sql (PK A): query SQL bebas (hanya SELECT) atas satu atau lebih node SUMBER (bukan node lain), dirujuk di
query itu memakai id node-nya sendiri sebagai nama tabel (mis. `SELECT s1.a, s2.b FROM s1 JOIN s2 ON s1.k=s2.k`).
    sql     "sql_teks": query SQL, "node_masuk": [id node sumber yang boleh dirujuk; sisi masuk harus persis sama]
Sisi masuk pertama di `node_masuk` dipakai sebagai "kiri" (jalur utama, dasarnya dipakai untuk `dataset utama`);
sisanya ditempel sebagai CTE tambahan (seperti cabang gabung/union). Validasi (tabel di luar daftar ditolak, DDL/DML
ditolak, hanya SELECT) ada di `sps_studio.prep.periksa_sql`, dipanggil statis di sini dan lagi saat kompilasi
(pertahanan berlapis). Kolom hasil HARUS diberi nama eksplisit (tanpa `SELECT *`); warisan hak akses kolom hanya
dikenali untuk node sql dengan SATU sumber dan kolom yang tidak diubah nama/bentuknya (selain itu kolom dianggap
turunan -> penyimpanan ditolak bila kolom hak akses dataset asal hilang, sama seperti langkah transformasi lain).

Node ml_prediksi (PK B, "Coba Prediksi"): satu-satunya node yang boleh tersambung DARI node hasil (sisi keluar hasil
hanya boleh menuju tepat satu node ml_prediksi) - murni catatan di kanvas (hasil "Coba Prediksi" dari ml_prediksi.py:
model dilatih di luar kompilator ini), tidak ikut disusun jadi SQL (dilewati begitu saja bila ditelusuri). Field:
`kolom_target`, `pendekatan_terpilih`, `ringkasan_ai`.

Kompilator: tiap hasil disusun dari nol (jalur kiri dari sumber -> hasil) memakai kompilator langkah prep.py,
satu subquery per langkah/node. Node gabung = langkah `gabung` prep.py, sehingga alur lama (satu garis)
menghasilkan SQL IDENTIK dengan sebelumnya. Sisi kanan berupa cabang disusun rekursif sebagai
alur sendiri lalu ditempel sebagai subquery. Hak akses (RLS) memakai `Alur.asal`/`Alur.gabung` yang
sama, jadi hasil mewarisi aturan semua sumber (PK 3.4 menambah uji matriks).

Zona (PK D): pengelompokan kanvas murni visual, tidak ikut dikompilasi. Tiap node boleh punya `zona_id`
opsional yang merujuk ke entri di `graf["zona"]` (daftar {"id", "nama", "warna" ('#rrggbb'), "terlipat"}).
`periksa()` memvalidasi referensi ini (id unik, nama/warna terisi, zona_id node harus ada di daftar zona)
tetapi tidak mewajibkannya: graf lama tanpa `zona`/`zona_id` tetap sah (diperlakukan sebagai daftar kosong).
Status eksekusi terakhir tiap node (ditampilkan sebagai titik warna di kanvas) tidak disimpan di sini:
itu murni status pratinjau terakhir di sisi klien (alurgraf.js), karena server tidak menyimpan riwayat
eksekusi per node.
"""

from __future__ import annotations

import re
from typing import Any, Callable

from sps_ai import alat

from . import prep

VERSI_SKEMA = 2
MAKS_NODE = 20
JENIS_NODE = ("sumber", "bersihkan", "gabung", "union", "pivot", "unpivot", "sql", "hasil", "ml_prediksi")
DUA_SISI = ("gabung", "union")                 # node dengan sisi masuk kiri + kanan
MAKS_EKSPANSI = 3 * MAKS_NODE                  # batas node yang disusun ulang per hasil (sisi yang dipakai bersama dihitung tiap pemakai)
LANGKAH_NODE = ("gabung", "union", "pivot", "unpivot", "sql")   # bukan langkah di node bersihkan: pakai node sendiri
NAMA_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,19}$")
WARNA_ZONA = re.compile(r"^#[0-9A-Fa-f]{6}$")


# --- Konversi alur lama -> graf --------------------------------------------------------------
def dari_langkah(dataset_id: int, langkah: list[dict], nama: str = "hasil") -> dict:
    """Alur lama (daftar langkah) -> graf satu garis: sumber -> bersihkan [-> gabung -> bersihkan ...] -> hasil.

    Langkah `gabung` menjadi node gabung dengan sumber kanan sendiri; langkah lain dikelompokkan ke node
    bersihkan. Urutan langkah dipertahankan persis."""
    node: list[dict] = [{"id": "s1", "jenis": "sumber", "dataset_id": int(dataset_id)}]
    sisi: list[dict] = []
    akhir, nomor, kelompok = "s1", {"b": 0, "g": 0, "s": 1}, []

    def sambung(dari: str, ke: str, **extra) -> None:
        sisi.append({"dari": dari, "ke": ke, **extra})

    def tutup_kelompok() -> None:
        nonlocal akhir, kelompok
        if kelompok:
            nomor["b"] += 1
            nid = f"b{nomor['b']}"
            node.append({"id": nid, "jenis": "bersihkan", "langkah": kelompok})
            sambung(akhir, nid)
            akhir, kelompok = nid, []

    for l in langkah or []:
        if l.get("jenis") != "gabung":
            kelompok.append(l)
            continue
        tutup_kelompok()
        nomor["g"] += 1
        nomor["s"] += 1
        gid, sid = f"g{nomor['g']}", f"s{nomor['s']}"
        node.append({"id": sid, "jenis": "sumber", "dataset_id": int(l.get("dataset_id") or 0)})
        node.append({"id": gid, "jenis": "gabung", "tipe": l.get("tipe") or "inner",
                     "kunci": l.get("kunci") or [], "kolom": l.get("kolom") or []})
        sambung(akhir, gid, sisi="kiri")
        sambung(sid, gid, sisi="kanan")
        akhir = gid
    tutup_kelompok()
    node.append({"id": "h1", "jenis": "hasil", "nama": nama})
    sambung(akhir, "h1")
    return {"versi": VERSI_SKEMA, "node": node, "sisi": sisi}


def adalah_graf(alur: Any) -> bool:
    return isinstance(alur, dict) and alur.get("versi") == VERSI_SKEMA and "node" in alur


def normalkan(alur: Any, dataset_id: int | None = None) -> dict:
    """Terima bentuk lama (daftar langkah) atau v2 (graf); selalu kembalikan graf. Bentuk lama butuh dataset_id."""
    if isinstance(alur, list):
        if dataset_id is None:
            raise alat.InputSalah("Alur lama butuh dataset asal untuk dibaca sebagai graf.")
        return dari_langkah(dataset_id, alur)
    if adalah_graf(alur):
        return alur
    raise alat.InputSalah("Format alur tidak dikenal (harus daftar langkah atau graf versi 2).")


# --- Validasi ---------------------------------------------------------------------------------
def periksa(graf: dict, database_dari: Callable[[int], Any] | None = None) -> dict:
    """Validasi graf; kembalikan indeks {'node': {id: node}, 'masuk': {id: [(dari, sisi)]}, 'hasil': [id]}.

    database_dari(dataset_id) -> pengenal database (opsional; bila ada, semua sumber harus satu database)."""
    if not adalah_graf(graf):
        raise alat.InputSalah("Alur bukan graf versi 2.")
    daftar = graf.get("node") or []
    if not 1 <= len(daftar) <= MAKS_NODE:
        raise alat.InputSalah(f"Alur harus punya 1-{MAKS_NODE} node (sekarang {len(daftar)}).")
    node: dict[str, dict] = {}
    for n in daftar:
        nid = str(n.get("id") or "")
        if not NAMA_ID.match(nid):
            raise alat.InputSalah(f"Id node '{nid}' tidak sah (huruf/angka/_, maks. 20, diawali huruf).")
        if nid in node:
            raise alat.InputSalah(f"Id node '{nid}' dipakai dua kali.")
        if n.get("jenis") not in JENIS_NODE:
            raise alat.InputSalah(f"Node '{nid}': jenis '{n.get('jenis')}' tidak dikenal.")
        node[nid] = n
    masuk: dict[str, list[tuple[str, str | None]]] = {i: [] for i in node}
    keluar: dict[str, int] = {i: 0 for i in node}
    keluar_ke: dict[str, list[str]] = {i: [] for i in node}
    for e in graf.get("sisi") or []:
        a, b = e.get("dari"), e.get("ke")
        if a not in node or b not in node:
            raise alat.InputSalah(f"Sisi {a} -> {b} merujuk node yang tidak ada.")
        if a == b:
            raise alat.InputSalah(f"Node '{a}' tidak boleh tersambung ke dirinya sendiri.")
        masuk[b].append((a, e.get("sisi")))
        keluar[a] += 1
        keluar_ke[a].append(b)
    for nid, n in node.items():
        j, m = n["jenis"], masuk[nid]
        if j == "sumber":
            if m:
                raise alat.InputSalah(f"Sumber '{nid}' tidak boleh punya sisi masuk.")
            if int(n.get("dataset_id") or 0) <= 0:
                raise alat.InputSalah(f"Sumber '{nid}' belum memilih dataset.")
        elif j == "sql":
            masuk_ids = n.get("node_masuk")
            if not isinstance(masuk_ids, list) or not masuk_ids:
                raise alat.InputSalah(f"Sql '{nid}' butuh minimal satu node sumber di 'node_masuk'.")
            if len(set(masuk_ids)) != len(masuk_ids):
                raise alat.InputSalah(f"Sql '{nid}': node_masuk tidak boleh berisi id yang sama dua kali.")
            for mid in masuk_ids:
                if mid not in node:
                    raise alat.InputSalah(f"Sql '{nid}': node_masuk '{mid}' tidak ada.")
                if node[mid]["jenis"] != "sumber":
                    raise alat.InputSalah(f"Sql '{nid}': node_masuk '{mid}' harus berjenis sumber.")
            if {a for a, _ in m} != set(masuk_ids) or len(m) != len(masuk_ids):
                raise alat.InputSalah(f"Sql '{nid}': sisi masuk harus persis sama dengan node_masuk.")
            try:
                prep.periksa_sql(str(n.get("sql_teks") or ""), set(masuk_ids))
            except alat.InputSalah as exc:
                raise alat.InputSalah(f"Sql '{nid}': {exc}") from exc
        elif j in DUA_SISI:
            if len(m) != 2 or {s for _, s in m} != {"kiri", "kanan"}:
                raise alat.InputSalah(f"{j.capitalize()} '{nid}' harus menerima tepat 2 sisi masuk: kiri dan kanan.")
        elif len(m) != 1:
            raise alat.InputSalah(f"Node {j} '{nid}' harus menerima tepat 1 sisi masuk (sekarang {len(m)}).")
        if j == "hasil":
            tujuan = keluar_ke[nid]
            if tujuan and not (len(tujuan) == 1 and node[tujuan[0]]["jenis"] == "ml_prediksi"):
                raise alat.InputSalah(f"Hasil '{nid}' tidak boleh punya sisi keluar (kecuali satu node ml_prediksi).")
        if j == "ml_prediksi":
            if keluar_ke[nid]:
                raise alat.InputSalah(f"Node ml_prediksi '{nid}' tidak boleh punya sisi keluar.")
            if m and node[m[0][0]]["jenis"] != "hasil":
                raise alat.InputSalah(f"Node ml_prediksi '{nid}' harus tersambung dari node hasil.")
            if not str(n.get("kolom_target") or "").strip():
                raise alat.InputSalah(f"Node ml_prediksi '{nid}' butuh kolom_target.")
            if not str(n.get("ringkasan_ai") or "").strip():
                raise alat.InputSalah(f"Node ml_prediksi '{nid}' butuh ringkasan_ai.")
        if j == "bersihkan":
            for l in n.get("langkah") or []:
                if l.get("jenis") in LANGKAH_NODE:
                    raise alat.InputSalah(f"Node '{nid}': {l.get('jenis')} dibuat sebagai node sendiri, bukan langkah.")
        if j == "pivot" and not (isinstance(n.get("nilai"), list) and 1 <= len(n["nilai"]) <= 30):
            raise alat.InputSalah(f"Pivot '{nid}' butuh daftar nilai (1-30) yang menjadi kolom baru.")
        if j == "unpivot" and not n.get("kolom"):
            raise alat.InputSalah(f"Unpivot '{nid}' butuh minimal satu kolom yang dijadikan baris.")
    _periksa_asiklik(node, masuk)
    hasil = [i for i, n in node.items() if n["jenis"] == "hasil"]
    if not hasil:
        raise alat.InputSalah("Alur butuh minimal satu node hasil.")
    for i in hasil:
        besar = _ukuran_ekspansi(node, masuk, i)
        if besar > MAKS_EKSPANSI:
            raise alat.InputSalah(f"Hasil '{i}' terlalu rumit: sisi yang dipakai berulang membuatnya menyusun {besar} node "
                                  f"(batas {MAKS_EKSPANSI}).")
    nama = [str(node[i].get("nama") or "").lower() for i in hasil]
    if len(set(nama)) != len(nama):
        raise alat.InputSalah("Nama hasil harus berbeda-beda.")
    if database_dari:
        db = {database_dari(int(n["dataset_id"])) for n in node.values() if n["jenis"] == "sumber"}
        if len(db) > 1:
            raise alat.InputSalah("Semua sumber dalam satu alur harus berada di database yang sama.")
    zona = _periksa_zona(graf.get("zona") or [], node)
    return {"node": node, "masuk": masuk, "hasil": hasil, "zona": zona}


def _periksa_zona(daftar: Any, node: dict) -> dict:
    """Validasi `graf["zona"]` (pengelompokan visual node, PK D); kembalikan {id: zona}. Opsional: graf lama
    tanpa field ini (atau node tanpa `zona_id`) tetap sah."""
    if not isinstance(daftar, list):
        raise alat.InputSalah("'zona' harus berupa daftar.")
    zona: dict[str, dict] = {}
    for z in daftar:
        if not isinstance(z, dict):
            raise alat.InputSalah("Setiap zona harus berupa objek.")
        zid = str(z.get("id") or "")
        if not NAMA_ID.match(zid):
            raise alat.InputSalah(f"Id zona '{zid}' tidak sah (huruf/angka/_, maks. 20, diawali huruf).")
        if zid in zona:
            raise alat.InputSalah(f"Id zona '{zid}' dipakai dua kali.")
        if not str(z.get("nama") or "").strip():
            raise alat.InputSalah(f"Zona '{zid}' belum diberi nama.")
        if not WARNA_ZONA.match(str(z.get("warna") or "")):
            raise alat.InputSalah(f"Zona '{zid}': warna harus kode heksa '#rrggbb'.")
        zona[zid] = z
    for nid, n in node.items():
        zid = n.get("zona_id")
        if zid is not None and str(zid) not in zona:
            raise alat.InputSalah(f"Node '{nid}': zona '{zid}' tidak ada.")
    return zona


def _ukuran_ekspansi(node: dict, masuk: dict, nid: str, cache: dict | None = None) -> int:
    """Jumlah node yang disusun untuk satu hasil: sisi yang dipakai dua pemakai disusun dua kali."""
    cache = {} if cache is None else cache
    if nid not in cache:
        cache[nid] = 1 + sum(_ukuran_ekspansi(node, masuk, a, cache) for a, _ in masuk[nid])
    return cache[nid]


def _periksa_asiklik(node: dict, masuk: dict) -> None:
    """Urutan topologis (Kahn); sisa node = ada siklus."""
    derajat = {i: len(m) for i, m in masuk.items()}
    anak: dict[str, list[str]] = {i: [] for i in node}
    for b, m in masuk.items():
        for a, _ in m:
            anak[a].append(b)
    antre = [i for i, d in derajat.items() if d == 0]
    selesai = 0
    while antre:
        i = antre.pop()
        selesai += 1
        for b in anak[i]:
            derajat[b] -= 1
            if derajat[b] == 0:
                antre.append(b)
    if selesai != len(node):
        raise alat.InputSalah("Alur tidak boleh berputar (ada siklus antar node).")


def urutan_topologis(graf: dict) -> list[str]:
    """Id node dalam urutan yang aman dijalankan (hulu dulu); urutan tetap untuk graf yang sama."""
    ind = periksa(graf)
    sisa = {i: len(m) for i, m in ind["masuk"].items()}
    anak: dict[str, list[str]] = {i: [] for i in ind["node"]}
    for b, m in ind["masuk"].items():
        for a, _ in m:
            anak[a].append(b)
    siap = sorted(i for i, d in sisa.items() if d == 0)
    hasil: list[str] = []
    while siap:
        i = siap.pop(0)
        hasil.append(i)
        for b in anak[i]:
            sisa[b] -= 1
            if sisa[b] == 0:
                siap.append(b)
        siap.sort()
    return hasil


# --- Kompilator --------------------------------------------------------------------------------
def _jalur(ind: dict, nid: str) -> tuple[int, list[dict], int]:
    """(dataset sumber utama, langkah, jumlah node) untuk node `nid`, menelusuri sisi kiri ke hulu.

    Sisi kanan gabung/union yang bukan sumber tunggal ditulis sebagai `"cabang": id_node` pada langkahnya;
    `susun` menyusunnya rekursif sebagai alur sendiri."""
    rantai, sekarang = [], nid
    while True:
        n = ind["node"][sekarang]
        if n["jenis"] == "sumber":
            break
        masuk = ind["masuk"][sekarang]
        if n["jenis"] in DUA_SISI:
            kiri = next((a for a, s in masuk if s == "kiri"), None)
        elif n["jenis"] == "sql":
            kiri = n["node_masuk"][0]                 # sisi masuk pertama = jalur utama (kiri); sisanya cabang
        else:
            kiri = masuk[0][0]
        rantai.append(n)
        sekarang = kiri
    langkah: list[dict] = []
    for n in reversed(rantai):
        j = n["jenis"]
        if j == "bersihkan":
            langkah.extend(n.get("langkah") or [])
        elif j in DUA_SISI:
            kanan = next(a for a, s in ind["masuk"][n["id"]] if s == "kanan")
            if j == "gabung":
                l = {"jenis": "gabung", "tipe": n.get("tipe") or "inner", "kunci": n.get("kunci") or [],
                     "kolom": n.get("kolom") or []}
            else:
                l = {"jenis": "union", "semua": n.get("semua") is not False, "tipe": n.get("tipe") or {}}
            if ind["node"][kanan]["jenis"] == "sumber" and j == "gabung":
                l["dataset_id"] = int(ind["node"][kanan]["dataset_id"])     # gabung sumber tunggal = jalur lama, SQL identik
            else:
                l["cabang"] = kanan
            langkah.append(l)
        elif j == "pivot":
            langkah.append({"jenis": "pivot", "kelompok": n.get("kelompok") or [], "kolom": n.get("kolom"),
                            "nilai": n.get("nilai"), "ukuran": n.get("ukuran") or {}})
        elif j == "unpivot":
            langkah.append({"jenis": "unpivot", "tetap": n.get("tetap") or [], "kolom": n.get("kolom") or [],
                            "nama_kolom": n.get("nama_kolom"), "nama_nilai": n.get("nama_nilai"), "tipe": n.get("tipe")})
        elif j == "sql":
            masuk_ids = n["node_masuk"]
            langkah.append({"jenis": "sql", "sql_teks": str(n.get("sql_teks") or ""),
                            "utama_alias": masuk_ids[0], "cabangs": list(masuk_ids[1:])})
    return int(ind["node"][sekarang]["dataset_id"]), langkah, len(rantai) + 1


def jalur_hasil(graf: dict, id_hasil: str | None = None, ind: dict | None = None) -> tuple[int, list[dict]]:
    """(dataset sumber utama, daftar langkah prep.py) untuk satu hasil, dengan menelusuri sisi kiri ke hulu."""
    ind = ind or periksa(graf)
    id_hasil = id_hasil or ind["hasil"][0]
    if id_hasil not in ind["hasil"]:
        raise alat.InputSalah(f"Hasil '{id_hasil}' tidak ada.")
    utama, langkah, _ = _jalur(ind, id_hasil)
    return utama, langkah


def _tandai_cabang(a: prep.Alur, utama: int) -> prep.Alur:
    """Alur cabang -> siap ditempel di sisi kanan: kolom asal dasarnya diberi penanda dataset ('#id:kolom') dan dasarnya
    dicatat sebagai dataset yang ikut membatasi hak akses (kolom akses wajib tetap ada atau terpasangkan lewat kunci)."""
    def tanda(v):
        return v if v is None or v.startswith("#") else prep.asal_kanan(utama, v)

    asal = {k: tanda(v) for k, v in a.asal.items()}
    gabung = [(utama, "inner", {})] + [(i, t, {k: tanda(v) for k, v in p.items()}) for i, t, p in a.gabung]
    return prep.Alur(a.query, list(a.kolom), asal, gabung)


def _alur_node(t, ind: dict, nid: str, pakai_rls: bool, anggaran: list[int], cabang: bool = False) -> prep.Alur:
    utama, langkah, banyak = _jalur(ind, nid)
    anggaran[0] += banyak
    if anggaran[0] > MAKS_EKSPANSI:
        raise alat.InputSalah(f"Alur terlalu rumit: lebih dari {MAKS_EKSPANSI} node harus disusun.")
    jadi = []
    for l in langkah:
        if "cabang" in l:
            sisa = {k: v for k, v in l.items() if k != "cabang"}
            jadi.append({**sisa, "_cabang": _alur_node(t, ind, l["cabang"], pakai_rls, anggaran, True)})
        elif "cabangs" in l:
            sisa = {k: v for k, v in l.items() if k != "cabangs"}
            jadi.append({**sisa, "_cabangs": {mid: _alur_node(t, ind, mid, pakai_rls, anggaran, True) for mid in l["cabangs"]}})
        else:
            jadi.append(l)
    ds = alat._dataset(utama) if cabang else t
    if cabang and ds.database_id != t.database_id:
        raise alat.InputSalah(f"Dataset '{ds.table_name}' ada di database lain; alur hanya bisa satu database.")
    hasil = prep._susun(ds, jadi, pakai_rls)
    return _tandai_cabang(hasil, utama) if cabang else hasil


def susun(t, graf: dict, id_hasil: str | None = None, pakai_rls: bool = True) -> prep.Alur:
    """SELECT akhir satu hasil. `t` = dataset sumber utama (SqlaTable).

    Hak akses: pakai_rls=True -> tiap sumber (juga di cabang) dibaca lewat RLS user; pakai_rls=False -> data mentah untuk
    disimpan, dan `prep.klausa_akses` / `prep.aturan_salinan` membaca `Alur.asal`/`Alur.gabung` (semua sumber, AND)."""
    ind = periksa(graf, lambda i: alat._dataset(i).database_id)
    id_hasil = id_hasil or ind["hasil"][0]
    if id_hasil not in ind["hasil"]:
        raise alat.InputSalah(f"Hasil '{id_hasil}' tidak ada.")
    utama, _, _ = _jalur(ind, id_hasil)
    if utama != t.id:
        raise alat.InputSalah("Sumber utama alur tidak sama dengan dataset yang dibuka.")
    return _alur_node(t, ind, id_hasil, pakai_rls, [0])


def langkah_setara(alur: Any, dataset_id: int | None = None, id_hasil: str | None = None) -> tuple[int, list[dict]]:
    """Alur bentuk apa pun -> (dataset utama, langkah linear) untuk hasil terpilih (cabang ditulis sebagai id node)."""
    graf = normalkan(alur, dataset_id)
    return jalur_hasil(graf, id_hasil)


# --- API pratinjau / simpan / muat per hasil (PK 3.7) ----------------------------------------
KUNCI_EKSTRA = "aldx_alur"          # graf asal dicatat di `extra` dataset hasil agar bisa dimuat lagi


def _siapkan(graf: Any, id_node: str | None, hanya_hasil: bool) -> tuple[dict, dict, str, Any]:
    """Validasi graf (termasuk satu database) -> (graf, indeks, id node, dataset utama)."""
    if not adalah_graf(graf):
        raise alat.InputSalah("Alur bukan graf versi 2.")
    ind = periksa(graf, lambda i: alat._dataset(i).database_id)
    id_node = id_node or ind["hasil"][0]
    pilihan = ind["hasil"] if hanya_hasil else list(ind["node"])
    if id_node not in pilihan:
        raise alat.InputSalah(f"{'Hasil' if hanya_hasil else 'Node'} '{id_node}' tidak ada.")
    utama, _, _ = _jalur(ind, id_node)
    return graf, ind, id_node, alat._dataset(utama)


def pratinjau(graf: Any, id_node: str | None = None) -> dict:
    """Contoh baris sampai node mana pun (untuk kanvas: klik node -> lihat datanya), lewat RLS user yang membuka."""
    graf, ind, id_node, t = _siapkan(graf, id_node, hanya_hasil=False)
    aman = _alur_node(t, ind, id_node, True, [0])
    hasil = prep.pratinjau_alur(t, aman, lambda: _alur_node(t, ind, id_node, False, [0]))
    return {**hasil, "node": id_node}


def simpan(graf: Any, id_hasil: str | None = None, nama: str | None = None) -> dict:
    """Simpan SATU hasil sebagai dataset virtual (hak akses semua sumber diwariskan); graf dicatat di extra dataset."""
    graf, ind, id_hasil, t = _siapkan(graf, id_hasil, hanya_hasil=True)
    nama = nama or ind["node"][id_hasil].get("nama")
    if not nama:
        raise alat.InputSalah("Beri nama dataset hasil.")
    return {**prep.simpan_alur(t, str(nama), lambda: _alur_node(t, ind, id_hasil, False, [0]), graf=graf), "hasil": id_hasil}


def simpan_semua(graf: Any) -> dict:
    """Simpan semua hasil. Nama diperiksa dulu (kosong/dobel/sudah ada) supaya tidak setengah jadi karena nama."""
    from superset import db
    from superset.connectors.sqla.models import SqlaTable

    graf, ind, _, t = _siapkan(graf, None, hanya_hasil=True)
    nama = {}
    for h in ind["hasil"]:
        n = str(ind["node"][h].get("nama") or "").strip()
        if not n:
            raise alat.InputSalah(f"Hasil '{h}' belum diberi nama.")
        if db.session.query(SqlaTable).filter_by(table_name=prep._nama(n).lower(), database_id=t.database_id).first():
            raise alat.InputSalah(f"Dataset '{prep._nama(n).lower()}' sudah ada; pakai nama lain untuk hasil '{h}'.")
        nama[h] = n
    selesai = []
    for h in ind["hasil"]:
        try:
            selesai.append(simpan(graf, h, nama[h]))
        except alat.InputSalah as exc:
            raise alat.InputSalah(f"{exc} (sudah tersimpan: {', '.join(s['nama'] for s in selesai) or 'tidak ada'}).") from None
    return {"hasil": selesai}


def muat(dataset_id: int) -> dict:
    """Graf yang dicatat saat dataset dibuat dari alur v2; None bila dataset dibuat cara lain. Hanya bila user boleh membaca dataset."""
    import json

    t = alat._dataset(dataset_id)         # alat._dataset memeriksa akses datasource user
    try:
        graf = (json.loads(t.extra or "{}") or {}).get(KUNCI_EKSTRA)
    except ValueError:
        graf = None
    return {"dataset_id": t.id, "nama": t.table_name, "graf": graf if adalah_graf(graf) else None}
