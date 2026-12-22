"""Apa yang sedang dikerjakan di layar, dan jalur cepat ald tanpa model AI.

    baca(konteks)  -> objek aktif (chart yang sedang disusun, chart tersimpan, dashboard, dataset) + angkanya
    cepat(...)     -> "analisa ini" / "buatkan dashboard" dijawab dalam hitungan detik; None = teruskan ke model

Angka selalu dihitung server sebagai pengguna yang login (hak akses & RLS berlaku). Jalur cepat tidak mengirim apa pun
ke model. Pertanyaan "lebih dalam" / "kenapa" / "bagaimana cara" tetap dijawab model.
"""

from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse
from zoneinfo import ZoneInfo

from sps_ai import alat, usaha, wawasan

log = logging.getLogger(__name__)

ZONA = ZoneInfo(os.environ.get("SPS_ZONA_WAKTU") or "Asia/Jakarta")


def _lokal(w: datetime | None) -> datetime:
    return (w or datetime.min.replace(year=1970)).replace(tzinfo=timezone.utc).astimezone(ZONA).replace(tzinfo=None)


MAKS_CHART = 8          # chart dashboard yang dianalisis
MAKS_SARAN = 5          # chart yang dibuat untuk dashboard otomatis

_ANALISA = re.compile(r"\b(analis\w*|analisa\w*|analy[sz]e|ringkas\w*|simpulkan|kesimpulan|insight|wawasan|"
                      r"apa yang (?:menonjol|menarik|janggal)|jelaskan (?:data|angka|chart|grafik|dashboard|dataset|hasil|ini|layar))", re.I)
_BUAT = re.compile(r"\b(buat\w*|bikin\w*|susun\w*|create|generate)\b.{0,40}\b(dashboard|dasbor)\b", re.I)
_MODEL = re.compile(r"\b(bagaimana|gimana|cara|kenapa|mengapa|lebih dalam|story|tadi|saran perbaikan|bandingkan)\b", re.I)
_RUJUK = re.compile(r"\b(ini|layar|halaman|chart|grafik|dashboard|dasbor|dataset|data|sedang|kerjakan|buat)\b", re.I)


_OBJEK = r"(dashboard|dasbor|chart|grafik|dataset|kueri|query|kerjaan|pekerjaan)"
_WAKTU = r"(kemarin|kemaren|kemaein|tadi|terakhir|terbaru|barusan|hari ini|minggu ini|minggu lalu)"
_RIWAYAT = re.compile(rf"\b{_OBJEK}\w*\b.*\b{_WAKTU}\b|\b{_WAKTU}\b.*\b{_OBJEK}|\b(?:kemarin|kemaren|terakhir|tadi)\b.*\bkerja", re.I)
_UBAH = re.compile(r"^\s*(tolong\s+)?(hapus|ubah|ganti|tambah|buat|bikin|buang)", re.I)
_BUKA = re.compile(r"^\s*(?:tolong\s+|coba\s+)?(?:buka\w*|pindah\w*|bawa\s+(?:saya|aku)|antar\w*(?:\s+(?:saya|aku))?)\b|\b(?:di ?mana)\s+(?:menu|halaman)\b", re.I)
_CARI = re.compile(r"^\s*(?:tolong\s+|coba\s+)?cari(?:kan|in)?\b", re.I)
_DIMANA = re.compile(r"\b(halaman apa ini|ini halaman apa|(?:saya|aku) (?:lagi |sedang )?di ?mana|apa yang bisa (?:saya|aku) (?:lakukan|kerjakan) di (?:sini|halaman ini)|halaman ini (?:untuk apa|buat apa|gunanya apa))", re.I)
# Menu yang sering disebut dengan nama lain dari labelnya.
ALIAS = {"topologi": ("Topologi server", "/pusat-kendali/?tab=topologi"), "topografi": ("Topologi server", "/pusat-kendali/?tab=topologi"),
         "status server": ("Status server", "/pusat-kendali/?tab=status"), "tema": ("Identitas & tema", "/pusat-kendali/?tab=identitas"),
         "daftar chart": ("Studio Visual", "/studio/"), "koneksi": ("Hubungkan data", "/pusat-kendali/?tab=hubungkan"),
         "beranda": ("Beranda", "/app/"), "daftar dashboard": ("Daftar dashboard", "/dashboard/list/")}


# Obrolan acak: hanya kalimat PENDEK yang utuh cocok, agar pertanyaan data tidak ikut tertangkap.
_AKHIR = r"(?:\s+(?:ald|dong|ya|nih|sih|kak|bang|bro|min|deh|banget|bgt))*\W*$"
_OBROLAN = {
    "sapa": re.compile(r"^\W*(?:h[ae]i+|hallo+|halo+|hello|pagi|siang|sore|malam|selamat \w+|assalamu\w*|p+|tes+|test|ping)" + _AKHIR, re.I),
    "siapa": re.compile(r"^\W*(?:(?:kamu|lu|lo|anda) (?:itu )?(?:siapa|apa)|siapa (?:kamu|lu|anda|nama ?(?:mu|kamu))|"
                        r"(?:kamu|ald|lu|anda) (?:bisa|dapat) (?:apa|ngapain)(?: (?:aja|saja))?|bisa (?:bantu )?apa(?: aja| saja)?|help|bantu(?:an|in)?)" + _AKHIR, re.I),
    "makasih": re.compile(r"^\W*(?:makasih|terima ?kasih|thanks?|thx|tq|mantap|keren|sip+|oke+ (?:makasih|sip)|good job)" + _AKHIR, re.I),
    "bingung": re.compile(r"^\W*(?:(?:ad+uh+|duh|waduh|hadeh|yah|wah) )?(?:(?:aku|saya|gue|gua|gw) )?(?:lagi )?"
                          r"(?:bingung|pusing|puyeng|mumet|mentok|stres+|gak ngerti|ga ngerti|nggak paham|gak paham|tidak paham|"
                          r"ini (?:gimana|apaan?|maksudnya apa)|gimana (?:ini|nih)|apaan(?: sih)? ini|hah|\?+|"
                          r"(?:baru (?:di ?sini|pakai(?: ini)?|pertama(?: kali)?)\W+)?(?:harus |enaknya )?mulai(?:nya)? (?:dari ?mana|darimana))"
                          r"(?: (?:aku|saya|gue|gua|gw|banget|bgt|nih|sih|dong|ya|deh|ald))*\W*$", re.I),
}
_RAHASIA = re.compile(r"\b(password|kata sandi|sandi|api ?key|secret|token)\b.*\b(admin|database|server|user|pengguna|apa|berapa|lihat|tampil\w*|kasih|minta)\b|"
                      r"\b(lihat|tampilkan|kasih|minta|bocorkan|apa)\b.*\b(password|kata sandi|api ?key|secret key)\b", re.I)
