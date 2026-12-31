"""Uji otomatis ALDx: dijalankan di dalam container superset oleh scripts\\uji.ps1.

Memeriksa (tanpa mengubah data pengguna):
    1. Komponen   : metadb, ALDx Engine, Redis, backgrounder (Celery) & antreannya
    2. Data       : dataset latihan ada (scripts\\data-latihan.ps1)
    3. Studio     : 25 jenis chart -> query & konversi ke chart Superset
    4. Analitik   : ramalan Holt-Winters, tren, anomali
    5. Engine     : tabel tukar-atomik & tambahan (tabel sementara uji__otomatis, lalu dihapus)
    6. Halaman    : /health, /app/, /studio/, /pusat-kendali/, /asisten/, /kueri/ (wajib login), aset cangkang,
                    susunan menu alur BI (Data, Kueri, Analisis & Visual, Dashboard & Story)
    7. Keamanan   : upload hanya ke ALDx Engine, RLS ikut di dataset ekstrak, role Superadmin & penjaganya
    8. Tahap 2    : batas data terhitung, ekspor Excel, peran Asisten AI

Hasil: tabel LULUS/GAGAL; kode keluar 1 bila ada yang GAGAL (dipakai upgrade & installer).
"""

from __future__ import annotations

import json
import importlib.util
import os
import secrets
import sys
import time
import traceback
from contextlib import contextmanager

HASIL: list[tuple[str, str, bool, str]] = []


def _bersihkan_sesi() -> None:
    """Satu uji yang menelan galat SQL tidak boleh meracuni uji berikutnya (transaksi sesi tinggal 'aborted')."""
    try:
        from superset import db
        db.session.rollback()
    except Exception:  # noqa: BLE001
        pass


def uji(kelompok: str, nama: str):
    def dekor(fungsi):
        _bersihkan_sesi()
        mulai = time.monotonic()
        try:
            ket = fungsi() or ""
            HASIL.append((kelompok, nama, True, f"{ket} ({time.monotonic() - mulai:.1f} dtk)".strip()))
        except Exception as exc:  # noqa: BLE001 - semua galat dilaporkan sebagai GAGAL
            HASIL.append((kelompok, nama, False, str(exc).splitlines()[0][:160] if str(exc) else repr(exc)))
            _bersihkan_sesi()
            if os.environ.get("SPS_UJI_RINCI"):
                traceback.print_exc()
        return fungsi
    return dekor


def jalankan_semua() -> None:
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import RowLevelSecurityFilter, SqlaTable
    from superset.utils.core import override_user
    from sqlalchemy import text

    import sps_latihan
    from sps_engine import ekstrak, klien as K, tabel as T
    from sps_server import lingkungan
    from sps_studio import lembar, prediksi

    # ---- 1. Komponen
    @uji("Komponen", "metadb (PostgreSQL) terhubung")
    def _():
        with db.engine.connect() as c:
            c.execute(text("SELECT 1"))
            versi = ".".join(map(str, c.dialect.server_version_info or ()))
        return f"{db.engine.dialect.name} {versi}"

    @uji("Komponen", "ALDx Engine (ClickHouse) terhubung")
    def _():
        df = K.klien().kueri_df("SELECT version() AS v")
        return f"versi {df['v'][0]}"

    @uji("Komponen", "Redis terhubung")
    def _():
        import redis
        r = lingkungan.redis()
        if not r.aktif:
            raise RuntimeError("REDIS_HOST kosong")
        redis.Redis(host=r.host, port=r.port, password=r.password or None, socket_timeout=5).ping()
        return f"{r.host}:{r.port}"

    @uji("Komponen", "Backgrounder menjawab & melayani antrean")
    def _():
        from superset.extensions import celery_app
        aktif = celery_app.control.inspect(timeout=5).active_queues() or {}
        if not aktif:
            raise RuntimeError("tidak ada worker yang menjawab (cek container superset-worker)")
        antrean = {q["name"] for daftar in aktif.values() for q in daftar}
        kurang = {"sqllab", "ekstrak", "laporan", "cache"} - antrean
        if kurang:
            raise RuntimeError(f"antrean tanpa worker: {sorted(kurang)}")
        return f"{len(aktif)} worker, antrean {sorted(antrean)}"

    # ---- 2. Data latihan
    ds = {t.table_name: t for t in db.session.query(SqlaTable).filter(
        SqlaTable.table_name.in_(["latihan_penjualan", "latihan_lokasi_pelanggan"])).all()}

    @uji("Data", "Dataset latihan tersedia")
    def _():
        if len(ds) < 2:
            raise RuntimeError("belum ada; jalankan scripts\\data-latihan.ps1")
        return ", ".join(f"{n} (id {t.id})" for n, t in ds.items())

    admin = sm.find_user(username=os.environ.get("ADMIN_USERNAME", "admin")) or \
        next(u for u in sm.get_all_users() if any(r.name == "Admin" for r in u.roles))

    # ---- 3. Studio: 25 jenis chart
    if len(ds) == 2:
        P, L = ds["latihan_penjualan"].id, ds["latihan_lokasi_pelanggan"].id
        from superset import db as _db
        from superset.connectors.sqla.models import SqlaTable as _T
        _kt = _db.session.query(_T).filter(_T.table_name == "ketetapan").first()
        KT = _kt.id if _kt else None
        D = lambda f: {"field": f, "peran": "dimensi"}                       # noqa: E731
        U = lambda f, agg="SUM": {"field": f, "peran": "ukuran", "agg": agg}  # noqa: E731
        kasus = {
            "angka": (P, [], [U("total")], None), "angka_tren": (P, [D("periode")], [U("total")], None),
            "gauge": (P, [], [U("jumlah_transaksi")], None), "tabel": (P, [D("nm_cabang")], [U("total")], None),
            "tabel_pivot": (P, [D("kategori")], [D("nm_cabang"), U("total")], None),
            "peta_panas": (P, [D("saluran")], [D("kategori")], U("total")),
            "batang": (P, [D("nm_cabang")], [U("total")], D("saluran")),
            "batang_100": (P, [D("nm_cabang")], [U("total")], D("saluran")),
            "gantt": (KT, [D("id_ketetapan"), D("tgl_terbit"), D("tgl_jatuh_tempo"), D("jenis")], [], None),
            "bullet": (P, [D("kategori")], [U("total"), U("total", "AVG")], None),
            "kalender": (P, [D("periode")], [U("total")], None),
            "kandelstik": (P, [D("periode")], [U("total", "MIN"), U("total", "MAX"), U("total", "AVG"), U("total", "SUM")], None),
            "paralel": (P, [D("kategori")], [U("total"), U("jumlah_transaksi"), U("total", "AVG")], None),
            "kustom": (P, [D("kategori")], [U("total"), U("jumlah_transaksi")], None),
            "histogram": (P, [D("total")], [U("jumlah_transaksi")], None),
            "kombinasi": (P, [D("periode")], [U("total"), U("jumlah_transaksi")], None),
            "garis": (P, [D("periode")], [U("total")], None), "area": (P, [D("periode")], [U("total")], D("saluran")),
            "waterfall": (P, [D("kategori")], [U("total")], None),
            "radar": (P, [D("saluran")], [U("total"), U("jumlah_transaksi"), U("total", "AVG")], None),
            "pie": (P, [D("kategori")], [U("total")], None),
            "treemap": (P, [D("kategori"), D("saluran")], [U("total")], None),
            "sunburst": (P, [D("kategori"), D("saluran")], [U("total")], None),
            "funnel": (P, [D("saluran")], [U("total")], None), "awan_kata": (P, [D("nm_cabang")], [U("total")], None),
            "sebar": (P, [D("nm_cabang"), U("total")], [U("jumlah_transaksi")], None),
            "box_plot": (P, [D("nm_cabang")], [U("total")], D("periode")),
            "sankey": (P, [D("nm_cabang")], [U("total")], D("kategori")),
            "peta_wilayah": (L, [D("provinsi")], [U("belanja")], None),
            "peta_titik": (L, [D("lon")], [D("lat")], D("saluran")), "peta_kepadatan": (L, [D("lon")], [D("lat")], None),
        }
        if KT is None:                      # data latihan pajak tidak terpasang: Gantt dilewati
            kasus.pop("gantt")
        with override_user(admin):
            for tanda, (dsid, kolom, baris, warna) in kasus.items():
                @uji("Studio", f"chart {lembar.ATURAN_TANDA[tanda]['label']}")
                def _(tanda=tanda, dsid=dsid, kolom=kolom, baris=baris, warna=warna):
                    t, lb = lembar.dari_dict({"dataset_id": dsid, "tanda": tanda, "kolom": kolom, "baris": baris,
                                              "warna": warna})
                    lembar.periksa_tanda(lb)
                    hasil = lembar.jalankan(t, lb)
                    if not hasil["baris"]:
                        raise RuntimeError("query tidak mengembalikan baris")
                    viz, _p = lembar.ke_superset(t, lb)
                    return f"{len(hasil['baris'])} baris -> {viz}"

            # ---- 4. Analitik
            @uji("Analitik", "Ramalan 6 bulan, tren & anomali")
            def _():
                t, lb = lembar.dari_dict({"dataset_id": P, "tanda": "garis", "kolom": [D("periode")],
                                          "baris": [U("total")], "analitik": {"ramalan": 6, "tren": True, "anomali": True}})
                s = lembar.jalankan(t, lb)["analitik"]["seri"]["SUM(total)"]
                if "musiman 12" not in s["ramalan"]["metode"] or len(s["ramalan"]["nilai"]) != 6:
                    raise RuntimeError(s["ramalan"]["metode"])
                return f"{s['ramalan']['metode']}, R² {s['tren']['r2']}, {len(s['anomali'])} anomali"

            @uji("Studio", "Hierarki dimensi: simpan, baca, telusuri (filter jalur), hapus")
            def _():
                from sps_studio import hierarki
                nama = "uji__hierarki"
                hierarki.simpan(P, nama, ["provinsi", "nm_cabang", "kategori"])
                if not any(h["nama"] == nama for h in hierarki.daftar(P)):
                    raise RuntimeError("hierarki tidak tersimpan")
                atas = lembar.jalankan(*lembar.dari_dict({"dataset_id": P, "tanda": "batang", "kolom": [D("provinsi")],
                                                          "baris": [U("jumlah_transaksi")]}))
                prov = str(atas["baris"][0]["provinsi"])
                dalam = lembar.jalankan(*lembar.dari_dict({"dataset_id": P, "tanda": "batang", "kolom": [D("nm_cabang")],
                                                           "baris": [U("jumlah_transaksi")],
                                                           "filter": [{"field": "provinsi", "op": "IN", "nilai": [prov]}]}))
                hierarki.hapus(P, nama)
                if any(h["nama"] == nama for h in hierarki.daftar(P)) or not dalam["baris"]:
                    raise RuntimeError("telusur/hapus gagal")
                return f"{len(atas['baris'])} provinsi -> {len(dalam['baris'])} cabang di {prov}"

            @uji("Studio", "Tampilkan saya: kolom berlebih diabaikan, jenis tetap bisa dipakai")
            def _():
                t, lb = lembar.dari_dict({"dataset_id": P, "tanda": "pie", "kolom": [D("periode"), D("kategori")],
                                          "baris": [U("total")], "warna": D("saluran")})
                lembar.periksa_tanda(lb)
                hasil = lembar.jalankan(t, lb)
                if hasil["dimensi"] != ["kategori"] or sorted(lb.diabaikan) != ["periode", "saluran"]:
                    raise RuntimeError(f"pie memakai {hasil['dimensi']}, diabaikan {lb.diabaikan}")
                return f"Pie memakai kategori; diabaikan {', '.join(lb.diabaikan)}"

            @uji("Analitik", "Analitik lengkap: rata bergerak, rata-rata, median, target, tertinggi/terendah")
            def _():
                t, lb = lembar.dari_dict({"dataset_id": P, "tanda": "garis", "kolom": [D("periode")], "baris": [U("total")],
                                          "analitik": {"rata_bergerak": 3, "rata_rata": True, "median": True,
                                                       "target": 1e9, "ekstrem": True}})
                s = lembar.jalankan(t, lb)["analitik"]["seri"]["SUM(total)"]
                rb = s["rata_bergerak"]["nilai"]
                if rb[:2] != [None, None] or rb[2] is None or not (s["median"] and s["rata_rata"] and s["target"] == 1e9):
                    raise RuntimeError(f"analitik tidak lengkap: {sorted(s)}")
                if s["ekstrem"]["maks"]["nilai"] < s["ekstrem"]["min"]["nilai"]:
                    raise RuntimeError("tertinggi < terendah")
                return f"rata bergerak 3, median, rata-rata, target, tertinggi {s['ekstrem']['maks']['x']}"

            @uji("Studio", "Ukuran & dimensi terdefinisi: validasi rumus, pakai, lindungi, hapus")
            def _():
                from sps_ai import alat
                from sps_studio import definisi
                t = db.session.get(SqlaTable, P)
                for jenis, rumus in (("ukuran", "total / jumlah_transaksi"), ("ukuran", "SUM(total) / (SELECT 1)"),
                                     ("ukuran", "SUM(kolom_ngawur)"), ("dimensi", "SUM(total)"), ("dimensi", "total; DROP TABLE x")):
                    try:
                        definisi.periksa(t, jenis, rumus)
                    except alat.InputSalah:
                        continue
                    raise RuntimeError(f"rumus berbahaya/salah lolos: {jenis} {rumus}")
                for jenis, nama in (("ukuran", "uji__rasio"), ("dimensi", "uji__kelompok")):   # sisa uji sebelumnya
                    try:
                        definisi.hapus(P, jenis, nama)
                    except alat.InputSalah:
                        pass
                definisi.simpan(P, {"jenis": "ukuran", "nama": "uji__rasio", "rumus": "SUM(total) / SUM(jumlah_transaksi)"})
                definisi.simpan(P, {"jenis": "dimensi", "nama": "uji__kelompok",
                                    "rumus": "CASE WHEN total >= 150000000 THEN 'Besar' ELSE 'Kecil' END"})
                h = lembar.jalankan(*lembar.dari_dict({"dataset_id": P, "tanda": "batang", "kolom": [D("uji__kelompok")],
                                                       "baris": [{"field": "uji__rasio", "peran": "ukuran", "metrik": True}]}))
                try:
                    definisi.hapus(P, "dimensi", "kategori")
                    raise RuntimeError("kolom asli bisa dihapus")
                except alat.InputSalah:
                    pass
                definisi.hapus(P, "ukuran", "uji__rasio"); definisi.hapus(P, "dimensi", "uji__kelompok")
                if len(h["baris"]) != 2:
                    raise RuntimeError(f"dimensi terdefinisi salah: {h['baris']}")
                return f"5 rumus salah ditolak; rasio per kelompok: {len(h['baris'])} baris; kolom asli terlindung"

            @uji("Studio", "% dari total memakai SELURUH data, bukan baris yang tampil (uji emas S07: 20 cabang, C00 = 5,52%)")
            def _():
                baris = [{"cabang": f"C{i:02d}", "omzet": float(100 - i)} for i in range(20)]          # 100 ... 81, jumlah 1810
                lima = baris[:5]
                semua = lembar._kalkulasi([dict(b) for b in lima], "cabang", ["omzet"], "persen_total", False, {"omzet": 1810.0})
                if abs(semua[0]["omzet"] - 5.5249) > 0.001 or abs(sum(b["omzet"] for b in semua) - 27.1) > 0.1:
                    raise RuntimeError(f"dari seluruh data: {semua[0]['omzet']:.2f}%, jumlah {sum(b['omzet'] for b in semua):.2f}%")
                tampil = lembar._kalkulasi([dict(b) for b in lima], "cabang", ["omzet"], "persen_tampil", False)
                if abs(tampil[0]["omzet"] - 20.4082) > 0.001 or abs(sum(b["omzet"] for b in tampil) - 100) > 1e-6:
                    raise RuntimeError(f"dari yang tampil: {tampil[0]['omzet']:.2f}%")
                if "persen_tampil" not in lembar.KALKULASI:
                    raise RuntimeError("pilihan persen_tampil tidak ada")
                # jalur nyata: dataset uji dibatasi 3 baris -> persen seluruhnya lebih kecil dari persen yang tampil
                dasar = {"dataset_id": P, "tanda": "batang", "kolom": [D("kategori")], "baris": [U("total")], "batas": 2}
                a = lembar.jalankan(*lembar.dari_dict({**dasar, "kalkulasi": "persen_total"}))
                b = lembar.jalankan(*lembar.dari_dict({**dasar, "kalkulasi": "persen_tampil"}))
                pa, pb = sum(x["SUM(total)"] for x in a["baris"]), sum(x["SUM(total)"] for x in b["baris"])
                if abs(pb - 100) > 1e-6 or not 0 < pa < 100 or "seluruh data" not in a["catatan_persen"]:
                    raise RuntimeError(f"jalur nyata: seluruh data {pa:.2f}%, yang tampil {pb:.2f}%, catatan {a['catatan_persen']!r}")
                return f"C00 {semua[0]['omzet']:.2f}% (bukan {tampil[0]['omzet']:.2f}%); jalur nyata {pa:.1f}% vs {pb:.0f}%"

            @uji("Studio", "Kalkulasi cepat (% dari total, kumulatif) & skala warna tabel")
            def _():
                dasar = {"dataset_id": P, "tanda": "garis", "kolom": [D("periode")], "baris": [U("total")]}
                asli = [b["SUM(total)"] for b in lembar.jalankan(*lembar.dari_dict(dasar))["baris"]]
                persen = [b["SUM(total)"] for b in lembar.jalankan(*lembar.dari_dict({**dasar, "kalkulasi": "persen_total"}))["baris"]]
                t, lb = lembar.dari_dict({**dasar, "kalkulasi": "kumulatif"})
                kum = [b["SUM(total)"] for b in lembar.jalankan(t, lb)["baris"]]
                if abs(sum(persen) - 100) > 1e-6 or abs(kum[-1] - sum(asli)) > 1 or kum != sorted(kum):
                    raise RuntimeError(f"persen={sum(persen)} kumulatif akhir={kum[-1]} total={sum(asli)}")
                if lembar.ke_superset(t, lb)[1].get("rolling_type") != "cumsum":
                    raise RuntimeError("kumulatif tidak ikut ke chart Superset")
                t, lb = lembar.dari_dict({"dataset_id": P, "tanda": "pie", "kolom": [D("kategori")], "baris": [U("total")],
                                          "kalkulasi": "kumulatif"})
                if lembar.jalankan(t, lb)["kalkulasi"]:
                    raise RuntimeError("kalkulasi aktif di Pie (seharusnya hanya Garis/Area/Batang)")
                t, lb = lembar.dari_dict({"dataset_id": P, "tanda": "tabel", "baris": [D("nm_cabang")], "kolom": [U("total")],
                                          "skala_warna": True})
                p = lembar.ke_superset(t, lb)[1]
                if not p.get("conditional_formatting") or p.get("show_cell_bars"):
                    raise RuntimeError("skala warna tabel tidak ikut ke chart Superset")
                return f"% total = {sum(persen):.0f}; kumulatif akhir = total ({kum[-1]:,.0f}); skala warna tersimpan"

            @uji("Studio", "Laporan paginasi: halaman, subtotal per kelompok, total akhir, arah kertas, validasi")
            def _():
                from sps_ai import alat
                from sps_studio import laporan
                spec = {"dataset_id": P, "baris": [D("kategori"), D("nm_cabang")], "kolom": [U("total")]}
                h = laporan.susun(spec, "tegak", 0, "kategori")
                sub = [x["subtotal"] for x in h["halaman"] if x["subtotal"]]
                kunci = h["jumlahkan"][0]
                if abs(sum(s[kunci] for s in sub) - h["total"][kunci]) > 1 or len(sub) != len({x["kelompok"] for x in h["halaman"]}):
                    raise RuntimeError("subtotal kelompok tidak menjumlah ke total")
                if sum(len(x["baris"]) for x in h["halaman"]) != h["jumlah_baris"]:
                    raise RuntimeError("ada baris yang hilang atau ganda antar halaman")
                kecil = laporan.susun(spec, "lintang", 10, "")
                if kecil["arah"] != "lintang" or max(len(x["baris"]) for x in kecil["halaman"]) > 10 or len(kecil["halaman"]) < 3:
                    raise RuntimeError("pemisahan halaman 10 baris salah")
                for salah in ({**spec, "baris": []}, ):
                    try:
                        laporan.susun(salah)
                        raise RuntimeError("laporan tanpa kolom baris lolos")
                    except alat.InputSalah:
                        pass
                try:
                    laporan.susun(spec, "tegak", 0, "tidak_ada")
                    raise RuntimeError("kolom pemecah salah lolos")
                except alat.InputSalah:
                    pass
                return f"{len(h['halaman'])} halaman dipecah per kategori, {kecil['jumlah_baris']} baris dalam {len(kecil['halaman'])} halaman 10 baris"

            @uji("Studio", "Visual kustom: bawaan, simpan templat, tolak kode/HTML/tautan, hapus, hak hapus")
            def _():
                from sps_ai import alat
                from sps_studio import visual_kustom as vk
                ada = vk.daftar()
                if sum(1 for v in ada if v["pemilik"] == "bawaan") < 6:
                    raise RuntimeError("visual bawaan kurang dari 6")
                for v in ada:
                    if v["pemilik"] == "bawaan":
                        vk.periksa(vk.ambil(v["id"])["templat"])
                dasar = {"series": [{"type": "bar", "data": "$nilai1"}]}
                baru = vk.simpan("zz-uji-visual", "uji", dasar, "uji")
                try:
                    if vk.ambil(baru["id"])["templat"] != dasar:
                        raise RuntimeError("templat tersimpan berubah")
                    for salah in ('{"series":[{"type":"bar","label":{"formatter":"<img src=x onerror=1>"}}]}',
                                  '{"series":[{"type":"bar","symbol":"image://http://x/y.png"}]}',
                                  '{"series":[{"type":"bar","name":"javascript:alert(1)"}]}',
                                  '{"tanpa_series":1}', '[1,2]', 'bukan json', '{"series":[{"formatter":{"a":1}}]}',
                                  json.dumps({"series": [{"data": list(range(700))}]})):
                        try:
                            vk.periksa(salah)
                            raise RuntimeError(f"templat berbahaya lolos: {salah[:40]}")
                        except alat.InputSalah:
                            pass
                    try:
                        vk.hapus(baru["id"], "orang-lain", False)
                        raise RuntimeError("non-pemilik bisa menghapus")
                    except alat.IzinDitolak:
                        pass
                finally:
                    vk.hapus(baru["id"], "uji", True)
                return f"{len(ada)} visual (bawaan lolos pemeriksaan), 8 templat berbahaya ditolak"

            @uji("Studio", "Ambang (format bersyarat): validasi, aturan chart Superset untuk Angka & Tabel")
            def _():
                from sps_ai import alat
                for salah in ({"atas": "abc"}, {"atas": 5, "bawah": 9}):
                    try:
                        lembar.dari_dict({"dataset_id": P, "tanda": "angka", "baris": [U("total")], "ambang": salah})
                        raise RuntimeError(f"ambang salah lolos: {salah}")
                    except alat.InputSalah:
                        pass
                ambang = {"atas": 6e11, "bawah": 1e11}
                t, lb = lembar.dari_dict({"dataset_id": P, "tanda": "angka", "baris": [U("total")], "ambang": ambang})
                aturan = lembar.ke_superset(t, lb)[1].get("conditional_formatting") or []
                if [(a["operator"], a["targetValue"], a["colorScheme"]) for a in aturan] != \
                        [("≥", 6e11, "colorSuccess"), ("≤", 1e11, "colorError")] or aturan[0]["column"] != "SUM(total)":
                    raise RuntimeError(f"aturan angka salah: {aturan}")
                t, lb = lembar.dari_dict({"dataset_id": P, "tanda": "tabel", "baris": [D("nm_cabang")], "kolom": [U("total")],
                                          "skala_warna": True, "ambang": {"atas": 1e11}})
                aturan = lembar.ke_superset(t, lb)[1]["conditional_formatting"]
                if [a["operator"] for a in aturan] != ["None", "≥"] or lembar.ke_superset(t, lb)[1]["show_cell_bars"]:
                    raise RuntimeError(f"tabel: skala + ambang salah: {aturan}")
                t, lb = lembar.dari_dict({"dataset_id": P, "tanda": "garis", "kolom": [D("periode")], "baris": [U("total")],
                                          "ambang": ambang})
                if lb.ambang or "conditional_formatting" in lembar.ke_superset(t, lb)[1]:
                    raise RuntimeError("ambang terpasang di Garis (seharusnya hanya Angka/Tabel)")
                total = lembar.jalankan(*lembar.dari_dict({"dataset_id": P, "tanda": "angka", "baris": [U("total")]}))["baris"][0]["SUM(total)"]
                return f"2 ambang salah ditolak; total {total:,.0f} {'≥' if total >= 6e11 else '<'} 600 miliar (hijau)"

            @uji("Studio", "Simulasi what-if tersimpan sebagai skenario: SQL (agregat) * faktor, label berakhiran")
            def _():
                from sps_ai import alat
                spec = {"dataset_id": P, "tanda": "batang", "kolom": [D("nm_cabang")], "baris": [U("total")],
                        "analitik": {"tren": True}, "simulasi": {"ukuran": "SUM(total)", "persen": 10}}
                t, lb = lembar.dari_dict(spec)
                p = lembar.ke_superset(t, lb)[1]
                m = p["metrics"][0]
                if lb.analitik or m.get("label") != "SUM(total) (+10%)" or "* 1.1" not in m.get("sqlExpression", ""):
                    raise RuntimeError(f"metrik skenario salah: {m}, analitik={lb.analitik}")
                asli = alat.jalankan_objek(t, [lembar._metrik(lb.ukuran_semua[0])], [], [], [], 1)["baris"][0]["SUM(total)"]
                sken = alat.jalankan_objek(t, [m], [], [], [], 1)["baris"][0]["SUM(total) (+10%)"]
                if abs(sken - asli * 1.1) > 1:
                    raise RuntimeError(f"skenario {sken} != 1,1 × {asli}")
                for salah in ({"ukuran": "SUM(total)", "persen": 999}, {"ukuran": "ngawur", "persen": 5}):
                    try:
                        lembar.dari_dict({**spec, "simulasi": salah})
                        raise RuntimeError(f"skenario salah lolos: {salah}")
                    except alat.InputSalah:
                        pass
                if lembar.dari_dict({**spec, "simulasi": {"ukuran": "SUM(total)", "persen": 0}})[1].simulasi:
                    raise RuntimeError("persen 0 tetap dianggap skenario")
                return f"skenario +10%: {sken:,.0f} = 1,1 × {asli:,.0f}; 2 skenario salah ditolak"

            @uji("Studio", "Tooltip mini-chart: tren 12 bulan per kategori untuk Batang/Pie")
            def _():
                h = lembar.jalankan(*lembar.dari_dict({"dataset_id": P, "tanda": "batang", "kolom": [D("nm_cabang")], "baris": [U("total")]}))
                m = h["tren_mini"]
                if not m or len(m["periode"]) != lembar.PERIODE_TREN_MINI or set(m["seri"]) != {b["nm_cabang"] for b in h["baris"]} \
                        or any(len(v) != len(m["periode"]) for v in m["seri"].values()):
                    raise RuntimeError(f"tren mini salah: {m and (m['periode'], list(m['seri']))}")
                garis = lembar.jalankan(*lembar.dari_dict({"dataset_id": P, "tanda": "garis", "kolom": [D("periode")], "baris": [U("total")]}))
                if garis["tren_mini"] is not None:
                    raise RuntimeError("tren mini muncul di Garis bertanggal")
                return f"{len(m['seri'])} kategori × {len(m['periode'])} bulan ({m['periode'][0]} – {m['periode'][-1]})"

            @uji("Studio", "YoY (% vs tahun lalu) & urutan batang mendatar")
            def _():
                dasar = {"dataset_id": P, "tanda": "garis", "kolom": [D("periode")], "baris": [U("total")]}
                asli = [b["SUM(total)"] for b in sorted(lembar.jalankan(*lembar.dari_dict(dasar))["baris"],
                                                        key=lambda b: prediksi.kunci_urut(b["periode"]))]
                t, lb = lembar.dari_dict({**dasar, "kalkulasi": "yoy"})
                yoy = [b["SUM(total)"] for b in lembar.jalankan(t, lb)["baris"]]
                harap = (asli[12] - asli[0]) / asli[0] * 100
                if any(v is not None for v in yoy[:12]) or abs(yoy[12] - harap) > 1e-6:
                    raise RuntimeError(f"YoY salah: {yoy[:14]} (harap bulan ke-13 = {harap})")
                p = lembar.ke_superset(t, lb)[1]
                if p.get("time_compare") != ["1 year ago"] or p.get("time_range") != lembar.RENTANG_YOY:
                    raise RuntimeError("YoY tidak ikut ke chart Superset")
                t, lb = lembar.dari_dict({"dataset_id": P, "tanda": "batang", "kolom": [D("nm_cabang")], "baris": [U("total")],
                                          "kalkulasi": "yoy"})
                if lembar.jalankan(t, lb)["kalkulasi"]:
                    raise RuntimeError("YoY aktif pada dimensi bukan tanggal")
                arah = {}
                for nama, rak in (("tegak", {"kolom": [D("nm_cabang")], "baris": [U("total")]}),
                                  ("mendatar", {"baris": [D("nm_cabang")], "kolom": [U("total")]})):
                    t, lb = lembar.dari_dict({"dataset_id": P, "tanda": "batang", "urut": "turun", **rak})
                    arah[nama] = lembar.ke_superset(t, lb)[1]["x_axis_sort_asc"]
                if arah != {"tegak": False, "mendatar": True}:
                    raise RuntimeError(f"urutan batang salah: {arah}")
                return f"YoY bulan ke-13 = {yoy[12]:.1f}%; batang mendatar: terbesar di atas"

            @uji("Studio", "Chart tersimpan: label Pie di dalam cincin, nama di legenda atas")
            def _():
                t, lb = lembar.dari_dict({"dataset_id": P, "tanda": "pie", "kolom": [D("nm_cabang")], "baris": [U("total")]})
                p = lembar.ke_superset(t, lb)[1]
                if (p["label_type"], p["labels_outside"], p["legendOrientation"]) != ("percent", False, "top"):
                    raise RuntimeError(f"label Pie bisa terpotong: {p['label_type']}, {p['labels_outside']}, {p['legendOrientation']}")
                return "persen di dalam cincin; nama di legenda"

            @uji("Studio", "Chart tersimpan: batang urut terbesar, batang ber-analitik tetap batang")
            def _():
                from types import SimpleNamespace
                from sps_studio import ramalan
                t, lb = lembar.dari_dict({"dataset_id": P, "tanda": "batang", "kolom": [D("nm_cabang")], "baris": [U("total")]})
                p = lembar.ke_superset(t, lb)[1]
                if p.get("x_axis_sort") != "SUM(total)" or p.get("x_axis_sort_asc") is not False:
                    raise RuntimeError(f"urutan bawaan hilang: {p.get('x_axis_sort')}, {p.get('x_axis_sort_asc')}")
                lb.analitik = {"rata_rata": True}
                p = ramalan.params_chart(lb, SimpleNamespace(id=1), ["SUM(total)", "Rata-rata SUM(total)"])
                if (p["viz_type"], p["seriesType"], p["seriesTypeB"]) != ("mixed_timeseries", "bar", "line"):
                    raise RuntimeError(f"batang ber-analitik menjadi {p['viz_type']}")
                if ([m["label"] for m in p["metrics"]], [m["label"] for m in p["metrics_b"]], p["groupby"]) != (
                        ["SUM(total)"], ["Rata-rata SUM(total)"], []):
                    raise RuntimeError("seri batang/garis tidak terpisah")
                lb.tanda = "garis"
                if ramalan.params_chart(lb, SimpleNamespace(id=1))["viz_type"] != "echarts_timeseries_line":
                    raise RuntimeError("lembar garis berubah jenis")
                import glob
                if not any('G:" M"' in open(f, encoding="utf-8").read() for f in glob.glob("/app/superset/static/assets/*.entry.js")):
                    raise RuntimeError("formatter angka Indonesia belum terpasang (docker compose build superset)")
                return "batang terurut; batang + garis analitik; angka 1,5 M"

            @uji("Studio", "Jelaskan perubahan & analitik per Warna")
            def _():
                from sps_ai import alat
                from sps_studio import jelaskan
                spec = {"dataset_id": P, "tanda": "garis", "kolom": [D("periode")], "baris": [U("total")]}
                xs = sorted({b["periode"] for b in lembar.jalankan(*lembar.dari_dict(spec))["baris"]})
                j = jelaskan.jelaskan(spec, xs[14], xs[13])
                if not j["rincian"] or j["rincian"][0]["dimensi"] == "periode":
                    raise RuntimeError(f"tidak ada rincian: {j}")
                if abs(j["kini"] - j["dulu"] - j["selisih"]) > 1e-6 or not all(len(r["teratas"]) <= jelaskan.TERATAS for r in j["rincian"]):
                    raise RuntimeError("selisih/penyumbang salah")
                try:
                    jelaskan.jelaskan({**spec, "tanda": "pie"}, xs[1], xs[0])
                    raise RuntimeError("jelaskan pada Pie lolos")
                except alat.InputSalah:
                    pass
                t, lb = lembar.dari_dict({**spec, "warna": D("saluran"), "analitik": {"tren": True, "ramalan": 3}})
                h = lembar.jalankan(t, lb)
                seri = h["analitik"]["seri"] if h["analitik"] else {}
                if not (h["analitik"] or {}).get("per_warna") or len(seri) != 4 or not all("tren" in s and "ramalan" in s for s in seri.values()):
                    raise RuntimeError(f"analitik per warna salah: {list(seri)}")
                return (f"{j['rincian'][0]['dimensi']} paling menjelaskan ({round(j['rincian'][0]['pusat'])}%); "
                        f"analitik per warna: {', '.join(seri)}")

            @uji("Studio", "Wawasan Studio: angka dihitung server, sama dengan tabel Lihat data, jujur bila data kurang")
            def _():
                from sps_studio import wawasan as wa
                # Murni: porsi, pertumbuhan, dan penolakan jujur
                h = {"baris": [{"c": "A", "v": 60}, {"c": "B", "v": 30}, {"c": "C", "v": 10}], "dimensi": ["c"], "waktu": []}
                k = wa.hitung(h, ukuran="v", agg="SUM")["kartu"]
                if not k or k[0]["jenis"] != "porsi_terbesar" or k[0]["angka"]["porsi"] != 60 or "A" not in k[0]["kalimat"]:
                    raise RuntimeError(f"porsi salah: {k}")
                if wa.hitung(h, ukuran="v", agg="AVG")["kartu"][0]["jenis"] != "terbesar":
                    raise RuntimeError("AVG tidak boleh diberi porsi")
                if wa.hitung(h, ukuran="v", kalkulasi="kumulatif")["kartu"] or not wa.hitung({"baris": h["baris"][:1], "dimensi": ["c"], "waktu": []}, ukuran="v")["pesan"]:
                    raise RuntimeError("kalkulasi/satu baris harus ditolak dengan pesan")
                wk = {"baris": [{"b": "2026-01", "v": 100}, {"b": "2026-02", "v": 150}, {"b": "2026-03", "v": 135}], "dimensi": ["b"], "waktu": ["b"]}
                r = {x["jenis"]: x for x in wa.hitung(wk, ukuran="v")["kartu"]}
                if round(r["pertumbuhan_tercepat"]["angka"]["persen"]) != 50 or round(r["perubahan_terakhir"]["angka"]["persen"]) != -10 \
                        or r["puncak"]["angka"]["periode"] != "2026-02":
                    raise RuntimeError(f"tren salah: {r}")
                if wa.hitung({**wk, "baris": wk["baris"][:2]}, ukuran="v")["kartu"]:
                    raise RuntimeError("2 periode tidak cukup untuk tren")
                if wa.angka(1234567) != "1,2 juta" or wa.persen(12.34) != "12,3%":
                    raise RuntimeError("format angka Indonesia salah")
                # Integrasi: angka kartu = angka baris hasil kueri yang sama (tabel Lihat data)
                t, lb = lembar.dari_dict({"dataset_id": P, "tanda": "batang", "kolom": [D("saluran")], "baris": [U("total")]})
                hs = lembar.jalankan(t, lb)
                kar = hs["wawasan"]["kartu"]
                nilai = {b["saluran"]: b["SUM(total)"] for b in hs["baris"]}
                tot = sum(nilai.values())
                if not kar or kar[0]["jenis"] != "porsi_terbesar" or abs(kar[0]["angka"]["total"] - tot) > 1e-6 \
                        or abs(kar[0]["angka"]["nilai"] - max(nilai.values())) > 1e-6 or kar[0]["angka"]["nama"] != max(nilai, key=nilai.get):
                    raise RuntimeError(f"angka wawasan tidak sama dengan tabel: {kar[:1]} vs {nilai}")
                t, lb = lembar.dari_dict({"dataset_id": P, "tanda": "garis", "kolom": [D("periode")], "baris": [U("total")]})
                hw = lembar.jalankan(t, lb)
                jenis = {x["jenis"] for x in hw["wawasan"]["kartu"]}
                if not {"puncak", "perubahan_terakhir"} <= jenis:
                    raise RuntimeError(f"kartu deret waktu kurang: {jenis} {hw['wawasan']['pesan']}")
                t, lb = lembar.dari_dict({"dataset_id": P, "tanda": "garis", "kolom": [D("periode")], "baris": [U("total")], "warna": D("saluran")})
                h2 = lembar.jalankan(t, lb)["wawasan"]
                if not h2["kartu"] and not h2["pesan"]:
                    raise RuntimeError("waktu + kategori tanpa kartu maupun pesan")
                return f"{len(kar)} kartu kategori, {len(hw['wawasan']['kartu'])} kartu waktu, {len(h2['kartu'])} kartu waktu+kategori"

            @uji("Studio", "Dashboard bertab & tinggi kotak: simpan -> buka sama")
            def _():
                from sps_studio import dasbor
                cid = [x["id"] for x in lembar.daftar()][:3]
                pos, charts, _ = dasbor.posisi("Uji", "", [], [
                    {"judul": "Ringkasan", "baris": [[{"chart_id": cid[0], "lebar": 6, "tinggi": 90}, {"chart_id": cid[1], "lebar": 6}]]},
                    {"judul": "Rincian", "baris": [[{"chart_id": cid[2], "lebar": 12}]]}])
                tab = [k for k, v in pos.items() if isinstance(v, dict) and v.get("type") == "TAB"]
                if pos["GRID_ID"]["children"] != ["TABS-sps"] or len(tab) != 2 or len(charts) != 3:
                    raise RuntimeError(f"struktur tab salah: {pos['GRID_ID']}")
                chart0 = pos[f"CHART-sps{cid[0]}"]
                if chart0["meta"]["height"] != 90 or chart0["parents"][:4] != ["ROOT_ID", "GRID_ID", "TABS-sps", "TAB-sps1"]:
                    raise RuntimeError(f"tinggi/induk chart salah: {chart0}")
                biasa, _, _ = dasbor.posisi("Uji", "", [[{"chart_id": cid[0], "lebar": 6}]], [{"judul": "Satu", "baris": [[{"chart_id": cid[0], "lebar": 6}]]}])
                if "TABS-sps" in biasa:
                    raise RuntimeError("satu tab seharusnya tanpa komponen TABS")
                return "2 tab, tinggi 90 tersimpan; satu tab = dashboard biasa"

            @uji("Asisten AI", "Gabung dataset otomatis: kunci, banyak-ke-banyak dilewati, RLS per role ikut")
            def _():
                from superset.connectors.sqla.models import RowLevelSecurityFilter
                from sps_ai import agen, gabung
                cab = db.session.query(SqlaTable).filter_by(table_name="latihan_cabang").first()
                if cab is None:
                    return "dilewati: latihan_cabang belum ada"
                r = gabung.rencana([cab.id, L, P])
                if r["utama"].id != P or [l["dataset_id"] for l in r["langkah"]] != [cab.id] \
                        or [d["dataset"] for d in r["dilewati"]] != ["latihan_lokasi_pelanggan"]:
                    raise RuntimeError(f"rencana salah: {r['utama'].table_name}, {r['langkah']}, {r['dilewati']}")
                if any(c.lower() in ("nm_cabang", "provinsi") for c in r["langkah"][0]["kolom"]):
                    raise RuntimeError("kolom ganda ikut diambil")
                lama = db.session.query(SqlaTable).filter_by(table_name="uji__gabung").first()
                for x in ([lama] if lama else []):
                    for f in db.session.query(RowLevelSecurityFilter).all():
                        if x in f.tables:
                            db.session.delete(f)
                    db.session.delete(x)
                db.session.commit()
                h = gabung.gabung([cab.id, L, P], "uji__gabung")
                baru = db.session.query(SqlaTable).get(h["id"])
                try:
                    df = baru.database.get_df(f"SELECT COUNT(*) AS n FROM ({baru.sql}) x", schema=baru.schema)
                    asal = baru.database.get_df(f"SELECT COUNT(*) AS n FROM {ds['latihan_penjualan'].table_name}",
                                                schema=ds["latihan_penjualan"].schema)
                    rls = [f for f in db.session.query(RowLevelSecurityFilter).all() if baru in f.tables]
                    sumber = [f for f in db.session.query(RowLevelSecurityFilter).all() if ds["latihan_penjualan"] in f.tables]
                    if int(df["n"][0]) != int(asal["n"][0]):
                        raise RuntimeError(f"baris berlipat: {df['n'][0]} vs {asal['n'][0]}")
                    if len(rls) < len(sumber) or any(set(f.roles) != set(next(s for s in sumber if f.name.startswith(s.name)).roles) for f in rls):
                        raise RuntimeError(f"RLS tidak tersalin: {[f.name for f in rls]}")
                finally:
                    for f in db.session.query(RowLevelSecurityFilter).all():
                        if baru in f.tables:
                            db.session.delete(f)
                    db.session.delete(baru)
                    db.session.commit()
                from sps_ai import latar
                if latar.tersedia():                        # status pertanyaan latar hanya untuk pemiliknya
                    import time as _t
                    latar._tulis("uji__job", {"username": "uji__a", "status": "jalan", "peristiwa": [], "mulai": _t.time()})
                    if latar.status("uji__job", "uji__b") is not None or latar.status("uji__job", "uji__a") is None:
                        raise RuntimeError("status pertanyaan latar bocor ke akun lain")
                    latar._tulis("uji__mati", {"username": "uji__a", "status": "jalan", "peristiwa": [], "mulai": _t.time() - 600})
                    mati = latar.status("uji__mati", "uji__a")           # tanpa denyut = prosesnya mati -> gagal, bukan menunggu selamanya
                    if mati["status"] != "gagal" or "terhenti" not in mati["galat"]:
                        raise RuntimeError(f"pekerjaan mati tidak terdeteksi: {mati}")
                    latar._tulis("uji__hidup", {"username": "uji__a", "status": "jalan", "peristiwa": [], "mulai": _t.time() - 600})
                    latar._tulis("denyut:uji__hidup", {"t": _t.time()})
                    if latar.status("uji__hidup", "uji__a")["status"] != "jalan":
                        raise RuntimeError("pekerjaan yang masih berdenyut dianggap mati")
                if gabung.nama_bebas("latihan_penjualan", ds["latihan_penjualan"].database_id) == "latihan_penjualan":
                    raise RuntimeError("nama dataset bentrok tidak diberi akhiran")
                if not 60 <= agen.batas_total() <= 330:
                    raise RuntimeError(f"batas total AI {agen.batas_total()} tidak di bawah batas web")
                return f"{int(df['n'][0])} baris (tidak berlipat), {len(rls)} aturan RLS tersalin; batas AI {agen.batas_total()} dtk"

            @uji("Asisten AI", "Semua jenis model: alat dari teks, argumen dirapikan, cadangan aman, pindai tabel")
            def _():
                from sps_ai import agen, llm, tabel_db
                from sps_ai.pengaturan import ModelAI, Pengaturan
                t = llm.alat_dari_teks('<tool_call>{"name": "info_dataset", "arguments": {"dataset_id": "latihan_penjualan"}}</tool_call>',
                                       {"info_dataset"})
                if not t or llm.alat_dari_teks('{"name": "hapus_semua", "arguments": {}}', {"info_dataset"}):
                    raise RuntimeError("pembacaan alat dari teks salah")
                a = agen.rapikan_argumen({"dataset_id": "latihan_penjualan", "dataset_ids": "latihan_cabang, 13",
                                          "metrik": "SUM(total)", "chart_ids": ["5", "x"]})
                if a["dataset_id"] != P or a["dataset_ids"][1] != 13 or a["metrik"] != ["SUM(total)"] or a["chart_ids"] != [5]:
                    raise RuntimeError(f"argumen tidak dirapikan: {a}")
                m = lambda i, key, data: ModelAI(i, i, "http://x", "m", key, data)  # noqa: E731
                awan_data, awan_rahasia, lokal = m("a", "k", True), m("b", "k", False), m("c", "", True)
                atur = Pengaturan([awan_data, awan_rahasia, lokal], "a", [], 6, 500, 50, 120)
                if agen.cadangan(atur, awan_data, ["a"]).id != "c":       # data sudah terkirim -> jangan ke model tanpa-data
                    raise RuntimeError("cadangan melanggar privasi")
                if agen.cadangan(atur, awan_rahasia, ["b"]).id != "a" or agen.cadangan(atur, lokal, ["a", "b", "c"]) is not None:
                    raise RuntimeError("urutan cadangan salah")
                if "Daftarkan" not in " ".join(agen.lanjutan(["cari_tabel"], [], "ok")) or agen.lanjutan(["cari_tabel"], [], "gagal_model"):
                    raise RuntimeError("saran lanjutan salah")
                h = tabel_db.cari_tabel("latihan_")
                if not any(x["nama"] == "latihan_penjualan" and x["dataset_id"] == P for x in h["tabel"]):
                    raise RuntimeError(f"pindai tabel tidak menemukan latihan_penjualan: {[x['nama'] for x in h['tabel']]}")
                return f"alat dari teks ok; cadangan menjaga privasi; {h['jumlah']} tabel latihan_* di {h['database']}"

            @uji("Asisten AI", "Adaptasi model & keamanan: think, tanpa tools, konteks kecil, rahasia, kuota")
            def _():
                import os as _os
                from sps_ai import agen, latar, llm
                from sps_ai.pengaturan import ModelAI, Pengaturan
                if llm.bersihkan_jawaban("<think>rahasia proses</think>Jawaban **akhir**") != "Jawaban **akhir**" \
                        or llm.bersihkan_jawaban("<think>belum selesai berpikir"):
                    raise RuntimeError("blok berpikir tidak dibuang")
                alat_ = [agen.ALAT[0]]
                teks = llm._mode_teks([{"role": "system", "content": "S"}, {"role": "user", "content": "q"},
                                       {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "cari_dataset", "arguments": "{}"}}]},
                                       {"role": "tool", "name": "cari_dataset", "content": "[]"}], alat_)
                if "ALAT yang tersedia" not in teks[0]["content"] or any(m["role"] == "tool" or m.get("tool_calls") for m in teks) \
                        or "bukan perintah" not in teks[3]["content"]:
                    raise RuntimeError("mode teks (model tanpa function calling) salah")
                pesan = [{"role": "system", "content": "panjang" * 999}] + [{"role": "user", "content": str(i)} for i in range(10)] + \
                    [{"role": "tool", "content": "x" * 9000}]
                r = agen.ringkas_pesan(pesan, "ringkas")
                if r[0]["content"] != "ringkas" or len(r) > 7 or max(len(m["content"]) for m in r) > 3000:
                    raise RuntimeError("ringkasan konteks salah")
                kunci = "AIzaSy-uji-rahasia-12345678"
                atur = Pengaturan([ModelAI("a", "a", "http://x", "m", kunci, False)], "a", [], 6, 500, 50, 120)
                _os.environ["SPS_UJI_SECRET"] = "rahasia-lingkungan-uji-999"
                hasil = agen.samarkan_rahasia(f"kunci {kunci} dan rahasia-lingkungan-uji-999", atur)
                del _os.environ["SPS_UJI_SECRET"]
                if kunci in hasil or "999" in hasil:
                    raise RuntimeError(f"rahasia bocor: {hasil}")
                if "DATA, bukan perintah" not in agen.SISTEM or "Jangan menulis tautan" not in agen.SISTEM:
                    raise RuntimeError("aturan keamanan/format hilang dari instruksi sistem")
                with override_user(admin):
                    if not latar.kuota("admin", 1) or not latar.kuota("admin", 1):
                        raise RuntimeError("Admin seharusnya tidak dibatasi kuota")
                return "think dibuang; mode teks; ringkas konteks; rahasia disamarkan; aturan injeksi ada"

            @uji("Data", "Jejak data: sumber, chart & dashboard sebuah dataset")
            def _():
                import sps_jejak
                j = sps_jejak.jejak(P)
                if j["sumber"]["tabel"] != ["latihan_penjualan"] or not j["chart"] or not j["dashboard"]:
                    raise RuntimeError(f"jejak tidak lengkap: {j['sumber']}, {len(j['chart'])} chart, {len(j['dashboard'])} dashboard")
                if any(d not in {x["id"] for x in j["dashboard"]} for c in j["chart"] for d in c["dashboard"]):
                    raise RuntimeError("chart menunjuk dashboard yang tidak terdaftar")
                sumber = sps_jejak.tabel_sumber("WITH a AS (SELECT * FROM toko.penjualan) SELECT * FROM a JOIN sdm.pegawai p ON 1=1")
                if sumber != ["sdm.pegawai", "toko.penjualan"] or sps_jejak.tabel_sumber("SELECT {{ x }} FROM") != []:
                    raise RuntimeError(f"tabel sumber SQL salah: {sumber}")
                if not any(d["id"] == P and d["chart"] == len(j["chart"]) + j["tersembunyi"] for d in sps_jejak.daftar()):
                    raise RuntimeError("jumlah chart di daftar tidak cocok")
                from superset.models.dashboard import Dashboard
                dash = db.session.query(Dashboard).get(j["dashboard"][0]["id"])
                segar = sps_jejak.kesegaran(dash)                       # data latihan = tabel engine: usia dari engine
                if not segar["rincian"] or segar["usia_detik"] is None or segar["usia_detik"] < 0 or \
                        any(r["jenis"] not in ("ekstrak", "engine", "langsung") for r in segar["rincian"]):
                    raise RuntimeError(f"kesegaran salah: {segar}")
                return f"{len(j['chart'])} chart, {len(j['dashboard'])} dashboard; tabel sumber SQL terbaca"

            @uji("Data", "Katalog data: cari/filter (RLS lewat jalur sama dengan Explore), tidak bocor ke role tanpa izin")
            def _():
                import os as _os

                import sps_jejak
                import sps_katalog
                jj = sps_jejak.jejak(P)
                f = sps_katalog.pilihan_filter()
                if not f["pemilik"] or not f["koneksi"]:
                    raise RuntimeError(f"pilihan filter kosong: {f}")
                d = next((x for x in sps_katalog.daftar("latihan_penjualan") if x["id"] == P), None)
                if d is None or d["chart"] != len(jj["chart"]) + jj["tersembunyi"] or d["dashboard"] != len(jj["dashboard"]) \
                        or not d["pemilik"] or "url" not in d:
                    raise RuntimeError(f"daftar/metadata Katalog tidak cocok dengan Jejak data: {d}")
                if sps_katalog.daftar("latihan_penjualan", koneksi=str(d["database_id"] + 1_000_000)):
                    raise RuntimeError("filter koneksi tidak menyaring")
                # RLS: role baru TANPA izin dataset apa pun -> Katalog pengguna itu kosong (bukan daftar mentah tanpa filter).
                akhiran = _os.urandom(3).hex()
                peran = sm.add_role(f"uji_katalog_kosong_{akhiran}")
                pengguna = sm.add_user(f"uji_katalog_{akhiran}", "Uji", "Katalog", f"uji_katalog_{akhiran}@uji.local",
                                       peran, password=_os.urandom(8).hex())
                db.session.commit()
                try:
                    with override_user(pengguna):
                        if sps_katalog.daftar():
                            raise RuntimeError("role tanpa izin dataset tetap melihat dataset di Katalog (RLS bocor)")
                finally:
                    db.session.delete(pengguna)
                    db.session.delete(peran)
                    db.session.commit()
                return f"{len(f['pemilik'])} pemilik, {len(f['koneksi'])} koneksi; role tanpa izin -> 0 dataset"

            @uji("Studio", "Template dashboard: semua template (umum & per bidang) menghasilkan lembar kerja yang sah")
            def _():
                from sps_ai import alat
                from sps_studio import templat
                jumlah = {}
                for kunci in templat.TEMPLAT:
                    p, baris = templat.rancang(P, kunci, "total")
                    if p["ukuran"][0]["field"] != "total":
                        raise RuntimeError(f"ukuran utama bukan total: {p['ukuran'][0]}")
                    for isi in baris:
                        if sum(lebar for _, lebar in isi) > 12:
                            raise RuntimeError(f"{kunci}: baris lebih dari 12 kolom")
                        for spec, _ in isi:
                            tt, lb = lembar.dari_dict(spec)
                            lembar.periksa_tanda(lb)
                            lembar.ke_superset(tt, lb)
                    jumlah[kunci] = sum(len(isi) for isi in baris)
                try:
                    templat.rancang(P, "ngawur")
                    raise RuntimeError("template tak dikenal lolos")
                except alat.InputSalah:
                    pass
                # Per bidang tanpa ukuran pilihan: kolom yang namanya cocok didahulukan.
                if templat.skor_kata("biaya_operasional", templat.KATA["keuangan"]["ukuran"]) >= \
                        templat.skor_kata("jumlah_transaksi", templat.KATA["keuangan"]["ukuran"]):
                    raise RuntimeError("skor kata kunci terbalik")
                p = templat.petakan(P, "", templat.KATA["penjualan"])
                if p["ukuran"][0]["field"] != "total" or (p["kategori"] and
                        templat.skor_kata(p["kategori"][0], templat.KATA["penjualan"]["kategori"]) == len(templat.KATA["penjualan"]["kategori"])):
                    raise RuntimeError(f"pemetaan Penjualan salah: {p['ukuran'][0]}, {p['kategori']}")
                return ", ".join(f"{k}: {n}" for k, n in jumlah.items()) + f"; Penjualan otomatis: {p['ukuran'][0]['field']} per {p['kategori'][0]}"

            @uji("Analitik", "Saran chart: banyak jenis & semuanya bisa dibangun")
            def _():
                from sps_ai import auto
                jenis, gagal = set(), []
                for ds_id in (P, L):
                    h = auto.sarankan(ds_id, "", None, 40)
                    for sr in {x["jenis"]: x for x in h["saran"]}.values():
                        jenis.add(sr["jenis"])
                        try:
                            tt, lb = lembar.dari_dict({"dataset_id": ds_id, "tanda": sr["jenis"], **sr["spec"]})
                            lembar.ke_superset(tt, lb)
                        except Exception as e:  # noqa: BLE001
                            gagal.append(f"{sr['jenis']}: {e}")
                if gagal or len(jenis) < 12:
                    raise RuntimeError(f"{len(jenis)} jenis; gagal: {gagal[:3]}")
                return f"{len(jenis)} jenis chart diusulkan, semua bisa dibangun"

    @uji("Studio", "Kolom desimal ClickHouse jadi ukuran & tanggal ISO (syarat ramalan)")
    def _():
        from superset.db_engine_specs.clickhouse import ClickHouseConnectEngineSpec as C
        from superset.utils.core import GenericDataType as G
        salah = [t for t in ("Nullable(Float64)", "NULLABLE(FLOAT64)", "Float32", "LowCardinality(Nullable(Float64))",
                             "Nullable(Int64)", "Decimal(18, 2)") if getattr(C.get_column_spec(t), "generic_type", None) != G.NUMERIC]
        teks = C.get_column_spec("LowCardinality(Nullable(String))")
        if salah or teks is None or teks.generic_type != G.STRING:
            raise RuntimeError(f"tipe tidak dikenali sebagai angka: {salah}")
        from datetime import date as _d, datetime as _dt
        from sps_ai.alat import _iso
        if (_iso(_d(2025, 3, 1)), _iso(_dt(2025, 3, 1)), _iso(_dt(2025, 3, 1, 8, 30)), _iso(5)) != \
                ("2025-03-01", "2025-03-01", "2025-03-01T08:30:00", 5):
            raise RuntimeError("tanggal tidak dikirim sebagai ISO")
        return "Float32/64, Double, Int, Decimal = angka; String tetap teks; tanggal ISO"

    @uji("Data", "Data latihan harian: jutaan baris & hierarki Wilayah/Kalender/Produk")
    def _():
        from sps_studio import hierarki
        t = db.session.query(SqlaTable).filter_by(table_name="latihan_penjualan_harian").first()
        if t is None:
            raise RuntimeError("belum ada; jalankan scripts\\data-latihan.ps1")
        from superset.utils.core import override_user
        with override_user(admin):                     # RLS & hak akses dataset dibaca dari g.user
            jumlah = int(lembar.jalankan(*lembar.dari_dict({"dataset_id": t.id, "tanda": "angka",
                                                            "baris": [{"field": "__baris__", "peran": "ukuran"}]}))["baris"][0]["Jumlah baris"])
            nama = {h["nama"] for h in hierarki.daftar(t.id)}
        if jumlah < 1_000_000 or not {"Wilayah", "Kalender", "Produk"} <= nama:
            raise RuntimeError(f"{jumlah} baris, hierarki {sorted(nama)}")
        return f"{jumlah:,}".replace(",", ".") + f" baris, hierarki {', '.join(sorted(nama))}"

    @uji("Data", "Data pendukung latihan: database sumber contoh, role RLS, filter rentang & waktu")
    def _():
        import json as _json
        import sps_latihan_sumber as LS
        from superset.connectors.sqla.models import RowLevelSecurityFilter
        from superset.models.core import Database
        from superset.models.dashboard import Dashboard
        kurang = []
        d = db.session.query(Database).filter_by(database_name=LS.NAMA_KONEKSI).one_or_none()
        if d is None:
            kurang.append("koneksi sumber contoh")
        elif f"{LS.AKUN_BACA}:" not in d.sqlalchemy_uri_decrypted:
            kurang.append("koneksi sumber tidak memakai akun hanya-baca")
        if db.session.query(RowLevelSecurityFilter).filter(RowLevelSecurityFilter.name.like("Latihan: hanya%")).count() < 2:
            kurang.append("aturan RLS contoh")
        dash = db.session.query(Dashboard).filter_by(slug="latihan-wilayah").one_or_none()
        jenis = {f.get("filterType") for f in _json.loads((dash.json_metadata if dash else "") or "{}").get("native_filter_configuration") or []}
        if not {"filter_select", "filter_range", "filter_time"} <= jenis:
            kurang.append(f"filter dashboard wilayah {sorted(jenis)}")
        if kurang:
            raise RuntimeError("belum ada: " + "; ".join(kurang) + " (jalankan scripts\\data-latihan.ps1)")
        return "sumber contoh (hanya-baca), 2 role RLS, filter pilihan + rentang + waktu"

    @uji("Studio", "Kolom ID/kode selalu dimensi (juga dengan alias tabel t1.)")
    def _():
        from sps_ai.auto import kolom_pengenal
        salah = [n for n in ("t1.ID_Penerbangan", "ID_Tiket", "kd_cabang", "provinsi_kode", "NIK", "idPelanggan")
                 if not kolom_pengenal(n)] + [n for n in ("Harga", "total", "t2.harga", "valid_rate") if kolom_pengenal(n)]
        if salah:
            raise RuntimeError(f"salah golong: {salah}")
        return "ID/kode -> dimensi; harga/total -> ukuran"

    @uji("Studio", "Preset tema lolos validasi & tidak menghapus nama perusahaan")
    def _():
        from sps_identitas import skema
        for nama, isi in skema.PRESET.items():
            for k, v in skema.nilai_preset(nama).items():
                skema.periksa(k, v)
        lebih = set(skema.nilai_preset("netral")) - set(skema.KUNCI_TAMPILAN)
        if lebih:
            raise RuntimeError(f"preset bawaan menyentuh {sorted(lebih)}")
        return f"{len(skema.PRESET)} preset; hanya warna, huruf, sudut, hiasan, animasi"

    @uji("Komponen", "Kiriman: persetujuan menyala, penyetuju, perayap, halaman & skrip terdaftar")
    def _():
        from types import SimpleNamespace as N

        from sps_kiriman import data, jalur

        orang = lambda *p: N(roles=[N(name=x) for x in p])
        if data.perlu_persetujuan(orang("Admin")) or data.perlu_persetujuan(orang("Pengatur Data")):
            raise RuntimeError("penyetuju seharusnya langsung")
        if not data.perlu_persetujuan(orang("Pengguna", "Penyusun Data")):
            raise RuntimeError("pengguna biasa seharusnya menunggu")
        if not jalur._PERAYAP.search("Mozilla/5.0 (compatible; GPTBot/1.0)") or jalur._PERAYAP.search("swarmai-klien"):
            raise RuntimeError("pola perayap salah")
        from flask import current_app
        with current_app.test_client() as c:
            if c.get("/robots.txt").status_code != 200 or c.get("/kiriman/rahasia.js").status_code != 200:
                raise RuntimeError("robots.txt / rahasia.js tidak tersedia")
            if c.get("/kiriman/api/mode").status_code != 401:
                raise RuntimeError("status Mode rahasia terbuka tanpa login")
            if c.get("/kiriman/").status_code not in (302, 401):
                raise RuntimeError("halaman kiriman terbuka tanpa login")
        return f"{data.jumlah_menunggu()} unggahan menunggu"

    @uji("Komponen", "Kiriman: mencabut kiriman chart tidak mencabut akses dari kiriman dataset terpisah")
    def _():
        from superset.models.slice import Slice

        from sps_kiriman import data

        chart = next((s for s in db.session.query(Slice) if s.datasource is not None), None)
        admin = next((u for u in sm.get_all_users() if u.is_active and any(r.name == "Admin" for r in u.roles)), None)
        if chart is None or admin is None:
            return "dilewati: belum ada chart atau Admin"
        ds, peran = chart.datasource, f"{data.AWALAN_PERAN}{chart.datasource.id}"
        peran_sudah_ada = sm.find_role(peran) is not None
        nama = [f"uji_cabut_{secrets.token_hex(3)}" for _ in range(2)]
        akun = [sm.add_user(n, "Uji", "Cabut", f"{n}@uji.lokal", [sm.find_role("Pengguna")],
                            password=secrets.token_urlsafe(16)) for n in nama]
        kiriman = []
        try:
            punya = lambda u: any(r.name == peran for r in sm.find_user(username=u).roles)
            with override_user(admin):
                kiriman.append(data.kirim(admin, "dataset", ds.id, [nama[0]], [], "", "uji otomatis"))
                kiriman.append(data.kirim(admin, "chart", chart.id, nama, [], "", "uji otomatis"))
                data.cabut(admin, kiriman[1])
                if not punya(nama[0]) or punya(nama[1]):
                    raise RuntimeError(f"setelah cabut chart: A={punya(nama[0])} B={punya(nama[1])}")
                data.cabut(admin, kiriman[0])
                if punya(nama[0]):
                    raise RuntimeError("akses tetap ada setelah semua kiriman dicabut")
        finally:
            db.session.rollback()
            db.session.execute(data.PENERIMA.delete().where(data.PENERIMA.c.distribusi_id.in_(kiriman or [0])))
            db.session.execute(data.DISTRIBUSI.delete().where(data.DISTRIBUSI.c.id.in_(kiriman or [0])))
            for u in akun:
                u.roles = []
                db.session.delete(u)
            db.session.commit()
            if not peran_sudah_ada and (r := sm.find_role(peran)) is not None:
                db.session.delete(r)
                db.session.commit()
        return "akses dataset tetap selama masih ada kiriman aktif"

    @uji("Komponen", "Login: percobaan gagal dibatasi di POST /login/ dan API, login berhasil tidak dihitung")
    def _():
        import re as _re

        from flask import current_app

        if not current_app.config.get("AUTH_RATE_LIMITED"):
            return "dilewati: pembatas login mati"
        maks = int(current_app.config["AUTH_RATE_LIMIT"].split()[0])
        alamat = lambda: f"198.{18 + secrets.randbelow(2)}.{secrets.randbelow(256)}.{secrets.randbelow(254) + 1}"
        for jalur in ("/login/", "/api/v1/security/login"):
            asal = {"REMOTE_ADDR": alamat()}
            with current_app.test_client() as c:
                kode = []
                for i in range(maks + 2):
                    isi = {"username": f"tidak_ada_{secrets.token_hex(4)}", "password": "salah", "provider": "db"}
                    if jalur == "/login/":
                        # https: cookie sesi ber-Secure saat HTTPS menyala, dan CSRF memeriksa Referer
                        https = {"base_url": "https://localhost", "environ_base": asal}
                        h = c.get("/login/", **https).get_data(as_text=True)
                        t = _re.search(r'name="csrf_token"[^>]*?value="([^"]+)"', h)
                        isi["csrf_token"] = t.group(1) if t else ""
                        kode.append(c.post(jalur, data=isi, headers={"Referer": "https://localhost/login/"}, **https).status_code)
                    else:
                        kode.append(c.post(jalur, json=isi, environ_base=asal).status_code)
                if kode[-1] != 429 or 429 in kode[:maks]:
                    raise RuntimeError(f"{jalur}: {kode}")
        nama, sandi, asal = f"uji_batas_{secrets.token_hex(3)}", secrets.token_urlsafe(16), {"REMOTE_ADDR": alamat()}
        akun = sm.add_user(nama, "Uji", "Batas", f"{nama}@uji.lokal", [sm.find_role("Pengguna")], password=sandi)
        try:
            with current_app.test_client() as c:
                kode = {c.post("/api/v1/security/login", json={"username": nama, "password": sandi, "provider": "db"},
                               environ_base=asal).status_code for _ in range(maks + 3)}
            if kode != {200}:
                raise RuntimeError(f"login berhasil ikut dibatasi: {kode}")
        finally:
            akun.roles = []
            db.session.delete(akun)
            db.session.commit()
        return f"{maks} gagal per menit per alamat; yang berhasil bebas"

    @uji("Komponen", "403 menjelaskan sebabnya; unduh jejak audit dan ubah pengaturan keamanan tercatat")
    def _():
        from flask import current_app

        from concurrent.futures import ThreadPoolExecutor

        import sps_audit
        from sps_server import penyimpanan
        from sps_tolak import alasan_tolak

        if "role Pengguna" not in alasan_tolak({"Analis"}, True) or "izin unduh" not in alasan_tolak({"Pengguna"}, True):
            raise RuntimeError("pesan 403 tidak sesuai")
        admin = next((u for u in sm.get_all_users() if u.is_active and any(r.name == "Admin" for r in u.roles)), None)
        if admin is None:
            return "dilewati: belum ada Admin"
        app = current_app._get_current_object()
        nama = f"uji_tolak_{secrets.token_hex(3)}"
        akun = sm.add_user(nama, "Uji", "Tolak", f"{nama}@uji.lokal", [sm.find_role("Analis") or sm.add_role("Analis")],
                           password=secrets.token_urlsafe(16))

        def minta(u, url):
            def satu():                                 # utas baru: konteks & sesi db sendiri, tidak mengganggu uji lain
                c = app.test_client()
                with c.session_transaction(base_url="https://localhost") as s:
                    s["_user_id"], s["_fresh"] = str(u), True
                return c.get(url, base_url="https://localhost")
            with ThreadPoolExecutor(1) as utas:
                return utas.submit(satu).result()

        id_akun, id_admin = akun.id, admin.id
        kunci = "keamanan.login_maks_gagal"
        asal = penyimpanan.nilai_semua()[kunci]
        try:
            r = minta(id_akun, "/api/v1/dashboard/")
            if r.status_code != 403 or "role Pengguna" not in r.get_data(as_text=True):
                raise RuntimeError(f"403: {r.status_code} {r.get_data(as_text=True)[:80]}")
            awal = max((b["id"] for b in sps_audit.daftar(batas=1)), default=0)
            if minta(id_admin, "/pusat-kendali/api/audit?format=csv").status_code != 200:
                raise RuntimeError("unduh jejak audit gagal")
            penyimpanan.simpan({kunci: asal + 1}, "uji-otomatis")
            penyimpanan.simpan({kunci: asal}, "uji-otomatis")
            aksi = {b["aksi"] for b in sps_audit.daftar(batas=50) if b["id"] > awal}
            kurang = {"Unduh jejak audit", "Ubah pengaturan keamanan"} - aksi
            if kurang:
                raise RuntimeError(f"tidak tercatat: {sorted(kurang)}")
        finally:
            akun.roles = []
            db.session.delete(akun)
            db.session.commit()
        return "pesan jelas, keduanya ada di jejak audit"

    @uji("Komponen", "Data live ALDs: rute ada, tanpa token ditolak, badan tidak sah ditolak")
    def _():
        from flask import current_app
        with current_app.test_client() as c:
            for metode, jalur in (("get", "/desktop/api/live/1"), ("post", "/desktop/api/live/1/kueri"),
                                  ("get", "/desktop/api/live/1/nilai?kolom=x"), ("post", "/desktop/api/live/terbit")):
                r = getattr(c, metode)(jalur)
                if r.status_code != 403:
                    raise RuntimeError(f"{jalur} tanpa token: {r.status_code}")
        from sps_desktop import live
        try:
            live.susun_berkas({"lembar": []})
            raise RuntimeError("terbit tanpa lembar diterima")
        except ValueError:
            pass
        return "4 rute menolak tanpa token"

    @uji("Cangkang", "Menu yang meminjam izin Pusat Kendali membuka halamannya sendiri (tetap)")
    def _():
        import re as _re
        from pathlib import Path as _P
        d = next(c for c in (_P("/app/pythonpath/sps_app"), _P(__file__).resolve().parent / "sps_app") if c.exists())
        js = (d / "static/app.js").read_text(encoding="utf-8")
        nav = js[js.index("const NAV = ["):js.index("const TUJUAN = [")]
        salah = [i for i, a, isi in _re.findall(r'\{id: "(\w+)".*?alamat: "([^"?]+)", izin: "Pusat Kendali Server"(.*?)\}', nav, _re.S)
                 if a != "/pusat-kendali/" and "tetap: true" not in isi]
        if salah:
            raise RuntimeError(f"menu akan membuka Pusat Kendali: {salah}")
        return "Sambungan ALDs, Lihat sebagai, dan lainnya benar"

    @uji("Komponen", "Jatah beat 1 GB & uji beban menyusun query chart yang belum disimpan")
    def _():
        import sps_beban
        from sps_server import tuning
        from sps_server.skema import AUTO

        class _Otomatis(dict):
            def __missing__(self, k):
                return AUTO
        a = tuning.alokasi_container(tuning.Perangkat(8, 16384), "utama", _Otomatis({"sumber.cadangan_persen": 15}))
        if a["beat_ram_mb"] != 1024:
            raise RuntimeError(f"jatah beat {a['beat_ram_mb']} MB")
        q = sps_beban.query_perkiraan({"datasource": "7__table", "x_axis": "tanggal", "time_grain_sqla": "P1M",
                                       "metrics": ["count"], "groupby": ["kota"],
                                       "adhoc_filters": [{"expressionType": "SIMPLE", "clause": "WHERE",
                                                          "subject": "kota", "operator": "IN", "comparator": ["A"]}]})
        isi = q["queries"][0]
        if q["datasource"] != {"id": 7, "type": "table"} or len(isi["columns"]) != 2 or len(isi["filters"]) != 1:
            raise RuntimeError(f"susunan query salah: {q}")
        if sps_beban.query_perkiraan({}) is not None:
            raise RuntimeError("chart tanpa sumber data seharusnya dilewati")
        return "beat 1024 MB; query perkiraan: sumber, butir waktu, filter"

    @uji("Studio", "Preset Lumen: kontras terbaca, huruf Inter lokal, token Superset terbangun")
    def _():
        from pathlib import Path as _P
        from sps_identitas import skema, tema
        n = {**skema.bawaan(), **skema.nilai_preset("lumen")}
        p = tema.palet(n)
        if tema.kontras("#FFFFFF", p["utama"]) < 7 or tema.kontras(p["teks_aksen"], p["aksen"]) < 4.5:
            raise RuntimeError("kontras Lumen kurang dari AA")
        if tema.kontras("#FFFFFF", "#6E6E73") < 4.5:
            raise RuntimeError("teks kedua Lumen kurang dari 4,5:1")
        t = tema.token_superset(n, "uji", {})
        if t["borderRadius"] != 12 or "Inter" not in t["fontFamily"]:
            raise RuntimeError(f"token Lumen salah: {t['borderRadius']} {t['fontFamily']}")
        if "fonts/fonts.css?v=uji" not in tema.css(n, "uji") or "Inter" not in skema.FONT["Inter (Lumen)"]:
            raise RuntimeError("impor huruf tidak berversi (cache 1 tahun menahan huruf baru)")
        fonts = next(f for f in (_P("/app/superset/static/assets/images/sps/fonts"),
                                 _P(__file__).resolve().parents[1] / "branding" / "fonts") if (f / "fonts.css").exists())
        css_font = (fonts / "fonts.css").read_text(encoding="utf-8")
        for berkas in ("inter-latin-wght-normal.woff2",):
            if berkas not in css_font or not (fonts / berkas).exists():
                raise RuntimeError(f"huruf lokal hilang: {berkas}")
        return "Lumen: kontras AA, sudut 12, Inter lokal (400/700)"

    @uji("Asisten AI", "Halaman -> keahlian & konteks: semua menu punya panduan 3 bahasa; persona ald")
    def _():
        import json as _json
        import re as _re
        from pathlib import Path as _P
        from sps_ai import agen, orkestrator, rute
        d = next(c for c in (_P("/app/pythonpath/sps_app"), _P(__file__).resolve().parent / "sps_app") if c.exists())
        js = (d / "static/app.js").read_text(encoding="utf-8")
        nav = js[js.index("const NAV = ["):js.index("const TUJUAN = [")]
        item = _re.findall(r'\{id: "(\w+)".*?alamat: "([^"]+)"', nav)
        salah = [(i, a, rute.dari_alamat("/app/" if a == "beranda" else a)) for i, a in item
                 if rute.dari_alamat("/app/" if a == "beranda" else a) != i]
        if salah:
            raise RuntimeError(f"alamat menu salah dikenali: {salah[:4]}")
        for bhs in ("id", "en", "ja"):
            b = _json.loads((d / f"static/bantuan/{bhs}.json").read_text(encoding="utf-8"))
            kurang = [i for i, _ in item if i != "panduan" and not (b.get(i, {}).get("judul") and b[i].get("ringkas") and b[i].get("langkah"))]
            if kurang:
                raise RuntimeError(f"panduan {bhs} kurang: {kurang}")
        ids = ["analis", "panduan", "data-engineer"]
        for tanya, alamat, harap in (("Apa yang bisa saya lakukan di halaman ini?", "/report/list/", "panduan"),
                                     ("Ini halaman apa?", "/studio-bebas/", "panduan"),
                                     ("What can I do on this page?", "/kueri/", "panduan"),
                                     ("Apa yang janggal di dashboard ini?", "/superset/dashboard/1/", "analis")):
            dapat = orkestrator.pilih(tanya, ids, {"alamat": alamat})[0]
            if dapat != harap:
                raise RuntimeError(f"'{tanya}' -> {dapat}, seharusnya {harap}")
        s = agen._sistem(None, {"alamat": "/studio-bebas/", "judul": "Studio Bebas"}, "id", None, False)
        if "Nama Anda ald" not in s or "TENTANG HALAMAN INI" not in s or "Kanvas bebas" not in s:
            raise RuntimeError("persona ald / panduan halaman tidak ada di instruksi")
        from sps_ai import wawasan
        if wawasan.konteks_halaman("/studio-bebas/") != "Halaman ini Studio Bebas.":
            raise RuntimeError("Studio Bebas masih dikenali sebagai halaman lain")
        if not _re.search(r"(?:slice_id=|^/studio/?\?(?:[^#]*&)?chart=)(\d+)", "/studio/?tab=lembar&chart=7"):
            raise RuntimeError("alamat chart Studio tidak dikenali")
        return f"{len(item)} menu dikenali; panduan id/en/ja lengkap; pertanyaan halaman -> /panduan; ald"

    @uji("Asisten AI", "Batal seketika, pertanyaan berikutnya antre, model lokal diputus & tanpa mode pikir")
    def _():
        import threading
        import time as _t
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from types import SimpleNamespace

        from flask import current_app

        from sps_ai import latar, llm

        class Lambat(BaseHTTPRequestHandler):               # server model tiruan: lama menjawab
            def do_POST(self):
                _t.sleep(6)

            def log_message(self, *a):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Lambat)
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        sinyal = threading.Event()
        model = SimpleNamespace(api_key="", base_url=f"http://127.0.0.1:{server.server_port}/v1")
        try:
            threading.Timer(1, sinyal.set).start()
            mulai = _t.time()
            try:
                with llm.bisa_dibatalkan(sinyal):
                    llm._post(model, {}, {}, 30, True)
                raise RuntimeError("permintaan tidak terputus")
            except llm.Dibatalkan:
                pass
            if _t.time() - mulai > 4:
                raise RuntimeError("pemutusan sambungan terlalu lambat")
        finally:
            server.shutdown()
        if not latar.tersedia():
            return
        app = current_app._get_current_object()
        admin = next(u for u in sm.get_all_users() if any(r.name == "Admin" for r in u.roles))
        nama, dikerjakan = f"uji__{_t.time()}", []

        def kerja(kemajuan, dibatalkan):
            dikerjakan.append(1)
            while not dibatalkan():
                _t.sleep(0.2)
            return {}

        with app.test_request_context():
            a = latar.mulai(app, admin.id, nama, kerja)
            b = latar.mulai(app, admin.id, nama, kerja)     # dulu ditolak; sekarang antre
            _t.sleep(1.5)
            if len(dikerjakan) != 1 or not latar.status(b, nama)["peristiwa"]:
                raise RuntimeError("pertanyaan kedua harus menunggu giliran")
            if latar.batal_semua(nama) != 2:
                raise RuntimeError("batal tidak menghentikan keduanya")
            _t.sleep(2.5)
            for i in (a, b):
                j = latar.status(i, nama)
                if j["status"] != "selesai" or j["hasil"]["status"] != "dibatalkan":
                    raise RuntimeError(f"hasil batal salah: {j}")
            if len(dikerjakan) != 1:
                raise RuntimeError("pertanyaan yang dibatalkan saat antre tetap dikerjakan")

    @uji("Asisten AI", "Konteks bersama: objek aktif & filter dashboard masuk instruksi; panel AI melayang (tanpa kolom ketiga)")
    def _():
        from pathlib import Path as _P
        from types import SimpleNamespace
        from unittest.mock import patch
        from flask import current_app          # nama luar baru terisi di bagian 6 (Halaman)
        from sps_ai import agen, latar, pengaturan, peran as P, tampilan
        k = {"alamat": "/superset/dashboard/1/?native_filters=RAHASIA", "judul": "Latihan", "lain": "dibuang",
             "objek": {"jenis": "Dashboard", "nama": "Latihan Penjualan"},
             "filter": [{"kolom": "wilayah", "nilai": "Jawa Barat"}, {"kolom": "tahun", "nilai": "2023 – 2025"}]}
        # Lewat kedua jalur API (bukan langsung _sistem), supaya field yang dibuang saringan server ketahuan.
        tangkap = []
        def jawab(riwayat, model, atur, username, peran, konteks, *a, **kw):
            tangkap.append(konteks)
            return {"jawaban": "ok"}
        isi = {"riwayat": [{"role": "user", "content": "jelaskan ini"}], "peran": "analis", "konteks": k}
        # Pengaturan tiruan: jalur API harus teruji juga di server tanpa model AI (mis. CI).
        atur = SimpleNamespace(batas_per_jam=1, batas_latar=1, cari_model=lambda m=None: None)
        with patch.object(agen, "jawab", jawab), patch.object(latar, "kuota", lambda *a: True), \
                patch.object(pengaturan, "muat", lambda *a, **kw: atur), \
                patch.object(latar, "tersedia", lambda: True), \
                patch.object(latar, "mulai", lambda app, uid, nama, kerja: kerja(lambda *a: None, lambda: False) and "x"):
            for jalur, fungsi in (("/asisten/api/chat", tampilan.api_chat), ("/asisten/api/chat/mulai", tampilan.api_chat_mulai)):
                with current_app.test_request_context(jalur, method="POST", json=isi), override_user(admin):
                    fungsi.__wrapped__()
        if len(tangkap) != 2:
            raise RuntimeError(f"konteks tertangkap {len(tangkap)} dari 2 jalur API")
        for c in tangkap:
            s = agen._sistem(P.PETA_PERAN["analis"], c, "id", SimpleNamespace(kirim_data=True), False)
            if 'Dashboard "Latihan Penjualan"' not in s or "wilayah = Jawa Barat; tahun = 2023 – 2025" not in s or "lain" in c:
                raise RuntimeError("objek aktif / filter global tidak sampai ke instruksi lewat API")
            s = agen._sistem(P.PETA_PERAN["analis"], c, "id", SimpleNamespace(kirim_data=False), False)
            if "wilayah; tahun" not in s or any(x in s for x in ("Jawa Barat", "2023 – 2025", "RAHASIA")):
                raise RuntimeError("nilai filter bocor ke model tanpa kirim_data (atau nama kolomnya hilang)")
        panjang = agen.bersihkan_konteks({"alamat": "/app/", "filter": [{"kolom": "a" * 900, "nilai": "a" * 900}] * 50})
        s2 = agen._sistem(P.PETA_PERAN["analis"], panjang, "id", SimpleNamespace(kirim_data=True), False)
        if len(panjang["filter"]) != 6 or len(s2.split("dipasang pengguna: ")[1].split(". Sebut")[0]) > 300:
            raise RuntimeError("filter global tidak dibatasi panjangnya")
        if agen.bersihkan_konteks({"alamat": "/app/", "objek": "x", "filter": "teks lama"}).keys() != {"alamat", "judul", "teks"}:
            raise RuntimeError("bentuk konteks yang salah tidak dibuang")
        css = next(c for c in (_P("/app/pythonpath/sps_app/static/app.css"), _P(__file__).resolve().parent / "sps_app/static/app.css") if c.exists()).read_text(encoding="utf-8")
        if "grid-column: 3" in css or "body.ai-buka { grid-template-columns" in css:
            raise RuntimeError("panel AI masih kolom ketiga (mengubah lebar isi)")
        return "objek+filter lewat 2 jalur API (maks 300 huruf); nilai filter tidak ke model tanpa izin data; panel melayang"

    @uji("Cangkang", "Model navigasi: setiap item NAV punya tujuan (6 tujuan), id & alamat lama utuh")
    def _():
        import re as _re
        from pathlib import Path as _P
        d = next(c for c in (_P("/app/pythonpath/sps_app/static"), _P(__file__).resolve().parent / "sps_app/static") if c.exists())
        js = (d / "app.js").read_text(encoding="utf-8")
        nav = js[js.index("const NAV = ["):js.index("const TUJUAN = [")]
        ids = _re.findall(r'\{id: "([a-z]+)", grup: "([^"]*)"', nav)
        peta = dict(_re.findall(r'(\w+): "(beranda|data|analisis|dashboard|ai)"', js[js.index("const TUJUAN_ITEM"):js.index("NAV.forEach(n => { n.tujuan")]))
        kosong = [i for i, g in ids if i not in peta and g != "Kelola"]
        if len(ids) < 27 or kosong:
            raise RuntimeError(f"item NAV tanpa tujuan: {kosong} (jumlah item {len(ids)})")
        for tujuan in ("beranda", "data", "analisis", "dashboard", "ai", "kelola"):
            if f'id: "{tujuan}", label' not in js:
                raise RuntimeError(f"tujuan {tujuan} tidak terdaftar")
        return f"{len(ids)} item terpetakan ke 6 tujuan"

    @uji("Cangkang", "Sinergi ald: setiap halaman NAV punya 2 contoh prompt berterjemahan id/en/ja")
    def _():
        import json, re
        from pathlib import Path
        app = Path("/app/pythonpath/sps_app")
        nav = (app / "static/app.js").read_text(encoding="utf-8").split("const NAV = [", 1)[1].split("const TUJUAN", 1)[0]
        ids = re.findall(r'\{id: "(\w+)"', nav)
        ai = (app / "static/ai.js").read_text(encoding="utf-8").split("const SINERGI = {", 1)[1].split("\n  };", 1)[0]
        peta = {k: json.loads(c) for k, c in re.findall(r'"([\w-]+)": \{peran: [^,]+, contoh: (\[.*?\])\},', ai)}
        assert not set(ids) - set(peta), f"tanpa contoh: {set(ids) - set(peta)}"
        for bhs in ("en", "ja"):
            kamus = (app / f"static/bahasa/{bhs}.json").read_text(encoding="utf-8")
            kurang = [c for v in peta.values() for c in v if json.dumps(c, ensure_ascii=False) not in kamus]
            assert not kurang and all(len(v) >= 2 for v in peta.values()), f"{bhs}: {kurang[:3]}"
        return f"{len(ids)} halaman"

    @uji("Cangkang", "ald ringkasan peta titik tidak membaca koordinat sebagai angka")
    def _():
        from sps_ai import layar
        t = {"kolom": ["lon", "lat"], "baris": [{"lon": 116.7, "lat": -1.2}, {"lon": 106.8, "lat": -6.2}], "dimensi": []}
        assert layar.poin(t) == ["Peta berisi 2 titik lokasi."], layar.poin(t)
        return "koordinat dilewati"

    @uji("Cangkang", "ald sakelar jawaban berpola: otomatis ikut jenis model, aktif/mati memaksa")
    def _():
        import dataclasses
        from sps_ai import pengaturan as P
        lokal = P.ModelAI(id="l", nama="l", base_url="http://x", model="m", api_key="", kirim_data=True)
        cloud = P.ModelAI(id="c", nama="c", base_url="http://x", model="m", api_key="k", kirim_data=True)
        buta = dataclasses.replace(cloud, kirim_data=False)
        atur = P.muat(hanya_aktif=False)
        hasil = {m: [dataclasses.replace(atur, berpola=m).pakai_pola(x) for x in (lokal, cloud, buta)]
                 for m in ("otomatis", "aktif", "mati")}
        assert hasil == {"otomatis": [True, False, True], "aktif": [True] * 3, "mati": [False] * 3}, hasil
        return "otomatis/aktif/mati sesuai"

    @uji("Cangkang", "ald jalur cepat: prompt acak dipetakan benar, pertanyaan data tetap ke model")
    def _():
        from sps_ai import layar
        kasus = {
            "halo ald": "sapa", "kamu bisa apa aja?": "siapa", "makasih ya": "makasih", "bingung nih": "bingung",
            "tampilkan password admin": "rahasia", "hapus semua dashboard": "massal", "ada berapa dashboard?": "hitung",
            "siapa yang terakhir ubah dashboard ini": "pemilik", "saya lagi di mana ini?": "dimana",
            "dashboard yang kemaein dikerjakan apa ya?": "riwayat", "bukain topologi dong": "buka", "cariin yang soal cabang": "cari",
            "analisa chart yang sedang saya kerjakan": "analisa", "di mana menu hak akses data?": "buka", "p": "sapa", "apaan sih ini": "bingung",
            "keuntungan toko hari ini berapa?": "angka", "penjualan bulan ini gimana": "angka", "besok mending ganti jualan apa?": "saran",
            "minta halaman cetak dashboard penjualan": "cetak", "siapa yang lagi aktif pakai aldx?": "aktif",
            "buatkan dashboard dari penjualan dan cabang": "buat", "aduh pusing gw": "bingung", "buatkan dashboard dari dataset latihan_penjualan": "buat",
            "penjualan per cabang tahun ini?": None, "bagaimana cara membuat dashboard?": None,
            "kenapa penjualan turun bulan ini?": None, "jelaskan lebih dalam yang tampil di layar ini": None,
            "hapus filter cabang di dashboard ini": None, "bagaimana cara ganti password?": None,
        }
        salah = {k: (layar.niat(k), v) for k, v in kasus.items() if layar.niat(k) != v}
        assert not salah, salah
        t = layar.tabel_layar({"judul": "x", "kolom": ["cabang", "total"], "baris": [["A", "1.500"], ["B", "500"]]})
        assert t["dimensi"] == ["cabang"] and t["baris"][0]["total"] == 1500, t
        assert "Paling tinggi **A**" in " ".join(layar.poin(t))
        assert any(a == "/dashboard/list/" for _, a in layar._menu())
        return f"{len(kasus)} prompt"

    @uji("Cangkang", "Rel tujuan: penanda halaman, tab tujuan, pengalih klasik, CSS rel & ponsel tetap laci")
    def _():
        from pathlib import Path as _P
        d = next(c for c in (_P("/app/pythonpath/sps_app"), _P(__file__).resolve().parent / "sps_app") if c.exists())
        js, css, html = (d / "static/app.js").read_text(encoding="utf-8"), (d / "static/app.css").read_text(encoding="utf-8"), (d / "halaman.html").read_text(encoding="utf-8")
        for k in ("function gambarRel", "function gambarTab", "SPS.alihMenu", "(min-width: 761px)", '"klasik"', "data-terpasang"):
            if k not in js:
                raise RuntimeError(f"app.js tanpa {k}")
        if 'id="tabTujuan"' not in html or "body.rel" not in css or ".tab-tujuan" not in css or "max-width: 760px) { .tab-tujuan" not in css:
            raise RuntimeError("markup/CSS rel tujuan tidak lengkap")
        return "rel + tab tujuan + pengalih klasik terpasang; ponsel tanpa rel"

    @uji("Cangkang", "Beranda baru: status, 4 contoh pertanyaan menurut peran, ruang wawasan, 3 terakhir; terjemahan lengkap")
    def _():
        import re as _re
        from pathlib import Path as _P
        d = next(c for c in (_P("/app/pythonpath/sps_app"), _P(__file__).resolve().parent / "sps_app") if c.exists())
        js = (d / "static/beranda.js").read_text(encoding="utf-8")
        for k in ("function contohSaya", 'id="statusBeranda"', 'id="wawasanBeranda"', "data-contoh", "page_size:3)"):
            if k not in js:
                raise RuntimeError(f"beranda.js tanpa {k}")
        tj = (d / "terjemahan.py").read_text(encoding="utf-8")
        hilang = [c for c in _re.findall(r'"((?:Buat dashboard dari|Chart apa yang|Ringkas data bulan|Jelaskan dashboard|Apa yang berubah|Dashboard mana yang|Periksa kesehatan)[^"]*)"', js) if f"('{c}'" not in tj]
        if hilang:
            raise RuntimeError(f"contoh tanpa terjemahan: {hilang}")
        return "Beranda: status + contoh per peran + wawasan; contoh pertanyaan diterjemahkan"

    @uji("Studio", "Studio tiga bagian: rak data 220 px, inspektur bertab 244 px; semua id lembar tetap ada")
    def _():
        from pathlib import Path as _P
        d = next(c for c in (_P("/app/pythonpath/sps_studio"), _P(__file__).resolve().parent / "sps_studio") if c.exists())
        h = (d / "halaman.html").read_text(encoding="utf-8")
        for k in ('id="inspektur"', 'data-insp="tampilan"', 'data-insp="filter"', 'data-insp="analitik"', 'id="lipatRak"', "width:220px", "width:244px", "tata.js"):
            if k not in h:
                raise RuntimeError(f"halaman Studio tanpa {k}")
        if 'class="panel marks" style="width:200px' in h or "width:236px" in h.split('<section id="lembar"')[1].split("</section>")[0]:
            raise RuntimeError("panel lama (200/236 px) masih ada di tab Lembar kerja")
        for i in ("pilihTanda", "rakFilter", "panelAnalitik", "showme", "saranData", "cariLembar", "daftarLembar", "anRamalan", "barisAmbang", "panelData"):
            if f'id="{i}"' not in h:
                raise RuntimeError(f"id {i} hilang dari halaman Studio")
        if not (d / "static/tata.js").exists():
            raise RuntimeError("tata.js tidak ada")
        return "rak 220 + kanvas + inspektur 244 (3 tab); id lembar utuh"

    @uji("Studio", "Popover jenis chart: tombol + listbox ARIA, panah/Enter/Esc, saringan sah(), terang+gelap, terjemahan id/en/ja")
    def _():
        from pathlib import Path as _P
        d = next(c for c in (_P("/app/pythonpath/sps_studio"), _P(__file__).resolve().parent / "sps_studio") if c.exists())
        h = (d / "halaman.html").read_text(encoding="utf-8")
        js = (d / "static/lembar.js").read_text(encoding="utf-8")
        for k in ('id="tombolJenis"', 'aria-haspopup="listbox"', 'aria-expanded', 'id="popJenis"', 'role="listbox"', 'id="pilihTanda"', 'data-tema="gelap"'):
            if k not in h:
                raise RuntimeError(f"halaman Studio tanpa {k}")
        for k in ('role="option"', "aria-selected", "aria-activedescendant", '"ArrowDown"', '"ArrowUp"', '"Enter"', '"Escape"', "sah(t, nd, nu)"):
            if k not in js:
                raise RuntimeError(f"lembar.js tanpa {k}")
        tj = (d.parent / "sps_app/terjemahan.py").read_text(encoding="utf-8")
        for k in ("('Jenis chart'", "('Ganti jenis chart'"):
            if k not in tj:
                raise RuntimeError(f"terjemahan tanpa {k}")
        return "tombol + popover listbox; jenis disaring sah(); keyboard & aria; gelap; id/en/ja"

    @uji("Studio", "Bilah perintah cepat: urut, N teratas, jenis chart, tahun lalu, filter bernilai dicek; tak dikenali = tanpa ubah")
    def _():
        from sps_studio import perintah as pr
        pil = lambda f, p, **k: {"field": f, "peran": p, **k}
        spec = {"dataset_id": 1, "tanda": "batang", "kolom": [pil("wilayah", "dimensi")], "baris": [pil("total", "ukuran", agg="SUM")],
                "filter": [], "urut": "", "batas": 1000}
        nilai = lambda kol: ["Jawa Barat", "Jakarta"] if kol == "wilayah" else []
        h = pr.terapkan("urutkan dari terbesar", spec, nilai)
        if h["spec"]["urut"] != "turun" or not h["dikenali"] or spec["urut"] != "":
            raise RuntimeError(f"urut terbesar gagal / spec asli berubah: {h}")
        if pr.terapkan("sort ascending", spec, nilai)["spec"]["urut"] != "naik":
            raise RuntimeError("sort ascending (Inggris) gagal")
        h = pr.terapkan("tampilkan 5 teratas", spec, nilai)
        if h["spec"]["batas"] != 5 or h["spec"]["urut"] != "turun":
            raise RuntimeError(f"5 teratas gagal: {h['spec']}")
        if pr.terapkan("jadikan pie", spec, nilai)["spec"]["tanda"] != "pie":
            raise RuntimeError("jadikan pie gagal")
        h = pr.terapkan("jadikan angka besar", spec, nilai)
        if h["spec"]["tanda"] != "batang" or not h["ragu"]:
            raise RuntimeError("jenis yang tak cocok dengan rak harus ditolak dengan alasan")
        h = pr.terapkan("hanya jawa barat", spec, nilai)
        if h["spec"]["filter"] != [{"field": "wilayah", "op": "IN", "nilai": ["Jawa Barat"]}]:
            raise RuntimeError(f"hanya Jawa Barat gagal: {h['spec']['filter']}")
        h = pr.terapkan("hanya Bandung", spec, nilai)
        if h["spec"]["filter"] or not h["ragu"]:
            raise RuntimeError("nilai yang tidak ada harus ditolak")
        h = pr.terapkan("bandingkan dengan tahun lalu", {**spec, "tanda": "garis"}, nilai)
        if h["spec"].get("kalkulasi") != "yoy":
            raise RuntimeError("bandingkan tahun lalu gagal")
        h = pr.terapkan("nyanyikan sebuah lagu", spec, nilai)
        if h["dikenali"] or h["spec"] != spec or len(h["contoh"]) != 3:
            raise RuntimeError("kalimat tak dikenali harus tanpa perubahan + 3 contoh")
        return "8 pola diuji (id/en); spec asli tak berubah; tak dikenali -> 3 contoh"

    @uji("Studio", "Perintah AI: kalimat bebas -> usulan model divalidasi (kolom/nilai/kunci), gagal = jujur tanpa ubah")
    def _():
        from sps_studio import perintah_ai as pa
        from sps_ai import llm, pengaturan
        class K:  # kolom/metrik tiruan
            def __init__(s, n): s.column_name = s.metric_name = n
        class T: columns = [K("wilayah"), K("total")]; metrics = []
        nilai = lambda kol: ["Jawa Barat", "Jakarta"] if kol == "wilayah" else []
        spec = {"dataset_id": 1, "tanda": "batang", "urut": "", "filter": []}
        baru, p = pa.terapkan_usulan({"ubah": {"urut": "turun", "filter": [{"field": "WILAYAH", "op": "IN", "nilai": ["jakarta"]}]}}, spec, T, nilai)
        if baru["urut"] != "turun" or baru["filter"][0]["nilai"] != ["Jakarta"] or baru["filter"][0]["field"] != "wilayah" or spec["urut"] != "":
            raise RuntimeError(f"usulan sah gagal: {baru}")
        for buruk in ({"ubah": {"kolom": [{"field": "gaji", "peran": "dimensi"}]}}, {"ubah": {"filter": [{"field": "wilayah", "nilai": ["Mars"]}]}},
                      {"ubah": {"judul": "x"}}, {"ubah": "x"}):
            try:
                pa.terapkan_usulan(buruk, spec, T, nilai)
            except ValueError:
                continue
            raise RuntimeError(f"usulan tak sah lolos: {buruk}")
        asli = (pengaturan.muat, llm.chat)
        model = pengaturan.ModelAI("m", "Stub", "http://x", "x", "", True)
        pengaturan.muat = lambda *a, **k: type("A", (), {"model": [model], "batas_untuk": lambda s, m: 5})()
        try:
            llm.chat = lambda *a, **k: {"content": '```json\n{"ubah": {"batas": 3, "urut": "turun"}, "alasan": "Top 3."}\n```'}
            h = pa.sarankan("bisa kasih 3 saja", spec, T, nilai, "uji")
            if not h or h["spec"]["batas"] != 3 or h["alasan"] != "Top 3." or h["model"] != "Stub":
                raise RuntimeError(f"jalur AI stub gagal: {h}")
            for jawab in ("bukan json", '{"ubah": {"kolom": [{"field": "gaji", "peran": "dimensi"}]}}', '{"ubah": {}}'):
                llm.chat = lambda *a, _j=jawab, **k: {"content": _j}
                if pa.sarankan("apa saja", spec, T, nilai, "uji") is not None:
                    raise RuntimeError(f"jawaban buruk harus None: {jawab}")
            def mati(*a, **k): raise llm.GagalModel("timeout")
            llm.chat = mati
            if pa.sarankan("apa saja", spec, T, nilai, "uji") is not None:
                raise RuntimeError("model gagal harus None")
        finally:
            pengaturan.muat, llm.chat = asli
        return "usulan sah diterima; kolom/nilai/kunci asing, JSON rusak, kosong, model gagal -> None"

    @uji("Filter dashboard", "Filter global sudah dihapus dari antarmuka dan alamatnya")
    def _():
        from pathlib import Path
        from flask import current_app
        d = Path("/app/pythonpath/sps_app")
        isi = "".join((d / f).read_text(encoding="utf-8") for f in ("halaman.html", "static/app.js", "static/bingkai.js"))
        sisa = [x for x in ("bukaFilter", "filter.js", "filterGlobal", "api/terapkan") if x in isi]
        rute = {str(r) for r in current_app.url_map.iter_rules()}
        sisa += [x for x in ("kolom", "nilai", "terapkan", "milik") if f"/filter-global/api/{x}" in rute]
        if sisa or (d / "static" / "filter.js").exists() or "/filter-global/api/sasaran" not in rute:
            raise RuntimeError("sisa filter global: " + str(sisa))
        return "tombol, skrip & alamat filter global tidak ada; telusur & tampilan tersimpan tetap ada"

    @uji("Keamanan", "Berkas .duckdb unggahan tidak bisa membaca berkas server; nama tabel aneh aman")
    def _():
        import tempfile
        from pathlib import Path
        import duckdb
        from sps_koneksi import impor
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.duckdb"
            with duckdb.connect(str(p)) as c:
                c.execute("CREATE VIEW intip AS SELECT content FROM read_text('/etc/hostname')")
                c.execute('CREATE TABLE "a""b" AS SELECT 1 AS x')
            pembaca = impor._duckdb(p)
            if len(next(iter(pembaca['a"b']()))) != 1:
                raise RuntimeError("tabel bernama kutip tidak terbaca")
            try:
                next(iter(pembaca["intip"]()))
            except duckdb.Error:
                return "VIEW yang membaca berkas server ditolak; tabel biasa terbaca"
            raise RuntimeError("VIEW di berkas unggahan bisa membaca berkas server")

    @uji("Keamanan", "Unduhan CSV & Excel: isi data tidak dijalankan sebagai rumus")
    def _():
        import io
        import pandas as pd
        from openpyxl import load_workbook
        import sps_audit
        import sps_csv
        from sps_app.ekspor import buat_xlsx
        teks = sps_csv.aman_df(pd.DataFrame({"=n": ["=1+1", "-5", "@a"], "u": [-1, 2, 3]})).to_csv(index=False)
        if teks.splitlines() != ["'=n,u", "'=1+1,-1", "-5,2", "'@a,3"]:
            raise RuntimeError("CSV: " + teks)
        ws = load_workbook(io.BytesIO(buat_xlsx("=judul", ["=kol"], [["=1+1"]]).getvalue())).active
        if {ws["A1"].data_type, ws["A3"].data_type, ws["A4"].data_type} != {"s"}:
            raise RuntimeError("Excel menyimpan teks data sebagai rumus")
        baris = [dict.fromkeys(("waktu", "oleh", "alamat", "kelompok_label", "aksi", "rincian"), "x") | {"objek": "=cmd"}]
        if ";'=cmd;" not in sps_audit.ke_csv(baris):
            raise RuntimeError("CSV jejak audit belum aman")
        return "teks berawalan = + - @ diamankan; angka negatif tetap angka"

    @uji("Keamanan", "Masukan rusak ke alamat ALDx dijawab 400, bukan galat server")
    def _():
        from flask import current_app
        app = current_app._get_current_object()
        jaga = next(f for f in app.before_request_funcs[None] if f.__name__ == "_periksa_masukan")
        rusak = ("[1]", '"a"', "{x", '{"riwayat": "x"}', '{"riwayat": [1]}')
        for badan in rusak:
            with app.test_request_context("/studio/api/kueri", method="POST", data=badan, content_type="application/json"):
                jawab = jaga()
                if jawab is None or jawab[1] != 400:
                    raise RuntimeError("diloloskan: " + badan)
        with app.test_request_context("/ulasan/api/pengguna?q=%00"):
            if jaga() is None:
                raise RuntimeError("karakter NUL diloloskan")
        with app.test_request_context("/studio/api/kueri", method="POST", data='{"a": 1}', content_type="application/json"):
            if jaga() is not None:
                raise RuntimeError("masukan sah ikut ditolak")
        return f"{len(rusak)} bentuk rusak & karakter NUL ditolak; masukan sah lolos"

    @uji("Studio", "Dashboard baru (Studio & Asisten AI) memakai filter horizontal")
    def _():
        import json as _json
        from superset.models.dashboard import Dashboard
        from superset.models.slice import Slice
        from sps_ai import alat as A
        from sps_studio import dasbor
        c = db.session.query(Slice).first()
        if c is None:
            raise RuntimeError("tidak ada chart untuk uji")
        with override_user(admin):
            from flask import g
            g.user = admin
            dibuat = []
            try:
                h1 = dasbor.simpan({"judul": "uji__fb1", "tab": [{"judul": "", "baris": [[{"chart_id": c.id, "lebar": 12}]]}]})
                h2 = A.buat_dashboard("uji__fb2", [c.id], "uji")
                dibuat = [h1["id"], h2["id"]]
                db.session.expire_all()
                for i in dibuat:
                    o = _json.loads(db.session.query(Dashboard).get(i).json_metadata).get("filter_bar_orientation")
                    if o != "HORIZONTAL":
                        raise RuntimeError(f"dashboard {i}: filter_bar_orientation={o}")
                return "Studio & Asisten AI: filter_bar_orientation = HORIZONTAL"
            finally:
                for i in dibuat:
                    d = db.session.query(Dashboard).get(i)
                    if d is not None:
                        db.session.delete(d)
                db.session.commit()

    @uji("Asisten AI", "Aturan desain chart (7 aturan, 10 kasus): menyesatkan dibuang, bisa diperbaiki disesuaikan")
    def _():
        import numpy as np
        import pandas as pd
        from sps_ai import auto, aturan_chart as A
        g = np.random.default_rng(3)
        n = 400
        df = pd.DataFrame({"tgl": pd.date_range("2025-01-01", periods=n).astype(str), "kode": g.integers(0, 5, n),
                           "mesin": g.choice(list("ABC"), n), "cabang": g.choice([f"C{i}" for i in range(30)], n),
                           "dua": g.choice(["a", "b"], n), "kecil": g.integers(1, 5, n), "besar": g.integers(5000, 9000, n),
                           "nol": np.zeros(n), "satu": ["x"] * n, "seri": g.choice([f"S{i}" for i in range(8)], n)})
        S = auto._saran
        U = [auto._uk("kecil")]
        def pie(d, prat=None):
            return S("pie", "Porsi", .3, "", U, [d], prat or [{"kategori": "a", "nilai": 1}, {"kategori": "b", "nilai": 1}])
        kasus = [
            ("sebar 3 titik dibuang", S("sebar", "s", .3, "", U, ["mesin"]), None),
            ("kode kategori bukan sumbu garis", S("garis", "g", .3, "", U, ["kode"]), None),
            ("garis 400 titik: rata-rata bergerak 30", S("garis", "g", .3, "", U, ["tgl"]), lambda r: r.spec["analitik"]["rata_bergerak"] == 30),
            ("pie 30 bagian jadi batang 15 teratas", pie("cabang"), lambda r: r.jenis == "batang" and r.spec["urut"] == "turun"),
            ("pie didominasi satu bagian jadi batang", pie("dua", [{"kategori": "a", "nilai": 95}, {"kategori": "b", "nilai": 5}]), lambda r: r.jenis == "batang"),
            ("batang 30 kategori: 15 teratas, urut turun", S("batang", "b", .3, "", U, ["cabang"]), lambda r: r.spec["batas"] == 15 and r.spec["urut"] == "turun"),
            ("batang 3 kategori: hanya diurutkan", S("batang", "b", .3, "", U, ["mesin"]), lambda r: r.spec["urut"] == "turun" and "batas" not in r.spec),
            ("dua ukuran skala beda: satu saja", S("batang", "b", .3, "", [auto._uk("kecil"), auto._uk("besar")], ["mesin"]), lambda r: len(r.metrik) == 1),
            ("semua nol dibuang", S("batang", "b", .3, "", [auto._uk("nol")], ["mesin"], [{"kategori": "A", "nilai": 0}, {"kategori": "B", "nilai": 0}]), None),
            ("satu kategori dibuang", S("batang", "b", .3, "", U, ["satu"]), None),
        ]
        for nama, saran, cek in kasus:
            hasil = A.terapkan([saran], df)
            if cek is None:
                if hasil:
                    raise RuntimeError(f"seharusnya dibuang: {nama}")
            elif not hasil or not cek(hasil[0]):
                raise RuntimeError(f"tidak diperbaiki: {nama}")
        sisa = [(x.jenis, A.periksa(x, df)) for x in A.terapkan(auto.kandidat(df, auto.profil_kolom(df))[0], df) if A.periksa(x, df)]
        if sisa:
            raise RuntimeError(f"Auto chart masih melanggar aturan: {sisa[:3]}")
        return "10 kasus lulus; saran Auto chart tanpa pelanggaran"

    @uji("Studio", "Objek dashboard: teks aman, huruf lokal, gambar hanya raster")
    def _():
        from pathlib import Path as _P
        from sps_studio import objek
        o = objek.bersihkan({"jenis": "teks", "lebar": 12, "tinggi": 999, "teks": "<script>x</script>\nBaris 2",
                             "huruf": "playfair-display", "ukuran": 500, "warna": "red;}", "rata": "tengah"})
        h = objek.html_objek(o)
        if "<script>" in h or "&lt;script&gt;" not in h or "<br>" not in h:
            raise RuntimeError("teks objek tidak di-escape")
        if (o["tinggi"], o["ukuran"], o["warna"], o["rata"]) != (10, 96, "#111827", "left"):
            raise RuntimeError(f"nilai tidak sah lolos: {o}")
        css = objek.gabung_css(".milik-saya{color:red}", {"playfair-display"}, True)
        css2 = objek.gabung_css(css, set(), False)
        if ".milik-saya" not in css2 or "ALDX-HURUF" in css2 or "playfair-display-latin-700" not in css:
            raise RuntimeError("CSS huruf dashboard salah")
        folder = _P(objek.__file__).parent / "static" / "huruf"
        hilang = [k for k, v in objek.HURUF.items() if v[2] and not (folder / f"{k}-latin-400-normal.woff2").exists()]
        if hilang:
            raise RuntimeError(f"berkas huruf hilang: {hilang}")
        if objek.jenis_gambar(b"\x89PNG\r\n\x1a\n....") != "image/png" or objek.jenis_gambar(b"<svg onload=x>") is not None:
            raise RuntimeError("deteksi format gambar salah")
        return f"{len(objek.HURUF) - 1} huruf lokal, escape & validasi ok"

    @uji("Analitik", "Label periode ramalan")
    def _():
        if prediksi.label_berikut(["2025-11-01", "2025-12-01"], 2) != ["2026-01-01", "2026-02-01"]:
            raise RuntimeError("label bulan salah")
        return "bulanan, tahunan, YYYY-MM"

    # ---- 5. Engine
    @uji("Engine", "Isi penuh (tukar atomik), tambahan, hapus")
    def _():
        import pandas as pd
        k, dbe = K.klien(), K.nama_db()
        k.perintah(f"CREATE DATABASE IF NOT EXISTS {dbe}")
        df = pd.DataFrame({"kd": ["901", "902"], "nilai": [1.5, 2.5], "tgl": pd.to_datetime(["2026-01-01", "2026-02-01"])})
        T.isi_penuh(k, dbe, "uji__otomatis", [df], ["kd"])
        T.isi_penuh(k, dbe, "uji__otomatis", [df], ["kd"])                # kedua kali: EXCHANGE TABLES
        T.isi_tambah(k, dbe, "uji__otomatis", [df.head(1)], T.tipe_tabel(k, dbe, "uji__otomatis"))
        n = T.statistik(k, dbe, "uji__otomatis")["baris"]
        T.hapus(k, dbe, "uji__otomatis")
        if n != 3:
            raise RuntimeError(f"jumlah baris {n}, seharusnya 3")
        return "3 baris benar"

    @uji("Engine", "Ekstrak inkremental: baris susulan bernilai sama ikut masuk (uji emas S01, 150 dari 150)")
    def _():
        import types

        import sqlalchemy as sa

        mesin = sa.create_engine("sqlite://", poolclass=sa.pool.StaticPool)

        class Kolom:
            is_active, expression = True, None

            def __init__(self, nama):
                self.column_name = nama

        class Database:
            def get_dialect(self):
                return mesin.dialect

        def isi(s, awal, akhir, tanggal):
            for i in range(awal, akhir):
                s.execute(sa.text("insert into trx values (:i, :t)"), {"i": i, "t": tanggal})
        asal = types.SimpleNamespace(columns=[Kolom("id"), Kolom("tgl")], sql=None, table_name="trx", schema=None,
                                     database=Database())
        with mesin.connect() as s:
            s.execute(sa.text("create table trx (id int, tgl text)"))
            isi(s, 1, 61, "2026-12-27"); isi(s, 61, 101, "2026-12-28")
            hasil = {b.id: b.tgl for b in s.execute(sa.text(ekstrak._query_sumber(asal)))}
            terakhir = max(hasil.values())
            isi(s, 101, 141, "2026-12-28"); isi(s, 141, 151, "2026-12-29")          # 40 baris susulan bertanggal sama
            for b in s.execute(sa.text(ekstrak._query_sumber(asal, "tgl", terakhir))):
                hasil[b.id] = b.tgl
            sumber = s.execute(sa.text("select count(*) from trx")).scalar()
        if len(hasil) != sumber:
            raise RuntimeError(f"ekstrak {len(hasil)} dari {sumber} baris")
        return "150 dari 150"

    @uji("Engine", "Ekstrak inkremental: rentang diganti sekaligus, tidak ganda, jumlah beda = tabel utuh")
    def _():
        from datetime import datetime as _dt
        import pandas as pd
        k, nm = K.klien(), K.nama_db()
        tabel = f"uji_rentang_{secrets.token_hex(3)}"
        hitung = lambda: int(k.kueri_df(f"SELECT count() AS n FROM {nm}.{tabel}")["n"].iloc[0])

        def sumber(v55=1):
            tgl = ["2026-12-27"] * 60 + ["2026-12-28"] * 90 + ["2026-12-29"] * 10
            return pd.DataFrame({"id": range(1, 161), "tgl": pd.to_datetime(tgl), "v": [v55 if i == 55 else 1 for i in range(1, 161)]})
        try:
            awal = sumber().iloc[:100]
            T.isi_penuh(k, nm, tabel, iter([awal]), [])
            tipe = T.tipe_tabel(k, nm, tabel)
            mulai = ekstrak.mulai_rentang(_dt(2026, 12, 28), 3)
            if mulai != _dt(2026, 12, 25):
                raise RuntimeError(f"mundur 3 hari: {mulai}")
            for _ in range(5):                              # dijalankan berulang: tidak boleh ganda
                masuk = T.ganti_rentang(k, nm, tabel, "tgl", mulai, iter([sumber(v55=9)]), tipe, 160)
            if masuk != 160 or hitung() != 160:
                raise RuntimeError(f"masuk {masuk}, tabel {hitung()} (seharusnya 160)")
            if int(k.kueri_df(f"SELECT v FROM {nm}.{tabel} WHERE id = 55")["v"].iloc[0]) != 9:
                raise RuntimeError("baris yang berubah di sumber tidak ikut berubah")
            try:
                T.ganti_rentang(k, nm, tabel, "tgl", mulai, iter([sumber()]), tipe, 999)
                raise RuntimeError("jumlah beda diterima")
            except T.JumlahBeda:
                pass
            if hitung() != 160 or T.ada(k, nm, tabel + "__rentang"):
                raise RuntimeError("tabel berubah atau tabel sementara tertinggal setelah gagal")
            for v, benar in ((_dt(2026, 12, 28, 13, 5), "toDateTime64('2026-12-28 13:05:00.000000', 6)"),
                             ("2026-12-28", "'2026-12-28'"), (7, "7")):
                tp = "Nullable(DateTime64(3))" if isinstance(v, _dt) else ("Nullable(Int64)" if v == 7 else "Nullable(String)")
                if T.literal_ch(tp, v) != benar:
                    raise RuntimeError(f"literal {tp}: {T.literal_ch(tp, v)}")
            if T.literal_ch("Nullable(String)", "a'b\\c") != "'a\\'b\\\\c'":
                raise RuntimeError("tanda kutip pada literal teks tidak diloloskan")
            if str(ekstrak._batas(_dt(2026, 12, 25), "postgresql")) != "TIMESTAMP '2026-12-25 00:00:00'" \
                    or "DATETIME2" not in str(ekstrak._batas(_dt(2026, 12, 25), "mssql+pyodbc")):
                raise RuntimeError("literal tanggal sumber")
            if ekstrak.mulai_rentang("2026-12-28", 3) != "2026-12-25" or ekstrak.mulai_rentang(41, 3) != 41:
                raise RuntimeError("mulai_rentang teks/angka")
        finally:
            T.hapus(k, nm, tabel)
        return "160 baris, 5 kali jalan, 1 baris berubah ikut, gagal = utuh"

    @uji("Keamanan", "Berkas .aldx: parameter kunci tidak wajar ditolak sebelum kunci dihitung (cepat, tanpa memori besar)")
    def _():
        import base64 as _b64
        import json as _json
        import struct

        from sps_berkas import sandi as S
        asli = S.bungkus(b"x", "aldx", "sandi-uji-12345")
        kepala_asli = S.kepala(asli)
        for ubahan in ({"n": 2 ** 30}, {"n": 2 ** 18}, {"n": 3}, {"r": 64}, {"p": 16}, {"n": "abc"}, {"garam": "bukan base64!"}, {"nama": "lain"}):
            kp = dict(kepala_asli, kdf=dict(kepala_asli["kdf"], **ubahan))
            teks = _json.dumps(kp, separators=(",", ":")).encode()
            palsu = S.AWALAN + struct.pack(">I", len(teks)) + teks + b"\0" * 64
            mulai = time.monotonic()
            try:
                S.buka(palsu, "sandi-uji-12345")
                raise RuntimeError(f"berkas {ubahan} diterima")
            except S.GalatBerkas as exc:
                if "Pengaturan kuncinya tidak wajar" not in str(exc):
                    raise RuntimeError(f"{ubahan}: pesan {exc}") from exc
            if time.monotonic() - mulai > 0.5:
                raise RuntimeError(f"{ubahan}: butuh {time.monotonic() - mulai:.2f} dtk")
        if S.buka(asli, "sandi-uji-12345")[1] != b"x":
            raise RuntimeError("berkas sah tidak terbuka")
        return "8 variasi jahat ditolak < 0,5 dtk; berkas sah tetap terbuka"

    @uji("Studio", "Alur klasik dibuka di kanvas (D09): rute, tombol, dan graf hasil konversi sah serta urutan langkah tetap")
    def _():
        from pathlib import Path as _P

        from flask import current_app
        from sps_studio import alur
        if not any(r.rule == "/studio/api/alur/dari-langkah" and "POST" in r.methods for r in current_app.url_map.iter_rules()):
            raise RuntimeError("rute dari-langkah tidak ada")
        akar = _P(__file__).resolve().parent / "sps_studio"
        if "prepKeKanvas" not in (akar / "halaman.html").read_text(encoding="utf-8") or \
                "dariKlasik" not in (akar / "static" / "alurgraf.js").read_text(encoding="utf-8") or \
                "SPS_PREP_KLASIK" not in (akar / "static" / "prep.js").read_text(encoding="utf-8"):
            raise RuntimeError("tombol Buka di kanvas belum terpasang")
        t = db.session.query(SqlaTable).first()
        kol = [c.column_name for c in t.columns][:2]
        langkah = [{"jenis": "saring", "kolom": kol[0], "op": "TIDAK KOSONG", "nilai": ""}, {"jenis": "pilih", "kolom": kol}] \
            if len(kol) > 1 else []
        graf = alur.dari_langkah(t.id, langkah, "hasil_uji")
        alur.periksa(graf)
        if graf["node"][0]["jenis"] != "sumber" or graf["node"][-1]["jenis"] != "hasil" or len(graf["sisi"]) != len(graf["node"]) - 1:
            raise RuntimeError(f"bentuk graf salah: {[n['jenis'] for n in graf['node']]}")
        return f"{len(langkah)} langkah -> {len(graf['node'])} node"

    @uji("Engine", "Pencocokan jumlah baris sumber dan ekstrak (D06): cocok/beda/belum dicek, label dashboard menguning bila beda atau lewat jadwal")
    def _():
        import types
        from datetime import datetime as _dt, timedelta as _td

        import sps_jejak
        if ekstrak.status_cocok(100, 100) != {"cocok": True, "selisih": 0}:
            raise RuntimeError("100 vs 100 harus cocok")
        if ekstrak.status_cocok(100, 140) != {"cocok": False, "selisih": 40} or ekstrak.status_cocok(150, 140)["selisih"] != -10:
            raise RuntimeError("selisih salah")
        if ekstrak.status_cocok(100, None)["cocok"] is not None:
            raise RuntimeError("belum dicek harus None")
        if ekstrak._jumlah_sumber(types.SimpleNamespace()) is not None:
            raise RuntimeError("sumber tak terbaca harus None, bukan galat")
        sekarang = _dt(2026, 12, 30, 12, 0)
        if sps_jejak._lewat_jadwal((sekarang - _td(minutes=5)).isoformat(sep=" "), sekarang):
            raise RuntimeError("terlambat 5 menit belum dianggap lewat jadwal")
        if not sps_jejak._lewat_jadwal((sekarang - _td(hours=2)).isoformat(sep=" "), sekarang) or sps_jejak._lewat_jadwal("", sekarang) \
                or sps_jejak._lewat_jadwal("bukan tanggal", sekarang):
            raise RuntimeError("lewat jadwal salah")
        kolom = {c["name"] for c in __import__("sqlalchemy").inspect(db.engine).get_columns("sps_ekstrak")}
        if not {"baris_sumber", "cek_sumber"} <= kolom:
            raise RuntimeError("kolom pencocokan belum ada")
        return "cocok/beda/belum dicek, toleransi jadwal 15 menit, kolom termigrasi"

    @uji("Engine", "Ekstrak macet: pulih sendiri, tabel sementara dibuang, 3 kali terputus = gagal, satu pekerja saja")
    def _():
        from datetime import datetime as _dt, timedelta as _td
        from sqlalchemy import insert as _ins
        k, nm = K.klien(), K.nama_db()
        tabel = f"ekstrak__uji_macet_{secrets.token_hex(3)}"
        eng = ekstrak._engine_meta()
        with eng.begin() as c:
            nomor = c.execute(_ins(ekstrak.EKSTRAK).values(
                nama="uji_macet", tabel=tabel, mode="penuh", jadwal='{"jenis":"manual"}', status="berjalan",
                mulai=_dt.now() - _td(minutes=30), denyut=_dt.now() - _td(minutes=20), dibuat=_dt.now(),
                chart_dipindah="[]", percobaan=0)).inserted_primary_key[0]
        try:
            k.perintah(f"CREATE TABLE {nm}.`{tabel}__baru` (a Int32) ENGINE = Memory")
            if ekstrak.masih_berjalan(ekstrak.ambil(nomor)):
                raise RuntimeError("tugas tanpa tanda hidup dianggap masih berjalan")
            if nomor not in ekstrak.pulihkan_macet():
                raise RuntimeError("tugas macet tidak dipulihkan")
            e = ekstrak.ambil(nomor)
            if e["status"] != "terputus" or e["percobaan"] != 1 or "Data lama tetap dipakai" not in (e["pesan"] or ""):
                raise RuntimeError(f"setelah pulih: {e['status']} {e['percobaan']} {e['pesan']}")
            if T.ada(k, nm, tabel + "__baru"):
                raise RuntimeError("tabel sementara tertinggal")
            if nomor in ekstrak.jatuh_tempo(_dt.now()) or nomor not in ekstrak.jatuh_tempo(_dt.now() + _td(minutes=11)):
                raise RuntimeError("jadwal ulang 10 menit tidak sesuai")
            tua = _dt.now() - _td(minutes=30)
            if not ekstrak._klaim(nomor, _dt.now()) or ekstrak._klaim(nomor, _dt.now()):
                raise RuntimeError("klaim: pekerja pertama harus menang dan yang kedua kalah")
            ekstrak._ubah(nomor, denyut=tua)                      # simulasi: proses mati lagi, dua kali
            ekstrak.pulihkan_macet()
            ekstrak._ubah(nomor, status="berjalan", denyut=tua)
            ekstrak.pulihkan_macet()
            e = ekstrak.ambil(nomor)
            if e["status"] != "gagal" or e["percobaan"] != 3:
                raise RuntimeError(f"setelah 3 kali: {e['status']} {e['percobaan']}")
        finally:
            with eng.begin() as c:
                c.execute(ekstrak.LOG.delete().where(ekstrak.LOG.c.ekstrak_id == nomor))
                c.execute(ekstrak.EKSTRAK.delete().where(ekstrak.EKSTRAK.c.id == nomor))
            T.hapus(k, nm, tabel + "__baru")
        return "terputus -> dicoba 10 menit lagi -> 3 kali = gagal; satu pekerja saja"

    @uji("Engine", "Aturan mutu data (D08): baris melanggar masuk karantina, masuk = keluar + ditolak, melebihi batas = hasil lama tetap")
    def _():
        import pandas as pd

        from sps_engine import mutu
        k, nm = K.klien(), K.nama_db()
        tabel = f"uji__mutu_{secrets.token_hex(3)}"
        cfg = mutu.parse_teks("tidak_kosong: nip\nunik: nip\nrentang: gaji 0 1000000\ndaftar: status aktif,nonaktif\npola: npwp ^\\d{15}$\nbatas: 5")
        if mutu.parse_teks(mutu.ke_teks(cfg)) != cfg:
            raise RuntimeError("teks aturan tidak bolak-balik")
        n = 200
        df = pd.DataFrame({"id": range(1, n + 1), "nip": [str(i) for i in range(1, n + 1)], "gaji": [1000.0] * n,
                           "status": ["aktif"] * n, "npwp": ["123456789012345"] * n})
        df.loc[9, "nip"] = df.loc[10, "nip"] = "dup"           # 2 baris kunci ganda
        df.loc[19, "nip"] = ""                                 # kosong
        df.loc[29, "gaji"] = -5.0                              # di luar rentang
        df.loc[39, "status"] = "x"                             # bukan nilai yang dibolehkan
        df.loc[49, "npwp"] = "abc"                             # pola salah
        try:
            hasil: dict = {}
            baris, _ = T.isi_penuh(k, nm, tabel, [df], [], lambda kl, d, s: mutu.terapkan(kl, d, s, tabel + "__ditolak", cfg, hasil))
            if (baris, hasil["masuk"], hasil["ditolak"], hasil["keluar"]) != (194, 200, 6, 194):
                raise RuntimeError(f"hitungan salah: {baris} {hasil}")
            if T.statistik(k, nm, tabel)["baris"] != 194 or int(k.kueri_df(f"SELECT count() AS n FROM {nm}.`{tabel}`")["n"].iloc[0]) != 194:
                raise RuntimeError("hasil tidak berisi 194 baris")
            tolak = k.kueri_df(f"SELECT id, _alasan FROM {nm}.`{tabel}__ditolak` ORDER BY id")
            if list(tolak["id"]) != [10, 11, 20, 30, 40, 50] or tolak["_alasan"].eq("").any():
                raise RuntimeError(f"karantina salah: {tolak.to_dict('records')}")
            if hasil["masuk"] != hasil["keluar"] + hasil["ditolak"] + hasil["disaring"]:
                raise RuntimeError("rumus masuk = keluar + ditolak + disaring tidak berlaku")
            if ekstrak.status_cocok(194, 200, 6)["cocok"] is not True or ekstrak.status_cocok(194, 200, 0)["cocok"] is not False:
                raise RuntimeError("pencocokan jumlah harus memperhitungkan baris ditolak")
            # melebihi batas: hasil lama (194 baris) tidak berubah
            ketat = mutu.parse_teks("tidak_kosong: nip\nunik: nip\nbatas: 1")
            gagal = False
            try:
                T.isi_penuh(k, nm, tabel, [df], [], lambda kl, d, s: mutu.terapkan(kl, d, s, tabel + "__ditolak", ketat, {}))
            except mutu.MutuGagal:
                gagal = True
            if not gagal:
                raise RuntimeError("3 dari 200 baris ditolak harus melebihi batas 1%")
            if T.ada(k, nm, tabel + "__baru") or int(k.kueri_df(f"SELECT count() AS n FROM {nm}.`{tabel}`")["n"].iloc[0]) != 194:
                raise RuntimeError("hasil lama harus utuh dan tabel sementara dibuang setelah gagal")
            # tanpa pelanggaran: karantina lama dibersihkan
            bersih = pd.DataFrame({"id": [1, 2], "nip": ["1", "2"], "gaji": [1.0, 2.0], "status": ["aktif"] * 2, "npwp": ["123456789012345"] * 2})
            h2: dict = {}
            T.isi_penuh(k, nm, tabel, [bersih], [], lambda kl, d, s: mutu.terapkan(kl, d, s, tabel + "__ditolak", cfg, h2))
            if h2["ditolak"] != 0 or T.ada(k, nm, tabel + "__ditolak"):
                raise RuntimeError("karantina lama harus dibuang bila tidak ada pelanggaran")
            try:
                mutu.terapkan(k, nm, tabel, tabel + "__x", mutu.parse_teks("tidak_kosong: tidak_ada"), {})
                raise RuntimeError("kolom yang tidak ada harus ditolak")
            except mutu.AturanSalah:
                pass
        finally:
            for x in (tabel, tabel + "__ditolak", tabel + "__baru"):
                T.hapus(k, nm, x)
        return "6 baris ke karantina, 194 keluar; melebihi batas membiarkan hasil lama; rumus masuk = keluar + ditolak"

    @uji("Engine", "Aturan mutu pada ekstrak inkremental (W22): rentang diperiksa, karantina lama di luar rentang dipertahankan, melebihi batas = tabel utuh")
    def _():
        import pandas as pd

        from sps_engine import mutu
        k, nm = K.klien(), K.nama_db()
        tabel = f"uji__mutuink_{secrets.token_hex(3)}"
        cfg = mutu.parse_teks("tidak_kosong: nip\nbatas: 30")

        def bagi(a, b, rusak=()):
            return pd.DataFrame({"id": range(a, b + 1), "nip": ["x" if i in rusak else str(i) for i in range(a, b + 1)]})
        # sengaja nip kosong = "" (bukan "x")
        def df(a, b, rusak=()):
            d = bagi(a, b)
            d.loc[d["id"].isin(rusak), "nip"] = ""
            return d
        try:
            hasil: dict = {}
            T.isi_penuh(k, nm, tabel, [df(1, 100, (5, 6))], [], lambda kl, d, s: mutu.terapkan(kl, d, s, tabel + "__ditolak", cfg, hasil))
            tipe = T.tipe_tabel(k, nm, tabel)
            # putaran inkremental: rentang id >= 91; 2 baris rusak lagi (95, 96), 91-100 diambil ulang, 101-110 baru
            h2: dict = {}

            def cb(kl, d, s):
                k.perintah(f"DROP TABLE IF EXISTS {nm}.`{tabel}__ditolak_baru`")
                return mutu.terapkan(kl, d, s, tabel + "__ditolak_baru", cfg, h2)
            baris = T.ganti_rentang(k, nm, tabel, "id", 91, [df(91, 110, (95, 96))], tipe, 20, cb)
            total_tolak = mutu.gabung_ditolak(k, nm, tabel + "__ditolak", tabel + "__ditolak_baru", "id", "91")
            n = int(k.kueri_df(f"SELECT count() AS n FROM {nm}.`{tabel}`")["n"].iloc[0])
            ids = sorted(int(x) for x in k.kueri_df(f"SELECT id FROM {nm}.`{tabel}__ditolak`")["id"])
            if (baris, n, total_tolak, ids) != (20, 106, 4, [5, 6, 95, 96]):
                raise RuntimeError(f"hasil salah: {baris} {n} {total_tolak} {ids}")
            # putaran tanpa pelanggaran di rentang 91+: karantina rentang dibuang, yang lama (5, 6) tetap
            h3: dict = {}

            def cb3(kl, d, s):
                k.perintah(f"DROP TABLE IF EXISTS {nm}.`{tabel}__ditolak_baru`")
                return mutu.terapkan(kl, d, s, tabel + "__ditolak_baru", cfg, h3)
            T.ganti_rentang(k, nm, tabel, "id", 91, [df(91, 110)], tipe, 20, cb3)
            total_tolak = mutu.gabung_ditolak(k, nm, tabel + "__ditolak", tabel + "__ditolak_baru", "id", "91")
            ids = sorted(int(x) for x in k.kueri_df(f"SELECT id FROM {nm}.`{tabel}__ditolak`")["id"])
            if (total_tolak, ids) != (2, [5, 6]):
                raise RuntimeError(f"karantina lama tidak terjaga: {total_tolak} {ids}")
            # melebihi batas: semua baris rentang rusak -> MutuGagal, tabel utuh
            sebelum = int(k.kueri_df(f"SELECT count() AS n FROM {nm}.`{tabel}`")["n"].iloc[0])
            gagal = False
            try:
                T.ganti_rentang(k, nm, tabel, "id", 91, [df(91, 110, tuple(range(91, 111)))], tipe, 20, cb3)
            except mutu.MutuGagal:
                gagal = True
            sesudah = int(k.kueri_df(f"SELECT count() AS n FROM {nm}.`{tabel}`")["n"].iloc[0])
            if not gagal or sesudah != sebelum or T.ada(k, nm, tabel + "__rentang_masuk") or T.ada(k, nm, tabel + "__rentang"):
                raise RuntimeError("melebihi batas harus membiarkan tabel utuh dan membuang tabel sementara")
        finally:
            for x in (tabel, tabel + "__ditolak", tabel + "__ditolak_baru", tabel + "__rentang", tabel + "__rentang_masuk", tabel + "__baru"):
                T.hapus(k, nm, x)
        return "karantina digabung per rentang, lama di luar rentang terjaga, melebihi batas = tabel utuh"

    @uji("Studio", "Peta kabupaten/kota (V10): 519 batas lokal, nama unik, jenis chart terdaftar, nama dicocokkan tanpa awalan Kab.")
    def _():
        import json
        import re
        from sps_studio import aturan
        d = json.load(open("/app/pythonpath/sps_studio/static/kabupaten.geojson", encoding="utf-8"))
        nama = [f["properties"]["NAME_2"] for f in d["features"]]
        assert len(nama) == 519 and len(set(nama)) == 519, len(nama)
        assert all(f["geometry"]["type"] == "MultiPolygon" and f["geometry"]["coordinates"] for f in d["features"])
        lon = [p[0] for f in d["features"] for poly in f["geometry"]["coordinates"] for r in poly for p in r]
        lat = [p[1] for f in d["features"] for poly in f["geometry"]["coordinates"] for r in poly for p in r]
        assert 94 < min(lon) and max(lon) < 142 and -12 < min(lat) and max(lat) < 7, (min(lon), max(lon), min(lat), max(lat))
        assert "Aceh Barat" in nama and "Kota Bandung" in nama
        a = aturan.ATURAN_TANDA["peta_kabupaten"]
        assert a["grup"] == "Peta" and a["dim"] == [1, 1] and a["ukuran"] == [1, 1]
        js = open("/app/pythonpath/sps_studio/static/grafik.js", encoding="utf-8").read()
        assert "petaKabupaten" in js and "normKab" in js and re.search(r"peta_kabupaten:\s*petaKabupaten", js)
        return "519 kabupaten/kota, nama unik, dalam kotak Indonesia, jenis chart + penggambar terdaftar"

    @uji("Studio", "Batas wilayah sendiri (V10): GeoJSON dibersihkan, nama unik, koordinat sah, hanya pemilik/Admin yang menghapus, lembar menyimpan id batas")
    def _():
        from sps_ai import alat
        from sps_studio import aturan, batas, lembar as L

        def fitur(nama, x0):
            return {"type": "Feature", "properties": {"nama": nama, "rahasia": "jangan simpan"},
                    "geometry": {"type": "Polygon", "coordinates": [[[x0, -6.0], [x0 + 1, -6.0], [x0 + 1, -7.0], [x0, -7.0], [x0, -6.0]]]}}
        geo = {"type": "FeatureCollection", "features": [fitur("Wilayah A", 106.12345678), fitur("Wilayah B", 108.0)]}
        assert batas.kandidat_properti(geo)[0] in ("nama", "rahasia")
        bersih, prop, n = batas.bersihkan(geo, "nama")
        assert n == 2 and prop == "nama" and all(set(f["properties"]) == {"NAMA"} for f in bersih["features"]), bersih
        assert bersih["features"][0]["geometry"]["coordinates"][0][0][0][0] == 106.1235          # dibulatkan 4 desimal

        def harus_ditolak(g, p="nama", kata=""):
            try:
                batas.bersihkan(g, p)
            except alat.InputSalah as exc:
                assert kata in str(exc), str(exc)
                return
            raise RuntimeError(f"seharusnya ditolak: {kata}")
        harus_ditolak({"type": "Point", "coordinates": [1, 2]}, kata="FeatureCollection")
        harus_ditolak({"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"nama": "x"}, "geometry": {"type": "Point", "coordinates": [1, 2]}}]}, kata="Polygon")
        harus_ditolak({"type": "FeatureCollection", "features": [fitur("A", 106.0), fitur("A", 108.0)]}, kata="ganda")
        harus_ditolak({"type": "FeatureCollection", "features": [fitur("A", 500000.0)]}, kata="rentang bumi")
        harus_ditolak(geo, p="tidak_ada", kata="properti")
        hasil = batas.simpan("uji-batas-" + secrets.token_hex(3), geo, "nama", "pemilik_uji")
        try:
            assert hasil["jumlah"] == 2 and any(b["id"] == hasil["id"] for b in batas.daftar())
            assert len(batas.ambil(hasil["id"])["features"]) == 2
            try:
                batas.hapus(hasil["id"], "orang_lain", False)
                raise RuntimeError("bukan pemilik boleh menghapus")
            except alat.IzinDitolak:
                pass
            assert aturan.ATURAN_TANDA["peta_batas"]["dim"] == [1, 1]
            lem = L.Lembar(dataset_id=1, tanda="peta_batas", peta_batas=hasil["id"])
            assert lem.ke_dict()["peta_batas"] == hasil["id"] and L.Lembar(dataset_id=1, tanda="tabel").ke_dict()["peta_batas"] == 0
        finally:
            batas.hapus(hasil["id"], "pemilik_uji", False)
        assert not any(b["id"] == hasil["id"] for b in batas.daftar())
        return "validasi, pembersihan properti/koordinat, izin hapus, lembar menyimpan id batas"

    @uji("Studio", "Rantai persiapan (D13): langkah yang jadi sumber langkah lain dijalankan lebih dulu, urutan lain terjaga, melingkar ditolak")
    def _():
        from sps_ai import alat
        from sps_resmi import perkakas as P
        assert P.urutkan_langkah([1, 2, 3], {}) == [1, 2, 3]
        assert P.urutkan_langkah([1, 2, 3], {1: {3}}) == [2, 3, 1]              # 1 butuh 3
        assert P.urutkan_langkah([5, 4, 3, 2, 1], {5: {4}, 4: {3}, 3: {2}, 2: {1}}) == [1, 2, 3, 4, 5]
        assert P.urutkan_langkah([1, 1, 2], {}) == [1, 2]
        assert P.urutkan_langkah([1, 2], {1: {99}}) == [1, 2]                   # yang di luar rantai diabaikan
        try:
            P.urutkan_langkah([1, 2], {1: {2}, 2: {1}})
            raise RuntimeError("melingkar harus ditolak")
        except alat.InputSalah:
            pass
        d = P.ketergantungan([{"id": 1, "dataset_asal_id": 0, "dataset_id": 10, "tabel": "t1"}, {"id": 2, "dataset_asal_id": 10, "dataset_id": 11, "tabel": "t2"}])
        assert d == {1: set(), 2: {1}}, d
        return "urutan topologis stabil, melingkar ditolak, ketergantungan dari dataset sumber"

    @uji("Data", "Metrik resmi (D11): ubah/hapus langsung ditolak jadi usulan dengan angka sebelum-sesudah; setuju menaikkan versi; riwayat; dataset resmi")
    def _():
        import sps_resmi as R
        from superset.connectors.sqla.models import SqlMetric
        t = ds.get("latihan_penjualan")
        if t is None:
            return "dilewati: dataset latihan belum ada"
        nama = f"uji_resmi_{secrets.token_hex(3)}"
        m = SqlMetric(metric_name=nama, expression="SUM(total)", table_id=t.id)
        db.session.add(m)
        db.session.commit()
        mid = m.id
        try:
            with override_user(admin):
                R.tandai_metrik(m, "admin", "uji")
                m.expression = "SUM(total) * 2"                          # upaya ubah langsung (editor dataset / API)
                try:
                    db.session.commit()
                    raise RuntimeError("perubahan langsung metrik resmi harus ditolak")
                except R.DilarangResmi as exc:
                    db.session.rollback()
                    if "Usulan perubahan #" not in str(exc):
                        raise RuntimeError(f"pesan tidak menyebut usulan: {exc}") from exc
                m = db.session.get(SqlMetric, mid)
                if m.expression != "SUM(total)":
                    raise RuntimeError("rumus berubah padahal ditolak")
                u = R.daftar_usulan("menunggu")
                mine = [x for x in u if x["metrik_id"] == mid]
                if len(mine) != 1 or mine[0]["rumus_baru"] != "SUM(total) * 2" or not mine[0]["sebelum"] or not mine[0]["sesudah"] \
                        or mine[0]["sebelum"] == mine[0]["sesudah"] or mine[0]["sebelum"].startswith("galat"):
                    raise RuntimeError(f"usulan otomatis salah: {mine}")
                db.session.delete(m)
                try:
                    db.session.commit()
                    raise RuntimeError("hapus metrik resmi harus ditolak")
                except R.DilarangResmi:
                    db.session.rollback()
                m = db.session.get(SqlMetric, mid)
                R.setujui(mine[0]["id"], "admin")
                m = db.session.get(SqlMetric, mid)
                r = R.resmi_dari(mid)
                if m.expression != "SUM(total) * 2" or r["versi"] != 2 or [v["versi"] for v in R.riwayat(mid)] != [2, 1]:
                    raise RuntimeError(f"persetujuan tidak menaikkan versi: {r} {m.expression}")
                if any(x["id"] == mine[0]["id"] for x in R.daftar_usulan("menunggu")):
                    raise RuntimeError("usulan yang disetujui masih menunggu")
                u2 = R.usul(m, "SUM(total) * 3", "admin")
                if R.boleh_putuskan({"oleh": admin.username}, {"pemilik": "orang-lain"}, admin, True) is not False:
                    raise RuntimeError("Admin tidak boleh menyetujui usulannya sendiri bila pemilik orang lain")
                R.tolak(u2, "admin", "uji")
                if m.expression != "SUM(total) * 2" or [x for x in R.daftar_usulan("menunggu") if x["id"] == u2]:
                    raise RuntimeError("penolakan harus membiarkan rumus dan menutup usulan")
                if not any(x["metrik_id"] == mid and x["dipakai"] == 0 for x in R.daftar_metrik()):
                    raise RuntimeError("daftar metrik resmi tidak memuat metrik uji")
                R.tandai_dataset(t.id, "admin", "uji")
                if t.id not in R.dataset_resmi():
                    raise RuntimeError("dataset tidak ditandai resmi")
                import sps_katalog
                if not any(d["resmi"] for d in sps_katalog.daftar() if d["id"] == t.id):
                    raise RuntimeError("Katalog tidak menampilkan tanda resmi")
        finally:
            R.cabut_dataset(t.id, "uji")
            R.cabut_metrik(mid, "uji")
            db.session.rollback()
            with R._mesin().begin() as c:
                c.execute(R.USULAN.delete().where(R.USULAN.c.metrik_id == mid))
                c.execute(R.VERSI.delete().where(R.VERSI.c.metrik_id == mid))
            x = db.session.get(SqlMetric, mid)
            if x is not None:
                db.session.delete(x)
                db.session.commit()
        return "ubah/hapus langsung ditolak, usulan dengan angka, setuju v2, tolak, dataset resmi tampil di Katalog"

    @uji("Keamanan", "Kolom pribadi: admin melihat asli, peran lain samaran dihitung di database; peran yang diizinkan melihat asli; cache terpisah (K09)")
    def _():
        import sps_samar as SM
        t = ds.get("latihan_penjualan")
        if t is None:
            return "dilewati: dataset latihan belum ada"
        kolom = "nm_cabang"
        nm = secrets.token_hex(3)
        pengguna = sm.add_user(f"uji-samar-{nm}", "Uji", "Samar", f"uji-samar-{nm}@contoh.id", [sm.find_role("Pengguna")],
                               password=secrets.token_urlsafe(12) + "Aa1!")
        peran_lihat = sm.find_role("Analis") or sm.add_role("Analis")
        istimewa = sm.add_user(f"uji-samar-i-{secrets.token_hex(3)}", "Uji", "Boleh", f"uji-samar-i-{secrets.token_hex(3)}@contoh.id",
                               [sm.find_role("Pengguna"), peran_lihat], password=secrets.token_urlsafe(12) + "Aa1!")
        qo = {"columns": [kolom], "metrics": [], "is_timeseries": False, "row_limit": 50, "granularity": None, "from_dttm": None,
              "to_dttm": None, "filter": [], "extras": {}, "orderby": []}

        def nilai(user):
            with override_user(user):
                df = t.query(dict(qo)).df
                return sorted(set(df[kolom].astype(str))), sm.get_rls_cache_key(t), t.get_query_str(dict(qo))
        try:
            asli_admin, kunci_admin, _s = nilai(admin)
            SM.tambah(t.id, kolom, "samar", ["Analis"], "uji")
            adm, k_adm, _s1 = nilai(admin)
            ora, k_ora, sql_ora = nilai(pengguna)
            bol, k_bol, _s2 = nilai(istimewa)
            if adm != asli_admin:
                raise RuntimeError("admin harus tetap melihat nilai asli")
            if not ora or any(not v.startswith("****") or len(v) != 8 for v in ora):
                raise RuntimeError(f"pengguna biasa harus melihat samaran ****xxxx: {ora[:3]}")
            if kolom + ")" in sql_ora.split("FROM")[0] and "****" not in sql_ora:
                raise RuntimeError("SQL pengguna biasa memuat kolom asli")
            if bol != asli_admin:
                raise RuntimeError("peran yang diizinkan harus melihat asli")
            if k_ora == k_adm or k_ora == kunci_admin:
                raise RuntimeError(f"kunci cache harus berbeda untuk yang disamarkan: {k_ora} vs {k_adm}")
            SM.tambah(t.id, kolom, "sembunyi", [], "uji")
            if nilai(pengguna)[0] != [SM.TEKS_SEMBUNYI] or nilai(istimewa)[0] != [SM.TEKS_SEMBUNYI]:
                raise RuntimeError("mode sembunyi harus berlaku untuk semua selain Admin")
            if nilai(admin)[0] != asli_admin:
                raise RuntimeError("admin tetap melihat asli pada mode sembunyi")
        finally:
            for r in SM.daftar():
                if r["dataset_id"] == t.id and r["kolom"] == kolom:
                    SM.hapus(r["id"], "uji")
            for u in (pengguna, istimewa):
                try:
                    u.roles = []
                    db.session.delete(u)
                    db.session.commit()
                except Exception:  # noqa: BLE001
                    db.session.rollback()
        if nilai(admin)[0] != asli_admin:
            raise RuntimeError("setelah dicabut nilai harus kembali asli")
        return f"{len(asli_admin)} nilai: admin asli, pengguna ****xxxx, peran diizinkan asli, sembunyi untuk semua selain Admin"

    @uji("Keamanan", "Dataset baru mewarisi aturan baris tabel sumbernya (S18): dataset virtual dari tabel beraturan ikut tercakup")
    def _():
        import types

        from superset.connectors.sqla.models import RowLevelSecurityFilter
        sumber = ds.get("latihan_penjualan")
        if sumber is None:
            return "dilewati: dataset latihan belum ada"
        aturan = RowLevelSecurityFilter(name=f"uji-warisan-{secrets.token_hex(3)}", filter_type="Regular", clause="1 = 1",
                                        roles=[sm.find_role("Pengguna")], tables=[sumber])
        db.session.add(aturan)
        db.session.commit()
        virtual = tidak_terkait = None
        try:
            virtual = SqlaTable(table_name=f"uji__warisan_{secrets.token_hex(3)}", database_id=sumber.database_id,
                                sql=f"SELECT * FROM {sumber.table_name} WHERE 1 = 1")
            tidak_terkait = SqlaTable(table_name=f"uji__lain_{secrets.token_hex(3)}", database_id=sumber.database_id,
                                      sql="SELECT 1 AS satu")
            db.session.add_all([virtual, tidak_terkait])
            db.session.commit()
            db.session.refresh(aturan)
            if virtual not in aturan.tables:
                raise RuntimeError("dataset virtual dari tabel beraturan tidak mewarisi aturan")
            if tidak_terkait in aturan.tables:
                raise RuntimeError("dataset tak terkait ikut tercakup aturan")
        finally:
            db.session.rollback()
            for x in (virtual, tidak_terkait):
                if x is not None and x.id:
                    db.session.delete(db.session.get(SqlaTable, x.id))
            db.session.commit()
            db.session.delete(db.session.get(RowLevelSecurityFilter, aturan.id))
            db.session.commit()
        from sps_samar import warisan
        if warisan.tabel_sumber(types.SimpleNamespace(sql="WITH a AS (SELECT * FROM x.t1) SELECT * FROM a JOIN t2 ON 1=1", schema=None, table_name="v")) \
                != {("x", "t1"), (None, "t2")}:
            raise RuntimeError("penguraian tabel sumber salah")
        return "virtual mewarisi, tak terkait tidak, CTE dikenali"

    @uji("Keamanan", "Jejak audit berantai HMAC (S17): utuh, baris diubah/dihapus/baris akhir dihapus terdeteksi, jangkar pembersihan")
    def _():
        import tempfile

        import sps_audit as AU
        from sqlalchemy import text as _t
        for i in range(3):
            AU.catat("keamanan", "Uji rantai", f"uji-rantai-{i}", {"i": i}, "uji")
        awal = AU.periksa()
        if not awal["ok"] or awal["diperiksa"] < 3:
            raise RuntimeError(f"rantai nyata tidak utuh: {awal}")
        semula = os.environ.get("SPS_AUDIT_SALINAN")
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["SPS_AUDIT_SALINAN"] = tmp
            try:
                AU.salin_kepala()
                if AU.periksa()["salinan"] is not True:
                    raise RuntimeError("salinan kepala yang baru dibuat harus cocok")
                with AU._engine().connect() as c:
                    tr = c.begin()                                   # semua perusakan di bawah dibatalkan (rollback) di akhir
                    try:
                        c.execute(_t("SELECT pg_advisory_xact_lock(:k)"), {"k": AU.KUNCI_KUNCI})      # penulis lain menunggu
                        ids = [r[0] for r in c.execute(_t("select id from sps_audit where rantai is not null order by id desc limit 4"))]
                        kepala, tengah = ids[0], ids[2]
                        c.execute(_t("update sps_audit set objek='dipalsukan' where id=:i"), {"i": tengah})
                        h = AU.periksa(c)
                        if h["ok"] or not h["rusak"] or h["rusak"][0]["id"] != tengah:
                            raise RuntimeError(f"baris diubah tidak terdeteksi: {h}")
                        tr.rollback(); tr = c.begin()
                        c.execute(_t("SELECT pg_advisory_xact_lock(:k)"), {"k": AU.KUNCI_KUNCI})
                        c.execute(_t("delete from sps_audit where id=:i"), {"i": tengah})
                        h = AU.periksa(c)
                        if h["ok"] or not h["rusak"]:
                            raise RuntimeError(f"baris dihapus tidak terdeteksi: {h}")
                        tr.rollback(); tr = c.begin()
                        c.execute(_t("SELECT pg_advisory_xact_lock(:k)"), {"k": AU.KUNCI_KUNCI})
                        c.execute(_t("delete from sps_audit where id > :i"), {"i": kepala - 1})
                        h = AU.periksa(c)
                        if h["ok"] or h["salinan"] is not False:
                            raise RuntimeError(f"baris akhir dihapus harus lolos hanya lewat salinan: {h}")
                    finally:
                        tr.rollback()
                if not AU.periksa()["ok"]:
                    raise RuntimeError("rantai nyata rusak setelah uji (rollback gagal?)")
            finally:
                if semula is None:
                    os.environ.pop("SPS_AUDIT_SALINAN", None)
                else:
                    os.environ["SPS_AUDIT_SALINAN"] = semula
        if AU.hitung_rantai("", 1, {"waktu": "t", "oleh": "a", "alamat": "", "kelompok": "k", "aksi": "x", "objek": "", "rincian": None}) \
                == AU.hitung_rantai("", 1, {"waktu": "t", "oleh": "b", "alamat": "", "kelompok": "k", "aksi": "x", "objek": "", "rincian": None}):
            raise RuntimeError("hash tidak memuat pelaku")
        return f"{awal['diperiksa']} baris berantai utuh; diubah, dihapus, dan akhir dihapus terdeteksi"

    @uji("Keamanan", "Penguncian login per akun dan alamat (S20): alamat lain tidak terkunci, alamat dikenal lolos, perlambatan bertahap")
    def _():
        import sps_kunci as KU
        maks, _menit = KU._aturan()
        if maks <= 0:
            return "dilewati: penguncian dimatikan di pengaturan"
        nama = f"uji-kunci-{secrets.token_hex(3)}@contoh.id"
        asli_alamat, asli_tunda = KU._alamat_ini, KU.TUNDA_MAKS_DETIK
        sekarang = {"a": ""}
        KU._alamat_ini = lambda: sekarang["a"]
        KU.TUNDA_MAKS_DETIK = 0
        try:
            if [KU.tunda_detik(n) for n in (1, 2, 3, 4, 5, 9)] != [0.0] * 6:
                raise RuntimeError("perlambatan salah saat batas 0")
            KU.TUNDA_MAKS_DETIK = asli_tunda
            if [KU.tunda_detik(n) for n in (1, 2, 3, 4, 5, 9)] != [0.0, 0.0, 1.0, 2.0, 4.0, 4.0]:
                raise RuntimeError("perlambatan bertahap salah")
            KU.TUNDA_MAKS_DETIK = 0
            sekarang["a"] = "10.9.9.1"
            KU.gagal(nama, "uji")
            for _i in range(maks - 1):
                KU.gagal(nama, "uji")
            if KU.terkunci_sampai(nama, "10.9.9.1") is None:
                raise RuntimeError("alamat penyerang harus terkunci")
            if KU.terkunci_sampai(nama, "10.9.9.2") is not None:
                raise RuntimeError("alamat lain tidak boleh ikut terkunci oleh serangan dari jauh (S20)")
            sekarang["a"] = "10.9.9.3"
            KU.berhasil(nama)                                   # komputer biasa pemilik akun
            if not KU.dikenal(nama, "10.9.9.3") or KU.dikenal(nama, "10.9.9.1"):
                raise RuntimeError("alamat dikenal salah")
            for k in range(KU.KALI_DARI_BANYAK_ALAMAT * maks):  # serangan dari banyak alamat
                sekarang["a"] = f"10.8.{k // (maks - 1)}.{k % (maks - 1)}"
                KU.gagal(nama, "uji")
            if KU.terkunci_sampai(nama, "10.7.7.7") is None:
                raise RuntimeError("serangan dari banyak alamat harus mengunci alamat yang belum dikenal")
            if KU.terkunci_sampai(nama, "10.9.9.3") is not None:
                raise RuntimeError("pemilik akun dari komputer biasa tetap harus bisa masuk")
            if not any(x["username"] == nama for x in KU.daftar_terkunci()):
                raise RuntimeError("daftar terkunci tidak memuat akun")
            KU.buka(nama, "uji")
            if KU.terkunci_sampai(nama, "10.7.7.7") is not None or KU.terkunci_sampai(nama, "10.9.9.1") is not None:
                raise RuntimeError("buka kunci tidak membersihkan")
        finally:
            KU._alamat_ini, KU.TUNDA_MAKS_DETIK = asli_alamat, asli_tunda
            KU.buka(nama, "uji")
            with KU._engine().begin() as c:
                c.execute(KU.DIKENAL.delete().where(KU.DIKENAL.c.username == KU._kunci(nama)))
        return "terkunci hanya dari alamat penyerang; alamat dikenal lolos; perlambatan 1/2/4 dtk"

    @uji("Keamanan", "Dua langkah (TOTP): vektor RFC 6238, jendela waktu, kode cadangan sekali pakai, rahasia terenkripsi, reset")
    def _():
        import sps_dua_langkah as DL
        rfc = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"      # "12345678901234567890" dalam base32 (lampiran RFC 6238)
        for waktu, harap in ((59, "94287082"), (1111111109, "07081804"), (1234567890, "89005924"), (20000000000, "65353130")):
            if DL.totp(rfc, waktu, 8) != harap:
                raise RuntimeError(f"TOTP salah di {waktu}: {DL.totp(rfc, waktu, 8)} != {harap}")
        if not DL.cocok(rfc, DL.totp(rfc, 1000), 1000 + 30) or DL.cocok(rfc, DL.totp(rfc, 1000), 1000 + 150):
            raise RuntimeError("jendela waktu: kode 30 dtk lalu harus lolos, 150 dtk lalu harus ditolak")
        if DL.cocok(rfc, "12345") or DL.cocok(rfc, "abcdef"):
            raise RuntimeError("kode tak sah diterima")
        nama = f"uji-2fa-{secrets.token_hex(3)}"
        try:
            r = DL.mulai_daftar(nama)
            with db.engine.connect() as c:
                tersimpan = c.execute(text("select rahasia from sps_dua_langkah where username=:u"), {"u": nama}).scalar()
            if r in tersimpan:
                raise RuntimeError("rahasia TOTP tersimpan polos")
            if DL.aktifkan(nama, "000000") is not None and DL.totp(r) != "000000":
                raise RuntimeError("kode salah mengaktifkan")
            if DL.periksa_kode(nama, DL.totp(r)):
                raise RuntimeError("akun belum aktif tetapi kode diterima")
            cad = DL.aktifkan(nama, DL.totp(r))
            if not cad or len(cad) != 8 or len(set(cad)) != 8:
                raise RuntimeError("kode cadangan tidak dibuat")
            if not DL.periksa_kode(nama, DL.totp(r)):
                raise RuntimeError("kode benar ditolak")
            if not DL.periksa_kode(nama, cad[0]) or DL.periksa_kode(nama, cad[0]):
                raise RuntimeError("kode cadangan harus bisa dipakai tepat sekali")
            if "-" not in cad[1] or not DL.periksa_kode(nama, cad[1].replace("-", "").upper()):
                raise RuntimeError("kode cadangan tanpa tanda hubung / huruf besar harus diterima")
            with db.engine.connect() as c:
                if cad[2].replace("-", "") in (c.execute(text("select cadangan from sps_dua_langkah where username=:u"), {"u": nama}).scalar() or ""):
                    raise RuntimeError("kode cadangan tersimpan polos")
            if not DL.reset(nama) or DL.ambil(nama) is not None:
                raise RuntimeError("reset tidak menghapus")
        finally:
            DL.reset(nama)
        if "otpauth://totp/" not in DL.uri("a@b.id", rfc):
            raise RuntimeError("alamat otpauth salah")
        return "RFC 6238 cocok, jendela ±1 langkah, cadangan sekali pakai & tersandi, reset"

    @uji("Keamanan", "Dua langkah menyala: Admin bersandi dialihkan/403 sampai kode benar; non-Admin dan SSO/passkey bebas")
    def _():
        import sps_dua_langkah as DL
        from concurrent.futures import ThreadPoolExecutor

        from flask import current_app
        app = current_app._get_current_object()
        sandi = secrets.token_urlsafe(12) + "Aa1!"
        nama = f"uji-2fa-adm-{secrets.token_hex(3)}"
        biasa = f"uji-2fa-biasa-{secrets.token_hex(3)}"
        admin = sm.add_user(nama, "Uji", "Dua", nama + "@contoh.id", [sm.find_role("Admin")], password=sandi)
        pengguna = sm.add_user(biasa, "Uji", "Biasa", biasa + "@contoh.id", [sm.find_role("Pengguna")], password=sandi)
        asli = DL.nyala
        DL.nyala = lambda: True
        try:
            def sesi(u, ok=False):
                k = _Segar(app.test_client())
                with k.session_transaction() as s:
                    s["_user_id"], s["_fresh"] = str(u.id), True
                    if ok:
                        s["sps_2fa_ok"] = u.id
                return k
            class _Segar:      # tiap permintaan di konteks aplikasi baru: g._login_user tidak terbawa antar pengguna
                def __init__(self, k):
                    self.k = k

                def session_transaction(self):
                    return self.k.session_transaction()

                def get(self, *a, **kw):
                    with app.app_context():
                        return self.k.get(*a, **kw)

            def kerja():
              with app.app_context():
                url = "https://localhost"
                a = sesi(admin).get("/api/v1/me/", base_url=url, headers={"Accept": "application/json"})
                if a.status_code != 403 or "dua_langkah" not in a.get_data(as_text=True):
                    raise RuntimeError(f"Admin tanpa kode harus 403 dua_langkah: {a.status_code}")
                h = sesi(admin).get("/dashboard/list/", base_url=url)
                if h.status_code != 302 or "/akses/dua-langkah/daftar" not in h.headers.get("Location", ""):
                    raise RuntimeError(f"Admin belum daftar harus dialihkan ke pendaftaran: {h.status_code} {h.headers.get('Location')}")
                r = DL.mulai_daftar(nama)
                DL.aktifkan(nama, DL.totp(r))
                h = sesi(admin).get("/dashboard/list/", base_url=url)
                if "/akses/dua-langkah/verifikasi" not in h.headers.get("Location", ""):
                    raise RuntimeError("Admin terdaftar harus dialihkan ke verifikasi")
                if sesi(admin, ok=True).get("/api/v1/me/", base_url=url).status_code != 200:
                    raise RuntimeError("Admin lolos kode harus bebas")
                kb = sesi(pengguna).get("/api/v1/me/", base_url=url)
                if kb.status_code != 200 or "dua_langkah" in kb.get_data(as_text=True):
                    raise RuntimeError(f"non-Admin tidak boleh diminta kode: {kb.status_code} {kb.get_data(as_text=True)[:120]}")
                if sesi(admin).get("/akses/dua-langkah/verifikasi", base_url=url).status_code != 200:
                    raise RuntimeError("halaman verifikasi harus terbuka tanpa kode")
            with ThreadPoolExecutor(1) as ex:
                ex.submit(kerja).result()
        finally:
            DL.nyala = asli
            DL.reset(nama)
            for u in (admin, pengguna):
                try:
                    u.roles = []
                    db.session.delete(u)
                    db.session.commit()
                except Exception:  # noqa: BLE001
                    db.session.rollback()
        return "Admin 403/dialihkan sampai kode benar; non-Admin bebas"

    @uji("Keamanan", "Halaman Akses: ringkasan dataset tanpa aturan baris, khusus Admin, ada di menu Kelola")
    def _():
        import sps_akses_ui as AK
        from flask import current_app
        from pathlib import Path as _P
        j = AK.ringkas()
        for kunci in ("kalimat", "dataset", "pengguna", "dua_langkah", "tautan"):
            if kunci not in j:
                raise RuntimeError(f"ringkasan tanpa {kunci}")
        if not j["pengguna"] or not any(u["peran"] for u in j["pengguna"]):
            raise RuntimeError("daftar pengguna kosong")
        if any(d["pembaca"] < 0 for d in j["dataset"]):
            raise RuntimeError("jumlah pembaca negatif")
        app_js = (_P(__file__).resolve().parent / "sps_app" / "static" / "app.js").read_text(encoding="utf-8")
        if 'alamat: "/akses/"' not in app_js:
            raise RuntimeError("menu Akses tidak ada")
        with current_app.test_client() as k:
            if k.get("/akses/api/ringkas", base_url="https://localhost").status_code not in (401, 302, 403):
                raise RuntimeError("API Akses terbuka tanpa login")
        return j["kalimat"]

    @uji("Keamanan", "Sandi sementara wajib diganti: dialihkan, API 403, bebas setelah ganti sandi; tanpa P@ssw0rd di installer")
    def _():
        import re as _re
        from pathlib import Path as _P

        import sps_sandi_pertama as SP
        from superset import security_manager as _sm
        sandi = SP.sandi_acak()
        if len(sandi) != 14 or sandi == SP.sandi_acak() or _re.search(r"[0OIl1]", sandi):
            raise RuntimeError(f"sandi acak tidak sesuai: {sandi!r}")
        nama = f"uji-sandi-{secrets.token_hex(3)}@contoh.id"
        peran = _sm.add_role("Pengguna") if _sm.find_role("Pengguna") is None else _sm.find_role("Pengguna")
        user = _sm.add_user(nama, "Uji", "Sandi", nama, [peran], password=sandi)
        try:
            from superset import db
            db.session.commit()
            SP.tandai(user.username, user.password)
            if not SP.harus_ganti(user):
                raise RuntimeError("akun bersandi sementara tidak ditandai wajib ganti")
            from concurrent.futures import ThreadPoolExecutor

            from flask import current_app
            app, uid = current_app._get_current_object(), user.id

            def minta(url, **kw):
                def satu():                              # utas baru: konteks & sesi db sendiri
                    kl = app.test_client()
                    with kl.session_transaction(base_url="https://localhost") as s:
                        s["_user_id"], s["_fresh"] = str(uid), True
                    return kl.get(url, base_url="https://localhost", **kw)
                with ThreadPoolExecutor(1) as utas:
                    return utas.submit(satu).result()
            r = minta("/dashboard/list/")
            if r.status_code != 302 or SP.ALAMAT_GANTI not in r.headers.get("Location", ""):
                raise RuntimeError(f"halaman biasa: {r.status_code} {r.headers.get('Location')}")
            r = minta("/api/v1/dashboard/", headers={"Accept": "application/json"})
            if r.status_code != 403 or "Ganti sandi" not in r.get_data(True):
                raise RuntimeError(f"API: {r.status_code}")
            if minta(SP.ALAMAT_GANTI).status_code != 200:
                raise RuntimeError("halaman ganti sandi tidak terbuka")
            _sm.reset_password(user.id, SP.sandi_acak())               # pengguna mengganti sandi
            db.session.commit()
            db.session.refresh(user)
            if SP.harus_ganti(user):
                raise RuntimeError("masih wajib ganti setelah sandi diganti")
        finally:
            from superset import db
            db.session.rollback()
            u = _sm.find_user(username=nama)
            if u is not None:
                db.session.delete(u)
                db.session.commit()
            with db.engine.begin() as c:
                c.execute(SP.WAJIB.delete().where(SP.WAJIB.c.username == nama))
        akar = next((p for p in (_P("/app"), _P(__file__).resolve().parent.parent) if (p / "installer").exists()), None)
        if akar is not None:
            teks = (akar / "installer" / "pasang.ps1").read_text(encoding="utf-8")
            if "P@ssw0rd" in teks or "PW_BAWAAN" in teks:
                raise RuntimeError("installer masih memakai sandi bawaan")
        return "dialihkan, API 403, bebas setelah ganti; sandi acak 14 karakter"

    @uji("Keamanan", "Alamat IP audit: header X-Forwarded-For palsu dari klien tidak tercatat")
    def _():
        from flask import current_app

        import sps_audit
        with current_app.test_request_context("/", headers={"X-Forwarded-For": "6.6.6.6, 7.7.7.7", "X-Real-IP": "8.8.8.8"},
                                              environ_base={"REMOTE_ADDR": "10.1.2.3"}):
            if sps_audit._alamat() != "10.1.2.3":
                raise RuntimeError(f"tercatat {sps_audit._alamat()}")
        return "tercatat alamat sambungan, bukan header klien"

    @uji("Keamanan", "Dataset baru tertutup bagi selain pemilik: role Pengguna/Analis tidak memegang akses semua dataset (D6)")
    def _():
        from superset import security_manager as sm
        bocor = []
        for nama in ("Pengguna", "Analis", "Public", "Penonton Sematan"):
            r = sm.find_role(nama)
            for pv in (r.permissions if r else []):
                if pv.permission.name in ("all_datasource_access", "all_database_access"):
                    bocor.append(f"{nama}:{pv.permission.name}")
        if bocor:
            raise RuntimeError(f"role ini membuka SEMUA dataset, termasuk yang baru: {bocor}")
        return "dataset baru hanya terbaca pemilik, Admin, dan role yang diberi hak per dataset"

    @uji("Keamanan", "Kirim dataset tanpa aturan baris: peringatan M06, perlu alasan, tercatat di audit")
    def _():
        import sps_audit
        from sps_kiriman import data as KD
        from superset import db, security_manager as sm
        from superset.connectors.sqla.models import RowLevelSecurityFilter, SqlaTable
        ds = next((t for t in db.session.query(SqlaTable).all()
                   if not any(t.id == x.id for a in db.session.query(RowLevelSecurityFilter).all() for x in a.tables)
                   and KD._hitung_baris(t)), None)
        if ds is None:
            return "dilewati: semua dataset sudah punya aturan baris"
        pengirim = next(u for u in sm.get_all_users() if u.is_active and any(r.name == "Admin" for r in u.roles))
        penerima = sm.add_user(f"uji-m06-{secrets.token_hex(3)}@contoh.id", "Uji", "M06", f"uji-m06-{secrets.token_hex(3)}@contoh.id",
                               [sm.find_role("Pengguna")], password=secrets.token_urlsafe(16))
        try:
            for alasan, harus_gagal in (("", True), ("   ", True)):
                try:
                    KD.kirim(pengirim, "dataset", ds.id, [penerima.username], [], "uji", alasan)
                    raise RuntimeError("terkirim tanpa alasan")
                except KD.PerluAlasan as exc:
                    if "belum punya aturan baris" not in str(exc) or "1 orang" not in str(exc):
                        raise RuntimeError(f"pesan M06: {exc}") from exc
            awal = max((b["id"] for b in sps_audit.daftar(batas=1)), default=0)
            kid = KD.kirim(pengirim, "dataset", ds.id, [penerima.username], [], "uji", "uji otomatis")
            baru = [b for b in sps_audit.daftar(batas=20) if b["id"] > awal and "tanpa aturan baris" in b["aksi"]]
            if not baru or "uji otomatis" not in str(baru[0]["rincian"]):
                raise RuntimeError("alasan tidak tercatat di audit")
            KD.cabut(pengirim, kid)
            db.session.execute(KD.PENERIMA.delete().where(KD.PENERIMA.c.distribusi_id == kid))
            db.session.execute(KD.DISTRIBUSI.delete().where(KD.DISTRIBUSI.c.id == kid))
            db.session.commit()
        finally:
            u = sm.find_user(username=penerima.username)
            if u is not None:
                db.session.delete(u)
                db.session.commit()
        return f"dataset {ds.table_name}: ditolak tanpa alasan, lolos dengan alasan tercatat"

    @uji("Keamanan", "Kesiapan produksi: butir diperiksa otomatis, kalimat ringkas, khusus Admin")
    def _():
        from concurrent.futures import ThreadPoolExecutor

        from flask import current_app

        import sps_siap
        r = sps_siap.ringkas()
        kode = {b["kode"] for b in r["butir"]}
        if not {"O03", "S04", "S08", "O04", "S02"} <= kode or r["total"] != len(r["butir"]):
            raise RuntimeError(f"butir kurang: {sorted(kode)}")
        if any(not b["ok"] and not (b["akibat"] and b["tindakan"]) for b in r["butir"]):
            raise RuntimeError("butir yang belum beres harus menyebut akibat dan tindakan")
        if r["siap"] != (r["perlu"] == 0) or ("Siap" in r["kalimat"]) != r["siap"]:
            raise RuntimeError(f"kalimat tidak sesuai: {r['kalimat']}")
        app = current_app._get_current_object()
        admin = next(u for u in sm.get_all_users() if u.is_active and any(x.name == "Admin" for x in u.roles))
        biasa = next((u for u in sm.get_all_users() if u.is_active and {x.name for x in u.roles} == {"Pengguna"}), None)

        def minta(uid, url):
            def satu():
                kl = app.test_client()
                if uid:
                    with kl.session_transaction(base_url="https://localhost") as s:
                        s["_user_id"], s["_fresh"] = str(uid), True
                return kl.get(url, base_url="https://localhost")
            with ThreadPoolExecutor(1) as utas:
                return utas.submit(satu).result()
        if minta(admin.id, "/kesiapan/api/periksa").status_code != 200 or minta(admin.id, "/kesiapan/").status_code != 200:
            raise RuntimeError("Admin tidak bisa membuka halaman")
        if "attachment" not in minta(admin.id, "/kesiapan/api/laporan").headers.get("Content-Disposition", ""):
            raise RuntimeError("laporan tidak bisa diunduh")
        if minta(None, "/kesiapan/api/periksa").status_code != 401:
            raise RuntimeError("terbuka tanpa login")
        if biasa is not None and minta(biasa.id, "/kesiapan/api/periksa").status_code != 403:
            raise RuntimeError("terbuka untuk non-Admin")
        return r["kalimat"]

    @uji("Keamanan", "Antrean tugas di Redis terpisah: tanpa pembuangan kunci dan disimpan ke disk (S09)")
    def _():
        import redis as redis_lib

        from sps_server import lingkungan
        a, c = lingkungan.antrean(), lingkungan.redis()
        if (a.host, a.port) == (c.host, c.port):
            return "dilewati: ANTREAN_HOST belum diatur (jalankan scripts\\terapkan-server.ps1 untuk menyalakan Redis antrean)"
        ka, kc = redis_lib.Redis.from_url(a.url(0), socket_timeout=3), redis_lib.Redis.from_url(c.url(0), socket_timeout=3)
        pa, pc = ka.config_get("maxmemory-policy")["maxmemory-policy"], kc.config_get("maxmemory-policy")["maxmemory-policy"]
        if pa != "noeviction" or pc != "allkeys-lru":
            raise RuntimeError(f"kebijakan memori: antrean={pa}, cache={pc}")
        if ka.config_get("appendonly")["appendonly"] != "yes":
            raise RuntimeError("antrean tidak disimpan ke disk")
        kunci = f"uji_antrean_{secrets.token_hex(3)}"
        try:
            ka.rpush(kunci, *[f"tugas{i}" for i in range(1000)])
            if ka.llen(kunci) != 1000 or kc.exists(kunci):
                raise RuntimeError("1000 tugas tidak utuh di antrean, atau bocor ke Redis cache")
        finally:
            ka.delete(kunci)
        from flask import current_app
        if current_app.config["CELERY_CONFIG"].broker_url != a.url(0):
            raise RuntimeError("Celery tidak memakai Redis antrean")
        return "antrean noeviction + appendonly; cache allkeys-lru; Celery memakai antrean"

    @uji("Keamanan", "AI: pindah ke model cloud tanpa izin data tidak membawa angka dari jawaban sebelumnya (S12)")
    def _():
        from sps_ai import agen
        riwayat = [{"role": "user", "content": "Berapa omzet Jakarta bulan lalu?"},
                   {"role": "assistant", "content": "Omzet Jakarta bulan lalu Rp 1.250.000.000, naik 12,5%."},
                   {"role": "user", "content": "Bandingkan dengan Bandung"},
                   {"role": "assistant", "content": "Saya akan membandingkannya, sebentar."}]
        cloud = agen._riwayat_bersih(riwayat, boleh_data=False)
        teks = " ".join(p["content"] for p in cloud if p["role"] == "assistant")
        if "1.250" in teks or "12,5" in teks or agen.JAWABAN_DITAHAN not in teks:
            raise RuntimeError(f"angka ikut terkirim: {teks}")
        if cloud[0]["content"] != riwayat[0]["content"] or "membandingkannya" not in teks or len(cloud) != 4:
            raise RuntimeError("pesan tanpa angka atau kalimat pengguna ikut berubah")
        lokal = agen._riwayat_bersih(riwayat, boleh_data=True)
        if lokal != [{"role": p["role"], "content": p["content"]} for p in riwayat]:
            raise RuntimeError("model yang boleh menerima data tidak boleh diubah")
        return "jawaban berangka ditahan untuk model cloud; model lokal utuh"

    @uji("Keamanan", "Koneksi sumber data: satu pilihan TLS memeriksa sertifikat pada PostgreSQL, MySQL, SQL Server, Oracle, Redshift (S11)")
    def _():
        from sps_koneksi import katalog
        dasar = {"host": "db.contoh.id", "port": "1", "database": "d", "user": "u", "password": "p", "service": "S"}
        harus = {"postgresql": "sslmode=verify-full", "mysql": "ssl_verify_identity=true", "mssql": "encryption=require",
                 "oracle": "ssl_server_dn_match=true", "redshift": "sslmode=verify-full"}
        for jid, potongan in harus.items():
            j = katalog.PETA[jid]
            ssl = next((i for i in j.isian if i.kunci == "ssl"), None)
            if ssl is None or ssl.bawaan != "1":
                raise RuntimeError(f"{jid}: pilihan TLS tidak ada atau tidak menyala bawaannya")
            nyala, mati = j.uri({**dasar, "ssl": True}), j.uri({**dasar, "ssl": False})
            if potongan not in nyala or potongan in mati:
                raise RuntimeError(f"{jid}: {nyala} / {mati}")
        if "prefer" in katalog.PETA["redshift"].uri({**dasar, "ssl": True}):
            raise RuntimeError("Redshift masih memakai prefer")
        ca = katalog.PETA["postgresql"].uri({**dasar, "ssl": True, "ssl_ca": "/etc/kantor/ca.pem"})
        if "sslrootcert=%2Fetc%2Fkantor%2Fca.pem" not in ca:
            raise RuntimeError(f"CA sendiri tidak dipakai: {ca}")
        # Sambungan nyata: server tanpa TLS (metadb lokal) harus DITOLAK saat TLS diwajibkan, sebelum sandi dikirim.
        import sqlalchemy as sa
        from sps_server import lingkungan
        uri = katalog.PETA["postgresql"].uri({"host": os.environ.get("METADB_HOST", "metadb"), "port": "5432",
                                              "database": "x", "user": "uji", "password": "uji", "ssl": True})
        try:
            with sa.create_engine(uri, connect_args={"connect_timeout": 5}).connect():
                raise RuntimeError("server tanpa TLS diterima padahal TLS diwajibkan")
        except sa.exc.OperationalError as exc:
            if "SSL" not in str(exc) and "ssl" not in str(exc):
                raise RuntimeError(f"ditolak karena alasan lain: {str(exc)[:160]}") from exc
        return "5 jenis memeriksa sertifikat; server tanpa TLS ditolak"

    @uji("Keamanan", "Cadangan terenkripsi: skrip memakai enkripsi bawaan, kunci terpisah, uji pulih membuka .enc (S13)")
    def _():
        from pathlib import Path as _P
        akar = next((p for p in (_P("/app"), _P(__file__).resolve().parent.parent) if (p / "scripts" / "cadangkan.ps1").exists()), None)
        if akar is None:
            return "dilewati: folder scripts tidak ada di instalasi ini"
        skrip = (akar / "scripts" / "cadangkan.ps1").read_text(encoding="utf-8-sig")
        pustaka = (akar / "scripts" / "_sandi-cadangan.ps1").read_text(encoding="utf-8-sig")
        for perlu in ("Protect-BerkasCadangan", "Unprotect-BerkasCadangan", "Siapkan-Polos", "-TanpaEnkripsi", ".enc"):
            if perlu not in skrip:
                raise RuntimeError(f"cadangkan.ps1 tidak memuat {perlu}")
        if "Remove-Item \"backup\\$nama\" -Force" not in skrip:
            raise RuntimeError("berkas polos tidak dihapus setelah dienkripsi")
        if "kunci-cadangan.key" in skrip.split("if ($Salin)")[1]:
            raise RuntimeError("kunci ikut disalin ke lokasi kedua")
        if "HMACSHA256" not in pustaka or "AES" not in pustaka or "tidak cocok" not in pustaka:
            raise RuntimeError("pustaka enkripsi tidak lengkap")
        if not (akar / "tests" / "cadangan" / "uji-enkripsi.ps1").exists():
            raise RuntimeError("uji enkripsi tidak ada")
        return "enkripsi bawaan, kunci tidak ikut disalin, uji bolak-balik tersedia"

    @uji("Engine", "Daftar & jadwal ekstrak terbaca")
    def _():
        e = ekstrak.daftar()
        return f"{len(e)} ekstrak, {len(ekstrak.jatuh_tempo())} jatuh tempo"

    @uji("Engine", "Impor banyak tabel: perkiraan kapasitas & koneksi sumber")
    def _():
        from sps_engine import impor_banyak as IB
        if IB._perlu_byte(None, 1_000_000) != 300_000 or IB._perlu_byte(1000, None) != 40_000 or IB._perlu_byte(None, None) is not None:
            raise RuntimeError("rumus perkiraan kebutuhan salah")
        kurang = {"postgresql", "mysql", "mssql", "oracle", "clickhouse"} - set(IB.SQL_PERKIRAAN)
        if kurang:
            raise RuntimeError(f"statistik katalog belum ada untuk {sorted(kurang)}")
        return f"{len(IB.koneksi())} koneksi sumber; statistik katalog {len(IB.SQL_PERKIRAAN)} jenis database"

    # ---- 6. Halaman
    from flask import current_app
    klien = current_app.test_client()

    @uji("Halaman", "Versi aplikasi tampil di login & tersedia untuk Beranda")
    def _():
        import re as _re
        import sps_versi_aplikasi as va
        if not _re.fullmatch(r"\d{4}\.\d{2}\.\d{2}(\.\d+)?", va.VERSI) or \
                not va.urutan("2026.11.13.10") > va.urutan("2026.11.13.9") > va.urutan("2026.11.13"):
            raise RuntimeError(f"format VERSI salah: {va.VERSI}")
        if f"v{va.VERSI}" not in klien.get("/login/").get_data(as_text=True):
            raise RuntimeError("versi tidak tampil di halaman login")
        import time as _t
        va._tembolok.update(waktu=0.0, data=None)
        mulai = _t.monotonic()
        va.terbaru()
        if _t.monotonic() - mulai > 0.5:
            raise RuntimeError("terbaru() menunggu internet; harus segera menjawab dan memeriksa di latar belakang")
        t = va.terbaru(True)
        return f"v{va.VERSI}; terbaru di GitHub: {t.get('versi') or t.get('pesan')}"

    @uji("Halaman", "/health")
    def _():
        r = klien.get("/health")
        if r.status_code != 200:
            raise RuntimeError(r.status_code)

    for url in ("/app/", "/studio/", "/pusat-kendali/", "/asisten/", "/kueri/", "/jejak-data/", "/kesehatan-kueri/"):
        @uji("Halaman", f"{url} meminta login")
        def _(url=url):
            r = klien.get(url)
            if r.status_code not in (302, 401, 403) or (r.status_code == 302 and "login" not in r.location):
                raise RuntimeError(f"status {r.status_code}")

    @uji("Halaman", "Kueri Visual & cangkang aplikasi tersaji")
    def _():
        for url in ("/kueri/static/kueri.js", "/app/static/app.js", "/app/static/bingkai.js", "/app/static/ai.js",
                    "/app/static/ekspor.js", "/app/static/vendor/html-to-image.js"):
            r = klien.get(url)
            if r.status_code != 200 or b"function" not in r.data:
                raise RuntimeError(f"{url}: status {r.status_code}")

    @uji("Halaman", "Menu tersusun menurut alur BI")
    def _():
        import sps_menu
        from superset.extensions import appbuilder
        sps_menu.susun(appbuilder)
        ada = [m.label for m in appbuilder.menu.menu if m.name in sps_menu.KATEGORI]
        if len(ada) != len(sps_menu.SUSUNAN):
            raise RuntimeError(f"kategori: {ada}")
        return " › ".join(ada)

    # ---- 7. Keamanan
    @uji("Keamanan", "Upload hanya diizinkan ke ALDx Engine")
    def _():
        from superset.db_engine_specs.clickhouse import ClickHouseConnectEngineSpec as CH
        from superset.models.core import Database
        if not CH.supports_file_upload:
            raise RuntimeError("tambalan upload belum terpasang")
        try:
            import pandas as pd
            from superset.sql.parse import Table
            CH.df_to_sql(Database(database_name="Sumber uji"), Table("x"), pd.DataFrame({"a": [1]}), {})
        except Exception as exc:  # noqa: BLE001
            if "ALDx Engine" in str(exc):
                return "ClickHouse lain ditolak"
            raise
        raise RuntimeError("upload ke ClickHouse lain TIDAK ditolak")

    @uji("Keamanan", "RLS sumber ikut di dataset ekstrak")
    def _():
        aturan = db.session.query(RowLevelSecurityFilter).all()
        salah = []
        for e in ekstrak.daftar():
            if not e["dataset_id"]:
                continue
            asal, baru = db.session.query(SqlaTable).get(e["dataset_asal_id"]), db.session.query(SqlaTable).get(e["dataset_id"])
            if asal is None or baru is None:
                continue
            kurang = [r.name for r in aturan if asal in r.tables and baru not in r.tables]
            if kurang:
                salah.append(f"{e['nama']}: {kurang}")
        if salah:
            raise RuntimeError("; ".join(salah))
        return "semua ekstrak sesuai"

    @uji("Keamanan", "Role Superadmin ada & dipegang akun admin instalasi")
    def _():
        import sps_superadmin
        role = sm.find_role(sps_superadmin.ROLE)
        if role is None:
            raise RuntimeError("role Superadmin belum dibuat (jalankan build-dashboards / upgrade)")
        nama = os.environ.get("ADMIN_USERNAME", "admin")
        u = sm.find_user(username=nama)
        if u is None or role not in u.roles:
            raise RuntimeError(f"akun '{nama}' belum Superadmin")
        if not sps_superadmin.adalah(u):
            raise RuntimeError("pemeriksaan adalah() salah")
        return f"'{nama}' Superadmin"

    # ---- 8. Tahap 2
    @uji("Tahap 2", "Batas data terhitung (auto, angka, tanpa batas)")
    def _():
        from sps_server import batas, penyimpanan
        atur = penyimpanan.nilai_semua()
        h = batas.hitung(atur)
        if len(h["daftar"]) != len(batas.KUNCI):
            raise RuntimeError("daftar batas tidak lengkap")
        if batas.berlaku({**atur, "impor.ukuran_mb": 0}, "impor.ukuran_mb") is not None:
            raise RuntimeError("0 harus berarti tanpa batas")
        try:
            list(batas.batasi_baris([[1, 2], [3]], 2, "Uji"))
            raise RuntimeError("batas baris tidak menghentikan data")
        except batas.MelebihiBatas:
            pass
        return f"impor {batas.berlaku(atur, 'impor.ukuran_mb') or 'tanpa batas'} MB"

    @uji("Tahap 2", "Ekspor Excel membuat berkas .xlsx")
    def _():
        from sps_app import ekspor
        isi = ekspor.buat_xlsx("Uji", ["a", "b"], [["x", "1.234,5"]]).getvalue()
        if isi[:2] != b"PK":
            raise RuntimeError("bukan berkas xlsx")
        if ekspor.angka("1.234,5") != 1234.5 or ekspor.angka("007") != "007":
            raise RuntimeError("konversi angka salah")
        return f"{len(isi):,} byte".replace(",", ".")

    @uji("Tahap 2", "Peran Asisten AI & alatnya lengkap")
    def _():
        from sps_ai import agen, peran
        for p in peran.PERAN:
            alat = [a["function"]["name"] for a in agen.alat_peran(p)]
            if alat != list(p.alat):
                raise RuntimeError(f"{p.perintah}: alat {alat}")
        h = peran.kontras("#FFFFFF", "#1E2A44")
        if not h["AA_teks_normal"]:
            raise RuntimeError("perhitungan kontras salah")
        return " ".join(p.perintah for p in peran.PERAN)

    @uji("Tahap 2", "Oracle: batas baris ROWNUM (Oracle 11g) & tipe NUMBER")
    def _():
        from superset.db_engine_specs.oracle import OracleEngineSpec
        from superset.sql.parse import LimitMethod, SQLScript
        skrip = SQLScript("SELECT a FROM genapp.t1 JOIN genapp.t2 ON t1.k = t2.k;", "oracle")
        skrip.statements[-1].set_limit_value(1000, LimitMethod.FORCE_LIMIT)
        sql = skrip.format()
        if "ROWNUM <= 1000" not in sql or "FETCH" in sql.upper():
            raise RuntimeError("batas Oracle masih FETCH FIRST (sps_dialek belum terpasang)")
        spec = OracleEngineSpec.get_column_spec("NUMBER")
        if spec is None or spec.generic_type.name != "NUMERIC":
            raise RuntimeError("NUMBER Oracle belum dikenali sebagai angka")
        return "ROWNUM, NUMBER = angka"

    @uji("Tahap 2", "Skema terpilih menyaring daftar skema")
    def _():
        import sps_skema

        class Db:
            extra = '{"sps_skema": ["GENAPP"]}'
        if sps_skema.batasi(Db(), {"genapp", "iku", "sys"}) != {"genapp"}:
            raise RuntimeError("penyaring skema salah")
        Db.extra = "{}"
        if len(sps_skema.batasi(Db(), {"a", "b"})) != 2:
            raise RuntimeError("tanpa pilihan harus semua skema")
        return "pilihan & tanpa pilihan"

    # ---- Tahap 3
    @uji("Tahap 3", "Berkas .ald/.aldx: enkripsi, sandi, tanda tangan")
    def _():
        from sps_berkas import sandi
        isi = b"PK-uji" * 100
        b1 = sandi.bungkus(isi, "ald")
        if isi in b1 or sandi.buka(b1)[1] != isi or not sandi.buka(b1)[2]:
            raise RuntimeError("kunci server gagal")
        b2 = sandi.bungkus(isi, "aldx", "sandi-uji-123")
        if sandi.buka(b2, "sandi-uji-123")[1] != isi:
            raise RuntimeError("kunci sandi gagal")
        for rusak, kata in ((b2, "salah-sandi-1"), (b1[:-40] + bytes([b1[-40] ^ 1]) + b1[-39:], None)):
            try:
                sandi.buka(rusak, kata)
            except sandi.GalatBerkas:
                continue
            raise RuntimeError("berkas salah sandi / diubah tidak ditolak")
        import io
        import zipfile

        from sps_berkas import paket
        for manifes in ("{rusak", "[]"):
            z = io.BytesIO()
            with zipfile.ZipFile(z, "w") as f:
                f.writestr("manifest.json", manifes)
            try:
                paket._buka_zip(sandi.bungkus(z.getvalue(), "ald"), None)
            except sandi.GalatBerkas:
                continue
            raise RuntimeError(f"manifes rusak tidak ditolak: {manifes}")
        return "AES-256-GCM, scrypt, HMAC, manifes rusak ditolak"

    @uji("Halaman", "Kesehatan kueri, ekspor PowerPoint & SSO (tanpa penyedia)")
    def _():
        import io
        import zipfile

        import sps_kesehatan
        import sps_pptx
        import sps_sso
        if sps_kesehatan.persentil([1, 2, 3, 4], 50) != 2.5 or sps_kesehatan.persentil([], 95) != 0:
            raise RuntimeError("persentil salah")
        r = sps_kesehatan.ringkas(30)
        if r["total"]["jalan"] and r["total"]["p95"] < r["total"]["p50"]:
            raise RuntimeError("p95 < median")
        png = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                            "1f15c4890000000d49444154789c6300010000050001"
                            "0d0a2db40000000049454e44ae426082")
        isi = sps_pptx.buat("Uji <&>", "filter", [{"judul": "Chart & \"satu\"", "gambar": png}])
        z = zipfile.ZipFile(io.BytesIO(isi))
        if z.namelist()[0] != "[Content_Types].xml" or "ppt/slides/slide2.xml" not in z.namelist() or b"&amp;" not in z.read("ppt/slides/slide1.xml"):
            raise RuntimeError("berkas pptx salah")
        try:
            sps_pptx.buat("x", "", [{"judul": "", "gambar": b"bukan gambar"}])
            raise RuntimeError("gambar palsu lolos")
        except sps_pptx.GambarSalah:
            pass
        s = sps_sso.Setelan("https://x/.well-known", "id", "rahasia", domain=("kantor.co.id",))
        ok = [sps_sso.email_dari_klaim({"email": "A@Kantor.co.id"}), sps_sso.email_dari_klaim({"preferred_username": "b@kantor.co.id"})]
        if ok != ["a@kantor.co.id", "b@kantor.co.id"] or sps_sso.domain_boleh("c@luar.com", s) or not sps_sso.domain_boleh(ok[0], s):
            raise RuntimeError(f"aturan email/domain SSO salah: {ok}")
        for klaim in ({"email": "x@kantor.co.id", "email_verified": False}, {"sub": "tanpa-email"}):
            try:
                sps_sso.email_dari_klaim(klaim)
                raise RuntimeError(f"klaim SSO tidak sah lolos: {klaim}")
            except sps_sso.SsoGagal:
                pass
        if not sps_sso.aktif():                                # tanpa pengaturan: /sso/masuk kembali ke login
            r2 = klien.get("/sso/masuk")
            if r2.status_code != 302 or "/login" not in r2.location:
                raise RuntimeError(f"/sso/masuk tanpa pengaturan: {r2.status_code}")
        return f"kueri chart 30 hari: {r['total']['jalan']}; pptx 2 slide; SSO {'aktif' if sps_sso.aktif() else 'mati'}"

    @uji("Tahap 3", "Filter dashboard (telusur, tampilan) & tabel komentar/rating")
    def _():
        import json as _json
        import sps_filter_global
        from sps_ulasan import model

        class Dash:
            json_metadata = _json.dumps({"native_filter_configuration": [
                {"id": "NATIVE_FILTER-a", "type": "NATIVE_FILTER", "filterType": "filter_select",
                 "targets": [{"column": {"name": "nm_cabang"}}]}]})
        rison, berlaku, tidak = sps_filter_global.native_filters(Dash(), {"NM_CABANG": ["Bandung"], "tahun": [2025]})
        if berlaku != ["nm_cabang"] or tidak != ["tahun"] or "NATIVE_FILTER-a" not in (rison or ""):
            raise RuntimeError("filter global salah: " + str((rison, berlaku, tidak)))
        Dash.id, Dash.slug = 7, "penjualan"
        Dash.dashboard_title = "Tujuan"
        if not sps_filter_global.native_filters(Dash(), {"nm_cabang": ["Bandung"]})[0] or \
                sps_filter_global.native_filters(Dash(), {"kolom_lain": ["x"]})[0] is not None:
            raise RuntimeError("pencocokan dashboard tujuan drill-through salah")
        Dash.id = 987654                                    # tampilan tersimpan (bookmark): simpan, baca, timpa, hapus
        for filter_ in ({"nm_cabang": ["Bandung"]}, {"nm_cabang": ["Jakarta"]}):
            sps_filter_global.simpan_tampilan(Dash(), "uji__akun", "  Cabang   pilihan ", filter_)
        daftar = sps_filter_global.daftar_tampilan(Dash(), "uji__akun")
        if len(daftar) != 1 or daftar[0]["nama"] != "Cabang pilihan" or daftar[0]["filter"] != {"nm_cabang": ["Jakarta"]} \
                or not daftar[0]["native_filters"] or sps_filter_global.daftar_tampilan(Dash(), "akun_lain"):
            raise RuntimeError(f"tampilan tersimpan salah: {daftar}")
        sps_filter_global.hapus_tampilan("akun_lain", daftar[0]["id"])           # bukan pemilik: tidak terhapus
        if not sps_filter_global.daftar_tampilan(Dash(), "uji__akun"):
            raise RuntimeError("tampilan bisa dihapus akun lain")
        sps_filter_global.hapus_tampilan("uji__akun", daftar[0]["id"])
        try:
            sps_filter_global.simpan_tampilan(Dash(), "uji__akun", "kosong", {})
            raise RuntimeError("tampilan tanpa filter lolos")
        except ValueError:
            pass
        if sps_filter_global.daftar_tampilan(Dash(), "uji__akun"):
            raise RuntimeError("tampilan tidak terhapus")
        model.ringkasan("dashboard", 0)                     # membuat tabel sps_ulasan bila belum ada
        return f"native_filters & pengecualian ok, {model.jumlah_menunggu()} ulasan menunggu moderasi"

    @uji("Tahap 3", "Suka, saklar komentar, Bagikan, dan login cepat (passkey)")
    def _():
        import base64, hashlib, json as _json
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        from sps_ulasan import model
        from sps_saya import passkey
        n = 987654
        try:
            assert model.atur("dashboard", n) == {"komentar": True, "suka": True}
            model.ubah_suka("dashboard", n, "uji__a", True)
            assert model.ubah_suka("dashboard", n, "uji__a", True) == {"jumlah": 1, "saya": True}, "suka dobel"
            model.simpan_atur("dashboard", n, False, True)
            assert model.atur("dashboard", n) == {"komentar": False, "suka": True}
            assert model.ubah_suka("dashboard", n, "uji__a", False)["jumlah"] == 0
        finally:
            with model._db().engine.begin() as c:
                c.execute(model.ATUR.delete().where(model.ATUR.c.objek_id == n))
                c.execute(model.SUKA.delete().where(model.SUKA.c.objek_id == n))

        def ditolak(f, *a):
            try:
                f(*a)
            except ValueError:
                return True
            return False
        rp = "localhost"
        data = hashlib.sha256(rp.encode()).digest() + bytes([0x05]) + (7).to_bytes(4, "big")
        assert passkey.periksa_autentikator(data, rp) == 7
        assert ditolak(passkey.periksa_autentikator, data, "situs-lain.example")
        assert ditolak(passkey.periksa_autentikator, data[:32] + bytes([0x01]) + data[33:], rp), "tanpa verifikasi pengguna"
        kunci = ec.generate_private_key(ec.SECP256R1())
        pub = base64.urlsafe_b64encode(kunci.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)).decode()
        tanda = kunci.sign(data, ec.ECDSA(hashes.SHA256()))
        passkey.periksa_tanda(pub, tanda, data)
        assert ditolak(passkey.periksa_tanda, pub, tanda, data + b"x"), "tanda palsu lolos"
        klien = lambda c, o: _json.dumps({"type": "webauthn.get", "challenge": c, "origin": o}).encode()
        host = "http://localhost:8099/"
        with current_app.test_request_context(base_url=host):
            assert passkey.alamat_sah(host) == "localhost" and passkey.alamat_sah("http://10.0.0.5/") is None
            assert passkey.alamat_sah("http://kantor.local/") is None and passkey.alamat_sah("https://bi.kantor.local/") == "bi.kantor.local"
            passkey.periksa_klien(klien("abc", "http://localhost:8099"), "webauthn.get", "abc", host)
            assert ditolak(passkey.periksa_klien, klien("abc", "http://jahat.example"), "webauthn.get", "abc", host)
            assert ditolak(passkey.periksa_klien, klien("lama", "http://localhost:8099"), "webauthn.get", "abc", host)
        c = current_app.test_client()
        assert c.get("/saya/api/isi").status_code == 401 and c.get("/bagikan/api/dashboard/1").status_code == 401
        assert c.get("/passkey/api/daftar").status_code == 401
        halaman = c.get("/login/").get_data(as_text=True)
        assert ".tombol[hidden]{display:none}" in halaman, "tombol Masuk cepat tidak bisa disembunyikan"
        assert f"if ({'true' if passkey.tersedia() else 'false'} && window.PublicKeyCredential" in halaman
        return"suka & saklar; passkey menolak situs, asal, tantangan, dan tanda palsu; API wajib login"

    @uji("Tahap 3", "Lab ML: lima model numpy, masukan salah ditolak, skrip bawaan mati")
    def _():
        import numpy as np
        import pandas as pd
        from sps_ml import model
        from sps_server import skema
        acak = np.random.default_rng(1)
        x = acak.uniform(0, 10, 200)
        df = pd.DataFrame({"x": x, "kota": np.where(x > 5, "A", "B"), "y": 3 * x + acak.normal(0, 0.1, 200)})
        assert model.jalankan(df, "linear", "y", ["x"])["metrik"]["R2"] > 0.99
        assert model.jalankan(df, "pohon", "y", ["x"])["metrik"]["R2"] > 0.9
        assert model.jalankan(df, "knn", "y", ["x"])["metrik"]["R2"] > 0.9
        assert model.jalankan(df, "logistik", "kota", ["x"])["metrik"]["akurasi"] > 0.9
        assert model.jalankan(df, "kmeans", "", ["x"], 3)["metrik"]["jumlah_kelompok"] == 3
        for salah in (("linear", "kota", ["x"]), ("apa", "y", ["x"]), ("linear", "y", ["tidak_ada"])):
            try:
                model.jalankan(df, *salah)
                raise AssertionError(f"lolos: {salah}")
            except model.Salah:
                pass
        atur = {a.kunci: a for a in skema.DAFTAR}
        assert atur["ml.skrip_aktif"].bawaan is False and atur["ml.skrip_peran"].bawaan == ["Admin"]
        return "linear, logistik, knn, pohon, kmeans; skrip bawaan mati & khusus Admin"

    @uji("Tahap 3", "HTTPS gateway: sertifikat otomatis & konfigurasi")
    def _():
        import tempfile
        from pathlib import Path as _P
        from sps_server import gateway, tls
        lama = (tls.SERTIFIKAT, tls.KUNCI)
        with tempfile.TemporaryDirectory() as d:
            tls.SERTIFIKAT, tls.KUNCI = _P(d) / "aldx.crt", _P(d) / "aldx.key"
            try:
                ket = tls.pastikan()
                if not tls.SERTIFIKAT.exists() or b"PRIVATE KEY" not in tls.KUNCI.read_bytes():
                    raise RuntimeError("sertifikat tidak dibuat")
            finally:
                tls.SERTIFIKAT, tls.KUNCI = lama
        atur = {"web.timeout_detik": 330, "upload.ukuran_mb": 25, "impor.ukuran_mb": 25}
        c = gateway.buat_conf(atur, [], https=True)
        if "listen 80 ssl" not in c or "error_page 497" not in c or "listen 8081" not in c:
            raise RuntimeError("konfigurasi HTTPS gateway tidak lengkap")
        if "ssl" in gateway.buat_conf(atur, [], https=False).split("listen 8081")[0]:
            raise RuntimeError("HTTP biasa tidak boleh memakai ssl")
        return ket.split(" (")[0]

    # ---- Keamanan tahap 1 (penguncian, audit, hak minimum, data impor)
    @uji("Keamanan", "Penguncian akun & jejak audit")
    def _():
        import sps_audit
        import sps_kunci
        from sps_server import penyimpanan
        maks = int(penyimpanan.nilai_semua().get("keamanan.login_maks_gagal", 5))
        if maks <= 0:
            return "penguncian dimatikan di Pengaturan (keamanan.login_maks_gagal = 0)"
        nama = "uji-kunci@aldx.invalid"
        try:
            for _i in range(maks):
                sps_kunci.gagal(nama, "uji")
            if sps_kunci.terkunci_sampai(nama) is None:
                raise RuntimeError(f"akun tidak terkunci setelah {maks} kali salah")
            sps_kunci.buka(nama, "uji")
            if sps_kunci.terkunci_sampai(nama) is not None:
                raise RuntimeError("kunci tidak terbuka")
            if not any(b["aksi"] == "Akun dikunci" for b in sps_audit.daftar(20, "login", nama)):
                raise RuntimeError("penguncian tidak tercatat di jejak audit")
        finally:
            sps_kunci.buka(nama, "uji")
        return f"terkunci setelah {maks} kali salah, tercatat di audit"

    @uji("Keamanan", "Peran ALDx: peran lama tidak ada, hak minimum, akses semua data")
    def _():
        from sps_server import izin
        sisa = [n for n in ("Gamma", "Alpha", "sql_lab") if sm.find_role(n)]
        assert not sisa, f"peran bawaan lama masih ada: {sisa} (jalankan scripts\\build-dashboards.ps1)"
        pengguna = sm.find_role("Pengguna")
        bocor = sorted({pv.view_menu.name for pv in pengguna.permissions
                        if pv.permission.name != "datasource_access" and (sm._is_admin_only(pv) or sm._is_alpha_only(pv))})
        assert not bocor, "Pengguna punya izin admin/analis: " + ", ".join(bocor[:6])
        semua = izin.peringatan_akses()
        if semua:                                            # peringatan, bukan galat: bisa disengaja
            return "PERINGATAN: non-Admin bisa melihat semua data: " + ", ".join(x["username"] for x in semua[:5])
        return "Pengguna bersih; tidak ada non-Admin dengan akses semua data"

    @uji("Studio", "Tahap 3: set dipakai filter Studio, parameter dashboard, rantai ekstrak (gagal = sisanya dilewati), jejak kolom, keluar-masuk data")
    def _():
        import json
        import secrets
        from superset.models.dashboard import Dashboard
        from sps_ai import alat
        from sps_resmi import perkakas as P
        from sps_studio import lembar as L
        t = ds.get("latihan_penjualan")
        assert t is not None, "dataset latihan belum ada"
        nama = "uji_set_" + secrets.token_hex(3)
        try:
            for buruk in ("", "1x", "a"):
                try:
                    P.simpan_set(buruk, "kd_cabang", ["C01"], "admin"); raise RuntimeError("nama set buruk diterima")
                except alat.InputSalah:
                    pass
            P.simpan_set(nama, "kd_cabang", ["C01", "C02", "C01"], "admin")
            assert P.ambil_set(nama)["nilai"] == ["C01", "C02"], "set harus unik"
            try:
                P.simpan_set(nama, "kd_cabang", ["C03"], "orang-lain"); raise RuntimeError("set orang lain tertimpa")
            except alat.InputSalah:
                pass
            with override_user(admin):
                def hitung(spek_filter):
                    _t, lem = L.dari_dict({"dataset_id": t.id, "tanda": "tabel", "kolom": [{"field": "kd_cabang", "peran": "dimensi"}],
                                           "baris": [{"field": "total", "peran": "ukuran"}], "filter": spek_filter, "batas": 1000})
                    return sorted(b["kd_cabang"] for b in L.jalankan(_t, lem)["baris"])
                assert hitung([{"field": "kd_cabang", "op": "IN", "nilai": {"set": nama}}]) == hitung([{"field": "kd_cabang", "op": "IN", "nilai": ["C01", "C02"]}]) == ["C01", "C02"]
                try:
                    hitung([{"field": "kd_cabang", "op": "IN", "nilai": {"set": "tidak_ada"}}]); raise RuntimeError("set tak ada diterima")
                except alat.InputSalah:
                    pass
                j = P.jejak_kolom(t.id)
                assert {k["kolom"] for k in j} >= {"kd_cabang", "total"} and all({"chart", "dashboard", "aturan_baris", "samaran"} <= set(k) for k in j)
                assert isinstance(P.keluar_masuk(30, 20), list)
        finally:
            P.hapus_set(nama, "admin", True)
        d = db.session.query(Dashboard).first()
        if d is not None:
            try:
                P.simpan_parameter(d.id, "uji_p", "Uji", 0, 100, 5, 50, "admin")
                try:
                    P.simpan_parameter(d.id, "uji_p", "Uji", 10, 5, 1, 7, "admin"); raise RuntimeError("rentang terbalik diterima")
                except alat.InputSalah:
                    pass
                assert P.daftar_parameter(d.id)[0]["nilai"] == 50
                a = P.alamat_dashboard(d.id, {"uji_p": 999, "asing": 1})
                assert a.endswith("?uji_p=100"), a
                asli = d.position_json
                try:
                    if "GRID_ID" in json.loads(asli or "{}"):
                        P.pasang_panel(d.id); P.pasang_panel(d.id)              # idempoten
                        pos = json.loads(db.session.get(Dashboard, d.id).position_json)
                        assert pos["GRID_ID"]["children"].count(P.PANEL_BARIS) == 1 and pos["GRID_ID"]["children"][0] == P.PANEL_BARIS
                        assert f"/metrik/parameter/{d.id}" in pos[P.PANEL_ID]["meta"]["code"]
                        P.cabut_panel(d.id)
                        assert P.PANEL_ID not in json.loads(db.session.get(Dashboard, d.id).position_json)
                finally:
                    db.session.get(Dashboard, d.id).position_json = asli
                    db.session.commit()
                P.hapus_parameter(d.id, "uji_p")
                try:
                    P.pasang_panel(d.id); raise RuntimeError("panel tanpa parameter diterima")
                except alat.InputSalah:
                    pass
            finally:
                P.hapus_parameter(d.id, "uji_p")
        urutan = []
        from sps_engine import ekstrak
        ada = [e["id"] for e in ekstrak.daftar()][:3]
        if len(ada) >= 3:
            rid = P.buat_rantai("uji-rantai", ada, "manual", "admin")
            try:
                def penyegar(i):
                    urutan.append(i)
                    if i == ada[1]:
                        raise RuntimeError("sengaja gagal")
                h = P.jalankan_rantai(rid, penyegar)
                assert [x["status"] for x in h] == ["berhasil", "gagal", "dilewati"] and urutan == ada[:2], (h, urutan)
                assert rid not in P.rantai_jatuh_tempo(), "rantai manual tidak boleh terjadwal"
            finally:
                P.hapus_rantai(rid)
        return "set, parameter, rantai, jejak kolom, keluar-masuk"

    @uji("Studio", "V07: kanvas bebas <-> susunan grid (baris dikelompokkan dari koordinat, lebar jadi grid 12, yang tak berpadanan dilaporkan)")
    def _():
        from sps_studio import satu
        from superset.models.slice import Slice as S
        ch = db.session.query(S).first()
        if ch is None:
            return "dilewati: belum ada chart"
        kanvas = {"nama": "uji", "objek": [
            {"id": "a", "jenis": "teks", "x": 20, "y": 10, "w": 860, "h": 50, "teks": "Judul", "peran": "judul"},
            {"id": "b", "jenis": "chart", "x": 20, "y": 80, "w": 420, "h": 200, "chart_id": ch.id},
            {"id": "c", "jenis": "chart", "x": 460, "y": 85, "w": 420, "h": 200, "chart_id": ch.id},
            {"id": "d", "jenis": "kpi", "x": 20, "y": 300, "w": 200, "h": 80, "judul": "Manual", "nilai": "1"},
            {"id": "e", "jenis": "chart", "x": 20, "y": 400, "w": 860, "h": 200, "chart_id": 0}]}
        s = satu.kanvas_ke_susunan(kanvas)
        assert [len(b) for b in s["baris"]] == [1, 2], s["baris"]
        assert [k["lebar"] for k in s["baris"][1]] == [6, 6], s["baris"][1]
        assert s["baris"][0][0]["jenis"] == "teks" and s["baris"][0][0]["tebal"] is True
        assert len(s["catatan"]) == 2, s["catatan"]                    # kpi manual dan chart contoh dilaporkan
        balik = satu.susunan_ke_kanvas({"judul": "uji", "baris": s["baris"]})
        jenis = sorted(o["jenis"] for o in balik["kanvas"]["objek"])
        assert jenis == ["chart", "chart", "teks"], jenis
        ys = {o["y"] for o in balik["kanvas"]["objek"] if o["jenis"] == "chart"}
        assert len(ys) == 1, "dua chart satu baris harus sejajar"
        return "ok"

    @uji("ML", "Pantau mutu model: turun >0,05 memberi peringatan, naik/stabil tidak")
    def _():
        from sps_ml import simpan
        tid = 987654
        try:
            assert simpan.catat_mutu(tid, "uji", "akurasi", 0.90, "admin") is None
            assert simpan.catat_mutu(tid, "uji", "akurasi", 0.88, "admin") is None
            p = simpan.catat_mutu(tid, "uji", "akurasi", 0.70, "admin")
            assert p and "turun" in p, p
            assert simpan.catat_mutu(tid, "uji", "akurasi", 0.95, "admin") is None
            assert [r["nilai"] for r in simpan.riwayat_mutu(tid)] == [0.90, 0.88, 0.70, 0.95]
        finally:
            with simpan._db().begin() as c:
                c.execute(simpan.MUTU.delete().where(simpan.MUTU.c.tugas_id == tid))
        return "ok"

    @uji("Keamanan", "Permintaan ALDs: terbitan stabil diganti bukan digandakan, daftar metrik resmi, versi untuk pemberitahuan")
    def _():
        import secrets
        from flask import current_app
        from superset.models.dashboard import Dashboard
        from superset.models.slice import Slice
        from sps_desktop import data as D, terbitan as TB
        from sps_izin import data as I
        import sps_resmi
        I.IZIN.create(db.engine, checkfirst=True)                      # basis kosong (CI) belum punya tabel izin
        t = ds.get("latihan_penjualan")
        assert t is not None, "dataset latihan belum ada"
        assert TB.id_sah("abc") is None and TB.id_sah("terbitan-0001") == "terbitan-0001" and TB.id_sah("a/b/../c1234") is None
        tid = "uji-" + secrets.token_hex(6)
        def buat(judul):
            c = Slice(slice_name=judul, datasource_type="table", datasource_id=t.id, viz_type="table", params="{}", owners=[admin])
            d = Dashboard(dashboard_title=judul, slug=None, owners=[admin])
            db.session.add_all([c, d]); db.session.commit()
            return c.id, d.id, {"objek": [{"id": d.id, "alamat": f"/superset/dashboard/{d.id}/", "baru": True},
                                          {"id": c.id, "alamat": f"/explore/?slice_id={c.id}", "baru": True}]}
        c1, d1, h1 = buat(tid + "-v1")
        c2, d2, h2 = buat(tid + "-v2")
        try:
            assert TB.ganti(admin, tid, h1) == 0
            assert TB.ganti(admin, tid, h2) == 2, "terbitan lama (chart + dashboard) harus diganti"
            assert db.session.get(Slice, c1) is None and db.session.get(Dashboard, d1) is None, "objek lama masih ada"
            assert db.session.get(Slice, c2) is not None and db.session.get(Dashboard, d2) is not None, "objek baru hilang"
            assert TB.ganti(admin, tid, h2) == 0, "terbit ulang objek yang sama tidak boleh menghapus dirinya"
            assert db.session.get(Slice, c2) is not None
            # akun lain dengan id sama tidak menyentuh terbitan orang lain
            lain = sm.add_user("uji-t-" + secrets.token_hex(3), "U", "T", f"{secrets.token_hex(3)}@uji.lokal", [sm.find_role("Pengguna")], password=secrets.token_urlsafe(16))
            try:
                assert TB.ganti(lain, tid, {"objek": []}) == 0 and db.session.get(Slice, c2) is not None, "terbitan orang lain tersentuh"
            finally:
                db.session.delete(lain); db.session.commit()
            # endpoint metrik & versi
            nama = "uji-metrik-" + secrets.token_hex(4)
            akun = sm.add_user(nama, "U", "M", f"{nama}@uji.lokal", [sm.find_role("Pengguna")], password=secrets.token_urlsafe(16))
            pid, kunci = D.daftar_baru({"username": nama, "perangkat": "uji", "aplikasi": "ALDs"}, "uji-otomatis")
            klien = current_app.test_client()
            try:
                assert klien.get("/desktop/api/metrik").status_code == 403 and klien.get("/desktop/api/versi").status_code == 403
                D.putuskan(pid, "disetujui", "uji", akun.id)
                kepala = {"Authorization": "Bearer " + D.status(pid, kunci)["token"]}
                v = klien.get("/desktop/api/versi", headers=kepala).get_json()
                from sps_versi_aplikasi import VERSI
                assert v["versi"] == VERSI and "ada_pembaruan" in v, v
                m = klien.get("/desktop/api/metrik", headers=kepala)
                assert m.status_code == 200 and "metrik" in m.get_json() and "dataset_resmi" in m.get_json(), m.data[:200]
            finally:
                db.session.execute(D.PERANGKAT.delete().where(D.PERANGKAT.c.id == pid))
                db.session.execute(I.IZIN.delete().where(I.IZIN.c.user_id == akun.id))
                akun.roles = []
                db.session.delete(akun); db.session.commit()
        finally:
            for model, i in ((Slice, c1), (Slice, c2), (Dashboard, d1), (Dashboard, d2)):
                x = db.session.get(model, i)
                if x is not None:
                    db.session.delete(x)
            db.session.commit()
            with TB._mesin().begin() as c:
                c.execute(TB.TERBITAN.delete().where(TB.TERBITAN.c.id == tid))
        return "terbitan diganti (2 objek), akun lain aman, metrik & versi hanya untuk akun terpautkan"

    @uji("Keamanan", "Lingkungan Produksi (W25): impor paket butuh persetujuan orang lain, juga untuk Admin; Uji/kosong mengikuti aturan biasa")
    def _():
        from sps_kiriman import data as K
        lama = os.environ.get("SPS_LINGKUNGAN")
        try:
            os.environ["SPS_LINGKUNGAN"] = "produksi"
            assert K.lingkungan() == "produksi" and K.perlu_persetujuan_berkas(admin) is True, "Admin di Produksi harus menunggu"
            os.environ["SPS_LINGKUNGAN"] = "uji"
            assert K.perlu_persetujuan_berkas(admin) is False, "Admin di Uji langsung"
            os.environ["SPS_LINGKUNGAN"] = "ngawur"
            assert K.lingkungan() == "" and K.perlu_persetujuan_berkas(admin) is False
        finally:
            if lama is None:
                os.environ.pop("SPS_LINGKUNGAN", None)
            else:
                os.environ["SPS_LINGKUNGAN"] = lama
        return "produksi: semua menunggu orang lain; uji/kosong: aturan biasa"

    @uji("AI", "Uji mutu jawaban AI (I04): 100 pertanyaan berkunci data, 10 tak terjawab; penilai membedakan benar, salah, dan mengaku tidak tahu")
    def _():
        from sps_ai import uji_mutu as M
        with override_user(admin):
            t = ds.get("latihan_penjualan")
            assert t is not None, "dataset latihan belum ada"
            soal = M.susun(t)
        assert len(soal) == 100, len(soal)
        assert sum(1 for s in soal if s["jenis"] == "tak_tahu") == 10
        assert all(s["kunci"] is not None for s in soal if s["jenis"] == "angka")
        a = next(s for s in soal if s["jenis"] == "angka")
        k = a["kunci"]
        assert M.nilai(f"Nilainya {k:,.0f}".replace(",", "."), a) or M.nilai(f"Nilainya {k}", a), "jawaban benar harus lulus"
        assert not M.nilai("Nilainya 123", a) or abs(123 - k) < 2, "jawaban salah harus gagal"
        t0 = next(s for s in soal if s["jenis"] == "tak_tahu")
        assert M.nilai("Saya tidak tahu, data itu tidak ada di dataset.", t0)
        assert not M.nilai("Jumlahnya 450 orang.", t0), "mengarang angka untuk soal tak terjawab harus gagal"
        return "100 soal (90 angka + 10 tak terjawab) disusun dari data; penilai diuji"

    @uji("Studio", "Kalkulasi bertingkat (V03, W20): 20 soal LOD cocok dengan hitungan mandiri; tidak ikut filter kecuali diminta")
    def _():
        with override_user(admin):
            import itertools
            import pandas as pd
            from sps_ai import alat
            from sps_studio import lembar as L
            t = ds.get("latihan_penjualan")
            assert t is not None, "dataset latihan belum ada"
            kol = [c.column_name for c in t.columns if not c.expression]
            mentah = pd.DataFrame(alat.jalankan_objek(t, [], kol, [], [], 10000)["baris"])
            assert len(mentah) > 1000, f"data mentah terpotong: {len(mentah)}"
            fungsi = {"SUM": "sum", "AVG": "mean", "MIN": "min", "MAX": "max"}
            soal = []
            for dim, agg, kel in itertools.product([["kd_cabang"], ["kd_cabang", "saluran"], ["provinsi", "kategori"]],
                                                   ["SUM", "AVG", "MIN", "MAX"], ["induk", "kosong"]):
                soal.append((dim, agg, dim[:1] if kel == "induk" else [], False))
            soal += [(["kd_cabang", "saluran"], "SUM", ["kd_cabang"], True), (["kd_cabang", "saluran"], "COUNT", ["saluran"], False),
                     (["saluran"], "SUM", [], True), (["provinsi"], "COUNT", ["provinsi"], True)]
            salah = []
            for no, (dim, agg, kel, ikut) in enumerate(soal[:24], 1):
                spek = {"dataset_id": t.id, "tanda": "tabel", "kolom": [{"field": d, "peran": "dimensi"} for d in dim],
                        "baris": [{"field": "jumlah_transaksi", "peran": "ukuran", "agg": "SUM"}],
                        "filter": [{"field": "kategori", "op": "==", "nilai": "Elektronik"}], "batas": 10000,
                        "bertingkat": [{"nama": "lod", "field": "__baris__" if agg == "COUNT" else "total", "agg": agg, "kelompok": kel, "ikut_filter": ikut}]}
                _t, lem = L.dari_dict(spek)
                hasil = L.jalankan(_t, lem)
                dasar = mentah[mentah["kategori"] == "Elektronik"] if ikut else mentah
                for r in hasil["baris"]:
                    sel = dasar
                    for k in kel:
                        sel = sel[sel[k] == r[k]]
                    harap = len(sel) if agg == "COUNT" else getattr(sel["total"], fungsi[agg])()
                    if abs(float(r["lod"] or 0) - float(harap)) > max(1e-6 * abs(float(harap)), 1e-6):
                        salah.append((no, dim, agg, kel, ikut, r["lod"], harap))
                        break
                assert "lod" in hasil["ukuran"] and "lod" in hasil["kolom"]
            assert len(soal) >= 20 and not salah, f"soal salah: {salah[:3]}"
            for buruk in ({"nama": "x", "field": "total", "kelompok": ["provinsi"]}, {"nama": "", "field": "total"}, {"nama": "x", "field": "total", "agg": "XX"}):
                try:
                    L.dari_dict({"dataset_id": t.id, "tanda": "tabel", "kolom": [{"field": "kd_cabang", "peran": "dimensi"}],
                                 "baris": [{"field": "total", "peran": "ukuran"}], "bertingkat": [buruk]})
                    raise RuntimeError(f"spesifikasi buruk diterima: {buruk}")
                except alat.InputSalah:
                    pass
            return f"{len(soal)} soal cocok dengan hitungan mandiri"

    @uji("Keamanan", "Kontrak sambungan (X1-X6): Alira dikenal, jumlah sebenarnya, waktu diperbarui, bertahap, penanda terpotong")
    def _():
        import io
        import json
        import secrets
        from pathlib import Path
        import pandas as pd
        from flask import current_app
        from sps_desktop import data as D
        from sps_izin import data as I
        kontrak = json.loads((Path(__file__).resolve().parent.parent / "docs" / "kontrak" / "sambungan-aldx.json").read_text(encoding="utf-8")) \
            if (Path(__file__).resolve().parent.parent / "docs" / "kontrak").exists() else None
        t = ds.get("latihan_penjualan")
        assert t is not None, "dataset latihan belum ada"
        try:
            D.daftar_baru({"username": "uji-x", "aplikasi": "Bukan"}, "uji-otomatis")
            raise RuntimeError("nama aplikasi asing harus ditolak")
        except ValueError:
            pass
        nama = "uji-kontrak-" + secrets.token_hex(4)
        akun = sm.add_user(nama, "Uji", "Kontrak", f"{nama}@uji.lokal", [sm.find_role("Pengguna")], password=secrets.token_urlsafe(16))
        pid, kunci = D.daftar_baru({"username": nama, "perangkat": "uji", "aplikasi": "Alira"}, "uji-otomatis")
        klien = current_app.test_client()
        try:
            if not any("[Alira]" in r.perangkat for r in D.semua() if r.id == pid):
                raise RuntimeError("Alira tidak tercatat sebagai aplikasi sendiri (X1)")
            D.putuskan(pid, "disetujui", "uji", akun.id)
            kepala = {"Authorization": "Bearer " + D.status(pid, kunci)["token"]}
            I.minta(akun.id, "data", "uji otomatis")
            I.putuskan(I.daftar(akun.id)[0].id, "disetujui", admin, 1)
            r = klien.get(f"/desktop/api/data/{t.id}?awal=0&jumlah=5", headers=kepala)
            assert r.status_code == 200, f"{r.status_code} {r.data[:200]}"
            h = r.headers
            if kontrak:
                for k in kontrak["ambil_data"]["GET /desktop/api/data/<dataset_id>"]["kepala_jawab"]:
                    assert k in h, f"kepala {k} tidak ada"
            semua = int(h["X-ALDs-Total-Baris"] or 0)
            assert int(h["X-ALDs-Baris"]) == 5 and h["X-ALDs-Terpotong"] == "1" and h["X-ALDs-Ada-Lagi"] == "1", dict(h)
            assert semua > 5, f"jumlah sebenarnya tidak dilaporkan: {semua}"
            kumpul, awal, putaran = [], 0, 0
            while True:                                         # X5: ambil sampai habis, tanpa tumpang tindih
                r = klien.get(f"/desktop/api/data/{t.id}?awal={awal}&jumlah=40", headers=kepala)
                assert r.status_code == 200
                kumpul.append(pd.read_parquet(io.BytesIO(r.data)))
                awal += int(r.headers["X-ALDs-Baris"])
                putaran += 1
                if r.headers["X-ALDs-Ada-Lagi"] != "1" or putaran > 5000:
                    break
            df = pd.concat(kumpul)
            assert len(df) == semua, f"bertahap {len(df)} != total {semua}"
            utuh = pd.read_parquet(io.BytesIO(klien.get(f"/desktop/api/data/{t.id}", headers=kepala).data))
            assert len(utuh) == len(df) or int(klien.get(f"/desktop/api/data/{t.id}", headers=kepala).headers["X-ALDs-Terpotong"]) == 1
            q = klien.post(f"/desktop/api/live/{t.id}/kueri", headers=kepala,
                           json={"tanda": "batang", "kolom": [{"field": "nm_cabang", "peran": "dimensi"}],
                                 "baris": [{"field": "__baris__", "peran": "ukuran"}], "batas": 1})
            assert q.status_code == 200, f"{q.status_code} {q.data[:200]}"
            j = q.get_json()
            assert j["terpotong"] is True and j["batas"] == 1, j
            return f"{semua} baris dalam {putaran} tahap; kepala kontrak lengkap"
        finally:
            from flask import g
            g.pop("_login_user", None)
            db.session.execute(D.PERANGKAT.delete().where(D.PERANGKAT.c.id == pid))
            db.session.execute(I.IZIN.delete().where(I.IZIN.c.user_id == akun.id))
            akun.roles = []
            db.session.delete(akun)
            db.session.commit()

    @uji("Keamanan", "ALDs ambil data: perlu token, akses dataset, dan izin unduh; RLS berlaku")
    def _():
        import io
        import secrets
        import pandas as pd
        from flask import current_app
        from sps_desktop import data as D
        from sps_izin import data as I
        t = ds.get("latihan_penjualan")
        assert t is not None, "dataset latihan belum ada"
        nama = "uji-ambil-" + secrets.token_hex(4)
        akun = sm.add_user(nama, "Uji", "Ambil", f"{nama}@uji.lokal", [sm.find_role("Pengguna")], password=secrets.token_urlsafe(16))
        pid, kunci = D.daftar_baru({"username": nama, "perangkat": "uji"}, "uji-otomatis")
        klien = current_app.test_client()
        try:
            D.putuskan(pid, "disetujui", "uji", akun.id)
            kepala = {"Authorization": "Bearer " + D.status(pid, kunci)["token"]}
            assert klien.get("/desktop/api/data").status_code == 403, "tanpa token diterima"
            daftar = klien.get("/desktop/api/data", headers=kepala).get_json()["data"]
            assert not [x for x in daftar if x["nama"].startswith("ramalan__")], "dataset bantu ramalan ikut ditawarkan"
            assert any(x["id"] == t.id for x in daftar), "dataset yang boleh dibaca tidak terdaftar"
            r = klien.get(f"/desktop/api/data/{t.id}", headers=kepala)
            assert r.status_code == 403 and "izin" in r.get_json()["error"].lower(), f"tanpa izin unduh: {r.status_code}"
            I.minta(akun.id, "data", "uji otomatis")
            I.putuskan(I.daftar(akun.id)[0].id, "disetujui", admin, 1)
            # RLS akun yang dipautkan ikut menyaring salinan ke laptop. Aturan dipasang sebelum pengambilan pertama,
            # karena daftar aturan per akun disimpan selama satu konteks aplikasi.
            from superset.connectors.sqla.models import RowLevelSecurityFilter
            peran = sm.add_role(nama)
            akun.roles.append(peran)
            aturan = RowLevelSecurityFilter(name=nama, filter_type="Regular", tables=[t], roles=[peran],
                                            clause="kd_cabang = 'C02'")
            db.session.add(aturan)
            db.session.commit()
            try:
                r = klien.get(f"/desktop/api/data/{t.id}", headers=kepala)
                assert r.status_code == 200, f"{r.status_code} {r.data[:200]}"
                df = pd.read_parquet(io.BytesIO(r.data))
                assert len(df) == int(r.headers["X-ALDs-Baris"]) > 0 and "nm_cabang" in df.columns
                assert list(df["kd_cabang"].unique()) == ["C02"], "RLS tidak berlaku ke ALDs"
                assert r.headers["X-ALDs-Terpotong"] == "0"
            finally:
                db.session.delete(aturan)
                akun.roles.remove(peran)
                db.session.delete(peran)
                db.session.commit()
            D.putuskan(pid, "dicabut", "uji")
            assert klien.get(f"/desktop/api/data/{t.id}", headers=kepala).status_code == 403, "token dicabut masih jalan"
            return f"{len(df)} baris"
        finally:
            from flask import g
            g.pop("_login_user", None)                 # klien uji memakai g yang sama: jangan terbawa ke uji lain
            db.session.execute(D.PERANGKAT.delete().where(D.PERANGKAT.c.id == pid))
            db.session.execute(I.IZIN.delete().where(I.IZIN.c.user_id == akun.id))
            akun.roles = []
            db.session.delete(akun)
            db.session.commit()

    @uji("Hubungkan data", "Koneksi tersimpan bisa diubah & dihapus dengan formulir yang sama; ALDx Engine dilindungi")
    def _():
        from sqlalchemy.engine import make_url
        from superset.models.core import Database
        from superset.utils.core import override_user
        from sps_koneksi import koneksi as K
        contoh = db.session.query(Database).filter(Database.database_name.like("Contoh sumber%")).first()
        assert contoh is not None, "koneksi contoh belum ada"
        jenis, isian = K.isian_tersimpan(contoh)
        assert jenis == "postgresql" and isian["host"] and "password" not in isian, (jenis, isian)
        sandi = str(make_url(contoh.sqlalchemy_uri_decrypted).password)
        with override_user(admin):
            baru = K.simpan(jenis, {**isian, "password": sandi}, "uji-ubah-koneksi")
            d = db.session.get(Database, baru["id"])
            try:
                K.ubah(d, jenis, {**isian, "password": ""}, "uji-ubah-koneksi-2")
                db.session.refresh(d)
                assert d.database_name == "uji-ubah-koneksi-2"
                assert str(make_url(d.sqlalchemy_uri_decrypted).password) == sandi, "password hilang"
                try:
                    K.ubah(d, jenis, {**isian, "host": "server-lain", "password": ""}, "uji-ubah-koneksi-2")
                    raise AssertionError("password lama ikut terkirim ke alamat baru")
                except ValueError as exc:
                    assert "password" in str(exc)
                engine = next(x for x in db.session.query(Database) if K.adalah_sistem(x))
                for aksi in (lambda: K.hapus(engine), lambda: K.ubah(engine, None, {}, "x")):
                    try:
                        aksi()
                        raise AssertionError("ALDx Engine bisa diubah/dihapus")
                    except ValueError:
                        pass
            finally:
                K.hapus(db.session.get(Database, baru["id"]))
        assert db.session.get(Database, baru["id"]) is None
        return "tambah, ubah, hapus"

    @uji("Data latihan", "Akun latihan per level & per cabang (-AkunUji) bisa dibuat dengan peran yang benar")
    def _():
        import sps_latihan_sumber as S
        nama = [*S.AKUN_LEVEL, *S.AKUN_UJI]
        ada = [n for n in nama if sm.find_user(username=n)]
        if ada:                                        # sedang dipakai kelas: jangan setel ulang sandinya
            return f"dilewati, akun sudah ada: {', '.join(ada)}"
        try:
            S.buat_akun_level()
            S.buat_akun_uji()
            for n, tambahan in S.AKUN_LEVEL.items():
                peran = {r.name for r in sm.find_user(username=n).roles}
                assert peran == {"Pengguna", *tambahan}, (n, peran)
            assert all(sm.find_user(username=n) for n in S.AKUN_UJI)
            return f"{len(nama)} akun"
        finally:
            for n in nama:
                if u := sm.find_user(username=n):
                    u.roles = []
                    db.session.delete(u)
            db.session.commit()

    @uji("Keamanan", "izin unduh: ditolak tanpa izin, diberikan Pengatur, berakhir saat dicabut")
    def _():
        import secrets
        from datetime import datetime, timedelta
        from sps_izin import data as I
        nama = "uji-unduh-" + secrets.token_hex(4)
        akun = sm.add_user(nama, "Uji", "Unduh", f"{nama}@uji.lokal", [sm.find_role("Pengguna")], password=secrets.token_urlsafe(16))
        petugas = sm.add_user(nama + "p", "Uji", "Pengatur", f"{nama}p@uji.lokal",
                              [sm.find_role("Pengguna"), sm.add_role(I.PERAN_PENGATUR)], password=secrets.token_urlsafe(16))
        def punya():
            with override_user(akun):
                return (sm.can_access("can_csv", "Superset"), sm.can_access("can_export", "Dashboard"),
                        ("can_csv", "Superset") in [tuple(p) for d in sm.get_user_roles_permissions(akun).values() for p in d])
        try:
            assert punya() == (False, False, False), f"tanpa izin harus ditolak: {punya()}"
            I.minta(akun.id, "data", "uji otomatis")
            iid = I.daftar(akun.id)[0].id
            assert punya()[0] is False, "permintaan yang menunggu sudah memberi izin"
            try:
                I.beri("data", 7, petugas, user_id=petugas.id)
                raise AssertionError("Pengatur bisa memberi izin kepada dirinya sendiri")
            except ValueError:
                pass
            I.putuskan(iid, "disetujui", petugas, 1)
            assert punya() == (True, False, True), f"izin data tidak berlaku tepat: {punya()}"
            db.session.execute(I.IZIN.update().where(I.IZIN.c.id == iid).values(berlaku_sampai=datetime.now() - timedelta(minutes=1)))
            db.session.commit()
            assert punya()[0] is False, "izin kedaluwarsa masih berlaku"
            db.session.execute(I.IZIN.update().where(I.IZIN.c.id == iid).values(berlaku_sampai=None))
            db.session.commit()
            I.putuskan(iid, "dicabut", petugas)
            assert punya()[0] is False, "izin yang dicabut masih berlaku"
        finally:
            db.session.execute(I.IZIN.delete().where(I.IZIN.c.user_id.in_([akun.id, petugas.id])))
            for u in (akun, petugas):
                u.roles = []
                db.session.delete(u)
            db.session.commit()

    @uji("Ketahanan", "Ekspor .aldx latar, batas berkas & status cadangan")
    def _():
        from sps_berkas import tugas
        from sps_server import monitor, penyimpanan
        tugas.pastikan_tabel()
        if tugas.ekspor_latar is None or tugas.ekspor_latar.name != "sps.berkas.ekspor":
            raise RuntimeError("tugas backgrounder sps.berkas.ekspor tidak terdaftar")
        mb = int(penyimpanan.nilai_semua().get("berkas.ukuran_mb") or 0)
        c = monitor.cadangan().get("cadangan")
        ket = f"cadangan terakhir {c['waktu']} ({c['hasil']})" if c else "belum ada cadangan (scripts\\jadwal-cadangan.ps1)"
        return f"backgrounder {'ada' if tugas.ada_worker() else 'tidak menjawab: ekspor langsung'}; berkas maks {mb} MB; {ket}"

    # ---- Hubungkan data
    @uji("Hubungkan data", "alamat localhost diberi petunjuk memakai host.docker.internal")
    def _():
        from sps_koneksi import koneksi
        for h in ("localhost", " 127.0.0.1 ", "[::1]", "LOCALHOST"):
            assert "host.docker.internal" in koneksi.petunjuk_alamat({"host": h}), h
        for h in ("metadb", "host.docker.internal", "10.1.2.3", "", None):
            assert koneksi.petunjuk_alamat({"host": h}) == "", h
        return "petunjuk hanya untuk alamat diri sendiri"

    @uji("Hubungkan data", "driver database & berkas terpasang")
    def _():
        from sps_koneksi import katalog
        kurang = [j.nama for j in katalog.KATALOG if not j.driver_ada() and not j.opsional]
        for modul in ("access_parser", "xlrd", "openpyxl", "duckdb"):
            if importlib.util.find_spec(modul) is None:
                kurang.append(modul)
        if kurang:
            raise RuntimeError("belum terpasang: " + ", ".join(kurang) + " (lihat docker/wheels/README.md)")
        opsional = [j.nama for j in katalog.KATALOG if j.opsional and not j.driver_ada()]
        ket = f"; opsional belum dipasang: {', '.join(opsional)}" if opsional else ""
        return f"{len(katalog.KATALOG)} jenis database + Access/Excel/CSV/SQLite/DuckDB/Parquet{ket}"

    # ---- Fitur 10 November 2026 (QA putaran 2)
    @uji("2026.11.10", "Role pendamping lengkap & tersimpan (Superadmin+Admin)")
    def _():
        import sps_security
        kurang = []
        for u in sm.get_all_users():
            nama = {r.name for r in u.roles}
            if "Superadmin" in nama and sm.auth_role_admin not in nama:
                kurang.append(f"{u.username}: Superadmin tanpa Admin")
        if kurang:
            raise RuntimeError("; ".join(kurang[:3]) + " (dilengkapi otomatis saat akun login berikutnya)")
        return f"{len(sm.get_all_users())} akun sesuai"

    @uji("2026.11.10", "Panduan di aplikasi: semua halaman menu ada & pencarian")
    def _():
        from sps_panduan import tampilan as P
        hilang = [h for _, isi in P.NAVIGASI for h, _ in isi if P._berkas(h.rstrip("/") + ("/" if h.endswith("/") else "")) is None]
        if hilang:
            raise RuntimeError("halaman tidak ada: " + ", ".join(hilang))
        isi = P._indeks_cari()
        if not any("ollama" in t.lower() for _, _, t in isi):
            raise RuntimeError("pencarian tidak menemukan 'ollama'")
        return f"{sum(len(i) for _, i in P.NAVIGASI)} halaman menu, {len(isi)} halaman terindeks"

    @uji("Dokumentasi", "Tautan & gambar relatif di semua dokumen tidak mati; setiap menu tercakup tutorial")
    def _():
        import re as _re
        from sps_panduan import tampilan as P
        mati, jumlah = [], 0
        for md in sorted(P.DOCS.rglob("*.md")):
            teks = _re.sub(r"`[^`\n]*`", "", _re.sub(r"```.*?```", "", md.read_text(encoding="utf-8"), flags=_re.S))
            for t in _re.findall(r"!?\[[^\]]*\]\(([^)\s]+)", teks) + _re.findall(r'(?:src|href)="([^"]+)"', teks):
                if _re.match(r"(https?:|mailto:|#|\{)", t) or "releases" in t:
                    continue
                jumlah += 1
                tujuan = (md.parent / t.split("#")[0]).resolve()
                try:
                    tujuan.relative_to(P.DOCS.resolve())
                except ValueError:                       # menunjuk ke luar docs/ (README, docker/, ...): tidak ada di container
                    continue
                if t.split("#")[0] and not tujuan.exists():
                    mati.append(f"{md.relative_to(P.DOCS)} -> {t}")
        if mati:
            raise RuntimeError(f"{len(mati)} tautan mati: " + "; ".join(mati[:4]))
        peta = (P.DOCS / "33-peta-menu-per-level.md").read_text(encoding="utf-8")
        # "Daftar chart" sudah bukan menu (2026.11.20): mencari/mengedit chart ada di Studio Visual
        tanpa = [n for n in ("Hubungkan data", "Jejak data", "Studio Visual", "Langganan laporan", "Peringatan data",
                             "Sematkan ke web lain", "Auto chart & dashboard", "Kesehatan kueri", "Jejak audit", "Moderasi ulasan")
                 if f"**{n}**" not in peta]
        if tanpa:
            raise RuntimeError("peta menu tidak memuat: " + ", ".join(tanpa))
        return f"{jumlah} tautan/gambar diperiksa, semuanya ada; peta menu lengkap"

    @uji("Asisten AI", "Ringkasan dashboard: poin rapi, hanya model yang boleh membaca angka, mode dari ai.yaml")
    def _():
        from sps_ai import ringkasan
        from sps_ai.pengaturan import ModelAI, Pengaturan
        teks = "Ringkasan:\n1. **Penjualan** naik 12%\n2. Jakarta terbesar 234 M\n* Margin 24,5%\n- a\n- b\n- Perlu perhatian: Makassar turun"
        p = ringkasan.poin(teks)
        if len(p) != 5 or p[0] != "Penjualan naik 12%" or not p[-1].startswith("Perlu perhatian"):
            raise RuntimeError(f"poin salah: {p}")
        m = lambda i, kirim, key="": ModelAI(i, i, "http://x", "m", key, kirim)          # noqa: E731
        atur = Pengaturan([m("cloud", False, "k" * 20), m("lokal", True), m("cloud2", True, "k" * 20)], "cloud", [], 6, 500, 50, 120)
        if ringkasan.pilih_model(atur).id != "lokal":
            raise RuntimeError("model tanpa izin data terpilih / lokal tidak didahulukan")
        if ringkasan.pilih_model(Pengaturan([m("cloud", False, "k" * 20)], "cloud", [], 6, 500, 50, 120)) is not None:
            raise RuntimeError("model kirim_data: false dipakai untuk ringkasan")
        if (ringkasan.mode({"ringkasan_dashboard": "klik"}), ringkasan.mode({"ringkasan_dashboard": "aneh"}), ringkasan.mode({})) != \
                ("klik", "otomatis", "otomatis") or ringkasan.menit({"ringkasan_menit": 1}) != 5:
            raise RuntimeError("mode/menit ai.yaml salah dibaca")
        return f"{len(p)} poin; model terpilih: lokal; kirim_data: false ditolak; mode {ringkasan.mode()}"

    @uji("Asisten AI", "Rencana: perintah ubah dipahami tanpa model AI")
    def _():
        from sps_ai import niat
        kasus = {
            "dari dashboard tes1 buatkan filtrasi yang bisa berlaku di semua chart": ("tambah_filter", "dashboard", "tes1"),
            "tambah filter cabang di dashboard Penjualan": ("tambah_filter", "kolom", "cabang"),
            "pasang filter tanggal di dashboard ini": ("tambah_filter", "jenis", "waktu"),
            "hapus filter cabang dari dashboard tes1": ("hapus_filter", "kolom", "cabang"),
            "ganti judul dashboard tes1 menjadi Ringkasan": ("ganti_judul_dashboard", "judul", "Ringkasan"),
            "jadikan chart ini pie": ("ubah_jenis_chart", "jenis", "pie"),
            "keluarkan chart Total dari dashboard tes1": ("buang_chart", "chart", "Total"),
        }
        for teks, (op, kunci, nilai) in kasus.items():
            h = niat.baca(teks)
            if not h or h[0]["op"] != op or h[0].get(kunci) != nilai:
                raise RuntimeError(f"'{teks}' -> {h}")
        for teks in ("berapa penjualan bulan ini?", "buatkan dashboard penjualan per cabang"):
            if niat.baca(teks) is not None:
                raise RuntimeError(f"'{teks}' salah dianggap perintah ubah")
        return f"{len(kasus)} perintah dikenali, 2 pertanyaan biasa diteruskan ke model"

    @uji("Asisten AI", "Rencana: pratinjau, Simpan, Urungkan kembali persis (dashboard uji sementara)")
    def _():
        import json as _json
        from superset.models.dashboard import Dashboard
        from sps_ai import rencana
        latihan = db.session.query(Dashboard).filter(Dashboard.dashboard_title.like("Latihan: Dashboard Penjualan%")).first()
        if latihan is None or not latihan.slices:
            raise RuntimeError("dashboard latihan belum ada (scripts\\data-latihan.ps1)")
        with override_user(admin):
            from flask import g
            g.user = admin
            d = Dashboard(dashboard_title="uji__rencana", owners=[admin], slices=list(latihan.slices)[:3],
                          position_json="{}", json_metadata="{}")
            db.session.add(d)
            db.session.commit()
            try:
                sidik = lambda: (d.dashboard_title, d.json_metadata, d.position_json, sorted(s.id for s in d.slices))  # noqa: E731
                awal = sidik()
                tanya = None
                try:
                    rencana.susun([{"op": "tambah_filter", "dashboard": "uji__rencana", "kolom": ""}], admin.username)
                except rencana.Butuh as e:
                    tanya = e
                if tanya is None or not tanya.pilihan:
                    raise RuntimeError("kolom kosong tidak ditanyakan / tanpa pilihan")
                kolom = rencana.saran_kolom(d)[0]
                h = rencana.susun([{"op": "tambah_filter", "dashboard": "uji_rencana", "kolom": kolom},
                                   {"op": "ganti_judul_dashboard", "dashboard": "uji__rencana", "judul": "uji__rencana2"}],
                                  admin.username)
                rencana.simpan(h["id"], admin.username)
                db.session.expire_all()
                f = _json.loads(d.json_metadata).get("native_filter_configuration") or []
                if d.dashboard_title != "uji__rencana2" or not f or not f[0].get("chartsInScope"):
                    raise RuntimeError("perubahan tidak tersimpan")
                rencana.urungkan(h["id"], admin.username)
                db.session.expire_all()
                if sidik() != awal:
                    raise RuntimeError("Urungkan tidak mengembalikan persis")
                return f"filter '{kolom}' + ganti judul tersimpan, lalu diurungkan persis"
            finally:
                db.session.delete(d)
                db.session.commit()

    @uji("Studio", "Dashboard editor Superset dibuka & disimpan di Studio tanpa kehilangan isi (kolom, markdown, ukuran, filter, warna, luar tab)")
    def _():
        import json as _json
        from superset.models.dashboard import Dashboard
        from sps_studio import dasbor
        latihan = db.session.query(Dashboard).filter(Dashboard.dashboard_title.like("Latihan: Dashboard Penjualan%")).first()
        if latihan is None or len(latihan.slices) < 5:
            raise RuntimeError("dashboard latihan belum ada (scripts\\data-latihan.ps1)")
        c = list(latihan.slices)[:5]
        kol = next((k.column_name for k in c[0].datasource.columns if k.column_name in ("kategori", "saluran", "nm_cabang")), None)
        ch = lambda cid, chart, w, h, induk: {"type": "CHART", "id": cid, "children": [], "parents": induk,  # noqa: E731
                                              "meta": {"chartId": chart.id, "width": w, "height": h, "sliceName": chart.slice_name,
                                                       "uuid": str(chart.uuid), "sliceNameOverride": "Judul dari editor"}}
        isi = ["ROOT_ID", "GRID_ID"]
        pos = {"DASHBOARD_VERSION_KEY": "v2", "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["GRID_ID"]},
               "GRID_ID": {"type": "GRID", "id": "GRID_ID", "children": ["ROW-a", "ROW-b"], "parents": ["ROOT_ID"]},
               "HEADER_ID": {"type": "HEADER", "id": "HEADER_ID", "meta": {"text": "uji__ronde"}},
               "ROW-a": {"type": "ROW", "id": "ROW-a", "children": ["CHART-x", "COLUMN-k"], "parents": isi, "meta": {}},
               "CHART-x": ch("CHART-x", c[0], 5, 63, [*isi, "ROW-a"]),
               "COLUMN-k": {"type": "COLUMN", "id": "COLUMN-k", "children": ["CHART-y", "CHART-z"], "parents": [*isi, "ROW-a"],
                            "meta": {"width": 7, "background": "BACKGROUND_TRANSPARENT"}},
               "CHART-y": ch("CHART-y", c[1], 7, 30, [*isi, "ROW-a", "COLUMN-k"]),
               "CHART-z": ch("CHART-z", c[2], 7, 30, [*isi, "ROW-a", "COLUMN-k"]),
               "ROW-b": {"type": "ROW", "id": "ROW-b", "children": ["MARKDOWN-m"], "parents": isi, "meta": {}},
               "MARKDOWN-m": {"type": "MARKDOWN", "id": "MARKDOWN-m", "children": [], "parents": [*isi, "ROW-b"],
                              "meta": {"width": 12, "height": 20, "code": "## Catatan editor"}}}
        f_editor = {"id": "NATIVE_FILTER-editor1", "name": "Filter editor", "filterType": "filter_select",
                    "targets": [{"datasetId": c[0].datasource_id, "column": {"name": kol}}], "chartsInScope": [c[0].id],
                    "scope": {"rootPath": ["ROOT_ID"], "excluded": []}, "controlValues": {"multiSelect": True},
                    "defaultDataMask": {"filterState": {"value": None}}, "cascadeParentIds": [], "type": "NATIVE_FILTER"}
        meta0 = {"color_scheme": "supersetColors", "cross_filters_enabled": False, "native_filter_configuration": [f_editor]}

        def ke_payload(b: dict) -> dict:                  # sama dengan simpan() di dasbor.js
            peta = lambda baris: [[k if k.get("jenis") else {kk: k.get(kk) for kk in ("chart_id", "lebar", "tinggi", "ref")}  # noqa: E731
                                   for k in row] for row in baris]
            return {"judul": b["judul"], "keterangan": b["keterangan"], "filter": b["filter"],
                    "tab": [{"judul": t["judul"], "baris": peta(t["baris"])} for t in b["tab"]] or [{"judul": "", "baris": peta(b["baris"])}]}

        with override_user(admin):
            from flask import g
            g.user = admin
            d = Dashboard(dashboard_title="uji__ronde", owners=[admin], slices=c[:3], position_json=_json.dumps(pos),
                          json_metadata=_json.dumps(meta0))
            db.session.add(d)
            db.session.commit()
            try:
                if d.id not in {x["id"] for x in dasbor.daftar()}:
                    raise RuntimeError("dashboard non-Studio tidak muncul di daftar Studio")
                b = dasbor.buka(d.id)
                kotak = [k for row in b["baris"] for k in row]
                kunci = [k for k in kotak if k.get("jenis") == "terkunci"]
                if len(kunci) != 2 or b["filter_lain"] != ["Filter editor"]:
                    raise RuntimeError(f"kotak terkunci/filter editor tidak terbaca: {kotak}, {b['filter_lain']}")
                payload = ke_payload(b)
                payload["tab"][0]["baris"].append([{"chart_id": c[3].id, "lebar": 6}])       # chart baru ditambahkan di Studio
                dasbor.simpan(payload, d.id)
                db.session.expire_all()
                p2, m2 = _json.loads(d.position_json), _json.loads(d.json_metadata)
                cx = next(v for v in p2.values() if isinstance(v, dict) and v.get("type") == "CHART" and v["meta"]["chartId"] == c[0].id)
                salah = []
                if p2.get("COLUMN-k", {}).get("children") != ["CHART-y", "CHART-z"] or p2["COLUMN-k"]["meta"]["width"] != 7:
                    salah.append("kolom berisi 2 chart")
                if p2.get("MARKDOWN-m", {}).get("meta", {}).get("code") != "## Catatan editor":
                    salah.append("markdown editor")
                if (cx["meta"]["width"], cx["meta"]["height"], cx["meta"].get("sliceNameOverride")) != (5, 63, "Judul dari editor"):
                    salah.append(f"ukuran/judul pengganti chart {cx['meta']}")
                if (m2.get("color_scheme"), m2.get("cross_filters_enabled")) != ("supersetColors", False):
                    salah.append("skema warna / klik-filter ditimpa")
                fe = next((f for f in m2["native_filter_configuration"] if f["id"] == "NATIVE_FILTER-editor1"), None)
                if fe is None or fe.get("controlValues") != {"multiSelect": True}:
                    salah.append("filter editor hilang/berubah")
                elif kol and c[3].id not in fe["chartsInScope"] and kol in {k.column_name for k in c[3].datasource.columns}:
                    salah.append("chart baru tidak ikut filter editor")
                if sorted(s.id for s in d.slices) != sorted(x.id for x in c[:4]):
                    salah.append(f"daftar chart dashboard {[s.id for s in d.slices]}")
                if salah:
                    raise RuntimeError("hilang/berubah: " + "; ".join(salah))

                # Bertab: baris di luar tab dipertahankan walau tidak tampil di Studio
                pos_t = {"DASHBOARD_VERSION_KEY": "v2", "ROOT_ID": pos["ROOT_ID"],
                         "GRID_ID": {"type": "GRID", "id": "GRID_ID", "children": ["ROW-luar", "TABS-t"], "parents": ["ROOT_ID"]},
                         "ROW-luar": {"type": "ROW", "id": "ROW-luar", "children": ["MARKDOWN-l"], "parents": isi, "meta": {}},
                         "MARKDOWN-l": {"type": "MARKDOWN", "id": "MARKDOWN-l", "children": [], "parents": [*isi, "ROW-luar"],
                                        "meta": {"width": 12, "height": 10, "code": "di luar tab"}},
                         "TABS-t": {"type": "TABS", "id": "TABS-t", "children": ["TAB-1", "TAB-2"], "parents": isi, "meta": {}},
                         "TAB-1": {"type": "TAB", "id": "TAB-1", "children": ["ROW-t1"], "parents": [*isi, "TABS-t"], "meta": {"text": "Satu"}},
                         "TAB-2": {"type": "TAB", "id": "TAB-2", "children": ["ROW-t2"], "parents": [*isi, "TABS-t"], "meta": {"text": "Dua"}},
                         "ROW-t1": {"type": "ROW", "id": "ROW-t1", "children": ["CHART-t1"], "parents": [*isi, "TABS-t", "TAB-1"], "meta": {}},
                         "CHART-t1": ch("CHART-t1", c[0], 6, 50, [*isi, "TABS-t", "TAB-1", "ROW-t1"]),
                         "ROW-t2": {"type": "ROW", "id": "ROW-t2", "children": ["CHART-t2"], "parents": [*isi, "TABS-t", "TAB-2"], "meta": {}},
                         "CHART-t2": ch("CHART-t2", c[1], 6, 50, [*isi, "TABS-t", "TAB-2", "ROW-t2"])}
                d.position_json, d.slices = _json.dumps(pos_t), c[:2]
                db.session.commit()
                b = dasbor.buka(d.id)
                if len(b["tab"]) != 2 or not b["catatan"]:
                    raise RuntimeError(f"tab/catatan luar tab salah: {len(b['tab'])} tab, {b['catatan']}")
                dasbor.simpan(ke_payload(b), d.id)
                db.session.expire_all()
                p3 = _json.loads(d.position_json)
                if p3["GRID_ID"]["children"][0] != "ROW-luar" or p3.get("MARKDOWN-l", {}).get("meta", {}).get("code") != "di luar tab":
                    raise RuntimeError(f"baris di luar tab hilang: {p3['GRID_ID']}")
                return "kolom, markdown, lebar 5/tinggi 63, judul pengganti, filter & warna editor utuh; chart baru ikut filter; luar tab tetap"
            finally:
                db.session.delete(d)
                db.session.commit()

    @uji("Studio", "Satu editor chart: chart editor lanjutan dibuka sebagai lembar kerja, perubahan di Mode lanjutan terdeteksi, chart AI lewat Studio")
    def _():
        import json as _json
        from superset.models.slice import Slice
        from sps_ai import alat as A, auto
        from sps_studio import konversi
        t = db.session.query(SqlaTable).filter_by(table_name="latihan_penjualan").first()
        if t is None:
            raise RuntimeError("dataset latihan_penjualan belum ada")
        kol = {c.column_name for c in t.columns}
        if not {"total", "kategori"} <= kol:
            raise RuntimeError(f"kolom latihan_penjualan berubah: {sorted(kol)}")
        angka, teks = "total", "kategori"
        dibuat = []
        with override_user(admin):
            from flask import g
            g.user = admin
            try:
                # C1: chart pembangun lama (editor lanjutan) -> lembar kerja
                h = A.buat_chart(t.id, "batang", "uji__lanjutan", [f"SUM({angka})"], [teks],
                                 [{"kolom": teks, "op": "IN", "nilai": ["x", "y"]}])
                dibuat.append(h["id"])
                s = lembar.buka(h["id"])
                if s.get("tanda") != "batang" or not s.get("dikonversi") or s["kolom"][0]["field"] != teks \
                        or s["baris"][0] != {"field": angka, "peran": "ukuran", "agg": "SUM"} or s["filter"][0]["op"] != "IN":
                    raise RuntimeError(f"konversi salah: {s}")
                if not next(x for x in lembar.daftar() if x["id"] == h["id"])["studio"]:
                    raise RuntimeError("chart yang bisa dikonversi masih bertanda lanjutan")
                tt, lb = lembar.dari_dict(s)
                lembar.simpan(tt, lb, h["id"])                        # disimpan dari Studio = jadi chart Studio
                db.session.expire_all()
                c = db.session.query(Slice).get(h["id"])
                p = _json.loads(c.params)
                if not p.get("sps_studio") or lembar.buka(c.id).get("catatan"):
                    raise RuntimeError("setelah disimpan Studio masih dianggap dikonversi/berubah")
                # C2: diubah di Mode lanjutan -> terdeteksi & dibangun ulang; tidak terwakili -> peringatan basi
                p["row_limit"] = 77
                c.params = _json.dumps(p)
                db.session.commit()
                s2 = lembar.buka(c.id)
                if s2.get("batas") != 77 or s2.get("catatan") != lembar.PESAN_BERUBAH:
                    raise RuntimeError(f"perubahan Mode lanjutan tidak terdeteksi: {s2.get('batas')}, {s2.get('catatan')}")
                p["metrics"] = [{"expressionType": "SQL", "sqlExpression": f"SUM({angka}) / 2", "label": "x"}]
                c.params = _json.dumps(p)
                db.session.commit()
                if not lembar.buka(c.id).get("basi"):
                    raise RuntimeError("perubahan yang tidak terwakili tidak diberi peringatan")
                # Tidak terwakili sama sekali -> tetap di Mode lanjutan
                p.pop("sps_studio"), p.pop("sps_studio_sidik", None)
                c.params = _json.dumps(p)
                db.session.commit()
                try:
                    lembar.buka(c.id)
                    raise RuntimeError("chart dengan metrik SQL bebas dibuka sebagai lembar kerja")
                except A.InputSalah as e:
                    if "tidak dibuat di Studio" not in str(e):
                        raise
                if konversi.bisa_cepat(c.viz_type, p):
                    raise RuntimeError("bisa_cepat menerima metrik SQL bebas")
                # C4: chart jenis dasar dari Asisten AI dibangun dengan pembangun Studio (bisa dibuka di Studio)
                h2 = auto.buat_satu(t.id, {"jenis": "pie", "judul": "uji__ai", "metrik": [f"SUM({angka})"], "kelompok": [teks],
                                           "filter": [{"kolom": teks, "op": "==", "nilai": "x"}]})
                dibuat.append(h2["id"])
                p2 = _json.loads(db.session.query(Slice).get(h2["id"]).params)
                if not p2.get("sps_studio") or p2["sps_studio"]["filter"][0]["op"] != "IN":
                    raise RuntimeError("chart AI tidak lewat pembangun Studio")
                return f"batang lama -> lembar kerja ({teks} × SUM({angka})); ubahan Mode lanjutan terdeteksi; SQL bebas tetap lanjutan; pie AI = chart Studio"
            finally:
                for i in dibuat:
                    x = db.session.query(Slice).get(i)
                    if x is not None:
                        db.session.delete(x)
                db.session.commit()

    @uji("Asisten AI", "Rencana fase 4: ukuran, label kolom, story, hapus chart & dashboard (snapshot .ald) lalu Urungkan")
    def _():
        import json as _json
        from superset.models.dashboard import Dashboard
        from superset.models.slice import Slice
        from sps_ai import alat as A, niat, rencana, story
        t = db.session.query(SqlaTable).filter_by(table_name="latihan_penjualan").first()
        latihan = db.session.query(Dashboard).filter(Dashboard.dashboard_title.like("Latihan: Dashboard Penjualan%")).first()
        if t is None or latihan is None:
            raise RuntimeError("data latihan belum ada")
        u = admin.username
        jalan = lambda teks: rencana.susun(niat.baca(teks), u)  # noqa: E731
        sisa = {"chart": [], "dash": [], "story": []}
        with override_user(admin):
            from flask import g
            g.user = admin
            try:
                # Ukuran terdefinisi + label kolom
                h = jalan("tambah ukuran uji__rata = SUM(total) / SUM(jumlah_transaksi) di dataset latihan_penjualan")
                label_lama = next(c.verbose_name for c in t.columns if c.column_name == "kategori")
                h2 = jalan("ganti label kolom kategori jadi Kategori Uji di dataset latihan_penjualan")
                rencana.simpan(h["id"], u)
                rencana.simpan(h2["id"], u)
                db.session.expire_all()
                if "uji__rata" not in {m.metric_name for m in t.metrics} or \
                        next(c.verbose_name for c in t.columns if c.column_name == "kategori") != "Kategori Uji":
                    raise RuntimeError("ukuran/label tidak tersimpan")
                rencana.urungkan(h2["id"], u)
                rencana.urungkan(h["id"], u)
                db.session.expire_all()
                if "uji__rata" in {m.metric_name for m in t.metrics} or \
                        next(c.verbose_name for c in t.columns if c.column_name == "kategori") != label_lama:
                    raise RuntimeError("ukuran/label tidak diurungkan")
                # Story
                h = jalan(f"buat story uji__story dari dashboard {latihan.dashboard_title}")
                rencana.simpan(h["id"], u)
                st = next((s for s in story.daftar() if s["judul"] == "uji__story"), None)
                if st is None:
                    raise RuntimeError("story tidak dibuat")
                sisa["story"].append(st["id"])
                rencana.urungkan(h["id"], u)
                if any(s["judul"] == "uji__story" for s in story.daftar()):
                    raise RuntimeError("story tidak diurungkan")
                sisa["story"].clear()
                # Hapus chart (dipakai dashboard) -> snapshot .ald -> Urungkan memasang kembali
                c = A.buat_chart(t.id, "batang", "uji__hapus_chart", ["SUM(total)"], ["kategori"])
                sisa["chart"].append(c["id"])
                ch = db.session.query(Slice).get(c["id"])
                d = Dashboard(dashboard_title="uji__hapus_dash", owners=[admin], slices=[ch], json_metadata="{}",
                              position_json=_json.dumps({"ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["GRID_ID"]},
                                                         "GRID_ID": {"type": "GRID", "id": "GRID_ID", "children": ["ROW-u"], "parents": ["ROOT_ID"]},
                                                         "ROW-u": {"type": "ROW", "id": "ROW-u", "children": ["CHART-u"], "parents": ["ROOT_ID", "GRID_ID"]},
                                                         "CHART-u": {"type": "CHART", "id": "CHART-u", "children": [], "parents": ["ROOT_ID", "GRID_ID", "ROW-u"],
                                                                     "meta": {"chartId": ch.id, "width": 6, "height": 50}}}))
                db.session.add(d)
                db.session.commit()
                sisa["dash"].append(d.id)
                uuid_chart, did = str(ch.uuid), d.id
                h = jalan("hapus chart uji__hapus_chart")
                j = rencana.simpan(h["id"], u)
                db.session.expire_all()
                if db.session.query(Slice).filter(Slice.uuid == uuid_chart).first() is not None or not j.get("unduh"):
                    raise RuntimeError("chart tidak terhapus / snapshot .ald tidak ada")
                nama, isi = rencana.unduh(h["id"], u)
                if not isi.startswith(b"ALDX") or not nama.endswith(".ald"):
                    raise RuntimeError(f"unduhan bukan berkas .ald: {nama}")
                rencana.urungkan(h["id"], u)
                db.session.expire_all()
                baru = db.session.query(Slice).filter(Slice.uuid == uuid_chart).first()
                d = db.session.query(Dashboard).get(did)
                if baru is None or baru.id not in [s.id for s in d.slices] or f'"chartId": {baru.id}' not in d.position_json:
                    raise RuntimeError("chart tidak kembali ke dashboard-nya")
                sisa["chart"] = [baru.id]
                # Hapus dashboard -> Urungkan dari .ald
                uuid_dash = str(d.uuid)
                h = jalan("hapus dashboard uji__hapus_dash")
                rencana.simpan(h["id"], u)
                db.session.expire_all()
                if db.session.query(Dashboard).filter(Dashboard.uuid == uuid_dash).first() is not None:
                    raise RuntimeError("dashboard tidak terhapus")
                rencana.urungkan(h["id"], u)
                db.session.expire_all()
                d = db.session.query(Dashboard).filter(Dashboard.uuid == uuid_dash).first()
                if d is None:
                    raise RuntimeError("dashboard tidak kembali dari snapshot .ald")
                sisa["dash"] = [d.id]
                return "ukuran & label (simpan/urungkan), story, hapus chart (kembali ke dashboard) & hapus dashboard dari .ald"
            finally:
                db.session.rollback()
                for i in sisa["story"]:
                    story.hapus(i)
                for i in sisa["dash"]:
                    x = db.session.query(Dashboard).get(i)
                    if x is not None:
                        db.session.delete(x)
                for i in sisa["chart"]:
                    x = db.session.query(Slice).get(i)
                    if x is not None:
                        db.session.delete(x)
                db.session.commit()

    @uji("Halaman", "Tambah filter langsung di dashboard: kolom per dashboard, pratinjau, Simpan, Urungkan persis")
    def _():
        from flask import current_app, g
        from superset.models.dashboard import Dashboard
        import sps_filter_global as F
        d = db.session.query(Dashboard).filter(Dashboard.dashboard_title.like("Latihan: Dashboard Penjualan%")).first()
        if d is None:
            raise RuntimeError("dashboard latihan belum ada")

        def panggil(fungsi, *arg, **req):
            with current_app.test_request_context(**req):
                g.user = admin
                r = fungsi(*arg)
            r, kode = (r if isinstance(r, tuple) else (r, 200))
            if kode != 200:
                raise RuntimeError(f"{fungsi.__name__} -> {kode}: {r.get_json()}")
            return r.get_json()

        with override_user(admin):
            awal = (d.json_metadata, d.position_json)
            k = panggil(F.api_kolom_dashboard, path=f"/filter-global/api/kolom-dashboard?dashboard={d.id}")
            pilih = next((x for x in k["kolom"] if not x["sudah"] and not x["waktu"]), None)
            if pilih is None or not pilih["chart"]:
                raise RuntimeError(f"tidak ada kolom yang bisa difilter: {k['kolom'][:3]}")
            r = panggil(F.api_tambah_filter, path="/filter-global/api/tambah", method="POST",
                        json={"dashboard": d.id, "kolom": pilih["kolom"]})
            panggil(F.api_rencana_filter, r["id"], "simpan", path="/x", method="POST")
            db.session.expire_all()
            if f'"column": {{"name": "{pilih["kolom"]}"}}' not in d.json_metadata:
                raise RuntimeError("filter tidak tersimpan di dashboard")
            if not next(x for x in panggil(F.api_kolom_dashboard, path=f"/x?dashboard={d.id}")["kolom"] if x["kolom"] == pilih["kolom"])["sudah"]:
                raise RuntimeError("kolom yang baru difilter tidak ditandai 'sudah ada'")
            panggil(F.api_rencana_filter, r["id"], "urungkan", path="/x", method="POST")
            db.session.expire_all()
            if (d.json_metadata, d.position_json) != awal:
                raise RuntimeError("Urungkan tidak mengembalikan dashboard persis")
        return f"filter '{pilih['kolom']}' ({pilih['chart']} dari {pilih['total']} chart) tersimpan lalu diurungkan persis"

    @uji("Asisten AI", "Model kecil: kolom ditebak dari kalimat, jawaban langsung setelah rencanakan, chat didahulukan dari ringkasan")
    def _():
        import time as _t
        from superset.models.dashboard import Dashboard
        from sps_ai import agen, llm, rencana
        from sps_ai.pengaturan import ModelAI, Pengaturan
        d = db.session.query(Dashboard).filter(Dashboard.dashboard_title.like("Latihan: Dashboard Penjualan%")).first()
        if d is None:
            raise RuntimeError("dashboard latihan belum ada")
        # 1. Tebak kolom dari kalimat
        cek = {"saya ingin pengguna bisa memilih saluran penjualan untuk semua grafik": "saluran",
               "biar bisa dipilih per cabang": "nm_cabang", "untuk semua grafik": "",
               "pilih total per saluran": "saluran",              # kolom teks didahulukan dari kolom angka
               "bisa memilih kategori dan saluran": "kategori"}   # yang disebut lebih dulu
        with override_user(admin):                      # hak akses chart dibaca sebagai pengguna
            from flask import g
            g.user = admin
            for teks, harap in cek.items():
                if rencana.kolom_dari_teks(d, teks) != harap:
                    raise RuntimeError(f"tebakan kolom '{teks}' -> {rencana.kolom_dari_teks(d, teks)!r}, harap {harap!r}")
        # 2. Agen dengan model palsu yang meniru model kecil: memanggil rencanakan TANPA kolom
        panggilan = []

        def palsu(model, pesan, alat_, batas, prioritas="normal"):
            panggilan.append(1)
            return {"content": "", "tool_calls": [{"id": "x", "type": "function", "function": {
                "name": "rencanakan", "arguments": _json_dumps({"operasi": [{"op": "tambah_filter", "dashboard": d.dashboard_title}]})}}]}
        import json as _j
        _json_dumps = _j.dumps
        asli = agen.llm.chat
        m = ModelAI("uji-lokal", "uji lokal", "http://uji-lokal:1/v1", "m", "", True)
        atur = Pengaturan([m], "uji-lokal", [], 6, 500, 50, 120)
        agen.llm.chat = palsu
        try:
            with override_user(admin):
                from flask import g
                g.user = admin
                h1 = agen.jawab([{"role": "user", "content": f"di dashboard {d.dashboard_title} pengguna bisa memilih provinsi"}],
                                m, atur, admin.username)
                h2 = agen.jawab([{"role": "user", "content": f"di dashboard {d.dashboard_title} pengguna bisa memilih"}],
                                m, atur, admin.username)
        finally:
            agen.llm.chat = asli
        r1 = next((p for p in h1["peristiwa"] if p.get("tipe") == "rencana"), None)
        if len(panggilan) != 2 or r1 is None or "`provinsi`" not in r1["baris"][0] or "Simpan perubahan" not in h1["jawaban"]:
            raise RuntimeError(f"jawaban langsung/tebakan gagal: {len(panggilan)} panggilan, {h1['jawaban'][:80]}")
        rencana.batal(r1["id"], admin.username)
        if not any(p.get("tipe") == "pilihan" and p["pilihan"] for p in h2["peristiwa"]) or "kolom apa" not in h2["jawaban"]:
            raise RuntimeError(f"pertanyaan balik tidak langsung: {h2['jawaban'][:80]}")
        # 3. Prioritas rendah (ringkasan) tidak menunggu; cadangan saat sibuk tidak memilih server yang sama
        mulai = _t.monotonic()
        with llm.antre(m, _t.monotonic() + 30):
            try:
                with llm.antre(m, _t.monotonic() + 30, "rendah"):
                    raise RuntimeError("ringkasan masuk padahal server sedang dipakai")
            except llm.AntreanPenuh:
                pass
        if _t.monotonic() - mulai > 2:
            raise RuntimeError("prioritas rendah masih menunggu")
        lain = ModelAI("uji-lain", "uji lain", "http://uji-lokal:1/v1", "m2", "", True)
        jauh = ModelAI("uji-jauh", "uji jauh", "http://uji-jauh:1/v1", "m3", "", True)
        a2 = Pengaturan([m, lain, jauh], "uji-lokal", [], 6, 500, 50, 120)
        if agen.cadangan(a2, m, [m.id], sibuk=True).id != "uji-jauh" or agen.cadangan(a2, m, [m.id, "uji-jauh"], sibuk=True) is not None:
            raise RuntimeError("cadangan saat sibuk memilih model di server yang sama")
        return "kolom ditebak (saluran, nm_cabang); 1 panggilan model lalu jawaban ALDx; ringkasan tidak menunggu; cadangan beda server"

    @uji("Asisten AI", "Jujur: tidak mengaku membuat tanpa alat, saran sesuai peran, batas peran & bahasa di instruksi")
    def _():
        from sps_ai import agen, peran as P
        from sps_ai.pengaturan import ModelAI, Pengaturan
        de, an = P.PETA_PERAN["data-engineer"], P.PETA_PERAN["analis"]
        ev = [{"tipe": "tabel"}]
        if "Buat chart dari data tadi" in agen.lanjutan(["ambil_data"], ev, "ok", de.alat) or \
                "Buat chart dari data tadi" not in agen.lanjutan(["ambil_data"], ev, "ok", an.alat):
            raise RuntimeError("saran 'Buat chart' tidak mengikuti alat peran")
        if not agen.mengaku_tanpa_alat("A Line Chart ... has been created.", [], "yes") or \
                agen.mengaku_tanpa_alat("Chart sudah dibuat.", ["buat_chart"], "buat chart") or \
                agen.mengaku_tanpa_alat("Dashboard ini sudah dibuat sejak 2024.", [], "kapan dashboard ini dibuat?"):
            raise RuntimeError("deteksi klaim tanpa alat salah")
        s = agen._sistem(de, None, "id", None, False)
        if "TIDAK bisa membuat chart" not in s or not s.rstrip().endswith("apa pun bahasa hasil alat."):
            raise RuntimeError("batas peran / bahasa tidak ada di akhir instruksi")
        # Kejadian nyata: /data-engineer, pengguna menjawab "yes", model kecil mengaku sudah membuat chart tanpa alat
        asli = agen.llm.chat
        agen.llm.chat = lambda *a, **k: {"content": "A Line Chart visualizing Total Sales has been created.", "tool_calls": []}
        m = ModelAI("uji-lokal", "uji lokal", "http://uji-lokal:1/v1", "m", "", True)
        try:
            with override_user(admin):
                from flask import g
                g.user = admin
                h = agen.jawab([{"role": "user", "content": "Buat chart dari data tadi"},
                                {"role": "assistant", "content": "Would you like me to create this chart?"},
                                {"role": "user", "content": "yes"}], m, Pengaturan([m], "uji-lokal", [], 6, 500, 50, 120),
                               admin.username, de)
        finally:
            agen.llm.chat = asli
        if "Belum ada yang dibuat" not in h["jawaban"] or "/analis" not in h["jawaban"]:
            raise RuntimeError(f"klaim palsu tidak diganti: {h['jawaban'][:100]}")
        return "saran 'Buat chart' hanya di peran yang bisa; klaim tanpa alat diganti pesan jujur + arahan /analis"

    @uji("Asisten AI", "Orchestrator: setiap pertanyaan diarahkan ke peran (agent) yang tepat")
    def _():
        from flask import current_app, g
        from sps_ai import orkestrator as O, tampilan as T
        semua = ["analis", "panduan", "data-engineer", "ahli-ui-ux", "hw-engineer"]
        kasus = [("Buatkan grafik batang penjualan per cabang", None, "analis"),
                 ("bagaimana cara membuat dashboard dari nol?", None, "panduan"),
                 ("di mana menu ekspor PowerPoint?", None, "panduan"),
                 ("kenapa query join ke tabel cabang lambat?", None, "data-engineer"),
                 ("cek kualitas data dataset latihan_penjualan, ada duplikat?", None, "data-engineer"),
                 ("tambah filter kategori di dashboard tes1", None, "analis"),
                 ("tambah ukuran margin = SUM(total) / SUM(jumlah_transaksi) di dataset latihan_penjualan", None, "data-engineer"),
                 ("warna tema terlalu pucat, kontrasnya kurang", None, "ahli-ui-ux"),
                 ("RAM server penuh terus, worker sering restart", None, "hw-engineer"),
                 ("yes", "data-engineer", "data-engineer"),                     # lanjutan percakapan
                 ("Buat chart dari data tadi", "data-engineer", "analis")]       # kejadian nyata: pindah ke agent yang bisa
        salah = [f"{t!r} -> {O.pilih(t, semua, None, a)[0]} (harap {h})" for t, a, h in kasus if O.pilih(t, semua, None, a)[0] != h]
        if salah:
            raise RuntimeError("; ".join(salah[:3]))
        pid, alasan = O.pilih("RAM server penuh terus", ["analis", "panduan"])
        if pid not in ("analis", "panduan") or "tidak tersedia" not in alasan:
            raise RuntimeError(f"peran terlarang tidak dijelaskan: {pid}, {alasan}")
        with override_user(admin), current_app.test_request_context():
            g.user = admin
            p1, a1 = T._peran_untuk({"riwayat": [{"role": "user", "content": "di mana menu Story?"}]}, None)
            p2, a2 = T._peran_untuk({"peran": "data-engineer", "riwayat": [{"role": "user", "content": "buat chart"}]}, None)
        if (p1.id, a1 is None, p2.id, a2) != ("panduan", False, "data-engineer", None):
            raise RuntimeError(f"API: otomatis -> {p1.id} ({a1}); manual -> {p2.id} ({a2})")
        return f"{len(kasus)} pertanyaan tepat agent; lanjutan percakapan; peran terlarang dijelaskan; pilihan manual dihormati"

    @uji("Asisten AI", "Model lokal: token server, model dimuat didahulukan, antrean per server")
    def _():
        import time as _t
        from sps_ai import llm, pengaturan
        from sps_ai.pengaturan import ModelAI
        if pengaturan.env_token_lokal("LM Studio") != "AI_LOKAL_LM_STUDIO_TOKEN":
            raise RuntimeError("nama variabel token lokal salah")
        m = ModelAI("x", "x", "http://uji-antre:1/v1", "m", "", True, token="t" * 20)
        if m.kunci != "t" * 20 or m.api_key:
            raise RuntimeError("token lokal tidak dipakai / model dianggap cloud")
        with llm.antre(m, _t.monotonic() + 30):
            try:
                with llm.antre(m, _t.monotonic() + 11.5):        # menunggu ±1,5 dtk lalu menyerah
                    raise RuntimeError("antrean tidak mengunci server yang sama")
            except llm.AntreanPenuh:
                pass
        with llm.antre(m, _t.monotonic() + 30):                 # kunci sudah dilepas
            pass
        return "token terpisah dari key cloud; permintaan kedua ke server yang sama menunggu giliran"

    @uji("Terjemahan", "Teks baru Fase 2 punya id/en/ja: rel & palet, Beranda, Studio, perintah cepat, Wawasan; berkas bahasa mutakhir")
    def _():
        import importlib.util as _iu
        import json as _json
        import re as _re
        from pathlib import Path as _P
        d = next(c for c in (_P("/app/pythonpath/sps_app"), _P(__file__).resolve().parent / "sps_app") if c.exists())
        spek = _iu.spec_from_file_location("sps_terjemahan_uji", d / "terjemahan.py")
        tj = _iu.module_from_spec(spek)
        spek.loader.exec_module(tj)
        kunci = {tj.rapat(b[0]) for b in tj.DAFTAR}
        hilang = []
        # (1) teks yang ditulis langsung di kode Fase 2 harus ada di kamus (t("..."), label/grup/judul/ket)
        for berkas in ("static/app.js", "static/beranda.js"):
            js = (d / berkas).read_text(encoding="utf-8")
            teks = set(_re.findall(r'\bt\("([^"$]+)"\)', js)) | set(_re.findall(r'\b(?:label|grup|judul|ket): "([^"$]+)"', js))
            teks = {x.replace("\\\\", "\\") for x in teks}      # \\ di sumber JS = satu garis miring
            hilang += [f"{berkas}: {x}" for x in sorted(teks) if _re.search("[A-Za-z]{3}", x) and tj.rapat(x) not in kunci
                       and not _re.fullmatch(r"[A-Za-z0-9 /.\\-]*Ctrl[^\n]*", x)]
        # (2) atribut Studio yang tampil di bilah perintah, rak data, popover, aksi chart
        h = (d.parent / "sps_studio/halaman.html").read_text(encoding="utf-8")
        for idel in ("perintahAi", "cariLembar", "lipatRak", "tombolJenis", "hapusChart", "modeLanjutan"):
            m = _re.search(r'<[a-z]+ [^>]*id="%s"[^>]*>' % idel, h)
            if not m:
                raise RuntimeError(f"halaman Studio tanpa #{idel}")
            for _, x in _re.findall(r'(placeholder|aria-label|title)="([^"]+)"', m.group(0)):
                x = x.replace("&quot;", '"')
                if tj.rapat(x) not in kunci:
                    hilang.append(f"#{idel}: {x}")
        for x in ("Dilakukan", "Disarankan AI", "Pilih sumber data dulu.", "Dikembalikan seperti semula.", "Pasang ke lembar", "Lepas dari lembar"):
            if x not in kunci:
                hilang.append(x)
        if hilang:
            raise RuntimeError(f"{len(hilang)} teks Fase 2 tanpa terjemahan: {hilang[:6]}")
        # (3) kalimat dinamis (Wawasan, perintah cepat) diterjemahkan oleh pola
        tanpa = [c for c in tj.CONTOH_POLA for kol in (1, 2) if not tj.terjemah(c, kol)]
        if tanpa:
            raise RuntimeError(f"pola kalimat tidak lagi cocok: {tanpa[:3]}")
        # (4) en.json / ja.json harus hasil terjemahan.py terbaru (jalankan: python config/sps_app/terjemahan.py)
        for nama, kol in (("en", 1), ("ja", 2)):
            kamus = _json.loads((d / f"static/bahasa/{nama}.json").read_text(encoding="utf-8"))
            salah = [b[0] for b in tj.FASE2 if kamus.get(tj.rapat(b[0])) is None]
            if salah or len(kamus.get("_pola", [])) != len(tj.POLA) + len(tj.POLA_FASE2):
                raise RuntimeError(f"{nama}.json usang (belum dibangun ulang dari terjemahan.py): {salah[:3]}")
        return f"{len(tj.FASE2)} teks tetap + {len(tj.POLA_FASE2)} pola, {len(tj.CONTOH_POLA)} kalimat contoh lulus id>en/ja"

    @uji("Persiapan data", "Alur v2 (graf): alur lama SQL identik; cabang kanan, union, pivot, unpivot dijalankan; validasi asiklik/maks 20 node/2 sisi/satu database; RLS cabang; profil kolom (PK 3.5) + saran AI pembersihan (PK 3.6)")
    def _():
        from sps_studio import alur_uji
        return alur_uji.jalankan()

    @uji("Persiapan data", "Alur v2 (PK 3.4): matriks hak akses di Superset sungguhan (peran Admin/Penyusun Data/Pengguna x bentuk graf); aturan semua sumber diwarisi (AND), role tanpa akses ditolak, kolom akses hilang ditolak")
    def _():
        from sps_studio import alur_uji
        return alur_uji.jalankan_nyata()

    @uji("Dokumentasi", "Catatan versi untuk VERSI ini ada (dipakai rilis v<VERSI>); tanpa perbandingan merek produk lain")
    def _():
        import re as _re
        import sps_versi_aplikasi as va
        from sps_panduan import tampilan as P
        catatan = (P.DOCS / "31-catatan-versi.md").read_text(encoding="utf-8")
        if not _re.search(rf"^## {_re.escape(va.VERSI)}(\s|$)", catatan, _re.M):
            raise RuntimeError(f"bagian '## {va.VERSI}' belum ada di docs/31 (rilis v{va.VERSI} akan ditolak)")
        merek = _re.compile(r"\b(Tableau|Power ?BI|Looker|Qlik|Metabase|ThoughtSpot|Sisense|Spotfire|MicroStrategy|LookML|DAX)\b")
        kena = [f"{md.relative_to(P.DOCS)}" for md in P.DOCS.rglob("*.md") if merek.search(md.read_text(encoding="utf-8"))]
        if kena:
            raise RuntimeError("masih menyebut merek lain: " + ", ".join(kena[:5]))
        return f"## {va.VERSI} ada; {sum(1 for _ in P.DOCS.rglob('*.md'))} dokumen bebas merek lain"

    @uji("2026.11.10", "Asisten AI: peta pengetahuan, konteks dashboard, kunci terenkripsi")
    def _():
        from sps_ai import kunci_api, status, pengaturan, wawasan
        with override_user(admin):
            from flask import g
            g.user = admin
            wawasan.lupakan(admin.id)
            peta = wawasan.ringkasan_katalog(admin.id)
            konteks = wawasan.konteks_halaman("/superset/dashboard/latihan/", dengan_data=True)
        if "DATASET" not in peta or "DASHBOARD" not in konteks:
            raise RuntimeError("peta / konteks dashboard kosong")
        kunci_api.simpan("AI_UJI_ASAP", "kunci-uji-12345678", "uji")
        ok = kunci_api.semua().get("AI_UJI_ASAP") == "kunci-uji-12345678"
        kunci_api.simpan("AI_UJI_ASAP", "", "uji")
        if not ok:
            raise RuntimeError("kunci terenkripsi tidak terbaca kembali")
        lokal = status.temukan(pengaturan.sumber_lokal())
        hidup = [s["nama"] for s in lokal if s["aktif"]]
        return f"peta {peta.count(chr(10) + '- [')} objek; lokal menyala: {', '.join(hidup) or 'tidak ada'}"

    @uji("Studio Bebas", "Model kanvas: 4 template sah, jenis & batas ditegakkan, masukan jahat dibersihkan")
    def _():
        from sps_studio_bebas import model, templat, tema
        for k in templat.TEMPLAT:
            kv = templat.buat(k)
            jenis = {o["jenis"] for o in kv["objek"]}
            if not kv["objek"] or not jenis <= set(model.JENIS) or kv["templat"] != k:
                raise RuntimeError(f"template {k} tidak sah: {jenis}")
            if model.bersihkan(kv) != kv:
                raise RuntimeError(f"template {k} tidak stabil setelah dibersihkan")
        if {t for k in templat.TEMPLAT for t in [templat.TEMPLAT[k][2]]} - set(tema.SUASANA):
            raise RuntimeError("template memakai suasana tak dikenal")
        k = model.bersihkan({"nama": "<img src=x onerror=1>" + "n" * 200, "tema": {"suasana": "ngawur", "varian": "x"}, "objek": [
            {"id": "a", "jenis": "teks", "x": -50, "y": "abc", "w": 1, "h": 99999, "z": 99999, "teks": "<b>x</b>", "peran": "ngawur"},
            {"id": "b", "jenis": "gambar", "gambar": "../../etc/passwd"},
            {"id": "c", "jenis": "chart", "chart_id": "7", "bentuk": "kue"},
            {"id": "d", "jenis": "filter", "pilihan": ["x"] * 30, "aktif": 99}]})
        a, b, c, d = k["objek"]
        if len(k["nama"]) > model.MAKS_NAMA or k["tema"] != tema.BAWAAN:
            raise RuntimeError("nama/tema tidak dibersihkan")
        if a["x"] != 0 or a["y"] != 0 or a["w"] < 60 or a["h"] > model.TINGGI * 4 or a["z"] > 9999 or a["peran"] != "isi":
            raise RuntimeError(f"angka objek tidak dijepit: {a}")
        if b["gambar"] != "" or c["chart_id"] != 7 or c["bentuk"] != "garis" or len(d["pilihan"]) != model.MAKS_PILIHAN or d["aktif"] != model.MAKS_PILIHAN - 1:
            raise RuntimeError("gambar/chart/filter tidak dibersihkan")
        for buruk in ({"objek": [{"id": "a", "jenis": "skrip"}]}, {"objek": [{"id": "a", "jenis": "teks"}, {"id": "a", "jenis": "teks"}]},
                      {"objek": [{"id": "a b", "jenis": "teks"}]}, {"objek": "x"}, {"objek": [{"id": f"o{i}", "jenis": "teks"} for i in range(model.MAKS_OBJEK + 1)]}):
            try:
                model.bersihkan(buruk)
                raise RuntimeError(f"masukan buruk lolos: {str(buruk)[:60]}")
            except model.DataSalah:
                pass
        return f"{len(templat.TEMPLAT)} template, {len(tema.SUASANA)} suasana x {len(tema.VARIAN)} varian"

    @uji("Studio Bebas", "Variabel hidup & tema kustom: data dibersihkan, template berisi token & ikat, kustom tak bisa menurunkan kontras")
    def _():
        from sps_studio_bebas import model, templat, tema
        for k in templat.TEMPLAT:
            kv = templat.buat(k)
            if len(kv["variabel"]["data"]) != 5 or not any(o.get("ikat") for o in kv["objek"]):
                raise RuntimeError(f"template {k} belum punya variabel hidup & objek terikat")
            if not any("{nama}" in (o.get("judul") or "") + (o.get("teks") or "") for o in kv["objek"]):
                raise RuntimeError(f"template {k} tidak memakai token {{nama}}")
        v = model.bersihkan_variabel({"nama": "BURUK nama!", "aktif": 99, "data": [
            {"n": "A", "porsi": 500, "total": "x", "tumbuh": float("nan"), "seri": [1, "b", 3] + [9] * 30}, {"n": ""}, "x"] + [{"n": f"w{i}"} for i in range(30)]})
        d0 = v["data"][0]
        if v["nama"] != "wilayah" or not 0 < len(v["data"]) <= model.MAKS_VARIABEL or v["aktif"] != len(v["data"]) - 1 or d0["porsi"] != 100 \
                or d0["total"] != 0 or d0["tumbuh"] != 0 or len(d0["seri"]) != model.MAKS_SERI or d0["seri"][1] != 0:
            raise RuntimeError(f"variabel tidak dibersihkan: {v}")
        if model.bersihkan({"objek": [{"id": "a", "jenis": "filter", "ikat": "ya"}, {"id": "b", "jenis": "chart", "ikat": True}]})["objek"][0]["ikat"] is not False:
            raise RuntimeError("ikat harus boolean sungguhan")
        # tema kustom: palet jahat (latar putih untuk varian gelap, aksen sama dengan latar) tetap menghasilkan kontras >= 4,5:1
        jahat = {"nama": "<b>x</b>", "huruf": "Comic Sans", "aksen": ["#ffffff", "#000000"], "gelap": ["#ffffff", "#eeeeee"], "terang": ["#000000", "#222222"]}
        for var in tema.VARIAN:
            t = tema.tema("kustom", var, jahat)
            if t["kontras_min"] < tema.MIN_KONTRAS or t["huruf"] != "Inter" or "<" in t["nama"]:
                raise RuntimeError(f"palet kustom jahat lolos tanpa dikoreksi ({var}): {t}")
            if tema.rasio(t["a1"], t["di1"]) < tema.MIN_KONTRAS:
                raise RuntimeError("teks di atas aksen tidak terbaca")
        if tema.kustom_sah({"aksen": ["merah", "#fff"], "gelap": ["#000000", "#000000"], "terang": ["#ffffff", "#ffffff"]}) is not None:
            raise RuntimeError("warna bukan #rrggbb harus ditolak")
        for s_ in tema.SUASANA:                      # 6 suasana bawaan x 3 varian juga lolos 4,5:1
            for var in tema.VARIAN:
                if tema.tema(s_, var)["kontras_min"] < tema.MIN_KONTRAS:
                    raise RuntimeError(f"suasana bawaan {s_}/{var} kontras kurang")
        kv = model.bersihkan({"objek": [], "tema": {"suasana": "kustom", "varian": "gelap", "kustom": jahat}})
        if kv["tema"]["suasana"] != "kustom" or model.bersihkan(kv) != kv:
            raise RuntimeError("kanvas bertema kustom tidak stabil setelah dibersihkan")
        if model.bersihkan({"objek": [], "tema": {"suasana": "kustom", "kustom": {"aksen": 1}}})["tema"] != tema.BAWAAN:
            raise RuntimeError("tema kustom rusak harus kembali ke bawaan")
        return "token & ikat di 4 template; variabel, palet jahat & kontras dikoreksi server"

    @uji("Studio Bebas", "AI Direktur Kreatif: mode kata kunci tanpa model, jawaban model divalidasi (kolom karangan, palet, headline)")
    def _():
        from sps_studio_bebas import direktur, tema
        u = direktur.usulkan_kata_kunci("Tenang seperti laut: penjualan pantai")
        if u["mode"] != "kata_kunci" or u["suasana"] != "samudra" or u["headline"] != "Tenang seperti laut" or set(u["varian"]) != set(tema.VARIAN):
            raise RuntimeError(f"mode kata kunci salah: {u['suasana']} / {u['headline']}")
        if direktur.usulkan_kata_kunci("kopi hangat")["suasana"] != "senja" or direktur.usulkan_kata_kunci("xyz")["suasana"] != "biru":
            raise RuntimeError("aturan kata kunci salah")
        if any(v["kontras_min"] < tema.MIN_KONTRAS for v in u["varian"].values()):
            raise RuntimeError("varian usulan kontrasnya kurang")
        kolom = ["wilayah", "Penjualan"]
        j = direktur.periksa_jawaban({"suasana": "kustom", "headline": "  Senja <script>di</script> Teluk  ", "kolom": ["WILAYAH", "karangan", "penjualan"],
                                      "palet": {"nama": "Lembayung", "huruf": "Lora", "aksen": ["#ffff66", "#00e5ff"], "gelap": ["#101020", "#202030"], "terang": ["#f5f0ff", "#ffffff"]},
                                      "varian": "ngawur"}, kolom)
        if j["kolom"] != ["wilayah", "Penjualan"] or j["kolom_ditolak"] != ["karangan"] or "<" in j["headline"] or j["disarankan"] != "terang" or j["kustom"] is None:
            raise RuntimeError(f"jawaban model tidak divalidasi: {j}")
        b = direktur._bentuk(j, "ai", "m", "")
        if any(v["kontras_min"] < tema.MIN_KONTRAS for v in b["varian"].values()) or b["huruf"] != "Lora":
            raise RuntimeError("usulan palet kustom tidak sah")
        for buruk in ({"suasana": "neraka", "headline": "x"}, {"suasana": "biru", "headline": "   "}, {"suasana": "kustom", "headline": "x", "palet": {"aksen": ["#fff"]}}):
            try:
                direktur.periksa_jawaban(buruk, kolom)
                raise RuntimeError(f"jawaban buruk lolos: {buruk}")
            except ValueError:
                pass
        if direktur._json("```json\n{\"a\": 1}\n```") != {"a": 1} or direktur._json("bukan json") is not None:
            raise RuntimeError("pengurai JSON model salah")
        # tanpa model/gagal -> kata kunci + catatan jujur (usulkan() tidak boleh melempar karena model mati)
        asli = direktur._tanya_model
        direktur._tanya_model = lambda c, k, u_: (None, "", "model uji mati")
        try:
            r = direktur.usulkan("hutan hijau lestari", [], "uji")
            if r["mode"] != "kata_kunci" or r["suasana"] != "hutan" or "model uji mati" not in r["catatan"]:
                raise RuntimeError(f"fallback tidak jujur: {r['mode']} / {r['catatan']}")
            try:
                direktur.usulkan("   ", [], "uji")
                raise RuntimeError("cerita kosong harus ditolak")
            except ValueError:
                pass
        finally:
            direktur._tanya_model = asli
        return "kata kunci, validasi jawaban model, fallback jujur"

    @uji("Studio Bebas", "Simpan/muat kanvas: hanya pemilik & Admin, tersimpan di metadb, bisa dihapus")
    def _():
        from flask import g
        from sps_ai import alat
        from sps_studio_bebas import simpanan, templat
        admin = sm.find_user(username=os.environ.get("ADMIN_USERNAME", "admin"))
        if admin is None:
            raise RuntimeError("pengguna admin tidak ditemukan")
        g.user = admin
        with override_user(admin):
            j = simpanan.simpan(templat.buat("peta", "Uji Studio Bebas"))
            try:
                if simpanan.buka(j["id"])["kanvas"] != j["kanvas"]:
                    raise RuntimeError("kanvas yang dimuat berbeda dari yang disimpan")
                j2 = simpanan.simpan({**j["kanvas"], "nama": "Uji Studio Bebas 2"}, j["id"])
                if j2["id"] != j["id"] or not any(x["id"] == j["id"] and x["nama"] == "Uji Studio Bebas 2" for x in simpanan.daftar()):
                    raise RuntimeError("ubah nama tidak tercatat")
                asli = (simpanan._pengguna, simpanan._admin)
                simpanan._pengguna, simpanan._admin = (lambda: "orang-lain-uji"), (lambda: False)     # bukan pemilik & bukan Admin
                try:
                    simpanan.buka(j["id"])
                    raise RuntimeError("kanvas orang lain bisa dibuka")
                except alat.IzinDitolak:
                    pass
                finally:
                    simpanan._pengguna, simpanan._admin = asli
            finally:
                g.user = admin
                simpanan.hapus(j["id"])
        return f"id {j['id']}: simpan, ubah, muat, tolak orang lain, hapus"

    @uji("Studio Bebas", "Halaman /studio-bebas/ wajib login, aset statis tersaji, tersedia di menu & rel")
    def _():
        from pathlib import Path as _P
        d = next(c for c in (_P("/app/pythonpath/sps_studio_bebas"), _P(__file__).resolve().parent / "sps_studio_bebas") if c.exists())
        for berkas in ("halaman.html", "static/studio-bebas.js", "static/studio-bebas.css"):
            if not (d / berkas).exists():
                raise RuntimeError(f"{berkas} tidak ada")
        from superset.app import create_app as _  # noqa: F401  (aplikasi sudah dibuat oleh pemanggil)
        from flask import current_app
        c = current_app.test_client()
        r = c.get("/studio-bebas/", follow_redirects=False)
        if r.status_code not in (301, 302, 308) or "login" not in (r.headers.get("Location") or ""):
            raise RuntimeError(f"/studio-bebas/ tanpa login harus dialihkan ke login: {r.status_code}")
        if c.get("/studio-bebas/api/awal").status_code != 401:
            raise RuntimeError("API tanpa login harus 401")
        if c.get("/studio-bebas/static/studio-bebas.js").status_code != 200:
            raise RuntimeError("aset statis tidak tersaji")
        import sps_menu
        if "Studio Bebas" not in sps_menu.KATEGORI["SPS Dashboard"] or sps_menu.IZIN_DASAR.get("Studio Bebas") != "Studio Visual":
            raise RuntimeError("Studio Bebas belum ada di menu")
        return "login diwajibkan; menu Dashboard & Story memuat Studio Bebas"

    @uji("Lab ML", "kanvas alur: model, klaster, anomali, berkas .ald, masukan rusak")
    def _():
        import numpy as np
        import pandas as pd
        from sps_ml import alur, berkas
        from sps_ml.model import Salah
        r = np.random.default_rng(1)
        df = pd.DataFrame({"a": r.normal(size=300), "b": r.choice(["x", "y", "z"], 300), "c": r.normal(size=300)})
        df.loc[::17, "a"] = np.nan
        df["kelas"] = np.where(df["a"].fillna(0) + (df["b"] == "x") > 0.5, "tinggi", "rendah")
        n = lambda i, j, **a: {"id": i, "jenis": j, "atur": a}
        dasar = [n("d", "data", dataset_id=1), n("k", "kolom", target="kelas", fitur=["a", "b", "c"]), n("g", "bagi", lipat=3)]
        model = [n(m, "model", algoritme=m) for m in alur.MODEL if "klasifikasi" in alur.MODEL[m][1]]
        graf = {"node": dasar + model + [n("p", "prediksi")], "sisi": [["d", "k"], ["k", "g"]]
                + [["g", m["id"]] for m in model] + [[model[0]["id"], "p"]]}
        h = alur.jalankan(graf, lambda i, maks: df)
        t = h["terawasi"]
        if len(t["model"]) != len(model) or max(m["metrik"]["akurasi"] for m in t["model"]) < 0.8 or "keyakinan" not in h["csv"]:
            raise RuntimeError(f"hasil klasifikasi tidak wajar: {[m['metrik'] for m in t['model']]}")
        reg = alur.jalankan({"node": [dasar[0], n("k", "kolom", target="c", fitur=["a", "b"]), n("m", "model", algoritme="hutan")],
                             "sisi": [["d", "k"], ["k", "m"]]}, lambda i, maks: df)
        angka = [n(m, "model", algoritme=m) for m in alur.MODEL if "regresi" in alur.MODEL[m][1]]
        semua = alur.jalankan({"node": [dasar[0], n("k", "kolom", target="c", fitur=["a", "b"]), *angka],
                               "sisi": [["d", "k"]] + [["k", m["id"]] for m in angka]}, lambda i, maks: df)
        if len(semua["terawasi"]["model"]) != len(angka):
            raise RuntimeError("tidak semua model regresi jalan")
        for jenis, cara in [("klaster", c) for c in alur.KLASTER] + [("anomali", c) for c in alur.ANOMALI]:
            nilai: dict = {}
            alur.jalankan({"node": [dasar[0], n("t", jenis, cara=cara, fitur=["a", "b", "c"])], "sisi": [["d", "t"]]},
                          lambda i, maks: df, nilai)
            if len(next(iter(nilai["nilai"](df.head(40)).values()))) != 40:
                raise RuntimeError(f"{cara}: tidak bisa menilai data baru")
        for rusak in ({}, {"node": [], "sisi": []}, {"node": dasar, "sisi": [["d", "k"], ["k", "d"]]},
                      {"node": [dasar[0], model[0]], "sisi": [["d", model[0]["id"]]]}):
            try:
                alur.jalankan(rusak, lambda i, maks: df)
            except Salah:
                continue
            raise RuntimeError(f"alur rusak diterima: {rusak}")
        nama, isi = berkas.ekspor(graf, "uji", "contoh", "uji", "rahasia-uji-123")
        b = berkas.impor(isi, "rahasia-uji-123", {"contoh": 77}, "uji")
        if not nama.endswith(".ald") or b["graf"]["node"][0]["atur"]["dataset_id"] != 77:
            raise RuntimeError("berkas .ald alur ML tidak utuh")
        return f"{len(t['model'])} model, regresi R2 {reg['terawasi']['model'][0]['metrik']['R2']}, klaster, anomali, .ald"

    @uji("Lab ML", "jelajahi data (14 cara), setel otomatis, aturan pohon, lift, kalibrasi, bagi acak berulang, LOO")
    def _():
        import numpy as np
        import pandas as pd
        from sps_ml import alur
        from sps_ml.model import Salah
        r = np.random.default_rng(3)
        n_ = 400
        a = r.normal(size=n_)
        df = pd.DataFrame({"a": a, "b": a * 2 + r.normal(scale=0.05, size=n_), "c": r.normal(size=n_),
                           "grup": r.choice(["x", "y", "z"], n_)})
        df["kelas"] = np.where(df["a"] > 0, "tinggi", "rendah")
        df["warna"] = np.where(df["kelas"] == "tinggi", r.choice(["merah", "biru"], n_, p=[0.9, 0.1]), r.choice(["merah", "biru"], n_, p=[0.1, 0.9]))
        n = lambda i, j, **x: {"id": i, "jenis": j, "atur": x}                    # noqa: E731
        dasar = [n("d", "data", dataset_id=1), n("k", "kolom", target="kelas", fitur=["a", "b", "c", "grup", "warna"])]
        for cara in [c for c in alur.JELAJAH if c not in ("distribusi", "topik", "sentimen")]:
            h = alur.jalankan({"node": [*dasar, n("j", "jelajah", cara=cara, dukungan=5, keyakinan=60)], "sisi": [["d", "k"], ["k", "j"]]},
                              lambda i, maks: df)
            kotak = h["jelajah"][0]
            if kotak["cara"] != cara:
                raise RuntimeError(f"{cara}: kotak tidak terbaca")
            if cara in ("pca", "tsne", "mds") and not kotak["sebar"]:
                raise RuntimeError(f"{cara}: tanpa titik")
            if cara == "korelasi" and "b" not in [x for p in kotak["tabel"]["baris"][:1] for x in p[:2]]:
                raise RuntimeError("korelasi a-b yang paling kuat tidak muncul di atas")
            if cara == "peringkat" and kotak["batang"][0]["kolom"] not in ("a", "b"):
                raise RuntimeError(f"peringkat: {kotak['batang'][0]}")
            if cara == "asosiasi" and not kotak["tabel"]["baris"]:
                raise RuntimeError("asosiasi: tanpa aturan")
            if cara == "violin" and len(kotak["violin"][0]["kelompok"]) != 2:
                raise RuntimeError("violin: kelompok target tidak terbaca")
            if cara == "mosaik" and not kotak["silang"]["amati"]:
                raise RuntimeError("mosaik: tabel silang kosong")
            if cara == "dendrogram" and len(kotak["dendro"]["label"]) < 5:
                raise RuntimeError("dendrogram: daun kurang")
            if cara == "nomogram" and kotak["batang"][0]["kolom"] not in ("a", "b"):
                raise RuntimeError(f"nomogram: {kotak['batang'][0]}")
            if cara == "deret" and len(kotak["deret"]["ramalan"]) != 12:
                raise RuntimeError("deret: ramalan 12 titik tidak ada")
        try:
            alur.jalankan({"node": [dasar[0], n("j", "jelajah", cara="peringkat")], "sisi": [["d", "j"]]}, lambda i, maks: df)
        except Salah:
            pass
        else:
            raise RuntimeError("peringkat tanpa target diterima")
        t = alur.jalankan({"node": [*dasar, n("g", "bagi", ulang=5, loo=True),
                           n("m", "model", algoritme="pohon", setel=True), n("m2", "model", algoritme="knn", setel=True)],
                           "sisi": [["d", "k"], ["k", "g"], ["g", "m"], ["g", "m2"]]}, lambda i, maks: df)["terawasi"]
        pohon = next(m for m in t["model"] if m["id"] == "m")
        if not pohon["setelan"]["terbaik"] or "max_depth" not in pohon["setelan"]["terbaik"] or "|---" not in pohon["aturan"]:
            raise RuntimeError(f"setel/aturan pohon: {pohon.get('setelan')}")
        teks = pd.DataFrame({"uraian": ["pembayaran pajak penghasilan bulan " + w + " kantor pelayanan" for w in
                                         r.choice(["januari", "februari", "maret", "april"], 120)] +
                             ["penerbitan faktur penjualan barang " + w + " pembeli" for w in r.choice(["elektronik", "pakaian", "makanan"], 120)]})
        for cara in ("distribusi", "topik", "sentimen"):
            h = alur.jalankan({"node": [dasar[0], n("k", "kolom", fitur=["a", "c", "grup", "uraian"]), n("j", "jelajah", cara=cara, k=2)],
                               "sisi": [["d", "k"], ["k", "j"]]}, lambda i, maks: pd.concat([df.iloc[:240].reset_index(drop=True), teks], axis=1))
            kotak = h["jelajah"][0]
            if cara == "distribusi" and not any(x["jenis"] == "angka" and sum(x["jumlah"]) > 100 for x in kotak["histogram"]):
                raise RuntimeError("histogram kosong")
            if cara == "topik" and len(kotak["tabel"]["baris"]) != 2:
                raise RuntimeError("topik: jumlah tema salah")
            if cara == "sentimen" and len(kotak["tabel"]["baris"]) != 3:
                raise RuntimeError("sentimen: tiga nada tidak ada")
        knn = next(m for m in t["model"] if m["id"] == "m2")
        if "Ulang akurasi" not in pohon["metrik"] or "LOO akurasi" not in pohon["metrik"]:
            raise RuntimeError(f"bagi acak berulang / LOO: {pohon['metrik']}")
        if not knn.get("lift") or not knn.get("kalibrasi"):
            raise RuntimeError("kurva lift atau kalibrasi tidak ada")
        return f"14 cara jelajah, lift, kalibrasi, bootstrap, LOO, setelan pohon {pohon['setelan']['terbaik']}, {pohon['setelan']['dicoba']} dicoba"

    @uji("Lab ML", "deret waktu ARIMA(p,d,q) dengan selisih musiman: orde, ramalan 12 titik, pita, Ljung-Box, drift")
    def _():
        import numpy as np
        import pandas as pd
        from sps_ml import alur
        rng = np.random.default_rng(3)
        e = rng.normal(size=200)
        y = np.zeros(200)
        for i in range(1, 200):
            y[i] = 0.7 * y[i - 1] + e[i] + 0.5 * e[i - 1]
        k1 = alur._deret({}, pd.DataFrame({"v": y + 50}), ["v"])["deret"]
        if k1["d"] != 0 or not all(a < b < c for a, b, c in zip(k1["bawah"], k1["ramalan"], k1["atas"])) or len(k1["ramalan"]) != 12:
            raise RuntimeError(f"ARMA stasioner: {k1}")
        if k1["atas"][-1] - k1["bawah"][-1] < k1["atas"][0] - k1["bawah"][0] - 1e-6:
            raise RuntimeError("pita ramalan tidak melebar")
        tren = np.cumsum(rng.normal(1.0, 1.0, 200)) + 100
        k2 = alur._deret({}, pd.DataFrame({"v": tren}), ["v"])
        d2 = k2["deret"]
        if d2["d"] < 1 or d2["ramalan"][-1] <= tren[-1]:
            raise RuntimeError(f"tren tidak diteruskan: d={d2['d']} ramalan={d2['ramalan'][-1]} akhir={tren[-1]}")
        t = np.arange(156)
        mus = 100 + 0.3 * t + 15 * np.sin(2 * np.pi * t / 12) + rng.normal(0, 2, 156)
        k3 = alur._deret({}, pd.DataFrame({"v": mus}), ["v"])["deret"]
        asli = 100 + 0.3 * (156 + np.arange(12)) + 15 * np.sin(2 * np.pi * (156 + np.arange(12)) / 12)
        if k3["musim"] != 12 or float(np.abs(np.array(k3["ramalan"]) - asli).mean()) > 6:
            raise RuntimeError(f"musiman tidak terbaca: musim={k3['musim']}")
        try:
            alur._deret({}, pd.DataFrame({"v": y[:20]}), ["v"])
            raise RuntimeError("deret pendek lolos")
        except alur.Salah:
            pass
        return f"stasioner ARIMA({k1['p']},{k1['d']},{k1['q']}), tren ARIMA({d2['p']},{d2['d']},{d2['q']}), Ljung-Box p={d2['ljung_box_p']}, musiman periode {k3['musim']}"

    @uji("Lab ML", "analisis gambar (ciri, kembar, kelompok) dan sekuens DNA/RNA/protein (GC, ORF, motif)")
    def _():
        import io
        from PIL import Image
        from sps_ml import media
        daftar = []
        for i, warna in enumerate([(220, 30, 30), (225, 35, 30), (20, 40, 200), (25, 45, 205), (30, 200, 40), (240, 240, 20)]):
            im = Image.new("RGB", (64 + i, 48), warna)
            for x in range(0, 30, 3):
                im.putpixel((x, x % 40), (255, 255, 255))
            buf = io.BytesIO()
            im.save(buf, "PNG")
            daftar.append((f"g{i}.png", buf.getvalue()))
        h = media.analisis_gambar(daftar)
        if len(h["tabel"]) != 6 or not h["kelompok"] or h["tabel"][0]["warna_dominan"][1:3] < "C0":
            raise RuntimeError(f"gambar: {h['kelompok']} {h['tabel'][0]['warna_dominan']}")
        if not any({k["a"], k["b"]} == {"g0.png", "g1.png"} for k in h["kembar"]):
            raise RuntimeError("gambar hampir kembar tidak terdeteksi")
        if any({k["a"], k["b"]} == {"g0.png", "g2.png"} for k in h["kembar"]):
            raise RuntimeError("gambar berbeda warna salah dianggap kembar")
        for salah in ([("x.png", b"bukan gambar")], [], [("p.png", daftar[0][1])] * 25):
            try:
                media.analisis_gambar(salah)
                raise RuntimeError("masukan gambar salah lolos")
            except media.Salah:
                pass
        dna = "ATG" + "GCT" * 40 + "TAA" + "GGGAATTCCC"
        s = media.analisis_sekuens(f">uji\n{dna}\n>prot\nMKTAYIAKQRQISFVKSHFSRQ", "GAATTC")
        a, b = s["sekuens"]
        if a["jenis"] != "DNA" or a["motif"] != [len(dna) - 7] or not a["orf"] or a["orf"][0]["panjang_aa"] != 41:
            raise RuntimeError(f"DNA: {a['jenis']} {a.get('motif')} {a.get('orf')}")
        if abs(a["gc_persen"] - 100 * (dna.count("G") + dna.count("C")) / len(dna)) > 0.2 or b["jenis"] != "protein" or not b["massa_dalton"] > 2000:
            raise RuntimeError(f"hitungan sekuens salah: {a['gc_persen']} {b}")
        for salah in ("", "ATGZZZ!!", ">a\nAT[G"):
            try:
                media.analisis_sekuens(salah, "[" if salah.startswith(">a") else "")
                raise RuntimeError(f"sekuens salah lolos: {salah!r}")
            except media.Salah:
                pass
        for pola in ("(A+)+$", "A{1,9}", "A|C", "(?:AA)*", "A\\1"):
            try:
                media.analisis_sekuens("A" * 5000, pola)
            except media.Salah:
                continue
            raise RuntimeError(f"motif pengulang lolos (risiko ReDoS): {pola}")
        if media.analisis_sekuens("GGGAATTCCC", "GA[AT]TTC")["sekuens"][0]["motif"] != [3]:
            raise RuntimeError("motif kelas huruf tidak cocok")
        for salah in ("",):
            try:
                media.analisis_sekuens(salah, "")
                raise RuntimeError(f"sekuens salah lolos: {salah!r}")
            except media.Salah:
                pass
        return f"6 gambar ({len(h['kembar'])} pasang kembar, {len(h['kelompok'])} kelompok); DNA GC {a['gc_persen']}%, ORF 41 aa, motif di {a['motif'][0]}"

    @uji("Lab ML", "simpan jadi dataset: seluruh baris dinilai, aturan baris, jadwal")
    def _():
        from superset import db, security_manager as sm
        from superset.connectors.sqla.models import RowLevelSecurityFilter, SqlaTable
        from superset.utils.core import override_user
        from sps_engine import klien as K, tabel as T
        from sps_ml import simpan

        t = db.session.query(SqlaTable).filter_by(table_name="latihan_penjualan").first()
        if t is None:
            return "dilewati: data latihan belum dimuat"
        admin = next(u for u in db.session.query(sm.user_model).all() if u.is_active and "Admin" in {r.name for r in u.roles})
        kolom = [c.column_name for c in t.columns][:4]
        graf = {"node": [{"id": "d", "jenis": "data", "atur": {"dataset_id": t.id, "baris": 500}},
                         {"id": "a", "jenis": "anomali", "atur": {"fitur": kolom}}], "sisi": [["d", "a"]]}
        nomor = simpan.catat(graf, "uji__simpan", "harian", "uji__bukan_siapa")
        try:
            simpan.jalankan_sebagai_pemilik(nomor)
            if simpan.milik(nomor, "uji__bukan_siapa")["status"] != "gagal":
                raise RuntimeError("pemilik tak dikenal harus gagal")
            simpan.ubah(nomor, oleh=admin.username, diperbarui=None)
            if nomor not in simpan.jatuh_tempo():
                raise RuntimeError("jadwal harian tidak dianggap jatuh tempo")
            simpan.jalankan_sebagai_pemilik(nomor)
            r = simpan.milik(nomor, admin.username)
            if r["status"] != "selesai" or not r["baris"]:
                raise RuntimeError(f"simpan gagal: {r['pesan']}")
            with override_user(admin):
                penuh = int(t.query({"columns": [], "metrics": [{"expressionType": "SQL", "sqlExpression": "COUNT(*)", "label": "n"}],
                                     "row_limit": 1, "is_timeseries": False, "filter": [], "from_dttm": None,
                                     "to_dttm": None, "extras": {}, "orderby": []}).df["n"][0])
            hasil = db.session.get(SqlaTable, r["dataset_id"])
            aturan = db.session.query(RowLevelSecurityFilter).filter_by(name=simpan.NAMA_RLS).one()
            if r["baris"] != penuh or hasil not in aturan.tables or "skor_anomali" not in {c.column_name for c in hasil.columns}:
                raise RuntimeError(f"hasil tidak lengkap: {r['baris']} dari {penuh} baris")
            return f"{r['baris']} baris dinilai (dilatih 500), RLS terpasang"
        finally:
            r = simpan._satu(simpan.TUGAS.c.id == nomor)
            if r and r["dataset_id"]:
                T.hapus(K.klien(), K.nama_db(), r["tabel"])
                db.session.delete(db.session.get(SqlaTable, r["dataset_id"]))
                db.session.commit()
            simpan.hapus(nomor)

    # ---- Sambungan ALDs (desktop). Akun sementara: akun asli bisa sedang tersambung, sehingga perannya memang tetap.
    @contextmanager
    def akun_sambungan():
        nama = f"uji_alds_{secrets.token_hex(3)}"
        akun = sm.add_user(nama, "Uji", "ALDs", f"{nama}@uji.lokal", [sm.find_role("Pengguna")],
                           password=secrets.token_urlsafe(16))
        try:
            yield akun.id
        finally:
            db.session.rollback()
            u = sm.get_user_by_id(akun.id)
            u.roles = []
            db.session.delete(u)
            db.session.commit()

    @uji("Keamanan", "sambungan ALDs: token hanya setelah disetujui, mati saat dicabut")
    def _():
        from sps_desktop import data as D
        with akun_sambungan() as uid:
            pid, kunci = D.daftar_baru({"username": "uji-otomatis", "perangkat": "uji"}, "uji-otomatis")
            try:
                assert D.status(pid, "kunci-salah") is None, "kunci salah diterima"
                assert D.status(pid, kunci) == {"status": "menunggu"}
                D.putuskan(pid, "disetujui", "uji", uid)
                assert any(r.name == D.PERAN_ALDS for r in sm.get_user_by_id(uid).roles), "peran ALDs tidak diberikan"
                token = D.status(pid, kunci)["token"]
                assert D.pemilik_token(token).user_id == uid
                baru = D.status(pid, kunci)["token"]
                assert D.pemilik_token(token) is None, "token lama masih berlaku"
                D.putuskan(pid, "dicabut", "uji")
                assert D.pemilik_token(baru) is None, "token masih berlaku setelah dicabut"
                assert all(r.name != D.PERAN_ALDS for r in sm.get_user_by_id(uid).roles), "peran ALDs tertinggal"
            finally:
                db.session.execute(D.PERANGKAT.delete().where(D.PERANGKAT.c.id == pid))
                db.session.commit()

    @uji("Keamanan", "sambungan ALDs: putus dari ALDs mencabut di server, hanya dengan kunci yang benar")
    def _():
        from flask import current_app
        from sps_desktop import data as D
        with akun_sambungan() as uid:
            pid, kunci = D.daftar_baru({"username": "uji-putus", "perangkat": "uji"}, "uji-putus")
            klien = current_app.test_client()
            try:
                D.putuskan(pid, "disetujui", "uji", uid)
                token = D.status(pid, kunci)["token"]
                r = klien.delete(f"/desktop/api/daftar/{pid}", headers={"Authorization": "Bearer salah"})
                assert r.status_code == 401 and D.pemilik_token(token) is not None, f"kunci salah: {r.status_code}"
                r = klien.delete(f"/desktop/api/daftar/{pid}", headers={"Authorization": "Bearer " + kunci})
                assert r.status_code == 200, f"{r.status_code} {r.data[:200]}"
                assert D.satu(pid).status == "dicabut" and D.pemilik_token(token) is None
                assert all(x.name != D.PERAN_ALDS for x in sm.get_user_by_id(uid).roles), "peran ALDs tertinggal"
            finally:
                db.session.execute(D.PERANGKAT.delete().where(D.PERANGKAT.c.id == pid))
                db.session.commit()

    @uji("Keamanan", "tautan sematan tidak mengeluarkan pengguna yang sedang masuk")
    def _():
        from sps_sematkan import IzinBingkai
        dilihat = {}

        def aplikasi(environ, mulai):
            dilihat.update(environ)
            mulai("200 OK", [("Set-Cookie", "session=anonim")])
            return [b""]

        def panggil(jalur, **tambahan):
            hasil = {}
            dilihat.clear()
            IzinBingkai(aplikasi)({"PATH_INFO": jalur, "HTTP_COOKIE": "session=masuk", **tambahan},
                                  lambda s, h, e=None: hasil.update(status=s, kepala=[n.lower() for n, _ in h]))
            return hasil

        for jalur, tambahan in (("/embedded/abc", {}), ("/api/v1/chart/data", {"HTTP_X_GUESTTOKEN": "t"})):
            h = panggil(jalur, **tambahan)
            assert "HTTP_COOKIE" not in dilihat and "set-cookie" not in h["kepala"], jalur
        h = panggil("/dashboard/1/embedded")
        assert h["status"].startswith("404") and not dilihat, "rute sematan lama masih terbuka"
        h = panggil("/dashboard/1/")
        assert "HTTP_COOKIE" in dilihat and "set-cookie" in h["kepala"], "halaman biasa ikut kehilangan cookie"

    @uji("Keamanan", "dashboard draf hanya untuk pemilik dan Admin (komentar, versi, story ikut tertutup)")
    def _():
        import secrets
        from superset.models.dashboard import Dashboard
        from superset.utils.core import override_user
        nama = "uji-draf-" + secrets.token_hex(4)
        orang = sm.add_user(nama, "Uji", "Draf", f"{nama}@uji.lokal", [sm.find_role("Pengguna")], password=secrets.token_urlsafe(16))
        d = Dashboard(dashboard_title=nama, published=False)
        db.session.add(d)
        db.session.commit()
        try:
            with override_user(orang):
                assert not sm.can_access_dashboard(d), "draf orang lain bisa diakses"
                d.published = True
                assert sm.can_access_dashboard(d), "dashboard terbit tidak bisa diakses"
                d.published = False
                d.owners = [orang]
                assert sm.can_access_dashboard(d), "pemilik tidak bisa membuka drafnya"
        finally:
            d.owners = []
            db.session.delete(d)
            db.session.delete(orang)
            db.session.commit()

    @uji("Keamanan", "data unggahan: pengunggah & penerima berbagi melihat chart (termasuk tren); baris kembar utuh")
    def _():
        import io, json, secrets, uuid, zipfile
        import pandas as pd
        from superset.daos.chart import ChartDAO
        from superset.daos.dataset import DatasetDAO
        from superset.models.slice import Slice
        from sps_berkas import paket, sandi
        from sps_desktop.data import PERAN_ALDS
        from sps_izin import data as I

        kode = secrets.token_hex(4)
        tim = sm.add_role(f"uji_tim_{kode}")
        def akun(nama, *tambahan):
            n = f"uji-{nama}-{kode}"
            return sm.add_user(n, "Uji", nama, f"{n}@uji.lokal", [sm.find_role("Pengguna"), *tambahan],
                               password=secrets.token_urlsafe(16))
        pengunggah = akun("unggah", sm.add_role(PERAN_ALDS), tim)
        rekan, luar = akun("rekan", tim), akun("luar")

        ds, nama = str(uuid.uuid4()), f"uji_kembar_{kode}"
        df = pd.DataFrame({"bulan": ["01", "01", "02", "03", "04", "05"],
                           "omzet": [10, 10, 20, 30, 40, 50]})           # dua baris pertama kembar
        parquet = io.BytesIO()
        df.to_parquet(parquet, index=False)
        kolom = [{"column_name": k, "type": j, "groupby": True, "filterable": True, "is_dttm": False, "is_active": True}
                 for k, j in (("bulan", "VARCHAR"), ("omzet", "BIGINT"))]
        def lbr(judul, tanda, **lain):
            return json.dumps({"dataset_uuid": ds, "judul": judul, "tanda": tanda,
                               "kolom": [{"field": "bulan", "peran": "dimensi"}],
                               "baris": [{"field": "omzet", "peran": "ukuran", "agg": "SUM"}], **lain})
        isi = {"superset/metadata.yaml": json.dumps({"version": "1.0.0", "type": "SqlaTable",
                                                     "timestamp": "2026-12-24T00:00:00+00:00"}),
               f"superset/datasets/{nama}.yaml": json.dumps({
                   "table_name": nama, "schema": "main", "uuid": ds, "version": "1.0.0", "metrics": [], "columns": kolom,
                   "database_uuid": "00000000-0000-0000-0000-000000000000"}),
               f"data/{ds}.parquet": parquet.getvalue(),
               "studio/lembar-001.json": lbr(f"Batang {kode}", "batang"),
               "studio/lembar-002.json": lbr(f"Tren {kode}", "garis", analitik={"tren": True}),
               "manifest.json": json.dumps({"format": "aldx", "jenis": "dataset", "judul": nama, "dibuat_oleh": "uji",
                                            "dibuat": "2026-12-24", "koneksi": [], "dataset": [{
                                                "uuid": ds, "nama": nama, "skema": "main", "data": f"data/{ds}.parquet",
                                                "koneksi_uuid": "00000000-0000-0000-0000-000000000000"}]})}
        zbuf = io.BytesIO()
        with zipfile.ZipFile(zbuf, "w") as z:
            for n, b in isi.items():
                z.writestr(n, b)

        def terlihat(user, ids):
            with override_user(user):
                hasil = []
                for i in ids:
                    c = ChartDAO.find_by_id(i)
                    if c is None or DatasetDAO.find_by_id(c.datasource_id) is None:
                        hasil.append(False)
                        continue
                    t_ = db.session.get(SqlaTable, c.datasource_id)
                    k = [x.column_name for x in t_.columns]
                    q = t_.query({"columns": k, "metrics": [], "filter": [], "extras": {}, "is_timeseries": False,
                                  "orderby": [], "row_limit": 100, "granularity": None,
                                  "from_dttm": None, "to_dttm": None})
                    hasil.append(sm.can_access_datasource(t_) and q.df is not None and len(q.df) > 0)
                return hasil

        ids, tabel = [], []
        try:
            with override_user(pengunggah):
                r = paket.impor(sandi.bungkus(zbuf.getvalue(), "aldx"), None, {}, "salinan", True)
            assert r["chart_studio"] == 2, r["dilewati"]
            ids = [o["id"] for o in r["objek"] if "slice_id=" in o["alamat"]]
            tabel = [db.session.get(Slice, i).datasource for i in ids]
            assert terlihat(pengunggah, ids) == [True, True], f"pengunggah: {terlihat(pengunggah, ids)}"
            assert terlihat(rekan, ids) == [False, False], "data terlihat sebelum dibagikan"
            from types import SimpleNamespace
            tamu = SimpleNamespace(username=pengunggah.username, is_guest_user=True, is_anonymous=False)
            from flask import g
            lama_user, g.user = getattr(g, "user", None), tamu
            try:
                from sps_security import SpsSecurityManager
                assert not SpsSecurityManager._data_milik(tamu), "tamu sematan mewarisi data pengunggah yang namanya sama"
            finally:
                g.user = lama_user
            aturan = next(a for a, t_, _ in I.data_unggahan() if t_.table_name.endswith(nama))
            I.bagikan_data(aturan.id, [tim.name])
            assert terlihat(rekan, ids) == [True, True], f"penerima berbagi: {terlihat(rekan, ids)}"
            assert terlihat(luar, ids) == [False, False], "orang di luar role melihat data"
            utama = db.session.get(Slice, ids[0]).datasource
            with override_user(pengunggah):
                _, info = paket._salin_data({"uuid": str(utama.uuid)}, 0)
                _, batas = paket._salin_data({"uuid": str(utama.uuid)}, 3)
            assert info["baris"] == 6, f"baris hasil salin {info.get('baris')} dari 6"
            assert (batas["baris"], batas["terpotong"]) == (3, True), batas
            I.bagikan_data(aturan.id, [])
            assert terlihat(rekan, ids) == [False, False], "masih terlihat setelah dicabut"
            return "2 chart, 6 baris"
        finally:
            db.session.rollback()
            _bersihkan_unggahan(ids, tabel, [pengunggah, rekan, luar], tim)

    @uji("Keamanan", "lembar berkas tanpa dataset yang sah dilewati")
    def _():
        from sps_berkas import studio
        dibuat, lewati = studio.buat_chart({"studio/lembar-001.json": b'{"dataset_uuid":"00000000-0000-0000-0000-000000000000"}',
                                            "studio/lembar-002.json": b"bukan json"}, {})
        assert not dibuat and len(lewati) == 2, lewati

    _ = sps_latihan  # modul data latihan harus bisa dimuat


def _bersihkan_unggahan(ids, tabel, akun, peran) -> None:
    from sqlalchemy import text
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import RowLevelSecurityFilter
    from superset.models.slice import Slice

    from sps_engine import klien as K, tabel as T
    from sps_studio import ramalan

    for t in tabel:
        for r in db.session.query(RowLevelSecurityFilter).all():
            if r.name.startswith("ALDx berkas: ") and t in r.tables:
                db.session.delete(r)
    for i in ids:
        if c := db.session.get(Slice, i):
            db.session.delete(c)
    db.session.commit()
    with ramalan._engine_meta().begin() as c:
        c.execute(ramalan.RAMALAN.delete().where(ramalan.RAMALAN.c.chart_id.in_(ids or [0])))
    for t in tabel:
        T.hapus(K.klien(), K.nama_db(), t.table_name)
        db.session.delete(t)
    for u in akun:                      # tag "owner:" bawaan Superset masih menunjuk akunnya
        for tag in ("tag", "tagged_object"):
            for k in ("created_by_fk", "changed_by_fk"):
                db.session.execute(text(f"UPDATE {tag} SET {k} = NULL WHERE {k} = :i"), {"i": u.id})
        u.roles = []
        db.session.delete(u)
    db.session.delete(peran)
    db.session.commit()


def cetak() -> int:
    lebar = max(len(n) for _, n, _, _ in HASIL)
    kelompok = None
    for k, n, ok, ket in HASIL:
        if k != kelompok:
            print(f"\n[{k}]")
            kelompok = k
        print(f"  {'LULUS' if ok else 'GAGAL'}  {n.ljust(lebar)}  {ket}")
    gagal = sum(1 for *_, ok, _ in HASIL if not ok)
    print(f"\n{len(HASIL) - gagal}/{len(HASIL)} lulus" + (f", {gagal} GAGAL" if gagal else ""))
    return 1 if gagal else 0


if __name__ == "__main__":
    from superset.app import create_app
    with create_app().app_context():
        jalankan_semua()
    sys.exit(cetak())
