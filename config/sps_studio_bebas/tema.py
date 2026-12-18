"""Tema kanvas: 6 suasana x 3 varian (terang, gelap, kontras). Hanya nama yang disimpan di berkas kanvas;
warna dihitung dari sini (satu sumber untuk server & browser). Huruf memakai berkas lokal sps_studio/static/huruf."""

from __future__ import annotations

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


def tema(suasana: str, varian: str) -> dict:
    """Kembalikan warna lengkap satu tema; nilai tak dikenal diganti bawaan."""
    if suasana not in SUASANA:
        suasana = BAWAAN["suasana"]
    if varian not in VARIAN:
        varian = BAWAAN["varian"]
    nama, huruf, ag, at, dg, tr = SUASANA[suasana]
    if varian == "terang":
        t = dict(bg=tr[0], kartu=tr[1], teks="#1a2233", redup="#555e6e", a1=at[0], a2=at[1], garis="#d8dce6")
    elif varian == "kontras":
        t = dict(bg="#000000", kartu="#141414", teks="#ffffff", redup="#c9cdd6", a1=ag[0], a2=ag[1], garis="#333333")
    else:
        t = dict(bg=dg[0], kartu=dg[1], teks="#f4f6fb", redup="#b9c0cf", a1=ag[0], a2=ag[1], garis="#2a3548")
    return {**t, "suasana": suasana, "varian": varian, "nama": f"{nama} · {varian.capitalize()}", "huruf": huruf,
            "piksel": suasana == "arkade"}


def semua() -> dict:
    return {s: {v: tema(s, v) for v in VARIAN} for s in SUASANA}
