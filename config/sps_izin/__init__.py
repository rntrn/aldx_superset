"""Izin unduh dan akses data: data hanya beredar di dalam ALDx, kecuali diizinkan.

    Melihat, mengolah, membagikan, menayangkan   semua pengguna (sesuai RLS dan akses dataset)
    Mengunduh data (CSV, Excel, salin, kirim)    Admin, atau yang diberi izin "data"
    Mengunduh tampilan (gambar, PDF, PPT, .ald)  Admin, atau yang diberi izin "tampilan"
    Yang memberi izin                            Admin dan peran "Pengatur Data" (/izin/)

Penjagaan di server ada di SpsSecurityManager (izin Superset) dan di tiap endpoint unduh ALDx.
Batasnya: apa yang tampil di layar tetap bisa difoto atau disalin tangan.
"""


def daftarkan(app) -> None:
    from sps_izin import tampilan
    app.register_blueprint(tampilan.bp)
