"""Pustaka visual kustom: templat chart ECharts berbentuk JSON yang bisa dibagikan antarpengguna (berkas .json).

Templat adalah data, bukan kode: hanya JSON, tanpa fungsi. Tanda "$..." di dalamnya diganti data chart oleh peramban:
  $kategori, $nilai1, $nilai2, $nilai3 (larik), $objek, $objek2, $objek3 ({name, value}), $pasangan ([kategori, nilai1]),
  $indikator ({name, max}), $total1 (jumlah), $pertama1 (baris pertama), $maks1 (terbesar), $nama1, $nama2, $nama3, $judul.
Teks apa pun dengan "<", tautan, atau 'javascript:' ditolak agar tooltip/label tidak bisa memuat HTML berbahaya.
Disimpan sebagai tabel di Superset saat chart disimpan (Superset tidak punya jenis ini).

    simpan(nama, deskripsi, templat, pemilik) -> dict;  daftar();  ambil(id);  hapus(id, pengguna, admin)
    periksa(templat) -> templat bersih (dict) atau InputSalah
"""
from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, Text, delete, insert, select

_meta = MetaData()
VISUAL = Table("sps_visual", _meta, Column("id", Integer, primary_key=True, autoincrement=True), Column("nama", String(80)),
               Column("deskripsi", String(300)), Column("templat", Text), Column("pemilik", String(128)), Column("dibuat", DateTime))
MAKS_BYTE = 20_000
MAKS_SIMPUL = 600
MAKS_DALAM = 12
MAKS_VISUAL = 60
DILARANG = ("<", "javascript:", "image://", "http:", "https:", "data:", "//")
TANDA = {"$kategori", "$nilai1", "$nilai2", "$nilai3", "$objek", "$objek2", "$objek3", "$pasangan", "$indikator",
         "$total1", "$pertama1", "$maks1", "$nama1", "$nama2", "$nama3", "$judul"}

BAWAAN = [
    ("Mawar (pie bertingkat)", "Porsi tiap kategori sebagai kelopak mawar.", {
        "title": {"text": "$judul"}, "tooltip": {"trigger": "item"},
        "series": [{"type": "pie", "roseType": "area", "radius": ["15%", "75%"], "data": "$objek", "label": {"formatter": "{b}"}}]}),
    ("Radar", "Perbandingan kategori pada satu sumbu radar.", {
        "title": {"text": "$judul"}, "tooltip": {}, "radar": {"indicator": "$indikator"},
        "series": [{"type": "radar", "name": "$nama1", "data": [{"value": "$nilai1", "name": "$nama1"}], "areaStyle": {"opacity": 0.25}}]}),
    ("Corong", "Tahapan yang menyusut, mis. dari permohonan ke persetujuan.", {
        "title": {"text": "$judul"}, "tooltip": {"trigger": "item"},
        "series": [{"type": "funnel", "sort": "descending", "gap": 2, "data": "$objek", "label": {"position": "inside"}}]}),
    ("Garis tangga", "Nilai yang berubah pada saat tertentu (bukan landai).", {
        "title": {"text": "$judul"}, "tooltip": {"trigger": "axis"}, "xAxis": {"type": "category", "data": "$kategori"},
        "yAxis": {"type": "value"}, "series": [{"type": "line", "step": "middle", "name": "$nama1", "data": "$nilai1", "areaStyle": {"opacity": 0.15}}]}),
    ("Gelembung tiga ukuran", "Sumbu x = ukuran 1, y = ukuran 2, besar gelembung = ukuran 3.", {
        "title": {"text": "$judul"}, "tooltip": {"trigger": "item"}, "xAxis": {"type": "value", "name": "$nama1"},
        "yAxis": {"type": "value", "name": "$nama2"},
        "series": [{"type": "scatter", "symbolSize": 22, "data": "$pasangan", "label": {"show": False}}]}),
    ("Pengukur capaian", "Nilai baris pertama terhadap nilai terbesar.", {
        "title": {"text": "$judul"}, "series": [{"type": "gauge", "max": "$maks1", "splitNumber": 4, "axisLabel": {"show": False},
                                                  "detail": {"formatter": "{value}", "fontSize": 16},
                                                  "data": [{"value": "$pertama1", "name": "$nama1"}]}]}),
]


def _salah(pesan: str):
    from sps_ai import alat
    raise alat.InputSalah(pesan)


def _mesin():
    from superset import db
    _meta.create_all(bind=db.engine, checkfirst=True)
    return db.engine


