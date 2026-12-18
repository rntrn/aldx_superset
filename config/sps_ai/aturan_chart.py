"""Aturan desain chart (PK 1.8): tujuh aturan yang mencegah chart yang menyesatkan atau tidak terbaca.

Dipakai oleh Auto chart/dashboard (auto.kandidat). Ke depan juga oleh Asisten AI (rencana) dan saran Studio, serta
"langkah kritik" Fase 5. Murni pandas: tidak menyentuh database, jadi mudah diuji.

Setiap aturan punya KODE, memeriksa satu calon chart (Saran), dan hasilnya salah satu dari:
    - tetap          chart sudah baik
    - diperbaiki     spesifikasi disesuaikan (mis. 5 teratas, rata-rata bergerak) dan alasannya ditambahkan
    - dibuang        chart akan menyesatkan atau tidak berisi pesan

    R1 SEBAR_BANYAK_TITIK   sebar butuh minimal 8 titik (kelompok); tidak ada "1 gelembung"
    R2 KODE_BUKAN_ANGKA     kolom kode kategori (0-4, 1-5) bukan sumbu waktu/angka: tanpa garis/area/sebar
    R3 GARIS_HARIAN_HALUS   deret > 90 titik (harian) diberi rata-rata bergerak + tren agar tidak bising
    R4 PIE_KOMPOSISI        pie hanya untuk 2-6 bagian dan tanpa satu bagian yang mendominasi (>= 85%)
    R5 BATANG_TERURUT       batang kategori diurutkan; lebih dari 15 batang = 15 teratas
    R6 SATU_PESAN           dua ukuran dengan skala beda > 50x tidak digambar di satu chart (ukuran kedua dibuang)
    R7 BERISI_PESAN         tidak semua nol dan tidak satu kategori saja
"""

from __future__ import annotations

from dataclasses import replace

import pandas as pd

MIN_TITIK_SEBAR = 8
MAKS_BAGIAN_PIE = 6
BATAS_DOMINAN = 0.85
BATAS_HARIAN = 90
MAKS_BATANG = 15
RASIO_SKALA = 50

KODE = ("SEBAR_BANYAK_TITIK", "KODE_BUKAN_ANGKA", "GARIS_HARIAN_HALUS", "PIE_KOMPOSISI",
        "BATANG_TERURUT", "SATU_PESAN", "BERISI_PESAN")


def _kode_kategori(df: pd.DataFrame, kolom: str) -> bool:
    """Kolom bilangan bulat kecil yang berfungsi sebagai label (0-4, 1-5), bukan hitungan."""
    if kolom not in df.columns:
        return False
    s = pd.to_numeric(df[kolom], errors="coerce").dropna()
    return len(s) > 0 and bool((s % 1 == 0).all()) and s.nunique() <= 12 and pd.api.types.is_numeric_dtype(df[kolom])


def _perbaiki(s, alasan: str, spec: dict | None = None):
    return replace(s, alasan=f"{s.alasan}; {alasan}" if s.alasan else alasan, spec=spec if spec is not None else s.spec)


