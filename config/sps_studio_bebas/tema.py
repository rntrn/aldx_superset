"""Tema kanvas: 6 suasana bawaan x 3 varian (terang, gelap, kontras) + suasana KUSTOM dari AI Direktur Kreatif.

Hanya nama (atau palet kustom kecil) yang disimpan di berkas kanvas; warna lengkap dihitung dari sini (satu sumber untuk
server & browser). Huruf memakai berkas lokal sps_studio/static/huruf.

Kontras: semua pasangan teks/latar yang dipakai kanvas (teks, teks redup, aksen sebagai teks; semuanya terhadap latar &
kartu) wajib >= 4,5:1 (WCAG AA). Palet kustom TIDAK dipercaya: latar & aksen digeser sampai lolos, di server, setiap
kali kanvas dibersihkan. Teks di atas warna aksen (chip aktif, label) memilih hitam/putih yang paling terbaca (di1/di2).
"""

from __future__ import annotations

import re

# suasana -> (nama, huruf, [aksen gelap x2], [aksen terang x2], [latar gelap], [latar terang])
SUASANA = {
    "samudra": ("Samudra", "Space Grotesk", ("#38bdf8", "#5eead4"), ("#0e7490", "#0f766e"), ("#0b1f2a", "#12303f"), ("#eef7fa", "#ffffff")),
    "senja":   ("Senja Kopi", "Playfair Display", ("#fbbf24", "#fb923c"), ("#b45309", "#9a3412"), ("#1f1410", "#32211a"), ("#fbf3e8", "#fffaf2")),
    "hutan":   ("Hutan Hujan", "Space Grotesk", ("#4ade80", "#bef264"), ("#166534", "#4d7c0f"), ("#0d1f14", "#16301f"), ("#eef7ee", "#ffffff")),
    "arkade":  ("Arkade Malam", "JetBrains Mono", ("#ffcc29", "#ff5d8f"), ("#c2410c", "#be185d"), ("#0f1020", "#1b1d38"), ("#fff8e1", "#ffffff")),
    "biru":    ("Biru Resmi", "Inter", ("#60a5fa", "#a78bfa"), ("#1e3a8a", "#4338ca"), ("#0b1530", "#14224a"), ("#f1f4fb", "#ffffff")),
    "mawar":   ("Mawar", "Playfair Display", ("#f472b6", "#fda4af"), ("#be185d", "#9f1239"), ("#24101a", "#381a29"), ("#fdf1f5", "#ffffff")),
}
VARIAN = ("terang", "gelap", "kontras")
BAWAAN = {"suasana": "biru", "varian": "terang"}
KUSTOM = "kustom"
# Huruf yang benar-benar tersedia lokal (sps_studio/static/huruf/huruf.css). Daftar putih untuk usulan AI.
HURUF = ("Inter", "JetBrains Mono", "Lora", "Montserrat", "Oswald", "Playfair Display", "Plus Jakarta Sans", "Poppins",
         "Roboto Slab", "Space Grotesk")
MIN_KONTRAS = 4.5

TEKS = {"terang": "#1a2233", "gelap": "#f4f6fb", "kontras": "#ffffff"}
REDUP = {"terang": "#555e6e", "gelap": "#b9c0cf", "kontras": "#c9cdd6"}
LATAR_KONTRAS = ("#000000", "#141414")
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


# ---------- warna & kontras ----------
def _rgb(h: str) -> tuple[int, int, int]:
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def _hex(c: tuple[float, float, float]) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in c)


