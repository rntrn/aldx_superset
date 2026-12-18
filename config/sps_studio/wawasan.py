"""Wawasan Studio (PK 2.9): temuan otomatis dari hasil kueri lembar kerja yang sedang tampil.

Prinsip:
  - Semua angka DIHITUNG di server dari baris hasil yang sama dengan tabel "Lihat data" (tanpa kueri tambahan,
    hak akses & RLS pengguna ikut). Kalimat disusun dari angka itu lewat templat; tidak ada LLM yang menulis angka.
  - Jujur: bila data tidak cukup atau kalkulasi mengubah arti nilai, kartu tidak dibuat dan `pesan` menjelaskan.
  - Porsi (% dari total) hanya untuk agregat yang dapat dijumlahkan (SUM/COUNT) dan nilai tidak negatif.

Hasil: {"kartu": [{"jenis", "judul", "kalimat", "angka": {...}}], "pesan": str | "", "catatan": [str]}
Jenis kartu: porsi_terbesar, terbesar, puncak, perubahan_terakhir, pertumbuhan_tercepat.
"""

from __future__ import annotations

from typing import Any

AGREGAT_JUMLAH = ("SUM", "COUNT")
MIN_PERIODE = 3            # deret waktu butuh minimal 3 titik agar "tren" berarti
MIN_KATEGORI = 2


def _ribu(x: float, desimal: int = 0) -> str:
    s = f"{abs(x):,.{desimal}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return ("-" if x < 0 and float(s.replace(".", "").replace(",", ".")) != 0 else "") + s


def angka(x: float) -> str:
    """Format Indonesia ringkas: 1,2 miliar / 3,4 juta / 12.500."""
    a = abs(x)
    if a >= 1e12:
        return _ribu(x / 1e12, 1) + " triliun"
    if a >= 1e9:
        return _ribu(x / 1e9, 1) + " miliar"
    if a >= 1e6:
        return _ribu(x / 1e6, 1) + " juta"
    return _ribu(x, 0 if a >= 100 or float(a).is_integer() else 1)


def persen(x: float) -> str:
    return _ribu(x, 1) + "%"


def _num(v: Any) -> float | None:
    if isinstance(v, bool) or v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _kartu(jenis: str, judul: str, kalimat: str, **angka_: Any) -> dict:
    return {"jenis": jenis, "judul": judul, "kalimat": kalimat, "angka": angka_}


def _porsi(per: list[tuple[Any, float]], dim: str, ukuran: str, jumlah: bool, konteks: str = "") -> list[dict]:
    """per = [(nilai dimensi, angka)] -> kartu porsi terbesar (atau terbesar saja bila bukan agregat jumlah)."""
    if len(per) < MIN_KATEGORI:
        return []
    per = sorted(per, key=lambda p: -p[1])
    nama, nilai = per[0]
    total = sum(v for _, v in per)
    if jumlah and total > 0 and all(v >= 0 for _, v in per):
        p = nilai / total * 100
        tiga = sum(v for _, v in per[:3]) / total * 100
        kal = f"{nama} adalah {dim} terbesar{konteks}: {angka(nilai)} atau {persen(p)} dari total {angka(total)}."
        if len(per) > 3:
            kal += f" Tiga teratas menyumbang {persen(tiga)}."
        return [_kartu("porsi_terbesar", f"Porsi terbesar · {dim}", kal, nama=nama, nilai=nilai, total=total,
                       porsi=p, porsi_tiga=tiga, jumlah_nilai=len(per))]
    kal = f"{nama} adalah {dim} dengan {ukuran} tertinggi{konteks}: {angka(nilai)}."
    return [_kartu("terbesar", f"Tertinggi · {dim}", kal, nama=nama, nilai=nilai, jumlah_nilai=len(per))]


def _urut_waktu(baris: list[dict], waktu: str, ukuran: str) -> list[tuple[Any, float]]:
    gabung: dict[Any, float] = {}
    for b in baris:
        v = _num(b.get(ukuran))
        if v is None or b.get(waktu) is None:
            continue
        gabung[b[waktu]] = gabung.get(b[waktu], 0.0) + v
    return sorted(gabung.items(), key=lambda p: str(p[0]))


def _tumbuh(sebelum: float, kini: float) -> float | None:
    return (kini - sebelum) / sebelum * 100 if sebelum > 0 else None


def _kartu_waktu(deret: list[tuple[Any, float]], waktu: str, ukuran: str) -> list[dict]:
    kartu = []
    puncak = max(deret, key=lambda p: p[1])
    kartu.append(_kartu("puncak", f"Puncak · {waktu}", f"{ukuran} tertinggi ada di {puncak[0]}: {angka(puncak[1])}.",
                        periode=puncak[0], nilai=puncak[1]))
    (p0, a), (p1, b) = deret[-2], deret[-1]
    g = _tumbuh(a, b)
    if g is not None:
        arah = "naik" if b >= a else "turun"
        kartu.append(_kartu("perubahan_terakhir", "Perubahan terakhir",
                            f"{ukuran} {arah} {persen(abs(g))} dari {p0} ({angka(a)}) ke {p1} ({angka(b)}).",
                            dari=p0, ke=p1, sebelum=a, kini=b, persen=g))
    langkah = [(deret[i][0], deret[i + 1][0], deret[i][1], deret[i + 1][1], _tumbuh(deret[i][1], deret[i + 1][1]))
               for i in range(len(deret) - 1)]
    langkah = [s for s in langkah if s[4] is not None]
    if langkah:
        t = max(langkah, key=lambda s: s[4])
        if t[4] > 0:
            kartu.append(_kartu("pertumbuhan_tercepat", "Pertumbuhan tercepat",
                                f"Lonjakan terbesar: {persen(t[4])} dari {t[0]} ({angka(t[2])}) ke {t[1]} ({angka(t[3])}).",
                                dari=t[0], ke=t[1], sebelum=t[2], kini=t[3], persen=t[4]))
    return kartu


