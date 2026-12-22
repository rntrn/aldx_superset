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

## Tindak lanjut (2026.12.19.29)

| Temuan | Hasil |
|---|---|
| 1 Batang Studio Bebas | Diperbaiki; lebar batang 154, 71, 38, 32, 26 piksel sesuai nilainya |
| 2 Usulan AI lama | Usulan cepat tampil dalam 0,1 detik; hasil AI menyusul bila model menjawab |
| 3 ald lambat | Tidak bisa diperbaiki di aplikasi (perangkat keras) |
| 4 dan 5 Pesan akses | Diperbaiki; menu tanpa izin menampilkan pesan 403 |
| 6 Menu Asisten untuk Gamma | Disembunyikan |
| 7 Data latihan | Script memberi peringatan |

Sudah diuji sesudahnya: peran Analis, Superadmin, dan Gamma di 31 halaman tanpa galat JavaScript; tampilan ponsel 390 piksel untuk Studio Bebas, Studio, Susun dashboard, Ruang Kerja, dan halaman penolakan (tidak ada luapan).

### Temuan baru: model AI lokal

Model bawaan (qwen 9B) sedang tidak dimuat di LM Studio; yang dimuat gemma 12B. Pada mesin ini gemma 12B gagal dengan "kehabisan memori" atau tidak selesai dalam 4 menit. Muat qwen 9B di LM Studio agar ald bisa dipakai.

## Belum diuji

- Isi jawaban ald per halaman (terhalang model di atas).
- Pengiriman email Langganan dan Peringatan, SSO dan LDAP (tidak dikonfigurasi di mesin ini).
- Penjelajahan hanya membuka halaman; tidak semua tombol di tiap halaman diklik.
