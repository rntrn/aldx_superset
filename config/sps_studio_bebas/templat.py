"""4 template kanvas. Semua objek bisa digeser, diubah ukuran, atau dihapus bebas setelah dimuat."""

from __future__ import annotations

TEMPLAT = {
    "laporan": ("Laporan Bersih", "Judul, tiga angka, grafik garis & batang", "biru", "terang"),
    "esai":    ("Esai Data", "Judul besar, narasi, grafik di tengah", "senja", "terang"),
    "peta":    ("Peta Utama", "Peta besar dengan angka dan tren di sampingnya", "samudra", "gelap"),
    "poster":  ("Poster Arkade", "Warna berani, angka besar, kartu pilihan", "arkade", "gelap"),
}


# Data CONTOH (bukan data nyata) untuk variabel hidup "wilayah"; diganti pengguna di panel Variabel hidup.
VARIABEL_CONTOH = {"nama": "wilayah", "label": "Wilayah", "aktif": 0, "data": [
    {"n": "Jawa", "porsi": 48, "total": 4.8, "tumbuh": 12, "seri": [30, 34, 33, 40, 44, 48]},
    {"n": "Sumatera", "porsi": 22, "total": 2.2, "tumbuh": 7, "seri": [20, 19, 22, 21, 23, 22]},
    {"n": "Kalimantan", "porsi": 12, "total": 1.2, "tumbuh": 15, "seri": [7, 8, 9, 10, 11, 12]},
    {"n": "Sulawesi", "porsi": 10, "total": 1.0, "tumbuh": 9, "seri": [8, 8, 9, 9, 10, 10]},
    {"n": "Timur", "porsi": 8, "total": 0.8, "tumbuh": 21, "seri": [3, 4, 5, 6, 7, 8]}]}
NAMA_WILAYAH = [d["n"] for d in VARIABEL_CONTOH["data"]]


def _o(i, jenis, x, y, w, h, **p):
    return {"id": i, "jenis": jenis, "x": x, "y": y, "w": w, "h": h, "z": 1, **p}


def _judul(i, x, y, w, h, teks="Penjualan Nusantara 2026 · {nama}"):
    return _o(i, "teks", x, y, w, h, teks=teks, peran="judul")


def _kpi(i, x, y, w, h, judul, nilai, ket):
    return _o(i, "kpi", x, y, w, h, judul=judul, nilai=nilai, ket=ket)


def _narasi(i, x, y, w, h):
    return _o(i, "teks", x, y, w, h, peran="isi",
              teks="{nama} menyumbang {porsi}% penjualan dan tumbuh {tumbuh}% dibanding tahun lalu. {tempo}")


def objek_templat(kunci: str) -> list[dict]:
    if kunci == "poster":
        return [_judul("a", 30, 24, 840, 110), _o("b", "filter", 30, 150, 540, 160, judul="Pilih wilayah",
                                                  pilihan=NAMA_WILAYAH, ikat=True),
                _kpi("c", 590, 150, 280, 100, "Penjualan {nama}", "Rp {total} M", "dari Rp 10,0 M nasional"),
                _o("d", "chart", 30, 326, 540, 200, judul="Tren bulanan · {nama}", bentuk="garis", ikat=True),
                _o("f", "chart", 590, 270, 280, 256, judul="Perbandingan wilayah", bentuk="batang", ikat=True),
                _narasi("g", 30, 538, 840, 52)]
    if kunci == "peta":
        return [_judul("a", 30, 20, 840, 66), _o("b", "peta", 30, 96, 520, 410, judul="Peta kepulauan", ikat=True),
                _kpi("c", 570, 96, 300, 96, "Penjualan {nama}", "Rp {total} M", "dari Rp 10,0 M nasional"),
                _kpi("d", 570, 204, 300, 96, "Pertumbuhan {nama}", "+{tumbuh}%", "dibanding tahun lalu"),
                _o("e", "chart", 570, 312, 300, 194, judul="Tren bulanan · {nama}", bentuk="garis", ikat=True),
                _narasi("g", 30, 520, 840, 62)]
    if kunci == "esai":
        return [_judul("a", 60, 24, 780, 96), _narasi("g", 60, 128, 780, 74),
                _o("e", "chart", 60, 214, 520, 262, judul="Tren bulanan · {nama}", bentuk="garis", ikat=True),
                _o("f", "chart", 600, 214, 240, 262, judul="Perbandingan wilayah", bentuk="batang", ikat=True),
                _kpi("c", 60, 490, 240, 92, "Porsi {nama}", "{porsi}%", "dari seluruh penjualan"),
                _o("d", "filter", 316, 490, 524, 92, judul="Wilayah", pilihan=NAMA_WILAYAH, ikat=True)]
    return [_judul("a", 30, 20, 840, 66), _kpi("c", 30, 98, 270, 92, "Penjualan {nama}", "Rp {total} M", "dari Rp 10,0 M nasional"),
            _kpi("d", 315, 98, 270, 92, "Pertumbuhan {nama}", "+{tumbuh}%", "dibanding tahun lalu"),
            _kpi("h", 600, 98, 270, 92, "Porsi {nama}", "{porsi}%", "dari seluruh penjualan"),
            _o("e", "chart", 30, 204, 420, 300, judul="Tren bulanan · {nama}", bentuk="garis", ikat=True),
            _o("f", "chart", 465, 204, 405, 300, judul="Perbandingan wilayah", bentuk="batang", ikat=True),
            _narasi("g", 30, 518, 840, 64)]


def buat(kunci: str, nama: str = "") -> dict:
    """Kanvas lengkap dari template (sudah dibersihkan)."""
    from sps_studio_bebas import model
    if kunci not in TEMPLAT:
        raise model.DataSalah("Template tidak dikenal.")
    _, _, suasana, varian = TEMPLAT[kunci]
    return model.bersihkan({"nama": nama or TEMPLAT[kunci][0], "templat": kunci,
                            "tema": {"suasana": suasana, "varian": varian}, "objek": objek_templat(kunci),
                            "variabel": VARIABEL_CONTOH})