def periksa(templat) -> dict:
    if isinstance(templat, str):
        if len(templat.encode("utf-8")) > MAKS_BYTE:
            _salah(f"Templat terlalu besar (maksimal {MAKS_BYTE // 1000} KB).")
        try:
            templat = json.loads(templat)
        except ValueError:
            _salah("Templat bukan JSON yang sah.")
    if not isinstance(templat, dict) or not templat:
        _salah("Templat harus berupa objek JSON opsi ECharts.")
    jumlah = [0]

    def telusur(x, dalam=0):
        jumlah[0] += 1
        if jumlah[0] > MAKS_SIMPUL or dalam > MAKS_DALAM:
            _salah("Templat terlalu rumit.")
        if isinstance(x, dict):
            for k, v in x.items():
                if str(k).lower() in ("formatter", "renderitem", "symbol") and not isinstance(v, str):
                    _salah(f"Nilai '{k}' harus berupa teks biasa.")
                telusur(v, dalam + 1)
        elif isinstance(x, list):
            for v in x:
                telusur(v, dalam + 1)
        elif isinstance(x, str):
            kecil = x.lower()
            if any(b in kecil for b in DILARANG):
                _salah("Teks di templat tidak boleh memuat '<', tautan, atau 'javascript:'.")
            if len(x) > 300:
                _salah("Teks di templat terlalu panjang.")
        elif not (x is None or isinstance(x, (bool, int, float))):
            _salah("Templat hanya boleh berisi JSON biasa.")

    telusur(templat)
    if "series" not in templat:
        _salah("Templat butuh daftar 'series'.")
    return templat


def _baris(r) -> dict:
    return {"id": r.id, "nama": r.nama, "deskripsi": r.deskripsi or "", "pemilik": r.pemilik, "dibuat": r.dibuat.strftime("%Y-%m-%d") if r.dibuat else ""}


def _benih(mesin) -> None:
    from sqlalchemy import update
    with mesin.begin() as c:
        ada = {r.nama: r for r in c.execute(select(VISUAL).where(VISUAL.c.pemilik == "bawaan"))}
        for nama, ket, tpl in BAWAAN:
            isi = json.dumps(tpl, ensure_ascii=False)
            if nama not in ada:
                c.execute(insert(VISUAL).values(nama=nama, deskripsi=ket, templat=isi, pemilik="bawaan", dibuat=datetime.now()))
            elif ada[nama].templat != isi:                       # perbarui bawaan lama bila templat di kode berubah
                c.execute(update(VISUAL).where(VISUAL.c.id == ada[nama].id).values(templat=isi, deskripsi=ket))


def daftar() -> list[dict]:
    m = _mesin()
    _benih(m)
    with m.connect() as c:
        return [_baris(r) for r in c.execute(select(VISUAL).order_by(VISUAL.c.pemilik != "bawaan", VISUAL.c.id))]


def ambil(visual_id: int) -> dict:
    m = _mesin()
    _benih(m)
    with m.connect() as c:
        r = c.execute(select(VISUAL).where(VISUAL.c.id == int(visual_id))).first()
    if not r:
        _salah("Visual kustom tidak ditemukan.")
    return {**_baris(r), "templat": json.loads(r.templat)}


def simpan(nama: str, deskripsi: str, templat, pemilik: str) -> dict:
    nama = (nama or "").strip()[:80]
    if not nama:
        _salah("Beri nama visual.")
    bersih = periksa(templat)
    m = _mesin()
    _benih(m)
    with m.begin() as c:
        if len(c.execute(select(VISUAL.c.id)).all()) >= MAKS_VISUAL:
            _salah(f"Pustaka penuh ({MAKS_VISUAL} visual). Hapus yang tidak dipakai.")
        hasil = c.execute(insert(VISUAL).values(nama=nama, deskripsi=(deskripsi or "")[:300], templat=json.dumps(bersih, ensure_ascii=False),
                                                pemilik=pemilik, dibuat=datetime.now()))
        return {"id": hasil.inserted_primary_key[0], "nama": nama}


def hapus(visual_id: int, pengguna: str, admin: bool) -> None:
    m = _mesin()
    with m.begin() as c:
        r = c.execute(select(VISUAL.c.pemilik).where(VISUAL.c.id == int(visual_id))).first()
        if not r:
            _salah("Visual kustom tidak ditemukan.")
        if r.pemilik == "bawaan" and not admin:
            from sps_ai import alat
            raise alat.IzinDitolak("Visual bawaan hanya boleh dihapus Admin.")
        if r.pemilik not in ("bawaan", pengguna) and not admin:
            from sps_ai import alat
            raise alat.IzinDitolak("Hanya pemilik atau Admin yang boleh menghapus visual ini.")
        c.execute(delete(VISUAL).where(VISUAL.c.id == int(visual_id)))
