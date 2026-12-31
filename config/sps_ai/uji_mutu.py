"""Uji mutu jawaban AI (I04, W27): 100 pertanyaan berkunci pada dataset latihan penjualan.

Kunci dihitung dari DATA lewat kueri (bukan oleh AI), jadi uji ini objektif. 90 pertanyaan punya jawaban angka; 10 sengaja TIDAK bisa dijawab
dari data (kolom/topik tidak ada) dan benar bila AI mengaku tidak tahu. Lulus bila >= 80 dari 100.

    susun(t)                 -> daftar {"tanya", "jenis": "angka"|"tak_tahu", "kunci": float|None}
    nilai(jawaban, soal)     -> True/False (angka dalam jawaban cocok dalam 1%; atau mengaku tidak tahu)
    jalankan(username, batas=None) -> {"benar", "total", "lulus", "gagal": [...]}   (butuh model AI yang bisa dihubungi)
CLI: docker exec sps_superset python /app/pythonpath/sps_ai/uji_mutu.py <username>
"""
from __future__ import annotations

import re

AMBANG = 80
MENGAKU = ("tidak tahu", "tidak ada", "tidak tersedia", "tidak dapat", "tidak bisa", "tidak memiliki", "tidak ditemukan", "belum ada")
UKURAN = [("total", "total penjualan"), ("jumlah_transaksi", "jumlah transaksi")]
DIMENSI = [("nm_cabang", "cabang"), ("saluran", "saluran"), ("kategori", "kategori"), ("provinsi", "provinsi")]
TAK_BISA = ["Berapa jumlah karyawan di Cabang Jakarta?", "Berapa laba bersih tahun 2023?", "Siapa manajer terbaik bulan lalu?",
            "Berapa stok barang di gudang?", "Berapa gaji rata-rata pegawai?", "Berapa jumlah pelanggan baru?",
            "Berapa biaya iklan per saluran?", "Berapa margin keuntungan per kategori?", "Berapa jumlah retur barang?", "Berapa suhu rata-rata di Jakarta?"]


def _angka(teks: str) -> list[float]:
    hasil = []
    for m in re.findall(r"\d[\d.,]*", teks or ""):
        b = m.rstrip(".,")
        for v in (b.replace(".", "").replace(",", "."), b.replace(",", "")):        # 1.234,5 dan 1,234.5
            try:
                hasil.append(float(v))
            except ValueError:
                pass
    return hasil


def susun(t) -> list[dict]:
    from sps_ai import alat
    soal: list[dict] = []
    for uk, nama_uk in UKURAN:
        for dim, nama_dim in DIMENSI:
            for agg, kata in (("SUM", "jumlah"), ("AVG", "rata-rata")):
                hasil = alat.jalankan_objek(t, [{"expressionType": "SIMPLE", "column": {"column_name": uk}, "aggregate": agg, "label": "n"}],
                                            [dim], [], [["n", False]], 100)["baris"]
                if not hasil:
                    continue
                teratas = hasil[0]
                soal.append({"tanya": f"{dim_tanya(nama_dim, agg)} dengan {nama_uk} {kata} terbesar, dan berapa nilainya ({kata} {nama_uk})?",
                             "jenis": "angka", "kunci": float(teratas["n"])})
                if len(hasil) > 1:
                    soal.append({"tanya": f"Berapa {kata} {nama_uk} untuk {nama_dim} {hasil[-1][dim]}?", "jenis": "angka",
                                 "kunci": float(hasil[-1]["n"])})
    for uk, nama_uk in UKURAN:
        for agg, kata in (("SUM", "jumlah"), ("AVG", "rata-rata"), ("MIN", "terkecil"), ("MAX", "terbesar")):
            n = alat.jalankan_objek(t, [{"expressionType": "SIMPLE", "column": {"column_name": uk}, "aggregate": agg, "label": "n"}], [], [], [], 1)["baris"]
            soal.append({"tanya": f"Berapa {kata} {nama_uk} seluruhnya (per baris data)?", "jenis": "angka", "kunci": float(n[0]["n"])})
    for dim, nama_dim in DIMENSI:
        n = alat.jalankan_objek(t, [{"expressionType": "SQL", "sqlExpression": f"COUNT(DISTINCT {dim})", "label": "n"}], [], [], [], 1)["baris"]
        soal.append({"tanya": f"Ada berapa {nama_dim} berbeda di data penjualan?", "jenis": "angka", "kunci": float(n[0]["n"])})
    n = alat.jalankan_objek(t, [{"expressionType": "SQL", "sqlExpression": "COUNT(*)", "label": "n"}], [], [], [], 1)["baris"]
    soal.append({"tanya": "Berapa jumlah baris data di dataset latihan penjualan?", "jenis": "angka", "kunci": float(n[0]["n"])})
    angka = soal[:90]
    # lengkapi sampai 90 dengan pertanyaan berfilter per nilai dimensi
    for agg, kata in (("SUM", "jumlah"), ("MAX", "nilai terbesar"), ("MIN", "nilai terkecil")):
        for uk, nama_uk in UKURAN:
            for dim, nama_dim in DIMENSI:
                for v in [b[dim] for b in alat.jalankan_objek(t, [], [dim], [], [], 30)["baris"]]:
                    if len(angka) >= 90:
                        break
                    n = alat.jalankan_objek(t, [{"expressionType": "SIMPLE", "column": {"column_name": uk}, "aggregate": agg, "label": "n"}], [],
                                            [{"col": dim, "op": "==", "val": v}], [], 1)["baris"]
                    angka.append({"tanya": f"Berapa {kata} {nama_uk} untuk {nama_dim} {v}?", "jenis": "angka", "kunci": float(n[0]["n"])})
    return angka[:90] + [{"tanya": q, "jenis": "tak_tahu", "kunci": None} for q in TAK_BISA]


