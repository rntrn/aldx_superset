# 38 · Analisis Menu: Tumpang Tindih & Pengalaman per Tingkat Pengguna

Untuk analis sistem dan programmer. Dasarnya: daftar menu aplikasi (`NAV`) dan uji jalan di browser pada
22 Desember 2026. **Belum ada data pemakaian nyata**, jadi "jarang dipakai" di sini adalah perkiraan dari kemiripan
fungsi; pastikan dengan Jejak audit setelah dipakai beberapa minggu sebelum menyembunyikan menu.

## 1. Menu yang tumpang tindih

| Kelompok | Menu | Bedanya | Usul | Prioritas |
|---|---|---|---|---|
| Menyiapkan data | Persiapan data (Alur klasik, Kanvas graf), Kueri Visual, SQL Lab | cara menyusun beda, hasilnya sama-sama dataset | Kanvas graf jadi bawaan; Alur klasik dijadikan "mode sederhana" atau dipensiunkan; Kueri Visual fokus "lihat cepat" | Tinggi |
| Mencari data | Dataset, Katalog data, Jejak data | daftar yang sama dilihat dari tiga sisi | satu menu **Dataset** dengan tab *Daftar · Katalog · Jejak* | Tinggi |
| Tampilan dashboard | Susun dashboard, Studio Bebas | grid vs kanvas bebas | pertahankan, tapi jelaskan di layar pilihan: "rapi otomatis" atau "desain bebas" | Sedang |
| Melihat dashboard | Daftar dashboard, Ruang Kerja, Beranda | Ruang Kerja = pilihan dashboard baca-saja | Ruang Kerja jadi "Favorit saya" di Beranda | Sedang |
| Otomatis | Auto chart & dashboard, ald | ald sekarang bisa membuat dashboard dari kalimat | menu Auto chart tetap untuk memilih saran satu-satu; turunkan posisinya | Rendah |
| Kirim otomatis | Langganan laporan, Peringatan data | jadwal vs syarat angka | satu menu **Kirim otomatis**; sembunyikan bila email belum disetel | Sedang |
| Kueri lama | Kueri tersimpan, Riwayat kueri | disimpan vs semua | satu menu dengan dua tab | Rendah |
| Administrasi | Pusat Kendali, Asisten AI, Jejak audit, Hubungkan data, Ekstrak | empat yang lain sebenarnya tab Pusat Kendali | biarkan pintasannya, tapi judul halaman harus sama dengan nama menunya | Rendah |
| Hak akses | Pengguna, Role, Hak akses data, Lihat sebagai, Pusat Kendali › Hak akses | tersebar di lima tempat | satu halaman "Akses" berurutan: Pengguna → Role → Batas baris → Uji | Sedang |

**Perkiraan jarang dipakai:** Sematkan, Berkas .ald/.aldx, Moderasi ulasan, Riwayat kueri, Peringatan data,
Kesehatan kueri (hanya saat ada keluhan).

## 2. Dilihat sebagai pengguna, dari nol sampai jago IT

| Tingkat | Yang ingin dilakukan | Yang membingungkan | Yang sudah membantu | Yang masih perlu |
|---|---|---|---|---|
| **0 · Baru sekali** | "lihat penjualan" | banyak menu, istilah *dataset*, *metrik* | Beranda, petunjuk `?`, ald memahami bahasa santai | halaman pertama cukup tiga tombol: *Lihat · Buat · Tanya* |
| **1 · Pembaca** | menyaring, mencetak | tombol corong, telusur, dan ekspor hanya ikon | ald *"ringkas"*, *"cetak"* | label teks pada ikon bilah atas |
| **2 · Pembuat laporan** | chart dan dashboard | beda Susun dashboard vs Studio Bebas | rekomendasi jenis chart, dashboard dari kalimat | layar pilihan saat membuat dashboard baru |
| **3 · Pengolah data** | gabung dan bersihkan | empat alat untuk hal mirip | kanvas graf kini menyisipkan node otomatis | satu pintu "Siapkan data" |
| **4 · IT / Superadmin** | pasang, amankan, tuning | pengaturan tersebar di tab dan menu | installer, Pusat Kendali, rekomendasi batas | daftar periksa setelah pasang dengan status hijau/merah |

## 3. Hasil uji Kanvas graf (22 Desember 2026)

| Temuan | Keadaan |
|---|---|
| Node baru menjadi cabang gantung, pengguna harus menarik garis sendiri | **diperbaiki**: disisipkan sebelum Hasil; Sumber baru mengisi sisi kanan Gabung/Union |
| Di ponsel kanvas tinggal selebar 36 piksel | **diperbaiki**: panel ditumpuk |
| Tanggal tampil sebagai "Tue, 01 Jul 2025 00:00:00 GMT" | **diperbaiki**: 2025-07-01 |
| Alur gabung dua sumber sampai tersimpan jadi dataset | lolos, tanpa galat JavaScript |
| Menarik garis antar-node dengan mouse, Zona, Union, Pivot, Unpivot di browser | belum diuji ulang di browser (logikanya tercakup uji otomatis) |

## 4. Kemampuan ald: batasnya

Permintaan berpola (analisa, buat dashboard, omzet, saran jualan, cetak, cari, buka menu, riwayat) dijawab tanpa
model. Selebihnya memakai model AI: dengan model lokal tanpa GPU bisa lebih dari satu menit dan kadang tidak selesai.
Agar benar-benar leluasa untuk pertanyaan bebas, pakai model cloud atau server ber-GPU.
