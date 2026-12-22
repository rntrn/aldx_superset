"""Persiapan data: alur langkah -> dataset virtual Superset.

Alur:  dataset asal -> langkah 1 -> langkah 2 -> ... -> dataset baru

Langkah yang tersedia (JSON dari browser):
    {"jenis": "pilih",      "kolom": ["a", "b"]}                     pilih/buang kolom
    {"jenis": "ganti_nama", "dari": "a", "ke": "a_baru"}
    {"jenis": "ubah_tipe",  "kolom": "a", "tipe": "teks|angka|tanggal"}
    {"jenis": "bersihkan",  "kolom": "a", "aksi": "trim|besar|kecil|isi_kosong", "nilai": "0"}
    {"jenis": "filter",     "kolom": "a", "op": "==", "nilai": ...}
    {"jenis": "hitung",     "nama": "rasio", "rumus": "total / jumlah_transaksi"}
    {"jenis": "agregasi",   "kelompok": ["a"], "ukuran": [{"kolom": "b", "agg": "SUM"}]}
    {"jenis": "gabung",     "dataset_id": 7, "tipe": "inner|left",
                            "kunci": [{"kiri": "kd_cabang", "kanan": "KD_CABANG"}], "kolom": ["NM_CABANG"]}

Node sql (PK A, lihat sps_studio.alur): langkah internal `{"jenis": "sql", "sql_teks": ..., "utama_alias": idnode,
"cabangs": [idnode, ...]}` disusun oleh alur.py, bukan ditulis langsung oleh pengguna/API. `sql_teks` adalah query
SQL bebas (hanya SELECT) yang merujuk node sumber lewat ID-nya sendiri sebagai nama tabel; `periksa_sql()` di bawah
memvalidasinya statis (dipanggil alur.py saat `periksa()`) DAN lagi di sini saat kompilasi (pertahanan berlapis).

Setiap langkah membungkus hasil langkah sebelumnya sebagai subquery dan disusun
dengan SQLAlchemy, sehingga SQL-nya otomatis cocok untuk Oracle, ClickHouse, MySQL.

KEAMANAN
    - Pratinjau memakai SQL dataset asal YANG SUDAH difilter hak akses user (RLS).
    - Dataset baru mewarisi aturan hak akses {{ sps_akses(...) }} dataset asal; kolom hak
      akses (mis. KD_CABANG) wajib tetap ada dan tidak diubah, kalau tidak penyimpanan ditolak.
    - Rumus kolom hitung diperiksa sqlglot: tanpa subquery / perintah SQL / kolom asing.
    - Aturan RLS biasa per role (mis. kd_cabang = 'C02' untuk role "Cabang Bandung") ikut disalin ke dataset baru
      dengan role & jenis yang sama; nama kolom disesuaikan. Aturan yang kolomnya hilang -> penyimpanan ditolak.
    - Gabung (join): dataset kanan harus boleh diakses user & di database yang sama. Dataset baru
      memakai hak akses KEDUA sisi (AND); untuk left join, baris kanan yang kosong tetap boleh
      (tidak membawa data). Hanya role yang boleh memakai SEMUA dataset asal yang diberi akses.
    - Node sql: query bebas, jadi dijaga lebih ketat. `periksa_sql()` menolak lebih dari satu
      pernyataan, perintah selain SELECT (DDL/DML apa pun), dan rujukan tabel di luar node sumber
      yang eksplisit diizinkan (`node_masuk`); kolom hasil wajib diberi nama eksplisit (tanpa `*`).
      Warisan hak akses hanya dikenali bila node sql memakai SATU sumber dan kolomnya tidak diubah
      nama/bentuk (lewat `exp.Column` apa adanya); selain itu dianggap turunan, sama seperti kolom
      hasil `hitung`/`ubah_tipe` -- penyimpanan ditolak bila kolom hak akses dataset asal hilang.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

import sqlglot
from sqlalchemy import Date, Float, String, and_, case, cast, column, func, literal, literal_column, select, text, union, union_all
from sqlglot import exp

from sps_ai import alat

NAMA_SAH = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,29}$")       # 30 karakter: batas Oracle lama
AGREGAT = {"SUM": func.sum, "AVG": func.avg, "MIN": func.min, "MAX": func.max, "COUNT": func.count}
TIPE = {"teks": String(255), "angka": Float(), "tanggal": Date()}
BERSIH = {"trim": func.trim, "besar": func.upper, "kecil": func.lower}
OP = {"==": lambda c, v: c == v, "!=": lambda c, v: c != v, ">": lambda c, v: c > v, "<": lambda c, v: c < v,
      ">=": lambda c, v: c >= v, "<=": lambda c, v: c <= v, "IN": lambda c, v: c.in_(v),
      "NOT IN": lambda c, v: c.not_in(v), "LIKE": lambda c, v: c.like(v),
      "KOSONG": lambda c, v: c.is_(None), "TIDAK KOSONG": lambda c, v: c.isnot(None)}
DILARANG = (exp.Select, exp.Subquery, exp.Union, exp.Insert, exp.Update, exp.Delete,
            exp.Drop, exp.Create, exp.Command, exp.Table)
DILARANG_SQL = (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create, exp.Command,
                exp.Alter, exp.TruncateTable, exp.Merge, exp.Attach, exp.Grant)
POLA_AKSES = re.compile(r"(\w+)\s*=\s*'([^']*)'")
BARIS_PRATINJAU = 500
DIALEK_SQLGLOT = {"postgresql": "postgres", "mssql": "tsql"}     # nama backend Superset -> nama dialek sqlglot


@dataclass
class Alur:
    """Hasil penerapan langkah: SELECT akhir + asal tiap kolom (untuk warisan hak akses)."""
    query: Any
    kolom: list[str]
    asal: dict[str, str | None] = field(default_factory=dict)   # kolom keluaran -> kolom asal (None = turunan)
    # per langkah gabung: (dataset kanan, tipe join, {kolom kunci kanan (huruf kecil): asal kolom kunci kiri})
    gabung: list[tuple[int, str, dict]] = field(default_factory=list)


def asal_kanan(dataset_id: int, kolom: str) -> str:
    """Penanda asal kolom dari dataset kanan, mis. '#7:KD_CABANG'."""
    return f"#{dataset_id}:{kolom}"


def _nama(n: str) -> str:
    n = str(n or "").strip()
    if not NAMA_SAH.match(n):
        raise alat.InputSalah(f"Nama kolom '{n}' tidak sah (huruf/angka/_, maks. 30, diawali huruf).")
    return n


def _cari(kolom: list[str], nama: str) -> str:
    """Nama kolom sesuai huruf besar/kecil aslinya; galat bila tidak ada."""
    for k in kolom:
        if k.lower() == str(nama).lower():
            return k
    raise alat.InputSalah(f"Kolom '{nama}' tidak ada pada langkah ini.")


def periksa_rumus(rumus: str, kolom: list[str]) -> str:
    """Rumus kolom hitung harus ekspresi sederhana atas kolom yang ada."""
    if ";" in rumus or "--" in rumus or "/*" in rumus:
        raise alat.InputSalah("Rumus tidak boleh berisi ';' atau komentar SQL.")
    try:
        pohon = sqlglot.parse_one(rumus)
    except sqlglot.errors.ParseError as exc:
        raise alat.InputSalah(f"Rumus tidak bisa dibaca: {exc}".split("\n")[0]) from exc
    if isinstance(pohon, DILARANG) or any(isinstance(n, DILARANG) for n in pohon.walk()):
        raise alat.InputSalah("Rumus tidak boleh berisi subquery atau perintah SQL.")
    for c in pohon.find_all(exp.Column):
        if c.table:
            raise alat.InputSalah("Rumus tidak boleh merujuk tabel lain.")
        _cari(kolom, c.name)
    return rumus


def terapkan(dasar, kolom_dasar: list[str], langkah: list[dict], sumber=None, t=None) -> Alur:
    """Susun SELECT dari `dasar` (FROM-clause) dengan menerapkan langkah satu per satu.

    sumber(dataset_id, alias) -> (FROM-clause, kolom): dataset kanan untuk langkah gabung.
    t: dataset asal (SqlaTable), hanya dibutuhkan untuk langkah `sql` (dialek SQL saat menyusun CTE).
    """
    alur = Alur(select(*[dasar.c[k] for k in kolom_dasar]), list(kolom_dasar), {k: k for k in kolom_dasar})
    return lanjutkan(alur, langkah, sumber, t=t)


def lanjutkan(alur: Alur, langkah: list[dict], sumber=None, mulai: int = 1, t=None) -> Alur:
    """Terapkan `langkah` di atas `alur`; penomoran alias subquery (l<i>, g<i>) dimulai dari `mulai`."""
    for i, l in enumerate(langkah, mulai):
        try:
            alur = _satu_langkah(alur, l, i, sumber, t)
        except alat.InputSalah as exc:
            raise alat.InputSalah(f"Langkah {i} ({l.get('jenis')}): {exc}") from exc
    return alur


def _satu_langkah(alur: Alur, l: dict, i: int, sumber=None, t=None) -> Alur:
    jenis = l.get("jenis")
    if jenis == "sql":
        return _node_sql(alur, l, i, t)
    s = alur.query.subquery(f"l{i}")
    kolom, asal = alur.kolom, dict(alur.asal)

    def lanjut(query, kolom_baru, asal_baru):
        return Alur(query, kolom_baru, asal_baru, list(alur.gabung))

    if jenis == "pilih":
        pilih = [_cari(kolom, k) for k in l.get("kolom") or []]
        if not pilih:
            raise alat.InputSalah("Pilih minimal satu kolom.")
        return lanjut(select(*[s.c[k] for k in pilih]), pilih, {k: asal[k] for k in pilih})

    if jenis == "ganti_nama":
        dari, ke = _cari(kolom, l.get("dari")), _nama(l.get("ke"))
        if ke.lower() in {k.lower() for k in kolom if k != dari}:
            raise alat.InputSalah(f"Kolom '{ke}' sudah ada.")
        baru = [ke if k == dari else k for k in kolom]
        asal[ke] = asal.pop(dari)
        return lanjut(select(*[s.c[k].label(ke) if k == dari else s.c[k] for k in kolom]), baru, asal)

    if jenis in ("ubah_tipe", "bersihkan"):
        k = _cari(kolom, l.get("kolom"))
        if jenis == "ubah_tipe":
            if l.get("tipe") not in TIPE:
                raise alat.InputSalah(f"Tipe harus salah satu: {', '.join(TIPE)}.")
            ekspr = cast(s.c[k], TIPE[l["tipe"]])
        elif l.get("aksi") == "isi_kosong":
            ekspr = func.coalesce(s.c[k], literal(l.get("nilai", "")))
        elif l.get("aksi") in BERSIH:
            ekspr = BERSIH[l["aksi"]](s.c[k])
        else:
            raise alat.InputSalah(f"Aksi bersihkan harus: {', '.join([*BERSIH, 'isi_kosong'])}.")
        asal[k] = None                                       # nilai berubah -> bukan kolom asli lagi
        return lanjut(select(*[ekspr.label(k) if x == k else s.c[x] for x in kolom]), kolom, asal)

    if jenis == "filter":
        k, op = _cari(kolom, l.get("kolom")), str(l.get("op", "==")).upper()
        if op not in OP:
            raise alat.InputSalah(f"Operator '{op}' tidak dikenal.")
        nilai = l.get("nilai")
        if op in ("IN", "NOT IN") and not isinstance(nilai, list):
            nilai = [v.strip() for v in str(nilai).split(",") if v.strip()]
        return lanjut(select(*[s.c[x] for x in kolom]).where(OP[op](s.c[k], nilai)), kolom, asal)

    if jenis == "hitung":
        nama = _nama(l.get("nama"))
        if nama.lower() in {k.lower() for k in kolom}:
            raise alat.InputSalah(f"Kolom '{nama}' sudah ada.")
        rumus = periksa_rumus(str(l.get("rumus") or ""), kolom)
        dari_sub = select(*[s.c[x] for x in kolom], literal_column(rumus).label(nama)).select_from(s)
        asal[nama] = None
        return lanjut(dari_sub, kolom + [nama], asal)

    if jenis == "agregasi":
        kelompok = [_cari(kolom, k) for k in l.get("kelompok") or []]
        ukuran = []
        for u in l.get("ukuran") or []:
            k, agg = _cari(kolom, u.get("kolom")), str(u.get("agg", "SUM")).upper()
            if agg not in AGREGAT:
                raise alat.InputSalah(f"Agregasi '{agg}' tidak dikenal.")
            ukuran.append((AGREGAT[agg](s.c[k]).label(_nama(f"{agg}_{k}"[:30])), f"{agg}_{k}"[:30]))
        if not ukuran:
            raise alat.InputSalah("Agregasi butuh minimal satu ukuran.")
        q = select(*[s.c[k] for k in kelompok], *[u for u, _ in ukuran]).group_by(*[s.c[k] for k in kelompok])
        hasil = kelompok + [n for _, n in ukuran]
        return lanjut(q, hasil, {**{k: asal[k] for k in kelompok}, **{n: None for _, n in ukuran}})

    if jenis == "gabung":
        return _gabung(s, kolom, asal, l, i, sumber, alur.gabung)

    if jenis == "union":
        return _union(s, kolom, asal, l, i, alur.gabung)

    if jenis == "pivot":
        return _pivot(s, kolom, asal, l, alur.gabung)

    if jenis == "unpivot":
        return _unpivot(s, kolom, asal, l, i, alur.gabung)

    raise alat.InputSalah(f"Jenis langkah '{jenis}' tidak dikenal.")


def _gabung(s, kolom: list[str], asal: dict, l: dict, i: int, sumber, gabung_lama: list) -> Alur:
    """JOIN dengan dataset lain (kanan). Kolom kanan yang namanya bentrok diberi akhiran _2."""
    cabang = l.get("_cabang")                    # sisi kanan berupa alur (cabang graf), bukan dataset tunggal (PK 3.3)
    if cabang is None and sumber is None:
        raise alat.InputSalah("Gabung tidak tersedia di sini.")
    tipe = str(l.get("tipe") or "inner").lower()
    if tipe not in ("inner", "left"):
        raise alat.InputSalah("Tipe gabung harus 'inner' atau 'left'.")
    if cabang is not None:
        id_kanan, dari_kanan, kolom_kanan = 0, cabang.query.subquery(f"g{i}"), list(cabang.kolom)
    else:
        id_kanan = int(l.get("dataset_id") or 0)
        dari_kanan, kolom_kanan = sumber(id_kanan, f"g{i}")
    kunci = [(_cari(kolom, k.get("kiri")), _cari(kolom_kanan, k.get("kanan"))) for k in l.get("kunci") or []]
    if not kunci:
        raise alat.InputSalah("Tentukan minimal satu pasangan kolom kunci.")
    ambil = [_cari(kolom_kanan, k) for k in (l.get("kolom") or [])] or \
        [k for k in kolom_kanan if k not in {kn for _, kn in kunci}]
    asal_lama = dict(asal)
    terpakai = {k.lower() for k in kolom}
    pilihan, label = [], []
    for k in ambil:
        n = k if k.lower() not in terpakai else _nama(f"{k}_2"[:30])
        if n.lower() in terpakai:
            raise alat.InputSalah(f"Nama kolom '{n}' bentrok; ganti nama dulu.")
        terpakai.add(n.lower())
        pilihan.append(dari_kanan.c[k].label(n))
        label.append(n)
        asal[n] = cabang.asal.get(k) if cabang is not None else asal_kanan(id_kanan, k)
    syarat = and_(*[s.c[ki] == dari_kanan.c[ka] for ki, ka in kunci])
    q = select(*[s.c[k] for k in kolom], *pilihan).select_from(s.join(dari_kanan, syarat, isouter=tipe == "left"))
    if cabang is not None:
        entri = _entri_cabang(cabang, tipe, [(asal_lama.get(ki), ka) for ki, ka in kunci])
        return Alur(q, kolom + label, asal, [*gabung_lama, *entri])
    pasangan = {ka.lower(): asal.get(ki) for ki, ka in kunci if asal.get(ki)}
    return Alur(q, kolom + label, asal, [*gabung_lama, (id_kanan, tipe, pasangan)])


def _entri_cabang(cabang: Alur, tipe: str, pasang: list[tuple[str | None, str]]) -> list[tuple[int, str, dict]]:
    """Catatan hak akses semua dataset di dalam cabang kanan (gabung/union).

    pasang: [(asal kolom kiri, kolom kanan)]. Bila kolom kanan berasal dari dataset D (penanda '#D:kolom'), kolom itu
    nilainya SAMA dengan kolom kiri pasangannya, jadi aturan akses D boleh dipenuhi lewat kolom kiri (seperti gabung biasa).
    Sisi kanan left join -> semua dataset cabang dianggap bisa kosong ('left'); union memakai tipe 'union'."""
    entri = [[i, t, dict(p)] for i, t, p in cabang.gabung]
    terjemah: dict[str, str] = {}                # '#D:kolom' (kolom kanan) -> kolom kiri pasangannya
    for kiri, ka in pasang:
        m = cabang.asal.get(ka)
        if not kiri or not m or not m.startswith("#"):
            continue
        id_str, _, kol = m[1:].partition(":")
        terjemah[m.lower()] = kiri
        for e in entri:
            if e[0] == int(id_str):
                e[2][kol.lower()] = kiri
    # gabung bersarang di cabang: dataset yang berpasangan dengan kolom '#D:kolom' (nilainya sama dengan kolom kiri) ikut
    # berpasangan dengan kolom kiri itu, jadi aturan aksesnya terpenuhi lewat kunci yang sama (bukan ditolak)
    for e in entri:
        e[2] = {k: terjemah.get(str(v).lower(), v) for k, v in e[2].items()}
    return [(i, "left" if "left" in (tipe, t) else ("union" if tipe == "union" else t), p) for i, t, p in entri]


def periksa_sql(sql_teks: str, alias_sah: set[str]) -> list[str]:
    """Validasi statis node sql (dipanggil alur.py saat `periksa()` DAN lagi saat kompilasi -- pertahanan berlapis).

    Tolak: lebih dari satu pernyataan, komentar SQL, apa pun selain SELECT (DDL/DML apa pun lewat `DILARANG_SQL`),
    dan rujukan tabel di luar `alias_sah` (= node_masuk; skema/katalog lain juga ditolak). Kolom hasil wajib
    disebut eksplisit (tanpa `SELECT *`) dan diberi nama (lewat alias atau nama kolom asalnya); nama dobel ditolak.
    Kembalikan daftar nama kolom hasil, sesuai urutan SELECT."""
    sql_teks = str(sql_teks or "").strip()
    if not sql_teks:
        raise alat.InputSalah("Query SQL tidak boleh kosong.")
    if "--" in sql_teks or "/*" in sql_teks:
        raise alat.InputSalah("Query tidak boleh berisi komentar SQL.")
    try:
        pernyataan = [p for p in sqlglot.parse(sql_teks) if p is not None]
    except sqlglot.errors.ParseError as exc:
        raise alat.InputSalah(f"Query tidak bisa dibaca: {exc}".split("\n")[0]) from exc
    if len(pernyataan) != 1:
        raise alat.InputSalah("Query harus tepat satu pernyataan SELECT (tanpa ';' tambahan).")
    pohon = pernyataan[0]
    if not isinstance(pohon, exp.Select) or any(isinstance(n, DILARANG_SQL) for n in pohon.walk()):
        raise alat.InputSalah("Query hanya boleh berupa SELECT; perintah lain (DDL/DML) tidak diizinkan.")
    sah = {a.lower() for a in alias_sah}
    for tb in pohon.find_all(exp.Table):
        if tb.catalog or tb.db:
            raise alat.InputSalah(f"Tabel '{tb.name}' tidak boleh pakai skema/katalog lain.")
        if tb.name.lower() not in sah:
            raise alat.InputSalah(f"Tabel '{tb.name}' tidak ada di daftar node sumber yang diizinkan (node_masuk).")
    kolom, terpakai = [], set()
    for e in pohon.expressions:
        if e.find(exp.Star):
            raise alat.InputSalah("Kolom hasil harus disebutkan satu per satu dengan nama eksplisit (tanpa SELECT *).")
        nama = _nama(str(e.alias_or_name or ""))
        if nama.lower() in terpakai:
            raise alat.InputSalah(f"Kolom hasil '{nama}' dobel; beri nama berbeda.")
        terpakai.add(nama.lower())
        kolom.append(nama)
    if not kolom:
        raise alat.InputSalah("Query butuh minimal satu kolom hasil.")
    return kolom


def _passthrough_sql(sql_teks: str, kolom_hasil: list[str]) -> dict[str, str]:
    """Kolom hasil node sql yang APA ADANYA (kolom polos, tanpa fungsi/cast) -> nama kolom aslinya.

    Hanya dipakai bila node sql memakai SATU sumber (tanpa ambiguitas tabel); dipakai untuk warisan hak akses
    (kolom hak akses yang tetap ada & tidak diubah bentuknya tetap mewarisi aturan dataset asal)."""
    try:
        pohon = sqlglot.parse_one(sql_teks)
    except sqlglot.errors.ParseError:
        return {}
    hasil = {}
    for e, nama in zip(pohon.expressions, kolom_hasil):
        inti = e.this if isinstance(e, exp.Alias) else e
        if isinstance(inti, exp.Column):
            hasil[nama] = inti.name
    return hasil


def _node_sql(alur: Alur, l: dict, i: int, t) -> Alur:
    """Langkah node sql: CTE `utama_alias` = `alur` saat ini (selalu dasar sumber utama -- node sql tidak boleh
    didahului langkah lain, lihat alur.py), + satu CTE per cabang (`_cabangs`, sudah dikompilasi RLS-nya lewat
    `_alur_node`), lalu `sql_teks` pengguna dijalankan di atasnya. Hanya kolom hasil diberi nama eksplisit yang
    keluar; warisan hak akses dataset tambahan (cabang) memakai mekanisme `alur.gabung` yang sudah ada (pasangan
    kosong = kolom hak akses dataset itu dianggap hilang kalau tidak dipertahankan APA ADANYA di hasil)."""
    if t is None:
        raise alat.InputSalah("Node sql butuh dataset asal.")
    utama_alias = l["utama_alias"]
    cabangs: dict[str, Alur] = l.get("_cabangs") or {}
    alias_sah = {utama_alias, *cabangs}
    sql_teks = str(l.get("sql_teks") or "")
    kolom_hasil = periksa_sql(sql_teks, alias_sah)          # pertahanan berlapis: sudah diperiksa di alur.periksa()
    cte = [f"{utama_alias} AS ({_sql(t, alur.query)})"]
    for mid, cab in cabangs.items():
        cte.append(f"{mid} AS ({_sql(t, cab.query)})")
    gabungan = f"WITH {', '.join(cte)} {sql_teks}".replace(":", r"\:")
    sub = text(gabungan).columns(*[column(k) for k in kolom_hasil]).subquery(f"q{i}")
    asal: dict[str, str | None] = dict.fromkeys(kolom_hasil)
    if len(alias_sah) == 1:
        asal.update(_passthrough_sql(sql_teks, kolom_hasil))
    gabung_baru = list(alur.gabung)
    for cab in cabangs.values():
        gabung_baru.extend(cab.gabung)
    return Alur(select(*[sub.c[k] for k in kolom_hasil]), kolom_hasil, asal, gabung_baru)


def _bagi_tipe(tipe: Any, kolom: list[str]) -> dict[str, str]:
    """{kolom: teks|angka|tanggal} untuk menyamakan tipe kolom (union/unpivot)."""
    hasil = {}
    for k, v in (tipe or {}).items():
        if v not in TIPE:
            raise alat.InputSalah(f"Tipe harus salah satu: {', '.join(TIPE)}.")
        hasil[_cari(kolom, k)] = v
    return hasil


def _union(s, kolom: list[str], asal: dict, l: dict, i: int, gabung_lama: list) -> Alur:
    """Susun baris sisi kiri + sisi kanan; kolom dicocokkan NAMA (huruf besar/kecil diabaikan), tipe disamakan lewat `tipe`."""
    cabang = l.get("_cabang")
    if not isinstance(cabang, Alur):
        raise alat.InputSalah("Union butuh sisi kanan.")
    bersama = [k for k in kolom if k.lower() in {c.lower() for c in cabang.kolom}]
    if not bersama:
        raise alat.InputSalah("Kedua sisi union tidak punya kolom bernama sama.")
    tipe = _bagi_tipe(l.get("tipe"), bersama)
    kanan = cabang.query.subquery(f"u{i}")

    def ekspr(sub, nama_sub: str, k: str):
        e = sub.c[nama_sub]
        return cast(e, TIPE[tipe[k]]).label(k) if k in tipe else e.label(k)

    kiri_q = select(*[ekspr(s, k, k) for k in bersama])
    kanan_q = select(*[ekspr(kanan, _cari(cabang.kolom, k), k) for k in bersama])
    u = (union if l.get("semua") is False else union_all)(kiri_q, kanan_q).subquery(f"v{i}")
    entri = _entri_cabang(cabang, "union", [(asal.get(k), _cari(cabang.kolom, k)) for k in bersama])
    baru_asal = {k: (None if k in tipe else asal[k]) for k in bersama}
    return Alur(select(*[u.c[k] for k in bersama]), bersama, baru_asal, [*gabung_lama, *entri])


def _nama_nilai(v: Any) -> str:
    n = re.sub(r"\W", "_", str(v).strip())[:30]
    return n if re.match(r"^[A-Za-z_]", n) else f"k_{n}"[:30]


def _pivot(s, kolom: list[str], asal: dict, l: dict, gabung_lama: list) -> Alur:
    """Pivot: tiap nilai di `nilai` (daftar eksplisit, maks. 30) pada kolom `kolom` menjadi kolom baru berisi agregat `ukuran`."""
    kel = [_cari(kolom, k) for k in l.get("kelompok") or []]
    pk = _cari(kolom, l.get("kolom"))
    nilai = l.get("nilai")
    if not isinstance(nilai, list) or not 1 <= len(nilai) <= 30:
        raise alat.InputSalah("Pivot butuh daftar nilai (1-30) yang menjadi kolom baru.")
    uk = l.get("ukuran") or {}
    agg, ku = str(uk.get("agg", "SUM")).upper(), _cari(kolom, uk.get("kolom"))
    if agg not in AGREGAT:
        raise alat.InputSalah(f"Agregasi '{agg}' tidak dikenal.")
    nama, terpakai = [], {k.lower() for k in kel}
    for v in nilai:
        n = _nama(_nama_nilai(v))
        if n.lower() in terpakai:
            raise alat.InputSalah(f"Nama kolom hasil pivot '{n}' bentrok.")
        terpakai.add(n.lower())
        nama.append(n)
    ekspresi = [AGREGAT[agg](case((s.c[pk] == v, s.c[ku]))).label(n) for v, n in zip(nilai, nama)]
    q = select(*[s.c[k] for k in kel], *ekspresi).group_by(*[s.c[k] for k in kel])
    return Alur(q, kel + nama, {**{k: asal[k] for k in kel}, **{n: None for n in nama}}, list(gabung_lama))


def _unpivot(s, kolom: list[str], asal: dict, l: dict, i: int, gabung_lama: list) -> Alur:
    """Unpivot: kolom `kolom` menjadi baris (kolom `nama_kolom` = nama asal, `nama_nilai` = isinya, disamakan ke `tipe`)."""
    tetap = [_cari(kolom, k) for k in l.get("tetap") or []]
    lebur = [_cari(kolom, k) for k in l.get("kolom") or []]
    if not lebur:
        raise alat.InputSalah("Unpivot butuh minimal satu kolom yang dijadikan baris.")
    if set(tetap) & set(lebur):
        raise alat.InputSalah("Kolom tetap dan kolom yang dilebur tidak boleh sama.")
    n_kolom, n_nilai = _nama(l.get("nama_kolom") or "atribut"), _nama(l.get("nama_nilai") or "nilai")
    if n_kolom.lower() == n_nilai.lower() or {n_kolom.lower(), n_nilai.lower()} & {k.lower() for k in tetap}:
        raise alat.InputSalah("Nama kolom hasil unpivot bentrok.")
    tipe = l.get("tipe") or "teks"
    if tipe not in TIPE:
        raise alat.InputSalah(f"Tipe harus salah satu: {', '.join(TIPE)}.")
    bagian = [select(*[s.c[k] for k in tetap], literal(c).label(n_kolom), cast(s.c[c], TIPE[tipe]).label(n_nilai))
              for c in lebur]
    u = union_all(*bagian).subquery(f"v{i}")
    hasil = tetap + [n_kolom, n_nilai]
    return Alur(select(*[u.c[k] for k in hasil]), hasil,
                {**{k: asal[k] for k in tetap}, n_kolom: None, n_nilai: None}, list(gabung_lama))


# --- SQL dataset asal ----------------------------------------------------------------------
def _kolom_dataset(t) -> list[str]:
    return [c.column_name for c in t.columns if c.is_active is not False and not c.expression]


def _dasar_rls(t, kolom: list[str], alias: str = "dasar"):
    """SQL dataset + filter hak akses USER SAAT INI (untuk pratinjau)."""
    q = t.get_sqla_query(columns=kolom, is_timeseries=False, metrics=[], filter=[], extras={},
                         row_limit=None, groupby=None)
    sql = t.database.compile_sqla_query(q.sqla_query, catalog=t.catalog, schema=t.schema)
    return text(sql.replace(":", r"\:")).columns(*[column(k) for k in kolom]).subquery(alias)


def _dasar_mentah(t, kolom: list[str], alias: str = "dasar"):
    """Sumber dataset TANPA filter user (untuk disimpan; hak akses dipasang sebagai RLS)."""
    if t.sql:
        return text(t.sql.replace(":", r"\:")).columns(*[column(k) for k in kolom]).subquery(alias)
    from sqlalchemy import table
    return table(t.table_name, *[column(k) for k in kolom], schema=t.schema or None).alias(alias)


def _pembuat_sumber(t, pakai_rls: bool):
    """Fungsi penyedia dataset kanan untuk langkah gabung (cek akses & database sama)."""
    def sumber(dataset_id: int, alias: str):
        kanan = alat._dataset(dataset_id)
        if kanan.database_id != t.database_id:
            raise alat.InputSalah(f"Dataset '{kanan.table_name}' ada di database lain; gabung hanya "
                                  "bisa antar-dataset di database yang sama.")
        kolom = _kolom_dataset(kanan)
        return (_dasar_rls if pakai_rls else _dasar_mentah)(kanan, kolom, alias), kolom
    return sumber


def _sql(t, query) -> str:
    return str(query.compile(dialect=t.database.get_dialect(), compile_kwargs={"literal_binds": True}))


def _susun(t, langkah: list[dict], pakai_rls: bool) -> Alur:
    kolom = _kolom_dataset(t)
    dasar = (_dasar_rls if pakai_rls else _dasar_mentah)(t, kolom)
    return terapkan(dasar, kolom, langkah, _pembuat_sumber(t, pakai_rls), t=t)


def pratinjau(dataset_id: int, langkah: list[dict]) -> dict:
    """Jalankan alur atas data yang boleh dilihat user; kembalikan contoh baris + SQL."""
    t = alat._dataset(dataset_id)
    return pratinjau_alur(t, _susun(t, langkah, pakai_rls=True), lambda: _susun(t, langkah, pakai_rls=False))


def pratinjau_alur(t, alur: Alur, alur_mentah) -> dict:
    """Jalankan `alur` (sudah lewat RLS user) dan kembalikan contoh baris; `alur_mentah()` -> Alur tanpa RLS untuk SQL yang ditampilkan."""
    df = t.database.get_df(_sql(t, alur.query.limit(BARIS_PRATINJAU)), catalog=t.catalog, schema=t.schema)
    df = df.astype(object).where(df.notna(), None)
    baris = [{k: alat._iso(v) for k, v in b.items()} for b in df.to_dict(orient="records")]   # tanggal: 2025-07-01
    return {"kolom": alur.kolom, "baris": baris,
            "asal": alur.asal, "sql": _sql(t, alur_mentah().query)}


# --- Simpan sebagai dataset baru ------------------------------------------------------------
def _aturan_akses(t) -> dict[str, str] | None:
    """Pemetaan {{ sps_akses(...) }} sebuah dataset (atribut -> kolom). None = tanpa RLS."""
    from superset import db
    from superset.connectors.sqla.models import RowLevelSecurityFilter

    aturan = [r for r in db.session.query(RowLevelSecurityFilter).all() if t in r.tables and "sps_akses" in (r.clause or "")]
    if not aturan:
        return None
    peta: dict[str, str] = {}
    for r in aturan:
        peta.update(dict(POLA_AKSES.findall(r.clause)))
    return peta


def _petakan(t, peta: dict[str, str], asal: dict, penanda, pasangan: dict | None = None) -> dict[str, str]:
    """Kolom hak akses dataset t -> nama kolom di hasil. Galat bila dibuang/diubah.

    pasangan: untuk dataset kanan, kolom kunci gabung -> asal kolom kiri pasangannya. Bila kolom
    hak akses kanan adalah kunci gabung, nilainya SAMA dengan kolom kiri, jadi kolom kiri dipakai.
    """
    balik = {a.lower(): k for k, a in asal.items() if a}
    hasil = {}
    for atribut, kolom_asal in peta.items():
        kunci = penanda(kolom_asal).lower()
        kiri = (pasangan or {}).get(kolom_asal.lower())
        if kunci not in balik and kiri and kiri.lower() in balik:
            kunci = kiri.lower()
        if kunci not in balik:
            raise alat.InputSalah(
                f"Kolom hak akses '{kolom_asal}' ({atribut}) dari '{t.table_name}' harus tetap ada & "
                "tidak diubah, karena dipakai untuk membatasi data per pegawai.")
        hasil[atribut] = balik[kunci]
    return hasil


def klausa_akses(t, alur: Alur) -> str | None:
    """Klausa RLS dataset baru: hak akses dataset asal AND tiap dataset yang digabung."""
    from superset import db
    from superset.connectors.sqla.models import SqlaTable

    from sps_dashboard_builder import rls_clause

    bagian = []
    peta = _aturan_akses(t)
    if peta is not None:
        bagian.append(rls_clause(_petakan(t, peta, alur.asal, lambda k: k)))
    for id_kanan, tipe, pasangan in alur.gabung:
        kanan = db.session.query(SqlaTable).get(id_kanan)
        peta = _aturan_akses(kanan)
        if peta is None:
            continue
        akses = _petakan(kanan, peta, alur.asal, lambda k, i=id_kanan: asal_kanan(i, k), pasangan)
        klausa = rls_clause(akses)
        lewat_kiri = all(not alur.asal.get(k, "").startswith("#") for k in akses.values())
        if lewat_kiri and klausa in bagian:      # sama persis dengan hak akses sisi kiri: tidak perlu diulang
            continue
        if tipe == "left" and not lewat_kiri:    # baris kiri tanpa pasangan: kolom kanan kosong, aman
            klausa = f"({klausa} OR {next(iter(akses.values()))} IS NULL)"
        bagian.append(klausa)
    return " AND ".join(bagian) if bagian else None


def _aturan_lain(t) -> list:
    """Aturan RLS biasa (bukan {{ sps_akses(...) }}) yang berlaku pada dataset t."""
    from superset import db
    from superset.connectors.sqla.models import RowLevelSecurityFilter
    return [r for r in db.session.query(RowLevelSecurityFilter).all() if t in r.tables and "sps_akses" not in (r.clause or "")]


def aturan_salinan(t, alur: Alur) -> list[tuple[Any, str]]:
    """(aturan asal, klausa untuk dataset baru) untuk setiap aturan RLS biasa di dataset asal & yang digabung.

    Kolom di klausa diganti ke nama kolom hasil. Untuk sisi kanan LEFT JOIN, baris tanpa pasangan (kolom kanan kosong)
    tetap boleh: (klausa) OR kolom IS NULL. Klausa yang tidak terbaca (mis. template Jinja) -> ditolak."""
    from superset import db
    from superset.connectors.sqla.models import SqlaTable

    sumber = [(t, lambda k: k, None, "inner")] + [
        (db.session.query(SqlaTable).get(i), lambda k, i=i: asal_kanan(i, k), pasangan, tipe) for i, tipe, pasangan in alur.gabung]
    hasil, lihat = [], set()
    for ds, penanda, pasangan, tipe in sumber:
        for r in _aturan_lain(ds):
            try:
                pohon = sqlglot.parse_one(r.clause)
            except sqlglot.errors.ParseError:
                raise alat.InputSalah(f"Aturan hak akses '{r.name}' pada '{ds.table_name}' tidak bisa disalin otomatis; "
                                      "minta Admin menyiapkan dataset ini.") from None
            kolom = sorted({c.name for c in pohon.find_all(exp.Column)})
            peta = _petakan(ds, {k: k for k in kolom}, alur.asal, penanda, pasangan)
            for c in list(pohon.find_all(exp.Column)):          # daftar dulu: pohon diubah saat diganti
                c.replace(exp.column(peta[c.name]))
            klausa = pohon.sql(dialect=DIALEK_SQLGLOT.get(t.database.backend, t.database.backend)
                               if DIALEK_SQLGLOT.get(t.database.backend, t.database.backend) in sqlglot.dialects.DIALECTS else None)
            lewat_kiri = all(not alur.asal.get(k, "").startswith("#") for k in peta.values())
            if tipe == "left" and not lewat_kiri:
                klausa = f"({klausa}) OR {next(iter(peta.values()))} IS NULL"
            if (r.id, klausa) not in lihat:
                lihat.add((r.id, klausa))
                hasil.append((r, klausa))
    return hasil


def _pasang_salinan(baru, salinan: list[tuple[Any, str]]) -> None:
    from superset import db
    from superset.connectors.sqla.models import RowLevelSecurityFilter
    for r, klausa in salinan:
        db.session.add(RowLevelSecurityFilter(
            name=f"{r.name} › {baru.table_name}"[:255], filter_type=r.filter_type, group_key=r.group_key,
            description=f"Disalin dari aturan '{r.name}' oleh Studio (persiapan data).",
            roles=list(r.roles), tables=[baru], clause=klausa))


def simpan(dataset_id: int, langkah: list[dict], nama: str) -> dict:
    t = alat._dataset(dataset_id)
    return simpan_alur(t, nama, lambda: _susun(t, langkah, pakai_rls=False))


def simpan_alur(t, nama: str, susun_mentah, graf: dict | None = None) -> dict:
    """Simpan alur sebagai dataset virtual baru + warisan RLS. `susun_mentah()` -> Alur tanpa RLS; `graf` (opsional) dicatat di extra dataset."""
    import json

    from flask import g
    from superset import db, security_manager
    from superset.connectors.sqla.models import SqlaTable

    if not security_manager.can_access("can_write", "Dataset"):
        raise alat.IzinDitolak("Anda belum punya izin membuat dataset (kemampuan 'Kelola dataset').")
    nama = _nama(nama).lower()
    if db.session.query(SqlaTable).filter_by(table_name=nama, database_id=t.database_id).first():
        raise alat.InputSalah(f"Dataset '{nama}' sudah ada; pakai nama lain.")

    alur = susun_mentah()
    klausa = klausa_akses(t, alur)              # galat bila kolom hak akses hilang -> tidak tersimpan
    salinan = aturan_salinan(t, alur)           # aturan RLS biasa per role (galat bila kolomnya hilang)

    baru = SqlaTable(table_name=nama, database=t.database, schema=t.schema, sql=_sql(t, alur.query),
                     description=f"Dibuat di Studio (persiapan data) dari '{t.table_name}'.",
                     owners=[g.user] if getattr(g, "user", None) else [],
                     extra=json.dumps({"aldx_alur": graf}) if graf else None)
    db.session.add(baru)
    db.session.flush()
    baru.fetch_metadata()
    if klausa:
        _pasang_rls(baru, klausa)
    _pasang_salinan(baru, salinan)
    asal_semua = [t] + [db.session.query(SqlaTable).get(i) for i, _, _ in alur.gabung]
    _salin_akses(asal_semua, baru)
    db.session.commit()
    return {"id": baru.id, "nama": baru.table_name, "kolom": len(baru.columns),
            "hak_akses": "; ".join(filter(None, [klausa, *(f"{r.name}: {k}" for r, k in salinan)])) or "tanpa aturan (sama seperti asal)",
            "url": f"/explore/?datasource_type=table&datasource_id={baru.id}"}


def _pasang_rls(table, clause: str) -> None:
    from superset import db
    from superset.connectors.sqla.models import RowLevelSecurityFilter
    from superset.utils.core import RowLevelSecurityFilterType

    db.session.add(RowLevelSecurityFilter(
        name=f"akses__{table.table_name}", filter_type=RowLevelSecurityFilterType.BASE,
        description="Diwariskan dari dataset asal oleh Studio (persiapan data).",
        roles=[], tables=[table], clause=clause))


def _salin_akses(asal: list, baru) -> None:
    """Role yang boleh memakai SEMUA dataset asal boleh memakai dataset baru (baris tetap dibatasi RLS)."""
    from superset import security_manager as sm

    pv_asal = [sm.find_permission_view_menu("datasource_access", t.get_perm()) for t in asal]
    pv_baru = sm.add_permission_view_menu("datasource_access", baru.get_perm())
    for role in sm.get_all_roles():
        if all(pv in role.permissions for pv in pv_asal) and pv_baru not in role.permissions:
            sm.add_permission_role(role, pv_baru)
