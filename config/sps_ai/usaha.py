"""Pertanyaan "serba bisa" ald tanpa model: angka terbaru, saran jualan, cetak, siapa yang sedang aktif.

Semua angka diambil sebagai pengguna yang login (hak akses & RLS berlaku). Aktivitas pengguna lain hanya untuk Admin.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone

from sps_ai import alat

_PERIODE = r"(hari ini|kemarin|kemaren|minggu ini|bulan ini|tahun ini|terbaru|terkini|update|sekarang)"
_UKURAN = r"(keuntungan|untung|laba|profit|cuan|omzet|omset|pendapatan|penjualan|jualan|transaksi|pemasukan)"
ANGKA = re.compile(rf"\b{_UKURAN}\b.*\b{_PERIODE}\b|\b{_PERIODE}\b.*\b{_UKURAN}\b", re.I)
SARAN = re.compile(r"\b(?:jualan|jual|stok|nyetok|kulakan)\b.{0,20}\bapa\b|\bmending\b.*\b(?:jual|jualan|stok)|"
                   r"\b(?:produk|barang|menu|kategori) (?:apa|mana)\b.*\b(?:dijual|distok|didorong|diganti|laku)\b|\bapa yang (?:paling )?laku\b", re.I)
CETAK = re.compile(r"\b(cetak\w*|print\w*|pdf|versi cetak)\b", re.I)
AKTIF = re.compile(r"\bsiapa\b.*\b(?:aktif|online|lagi (?:pakai|make|akses|login|buka)|sedang (?:pakai|make|akses|login))|"
                   r"\b(?:user|pengguna|orang)\b.*\b(?:aktif|online)\b|\bsiapa aja yang\b.*\b(?:pakai|make|login)", re.I)

_KOLOM = {"untung": r"laba|untung|profit|margin_rp|keuntungan", "jual": r"^total$|penjualan|omzet|omset|pendapatan|revenue|amount|nilai|total",
          "transaksi": r"transaksi|qty|kuantitas|jumlah"}
_BARANG = r"produk|barang|item|menu|sku|merk|merek|brand|subkategori|kategori"


def _angka_kolom(c) -> bool:
    """Tipe angka lintas database, termasuk bentuk ClickHouse "NULLABLE(FLOAT64)"."""
    return bool(re.search(r"(?i)\b(u?int\d*|integer|bigint|smallint|tinyint|float\d*|double|decimal|numeric|real)\b", str(c.type or "")))


def _dataset_usaha(jenis: str, butuh_barang: bool = False, utama: int | None = None):
    """(dataset, kolom tanggal, kolom ukuran, kolom barang) yang paling cocok, atau None."""
    from superset import db, security_manager
    from superset.connectors.sqla.models import SqlaTable
    calon = []
    for t in db.session.query(SqlaTable):
        waktu = (t.main_dttm_col or next((c.column_name for c in t.columns if c.is_dttm), None)
                 or next((c.column_name for c in t.columns if re.search(r"^(periode|tanggal|tgl|date|bulan)", c.column_name, re.I)), None))
        uk = next((c.column_name for c in t.columns if _angka_kolom(c) and re.search(_KOLOM[jenis], c.column_name, re.I)), None)
        nama = [c.column_name for c in t.columns if not _angka_kolom(c) and re.search(_BARANG, c.column_name, re.I)]
        barang = sorted(nama, key=lambda x: re.search(_BARANG, x, re.I) and _BARANG.split("|").index(re.search(_BARANG, x, re.I).group(0).lower()))
        if not waktu or not uk or (butuh_barang and not barang) or not security_manager.can_access_datasource(t):
            continue
        skor = (t.id == utama) * 8 + bool(re.search(r"penjualan|transaksi|sales", t.table_name, re.I)) * 4 - ("harian" in t.table_name) * -1
        calon.append((skor, -t.id, t, waktu, uk, barang[0] if barang else None))
    if not calon:
        return None
    return max(calon)[2:]


def _deret(t, waktu: str, ukuran: str, grain: str, barang: str | None = None) -> list[tuple]:
    """[(tanggal 'YYYY-MM-DD', barang, nilai)] terbaru dulu."""
    dttm = any(c.column_name == waktu and c.is_dttm for c in t.columns)
    sumbu = {"label": "__w", "sqlExpression": waktu, "expressionType": "SQL", "columnType": "BASE_AXIS",
             "timeGrain": grain} if dttm else waktu                        # kolom periode berupa teks: apa adanya
    h = alat.jalankan_objek(t, [alat.metrik_obj(t, f"SUM({ukuran})")], [sumbu] + ([barang] if barang else []), [], [], 10000)
    hasil = []
    for b in h["baris"]:
        w = b.get("__w", b.get(waktu))
        if isinstance(w, (int, float)):
            w = datetime.fromtimestamp(w / 1000, timezone.utc).date().isoformat()
        nilai = b.get(f"SUM({ukuran})")
        if w and nilai is not None:
            w = str(w)[:10]
            w = w + "-01" if re.fullmatch(r"\d{4}-\d{2}", w) else w
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", w):
                hasil.append((w, str(b.get(barang)) if barang else "", float(nilai)))
    return sorted(hasil, reverse=True)


def jawab_angka(teks: str, utama: int | None, hari: date, ev, rupiah) -> tuple[str, list[str]] | None:
    minta = "untung" if re.search(r"keuntungan|untung|laba|profit|cuan", teks, re.I) else \
            "transaksi" if re.search(r"\btransaksi\b", teks, re.I) else "jual"
    d = _dataset_usaha(minta, utama=utama)
    catatan = ""
    if d is None and minta == "untung":
        d = _dataset_usaha("jual", utama=utama)
        catatan = "Data laba belum ada di sini, jadi yang aku kasih **omzet** (penjualan kotor), bukan untung bersih.\n"
    if d is None:
        return None
    t, waktu, uk, _ = d
    ev({"tipe": "langkah", "teks": "Mengambil data"})
    baris = _deret(t, waktu, uk, "P1D")
    per_hari: dict[str, float] = {}
    for w, _b, v in baris:
        per_hari[w] = per_hari.get(w, 0) + v
    if not per_hari:
        return f"Dataset **{t.table_name}** kosong (atau nggak ada baris yang boleh kamu lihat).", []
    terakhir = date.fromisoformat(max(per_hari))
    rendah = teks.lower()
    if "tahun ini" in rendah:
        awal, akhir, label = hari.replace(month=1, day=1), hari, "tahun ini"
    elif "bulan ini" in rendah:
        awal, akhir, label = hari.replace(day=1), hari, "bulan ini"
    elif "minggu ini" in rendah:
        awal, akhir, label = hari - timedelta(days=hari.weekday()), hari, "minggu ini"
    elif "kemar" in rendah:
        awal = akhir = hari - timedelta(days=1); label = "kemarin"
    else:
        awal = akhir = hari; label = "hari ini"
    jumlah = lambda a, z: sum(v for w, v in per_hari.items() if a.isoformat() <= w <= z.isoformat())
    nama = uk.replace("_", " ")
    if any(awal.isoformat() <= w <= akhir.isoformat() for w in per_hari):
        jawab = f"**{nama.capitalize()}** {label}: **{rupiah(jumlah(awal, akhir))}** (dataset {t.table_name})."
    else:
        bulan = terakhir.replace(day=1)
        lalu_akhir = bulan - timedelta(days=1)
        lalu = jumlah(lalu_akhir.replace(day=1), lalu_akhir)
        jawab = (f"Data {label} belum masuk. Data paling baru tanggal **{terakhir:%d-%m-%Y}**: {nama} **{rupiah(per_hari[terakhir.isoformat()])}**.\n"
                 f"- Sepanjang bulan {bulan:%m-%Y}: {rupiah(jumlah(bulan, terakhir))}\n- Bulan sebelumnya: {rupiah(lalu)}")
    ev({"tipe": "tabel", "judul": f"{nama} 7 data terakhir", "kolom": ["tanggal", nama],
        "baris": [{"tanggal": w, nama: per_hari[w]} for w in sorted(per_hari, reverse=True)[:7]]})
    return catatan + jawab, ["Besok mending jualan apa?"]


def jawab_saran(utama: int | None, ev, rupiah) -> tuple[str, list[str]] | None:
    d = _dataset_usaha("jual", butuh_barang=True, utama=utama)
    if d is None:
        return "Aku belum nemu data penjualan yang punya kolom produk/kategori, jadi belum bisa kasih saran dari data.", []
    t, waktu, uk, barang = d
    ev({"tipe": "langkah", "teks": "Membandingkan penjualan per barang"})
    baris = [(w[:7], b, v) for w, b, v in _deret(t, waktu, uk, "P1M", barang)]
    bulan = sorted({w for w, _b, _v in baris}, reverse=True)
    if not bulan:
        return f"Dataset **{t.table_name}** kosong.", []
    n = 3 if len(bulan) >= 6 else max(1, len(bulan) // 2)
    baru, lama = set(bulan[:n]), set(bulan[n:2 * n])
    kini: dict[str, float] = {}
    dulu: dict[str, float] = {}
    for w, b, v in baris:
        if w in baru:
            kini[b] = kini.get(b, 0) + v
        elif w in lama:
            dulu[b] = dulu.get(b, 0) + v
    urut = sorted(kini.items(), key=lambda x: -x[1])
    ubah = sorted(((b, (v - dulu[b]) / dulu[b]) for b, v in kini.items() if dulu.get(b)), key=lambda x: -x[1])
    total = sum(kini.values()) or 1
    hasil = [f"Dari data **{t.table_name}** ({n} bulan terakhir dibanding {n} bulan sebelumnya, per {barang.replace('_', ' ')}):",
             f"- Paling laku: **{urut[0][0]}** ({rupiah(urut[0][1])}, {urut[0][1] / total:.0%})."]
    if ubah and ubah[0][1] <= 0:                                   # semuanya turun: jangan disebut "naik"
        hasil.append(f"- Semuanya lagi turun. Paling bertahan **{ubah[0][0]}** ({ubah[0][1]:+.0%}), "
                     f"paling lesu **{ubah[-1][0]}** ({ubah[-1][1]:+.0%}).")
        hasil.append(f"Saranku: amankan stok **{urut[0][0]}** dulu, dan jangan tambah banyak **{ubah[-1][0]}**.")
    elif ubah:
        hasil.append(f"- Paling naik: **{ubah[0][0]}** ({ubah[0][1]:+.0%}).")
        hasil.append(f"- Paling lesu: **{ubah[-1][0]}** ({ubah[-1][1]:+.0%}).")
        hasil.append(f"Saranku: jaga stok **{urut[0][0]}**" + (f", coba dorong **{ubah[0][0]}**" if ubah[0][0] != urut[0][0] else "")
                     + (f", dan kurangi dulu **{ubah[-1][0]}**." if ubah[-1][1] < 0 else "."))
    hasil.append("Ini murni dari riwayat penjualan ya; aku nggak tahu stok, margin, atau kondisi besok.")
    ev({"tipe": "tabel", "judul": f"Penjualan per {barang}", "kolom": [barang, f"{n} bulan terakhir"],
        "baris": [{barang: b, f"{n} bulan terakhir": v} for b, v in urut[:10]]})
    return "\n".join(hasil), []


def jawab_aktif(ev) -> tuple[str, list[str]]:
    from superset import db, security_manager
    from superset.models.core import Log
    from superset.models.dashboard import Dashboard
    from superset.models.slice import Slice
    if not security_manager.is_admin():
        return "Info siapa yang lagi aktif cuma buat Admin ya. Kalau perlu, minta tolong Admin kamu.", []
    ev({"tipe": "langkah", "teks": "Membaca catatan aktivitas"})
    batas = datetime.utcnow() - timedelta(minutes=30)
    orang: dict[int, dict] = {}
    for u, d, s, w in db.session.query(Log.user_id, Log.dashboard_id, Log.slice_id, Log.dttm).filter(
            Log.dttm >= batas, Log.user_id.isnot(None)).order_by(Log.dttm.desc()).limit(3000):
        x = orang.setdefault(u, {"waktu": w, "d": [], "s": []})
        for kunci, v in (("d", d), ("s", s)):
            if v and v not in x[kunci]:
                x[kunci].append(v)
    if not orang:
        return "Dalam 30 menit terakhir nggak ada aktivitas yang tercatat.", []
    hasil = [f"Ada **{len(orang)}** orang yang aktif dalam 30 menit terakhir:"]
    for uid, x in list(orang.items())[:15]:
        u = db.session.query(security_manager.user_model).get(uid)
        if u is None:
            continue
        data = [o.dashboard_title for o in db.session.query(Dashboard).filter(Dashboard.id.in_(x["d"][:4] or [0]))]
        data += [o.slice_name for o in db.session.query(Slice).filter(Slice.id.in_(x["s"][:4] or [0]))]
        menit = int((datetime.utcnow() - x["waktu"]).total_seconds() // 60)
        hasil.append(f"- **{u.first_name} {u.last_name}** ({menit} menit lalu)" + (f": {', '.join(data[:4])}" if data else ""))
    return "\n".join(hasil), []
