"""ALDx Studio Bebas — editor dashboard & story bebas (kanvas objek, seret & ubah ukuran) ala Tableau.

Halaman: /studio-bebas/   (menu "Studio Bebas", grup Dashboard & Story)

Paket 1 (fondasi): model data kanvas, simpan/muat, seret + ubah ukuran + inspektur, 4 template + tema.
Belum ada: variabel hidup, AI Direktur Kreatif, Story, Bagikan (paket berikutnya).

Modul ini sengaja terpisah dari sps_studio (editor chart/dashboard berbasis grid Superset).

Struktur:
    model.py      bentuk kanvas & objek, validasi/pembersihan (tanpa Superset: bisa diuji sendiri)
    tema.py       palet & varian tema (terang/gelap/kontras)
    templat.py    4 template: Laporan Bersih, Esai Data, Peta Utama, Poster Arkade
    simpanan.py   tabel sps_kanvas (metadb, ikut cadangan) + hak akses pemilik/Admin
    tampilan.py   halaman & API /studio-bebas/
    halaman.html  markup + gaya;  static/studio-bebas.js  logika browser
"""


def daftarkan(app) -> None:
    from sps_studio_bebas.tampilan import daftarkan as _daftarkan
    _daftarkan(app)