def _lum(h: str) -> float:
    def kanal(v: int) -> float:
        s = v / 255
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4
    r, g, b = (kanal(v) for v in _rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def rasio(a: str, b: str) -> float:
    """Rasio kontras WCAG antara dua warna #rrggbb."""
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _campur(a: str, ke: str, t: float) -> str:
    x, y = _rgb(a), _rgb(ke)
    return _hex(tuple(x[i] + (y[i] - x[i]) * t for i in range(3)))


def _geser(warna: str, ke: str, lolos) -> str:
    """Geser `warna` selangkah demi selangkah ke `ke` (hitam/putih) sampai lolos(warna); selalu berakhir lolos."""
    for i in range(21):
        c = _campur(warna, ke, i / 20)
        if lolos(c):
            return c
    return ke


def _hex_sah(v) -> str | None:
    return str(v).strip().lower() if isinstance(v, str) and _HEX.match(v.strip()) else None


def teks_di_atas(warna: str) -> str:
    """Hitam atau putih, yang paling terbaca di atas `warna` (selalu >= 4,5:1)."""
    return "#000000" if rasio(warna, "#000000") >= rasio(warna, "#ffffff") else "#ffffff"


# ---------- palet kustom ----------
def kustom_sah(raw) -> dict | None:
    """Palet kustom dari luar (AI/browser) -> palet aman, atau None bila tidak terbaca.
    Bentuk: {"nama", "huruf", "aksen": [2 hex], "gelap": [latar, kartu], "terang": [latar, kartu]}.
    Latar digeser sampai teks & teks redup terbaca; aksen digeser saat tema dihitung (lihat _aksen)."""
    if not isinstance(raw, dict):
        return None
    ak, ge, te = (raw.get(k) for k in ("aksen", "gelap", "terang"))
    if not all(isinstance(x, list) and len(x) == 2 for x in (ak, ge, te)):
        return None
    ak, ge, te = ([_hex_sah(v) for v in x] for x in (ak, ge, te))
    if None in ak + ge + te:
        return None
    huruf = raw.get("huruf") if raw.get("huruf") in HURUF else BAWAAN_HURUF
    nama = re.sub(r"[\x00-\x1f<>]", "", str(raw.get("nama") or "")).strip()[:40] or "Suasana kustom"
    gelap = [_geser(c, "#000000", lambda x: rasio(TEKS["gelap"], x) >= MIN_KONTRAS and rasio(REDUP["gelap"], x) >= MIN_KONTRAS) for c in ge]
    terang = [_geser(c, "#ffffff", lambda x: rasio(TEKS["terang"], x) >= MIN_KONTRAS and rasio(REDUP["terang"], x) >= MIN_KONTRAS) for c in te]
    return {"nama": nama, "huruf": huruf, "aksen": ak, "gelap": gelap, "terang": terang}


BAWAAN_HURUF = "Inter"


def _aksen(aksen: list[str], varian: str, latar: list[str]) -> list[str]:
    """Aksen untuk satu varian: digeser terang (gelap/kontras) atau gelap (terang) sampai >= 4,5:1 terhadap semua latar."""
    if varian == "terang":
        return [_geser(a, "#000000", lambda x: all(rasio(x, l) >= MIN_KONTRAS for l in latar)) for a in aksen]
    lat = list(latar) + (list(LATAR_KONTRAS) if varian == "kontras" else [])
    return [_geser(a, "#ffffff", lambda x: all(rasio(x, l) >= MIN_KONTRAS for l in lat)) for a in aksen]


def _susun(nama: str, huruf: str, suasana: str, varian: str, ag, at, dg, tr, piksel: bool) -> dict:
    if varian == "terang":
        t = dict(bg=tr[0], kartu=tr[1], teks=TEKS["terang"], redup=REDUP["terang"], a1=at[0], a2=at[1], garis="#d8dce6")
        t["a1"], t["a2"] = _aksen([at[0], at[1]], "terang", [tr[0], tr[1]])
    elif varian == "kontras":
        t = dict(bg=LATAR_KONTRAS[0], kartu=LATAR_KONTRAS[1], teks=TEKS["kontras"], redup=REDUP["kontras"], a1=ag[0], a2=ag[1], garis="#333333")
        t["a1"], t["a2"] = _aksen([ag[0], ag[1]], "kontras", list(LATAR_KONTRAS))
    else:
        t = dict(bg=dg[0], kartu=dg[1], teks=TEKS["gelap"], redup=REDUP["gelap"], a1=ag[0], a2=ag[1], garis="#2a3548")
        t["a1"], t["a2"] = _aksen([ag[0], ag[1]], "gelap", [dg[0], dg[1]])
    t["di1"], t["di2"] = teks_di_atas(t["a1"]), teks_di_atas(t["a2"])
    t["kontras_min"] = round(min(rasio(t[a], t[b]) for a in ("teks", "redup", "a1") for b in ("bg", "kartu")), 2)
    return {**t, "suasana": suasana, "varian": varian, "nama": f"{nama} · {varian.capitalize()}", "huruf": huruf, "piksel": piksel}


def tema(suasana: str, varian: str, kustom: dict | None = None) -> dict:
    """Kembalikan warna lengkap satu tema; nilai tak dikenal diganti bawaan."""
    if varian not in VARIAN:
        varian = BAWAAN["varian"]
    if suasana == KUSTOM and (k := kustom_sah(kustom)):
        return _susun(k["nama"], k["huruf"], KUSTOM, varian, k["aksen"], k["aksen"], k["gelap"], k["terang"], False)
    if suasana not in SUASANA:
        suasana = BAWAAN["suasana"]
    nama, huruf, ag, at, dg, tr = SUASANA[suasana]
    return _susun(nama, huruf, suasana, varian, ag, at, dg, tr, suasana == "arkade")


def semua() -> dict:
    return {s: {v: tema(s, v) for v in VARIAN} for s in SUASANA}


def semua_kustom(kustom: dict | None) -> dict | None:
    """Tiga varian untuk satu palet kustom (dikirim ke browser bersama kanvas), atau None bila palet tak sah."""
    k = kustom_sah(kustom)
    return {v: tema(KUSTOM, v, k) for v in VARIAN} if k else None
