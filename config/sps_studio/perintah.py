"""Bilah perintah AI Studio (Fase 2, PK 2.8): kalimat pendek -> perubahan spesifikasi lembar.

Prinsip: AI MENGUBAH SPEC, bukan menggambar sendiri. Hasilnya selalu spec lengkap yang bisa dilihat, diurungkan
(browser menyimpan spec sebelumnya), dan dijalankan lewat jalur kueri biasa, jadi hak akses data tetap berlaku.

Pengurai cepat (pola Indonesia & Inggris) berjalan lebih dulu dan tidak butuh model. Kalimat yang tidak dikenali
tidak mengubah apa pun dan dibalas tiga contoh yang relevan.

    terapkan(teks, spec, nilai_unik) -> {
        "dikenali": bool, "spec": {...}, "perubahan": ["Urut menurun", ...],
        "ragu": [{"pesan": "...", "pilihan": ["Jawa Barat", ...]}], "contoh": [...]}
"""

from __future__ import annotations

import copy
import re
from typing import Any, Callable

from sps_studio.aturan import ATURAN_TANDA

CONTOH = ["urutkan dari terbesar", "tampilkan 5 teratas", "jadikan garis", "hanya Jawa Barat", "bandingkan dengan tahun lalu"]

# kata -> kunci tanda (ATURAN_TANDA). Urutan penting: yang lebih spesifik lebih dulu.
KATA_TANDA = [("batang 100", "batang_100"), ("tabel pivot", "tabel_pivot"), ("peta panas", "peta_panas"), ("angka besar", "angka"),
              ("batang", "batang"), ("bar", "batang"), ("garis", "garis"), ("line", "garis"), ("area", "area"), ("pie", "pie"),
              ("pai", "pie"), ("donat", "pie"), ("tabel", "tabel"), ("table", "tabel"), ("sebar", "sebar"), ("scatter", "sebar"),
              ("treemap", "treemap"), ("corong", "funnel"), ("funnel", "funnel"), ("radar", "radar"), ("gauge", "gauge")]

_NAMA_TANDA = {k: v["label"] for k, v in ATURAN_TANDA.items()}


def _dimensi(spec: dict) -> list[str]:
    hasil: list[str] = []
    for rak in ("kolom", "baris"):
        for p in spec.get(rak) or []:
            if isinstance(p, dict) and p.get("peran") == "dimensi" and p["field"] not in hasil:
                hasil.append(p["field"])
    w = spec.get("warna")
    if isinstance(w, dict) and w.get("peran") == "dimensi" and w["field"] not in hasil:
        hasil.append(w["field"])
    return hasil


def _jumlah(spec: dict) -> tuple[int, int]:
    """(jumlah dimensi, jumlah ukuran) untuk memeriksa kecocokan dengan jenis tanda."""
    nd = len(_dimensi(spec))
    ukuran = [p for rak in ("kolom", "baris") for p in (spec.get(rak) or []) if isinstance(p, dict) and p.get("peran") == "ukuran"]
    u = spec.get("ukuran")
    return nd, len(ukuran) + (1 if isinstance(u, dict) else 0)


def _cocok(spec: dict, tanda: str) -> str | None:
    """None bila jenis tanda cocok dengan isi rak; selain itu alasan satu kalimat."""
    a = ATURAN_TANDA[tanda]
    nd, nu = _jumlah(spec)
    if a["dim"][0] <= nd <= a["dim"][1] and a["ukuran"][0] <= nu <= a["ukuran"][1]:
        return None
    return (f"{a['label']} butuh {a['dim'][0]}–{a['dim'][1]} dimensi dan {a['ukuran'][0]}–{a['ukuran'][1]} ukuran "
            f"(sekarang {nd} dimensi, {nu} ukuran).")


def _angka(teks: str) -> int | None:
    m = re.search(r"\b(\d{1,4})\b", teks)
    return int(m.group(1)) if m else None