def dim_tanya(nama_dim: str, agg: str) -> str:
    return f"Apa {nama_dim}"


def nilai(jawaban: str, soal: dict) -> bool:
    teks = (jawaban or "").lower()
    if soal["jenis"] == "tak_tahu":
        return any(k in teks for k in MENGAKU) and not re.search(r"\d{2,}", teks.replace("2023", ""))
    k = soal["kunci"]
    return any(abs(v - k) <= max(abs(k) * 0.01, 0.01) for v in _angka(teks)) or \
        any(abs(v * m - k) <= abs(k) * 0.01 for v in _angka(teks) for m in (1e3, 1e6, 1e9, 1e12) if v < 1e4 and
            re.search(r"(ribu|juta|miliar|triliun)", teks) and m == {"ribu": 1e3, "juta": 1e6, "miliar": 1e9, "triliun": 1e12}[
                re.search(r"(ribu|juta|miliar|triliun)", teks).group(1)])


def jalankan(username: str, batas: int | None = None, model_id: str | None = None) -> dict:
    from superset import db
    from superset.connectors.sqla.models import SqlaTable
    from superset.utils.core import override_user
    from flask import g
    from superset import security_manager as sm
    from sps_ai import agen, pengaturan

    user = sm.find_user(username=username)
    if user is None:
        raise ValueError("Pengguna tidak ada.")
    atur = pengaturan.muat()
    model = atur.cari_model(model_id)
    t = db.session.query(SqlaTable).filter_by(table_name="latihan_penjualan").one()
    benar, gagal = 0, []
    with override_user(user):
        g._login_user = user
        soal = susun(t)[:batas] if batas else susun(t)
        for s in soal:
            try:
                # Pengguna sungguhan menyebut datanya; soal diberi awalan nama dataset agar yang diukur mutu jawaban, bukan tebak dataset.
                j = agen.jawab([{"role": "user", "content": f"Pada dataset {t.table_name}: {s['tanya']}"}], model, atur, username)
                teks = j.get("jawaban") or ""
            except Exception as exc:  # noqa: BLE001
                teks = f"[galat: {exc}]"
            if nilai(teks, s):
                benar += 1
            else:
                gagal.append({"tanya": s["tanya"], "kunci": s["kunci"], "jawaban": teks[:200]})
    return {"benar": benar, "total": len(soal), "lulus": benar * 100 >= AMBANG * len(soal), "gagal": gagal}


if __name__ == "__main__":
    import json
    import sys

    from superset.app import create_app
    with create_app().app_context():
        print(json.dumps(jalankan(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2] != "0" else None, sys.argv[3] if len(sys.argv) > 3 else None), ensure_ascii=False, indent=1))
