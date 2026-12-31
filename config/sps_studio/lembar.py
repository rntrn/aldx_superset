"""Lembar kerja: rak Kolom/Baris/Filter + kartu Marks -> query & chart Superset.

Spesifikasi lembar kerja (JSON dari browser, juga disimpan di params chart "sps_studio"):

    {"dataset_id": 13, "judul": "Penjualan per Cabang", "tanda": "batang",
     "kolom": [pil], "baris": [pil], "warna": pil|null, "ukuran": pil|null,
     "label": true, "filter": [{"field": "tahun", "op": "IN", "nilai": [2025]}],
     "urut": "turun"|"naik"|"", "batas": 1000,
     "analitik": {"ramalan": 6, "tren": true, "anomali": true}}   panel Analitik (prediksi.py)

    pil = {"field": "total", "peran": "ukuran", "agg": "SUM"}      kolom angka teragregasi
          {"field": "penerimaan", "peran": "ukuran", "metrik": true} metrik tersimpan dataset
          {"field": "__baris__", "peran": "ukuran"}                  Jumlah baris (COUNT(*))
          {"field": "kd_cabang", "peran": "dimensi"}

Semua query lewat ChartDataCommand sebagai user yang login -> hak akses data (RLS) berlaku.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from sps_ai import alat

AGREGAT = ("SUM", "AVG", "COUNT", "COUNT_DISTINCT", "MIN", "MAX")
BARIS = "__baris__"
LABEL_BARIS = "Jumlah baris"
SKEMA_WARNA = "aldxWarna"         # didaftarkan di superset_config (EXTRA_CATEGORICAL_COLOR_SCHEMES)
# Palet kategori "Tinta & Sakura": pink sebagai warna pertama, lalu batu permata gelap yang elegan.
# Lolos validator dataviz (terang & gelap #18181B): pisah buta warna ΔE 14, normal ΔE 18,5, kontras >= 3:1.
# Urutan TETAP (bagian dari keamanan buta warna), jangan diputar.
WARNA = ["#E11D74", "#5062D8", "#0F9488", "#8B47C9", "#B7791F", "#B03A62", "#2E86C1", "#6B8E23"]
# Palet tambahan "Neon" (cyan & pink lebih dulu), lolos validator yang sama; dipilih di chart: Color scheme > ALDx Neon.
SKEMA_NEON = "aldxNeon"
WARNA_NEON = ["#0891B2", "#DB2777", "#7C3AED", "#059669", "#2563EB", "#D97706", "#BE185D", "#65A30D"]
SKEMA_RUNTUN = "aldxRuntun"        # satu hue (pink) terang -> gelap, untuk peta panas
RUNTUN = ["#FCE4EF", "#F28CB8", "#E11D74", "#7A0F3F"]
# Palet versi sebelumnya: warna kategori yang tersimpan di dashboard lama dipetakan ke palet baru (sps_warna.py).
PALET_LAMA = (["#2a5bb8", "#e0a100", "#1baf7a", "#eb6834", "#6250d6", "#e87ba4", "#008300", "#e34948"],
              ["#9A3585", "#7F9200", "#3568D4", "#C77400", "#008A6E", "#B23A5E", "#2E86C1", "#5F6B7A"])   # Ruang Nalar (.65)
TANDA_ANALITIK = ("garis", "area", "batang")   # ramalan/tren/anomali: satu dimensi berurutan
MAKS_SERI_ANALITIK = 8                          # analitik per Warna: hanya 8 nilai warna terbesar yang dihitung
KALKULASI = ("persen_total", "persen_tampil", "kumulatif", "yoy")
RENTANG_YOY = "30 years ago : tomorrow"       # rentang tertutup terlebar yang wajar untuk perbandingan tahun lalu       # kalkulasi cepat; dihitung di sini & lewat fitur bawaan chart Superset

from sps_studio.aturan import ATURAN_TANDA  # noqa: E402,F401  (dipakai juga sebagai lembar.ATURAN_TANDA)

# Kolom geografis dikenali dari namanya (peran geografis).
POLA_LINTANG = re.compile(r"^(lat|latitude|lintang)(_|$)|_(lat|latitude|lintang)$", re.I)
POLA_BUJUR = re.compile(r"^(lon|lng|long|longitude|bujur)(_|$)|_(lon|lng|longitude|bujur)$", re.I)
POLA_WILAYAH = re.compile(r"(^|_)(prov|provinsi|propinsi|iso_prov|kd_prov|kode_prov)(_|$)", re.I)
# Pusat & zoom peta Indonesia (deck.gl Superset & pratinjau Studio).
VIEWPORT_INDONESIA = {"latitude": -2.5, "longitude": 118.0, "zoom": 3.6, "bearing": 0, "pitch": 0}


def peran_geo(nama: str) -> str:
    """'lintang' | 'bujur' | 'wilayah' | '' menurut nama kolom."""
    if POLA_LINTANG.search(nama):
        return "lintang"
    if POLA_BUJUR.search(nama):
        return "bujur"
    return "wilayah" if POLA_WILAYAH.search(nama) else ""


@dataclass(frozen=True)
class Pil:
    field: str
    peran: str
    agg: str = "SUM"
    metrik: bool = False

    @property
    def label(self) -> str:
        """Nama kolom hasil query (dipakai browser sebagai kunci data)."""
        if self.peran == "dimensi" or self.metrik:
            return self.field
        if self.field == BARIS:
            return LABEL_BARIS
        return f"{self.agg}({self.field})"


@dataclass
class Lembar:
    dataset_id: int
    tanda: str
    judul: str = ""
    kolom: list[Pil] = field(default_factory=list)
    baris: list[Pil] = field(default_factory=list)
    warna: Pil | None = None
    ukuran: Pil | None = None
    label: bool = False
    filter: list[dict] = field(default_factory=list)
    urut: str = ""
    batas: int = 1000
    analitik: dict = field(default_factory=dict)
    diabaikan: list[str] = field(default_factory=list)   # kolom di rak yang tidak dipakai jenis tanda ini
    kalkulasi: str = ""               # "" | "persen_total" (dari SELURUH data) | "persen_tampil" (dari yang tampil) | "kumulatif" | "yoy"
    skala_warna: bool = False         # tabel: latar sel makin pekat untuk nilai makin besar
    ambang: dict = field(default_factory=dict)   # angka/tabel: {"atas": x} hijau bila >= x, {"bawah": y} merah bila <= y
    simulasi: dict = field(default_factory=dict) # skenario what-if tersimpan: {"ukuran": label, "persen": 10}
    kustom: int = 0                   # kustom: id templat visual kustom (sps_studio/visual_kustom.py)
    peta_batas: int = 0               # peta_batas: id batas wilayah buatan sendiri (sps_studio/batas.py)
    bertingkat: list = field(default_factory=list)  # kalkulasi bertingkat (setara LOD), lihat sps_studio/bertingkat.py

    # --- Turunan --------------------------------------------------------------------
    @property
    def dimensi(self) -> list[Pil]:
        hasil = [p for p in self.kolom + self.baris if p.peran == "dimensi"]
        if self.warna and self.warna.peran == "dimensi":
            hasil.append(self.warna)
        return _unik(hasil)

    @property
    def ukuran_semua(self) -> list[Pil]:
        hasil = [p for p in self.kolom + self.baris if p.peran == "ukuran"]
        hasil += [p for p in (self.ukuran, self.warna) if p and p.peran == "ukuran"]
        return _unik(hasil)

    @property
    def pakai_analitik(self) -> bool:
        a = self.analitik
        return (self.tanda in TANDA_ANALITIK and (len(self.dimensi) == 1 or self.analitik_per_warna)
                and any(v not in (0, False, None) for v in a.values()))

    @property
    def analitik_per_warna(self) -> bool:
        """Dimensi kedua ada di rak Warna -> analitik dihitung per nilai warna (satu ukuran)."""
        return (len(self.dimensi) == 2 and self.warna is not None and self.warna.peran == "dimensi"
                and self.dimensi[1].label == self.warna.label and len(self.ukuran_semua) == 1)

    @property
    def pakai_kalkulasi(self) -> bool:
        """Kalkulasi cepat hanya untuk Garis/Area/Batang dengan tepat satu dimensi (satu deret per ukuran)."""
        return self.kalkulasi in KALKULASI and self.tanda in TANDA_ANALITIK and len(self.dimensi) == 1

    @property
    def dim_baris(self) -> list[Pil]:
        """Dimensi di rak Baris -> baris tabel pivot (sisanya jadi kolom)."""
        return _unik([p for p in self.baris if p.peran == "dimensi"])

    def geo(self, peran: str) -> Pil | None:
        return next((p for p in self.dimensi if peran_geo(p.field) == peran), None)

    @property
    def horizontal(self) -> bool:
        """Dimensi di Baris & ukuran di Kolom -> batang mendatar."""
        return any(p.peran == "dimensi" for p in self.baris) and \
            not any(p.peran == "dimensi" for p in self.kolom)

    def ke_dict(self) -> dict:
        pil = lambda p: p and {"field": p.field, "peran": p.peran, "agg": p.agg, "metrik": p.metrik}  # noqa: E731
        return {"dataset_id": self.dataset_id, "judul": self.judul, "tanda": self.tanda,
                "kolom": [pil(p) for p in self.kolom], "baris": [pil(p) for p in self.baris],
                "warna": pil(self.warna), "ukuran": pil(self.ukuran), "label": self.label,
                "filter": self.filter, "urut": self.urut, "batas": self.batas, "analitik": self.analitik,
                "kalkulasi": self.kalkulasi, "skala_warna": self.skala_warna, "ambang": self.ambang,
                "simulasi": self.simulasi, "bertingkat": self.bertingkat, "peta_batas": self.peta_batas, "kustom": self.kustom}


def _unik(pils: list[Pil]) -> list[Pil]:
    lihat, hasil = set(), []
    for p in pils:
        if p.label not in lihat:
            lihat.add(p.label)
            hasil.append(p)
    return hasil


# --- Dari JSON + validasi ---------------------------------------------------------------
def _pil(t, d: dict | None) -> Pil | None:
    if not d:
        return None
    peran = d.get("peran")
    nama = str(d.get("field", ""))
    if peran == "dimensi":
        return Pil(alat._kolom_sah(t, nama), "dimensi")
    if peran != "ukuran":
        raise alat.InputSalah(f"Peran '{peran}' tidak dikenal.")
    if nama == BARIS:
        return Pil(BARIS, "ukuran", "COUNT")
    if d.get("metrik"):
        if nama not in {m.metric_name for m in t.metrics}:
            raise alat.InputSalah(f"Metrik '{nama}' tidak ada di dataset.")
        return Pil(nama, "ukuran", metrik=True)
    agg = str(d.get("agg") or "SUM").upper()
    if agg not in AGREGAT:
        raise alat.InputSalah(f"Agregasi '{agg}' tidak dikenal.")
    return Pil(alat._kolom_sah(t, nama), "ukuran", agg)


def dari_dict(d: dict) -> tuple[Any, Lembar]:
    """Validasi spesifikasi dari browser. Kembalikan (dataset, lembar)."""
    t = alat._dataset(int(d.get("dataset_id") or 0))          # cek akses dataset
    tanda = str(d.get("tanda") or "tabel")
    if tanda not in ATURAN_TANDA:
        raise alat.InputSalah(f"Jenis tanda '{tanda}' tidak dikenal.")
    lembar = Lembar(
        dataset_id=t.id, tanda=tanda, judul=str(d.get("judul") or "")[:250],
        kolom=[_pil(t, p) for p in d.get("kolom") or []],
        baris=[_pil(t, p) for p in d.get("baris") or []],
        warna=_pil(t, d.get("warna")), ukuran=_pil(t, d.get("ukuran")),
        label=bool(d.get("label")), filter=list(d.get("filter") or []),
        urut=str(d.get("urut") or ""), batas=max(1, min(int(d.get("batas") or (10000 if tanda == "histogram" else 1000)), 10000)),
        analitik=_analitik(d.get("analitik")),
        kalkulasi=str(d.get("kalkulasi") or "") if d.get("kalkulasi") in KALKULASI else "",
        skala_warna=bool(d.get("skala_warna")), ambang=_ambang(d.get("ambang")) if tanda in TANDA_AMBANG else {},
        peta_batas=max(0, int(d.get("peta_batas") or 0)) if tanda == "peta_batas" else 0,
        kustom=max(0, int(d.get("kustom") or 0)) if tanda == "kustom" else 0)
    pangkas(t, lembar)
    from sps_studio import bertingkat
    lembar.bertingkat = bertingkat.parse(t, d.get("bertingkat"), [p.field for p in lembar.dimensi], AGREGAT)
    lembar.simulasi = _simulasi(d.get("simulasi"), lembar)
    if lembar.simulasi:                 # analitik dihitung dari nilai asli: tidak dicampur dengan skenario
        lembar.analitik = {}
    return t, lembar


def pangkas(t, lembar: Lembar) -> None:
    """Kolom melebihi kapasitas jenis tanda -> tidak dipakai, bukan jenisnya yang dimatikan.

    Mis. Pie (1 dimensi) dengan rak berisi kategori + saluran: kategori dipakai, saluran diabaikan dan ditandai di
    layar. Prioritas: dimensi waktu untuk jenis berbasis waktu, lintang/bujur untuk peta titik, lalu urutan rak."""
    a = ATURAN_TANDA[lembar.tanda]
    dim, uk = lembar.dimensi, lembar.ukuran_semua
    if a.get("waktu"):
        dim = sorted(dim, key=lambda p: not _kolom_waktu(t, p.field))
    if a.get("geo") == "titik":
        dim = sorted(dim, key=lambda p: peran_geo(p.field) not in ("lintang", "bujur"))
    if lembar.tanda in ("peta_wilayah", "peta_kabupaten", "peta_batas"):
        dim = sorted(dim, key=lambda p: peran_geo(p.field) != "wilayah")
    if a["grup"] == "Komposisi":                     # pie/treemap/corong: kategori lebih bermakna daripada tanggal
        dim = sorted(dim, key=lambda p: _kolom_waktu(t, p.field))
    pakai = {id(p) for p in dim[:a["dim"][1]]} | {id(p) for p in uk[:a["ukuran"][1]]}
    buang = [p for p in dim[a["dim"][1]:] + uk[a["ukuran"][1]:]]
    if not buang:
        return
    tetap = lambda p: p is None or id(p) in pakai or not any(p is b for b in buang)  # noqa: E731
    lembar.kolom = [p for p in lembar.kolom if tetap(p)]
    lembar.baris = [p for p in lembar.baris if tetap(p)]
    lembar.warna = lembar.warna if tetap(lembar.warna) else None
    lembar.ukuran = lembar.ukuran if tetap(lembar.ukuran) else None
    lembar.diabaikan = [p.label for p in buang]


TANDA_AMBANG = ("angka", "angka_tren", "tabel")
BATAS_SIMULASI = (-90, 500)        # persen skenario what-if yang boleh disimpan


def _simulasi(s: dict | None, lembar: "Lembar") -> dict:
    """Skenario what-if tersimpan: ukuran (label pil) dikali (1 + persen/100). Kosong bila tidak dipakai."""
    if not s or not s.get("persen"):
        return {}
    try:
        persen = round(float(s["persen"]), 2)
    except (TypeError, ValueError):
        raise alat.InputSalah("Persen simulasi harus angka, mis. 10 atau -5.") from None
    if not BATAS_SIMULASI[0] <= persen <= BATAS_SIMULASI[1]:
        raise alat.InputSalah(f"Persen simulasi harus di antara {BATAS_SIMULASI[0]}% dan +{BATAS_SIMULASI[1]}%.")
    if lembar.kalkulasi:
        raise alat.InputSalah("Skenario simulasi tidak bisa disimpan bersama kalkulasi cepat (% total, kumulatif, YoY).")
    label = str(s.get("ukuran") or "")
    if label not in {p.label for p in lembar.ukuran_semua}:
        raise alat.InputSalah(f"Ukuran simulasi '{label}' tidak ada di lembar kerja.")
    return {"ukuran": label, "persen": persen}


def label_ukuran(lembar: "Lembar", p: Pil) -> str:
    """Label kolom hasil di chart tersimpan: ukuran yang disimulasikan diberi akhiran, mis. 'SUM(total) (+10%)'."""
    s = lembar.simulasi
    if s and s["ukuran"] == p.label:
        return f"{p.label} ({'+' if s['persen'] > 0 else ''}{s['persen']:g}%)"
    return p.label


def _metrik_simpan(t, lembar: "Lembar", p: Pil) -> Any:
    """Metrik untuk chart tersimpan; ukuran skenario menjadi SQL '(agregat) * faktor' (dihitung di database)."""
    m = _metrik(p)
    s = lembar.simulasi
    if not s or s["ukuran"] != p.label:
        return m
    if p.metrik:
        dasar = next(x.expression for x in t.metrics if x.metric_name == p.field)
    elif p.field == BARIS:
        dasar = "COUNT(*)"
    else:
        kolom = t.database.get_dialect().identifier_preparer.quote(p.field)
        dasar = f"COUNT(DISTINCT {kolom})" if p.agg == "COUNT_DISTINCT" else f"{p.agg}({kolom})"
    faktor = 1 + s["persen"] / 100
    return {"expressionType": "SQL", "sqlExpression": f"({dasar}) * {faktor:g}", "label": label_ukuran(lembar, p)}


def _ambang(a: dict | None) -> dict:
    """Ambang format bersyarat: {"atas": 100, "bawah": 50} (salah satu boleh kosong). Atas harus > bawah."""
    hasil = {}
    for k in ("atas", "bawah"):
        v = (a or {}).get(k)
        if v in (None, ""):
            continue
        try:
            hasil[k] = float(v)
        except (TypeError, ValueError):
            raise alat.InputSalah("Ambang harus angka, mis. 25000000.") from None
    if len(hasil) == 2 and hasil["atas"] <= hasil["bawah"]:
        raise alat.InputSalah("Ambang hijau harus lebih besar daripada ambang merah.")
    return hasil


def format_ambang(kolom: str, ambang: dict) -> list[dict]:
    """Aturan conditional_formatting Superset: hijau (>= atas) & merah (<= bawah). Warna = token tema (ikut mode gelap)."""
    aturan = []
    if "atas" in ambang:
        aturan.append({"column": kolom, "operator": "≥", "targetValue": ambang["atas"], "colorScheme": "colorSuccess"})
    if "bawah" in ambang:
        aturan.append({"column": kolom, "operator": "≤", "targetValue": ambang["bawah"], "colorScheme": "colorError"})
    return aturan


def _analitik(a: dict | None) -> dict:
    from sps_studio.prediksi import MAKS_JENDELA, MAKS_PERIODE
    a = a or {}
    jendela = int(a.get("rata_bergerak") or 0)
    try:
        target = float(a["target"]) if a.get("target") not in (None, "") else None
    except (TypeError, ValueError):
        raise alat.InputSalah("Garis target harus angka, mis. 25000000.") from None
    hasil = {"ramalan": max(0, min(int(a.get("ramalan") or 0), MAKS_PERIODE)),
             "tren": bool(a.get("tren")), "anomali": bool(a.get("anomali")),
             "rata_bergerak": max(2, min(jendela, MAKS_JENDELA)) if jendela else 0,
             "rata_rata": bool(a.get("rata_rata")), "median": bool(a.get("median")),
             "target": target, "ekstrem": bool(a.get("ekstrem"))}
    return hasil if any(v not in (0, False, None) for v in hasil.values()) else {}


# Analitik yang menghasilkan GARIS tambahan -> disimpan sebagai seri di ALDx Engine (ramalan.py) saat Simpan.
ANALITIK_SERI = ("ramalan", "tren", "rata_bergerak", "rata_rata", "median", "target")


def periksa_tanda(lembar: Lembar) -> None:
    """Pastikan jumlah dimensi & ukuran cocok dengan jenis tanda (aturan Tampilkan Saya)."""
    a = ATURAN_TANDA[lembar.tanda]
    nd, nu = len(lembar.dimensi), len(lembar.ukuran_semua)
    if not (a["dim"][0] <= nd <= a["dim"][1] and a["ukuran"][0] <= nu <= a["ukuran"][1]):
        raise alat.InputSalah(
            f"{a['label']} butuh {a['dim'][0]}–{a['dim'][1]} dimensi dan {a['ukuran'][0]}–{a['ukuran'][1]} "
            f"ukuran (sekarang {nd} dimensi, {nu} ukuran).")
    if nd + nu == 0:
        raise alat.InputSalah("Seret minimal satu kolom ke rak Kolom atau Baris.")
    if a.get("geo") == "titik" and not (lembar.geo("lintang") and lembar.geo("bujur")):
        raise alat.InputSalah(f"{a['label']} butuh kolom lintang (lat) dan bujur (lon/lng) sebagai dimensi.")


# --- Query -----------------------------------------------------------------------------
def _metrik(p: Pil) -> Any:
    if p.metrik:
        return p.field
    if p.field == BARIS:
        return {"expressionType": "SQL", "sqlExpression": "COUNT(*)", "label": LABEL_BARIS}
    return {"expressionType": "SIMPLE", "column": {"column_name": p.field}, "aggregate": p.agg, "label": p.label}


def _filter(t, lembar: Lembar) -> list[dict]:
    from sps_resmi import perkakas
    return alat._filter_bersih(t, [{"kolom": f.get("field"), "op": f.get("op"), "nilai": perkakas.pecah_set(f.get("nilai"))}
                                   for f in lembar.filter])


def jalankan(t, lembar: Lembar) -> dict:
    from sps_studio import prediksi, wawasan

    metrics = [_metrik(p) for p in lembar.ukuran_semua]
    orderby = [[metrics[0], lembar.urut == "naik"]] if metrics else []    # bawaan: terbesar dulu
    if lembar.pakai_analitik:                       # deret waktu: ambil periode TERBARU bila dibatasi
        orderby = [[lembar.dimensi[0].field, False]]
    hasil = alat.jalankan_objek(t, metrics, [p.field for p in lembar.dimensi], _filter(t, lembar),
                                orderby, lembar.batas)
    tambahan: list[str] = []
    if lembar.bertingkat:
        from sps_studio import bertingkat
        tambahan = bertingkat.terapkan(t, lembar.bertingkat, hasil["baris"], _filter(t, lembar))
        hasil["kolom"] = list(hasil["kolom"]) + tambahan
    kalkulasi = _kalkulasi_aktif(t, lembar)
    catatan_persen = ""
    if kalkulasi:
        jumlah_semua = None
        if kalkulasi == "persen_total":
            jumlah_semua, catatan_persen = _jumlah_semua(t, lembar, metrics, hasil)
        hasil["baris"] = _kalkulasi(hasil["baris"], lembar.dimensi[0].label, [p.label for p in lembar.ukuran_semua],
                                    kalkulasi, _kolom_waktu(t, lembar.dimensi[0].field), jumlah_semua)
        if kalkulasi == "persen_tampil":
            catatan_persen = "Persen dihitung dari baris yang tampil saja (jumlahnya 100%), bukan dari seluruh data."
        if kalkulasi in ("persen_total", "persen_tampil"):
            kalkulasi = "persen_total"          # tampilan (sumbu %, tooltip) sama untuk keduanya
    analitik = None
    if lembar.pakai_analitik and lembar.analitik_per_warna:
        lebar, seri = _per_warna(hasil["baris"], lembar.dimensi[0].label, lembar.dimensi[1].label, lembar.ukuran_semua[0].label)
        analitik = {**prediksi.analisis(lebar, lembar.dimensi[0].label, seri, lembar.analitik), "per_warna": True}
        if len({b[lembar.dimensi[1].label] for b in hasil["baris"]}) > MAKS_SERI_ANALITIK:
            analitik["catatan"].append(f"Analitik dihitung untuk {MAKS_SERI_ANALITIK} nilai warna terbesar.")
    elif lembar.pakai_analitik:
        analitik = prediksi.analisis(hasil["baris"], lembar.dimensi[0].label,
                                     [p.label for p in lembar.ukuran_semua], lembar.analitik)
    waktu = [p.label for p in lembar.dimensi if _kolom_waktu(t, p.field)]
    u0 = lembar.ukuran_semua[0] if lembar.ukuran_semua else None
    wawasan_ = wawasan.hitung({"baris": hasil["baris"], "dimensi": [p.label for p in lembar.dimensi], "waktu": waktu},
                              ukuran=u0.label if u0 else None, agg=u0.agg if u0 else "SUM", metrik=bool(u0 and u0.metrik),
                              kalkulasi=kalkulasi, batas=lembar.batas)
    return {"analitik": analitik, "kolom": hasil["kolom"], "baris": hasil["baris"], "tren_mini": tren_mini(t, lembar, hasil),
            "wawasan": wawasan_,
            "dimensi": [p.label for p in lembar.dimensi], "ukuran": [p.label for p in lembar.ukuran_semua] + tambahan,
            "dim_baris": [p.label for p in lembar.dim_baris], "diabaikan": lembar.diabaikan,
            "kalkulasi": kalkulasi, "catatan_persen": catatan_persen,
            "waktu": [p.label for p in lembar.dimensi if _kolom_waktu(t, p.field)],
            "geo": {p.label: peran_geo(p.field) for p in lembar.dimensi if peran_geo(p.field)}}


TANDA_TREN_MINI = ("batang", "pie")
MAKS_TREN_MINI = 30                # kategori yang diberi tren mini (sesuai jumlah batang wajar)
PERIODE_TREN_MINI = 12             # bulan terakhir yang digambar di tooltip


def tren_mini(t, lembar: Lembar, hasil: dict) -> dict | None:
    """Tren bulanan tiap kategori untuk tooltip mini-chart (Batang/Pie, satu dimensi bukan tanggal, dataset bertanggal).

    Satu kueri tambahan: dimensi × bulan (kolom waktu utama dataset) untuk ukuran pertama, dibatasi kategori yang
    tampil. Hasil {"periode": [...12 bulan terakhir], "seri": {kategori: [nilai...]}, "ukuran": label}; None bila
    tidak berlaku atau gagal (tooltip biasa tetap jalan). Hak akses & RLS sama dengan kueri utama."""
    waktu = t.main_dttm_col or next((c.column_name for c in t.columns if c.is_dttm), None)
    if (lembar.tanda not in TANDA_TREN_MINI or len(lembar.dimensi) != 1 or not waktu or lembar.kalkulasi
            or _kolom_waktu(t, lembar.dimensi[0].field) or not lembar.ukuran_semua):
        return None
    d, u = lembar.dimensi[0], lembar.ukuran_semua[0]
    kategori = [b.get(d.label) for b in hasil["baris"]][:MAKS_TREN_MINI]
    if not kategori or len(hasil["baris"]) > MAKS_TREN_MINI * 4:
        return None
    bulan = {"label": "__bulan", "sqlExpression": waktu, "expressionType": "SQL", "columnType": "BASE_AXIS",
             "timeGrain": "P1M"}
    saring = _filter(t, lembar) + [{"col": d.field, "op": "IN", "val": [k for k in kategori if k is not None]}]
    try:
        h = alat.jalankan_objek(t, [_metrik(u)], [bulan, d.field], saring, [], 10000)
    except Exception:  # noqa: BLE001 - tren mini hanya pelengkap tooltip
        return None
    periode = sorted({str(b["__bulan"])[:7] for b in h["baris"] if b.get("__bulan")})[-PERIODE_TREN_MINI:]
    if len(periode) < 3:
        return None
    seri: dict[str, list] = {}
    for b in h["baris"]:
        p = str(b.get("__bulan"))[:7]
        if p in periode:
            seri.setdefault(str(b.get(d.field)), [0.0] * len(periode))[periode.index(p)] += float(b.get(u.label) or 0)
    return {"periode": periode, "seri": seri, "ukuran": u.label}


def _per_warna(baris: list[dict], dx: str, dw: str, u: str) -> tuple[list[dict], list[str]]:
    """Baris panjang (x, warna, nilai) -> baris lebar {x, <warna1>: nilai, ...} untuk prediksi.analisis.
    Hanya MAKS_SERI_ANALITIK warna dengan total terbesar; titik kosong = 0."""
    total: dict = {}
    for b in baris:
        total[b.get(dw)] = total.get(b.get(dw), 0.0) + float(b.get(u) or 0)
    seri = [str(k) for k, _ in sorted(total.items(), key=lambda kv: -kv[1])[:MAKS_SERI_ANALITIK]]
    lebar: dict = {}
    for b in baris:
        k = str(b.get(dw))
        if k in seri:
            baris_x = lebar.setdefault(b.get(dx), {dx: b.get(dx), **{s: 0.0 for s in seri}})
            baris_x[k] += float(b.get(u) or 0)
    return list(lebar.values()), seri


def _kalkulasi_aktif(t, lembar: Lembar) -> str:
    """Kalkulasi yang benar-benar dipakai. YoY (vs tahun lalu) hanya bermakna bila dimensinya kolom tanggal."""
    if not lembar.pakai_kalkulasi:
        return ""
    if lembar.kalkulasi == "yoy" and not _kolom_waktu(t, lembar.dimensi[0].field):
        return ""
    return lembar.kalkulasi


def _setahun_lalu(tgl):
    try:
        return tgl.replace(year=tgl.year - 1)
    except ValueError:                       # 29 Februari -> 28 Februari tahun sebelumnya
        return tgl.replace(year=tgl.year - 1, day=28)


BATAS_TOTAL = 100_000          # baris paling banyak yang dibaca untuk menghitung total seluruh data


def _jumlah_semua(t, lembar: Lembar, metrics: list, hasil: dict) -> tuple[dict[str, float], str]:
    """Jumlah tiap ukuran atas SELURUH data (filter tetap berlaku, batas baris/Top N tidak). Kueri kedua tanpa
    batas; bila baris yang tampil sudah semuanya, jumlahnya dipakai langsung tanpa kueri tambahan."""
    label = [p.label for p in lembar.ukuran_semua]
    if lembar.batas > len(hasil["baris"]):
        return {u: sum(float(b.get(u) or 0) for b in hasil["baris"]) for u in label}, ""
    semua = alat.jalankan_objek(t, metrics, [lembar.dimensi[0].field], _filter(t, lembar),
                                [[metrics[0], False]], BATAS_TOTAL)
    jumlah = {u: sum(float(b.get(u) or 0) for b in semua["baris"] if isinstance(b.get(u), (int, float))) for u in label}
    catatan = "Persen dihitung dari seluruh data, bukan hanya baris yang tampil, jadi jumlah yang tampil bisa kurang dari 100%."
    if len(semua["baris"]) >= BATAS_TOTAL:
        catatan += f" Total dibaca dari {BATAS_TOTAL:,} kelompok pertama saja.".replace(",", ".")
    return jumlah, catatan


def _kalkulasi(baris: list[dict], dim: str, ukuran: list[str], jenis: str, waktu: bool,
               jumlah_semua: dict[str, float] | None = None) -> list[dict]:
    """% dari total (0-100), kumulatif, atau YoY per ukuran. Kumulatif pada kolom waktu dihitung urut waktu;
    pada kategori mengikuti urutan tampil (terbesar dulu = kurva Pareto).
    YoY = perubahan % terhadap tanggal yang sama setahun sebelumnya; kosong bila tahun lalu tidak ada datanya."""
    from sps_studio import prediksi
    baris = [dict(b) for b in baris]
    if jenis in ("kumulatif", "yoy") and waktu:
        baris.sort(key=lambda b: prediksi.kunci_urut(b.get(dim)))
    tanggal = [prediksi._ke_tanggal(b.get(dim)) for b in baris] if jenis == "yoy" else []
    for u in ukuran:
        nilai = [float(b[u]) if isinstance(b.get(u), (int, float)) else 0.0 for b in baris]
        if jenis == "yoy":
            lalu = {tgl: v for tgl, v in zip(tanggal, nilai) if tgl is not None}
            hasil = []
            for tgl, v in zip(tanggal, nilai):
                dulu = lalu.get(_setahun_lalu(tgl)) if tgl is not None else None
                hasil.append((v - dulu) / abs(dulu) * 100 if dulu else None)
        elif jenis in ("persen_total", "persen_tampil"):
            total = (jumlah_semua or {}).get(u) if jenis == "persen_total" and jumlah_semua else None
            total = total or sum(nilai) or 1.0
            hasil = [v / total * 100 for v in nilai]
        else:
            jalan, hasil = 0.0, []
            for v in nilai:
                jalan += v
                hasil.append(jalan)
        for b, v in zip(baris, hasil):
            b[u] = v
    return baris


def nilai_unik(t, kolom: str, batas: int = 300) -> list:
    """Nilai berbeda sebuah dimensi (untuk dialog filter), terbanyak dulu."""
    nama = alat._kolom_sah(t, kolom)
    hitung = {"expressionType": "SQL", "sqlExpression": "COUNT(*)", "label": "n"}
    hasil = alat.jalankan_objek(t, [hitung], [nama], [], [[hitung, False]], batas)
    return [b[nama] for b in hasil["baris"]]


# --- Ke chart Superset --------------------------------------------------------------------
def ke_superset(t, lembar: Lembar) -> tuple[str, dict]:
    """Ubah lembar kerja menjadi viz_type + params chart Superset."""
    periksa_tanda(lembar)
    D = [p.field for p in lembar.dimensi]
    M = [_metrik_simpan(t, lembar, p) for p in lembar.ukuran_semua]
    L0 = label_ukuran(lembar, lembar.ukuran_semua[0]) if lembar.ukuran_semua else ""
    viz = ATURAN_TANDA[lembar.tanda]["viz"]
    p: dict[str, Any] = {
        "viz_type": viz, "row_limit": lembar.batas, "color_scheme": SKEMA_WARNA,
        "adhoc_filters": [{"expressionType": "SIMPLE", "clause": "WHERE", "subject": f["col"],
                           "operator": f["op"], "comparator": f["val"]} for f in _filter(t, lembar)],
        "sps_studio": lembar.ke_dict(),                     # agar bisa dibuka lagi di Studio
    }
    # Kolom waktu dataset dicatat di chart agar filter "Rentang waktu" dashboard berlaku.
    # "No filter" = tanpa batas sampai pengguna memilih rentang; dataset tanpa kolom waktu tidak berubah.
    waktu = t.main_dttm_col or next((c.column_name for c in t.columns if c.is_dttm), None)
    if waktu:
        # YoY memakai "Time comparison" Superset, yang mewajibkan rentang tertutup (awal & akhir).
        rentang = RENTANG_YOY if _kalkulasi_aktif(t, lembar) == "yoy" else "No filter"
        p.update(granularity_sqla=waktu, time_range=rentang)
        p["adhoc_filters"].append({"expressionType": "SIMPLE", "clause": "WHERE", "subject": waktu,
                                   "operator": "TEMPORAL_RANGE", "comparator": rentang})
    tanda = lembar.tanda
    if tanda == "angka":
        p.update(metric=M[0], y_axis_format="SMART_NUMBER", header_font_size=0.4)
        if lembar.ambang:
            p["conditional_formatting"] = format_ambang(L0, lembar.ambang)
    elif tanda in ("tabel", "peta_kabupaten", "peta_batas", "kandelstik", "kustom"):     # peta kabupaten/batas sendiri digambar Studio; di Superset disimpan sebagai tabel
        if M:
            p.update(query_mode="aggregate", groupby=D, metrics=M, order_desc=True,
                     show_cell_bars=not (lembar.skala_warna or lembar.ambang), server_page_length=25)
            if lembar.skala_warna:      # operator "None" = gradasi dari nilai terkecil ke terbesar
                p["conditional_formatting"] = [{"column": label_ukuran(lembar, u), "operator": "None", "colorScheme": WARNA[0]}
                                               for u in lembar.ukuran_semua]
            if lembar.ambang:           # ambang berlaku untuk ukuran pertama; aturan terakhir menang di Superset
                p.setdefault("conditional_formatting", []).extend(format_ambang(L0, lembar.ambang))
        else:
            p.update(query_mode="raw", all_columns=D, server_page_length=25)
    elif tanda in ("batang", "garis", "area"):
        # Kolom tanggal: sumbu waktu asli (dipaksa kategori -> label "NaN" di Superset)
        kategori = not _kolom_waktu(t, D[0])
        p.update(x_axis=D[0], groupby=D[1:2], metrics=M, xAxisForceCategorical=kategori,
                 x_axis_time_format="smart_date",
                 y_axis_format="SMART_NUMBER", show_legend=len(M) > 1 or len(D) > 1,
                 show_value=lembar.label, truncateXAxis=True, rich_tooltip=True,
                 x_axis_sort_asc=lembar.urut != "turun")
        kalkulasi = _kalkulasi_aktif(t, lembar)
        if kalkulasi:                    # padanan bawaan Superset agar chart tersimpan = pratinjau Studio
            if kalkulasi in ("persen_total", "persen_tampil"):
                p.update(contributionMode="column", y_axis_format=".1%")
            elif kalkulasi == "yoy":
                # butir waktu harian wajib ada agar Superset bisa mencocokkan tanggal dengan setahun sebelumnya
                p.update(time_compare=["1 year ago"], comparison_type="percentage", y_axis_format=".1%",
                         time_grain_sqla="P1D")
            else:
                p.update(rolling_type="cumsum")
        if tanda == "batang":
            p["orientation"] = "horizontal" if lembar.horizontal else "vertical"
        if len(D) > 1 and tanda in ("batang", "area"):        # warna = dimensi -> bertumpuk
            p["stack"] = "Stack"
        if tanda == "batang" and (lembar.urut or kategori):    # bawaan kategori: terbesar dulu, sama dengan pratinjau
            if len(D) > 1:      # ada seri warna: Superset mengurutkan lewat total seri, bukan x_axis_sort
                p.update(x_axis_sort_series="sum", x_axis_sort_series_ascending=lembar.urut == "naik")
            else:
                # batang mendatar digambar dari bawah: urutan dibalik agar yang pertama tetap di atas (= pratinjau)
                p.update(x_axis_sort=L0,
                         x_axis_sort_asc=(lembar.urut == "naik") != lembar.horizontal)
    elif tanda == "kombinasi":
        # Batang untuk ukuran pertama (sumbu kiri), garis untuk ukuran kedua (sumbu kanan): "dual axis"
        kategori = not _kolom_waktu(t, D[0])
        p.update(x_axis=D[0], metrics=M[:1], groupby=[], metrics_b=M[1:2], groupby_b=[],
                 seriesType="bar", seriesTypeB="line", yAxisIndex=0, yAxisIndexB=1,
                 xAxisForceCategorical=kategori, x_axis_time_format="smart_date", truncateXAxis=True,
                 y_axis_format="SMART_NUMBER", y_axis_format_secondary="SMART_NUMBER",
                 show_legend=True, rich_tooltip=True, show_value=lembar.label, show_value_secondary=lembar.label,
                 adhoc_filters_b=[dict(f) for f in p["adhoc_filters"]], x_axis_sort_asc=lembar.urut != "turun",
                 minorTicks=False, zoomable=False, markerEnabled=True, markerSize=6)
    elif tanda == "pie":
        # label di luar lingkaran terpotong di kartu dashboard: persen di dalam cincin, nama di legenda atas
        p.update(groupby=D[:1], metric=M[0], donut=True, show_labels=True, label_type="percent",
                 labels_outside=False, innerRadius=40, outerRadius=75,
                 number_format="SMART_NUMBER", sort_by_metric=True, legendOrientation="top")
    elif tanda == "sebar":
        p.update(entity=D[0], x=M[0], y=M[1], size=M[2] if len(M) > 2 else M[1],
                 max_bubble_size="25", x_axis_format="SMART_NUMBER", y_axis_format="SMART_NUMBER")
    elif tanda == "angka_tren":
        if not _kolom_waktu(t, D[0]):
            raise alat.InputSalah(f"Angka + tren butuh kolom bertipe tanggal; '{D[0]}' bukan tanggal. "
                                  "Untuk tahun/bulan berupa angka pakai Garis.")
        p.update(x_axis=D[0], metric=M[0], time_grain_sqla="P1D", show_trend_line=True,
                 start_y_axis_at_zero=True, y_axis_format="SMART_NUMBER", header_font_size=0.4,
                 subheader_font_size=0.15, rolling_type="None")
        if lembar.ambang:
            p["conditional_formatting"] = format_ambang(L0, lembar.ambang)
    elif tanda == "gauge":
        p.update(groupby=[], metric=M[0], min_val=0, start_angle=225, end_angle=-45, show_progress=True,
                 overlap=True, show_pointer=True, number_format="SMART_NUMBER", font_size=15,
                 split_number=5, animation=True)
    elif tanda == "tabel_pivot":
        baris = [x.field for x in lembar.dim_baris] or D[:1]
        p.update(groupbyRows=baris, groupbyColumns=[d for d in D if d not in baris], metrics=M,
                 aggregateFunction="Sum", metricsLayout="COLUMNS", rowTotals=True, colTotals=True,
                 valueFormat="SMART_NUMBER", combineMetric=False, transposePivot=False)
    elif tanda == "batang_100":
        p.update(x_axis=D[0], groupby=D[1:2], metrics=M, xAxisForceCategorical=not _kolom_waktu(t, D[0]),
                 stack="Expand", x_axis_time_format="smart_date",
                 y_axis_format=".0%", show_legend=True, show_value=lembar.label, rich_tooltip=True,
                 orientation="horizontal" if lembar.horizontal else "vertical", truncateXAxis=True)
    elif tanda == "waterfall":
        p.update(x_axis=D[0], groupby=[], metric=M[0], show_value=lembar.label, y_axis_format="SMART_NUMBER",
                 increase_color={"r": 15, "g": 148, "b": 136, "a": 1},     # toska palet ALDx
                 decrease_color={"r": 176, "g": 58, "b": 98, "a": 1},      # anggur palet ALDx
                 total_color={"r": 80, "g": 98, "b": 216, "a": 1})         # indigo palet ALDx
    elif tanda == "radar":
        p.update(groupby=D, metrics=M, show_legend=True, show_labels=lembar.label, label_type="value",
                 number_format="SMART_NUMBER", is_circle=False, column_config={})
    elif tanda == "treemap":
        p.update(groupby=D, metric=M[0], show_labels=True, label_type="key_value", number_format="SMART_NUMBER")
    elif tanda == "sunburst":
        p.update(columns=D, metric=M[0], show_labels=True, label_type="key", number_format="SMART_NUMBER")
    elif tanda == "funnel":
        p.update(groupby=D, metric=M[0], sort_by_metric=True, show_labels=True, label_type="key_value_percent",
                 number_format="SMART_NUMBER", legendOrientation="top")
    elif tanda == "awan_kata":
        p.update(series=D[0], metric=M[0], size_from=12, size_to=56, rotation="flat")
    elif tanda == "gantt":
        # baris asli: tugas, mulai, selesai, (seri berwarna)
        p.update(start_time=D[1], end_time=D[2], y_axis=D[0], series=D[3] if len(D) > 3 else None,
                 tooltip_metrics=[], tooltip_columns=[], order_by_cols=[], show_legend=True,
                 x_axis_time_format="smart_date", y_axis_format="SMART_NUMBER")
        p.pop("groupby", None)
    elif tanda == "kalender":
        if not _kolom_waktu(t, D[0]):
            raise alat.InputSalah(f"Kalender-panas butuh kolom bertipe tanggal; '{D[0]}' bukan tanggal.")
        rentang = RENTANG_YOY                       # Superset menolak rentang tanpa batas; pakai batas data bila bisa
        try:
            hari = sorted(str(b[D[0]])[:10] for b in jalankan(t, lembar)["baris"] if b.get(D[0]))
            if hari:
                from datetime import date, timedelta
                akhir = date.fromisoformat(hari[-1]) + timedelta(days=1)
                rentang = f"{hari[0]} : {akhir.isoformat()}"
        except Exception:  # noqa: BLE001 - rentang lebar tetap sah
            pass
        p.update(granularity_sqla=D[0], metrics=M[:1], domain_granularity="month", subdomain_granularity="day",
                 cell_size=12, cell_padding=2, cell_radius=0, steps=10, linear_color_scheme=SKEMA_RUNTUN,
                 y_axis_format="SMART_NUMBER", x_axis_time_format="smart_date", show_legend=True, show_values=False,
                 show_metric_name=False)
        p["adhoc_filters"] = [f for f in p["adhoc_filters"] if f.get("operator") != "TEMPORAL_RANGE"] + [
            {"expressionType": "SIMPLE", "clause": "WHERE", "subject": D[0], "operator": "TEMPORAL_RANGE", "comparator": rentang}]
        p["time_range"] = rentang             # kalender-panas Superset menolak rentang tanpa batas
    elif tanda == "bullet":
        # Superset hanya menerima target sebagai angka tetap: nilai target SAAT DISIMPAN dicatat sebagai penanda
        hasil = jalankan(t, lembar)
        ukur = [label_ukuran(lembar, u) for u in lembar.ukuran_semua]
        target = sum(float(b.get(ukur[1]) or 0) for b in hasil["baris"])
        p.update(metric=M[0], ranges=f"{target * 0.6:.4g},{target * 0.9:.4g},{max(target * 1.2, 1):.4g}",
                 range_labels="Kurang,Cukup,Baik", markers=f"{target:.6g}", marker_labels="Target",
                 marker_lines="", marker_line_labels="")
        p.pop("groupby", None)
    elif tanda == "paralel":
        p.update(series=D[0], metrics=M, secondary_metric=M[0], limit=min(lembar.batas, 100), show_datatable=False,
                 include_series=False, linear_color_scheme=SKEMA_RUNTUN)
    elif tanda == "histogram":
        # Superset menghitung histogram dari baris asli kolom angka; ukuran di Studio hanya untuk pratinjau
        p.update(column=D[0], groupby=[], bins=10, normalize=False, cumulative=False, x_axis_title=D[0],
                 y_axis_title="Jumlah baris", show_value=lembar.label, row_limit=50000)
    elif tanda == "box_plot":
        p.update(groupby=D[:1], columns=D[1:2], metrics=M, whiskerOptions="Tukey",
                 x_axis_title_margin=15, y_axis_format="SMART_NUMBER")
    elif tanda == "sankey":
        p.update(source=D[0], target=D[1], metric=M[0])
    elif tanda == "peta_wilayah":
        p.update(entity=D[0], metric=M[0], select_country="indonesia", linear_color_scheme=SKEMA_RUNTUN,
                 number_format="SMART_NUMBER")
        p.pop("color_scheme")               # bila ada, country_map memakai warna kategori (bukan gradasi)
    elif tanda in ("peta_titik", "peta_kepadatan"):
        lat, lon = lembar.geo("lintang").field, lembar.geo("bujur").field
        p.update(spatial={"latCol": lat, "lonCol": lon, "type": "latlong"}, viewport=dict(VIEWPORT_INDONESIA),
                 mapbox_style=_ubin_peta(), color_picker={"r": 225, "g": 29, "b": 116, "a": 0.8})   # pink palet ALDx
        lain = [d for d in D if d not in (lat, lon)]
        if tanda == "peta_titik":
            p.update(point_radius_fixed={"type": "metric", "value": M[0]} if M else {"type": "fix", "value": 2000},
                     point_unit="square_m" if M else "radius_m", multiplier=1, min_radius=3, max_radius=30,
                     dimension=lain[0] if lain else None)    # warna per nilai; jangan diisi ke groupby juga
        else:
            p.update(size=M[0] if M else "count", grid_size=20000, extruded=False,
                     js_agg_function="sum", point_radius_fixed={"type": "fix", "value": 1000})
    elif tanda == "peta_panas":
        p.update(x_axis=D[0], groupby=D[1:2], metric=M[0], linear_color_scheme=SKEMA_RUNTUN,
                 show_values=lembar.label, normalize_across="heatmap", value_bounds=[None, None],
                 y_axis_format="SMART_NUMBER", sort_x_axis="alpha_asc", sort_y_axis="alpha_asc")
    p["sps_studio_sidik"] = sidik(p)
    return viz, p


SIDIK_ABAIKAN = ("sps_studio", "sps_studio_sidik", "slice_id", "datasource", "viz_type", "dashboards", "url_params",
                 "extra_form_data", "force", "result_format", "result_type")


def sidik(params: dict) -> str:
    """Sidik params chart saat disimpan Studio. Berbeda saat dibuka lagi = chart diubah di Mode lanjutan (Explore)."""
    import hashlib
    isi = {k: v for k, v in params.items() if k not in SIDIK_ABAIKAN}
    return hashlib.sha1(json.dumps(isi, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _kolom_waktu(t, nama: str) -> bool:
    return any(c.column_name == nama and c.is_dttm for c in t.columns)


def _ubin_peta() -> str:
    """Peta dasar deck.gl: entri pertama DECKGL_BASE_MAP (superset_config, bisa server ubin lokal)."""
    from flask import current_app
    peta = current_app.config.get("DECKGL_BASE_MAP") or []
    return peta[0][0] if peta else "https://tile.openstreetmap.org/{z}/{x}/{y}.png"


# --- Simpan & buka ----------------------------------------------------------------------------
def simpan(t, lembar: Lembar, chart_id: int | None = None) -> dict:
    """Simpan sebagai chart Superset (baru, atau perbarui chart milik sendiri)."""
    from superset import db, security_manager
    from superset.commands.chart.create import CreateChartCommand
    from superset.models.slice import Slice

    from sps_studio import ramalan

    viz, params = ke_superset(t, lembar)
    judul = (lembar.judul or f"{ATURAN_TANDA[lembar.tanda]['label']} {t.table_name}")[:250]
    if not security_manager.can_access("can_write", "Chart"):
        return {"disimpan": False, "url": alat.explore_url(t.id, params),
                "catatan": "Anda belum punya izin menyimpan chart. Buka tautan untuk melihat di Explore."}
    sumber_id, tabel_ramalan, catatan = t.id, None, ""
    if lembar.pakai_analitik and lembar.analitik_per_warna:
        catatan = "Analitik per Warna hanya tampil di Studio; chart tersimpan berisi data aslinya."
    elif lembar.pakai_analitik and any(lembar.analitik.get(k) not in (0, False, None) for k in ANALITIK_SERI):
        # Superset tidak punya ramalan Holt-Winters: hasil disimpan sebagai dataset di ALDx Engine
        sumber_id, tabel_ramalan, seri = ramalan.siapkan(t, lembar, chart_id)
        from superset.connectors.sqla.models import SqlaTable
        params = ramalan.params_chart(lembar, db.session.query(SqlaTable).get(sumber_id), seri)
        viz = params["viz_type"]
        params["sps_studio_sidik"] = sidik(params)
        catatan = "Ramalan disimpan di ALDx Engine dan diperbarui otomatis tiap hari."
    elif lembar.analitik.get("anomali"):
        catatan = "Tanda anomali hanya tampil di Studio Visual."
    if chart_id:
        chart = db.session.query(Slice).get(int(chart_id))
        if chart is None:
            raise alat.InputSalah("Chart tidak ditemukan.")
        security_manager.raise_for_ownership(chart)           # hanya pemilik / Admin
        chart.slice_name, chart.viz_type, chart.params = judul, viz, json.dumps(params)
        chart.datasource_id, chart.query_context = sumber_id, None
        db.session.commit()
    else:
        chart = CreateChartCommand({"slice_name": judul, "viz_type": viz, "params": json.dumps(params),
                                    "datasource_id": sumber_id, "datasource_type": "table"}).run()
    if tabel_ramalan:
        from flask import g
        ramalan.catat(chart.id, t.id, sumber_id, tabel_ramalan, lembar, g.user.username)
    return {"disimpan": True, "id": chart.id, "judul": judul, "url": f"/explore/?slice_id={chart.id}",
            "catatan": catatan}


PESAN_KONVERSI = ("Chart ini dibuat di editor lanjutan dan dibuka sebagai lembar kerja. Simpan membangun ulang chart "
                  "dengan pengaturan Studio (format rinci dari Explore bisa berubah); Simpan baru = chart terpisah.")
PESAN_BERUBAH = "Chart ini diubah di Mode lanjutan; lembar kerja dibangun ulang dari versi terbarunya."
PESAN_BASI = ("Chart ini diubah di Mode lanjutan dengan pengaturan yang tidak bisa ditampilkan Studio. Yang tampil adalah "
              "versi Studio terakhir: Simpan akan menimpa perubahan dari Mode lanjutan (pakai Simpan baru agar aman).")


def buka(chart_id: int) -> dict:
    """Chart -> lembar kerja. Chart Studio: spesifikasinya (dibangun ulang bila diubah di Mode lanjutan). Chart lain:
    dikonversi (sps_studio/konversi.py); yang tidak bisa -> InputSalah 'tidak dibuat di Studio' (dibuka di Explore)."""
    from superset import db, security_manager
    from superset.models.slice import Slice

    from sps_studio import konversi

    chart = db.session.query(Slice).get(int(chart_id))
    if chart is None or not security_manager.can_access_chart(chart):
        raise alat.IzinDitolak("Chart tidak ditemukan atau tidak boleh Anda buka.")
    params = json.loads(chart.params or "{}")
    spec = params.get("sps_studio")
    dasar = {"chart_id": chart.id, "judul": chart.slice_name}
    if spec:
        tersimpan = params.get("sps_studio_sidik")
        if not tersimpan or tersimpan == sidik(params):  # tanpa sidik = disimpan versi lama: anggap utuh
            return {**spec, **dasar}
        try:                                       # diubah di Explore: pakai versi terbaru bila terwakili
            return {**konversi.spec(chart, params), **dasar, "catatan": PESAN_BERUBAH}
        except konversi.TakBisa:
            return {**spec, **dasar, "catatan": PESAN_BASI, "basi": True}
    try:
        return {**konversi.spec(chart, params), **dasar, "catatan": PESAN_KONVERSI, "dikonversi": True}
    except konversi.TakBisa as e:
        raise alat.InputSalah(f"Chart ini tidak dibuat di Studio dan belum bisa dibuka sebagai lembar kerja ({e}); "
                              "buka lewat Mode lanjutan.") from None


def daftar() -> list[dict]:
    """SEMUA chart yang boleh dibuka user (terbaru dulu): Studio Visual = satu tempat membangun & mencari chart.

    studio=True  -> dibuka sebagai lembar kerja (spesifikasi di params.sps_studio)
    studio=False -> chart dari editor lanjutan / impor / AI jenis dasar: dibuka di Mode lanjutan (Explore)
    """
    from superset import db, security_manager
    from superset.models.slice import Slice
    from sps_ai.wawasan import JENIS
    from sps_studio import konversi

    rows = db.session.query(Slice).order_by(Slice.changed_on.desc()).limit(400).all()
    hasil = []
    for c in rows:
        if not security_manager.can_access_chart(c):
            continue
        try:
            params = json.loads(c.params or "{}")
        except ValueError:
            params = {}
        spec = params.get("sps_studio") or {}
        hasil.append({"id": c.id, "judul": c.slice_name, "tanda": spec.get("tanda") or konversi.VIZ_KE_TANDA.get(c.viz_type),
                      "studio": bool(spec) or konversi.bisa_cepat(c.viz_type, params),
                      "jenis": JENIS.get(c.viz_type, c.viz_type), "dataset_id": spec.get("dataset_id") or c.datasource_id,
                      "spec": spec, "diubah": c.changed_on.isoformat(sep=" ", timespec="minutes") if c.changed_on else ""})
        if len(hasil) >= 300:
            break
    return hasil