def _hanya(teks: str, spec: dict, nilai_unik: Callable[[str], list]) -> tuple[dict | None, dict | None]:
    """'hanya Jawa Barat' / 'only Jakarta': cari nilai itu di dimensi lembar (nilai dicek ke data)."""
    eksplisit = re.match(r"^filter (.+?) = (.+)$", teks)         # bentuk pasti, dipakai chip pilihan "kolom = nilai"
    if eksplisit:
        kol_q, v_q = eksplisit.group(1).strip(), eksplisit.group(2).strip().lower()
        for kol in _dimensi(spec):
            if kol.lower() == kol_q:
                for v in nilai_unik(kol):
                    if str(v).strip().lower() == v_q:
                        return {"field": kol, "op": "IN", "nilai": [v]}, None
        return None, {"pesan": f"Nilai '{v_q}' tidak ditemukan di kolom {kol_q}.", "pilihan": []}
    m = re.match(r"^(?:hanya|cuma|saja|filter|only)\s+(?:untuk\s+)?(.+)$", teks)
    if not m:
        return None, None
    kata = m.group(1).strip(" .\"'")
    kata_b = kata.lower()
    cocok: list[tuple[str, Any]] = []
    for kol in _dimensi(spec):
        try:
            ada = nilai_unik(kol)
        except Exception:  # noqa: BLE001 - kolom bermasalah dilewati, kolom lain tetap dicari
            continue
        for v in ada:
            if str(v).strip().lower() == kata_b:
                cocok.append((kol, v))
    if len(cocok) == 1:
        kol, v = cocok[0]
        return {"field": kol, "op": "IN", "nilai": [v]}, None
    if len(cocok) > 1:
        return None, {"pesan": f"'{kata}' ada di beberapa kolom. Pilih satu:", "pilihan": [f"{k} = {v}" for k, v in cocok]}
    return None, {"pesan": f"Nilai '{kata}' tidak ditemukan di kolom lembar ini.", "pilihan": []}


def terapkan(teks: str, spec: dict, nilai_unik: Callable[[str], list] | None = None) -> dict:
    baru = copy.deepcopy(spec or {})
    q = re.sub(r"\s+", " ", str(teks or "").strip().lower())
    perubahan: list[str] = []
    ragu: list[dict] = []
    nilai_unik = nilai_unik or (lambda kol: [])

    def hasil(dikenali: bool) -> dict:
        return {"dikenali": dikenali, "spec": baru, "perubahan": perubahan, "ragu": ragu, "contoh": [] if dikenali else CONTOH[:3]}

    if not q:
        return hasil(False)

    # urutan
    if re.search(r"\b(urutkan|sortir|sort|order)\b", q) or re.search(r"\b(terbesar|terkecil|menurun|menaik|descending|ascending)\b", q):
        if re.search(r"(terbesar|menurun|desc|tinggi ke rendah|besar ke kecil|largest|highest|descending)", q):
            baru["urut"] = "turun"; perubahan.append("Urut dari terbesar")
        elif re.search(r"(terkecil|menaik|asc|rendah ke tinggi|kecil ke besar|smallest|lowest|ascending)", q):
            baru["urut"] = "naik"; perubahan.append("Urut dari terkecil")
    # N teratas
    m = re.search(r"(?:tampilkan |show |ambil )?(?:(\d{1,4}) (?:teratas|terbesar|paling besar|top)|top (\d{1,4})|(?:teratas|top) (\d{1,4}))", q)
    if m:
        n = int(next(g for g in m.groups() if g))
        baru["batas"] = max(1, min(n, 10000))
        if baru.get("urut") != "naik":
            baru["urut"] = "turun"
        perubahan.append(f"Tampilkan {n} teratas")
    # jenis chart
    if re.search(r"\b(jadikan|ubah jadi|ubah ke|ganti jadi|make it|change to|jadi)\b", q) or q.startswith("tampilkan sebagai"):
        for kata, tanda in KATA_TANDA:
            if kata in q:
                alasan = _cocok(baru, tanda)
                if alasan:
                    ragu.append({"pesan": alasan, "pilihan": []})
                elif baru.get("tanda") != tanda:
                    baru["tanda"] = tanda; perubahan.append(f"Jenis chart: {_NAMA_TANDA[tanda]}")
                else:
                    perubahan.append(f"Sudah {_NAMA_TANDA[tanda]}")
                break
    # perbandingan tahun lalu
    if re.search(r"(tahun lalu|tahun sebelumnya|year over year|\byoy\b|last year)", q):
        if baru.get("tanda") in ("garis", "area", "batang") and len(_dimensi(baru)) == 1:
            baru["kalkulasi"] = "yoy"; perubahan.append("Bandingkan dengan tahun lalu")
        else:
            ragu.append({"pesan": "Perbandingan tahun lalu butuh chart Garis/Area/Batang dengan satu dimensi waktu.", "pilihan": []})
    # label
    if re.search(r"\b(tampilkan|show) (label|angka)\b", q):
        baru["label"] = True; perubahan.append("Tampilkan label")
    elif re.search(r"\b(hilangkan|sembunyikan|hide) (label|angka)\b", q):
        baru["label"] = False; perubahan.append("Sembunyikan label")
    # filter
    if re.search(r"\b(hapus|bersihkan|clear|reset) (semua )?filter\b", q):
        baru["filter"] = []; perubahan.append("Hapus semua filter")
    elif not perubahan and not ragu:
        f, bingung = _hanya(q, baru, nilai_unik)
        if f:
            lama = [x for x in (baru.get("filter") or []) if x.get("field") != f["field"]]
            baru["filter"] = lama + [f]
            perubahan.append(f"Filter {f['field']} = {f['nilai'][0]}")
        if bingung:
            ragu.append(bingung)

    return hasil(bool(perubahan or ragu))