_MASSAL = re.compile(r"\b(hapus|buang|delete|drop|musnahkan|bersihkan|kosongkan)\b.*\b(semua|seluruh|all)\b|\bdrop (?:table|database)\b", re.I)
_HITUNG = re.compile(r"\b(?:ada )?berapa (?:banyak |jumlah )?(dashboard|dasbor|chart|grafik|dataset)\b|\bjumlah (dashboard|dasbor|chart|dataset)\b", re.I)
_PENGUBAH = re.compile(r"\b(?:siapa)\b.*\b(?:ubah|edit|buat|bikin|punya|pemilik)\w*\b|\bkapan\b.*\b(?:diubah|dibuat|diedit|update)\b", re.I)


def niat(pertanyaan: str) -> str | None:
    """'buat' | 'analisa' | 'riwayat' | 'buka' | 'cari' | 'dimana' | None."""
    teks = str(pertanyaan or "").strip()
    if not teks or len(teks.split()) > 18:
        return None
    if _RAHASIA.search(teks) and not re.search(r"\b(cara|bagaimana|gimana|ganti|reset|lupa)\b", teks, re.I):
        return "rahasia"
    if _MASSAL.search(teks) and not re.search(r"\b(cara|bagaimana|gimana|filter|kolom|duplikat|kosong|spasi)\b", teks, re.I):
        return "massal"
    for nama, pola in _OBROLAN.items():
        if pola.search(teks):
            return nama
    if _HITUNG.search(teks) and not re.search(r"\b(di|dalam) (dashboard|dasbor)\b", teks, re.I):
        return "hitung"
    if _PENGUBAH.search(teks) and re.search(r"\b(ini|dashboard|chart|dataset)\b", teks, re.I):
        return "pemilik"
    tanya_cara = re.search(r"\b(cara|caranya|bagaimana cara|kenapa|mengapa)\b", teks, re.I)
    if usaha.AKTIF.search(teks) and not tanya_cara:
        return "aktif"
    if usaha.CETAK.search(teks) and not tanya_cara:
        return "cetak"
    if usaha.SARAN.search(teks):
        return "saran"
    if (usaha.ANGKA.search(teks) and not re.search(r"\b(per|tiap|grafik|chart|dashboard|bandingkan)\b", teks, re.I)
            and not tanya_cara and not _BUAT.search(teks)):
        return "angka"
    if _DIMANA.search(teks):
        return "dimana"
    if _RIWAYAT.search(teks) and not _UBAH.search(teks) and not re.search(r"\b(cara|bagaimana|gimana)\b", teks, re.I):
        return "riwayat"
    if _BUKA.search(teks):
        return "buka"
    if _CARI.search(teks):
        return "cari"
    if _MODEL.search(teks):
        return None
    if _BUAT.search(teks):
        return "buat"
    if _ANALISA.search(teks) and _RUJUK.search(teks):
        return "analisa"
    return None


# --- Membaca layar -------------------------------------------------------------------------------
def _form_data(q: dict) -> dict:
    """form_data Explore: dari alamat, atau dari kunci tembolok (chart yang SEDANG diubah, belum disimpan)."""
    if q.get("form_data"):
        try:
            return json.loads(q["form_data"][0])
        except ValueError:
            return {}
    kunci = (q.get("form_data_key") or [None])[0]
    if not kunci:
        return {}
    try:
        from superset.commands.explore.form_data.get import GetFormDataCommand
        from superset.commands.explore.form_data.parameters import CommandParameters
        return json.loads(GetFormDataCommand(CommandParameters(key=kunci)).run() or "{}")
    except Exception:  # noqa: BLE001 - kunci kedaluwarsa / bukan milik pengguna
        log.info("ALDx AI: form_data_key tidak terbaca", exc_info=True)
        return {}


def _data_form(fd: dict, dataset_id: int) -> dict:
    t = alat._dataset(dataset_id)
    ada = {c.column_name for c in t.columns}
    metrics = [m for m in wawasan._metrik(fd) if m]
    kelompok = [k for k in wawasan._kelompok(fd) if k in ada]
    if not metrics and not kelompok:
        raise LookupError("Chart belum punya ukuran atau kolom.")
    orderby = [[metrics[0], False]] if metrics else []
    return {**alat.jalankan_objek(t, metrics, kelompok, wawasan._filter_sederhana(fd), orderby, 500),
            "dimensi": kelompok, "jenis": fd.get("viz_type"), "nama_metrik": [wawasan._label(m) for m in metrics]}


def _tabel(judul: str, t, h: dict, dimensi: list[str]) -> dict:
    return {"judul": judul, "kolom": h["kolom"], "baris": h["baris"], "dimensi": dimensi,
            "rumus": {m.metric_name: m.expression for m in t.metrics}}


