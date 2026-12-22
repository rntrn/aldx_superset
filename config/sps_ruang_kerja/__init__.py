"""ALDx Ruang Kerja — ruang kerja kurasi (baca-saja) + Mode Aplikasi, di atas dashboard yang sudah ada.

Halaman: /ruang-kerja/          (menu "Ruang Kerja", grup Dashboard & Story)
         /ruang-kerja/a/<id>    sebuah ruang kerja (baca-saja: dashboard + catatan, TANPA editor Studio)
         /ruang-kerja/aplikasi/<dashboard_id>        formulir "Jalankan sebagai Aplikasi"

Keduanya HANYA membaca dashboard yang sudah ada: tidak pernah mengubah Studio/Studio Bebas/dashboard.

    Ruang kerja kurasi   kumpulan dashboard (sudah ada) + catatan pengantar (markdown), untuk audiens
                         non-teknis. Pemilik dashboard membuatnya dari halaman dashboard ("+ Ruang Kerja").
    Mode Aplikasi        pemilik dashboard menentukan 1+ "Parameter Aplikasi" (dropdown/tanggal/teks),
                         dipetakan ke filter native yang SUDAH ADA di dashboard itu. Tautan terpisah
                         merender dashboard dengan filter terkunci sesuai formulir sederhana yang diisi
                         penonton — tanpa akses Studio/editor sama sekali.

Izin (K4): default TIDAK publik. Pemilik mengisi peran/pengguna yang boleh akses (akses.py, FAB role &
username biasa — bukan sistem izin baru). Ini TAMBAHAN di atas hak akses dashboard Superset yang sudah
ada (security_manager.can_access_dashboard): penonton tetap harus lolos KEDUANYA, jadi fitur ini tidak
pernah memberi akses ke dashboard yang sebetulnya tidak boleh dibuka penonton itu.

Struktur:
    akses.py       cek peran/pengguna boleh lihat (dipakai ruang kerja & mode aplikasi)
    model.py       bentuk & pembersihan masukan RuangKerja dan ParameterAplikasi
    simpanan.py    tabel sps_ruang_kerja (metadb, ikut cadangan) + CRUD
    aplikasi.py    tabel sps_parameter_aplikasi + render dashboard dengan filter terkunci
    tampilan.py    halaman & API /ruang-kerja/
    halaman.html   ruang kerja: daftar, buat, baca-saja
    aplikasi.html  mode aplikasi: formulir pengaturan (pemilik) & formulir penonton
    static/        gaya & logika browser
"""


def daftarkan(app) -> None:
    from sps_ruang_kerja.tampilan import daftarkan as _daftarkan
    _daftarkan(app)
