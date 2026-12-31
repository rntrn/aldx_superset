# 54. Dukungan resmi dan kesiapan sertifikasi

Dokumen ini menyiapkan **bahan** untuk dukungan resmi dan sertifikasi. Penunjukan tim dukungan, penandatanganan SLA, dan sertifikat
dari lembaga penilai tetap keputusan organisasi Anda; yang di sini hanya apa yang bisa disiapkan dari sisi aplikasi.

## 1. Kanal dan tingkat keparahan (templat SLA)
Isi kolom kuning sesuai kesepakatan organisasi.

| Tingkat | Contoh | Respons pertama | Target pemulihan |
|---|---|---|---|
| 1 Kritis | Aplikasi tidak bisa dibuka untuk semua pengguna; data salah tampil | *…jam* | *…jam* |
| 2 Tinggi | Satu fitur utama gagal; kinerja turun tajam | *…jam kerja* | *…hari kerja* |
| 3 Sedang | Fitur sekunder bermasalah, ada jalan keluar | *…hari kerja* | *…hari kerja* |
| 4 Rendah | Pertanyaan, saran, perbaikan tampilan | *…hari kerja* | rilis berikutnya |

Alur eskalasi: pengguna → admin ALDx kantor → tim dukungan → pengembang. Catat nomor tiket, versi ALDx (halaman Tentang atau `scripts\versi.ps1`),
langkah mengulang masalah, dan **paket dukungan** (bagian 2).

## 2. Paket diagnosis dan SBOM
- `scripts\paket-dukungan.ps1`: zip berisi versi, status kontainer, log terakhir yang sandinya disamarkan, dan nama variabel konfigurasi (tanpa nilai).
  Tidak memuat `.env`, kunci, isi database, atau data pengguna. Periksa isinya sebelum dikirim.
- `scripts\buat-sbom.ps1`: daftar bahan perangkat lunak (CycloneDX) ke `laporan\sbom-<versi>.cdx.json`, untuk pemeriksaan kerentanan dan audit pihak ketiga.

## 3. Kebijakan pembaruan
- Nomor versi `tahun.bulan.hari.urut`; tiap rilis punya catatan di dokumen 31 dan, bila mengubah data, jalur turun versi di dokumen 16.
- Pembaruan keamanan: periksa SBOM tiap bulan dan setelah ada pengumuman kerentanan pada pustaka yang dipakai; pasang lewat prosedur dokumen 16, uji dengan `sps_uji.py`.
- Cadangan terenkripsi sebelum tiap pembaruan (dokumen 35 dan `scripts\cadangkan.ps1`).

## 4. Peta bukti kontrol (bahan audit)
Peta ini menunjuk fitur dan dokumen yang bisa dijadikan bukti. Kecocokan penuh tetap dinilai auditor.

| Kebutuhan | Bukti di ALDx |
|---|---|
| Kendali akses, hak paling kecil (ISO 27001 A.5.15, A.8.2) | Peran dan menu per level (dok. 14, 33); aplikasi berjalan sebagai non-root |
| Autentikasi kuat (A.8.5) | Dua langkah, sandi kuat, kunci dikelola (dok. 14); HTTPS bawaan |
| Pencatatan (A.8.15) | Catatan audit berantai terverifikasi (catatan versi, dok. 31) |
| Cadangan (A.8.13) | Cadangan terenkripsi dan jadwal (dok. 03, `scripts\cadangkan.ps1`) |
| Kerentanan teknis (A.8.8) | SBOM, pemindai, uji otomatis `sps_uji.py` |
| Pelindungan data pribadi (UU PDP) | Kolom pribadi disamarkan, pengiriman ke model AI luar dibatasi (dok. 10, 14, 27) |
| Pengujian keamanan aplikasi (OWASP ASVS) | Uji otomatis untuk CSRF, XSS, hak akses per baris; hasil audit 12 peran di `laporan\` |

## 5. Langkah menuju sertifikasi
1. Tetapkan ruang lingkup (mis. ISO/IEC 27001 untuk layanan ALDx) dan pemilik risiko di organisasi.
2. Lengkapi kebijakan dan prosedur tertulis yang tidak bisa dibuat aplikasi (SLA, rencana kelangsungan, pelatihan).
3. Kumpulkan bukti dari tabel bagian 4 dan hasil audit terbaru.
4. Pilih lembaga penilai terakreditasi; mintalah penilaian tahap 1 (kesiapan) lebih dulu.

Status: **bahan disiapkan; penetapan tim dukungan, SLA bertanda tangan, dan sertifikat menunggu keputusan organisasi dan lembaga penilai.**