def hitung(hasil: dict, *, ukuran: str | None, agg: str = "SUM", metrik: bool = False, kalkulasi: str = "",
           batas: int = 0) -> dict:
    """hasil = keluaran lembar.jalankan (kolom, baris, dimensi, waktu). Tidak pernah melempar: gagal -> pesan."""
    try:
        return _hitung(hasil, ukuran, agg, metrik, kalkulasi, batas)
    except Exception:  # noqa: BLE001 - wawasan hanya pelengkap, tidak boleh menggagalkan kueri
        return {"kartu": [], "pesan": "Wawasan tidak dapat dihitung untuk susunan ini.", "catatan": []}


def _hitung(hasil: dict, ukuran: str | None, agg: str, metrik: bool, kalkulasi: str, batas: int) -> dict:
    baris, dimensi, waktu = hasil.get("baris") or [], hasil.get("dimensi") or [], hasil.get("waktu") or []
    keluar: dict = {"kartu": [], "pesan": "", "catatan": []}
    if not ukuran or not dimensi:
        keluar["pesan"] = "Wawasan muncul bila ada minimal satu dimensi dan satu ukuran di lembar."
        return keluar
    if kalkulasi:
        keluar["pesan"] = "Wawasan dimatikan selama \"Hitung\" bukan Nilai asli, karena nilainya sudah diubah."
        return keluar
    if len(baris) < 2:
        keluar["pesan"] = "Data belum cukup untuk wawasan: hanya ada satu baris."
        return keluar
    jumlah = agg in AGREGAT_JUMLAH and not metrik
    if batas and len(baris) >= batas:
        keluar["catatan"].append(f"Hasil dibatasi {batas} baris; wawasan hanya dari baris yang tampil.")
    tm = [d for d in dimensi if d in waktu]
    kat = [d for d in dimensi if d not in waktu]
    if len(dimensi) == 1 and not tm:
        d = dimensi[0]
        per = [(b.get(d), v) for b in baris if (v := _num(b.get(ukuran))) is not None]
        keluar["kartu"] += _porsi(per, d, ukuran, jumlah)
        if not jumlah:
            keluar["catatan"].append(f"Porsi tidak dihitung: {ukuran} bukan agregat yang bisa dijumlahkan (SUM/COUNT).")
    elif len(dimensi) == 1:
        deret = _urut_waktu(baris, tm[0], ukuran)
        if len(deret) < MIN_PERIODE:
            keluar["pesan"] = f"Data belum cukup untuk tren: baru {len(deret)} periode (butuh minimal {MIN_PERIODE})."
        else:
            keluar["kartu"] += _kartu_waktu(deret, tm[0], ukuran)
    elif len(dimensi) == 2 and len(tm) == 1 and len(kat) == 1:
        w, k = tm[0], kat[0]
        periode = sorted({b.get(w) for b in baris if b.get(w) is not None}, key=str)
        if len(periode) < 2:
            keluar["pesan"] = "Data belum cukup untuk membandingkan periode: baru satu periode."
            return keluar
        akhir, awal = periode[-1], periode[-2]
        per_akhir: dict[Any, float] = {}
        per_awal: dict[Any, float] = {}
        for b in baris:
            v = _num(b.get(ukuran))
            if v is None:
                continue
            if b.get(w) == akhir:
                per_akhir[b.get(k)] = per_akhir.get(b.get(k), 0.0) + v
            elif b.get(w) == awal:
                per_awal[b.get(k)] = per_awal.get(b.get(k), 0.0) + v
        keluar["kartu"] += _porsi(list(per_akhir.items()), k, ukuran, jumlah, f" pada {akhir}")
        tumbuh = [(n, per_awal[n], v, _tumbuh(per_awal[n], v)) for n, v in per_akhir.items() if n in per_awal]
        tumbuh = [t for t in tumbuh if t[3] is not None]
        if tumbuh:
            n, a, b, g = max(tumbuh, key=lambda t: t[3])
            if g > 0:
                keluar["kartu"].append(_kartu(
                    "pertumbuhan_tercepat", f"Pertumbuhan tercepat · {k}",
                    f"{n} tumbuh tercepat: {persen(g)} dari {awal} ({angka(a)}) ke {akhir} ({angka(b)}).",
                    nama=n, dari=awal, ke=akhir, sebelum=a, kini=b, persen=g, dibandingkan=len(tumbuh)))
        if not keluar["kartu"]:
            keluar["pesan"] = "Tidak ada kategori yang cukup data untuk dibandingkan antar periode."
    else:
        keluar["pesan"] = "Wawasan tersedia untuk satu dimensi, atau satu dimensi waktu + satu dimensi kategori."
    if not keluar["kartu"] and not keluar["pesan"]:
        keluar["pesan"] = "Belum ada temuan yang menonjol dari data ini."
    return keluar