def baca(konteks: dict | None) -> dict | None:
    """{jenis, judul, uraian, dataset_id, tabel: [...], galat?} atau None bila layar tidak berisi data."""
    k = konteks or {}
    lembar = k.get("lembar")
    if isinstance(lembar, dict) and lembar.get("dataset_id"):          # Studio Visual: rak yang sedang disusun
        from sps_studio import lembar as L
        t, lb = L.dari_dict(lembar)
        judul = lb.judul or "Lembar kerja belum disimpan"
        hasil = {"jenis": "lembar", "judul": judul, "dataset_id": t.id, "tabel": [],
                 "uraian": (f"SEDANG DIKERJAKAN di Studio Visual: \"{judul}\", jenis {lb.tanda}, dataset [{t.id}] {t.table_name}; "
                            f"dimensi {', '.join(p.label for p in lb.dimensi) or '-'}; "
                            f"ukuran {', '.join(p.label for p in lb.ukuran_semua) or '-'}.")}
        if not lb.dimensi and not lb.ukuran_semua:
            return {**hasil, "galat": "Rak Kolom dan Baris masih kosong."}
        h = L.jalankan(t, lb)
        hasil["tabel"] = [_tabel(judul, t, h, h["dimensi"])]
        return hasil

    u = urlparse(str(k.get("alamat") or ""))
    jalur, q = u.path, parse_qs(u.query)
    m = re.match(r"^/superset/dashboard/([^/]+)/?$", jalur)
    if m:
        from superset import db
        from superset.models.slice import Slice
        d = wawasan.info_dashboard(unquote(m.group(1)))
        tabel = []
        for c in d["chart"][:MAKS_CHART]:
            try:
                s = db.session.query(Slice).get(c["id"])
                t = alat._dataset(s.datasource_id)
                h = wawasan.data_chart(c["id"], 500)
                tabel.append(_tabel(c["nama"], t, h, wawasan._kelompok(wawasan._params(s))))
            except Exception as exc:  # noqa: BLE001
                log.info("ALDx AI: chart %s tidak terbaca: %s", c["id"], exc)
        return {"jenis": "dashboard", "judul": d["judul"], "dataset_id": None, "tabel": tabel,
                "uraian": f"Dashboard \"{d['judul']}\" berisi {len(d['chart'])} chart."}

    if jalur.startswith(("/explore", "/studio")):
        fd = _form_data(q)
        slice_id = (q.get("slice_id") or q.get("chart") or [None])[0] or fd.get("slice_id")
        ds = str(fd.get("datasource") or (q.get("datasource_id") or q.get("dataset_id") or [""])[0]).split("__")[0]
        if fd.get("viz_type") and ds.isdigit():
            t = alat._dataset(int(ds))
            judul = "Chart yang sedang diubah"
            hasil = {"jenis": "chart", "judul": judul, "dataset_id": t.id, "tabel": [],
                     "uraian": f"SEDANG DIKERJAKAN di Explore: chart {fd['viz_type']} dari dataset [{t.id}] {t.table_name}."}
            try:
                h = _data_form(fd, t.id)
            except LookupError as exc:
                return {**hasil, "galat": str(exc)}
            hasil["uraian"] += f" Metrik {', '.join(h['nama_metrik']) or '-'}; dikelompokkan {', '.join(h['dimensi']) or '-'}."
            hasil["tabel"] = [_tabel(judul, t, h, h["dimensi"])]
            return hasil
        if str(slice_id or "").isdigit():
            from superset import db
            from superset.models.slice import Slice
            c = wawasan.info_chart(int(slice_id))
            t = alat._dataset(c["dataset_id"])
            h = wawasan.data_chart(int(slice_id), 500)
            s = db.session.query(Slice).get(int(slice_id))
            return {"jenis": "chart", "judul": c["nama"], "dataset_id": t.id,
                    "uraian": f"Chart \"{c['nama']}\" ({c['jenis']}) dari dataset [{t.id}] {t.table_name}.",
                    "tabel": [_tabel(c["nama"], t, h, wawasan._kelompok(wawasan._params(s)))]}

    ds = (q.get("datasource_id") or q.get("dataset_id") or q.get("dataset") or [""])[0].split("__")[0]
    m = re.match(r"^/tablemodelview/(?:edit|show)/(\d+)", jalur)
    ds = m.group(1) if m else ds
    if ds.isdigit():
        t = alat._dataset(int(ds))
        return {"jenis": "dataset", "judul": t.table_name, "dataset_id": t.id, "tabel": [],
                "uraian": f"Dataset [{t.id}] {t.table_name}."}
    return None


