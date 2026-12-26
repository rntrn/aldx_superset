"""Kiriman data: persetujuan unggahan (bawah -> atas), pengiriman ke pengguna (atas -> bawah), pelacakan,
dan Mode rahasia.

    data.py       tabel, antrean persetujuan, pemberian akses, catatan dibuka/diunduh
    jalur.py      pintu unggahan (web, ALDs/ALDm, SwarmAI) dan hook pelacakan
    tampilan.py   halaman /kiriman/ dan API-nya
    rahasia.js    pencegah salin/cetak + tanda air (hanya saat Mode rahasia aktif)
"""


def daftarkan(app) -> None:
    from superset.extensions import csrf

    from sps_kiriman import jalur, tampilan
    app.register_blueprint(tampilan.bp)
    for nama in ("robots",):
        csrf.exempt(app.view_functions[f"sps_kiriman.{nama}"])
    jalur.pasang(app)