def periksa(s, df: pd.DataFrame) -> list[str]:
    """Kode aturan yang DILANGGAR calon chart ini (tanpa mengubahnya). Dipakai uji dan langkah kritik."""
    langgar: list[str] = []
    dims = list(s.kelompok)
    d0 = dims[0] if dims else None
    n = int(df[d0].nunique()) if d0 in df.columns else 0
    if s.jenis == "sebar" and n < MIN_TITIK_SEBAR:
        langgar.append("SEBAR_BANYAK_TITIK")
    if s.jenis in ("garis", "area", "waterfall", "sebar") and any(_kode_kategori(df, d) for d in dims[:1]):
        langgar.append("KODE_BUKAN_ANGKA")
    if s.jenis in ("garis", "area") and d0 in df.columns and n > BATAS_HARIAN and not (s.spec.get("analitik") or {}).get("rata_bergerak"):
        langgar.append("GARIS_HARIAN_HALUS")
    if s.jenis == "pie":
        porsi = [abs(float(p["nilai"])) for p in s.pratinjau]
        total = sum(porsi)
        if not 2 <= n <= MAKS_BAGIAN_PIE or (total and max(porsi) / total >= BATAS_DOMINAN):
            langgar.append("PIE_KOMPOSISI")
    if s.jenis == "batang" and len(dims) == 1 and n > 1 and (s.spec.get("urut") != "turun" or (n > MAKS_BATANG and s.spec.get("batas", 99999) > MAKS_BATANG)):
        langgar.append("BATANG_TERURUT")
    if s.jenis in ("batang", "garis", "area") and len(s.metrik) > 1 and _rasio_skala(s, df) > RASIO_SKALA:
        langgar.append("SATU_PESAN")
    if s.pratinjau and s.jenis != "angka" and all(float(p["nilai"]) == 0 for p in s.pratinjau):
        langgar.append("BERISI_PESAN")
    if s.jenis not in ("angka", "gauge", "tabel") and dims and n <= 1:
        langgar.append("BERISI_PESAN")
    return langgar


def _rasio_skala(s, df: pd.DataFrame) -> float:
    kolom = [u["field"] for u in s.spec.get("kolom", []) + s.spec.get("baris", []) if u.get("peran") == "ukuran" and u["field"] in df.columns]
    totals = [abs(float(pd.to_numeric(df[k], errors="coerce").sum())) for k in kolom]
    totals = [t for t in totals if t > 0]
    return max(totals) / min(totals) if len(totals) > 1 else 1.0


def terapkan(saran: list, df: pd.DataFrame) -> list:
    """Daftar saran setelah aturan: yang menyesatkan dibuang, yang bisa diperbaiki disesuaikan."""
    hasil = []
    for s in saran:
        melanggar = set(periksa(s, df))
        if melanggar & {"SEBAR_BANYAK_TITIK", "KODE_BUKAN_ANGKA", "BERISI_PESAN"}:
            continue
        if "PIE_KOMPOSISI" in melanggar:
            alt = [j for j in ("batang",) + tuple(s.alternatif) if j != "pie"]
            if "batang" not in alt:
                continue
            s = replace(s, jenis="batang", id=s.id.replace("pie-", "batang-", 1), judul=s.judul.replace("Porsi", "Perbandingan", 1),
                        alasan=f"{s.alasan}; batang lebih jelas dari pie untuk bagian ini",
                        spec={**s.spec, "urut": "turun"})
            melanggar.discard("BATANG_TERURUT")
        spec = dict(s.spec)
        if "GARIS_HARIAN_HALUS" in melanggar:
            n = int(df[s.kelompok[0]].nunique())
            spec["analitik"] = {**(spec.get("analitik") or {}), "rata_bergerak": 30 if n > 365 else 7, "tren": True}
            s = _perbaiki(s, f"{n} titik: ditambah rata-rata bergerak {spec['analitik']['rata_bergerak']} dan garis tren", spec)
        if "BATANG_TERURUT" in melanggar:
            spec["urut"] = "turun"
            n = int(df[s.kelompok[0]].nunique()) if s.kelompok and s.kelompok[0] in df.columns else 0
            if n > MAKS_BATANG:
                spec["batas"] = MAKS_BATANG
                s = _perbaiki(s, f"{MAKS_BATANG} teratas dari {n}", spec)
            else:
                s = replace(s, spec=spec)
        if "SATU_PESAN" in melanggar:
            spec = dict(s.spec)
            for rak in ("kolom", "baris"):
                ukuran = [u for u in spec.get(rak, []) if u.get("peran") == "ukuran"]
                if len(ukuran) > 1:
                    spec[rak] = [u for u in spec[rak] if u.get("peran") != "ukuran"] + ukuran[:1]
            s = replace(s, metrik=s.metrik[:1], spec=spec, alasan=f"{s.alasan}; ukuran kedua dibuang (skala terlalu beda)")
        hasil.append(s)
    return hasil
