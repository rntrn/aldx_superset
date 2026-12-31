"""Analisis gambar dan sekuens biologis (DNA/RNA/protein). Berkas hanya diproses di memori, tidak disimpan.

    analisis_gambar(daftar [(nama, bytes)]) -> {"tabel", "kelompok", "kembar", "catatan"}
    analisis_sekuens(teks, motif="") -> {"sekuens": [...], "ringkas", "catatan"}
"""
from __future__ import annotations

import io
import re
from collections import Counter

import numpy as np

MAKS_GAMBAR = 24
MAKS_BYTE_GAMBAR = 6 * 1024 * 1024
MAKS_PIKSEL = 40_000_000
MAKS_SEKUENS = 200
MAKS_TEKS = 2_000_000
FORMAT_SAH = {"JPEG", "PNG", "GIF", "WEBP", "BMP"}


class Salah(ValueError):
    pass


def _gambar(nama: str, isi: bytes) -> dict:
    from PIL import Image, ImageFilter, UnidentifiedImageError

    if len(isi) > MAKS_BYTE_GAMBAR:
        raise Salah(f"{nama}: lebih dari 6 MB.")
    Image.MAX_IMAGE_PIXELS = MAKS_PIKSEL
    try:
        im = Image.open(io.BytesIO(isi))
        fmt = im.format or ""
        if fmt not in FORMAT_SAH:
            raise Salah(f"{nama}: format {fmt or 'tak dikenal'} tidak didukung (JPEG, PNG, GIF, WEBP, BMP).")
        lebar, tinggi = im.size
        im.draft("RGB", (256, 256))                 # JPEG: dekode langsung diperkecil (jauh lebih cepat)
        im = im.convert("RGB")
        im.thumbnail((256, 256))
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as e:
        raise Salah(f"{nama}: bukan gambar yang sah ({type(e).__name__}).") from None
    kecil = im.copy()
    kecil.thumbnail((128, 128))
    a = np.asarray(kecil, dtype=float)
    abu = a.mean(axis=2)
    lap = np.asarray(kecil.convert("L").filter(ImageFilter.FIND_EDGES), dtype=float)
    mini = np.asarray(im.convert("L").resize((8, 8)), dtype=float)
    bit = (mini > mini.mean()).flatten()
    q = kecil.quantize(colors=3, method=Image.Quantize.MEDIANCUT)       # warna dominan: cepat, tanpa pelatihan model
    pal = q.getpalette() or []
    urut = sorted(q.getcolors() or [], reverse=True)
    warna = ["#%02X%02X%02X" % tuple(pal[3 * i:3 * i + 3]) for _, i in urut]
    return {"nama": nama, "format": fmt, "lebar": lebar, "tinggi": tinggi, "ukuran_kb": round(len(isi) / 1024, 1),
            "merah": round(a[..., 0].mean(), 1), "hijau": round(a[..., 1].mean(), 1), "biru": round(a[..., 2].mean(), 1),
            "kecerahan": round(abu.mean(), 1), "kontras": round(abu.std(), 1), "ketajaman": round(lap.var(), 1),
            "warna_dominan": warna[0], "warna": warna, "hash": "".join("1" if b else "0" for b in bit)}