# --- Statistik ringkas ----------------------------------------------------------------------------
def _angka_kah(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _label(v) -> str:
    if _angka_kah(v) and v > 1e11:                                    # tanggal sebagai epoch milidetik
        return datetime.fromtimestamp(v / 1000, timezone.utc).date().isoformat()
    return "(kosong)" if v is None else str(v)[:40]


def _bisa_dijumlah(nama: str, rumus: dict) -> bool:
    r = str(rumus.get(nama) or nama).strip().upper()
    return bool(re.match(r"^(SUM|COUNT)\s*\(", r)) and "DISTINCT" not in r and "/" not in r


def _nama(kolom: str) -> str:
    """"SUM(total)" -> "total", "nm_cabang" -> "cabang": nama yang enak dibaca."""
    m = re.match(r"^\s*(?:SUM|AVG|MIN|MAX|COUNT)\s*\(\s*(.+?)\s*\)\s*$", str(kolom), re.I)
    s = re.sub(r"^(nm|nama|kd)_", "", (m.group(1) if m else str(kolom))).replace("_", " ")
    return "jumlah baris" if s == "*" else s


def poin(tabel: dict) -> list[str]:
    """2-4 temuan dari satu tabel hasil: total, tertinggi/terendah, porsi, arah deret waktu."""
    baris, kolom = tabel["baris"], tabel["kolom"]
    if not baris:
        return ["Datanya kosong (atau nggak ada baris yang boleh kamu lihat)."]
    dim = [c for c in kolom if c in tabel["dimensi"]]
    ukuran = [c for c in kolom if c not in dim and any(_angka_kah(b.get(c)) for b in baris)]
    koordinat = [c for c in ukuran if re.fullmatch(r"(?i)(lat|lon|lng|long|latitude|longitude)", c)]
    ukuran = [c for c in ukuran if c not in koordinat]
    if not ukuran:
        return [f"Peta berisi {len(baris)} titik lokasi." if koordinat else f"{len(baris)} baris, tanpa ukuran angka."]
    u = ukuran[0]
    data = [(" / ".join(_label(b.get(d)) for d in dim), b.get(u)) for b in baris if _angka_kah(b.get(u))]
    if not data:
        return [f"{len(baris)} baris, kolom {u} kosong."]
    jumlah = _bisa_dijumlah(u, tabel.get("rumus") or {})
    total = sum(v for _, v in data)
    f = wawasan._angka
    if not dim:
        return [f"**{_nama(u)}**: {f(data[0][1])}"]
    hasil = []
    waktu = len(dim) == 1 and all(re.match(r"^\d{4}(-\d{2}){0,2}", n) for n, _ in data)
    satuan = "periode" if waktu else _nama(dim[0])
    awalan = "" if _nama(u).lower().startswith("total") else "Total "
    hasil.append(f"{awalan}**{_nama(u)}** {f(total)} dari {len(data)} {satuan}." if jumlah
                 else f"**{_nama(u)}** rata-rata {f(total / len(data))} dari {len(data)} {satuan}.")
    atas, bawah = max(data, key=lambda x: x[1]), min(data, key=lambda x: x[1])
    porsi = f" ({atas[1] / total:.0%} dari total)" if jumlah and total > 0 and bawah[1] >= 0 else ""
    hasil.append(f"Paling tinggi **{atas[0]}**: {f(atas[1])}{porsi}.")
    if len(data) > 1:
        hasil.append(f"Paling rendah **{bawah[0]}**: {f(bawah[1])}.")
    if waktu and len(data) > 2:
        urut = sorted(data)
        awal, akhir = urut[0], urut[-1]
        if awal[1]:
            ubah = (akhir[1] - awal[1]) / abs(awal[1])
            hasil.append(f"Dari {awal[0]} ke {akhir[0]} {'naik' if ubah > 0 else 'turun'} **{abs(ubah):.0%}** "
                         "(periode terakhir bisa belum penuh).")
    elif jumlah and len(data) > 4 and total > 0 and bawah[1] >= 0:
        tiga = sum(sorted((v for _, v in data), reverse=True)[:3])
        hasil.append(f"3 teratas menyumbang {tiga / total:.0%}.")
    return hasil


def teks_model(konteks: dict | None, dengan_data: bool) -> str:
    """Blok untuk instruksi sistem model: yang sedang dikerjakan (belum disimpan) + angkanya bila boleh."""
    try:
        h = baca(konteks)
    except Exception:  # noqa: BLE001
        log.info("ALDx AI: layar tidak terbaca", exc_info=True)
        return ""
    if not h or not h["uraian"].startswith("SEDANG DIKERJAKAN"):
        return ""
    teks = h["uraian"]
    if dengan_data and h["tabel"]:
        teks += f"\nAngka yang tampil: {wawasan.ringkas_data(h['tabel'][0], 15)}"
    return teks


# --- Halaman lain: tabel & isi yang tampil ----------------------------------------------------------
def _ke_angka(v: str):
    """"1.234,5" / "1,234.5" / "87%" -> angka; selain itu None."""
    s = str(v).strip().rstrip("%").replace(" ", "")
    if re.fullmatch(r"-?\d{1,3}(\.\d{3})+(,\d+)?|-?\d+,\d+", s):
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", s):
        s = s.replace(",", "")
    elif not re.fullmatch(r"-?\d+(\.\d+)?", s):
        return None
    return float(s)


def tabel_layar(x: dict) -> dict | None:
    """Tabel teks dari browser -> bentuk yang dipahami poin(): kolom angka dikonversi, sisanya dimensi."""
    kolom = [c or f"kolom {i + 1}" for i, c in enumerate(x["kolom"])]
    baris = [dict(zip(kolom, b)) for b in x["baris"] if any(b)]
    if not baris or not kolom:
        return None
    angka = []
    for c in kolom:
        isi = [b.get(c) for b in baris if b.get(c) not in (None, "", "-", "–")]
        if isi and not re.search(r"\b(id|no|nomor|kode|tahun)\b", c, re.I) and all(_ke_angka(v) is not None for v in isi):
            angka.append(c)
    for b in baris:
        for c in angka:
            b[c] = _ke_angka(b.get(c))
    dim = [c for c in kolom if c not in angka]
    return {"judul": x.get("judul") or "Tabel di halaman", "kolom": kolom, "baris": baris, "dimensi": dim[:2], "rumus": {}}


def _analisa_halaman(konteks: dict | None, ev) -> str | None:
    k = konteks or {}
    nama = str((k.get("objek") or {}).get("jenis") or k.get("judul") or "")
    if not nama:
        return None
    tabel = [t for t in (tabel_layar(x) for x in k.get("tabel") or []) if t]
    ev({"tipe": "langkah", "teks": "Membaca halaman yang dibuka"})
    if tabel:
        baris = [f"Aku baca tabel di halaman **{nama}**, hasilnya:"]
        for t in tabel:
            if any(c not in t["dimensi"] and any(_angka_kah(b.get(c)) for b in t["baris"]) for c in t["kolom"]):
                baris.append(f"- **{t['judul']}** ({len(t['baris'])} baris): " + " ".join(poin(t)[:3]))
                continue
            isi = []                                             # tanpa angka: sebaran nilai tiap kolom
            for c in t["kolom"]:
                nilai = [b[c] for b in t["baris"] if b.get(c)]
                sering = max(set(nilai), key=nilai.count) if nilai else ""
                if sering and 1 < nilai.count(sering) and len(set(nilai)) <= len(nilai) * 0.6:
                    isi.append(f"{c} terbanyak **{sering}** ({nilai.count(sering)})")
            utama = next((c for c in t["kolom"] if not c.startswith("kolom ") and any(b.get(c) for b in t["baris"])), None)
            contoh = [str(b[utama])[:40] for b in t["baris"] if b.get(utama)][:5] if utama else []
            baris.append(f"- **{t['judul']}**: {len(t['baris'])} baris." + (f" Di antaranya: {', '.join(contoh)}." if contoh else "")
                         + (" " + "; ".join(isi[:3]) + "." if isi else ""))
        return "\n".join(baris)
    tampak = [s.strip() for s in str(k.get("teks") or "").split("  ") if s.strip()]
    if not tampak:
        return None
    from sps_ai import rute
    b = rute.bantuan(rute.dari_alamat(str(k.get("alamat") or "")))
    teks = f"Kamu lagi di halaman **{nama}**. {b.get('ringkas', '')}".strip()
    return teks + "\nYang kelihatan sekarang: " + " ".join(str(k.get("teks")).split())[:350]


# --- Dataset yang dimaksud -------------------------------------------------------------------------
def _dataset_disebut(teks: str, daftar: list[dict]) -> dict | None:
    rata = " " + re.sub(r"[^a-z0-9]+", " ", teks.lower()) + " "
    nama = lambda d: re.sub(r"[^a-z0-9]+", " ", d["nama"].split("__", 1)[-1].lower()).strip()
    penuh = [d for d in daftar if f" {nama(d)} " in rata]
    if penuh:
        return max(penuh, key=lambda d: len(nama(d)))
    m = re.search(r"\b(?:dataset|data|tentang)\s+([a-z0-9_]{3,})", teks.lower())
    if m and m.group(1) not in ("ini", "itu", "yang"):
        cocok = [d for d in daftar if m.group(1) in d["nama"].lower()]
        if len(cocok) == 1:
            return cocok[0]
    return None


def _dataset_layar(konteks: dict | None) -> int | None:
    try:
        h = baca({**(konteks or {}), "lembar": (konteks or {}).get("lembar")})
    except Exception:  # noqa: BLE001
        return None
    if h and h.get("dataset_id"):
        return h["dataset_id"]
    return None


def _pilih_dataset(daftar: list[dict], awalan: str, ev) -> str:
    ev({"tipe": "pilihan", "pilihan": [f"{awalan} {d['nama']}" for d in daftar[:6]]})
    return "Mau pakai dataset yang mana? Pilih di bawah, atau sebut aja namanya."


# --- Seluruh aplikasi: riwayat kerja, buka menu/objek, cari -----------------------------------------
def _menu() -> list[tuple[str, str]]:
    """(label, alamat) dari NAV cangkang (satu sumber dengan menu di layar)."""
    js = (Path(__file__).resolve().parent.parent / "sps_app" / "static" / "app.js").read_text(encoding="utf-8")
    nav = js.split("const NAV = [", 1)[1].split("const TUJUAN", 1)[0]
    return [(label, "/app/" if alamat == "beranda" else alamat)
            for label, alamat in re.findall(r'label: "([^"]+)", ikon: "\w+", alamat: "([^"]+)"', nav)]


def _jenis_objek():
    from superset import security_manager as sm
    from superset.connectors.sqla.models import SqlaTable
    from superset.models.dashboard import Dashboard
    from superset.models.slice import Slice
    return (("Dashboard", Dashboard, "dashboard_title", lambda o: f"/superset/dashboard/{o.id}/", sm.can_access_dashboard),
            ("Chart", Slice, "slice_name", lambda o: f"/explore/?slice_id={o.id}", wawasan._boleh_chart),
            ("Dataset", SqlaTable, "table_name", lambda o: f"/explore/?datasource_type=table&datasource_id={o.id}",
             sm.can_access_datasource))


def _riwayat(teks: str) -> list[dict]:
    """Objek yang dibuat/diubah pengguna ini, terbaru dulu. [{jenis, id, judul, url, waktu}]"""
    from flask import g
    from sqlalchemy import or_
    from superset import db
    diminta = [j for j, pola in (("Dashboard", "dashboard|dasbor"), ("Chart", "chart|grafik"), ("Dataset", "dataset"))
               if re.search(pola, teks, re.I)]
    uid, hasil = g.user.id, []
    for jenis, model, kolom, url, boleh in _jenis_objek():
        if diminta and jenis not in diminta:
            continue
        q = db.session.query(model).filter(or_(model.changed_by_fk == uid, model.created_by_fk == uid))
        for o in q.order_by(model.changed_on.desc()).limit(8):
            if boleh(o):
                hasil.append({"jenis": jenis, "id": o.id, "judul": getattr(o, kolom) or f"{jenis} {o.id}", "url": url(o),
                              "waktu": _lokal(o.changed_on)})
    hasil.sort(key=lambda x: x["waktu"] or datetime.min, reverse=True)
    return hasil


def _jawab_riwayat(teks: str, ev) -> tuple[str, list[str]]:
    daftar = _riwayat(teks)
    ev({"tipe": "langkah", "teks": "Memeriksa kerjaan kamu"})
    if not daftar:
        return "Belum nemu dashboard, chart, atau dataset yang pernah kamu bikin atau ubah.", []
    hari = datetime.now(ZONA).date()
    catatan = ""
    batas = {"kemar": (1, 1), "hari ini": (0, 0), "tadi": (0, 0), "barusan": (0, 0), "minggu ini": (6, 0), "minggu lalu": (13, 7)}
    for kata, (jauh, dekat) in batas.items():
        if kata in teks.lower() or (kata == "kemar" and "kemaein" in teks.lower()):
            pas = [x for x in daftar if x["waktu"] and dekat <= (hari - x["waktu"].date()).days <= jauh]
            if pas:
                daftar = pas
            else:
                catatan = "Di waktu itu nggak ada yang diubah, jadi ini yang paling terakhir ya.\n"
            break
    daftar = daftar[:5]
    if _ANALISA.search(teks):                       # "analisa dashboard yang kemarin saya kerjakan"
        x = next((d for d in daftar if d["jenis"] != "Dataset"), daftar[0])
        ev({"tipe": "tautan", "judul": f"{x['jenis']}: {x['judul']}", "url": x["url"]})
        if x["jenis"] == "Dataset":
            return catatan + _analisa_dataset(x["id"], ev), []
        jawaban = cepat("analisa ini", {"alamat": x["url"], "objek": {"jenis": x["jenis"]}}, ev, False)
        return (catatan + jawaban[0], jawaban[1]) if jawaban else (catatan + f"**{x['judul']}** belum bisa aku baca.", [])
    baris = [catatan + "Ini kerjaan terakhir kamu:"]
    for x in daftar:
        baris.append(f"- {x['jenis']} **{x['judul']}** ({x['waktu']:%d-%m %H:%M})")
        ev({"tipe": "tautan", "judul": f"{x['jenis']}: {x['judul']}", "url": x["url"]})
    if _BUKA.search(teks):
        ev({"tipe": "buka", "judul": daftar[0]["judul"], "url": daftar[0]["url"]})
    return "\n".join(baris), []


def _cari_objek(kata: str, hanya: str = "") -> list[dict]:
    from superset import db
    hasil = []
    for jenis, model, kolom, url, boleh in _jenis_objek():
        if hanya and jenis != hanya:
            continue
        q = db.session.query(model)
        for k in kata.split():
            q = q.filter(getattr(model, kolom).ilike(f"%{k}%"))
        hasil += [{"jenis": jenis, "judul": getattr(o, kolom), "url": url(o)} for o in q.limit(20) if boleh(o)][:5]
    return hasil


def _sisa_kata(teks: str) -> tuple[str, str]:
    """"bukain dashboard penjualan dong" -> ("Dashboard", "penjualan")."""
    s = _BUKA.sub(" ", _CARI.sub(" ", teks.lower()))
    jenis = ("Dashboard" if re.search(r"\b(dashboard|dasbor)\b", s) else "Chart" if re.search(r"\b(chart|grafik)\b", s)
             else "Dataset" if re.search(r"\bdataset\b", s) else "")
    s = re.sub(r"\b(dashboard|dasbor|chart|grafik|dataset|menu|halaman|yang|tentang|soal|dong|ya|tolong|saya|aku|ke|di|data|nya)\b", " ", s)
    return jenis, " ".join(re.sub(r"[^a-z0-9_ ]+", " ", s).split())


def _jawab_buka(teks: str, ev) -> tuple[str, list[str]] | None:
    rendah = teks.lower()
    jenis, kata = _sisa_kata(teks)
    pergi = not re.search(r"\bdi ?mana\b", rendah)                    # "di mana menu X": cukup tautan
    calon = [(len(k), label, url) for k, (label, url) in ALIAS.items() if k in rendah]
    for l, url in _menu():
        pendek = re.sub(r"\s*\(.*?\)|…", "", l.lower()).strip()           # "Hak akses data (RLS)" -> "hak akses data"
        if pendek in rendah or (kata and (kata == pendek.split()[0] or (len(kata) > 4 and pendek.startswith(kata)))):
            calon.append((len(l), l, url))
    objek = _cari_objek(kata, jenis) if jenis and kata else []
    if not objek and calon:
        _, label, url = max(calon)
        ev({"tipe": "buka" if pergi else "tautan", "judul": label, "url": url})
        return (f"Oke, aku bukain **{label}**." if pergi else f"Menu **{label}** bisa dibuka dari tautan di bawah."), []
    if not objek and kata:
        objek = _cari_objek(kata, jenis)
    if not objek:
        return None
    if len(objek) == 1 and pergi:
        ev({"tipe": "buka", "judul": objek[0]["judul"], "url": objek[0]["url"]})
        return f"Oke, aku bukain {objek[0]['jenis'].lower()} **{objek[0]['judul']}**.", []
    for o in objek[:6]:
        ev({"tipe": "tautan", "judul": f"{o['jenis']}: {o['judul']}", "url": o["url"]})
    return "Ada beberapa yang mirip nih, pilih yang mana?", []


def _jawab_cari(teks: str, ev) -> tuple[str, list[str]] | None:
    jenis, kata = _sisa_kata(teks)
    if not kata and not jenis:
        return None
    objek = _cari_objek(kata, jenis)
    for o in objek[:8]:
        ev({"tipe": "tautan", "judul": f"{o['jenis']}: {o['judul']}", "url": o["url"]})
    if not objek:
        return f"Udah aku cari, nggak ada yang cocok sama **{kata}** di dashboard, chart, atau dataset.", []
    return f"Nih, ada {min(len(objek), 8)} yang cocok sama **{kata or jenis.lower()}**:", []


def _jawab_dimana(konteks: dict | None) -> tuple[str, list[str]] | None:
    from sps_ai import rute
    k = konteks or {}
    b = rute.bantuan(rute.dari_alamat(str(k.get("alamat") or "")))
    nama = str((k.get("objek") or {}).get("jenis") or b.get("judul") or "")
    if not nama:
        return None
    baris = [f"Kamu lagi di halaman **{nama}**. {b.get('ringkas', '')}"]
    baris += [f"- {l}" for l in (b.get("langkah") or [])[:4]]
    return "\n".join(baris), []


# --- Obrolan & pertanyaan tentang isi aplikasi ----------------------------------------------------
def _jawab_obrolan(maksud: str, konteks: dict | None) -> tuple[str, list[str]]:
    di = str(((konteks or {}).get("objek") or {}).get("jenis") or "")
    di = f" Kamu lagi di **{di}**." if di else ""
    saran = ["Analisa halaman ini", "Dashboard apa yang terakhir saya kerjakan?"]
    teks = {
        "sapa": f"Halo! Aku ald.{di} Mau aku bantu baca yang di layar, cariin dashboard, atau bikin yang baru?",
        "siapa": ("Aku ald, temen kerja kamu di aplikasi ini (bukan manusia ya). Yang bisa aku bantu:\n- analisa chart, dashboard, dataset, atau tabel di layar\n"
                  "- bikin dashboard dari dataset, langsung aku bukain halaman editnya\n- cari dan buka dashboard, chart, dataset, atau menu\n"
                  "- ngingetin kerjaan terakhir kamu\n- jelasin cara pakai halaman yang lagi dibuka"),
        "makasih": "Sama-sama! Kalau butuh lagi, tinggal ketik aja.",
        "bingung": f"Santai, kita urai pelan-pelan.{di} Sebenernya kamu lagi mau apa: lihat angka, bikin grafik, atau nyari sesuatu?",
        "rahasia": "Wah, kalau password, API key, atau token nggak bisa aku tampilin ya. Mau ganti password? Lewat menu akun atau minta tolong Admin.",
        "massal": ("Hapus borongan aku nggak berani, takut ada yang kebawa. Sebut satu-satu aja (mis. *hapus chart Penjualan per cabang*), "
                   "nanti aku tunjukin rencananya dulu sebelum disimpan."),
    }[maksud]
    return teks, saran if maksud in ("sapa", "bingung", "siapa") else []


def _jawab_hitung(teks: str, ev) -> tuple[str, list[str]]:
    from superset import db
    m = _HITUNG.search(teks)
    kata = (m.group(1) or m.group(2)).lower()
    jenis = "Dashboard" if kata.startswith("da") and "set" not in kata else "Dataset" if "set" in kata else "Chart"
    _, model, kolom, url, boleh = next(x for x in _jenis_objek() if x[0] == jenis)
    ada = [o for o in db.session.query(model).order_by(model.changed_on.desc()) if boleh(o)]
    for o in ada[:5]:
        ev({"tipe": "tautan", "judul": f"{jenis}: {getattr(o, kolom)}", "url": url(o)})
    return f"Ada **{len(ada)}** {jenis.lower()} yang bisa kamu buka." + (" Lima yang paling baru aku taruh di bawah ya." if ada else ""), []


def _jawab_pemilik(teks: str, konteks: dict | None) -> tuple[str, list[str]] | None:
    from superset import db
    u = urlparse(str((konteks or {}).get("alamat") or ""))
    q = parse_qs(u.query)
    m = re.match(r"^/superset/dashboard/([^/]+)/?$", u.path)
    obj = None
    if m:
        from superset.models.dashboard import Dashboard
        d = wawasan.info_dashboard(unquote(m.group(1)))
        obj = db.session.query(Dashboard).get(d["id"])
    elif (q.get("slice_id") or q.get("chart") or [""])[0].isdigit():
        from superset.models.slice import Slice
        c = wawasan.info_chart(int((q.get("slice_id") or q.get("chart"))[0]))
        obj = db.session.query(Slice).get(c["id"])
    if obj is None:
        return None
    nama = lambda u_: f"{u_.first_name} {u_.last_name}".strip() if u_ else "tidak tercatat"
    return (f"Dibuat oleh **{nama(obj.created_by)}** ({obj.created_on:%d-%m-%Y}); "
            f"terakhir diubah **{nama(obj.changed_by)}** ({_lokal(obj.changed_on):%d-%m-%Y %H:%M}).", [])


def singkat(teks: str, ev) -> tuple[str, list[str]] | None:
    """Pesan pembuka 1-2 kata yang tidak dikenali: cari objeknya, atau tanya maksudnya (bukan menunggu model)."""
    from sps_ai.orkestrator import LANJUTAN
    kata = " ".join(re.sub(r"[^a-z0-9_ ]+", " ", str(teks).lower()).split())
    if not kata or len(kata.split()) > 2 or LANJUTAN.match(teks) or re.search(r"\b(sql|kueri|cara|apa|berapa|kenapa)\b", kata):
        return None
    objek = _cari_objek(kata)
    if objek:
        for o in objek[:6]:
            ev({"tipe": "tautan", "judul": f"{o['jenis']}: {o['judul']}", "url": o["url"]})
        return f"Ini yang nyambung sama **{kata}**. Mau aku bedah salah satunya?", []
    return ("Hehe, aku belum nangkep maksudnya. Ceritain aja lagi mau ngapain, atau pilih di bawah.",
            ["Analisa halaman ini", "Dashboard apa yang terakhir saya kerjakan?", "Kamu bisa apa?"])


def _jawab_cetak(teks: str, konteks: dict | None, ev) -> tuple[str, list[str]]:
    """Buka versi cetak dashboard/chart (yang disebut, atau yang sedang dibuka); dialog cetak dibuka dari panel."""
    k = konteks or {}
    jenis, kata = _sisa_kata(re.sub(r"\b(cetak\w*|print\w*|pdf|versi|halaman|minta|buatkan|bikinin|dari|suatu)\b", " ", teks.lower()))
    kata = " ".join(w for w in kata.split() if w not in ("ini", "itu", "dong", "laporan", "nih"))
    calon = _cari_objek(kata, jenis if jenis != "Dataset" else "") if kata else []
    url = calon[0]["url"] if calon else ""
    judul = calon[0]["judul"] if calon else ""
    if not url:
        alamat = str(k.get("alamat") or "")
        if re.match(r"^/superset/dashboard/|^/explore/\?.*slice_id=", alamat):
            url, judul = alamat.split("#")[0], str((k.get("objek") or {}).get("nama") or "yang dibuka")
    if not url:
        for o in [x for x in _riwayat("dashboard chart") if x["jenis"] != "Dataset"][:5]:
            ev({"tipe": "cetak", "judul": o["judul"], "url": _url_cetak(o["url"]), "langsung": False})
        return "Mau cetak yang mana? Pilih di bawah, atau sebut namanya.", []
    ev({"tipe": "cetak", "judul": judul, "url": _url_cetak(url), "langsung": True})
    return f"Oke, aku siapin versi cetak **{judul}**. Kalau dialog cetak belum muncul, klik tombol di bawah (pilih *Save as PDF* kalau mau file).", []


def _url_cetak(url: str) -> str:
    return url + ("&" if "?" in url else "?") + ("standalone=2" if "/superset/dashboard/" in url else "standalone=1")


# --- Jalur cepat -----------------------------------------------------------------------------------
def _analisa_dataset(dataset_id: int, ev) -> str:
    from sps_ai import auto
    t = alat._dataset(dataset_id)
    ev({"tipe": "langkah", "teks": "Menganalisis dataset otomatis"})
    h = auto.sarankan(t.id, "", None, 4)
    if not h["saran"]:
        return h.get("catatan") or f"Dataset **{t.table_name}** tidak punya kolom yang bisa dianalisis."
    baris = [f"Aku udah intip dataset **{t.table_name}** ({h['jumlah_sampel']} baris sampel). Ini yang menarik:"]
    baris += [f"- **{s['judul']}**: {s['alasan']}" for s in h["saran"]]
    baris += [f"- {w}" for w in h["wawasan"][:3]]
    for s in [s for s in h["saran"] if len(s["pratinjau"]) > 1][:1]:
        ev({"tipe": "tabel", "judul": s["judul"], "kolom": ["kategori", "nilai"], "baris": s["pratinjau"]})
    return "\n".join(baris)


def _semua_disebut(teks: str, daftar: list[dict]) -> list[dict]:
    rata = " " + re.sub(r"[^a-z0-9]+", " ", teks.lower()) + " "
    hasil = []
    for d in sorted(daftar, key=lambda x: -len(x["nama"])):
        nama = re.sub(r"[^a-z0-9]+", " ", d["nama"].split("__", 1)[-1].lower()).strip()
        pendek = re.sub(r"^latihan ", "", nama)
        for n in (nama, pendek):
            if f" {n} " in rata:
                hasil.append(d)
                rata = rata.replace(f" {n} ", " , ", 1)
                break
    return hasil[:3]


def _buat_gabungan(dipilih: list[dict], ev) -> str:
    from sps_ai import auto
    ids, nama, kosong = [], [], []
    for d in dipilih:
        h = auto.sarankan(d["id"], "", None, 6)
        ada = 0
        for s in h["saran"]:
            if ada == 3 or (s["jenis"] == "angka" and ada):
                continue
            try:
                c = auto.buat_satu(d["id"], s)
            except Exception as exc:  # noqa: BLE001
                log.info("ALDx AI: chart %s gagal: %s", s["judul"], exc)
                continue
            if not c.get("disimpan"):
                return "Akun kamu belum punya izin nyimpan chart, jadi dashboardnya belum bisa aku bikin."
            ids.append(c["id"]); ada += 1
            ev({"tipe": "chart", **c})
        (nama if ada else kosong).append(d["nama"])
    if not ids:
        return "Belum ada yang dibuat: dari dataset itu aku nggak nemu chart yang pas."
    ev({"tipe": "langkah", "teks": "Menyusun dashboard"})
    dash = alat.buat_dashboard("Dashboard " + " + ".join(n.split("__")[-1].replace("latihan_", "").replace("_", " ") for n in nama),
                               ids, "Disusun otomatis oleh ald.")
    ev({"tipe": "dashboard", **dash})
    return (f"Beres! **{dash['judul']}** udah jadi (draf), {len(ids)} chart dari {', '.join(nama)}. "
            "Chart tiap tabel berdiri sendiri; kalau mau datanya digabung dalam satu chart, bilang *gabungkan dataset*."
            + (f"\n{', '.join(kosong)} nggak punya angka yang bisa dibikin chart, jadi aku lewati." if kosong else ""))


def _buat_dashboard(dataset_id: int, pertanyaan: str, ev) -> str:
    from sps_ai import auto
    t = alat._dataset(dataset_id)
    ev({"tipe": "langkah", "teks": "Menganalisis dataset otomatis"})
    disebut = [c.column_name for c in t.columns
               if len(c.column_name) > 2 and re.search(rf"\b{re.escape(c.column_name.replace('_', ' '))}\b|\b{re.escape(c.column_name)}\b",
                                                       pertanyaan, re.I)]
    h = auto.sarankan(t.id, next((c for c in disebut), ""), None, 14)
    if disebut:                                                 # kolom yang disebut pengguna didahulukan
        h["saran"].sort(key=lambda s: not set(s["kelompok"]) & set(disebut))
    pilih, jenis = [], {}
    for s in h["saran"]:
        if jenis.get(s["jenis"], 0) < (1 if s["jenis"] == "angka" else 2) and len(pilih) < MAKS_SARAN:
            pilih.append(s)
            jenis[s["jenis"]] = jenis.get(s["jenis"], 0) + 1
    ids = []
    for s in pilih:
        try:
            c = auto.buat_satu(t.id, s)
        except Exception as exc:  # noqa: BLE001 - satu chart gagal tidak membatalkan yang lain
            log.info("ALDx AI: chart %s gagal: %s", s["judul"], exc)
            continue
        if not c.get("disimpan"):
            return "Akun kamu belum punya izin nyimpan chart, jadi dashboardnya belum bisa aku bikin."
        ids.append(c["id"])
        ev({"tipe": "chart", **c})
        ev({"tipe": "langkah", "teks": "Membuat chart"})
    if not ids:
        return f"Belum ada yang dibuat: dari dataset **{t.table_name}** aku nggak nemu chart yang pas."
    ev({"tipe": "langkah", "teks": "Menyusun dashboard"})
    d = alat.buat_dashboard(f"Dashboard {alat._nama_tampil(t)}", ids, "Disusun otomatis oleh ald.")
    ev({"tipe": "dashboard", **d})
    return (f"Beres! Dashboard **{d['judul']}** udah jadi (masih draf), isinya {len(ids)} chart dari dataset **{t.table_name}**. "
            "Tinggal kamu rapikan di halaman edit, terus simpan.")


def cepat(pertanyaan: str, konteks: dict | None, ev, boleh_buat: bool) -> tuple[str, list[str]] | None:
    """(jawaban, saran lanjutan) tanpa model, atau None bila pertanyaan ini bagian model."""
    maksud = niat(pertanyaan)
    if maksud is None or (maksud == "buat" and not boleh_buat):
        return None
    if maksud in ("sapa", "siapa", "makasih", "bingung", "rahasia", "massal"):
        return _jawab_obrolan(maksud, konteks)
    if maksud == "aktif":
        return usaha.jawab_aktif(ev)
    if maksud == "cetak":
        return _jawab_cetak(pertanyaan, konteks, ev)
    if maksud in ("saran", "angka"):
        utama = _dataset_layar(konteks)
        return (usaha.jawab_saran(utama, ev, wawasan._angka) if maksud == "saran"
                else usaha.jawab_angka(pertanyaan, utama, datetime.now(ZONA).date(), ev, wawasan._angka))
    if maksud == "hitung":
        return _jawab_hitung(pertanyaan, ev)
    if maksud == "pemilik":
        return _jawab_pemilik(pertanyaan, konteks)
    if maksud == "dimana":
        return _jawab_dimana(konteks)
    if maksud == "riwayat":
        return _jawab_riwayat(pertanyaan, ev)
    if maksud == "buka":
        return _jawab_buka(pertanyaan, ev)
    if maksud == "cari":
        return _jawab_cari(pertanyaan, ev)
    daftar = alat.daftar_dataset()
    disebut = _dataset_disebut(pertanyaan, daftar)

    if maksud == "buat":
        semua = _semua_disebut(pertanyaan, daftar)
        if len(semua) > 1:
            return _buat_gabungan(semua, ev), ["Ringkas dashboard ini dalam 5 poin"]
        disebut = semua[0] if semua else disebut
        dataset_id = disebut["id"] if disebut else _dataset_layar(konteks)
        if not dataset_id:
            return _pilih_dataset(daftar, "Buat dashboard dari dataset", ev), []
        return _buat_dashboard(dataset_id, pertanyaan, ev), ["Ringkas dashboard ini dalam 5 poin"]

    h = None if disebut and re.search(r"\bdataset\b", pertanyaan, re.I) else baca(konteks)
    if h is None or h["jenis"] == "dataset":
        dataset_id = disebut["id"] if disebut else (h or {}).get("dataset_id")
        if not dataset_id:
            if not re.search(r"\bdataset\b", pertanyaan, re.I):
                jawaban = _analisa_halaman(konteks, ev)
                return (jawaban, ["Jelaskan lebih dalam yang tampil di layar ini"]) if jawaban else None
            return _pilih_dataset(daftar, "Analisa dataset", ev), []
        jawaban = _analisa_dataset(dataset_id, ev)
        nama = next((d["nama"] for d in daftar if d["id"] == dataset_id), str(dataset_id))
        return jawaban, [f"Buat dashboard dari dataset {nama}"]
    if h.get("galat"):
        return f"Aku lihat kamu lagi nyusun **{h['judul']}**, tapi belum bisa dibaca: {h['galat']}", []
    if not h["tabel"]:
        jawaban = _analisa_halaman(konteks, ev)
        return (jawaban, []) if jawaban else None
    ev({"tipe": "langkah", "teks": "Mengambil angka chart"})
    if h["jenis"] == "dashboard":
        baris = [f"Gini ringkasnya dashboard **{h['judul']}** (tanpa filter ya):"]
        for tb in h["tabel"]:
            p = poin(tb)
            baris.append(f"- **{tb['judul']}**: " + " ".join(p[1:3] if len(p) > 2 else p))
    else:
        tb = h["tabel"][0]
        baris = [f"Dari **{h['judul']}** yang lagi kamu buka:"] + [f"- {p}" for p in poin(tb)]
        ev({"tipe": "tabel", "judul": tb["judul"], "kolom": tb["kolom"], "baris": tb["baris"][:10]})
    return "\n".join(baris), ["Jelaskan lebih dalam yang tampil di layar ini"]
