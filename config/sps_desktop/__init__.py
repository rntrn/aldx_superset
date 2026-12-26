"""Sambungan ALDs (aplikasi desktop) ke ALDx.

    Pendaftaran   ALDs mengirim profil (tanpa sandi) -> menunggu
    Persetujuan   Admin membuka /desktop/, memilih pengguna ALDx, lalu Setujui / Tolak / Cabut
    Unggah        ALDs mengirim .aldx dengan token -> diimpor SEBAGAI pengguna ALDx itu (izin & RLS berlaku)

Server hanya menyimpan hash kunci dan token. Protokol: docs ALDs, 03-kontrak-terbit.md bagian 5.
"""


def daftarkan(app) -> None:
    from superset.extensions import csrf

    from sps_desktop import live, tampilan          # live menambah rute ke blueprint yang sama
    app.register_blueprint(tampilan.bp)
    # Dipanggil aplikasi desktop (bukan browser): pengamannya token, bukan cookie, jadi tanpa CSRF.
    for nama in ("api_daftar", "api_putus", "api_terbit", "api_dibuka", *live.CSRF_BEBAS):
        csrf.exempt(app.view_functions[f"sps_desktop.{nama}"])
