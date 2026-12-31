"""Satu penyusun dashboard (V07, W27): kanvas bebas (Studio Bebas) dan grid (Susun dashboard) memakai SATU model dashboard.

    kanvas_ke_susunan(kanvas)  objek berkoordinat -> {"judul", "baris": [[kotak...]]} yang dipahami dasbor.simpan
    susunan_ke_kanvas(susunan) baris grid -> kanvas bebas (objek berkoordinat), bisa dirapikan lalu dijadikan dashboard lagi
Yang tidak punya padanan (angka isi manual, filter contoh, chart contoh, kotak terkunci, garis) tidak dibuang diam-diam:
dikembalikan di `catatan` agar pengguna tahu.
"""
from __future__ import annotations

from sps_studio import dasbor
from sps_studio_bebas import model as M

SKALA_TINGGI = 6.0           # satuan kanvas -> satuan tinggi grid (1 satuan ≈ 8 px; kanvas 900 lebar ≈ dashboard ±1200 px)
SATUAN_Y = 8 * 0.75          # sebaliknya: satuan grid -> satuan kanvas


def _lebar_grid(w: float, total: float) -> int:
    return min(12, max(1, round(12 * w / total)))


def _baris(objek: list[dict]) -> list[list[dict]]:
    """Kelompokkan per baris: objek yang rentang y-nya saling bertindih > separuh tinggi yang lebih pendek satu baris."""
    urut = sorted(objek, key=lambda o: (o["y"], o["x"]))
    hasil: list[list[dict]] = []
    for o in urut:
        if hasil:
            ref = hasil[-1][0]
            tumpang = min(o["y"] + o["h"], ref["y"] + ref["h"]) - max(o["y"], ref["y"])
            if tumpang > 0.5 * min(o["h"], ref["h"]):
                hasil[-1].append(o)
                continue
        hasil.append([o])
    return [sorted(b, key=lambda o: o["x"]) for b in hasil]


def kanvas_ke_susunan(kanvas: dict) -> dict:
    k = M.bersihkan(kanvas)
    catatan, baris = [], []
    pantas = []
    for o in k["objek"]:
        if o["jenis"] in ("chart", "peta") and o.get("chart_id", 0) > 0:
            pantas.append(o)
        elif o["jenis"] == "teks" and o["teks"].strip():
            pantas.append(o)
        elif o["jenis"] == "gambar" and o.get("gambar"):
            pantas.append(o)
        else:
            nama = M.NAMA_JENIS.get(o["jenis"], o["jenis"])
            catatan.append(f"{nama} '{o.get('judul') or o['id']}' dilewati: belum terhubung ke chart/isi nyata.")
    for kel in _baris(pantas):
        total = sum(o["w"] for o in kel) or 1
        lebar = [_lebar_grid(o["w"], total) for o in kel]
        while sum(lebar) > 12:                                        # kecilkan yang terlebar sampai muat
            lebar[lebar.index(max(lebar))] -= 1
        isi = []
        for o, lb in zip(kel, lebar):
            tinggi = int(min(max(round(o["h"] / SATUAN_Y), 8), 300))
            if o["jenis"] == "teks":
                judul = o.get("peran") == "judul"
                isi.append({"jenis": "teks", "lebar": lb, "tinggi": min((t for t in (6, 10, 16, 26, 40, 52) if t >= tinggi), default=52),
                            "teks": o["teks"], "ukuran": 28 if judul else 16, "tebal": judul})
            elif o["jenis"] == "gambar":
                isi.append({"jenis": "gambar", "lebar": lb, "tinggi": min((t for t in (6, 10, 16, 26, 40, 52) if t >= tinggi), default=52),
                            "gambar": o["gambar"], "alt": o.get("alt", "")})
            else:
                isi.append({"chart_id": o["chart_id"], "lebar": lb, "tinggi": tinggi})
        baris.append(isi)
    return {"judul": k["nama"], "keterangan": "", "baris": baris, "catatan": catatan}


def susunan_ke_kanvas(susunan: dict, nama: str = "") -> dict:
    catatan, objek, y, nomor = [], [], 20.0, 0
    for kel in susunan.get("baris") or []:
        x, tinggi_baris = 20.0, 0.0
        for kotak in kel:
            if kotak.get("jenis") in ("garis", "terkunci"):
                catatan.append("Garis pemisah atau kotak terkunci tetap di dashboard asal; tidak ikut kanvas.")
                continue
            w = max(M.MIN_UKURAN["chart"][0], (M.LEBAR - 40) * int(kotak.get("lebar") or 6) / 12 - 8)
            h = max(60.0, float(kotak.get("tinggi") or dasbor.TINGGI_BAWAAN) * SATUAN_Y)
            nomor += 1
            dasar = {"id": f"o{nomor}", "x": round(x), "y": round(y), "w": round(w), "h": round(h), "z": 1}
            if kotak.get("chart_id"):
                objek.append({**dasar, "jenis": "chart", "judul": str(kotak.get("judul") or ""), "chart_id": int(kotak["chart_id"]), "bentuk": "garis"})
            elif kotak.get("jenis") == "teks":
                objek.append({**dasar, "jenis": "teks", "teks": str(kotak.get("teks") or ""),
                              "peran": "judul" if int(kotak.get("ukuran") or 16) >= 24 else "isi"})
            elif kotak.get("jenis") == "gambar":
                objek.append({**dasar, "jenis": "gambar", "gambar": str(kotak.get("gambar") or ""), "alt": str(kotak.get("alt") or "")})
            x += w + 8
            tinggi_baris = max(tinggi_baris, h)
        y += tinggi_baris + 8
    if len(objek) > M.MAKS_OBJEK:
        catatan.append(f"Hanya {M.MAKS_OBJEK} kotak pertama yang dimuat di kanvas.")
        objek = objek[:M.MAKS_OBJEK]
    kanvas = M.bersihkan({"nama": nama or susunan.get("judul") or "Dari dashboard", "objek": objek})
    return {"kanvas": kanvas, "catatan": sorted(set(catatan))}
