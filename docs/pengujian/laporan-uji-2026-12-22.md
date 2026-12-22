# Laporan uji menyeluruh ALDx, 22 Desember 2026

Versi yang diuji: 2026.12.19.28, instalasi lokal dengan data latihan.

## Ringkasan

| Uji | Hasil |
|---|---|
| Uji otomatis (`config/sps_uji.py`) | 124 dari 124 lulus |
| Uji tampilan (`tests/e2e/uji_tampilan.py`) | 15 dari 16 lulus |
| Penjelajahan 31 halaman sebagai Admin, Pengguna, Gamma | tidak ada galat JavaScript |

Aplikasi layak dipakai. Ada satu bug tampilan yang ditemukan dan sudah diperbaiki, serta beberapa hal yang perlu dirapikan.

## Cakupan uji tampilan yang lulus

Login dan Beranda, Studio Visual, dashboard, Panduan, Pusat Kendali, tampilan terang dan gelap, Studio Bebas, kanvas alur data (profil kolom, zona, status node, node SQL, Coba Prediksi), Katalog data, Ruang Kerja, Mode Aplikasi.

## Temuan

| No | Temuan | Dampak | Status / usulan |
|---|---|---|---|
| 1 | Batang "Perbandingan wilayah" di Studio Bebas sama panjang (kelas CSS bentrok dengan bilah judul) | Sedang | Sudah diperbaiki |
| 2 | "AI Direktur Kreatif" tidak memberi usulan dalam 30 detik dengan model lokal | Sedang | Tampilkan usulan bawaan dulu, susulkan hasil AI; atau pakai GPU / model cloud |
| 3 | ald dengan model lokal menjawab 1,5 sampai 2,5 menit | Sedang | Batas perangkat keras (sekitar 3 token per detik) |
| 4 | Alamat `/users/` dan `/roles/` dibuka tanpa hak: isi halaman kosong | Rendah | Tampilkan halaman 403 seperti menu lain |
| 5 | SQL Lab, Langganan, Peringatan, RLS, Riwayat kueri tanpa hak: dialihkan ke Beranda tanpa penjelasan | Rendah | Tampilkan pesan "tidak tersedia untuk akun Anda" |
| 6 | Akun yang hanya punya role Gamma melihat menu Asisten, tetapi halamannya menolak | Rendah | Sembunyikan menu bila izin tidak lengkap |
| 7 | Script data latihan memberi akses dataset latihan ke semua pengguna role Gamma | Perlu diketahui | Jangan pasang data latihan di server produksi |

## Peran dan menu

- Admin: 31 halaman terbuka. Moderasi ulasan menolak (403) karena khusus Superadmin, sesuai rancangan.
- Pengguna dan Gamma: halaman Kelola, Hubungkan data, Ekstrak, Sematkan, dan Kueri Visual ditolak.

## Belum diuji

- Kualitas jawaban ald di tiap halaman (baru Studio Visual yang dicocokkan dengan data).
- Peran Analis dan Superadmin lewat tampilan.
- Tampilan ponsel untuk halaman yang baru diubah.
- Pengiriman email Langganan dan Peringatan, SSO dan LDAP (tidak dikonfigurasi di mesin ini).
- Penjelajahan hanya membuka halaman; tidak semua tombol di tiap halaman diklik.

## Urutan perbaikan yang disarankan

1. Temuan 4 dan 5 (pesan akses), kecil.
2. Temuan 6, kecil.
3. Temuan 2, sedang.
4. Sisa rencana Fase 3 menurut jadwal (target 26 Maret 2027).