def analisis_gambar(daftar: list[tuple[str, bytes]]) -> dict:
    if not daftar:
        raise Salah("Pilih minimal satu gambar.")
    if len(daftar) > MAKS_GAMBAR:
        raise Salah(f"Paling banyak {MAKS_GAMBAR} gambar sekali analisis.")
    baris = [_gambar(n, b) for n, b in daftar]
    kembar = []
    for i in range(len(baris)):
        for j in range(i + 1, len(baris)):
            jarak = sum(x != y for x, y in zip(baris[i]["hash"], baris[j]["hash"]))
            warna_beda = max(abs(baris[i][c] - baris[j][c]) for c in ("merah", "hijau", "biru"))
            if jarak <= 5 and warna_beda < 25:                 # pola terang-gelap sama DAN warna rata-rata mirip
                kembar.append({"a": baris[i]["nama"], "b": baris[j]["nama"], "jarak": jarak})
    kelompok = []
    if len(baris) >= 4:
        from sklearn.cluster import KMeans
        from sklearn.preprocessing import StandardScaler
        f = np.array([[b["merah"], b["hijau"], b["biru"], b["kecerahan"], b["kontras"], np.log1p(b["ketajaman"])] for b in baris])
        k = min(3, len(baris) // 2)
        lab = KMeans(n_clusters=k, n_init=5, random_state=0).fit_predict(StandardScaler().fit_transform(f))
        for g in range(k):
            kelompok.append({"kelompok": g + 1, "anggota": [b["nama"] for b, x in zip(baris, lab) if x == g]})
    for b in baris:
        b.pop("hash")
    catatan = ("Ciri dihitung dari gambar yang diperkecil (maks. 128 px). Gambar kembar = pola kecerahan 8×8 hampir sama "
               "(selisih ≤ 5 dari 64 bit) dan warna rata-rata berdekatan. Pengelompokan memakai warna rata-rata, kecerahan, kontras, ketajaman." +
               ("" if kelompok else " Pengelompokan butuh minimal 4 gambar."))
    return {"tabel": baris, "kelompok": kelompok, "kembar": kembar, "catatan": catatan}


# --- sekuens -----------------------------------------------------------------------------------------------------

KODON = {a + b + c: aa for (a, b, c), aa in zip(
    ((x, y, z) for x in "TCAG" for y in "TCAG" for z in "TCAG"), "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG")}
KOMPLEMEN = str.maketrans("ACGTUNRYKMSWBDHV", "TGCAANYRMKSWVHDB")
MASSA_AA = {"A": 71.08, "R": 156.19, "N": 114.10, "D": 115.09, "C": 103.14, "E": 129.12, "Q": 128.13, "G": 57.05, "H": 137.14, "I": 113.16,
            "L": 113.16, "K": 128.17, "M": 131.19, "F": 147.18, "P": 97.12, "S": 87.08, "T": 101.10, "W": 186.21, "Y": 163.18, "V": 99.13}
KYTE = {"A": 1.8, "R": -4.5, "N": -3.5, "D": -3.5, "C": 2.5, "E": -3.5, "Q": -3.5, "G": -0.4, "H": -3.2, "I": 4.5, "L": 3.8, "K": -3.9,
        "M": 1.9, "F": 2.8, "P": -1.6, "S": -0.8, "T": -0.7, "W": -0.9, "Y": -1.3, "V": 4.2}


def _baca_fasta(teks: str) -> list[tuple[str, str]]:
    if len(teks) > MAKS_TEKS:
        raise Salah("Teks terlalu panjang (maksimal 2 juta karakter).")
    hasil, nama, buf = [], "sekuens-1", []
    for baris in teks.splitlines():
        baris = baris.strip()
        if baris.startswith(">"):
            if buf:
                hasil.append((nama, "".join(buf)))
            nama, buf = baris[1:].strip()[:80] or f"sekuens-{len(hasil) + 1}", []
        elif baris:
            buf.append(re.sub(r"[\s\d]", "", baris).upper())
    if buf:
        hasil.append((nama, "".join(buf)))
    if not hasil:
        raise Salah("Tempel sekuens (format FASTA atau huruf saja).")
    if len(hasil) > MAKS_SEKUENS:
        raise Salah(f"Paling banyak {MAKS_SEKUENS} sekuens.")
    return hasil


def _jenis(s: str) -> str:
    himpunan = set(s)
    if himpunan <= set("ACGTN"):
        return "DNA"
    if himpunan <= set("ACGUN"):
        return "RNA"
    if himpunan <= set("ACDEFGHIKLMNPQRSTVWYXBZUO*"):
        return "protein"
    raise Salah("Ada karakter yang bukan huruf DNA, RNA, atau asam amino.")


def _orf(dna: str, min_kodon: int = 30) -> list[dict]:
    hasil = []
    for untai, s in (("+", dna), ("-", dna.translate(KOMPLEMEN)[::-1])):
        for bingkai in range(3):
            i = bingkai
            while i + 3 <= len(s):
                if s[i:i + 3] == "ATG":
                    j = i
                    protein = []
                    while j + 3 <= len(s):
                        aa = KODON.get(s[j:j + 3], "X")
                        if aa == "*":
                            break
                        protein.append(aa)
                        j += 3
                    else:
                        j = -1
                    if j != -1 and len(protein) >= min_kodon:
                        hasil.append({"untai": untai, "bingkai": bingkai + 1, "mulai": i + 1, "panjang_aa": len(protein), "protein": "".join(protein)[:60]})
                    i = (j if j != -1 else i) + 3
                else:
                    i += 3
    return sorted(hasil, key=lambda o: -o["panjang_aa"])[:10]


def _satu(nama: str, s: str, motif: str) -> dict:
    jenis = _jenis(s)
    keluar = {"nama": nama, "jenis": jenis, "panjang": len(s)}
    hitung = Counter(s)
    keluar["komposisi"] = {k: round(100 * v / len(s), 1) for k, v in sorted(hitung.items(), key=lambda t: -t[1])[:10]}
    if jenis in ("DNA", "RNA"):
        dna = s.replace("U", "T")
        keluar["gc_persen"] = round(100 * (dna.count("G") + dna.count("C")) / len(dna), 1)
        keluar["balik_komplemen"] = dna.translate(KOMPLEMEN)[::-1][:60]
        kmer = Counter(dna[i:i + 3] for i in range(len(dna) - 2))
        keluar["kmer3"] = [[k, v] for k, v in kmer.most_common(5)]
        keluar["orf"] = _orf(dna)
        if len(dna) >= 3:
            keluar["terjemah_bingkai1"] = "".join(KODON.get(dna[i:i + 3], "X") for i in range(0, len(dna) - 2, 3))[:80]
    else:
        aa = [x for x in s if x in MASSA_AA]
        if aa:
            keluar["massa_dalton"] = round(sum(MASSA_AA[x] for x in aa) + 18.02, 1)
            keluar["gravy"] = round(sum(KYTE[x] for x in aa) / len(aa), 2)
    if motif:
        m = motif.upper()
        # hanya huruf, '.' (huruf apa saja) dan [kelas huruf]: tanpa pengulang/grup, jadi aman dari ekspresi reguler yang membebani server
        if not re.fullmatch(r"(?:[A-Z.]|\[[A-Z]+\])+", m):
            raise Salah("Motif hanya boleh huruf, titik (huruf apa saja), dan kelas seperti [AT]. Contoh: GA[AT]TTC.")
        if jenis != "protein":                      # N = nukleotida apa saja (di luar kelas huruf)
            m = "".join("[ACGTU]" if t == "N" else t for t in re.findall(r"\[[A-Z]+\]|[A-Z.]", m))
        pola = re.compile(m)
        keluar["motif"] = [m.start() + 1 for m in pola.finditer(s)][:50]
    return keluar


def analisis_sekuens(teks: str, motif: str = "") -> dict:
    motif = (motif or "").strip()[:60]
    daftar = [_satu(n, s, motif) for n, s in _baca_fasta(teks)]
    gc = [d["gc_persen"] for d in daftar if "gc_persen" in d]
    ringkas = {"jumlah": len(daftar), "total_panjang": sum(d["panjang"] for d in daftar)}
    if gc:
        ringkas["gc_rata_rata"] = round(sum(gc) / len(gc), 1)
    return {"sekuens": daftar, "ringkas": ringkas,
            "catatan": "Dihitung di memori, tidak disimpan. ORF: kodon ATG sampai stop, minimal 30 asam amino, kedua untai. Bukan pengganti perangkat lunak klinis."}
