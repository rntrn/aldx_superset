# 52 · Lembar kerja sisa (satu halaman)

Semua yang bisa dikerjakan dari sisi kode sudah selesai (versi 2026.12.19.100). Butir di bawah hanya bisa ditutup orang atau perangkat lain.
Urutan = urutan yang disarankan. "Bukti" = apa yang dilampirkan supaya butir dianggap lulus (blueprint, bab "Kapan ALDx boleh disebut terbaik").

| # | Butir | Siapa | Langkah singkat | Bukti | Ukuran |
|---|---|---|---|---|---|
| 1 | Salin kunci cadangan | Pemilik, 5 menit | Salin folder `D:\ALDX-cadangan\KUNCI-RAHASIA` ke flash drive; simpan di tempat terpisah dari laptop | Pemilik menyatakan sudah | 9 |
| 2 | Cadangan harian otomatis | Pemilik (Administrator) | PowerShell sebagai Administrator: `scripts\jadwal-cadangan.ps1`; cek Task Scheduler esok hari | Berkas cadangan baru bertanggal | 9 |
| 3 | Daftarkan ekstrak nyata | Pemilik data | Kelola › Ekstrak: daftarkan 1 tabel nyata mode Penuh dan 1 inkremental; biarkan jalan 7 hari | Baris sumber = baris ekstrak (halaman Ekstrak) | 2 |
| 4 | Audit keamanan pihak luar | Pimpinan menunjuk pemeriksa | Beri `docs/27` + akses server uji; pemeriksa mengisi kolom Hasil | Laporan tanpa temuan Kritis/Tinggi | 3, 4 |
| 5 | Uji pengguna baru | Fasilitator + 10 orang | Pakai `docs/pengujian/lembar-uji.xlsx`; ukur waktu chart pertama | 8 dari 10 di bawah 10 menit | 6 |
| 6 | Uji analis vs alat BI lain | Fasilitator + 5 analis | Dashboard yang sama di ALDx dan alat pembanding; catat waktu | Selisih waktu < 25% | 7 |
| 7 | Skor jawaban AI | Pemilik: model lebih kuat | Sambungkan model yang lebih kuat di Pusat Kendali › AI; jalankan `config/sps_ai/uji_mutu.py <user> 0 <model>` | 80 dari 100 benar | 8 |
| 8 | Uji beban 300 pengguna | Pemilik: mesin server | Ulangi uji beban di server produksi (bukan laptop) | p95 < 5 dtk, gagal < 1% | 5 |
| 9 | Pemakaian rutin | Pemilik | Tiga dashboard resmi dipakai 30 hari; 50 pengguna aktif mingguan 3 bulan | Catatan penggunaan | 10 |
| 10 | Uji pulih server | Admin | Ikuti `docs/16`: pindah ke mesin kedua dengan `scripts\siapkan-pindah.ps1`; catat waktu | < 4 jam, dua kali setahun | 9 |
| 11 | Pemasang bertanda tangan + komputer bersih/Ubuntu | Pemilik: sertifikat tanda tangan kode | Beli sertifikat; tanda tangani installer; pasang di PC bersih dan Ubuntu | Pemasangan berhasil tanpa peringatan | — |
| 12 | Uji kontrak dari ALDs, ALDm, Alira | Pengembang tiap aplikasi | Jalankan `docs/kontrak/sambungan-aldx.json` dari masing-masing repo | Uji hijau di 3 repo | — |
| 13 | Alamat repo intranet | Pemilik | Konfirmasi URL di chat; baru setelah itu repo dipindah | URL tertulis | — |
| 14 | ALDm di ponsel, NVDA | Penguji dengan perangkat | Jalankan panduan di `docs/pengujian` | Lembar uji terisi | — |

Catatan: audit (butir 4) dan uji pemakai (5, 6) wajib sebelum ALDx boleh disebut "paling cocok untuk portal data internal"; sembilan dari sepuluh ukuran harus terpenuhi, termasuk nomor 1-4.
