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

Kompilator: tiap hasil disusun dari nol (jalur kiri dari sumber -> hasil) memakai kompilator langkah prep.py,
satu subquery per langkah/node. Node gabung = langkah `gabung` prep.py, sehingga alur lama (satu garis)
menghasilkan SQL IDENTIK dengan sebelumnya. Sisi kanan gabung saat ini harus node sumber; sisi kanan berupa
cabang (union, pivot, hasil ganda) menyusul di PK 3.3. Hak akses (RLS) memakai `Alur.asal`/`Alur.gabung` yang
sama, jadi hasil mewarisi aturan semua sumber (PK 3.4 menambah uji matriks).
"""

from __future__ import annotations

import re
from typing import Any, Callable

from sps_ai import alat

from . import prep

VERSI_SKEMA = 2
MAKS_NODE = 20
JENIS_NODE = ("sumber", "bersihkan", "gabung", "hasil")
NAMA_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,19}$")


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
    for e in graf.get("sisi") or []:
        a, b = e.get("dari"), e.get("ke")
        if a not in node or b not in node:
            raise alat.InputSalah(f"Sisi {a} -> {b} merujuk node yang tidak ada.")
        if a == b:
            raise alat.InputSalah(f"Node '{a}' tidak boleh tersambung ke dirinya sendiri.")
        masuk[b].append((a, e.get("sisi")))
        keluar[a] += 1
    for nid, n in node.items():
        j, m = n["jenis"], masuk[nid]
        if j == "sumber":
            if m:
                raise alat.InputSalah(f"Sumber '{nid}' tidak boleh punya sisi masuk.")
            if int(n.get("dataset_id") or 0) <= 0:
                raise alat.InputSalah(f"Sumber '{nid}' belum memilih dataset.")
        elif j == "gabung":
            if len(m) != 2 or {s for _, s in m} != {"kiri", "kanan"}:
                raise alat.InputSalah(f"Gabung '{nid}' harus menerima tepat 2 sisi masuk: kiri dan kanan.")
        elif len(m) != 1:
            raise alat.InputSalah(f"Node {j} '{nid}' harus menerima tepat 1 sisi masuk (sekarang {len(m)}).")
        if j == "hasil" and keluar[nid]:
            raise alat.InputSalah(f"Hasil '{nid}' tidak boleh punya sisi keluar.")
        if j == "bersihkan":
            for l in n.get("langkah") or []:
                if l.get("jenis") == "gabung":
                    raise alat.InputSalah(f"Node '{nid}': gabung dibuat sebagai node gabung, bukan langkah.")
        if j == "gabung":
            kanan = next(a for a, s in m if s == "kanan")
            if node[kanan]["jenis"] != "sumber":
                raise alat.InputSalah(f"Gabung '{nid}': sisi kanan saat ini harus berupa sumber.")
    _periksa_asiklik(node, masuk)
    hasil = [i for i, n in node.items() if n["jenis"] == "hasil"]
    if not hasil:
        raise alat.InputSalah("Alur butuh minimal satu node hasil.")
    nama = [str(node[i].get("nama") or "").lower() for i in hasil]
    if len(set(nama)) != len(nama):
        raise alat.InputSalah("Nama hasil harus berbeda-beda.")
    if database_dari:
        db = {database_dari(int(n["dataset_id"])) for n in node.values() if n["jenis"] == "sumber"}
        if len(db) > 1:
            raise alat.InputSalah("Semua sumber dalam satu alur harus berada di database yang sama.")
    return {"node": node, "masuk": masuk, "hasil": hasil}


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
def jalur_hasil(graf: dict, id_hasil: str | None = None, ind: dict | None = None) -> tuple[int, list[dict]]:
    """(dataset sumber utama, daftar langkah prep.py) untuk satu hasil, dengan menelusuri sisi kiri ke hulu."""
    ind = ind or periksa(graf)
    id_hasil = id_hasil or ind["hasil"][0]
    if id_hasil not in ind["hasil"]:
        raise alat.InputSalah(f"Hasil '{id_hasil}' tidak ada.")
    rantai, sekarang = [], id_hasil
    while True:
        n = ind["node"][sekarang]
        if n["jenis"] == "sumber":
            break
        masuk = ind["masuk"][sekarang]
        kiri = next((a for a, s in masuk if s == "kiri"), None) if n["jenis"] == "gabung" else masuk[0][0]
        rantai.append(n)
        sekarang = kiri
    langkah: list[dict] = []
    for n in reversed(rantai):
        if n["jenis"] == "bersihkan":
            langkah.extend(n.get("langkah") or [])
        elif n["jenis"] == "gabung":
            kanan = next(a for a, s in ind["masuk"][n["id"]] if s == "kanan")
            langkah.append({"jenis": "gabung", "dataset_id": int(ind["node"][kanan]["dataset_id"]),
                            "tipe": n.get("tipe") or "inner", "kunci": n.get("kunci") or [],
                            "kolom": n.get("kolom") or []})
    return int(ind["node"][sekarang]["dataset_id"]), langkah


def susun(t, graf: dict, id_hasil: str | None = None, pakai_rls: bool = True) -> prep.Alur:
    """SELECT akhir satu hasil. `t` = dataset sumber utama (SqlaTable)."""
    ind = periksa(graf, lambda i: alat._dataset(i).database_id)
    utama, langkah = jalur_hasil(graf, id_hasil, ind)
    if utama != t.id:
        raise alat.InputSalah("Sumber utama alur tidak sama dengan dataset yang dibuka.")
    return prep._susun(t, langkah, pakai_rls)


def langkah_setara(alur: Any, dataset_id: int | None = None, id_hasil: str | None = None) -> tuple[int, list[dict]]:
    """Alur bentuk apa pun -> (dataset utama, langkah linear) untuk hasil terpilih."""
    graf = normalkan(alur, dataset_id)
    return jalur_hasil(graf, id_hasil)
