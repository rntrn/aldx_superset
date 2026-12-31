# 31 · Catatan Versi

Daftar perubahan per rilis, terbaru di atas. Setiap rilis punya bagian **Perlu dilakukan setelah memperbarui** untuk
ketiga cara memasang ([29 §1](29-versi-pembaruan-hapus-total.md)).

> **Untuk pengembang:** setiap pembaruan aplikasi, naikkan `VERSI` di `config/sps_versi_aplikasi.py` (format `YYYY.MM.DD`,
> rilis kedua di hari yang sama `YYYY.MM.DD.2`; dipakai halaman login, Beranda, dan pengecekan *Pembaruan tersedia*) dan tambahkan
> baris di rilis teratas. Setelah masuk cabang `main`, GitHub Actions membangun dan menerbitkan `ALDx-Setup.exe`,
> `ALDx-Setup-Offline.exe` dan `ALDx-HapusTotal.exe` ke Releases; build ditolak bila kode berubah tetapi `VERSI` tidak ([29 §1](29-versi-pembaruan-hapus-total.md)).

---

## 2026.12.19.105 · Rilis: visual kustom, gambar dan sekuens, ARIMA musiman penuh, bahan dukungan
- **Visual kustom** (Studio Visual, jenis chart baru, kini 33 jenis): templat JSON opsi ECharts dengan tanda data (`$kategori`, `$nilai1`, …), enam templat bawaan (mawar, radar, corong, garis tangga, gelembung, pengukur). Pustaka di `/studio/visual-kustom`: tambah, hapus, unduh dan impor berkas .json untuk berbagi antarpengguna. Templat hanya data (tanpa kode); teks dengan "<", tautan, atau "javascript:" ditolak. Di Superset tersimpan sebagai tabel.
- **Analisis gambar dan sekuens** (`/ml/media`, tautan "Gambar & sekuens" di Lab ML): ciri gambar (ukuran, warna dominan, kecerahan, kontras, ketajaman), gambar hampir kembar, dan pengelompokan; sekuens DNA/RNA/protein (komposisi, GC, balik-komplemen, terjemahan, ORF, cari motif, massa dan GRAVY protein). Diproses di memori, tidak disimpan.
- **ARIMA musiman penuh** di Lab ML: SARIMA(p,d,q)(P,D,Q)m dengan suku AR dan MA musiman, dipilih dengan AIC.
- **Bahan dukungan dan sertifikasi** (dokumen 54): templat tingkat dukungan, peta bukti kontrol, `scripts\paket-dukungan.ps1` (paket diagnosis tanpa sandi/data), `scripts\buat-sbom.ps1` (daftar bahan perangkat lunak). Penunjukan tim dukungan, SLA, dan sertifikat sendiri tetap keputusan organisasi dan lembaga penilai.

## 2026.12.19.104 · Laporan paginasi dan ARIMA penuh
- **Laporan paginasi** (Studio Visual, tautan "Laporan paginasi" di kepala halaman, alamat `/studio/laporan`): pilih dataset dan kolom, arah kertas A4 (tegak atau mendatar), jumlah baris per halaman, dan kolom pemecah halaman. Tabel panjang dipecah menjadi halaman dengan judul, tanggal, nomor "Halaman X dari Y", kepala kolom di tiap halaman, subtotal per kelompok, dan total keseluruhan di halaman terakhir. Cetak atau simpan sebagai PDF lewat dialog cetak browser. Paling banyak 5.000 baris. Hak akses data sama dengan Studio.
- **Lab ML, deret waktu kini ARIMA(p,d,q) penuh**: banyaknya selisih dipilih otomatis, orde AR dan MA (masing-masing sampai 3) dipilih dengan AIC, ramalan 12 titik dengan pita 95%, dan uji Ljung-Box pada sisa model. Selisih musiman (periode 4, 7, 12, 24, atau 52) dikenali otomatis dari pola autokorelasi; suku AR/MA musiman menyusul di versi .105.

## 2026.12.19.103 · Lima chart baru dan sisa kotak analisis Lab ML
- Studio Visual: **Gantt** (tugas, mulai, selesai, kelompok), **Bullet** (capaian vs target), **Kalender-panas** (nilai per hari), **Kandelstik** (buka-tutup-rendah-tinggi), dan **Koordinat paralel**. Kini 32 jenis. Gantt, Bullet, Kalender-panas, dan Koordinat paralel tersimpan sebagai chart Superset asli; Kandelstik tersimpan sebagai tabel (Superset tidak punya jenis kandelstik). Bullet di Superset hanya menerima target berupa angka tetap, jadi nilai target saat chart disimpan yang dicatat.
- Lab ML, Jelajahi data kini 14 cara: tambahan **violin**, **mosaik dan sieve** (uji khi-kuadrat), **dendrogram**, **pengaruh fitur setara nomogram**, **sentimen teks** (kamus kata sederhana), dan **deret waktu AR(p) dengan ramalan 12 titik**.
- Lab ML, evaluasi: **kurva lift** dan **kurva kalibrasi** (target dua kategori), **bagi acak berulang** (10 atau 20 kali) dan **leave-one-out** di kotak Bagi latih/uji.
- Belum ada: analisis gambar.

## 2026.12.19.102 · Chart Kombinasi dan kotak analisis Lab ML
- Studio Visual: jenis baru **Kombinasi (batang + garis)** dengan dua sumbu nilai: ukuran pertama batang di kiri, ukuran kedua garis di kanan. Tersimpan sebagai chart Superset "mixed_timeseries" (bisa dibuka di Explore dan dipasang di dashboard). Kini 27 jenis; jenis baru Histogram (kolom angka dikelompokkan ke 10 rentang, tersimpan sebagai histogram Superset).
- Lab ML: kotak baru **Jelajahi data** dengan delapan cara: proyeksi PCA, t-SNE, dan MDS (titik 2D diwarnai menurut target), matriks korelasi, peringkat fitur terhadap target (informasi bersama), aturan asosiasi (jika-maka dengan dukungan, keyakinan, lift), distribusi (histogram), dan topik teks (kata terbanyak + tema LDA).
- Lab ML: pilihan **Setel otomatis** di kotak Model (kisi kecil, validasi silang 3 lipat, hasil menampilkan setelan terbaik), dan **aturan jika-maka pohon keputusan** pada hasil model Pohon.
- Galeri contoh bertambah menjadi 46 alur. Uji otomatis bertambah dua.

## 2026.12.19.101 · Kontainer tanpa root dan panduan pasang manual
- Redis, antrean, PostgreSQL, ClickHouse, dan gateway nginx kini dijalankan sebagai pengguna biasa (bukan root) dengan `cap_drop: ALL` dan `no-new-privileges`; gateway memakai sistem berkas hanya-baca dengan tmpfs. Pengecualian disengaja: pelari Lab ML (tanpa jaringan, menurunkan hak skrip ke nobody).
- Baru: `scripts/pasang-linux.sh` (pemasang satu-jalan Linux + Docker Engine) dan `docs/53-pasang-manual-lengkap.md` (installer, skrip, langkah manual, pengaturan, cadangan, pemecahan masalah). Lembar kerja sisa: `docs/52-lembar-kerja-sisa.md`.

## 2026.12.19.100 · Set bisa diklik di Studio (V09)
- Di dialog Filter sebuah dimensi ada tombol "Simpan sebagai set…" (menyimpan nilai yang dicentang) dan pilihan "Pakai set…" (mencentang nilai milik set tersimpan untuk kolom yang sama). Set yang sama dipakai ulang di chart lain.

## 2026.12.19.99 · Rantai persiapan berurutan menurut ketergantungan (W32/D13)
- Saat rantai ekstrak dibuat, langkah diurutkan otomatis: ekstrak yang hasilnya menjadi sumber ekstrak lain (dataset sumbernya, atau SQL dataset sumber yang menyebut tabelnya) dijalankan lebih dulu; yang tidak saling bergantung menjaga urutan awal; ketergantungan melingkar ditolak. "Persiapan data" = dataset hasil alur Studio yang diekstrak; gagal di satu langkah = sisanya dilewati (sudah ada).

## 2026.12.19.98 · Audit .97: batas ukuran unggah batas wilayah
- Unggahan batas wilayah di atas 12 MB ditolak (413) sebelum dibaca ke memori. Audit 12 peran versi .97 ada di `laporan/audit12-2026-12-30.md`.

## 2026.12.19.97 · Rapikan kode
- Tiga catatan pyflakes lama dirapikan (f-string tanpa isi, dua variabel tak terpakai); peta kabupaten memakai zoom 1.

## 2026.12.19.96 · V10: batas wilayah sendiri
- Halaman **Batas wilayah** (`/studio/batas`): unggah GeoJSON (Polygon/MultiPolygon, WGS84, maks. 8 MB, 3.000 wilayah). Pilih properti nama; hanya properti itu yang disimpan, koordinat dibulatkan 4 desimal, nama ganda atau koordinat di luar bumi (mis. UTM) ditolak. Jenis chart baru **Peta batas sendiri** di Studio dengan pilihan batas di panel kanan. Hapus hanya oleh pemilik/Admin; unggah dan hapus tercatat di audit.
- Klik-uji browser (akun uji, kini nonaktif lagi): unggah GeoJSON lewat formulir berhasil, peta batas sendiri tergambar dengan pencocokan nama tanpa memandang huruf besar-kecil, peta kabupaten tergambar (zoom 1 agar Papua tidak terpotong).
- **Jadikan dashboard** di Studio Bebas kini bertanya dulu bila kanvas dibuka dari dashboard: OK menimpa, Batal membuat dashboard baru.

## 2026.12.19.95 · V10: Peta kabupaten/kota
- Jenis chart baru **Peta kabupaten/kota** di Studio (519 kabupaten/kota, batas lokal tanpa internet). Nama dicocokkan tanpa awalan "Kab."/"Kabupaten"; kota memakai "Kota …". Yang tak dikenali dihitung dan disebut di catatan chart. Di Superset chart ini disimpan sebagai tabel (Superset bawaan hanya punya peta provinsi).
- Data batas: geoBoundaries IDN ADM2 (sumber BPS, WFP, OCHA; lisensi CC BY 3.0 IGO, tahun 2020), disederhanakan dua desimal (~1 km). Lihat `docs/17`. Batas wilayah buatan sendiri belum ada.
- Klik-uji di browser (akun uji sementara, kini nonaktif): V07 **Jadikan dashboard** dan **Buka dashboard di kanvas** berjalan; panel parameter terpasang di dashboard dan penggeser membuka dashboard dengan `?uji_klik=75`; peta kabupaten tergambar dan memberi warna pada wilayah yang cocok. Catatan: Jadikan dashboard pada dashboard yang dibuka dari kanvas MENIMPA dashboard itu (tata letaknya bisa berubah sedikit).

## 2026.12.19.94 · Gateway punya healthcheck dan batas memori
- Kontainer `sps_gateway` kini punya pemeriksaan kesehatan (permintaan ke `/health`) dan batas memori 256 MB, seperti kontainer lain. Perlu dilakukan setelah memperbarui: `docker compose up -d gateway`.

## 2026.12.19.93 · Tombol panel parameter di halaman Metrik resmi
- `/metrik/` punya bagian **Parameter dashboard**: pilih dashboard, isi parameter (nama, label, rentang, langkah, nilai awal), lalu **Simpan parameter**, **Pasang panel di dashboard** atau **Cabut panel**. Belum dilihat/diklik di browser.
- Audit 12 mode keji: gateway tidak lagi membocorkan versi nginx (`server_tokens off`).

## 2026.12.19.92 · Panel parameter di dashboard
- `POST /metrik/api/panel-parameter/<id>` memasang kotak teks di bagian atas dashboard dengan tautan ke penggeser parameter (`DELETE` mencabutnya); idempoten, hanya pemilik/Admin, ditolak bila dashboard belum punya parameter. Bukan geser langsung di dalam dashboard: Superset tidak menyediakan tempat bagi komponen buatan sendiri. Tampilannya belum dilihat di layar.

## 2026.12.19.91 · Aturan mutu data juga untuk ekstrak inkremental (W22)
- Ekstrak **inkremental** kini bisa diberi aturan mutu: baris baru dari rentang yang diambil ditampung, diperiksa, yang melanggar masuk karantina, yang lolos digabung. Karantina lama di luar rentang tetap, bagian rentang diganti. Melebihi batas = tabel lama utuh. Jumlah `masuk = keluar + ditolak` dihitung atas seluruh tabel.
- Pencocokan hari Minggu memperhitungkan baris karantina.

## 2026.12.19.90 · Tombol V07 di Studio Bebas, uji AI dengan qwen
- Studio Bebas kini punya tombol **Jadikan dashboard** (melaporkan elemen yang tidak ikut) dan pilihan **Buka dashboard di kanvas…**. Sintaks JS diperiksa; belum dicoba dengan klik di browser.
- Uji mutu AI bisa memilih model (`uji_mutu.py <pengguna> <jumlah|0> <id model>`). Qwen3.5-9b termuat tanpa masalah (14 detik) dan memanggil alat data: 1 dari 3 soal benar, 2 melewati batas 5 menit per soal. Uji penuh 100 soal dijalankan terpisah (sekitar beberapa jam).

## 2026.12.19.89 · V07: satu penyusun dashboard, skor uji AI
- **Satu penyusun** (V07, W27): kanvas bebas dan grid kini berbagi satu model dashboard. `POST /studio-bebas/api/jadikan-dashboard` mengubah kanvas
  (objek berkoordinat) menjadi dashboard lewat penyusun grid; `GET /studio-bebas/api/dari-dashboard/<id>` membuka dashboard di kanvas. Angka isi manual,
  filter/chart contoh, garis, dan kotak terkunci tidak punya padanan: dilaporkan di `catatan`, tidak dibuang diam-diam. Belum ada tombol di layar.
- **Uji mutu AI** (I04): soal kini diberi awalan nama dataset. Diukur dengan model lokal yang ada (LM Studio): gemma-4-e4b menjawab 0 dari 10 soal
  contoh (tidak memanggil alat data); gemma-4-12b membuat Docker restart karena memori, qwen3.5-9b gagal dimuat. Skor 80/100 BELUM tercapai.

## 2026.12.19.88 · Halaman Set/jejak kolom/keluar-masuk, pantau mutu model, paket pindah server
- Halaman **Metrik resmi** (`/metrik/`) kini memuat: daftar dan form **Set**, **Jejak kolom** per dataset, dan **Keluar-masuk data** (Admin).
- **Pantau mutu model** (W41): tiap latih ulang hasil ML tersimpan mencatat akurasi/R2; bila turun lebih dari 0,05 dari catatan sebelumnya, tercatat di audit dan ringkasan hasil diawali PERINGATAN.
- **Paket pindah server** (W40): `scripts\siapkan-pindah.ps1` + panduan di docs/16. Belum diukur di mesin kedua.
- Cadangan terenkripsi: kunci `server\kunci-cadangan.key` kini dikecualikan git dan disalin ke folder terpisah di luar proyek.

## 2026.12.19.87 · Tahap 3: Set, parameter dashboard, rantai ekstrak, jejak kolom, keluar-masuk data
- **Set** (V09, W30): daftar nilai bernama untuk satu kolom (`/metrik/api/set`); filter Studio `{"field": "kd_cabang", "op": "IN", "nilai": {"set": "nama"}}`
  memakainya, jadi satu set dipakai di banyak chart/dashboard. Belum ada antarmuka klik di Studio; peta kabupaten/kota (V10) belum.
- **Parameter dashboard** (V05): `/metrik/api/parameter/<dashboard>` menyimpan parameter (minimum, maksimum, langkah, nilai) dan membentuk alamat
  `?nama=nilai` yang dibatasi ke rentangnya; dibaca `{{ url_param('nama') }}` di dataset virtual. Belum ada panel penggeser di halaman dashboard.
- **Mode Halus** (V08, W31): kini mencakup `big_number` bertren; 12 jenis chart (angka, angka bertren, pie, treemap, peta negara, sebar peta, garis, area,
  batang, sebar, mulus, tangga).
- **Rantai ekstrak** (D13, W32): ekstrak disegarkan berurutan, terjadwal harian/mingguan lewat penjadwal ekstrak; satu gagal, sisanya dilewati dan dicatat
  (`/metrik/api/rantai`, Admin). Hanya ekstrak; langkah persiapan data (alur v2) belum.
- **Jejak kolom** (D12, W34): `/metrik/api/jejak-kolom/<dataset>` per kolom: chart, dashboard, aturan baris, samaran. **Keluar-masuk data** (K12):
  `/metrik/api/keluar-masuk` (Admin) dari audit: berkas, ALDs/ALDm/Alira, kiriman, data.
- W33 (evaluasi model, random forest dan gradient boosting) ternyata sudah ada di kanvas ML: presisi, recall, F1, AUC, ROC, validasi silang.

**Perlu dilakukan setelah memperbarui:** restart `sps_superset` dan `sps_superset_worker`/`beat`.

## 2026.12.19.86 · Temuan audit 12: batas permintaan umum
- Uji beban 60 pengguna serentak ke satu alamat: bawaan Superset (50 permintaan/detik per alamat IP) menolak 40–65% permintaan dengan 429.
  Kantor yang keluar lewat satu alamat (NAT/proxy) akan terkena. Batas umum kini 300/detik (`SPS_BATAS_PERMINTAAN` di `.env` untuk mengubah);
  login tetap punya batas sendiri. Setelah perubahan: 300 dari 300 permintaan sukses, p95 0,7–1,4 detik.

**Perlu dilakukan setelah memperbarui:** restart `sps_superset`.

## 2026.12.19.85 · Permintaan sisi server dari ALDs
- **Terbitan stabil** (W23): ALDs mengirim `X-ALDs-Terbitan: <id stabil 8-64 huruf/angka/-_>` pada `/desktop/api/terbit`; terbit ulang dengan id
  yang sama mengganti chart/dashboard lama milik pengunggah (jawaban memuat `diperbarui`), bukan menggandakan. Dataset tidak dihapus.
  Impor yang ditahan menunggu persetujuan belum memakai jalur ini.
- **`GET /desktop/api/metrik`**: metrik resmi (nama, rumus, versi, pemilik) dan dataset resmi yang boleh dibaca akun yang dipautkan.
- **`GET /desktop/api/versi`**: versi terpasang, versi terbaru, `ada_pembaruan` untuk pemberitahuan di ALDs/ALDm.
- Jawaban ambil data sudah dikirim langsung sebagai badan HTTP (tanpa berkas sementara di server); `X-ALDs-Terpotong`/`X-ALDs-Total-Baris` memenuhi S10.
- Belum: uji terbit 23 jenis chart ke server uji terpisah (W10) dan penggantian isi untuk impor yang menunggu persetujuan.

**Perlu dilakukan setelah memperbarui:** restart `sps_superset`.

## 2026.12.19.84 · Lingkungan Produksi, uji mutu AI, kalkulasi bertingkat di Studio

- **Lingkungan** (W25): isi `SPS_LINGKUNGAN=produksi` (atau `uji`) di `.env`. Di Produksi, impor paket .ald/.aldx SEMUA orang, termasuk
  Admin, menunggu persetujuan orang lain (pengaju tidak bisa menyetujui sendiri); jalur pindah dashboard: ekspor di Uji, unggah di Produksi,
  setujui di halaman Kiriman. Belum: tanda tangan installer (butuh sertifikat dari pemilik).
- **Uji mutu jawaban AI** (I04, W27): `config/sps_ai/uji_mutu.py` menyusun 100 pertanyaan berkunci data (90 angka, 10 tak terjawab) dan
  menilai jawaban AI; lulus bila 80 dari 100. Jalankan: `docker exec sps_superset python /app/pythonpath/sps_ai/uji_mutu.py <username>`.
  Skor sebenarnya BELUM diukur (butuh model AI yang menyala).
- **Studio**: baris *Tetap* di rak (total per kelompok yang tidak ikut filter), tersimpan di lembar. Belum diuji lewat layar.
- Belum: parameter dashboard yang bisa digeser pembaca (V05) dan penyatuan penyusun dashboard (V07).

**Perlu dilakukan setelah memperbarui:** restart `sps_superset`; muat ulang halaman Studio.

## 2026.12.19.83 · Tema Kaca Kebijakan (mode gelap)

- Mode gelap (menu akun › Tampilan) memakai gaya gelap-kaca: latar `#060810` dengan semburat aksen; kartu, panel, dialog, dan menu
  berlatar kaca + blur; judul kolom tabel kapital kecil. Mode terang tetap bawaan. Palet chart Tinta & Sakura tidak berubah.
  Bila sistem meminta `prefers-reduced-transparency`, blur dimatikan. Teks redup `#8B93A7` di atas kaca gelap berkontras 5,6:1 (lulus AA).
  Gaya terinspirasi koleksi dasbor karya George Railean; bukan salinan.

**Perlu dilakukan setelah memperbarui:** tidak ada tindakan khusus (muat ulang halaman).

## 2026.12.19.82 · Kontrak sambungan untuk Alira (W26) dan kalkulasi bertingkat (W20)

- **Kalkulasi bertingkat** (setara LOD, V03): kunci `bertingkat` pada spesifikasi lembar Studio menghitung agregat per kelompok
  yang tidak ikut filter lembar (atau ikut bila `ikut_filter`), mis. total per cabang di samping tiap baris cabang × saluran. Dihitung di
  database dengan aturan baris berlaku; 24 soal diuji cocok dengan hitungan mandiri. Belum ada antarmukanya di kanvas dan parameter
  dashboard (V05) belum dikerjakan.

- **Kontrak sambungan** `docs/kontrak/sambungan-aldx.json` dipakai bersama ALDx, ALDs, ALDm, dan Alira; ada ujinya di sps_uji.
- Aplikasi pendamping menyebut namanya saat meminta sambungan (`aplikasi`: ALDs, ALDm, atau Alira), tercatat di daftar dan audit (X1).
- Pengambilan data memberi kepala `X-ALDs-Total-Baris` (jumlah sebenarnya saat terpotong, X2), `X-ALDs-Diperbarui` (waktu data diperbarui, X3),
  dan pengambilan bertahap `?awal=&jumlah=` dengan `X-ALDs-Ada-Lagi` (X5).
- Jawaban kueri live memberi `terpotong` dan `batas` bila hasil berhenti di batas baris (X4); ini juga memperbaiki ALDs.
- Belum: menjalankan uji kontrak dari repo ALDs, ALDm, dan Alira (dipasang di masing-masing repo).

**Perlu dilakukan setelah memperbarui:** tidak ada tindakan khusus.

## 2026.12.19.81 · Tahap 2: jejak audit berantai, penguncian login yang adil

**Keamanan**
- **Jejak audit berantai HMAC** (S17): tiap baris `sps_audit` memuat HMAC yang mengikat baris sebelumnya; baris yang diubah,
  disisipkan, atau dihapus ditemukan oleh pemeriksa (butir "Jejak audit utuh" di Kesiapan produksi). Tiap hari kepala rantai
  disalin ke `server/audit-salinan/kepala.jsonl` (ikut ke `-Salin` cadangan) sehingga baris AKHIR yang dihapus pun ketahuan.
  Pencatatan yang gagal tidak lagi hanya masuk log: dicatat di `gagal.log` dan memunculkan peringatan di Kesiapan produksi.
- **Penguncian login per akun dan alamat** (S20): salah sandi dari satu alamat hanya mengunci akun untuk alamat itu; alamat yang
  pernah berhasil masuk (60 hari) tidak ikut terkunci oleh serangan dari tempat lain; jawaban diperlambat 1, 2, lalu 4 detik
  mulai salah ke-3; serangan dari banyak alamat dicatat dan muncul di Kesiapan produksi (butir "Tidak ada serangan sandi").

- **Dataset dan metrik resmi** (D10, D11): halaman *Metrik resmi* (`/metrik/`, menu Telusuri). Metrik resmi punya pemilik, versi, dan
  riwayat; mengubah rumus atau menghapusnya lewat jalan apa pun otomatis ditolak dan menjadi usulan dengan angka sebelum dan sesudah;
  pemilik (atau Admin lain, bukan pengusul) menyetujui, yang menaikkan versi. Dataset resmi bertanda *Resmi* di Katalog.
- **Aturan mutu data dan karantina** (D08): tombol *Mutu* di Pusat Kendali › Ekstrak (mode Penuh). Aturan `tidak_kosong`, `unik`,
  `rentang`, `daftar`, `pola`; baris yang melanggar masuk ke tabel `<ekstrak>__ditolak` dan tidak ikut ke hasil. Bila yang ditolak
  melebihi batas (bawaan 1%), penyegaran gagal dan hasil lama tetap dipakai. Selalu berlaku: masuk = keluar + ditolak + disaring.
  Ekstrak inkremental belum diperiksa aturan mutu.
- **Kolom pribadi disamarkan menurut peran** (K09): di halaman Akses, Admin menandai kolom `samar` (****1234) atau `sembunyi`
  dan menyebut peran yang boleh melihat isi asli. Samarannya dihitung di database, jadi nilai asli tidak sampai ke peramban,
  cache, ekspor, maupun AI. SQL Lab membaca tabel langsung; jangan beri SQL Lab ke peran yang hanya boleh melihat samaran.
- **Dataset baru mewarisi aturan baris** (S18): dataset baru (termasuk dataset virtual) dari tabel yang sudah beraturan baris
  otomatis masuk ke aturan yang sama, kecuali klausa aturan menyebut kolom yang tidak ada di dataset baru.

**Perlu dilakukan setelah memperbarui**
- Restart `sps_superset` (kolom `rantai` dan tabel baru dibuat otomatis). Baris audit lama tetap ada dan ditandai "belum berantai".

## 2026.12.19.80 · Tahap 1: antrean terpisah, TLS ke sumber data, privasi AI

**Keamanan dan keandalan**
- **Redis antrean terpisah** (`sps_antrean`): tugas ekstrak, laporan, dan ML tidak lagi ikut terbuang bila cache penuh.
  Cache tetap membuang kunci lama (allkeys-lru); antrean tidak pernah (noeviction) dan disimpan ke disk. Node tambahan
  memakai port 6380 milik node utama (`gabung-node.ps1` mengisinya).
- **TLS ke sumber data**: formulir koneksi PostgreSQL, MySQL, SQL Server, Oracle, dan Redshift punya satu pilihan
  "Sambungan terenkripsi (TLS), sertifikat server diperiksa", menyala bawaannya, dengan berkas CA opsional. Redshift
  tidak lagi memakai `prefer`. Koneksi yang sudah tersimpan tidak berubah.
- **Privasi AI saat pindah model**: percakapan yang dilanjutkan ke model cloud tanpa izin data tidak membawa angka dari
  jawaban sebelumnya; jawaban berangka diganti keterangan.

- **Cadangan terenkripsi**: `scripts\cadangkan.ps1` kini menyimpan cadangan sebagai `.enc` (AES-256 + tanda HMAC) dengan
  kunci `server\kunci-cadangan.key` yang dibuat otomatis dan tidak ikut disalin ke NAS. Pulih dan uji pulih membuka `.enc`
  sendiri. Cadangan polos lama tetap bisa dipulihkan.

- **Alur klasik dibuka di kanvas** (D09): tombol "Buka di kanvas" di Persiapan data mengubah langkah klasik menjadi graf dengan
  urutan yang sama. Menu lama belum dihapus; penggabungan menu menunggu pengamatan pemakaian empat minggu dari Jejak audit.
- **Pencocokan jumlah baris** (D06): setiap ekstrak yang berhasil membandingkan jumlah baris sumber dengan ekstrak; halaman
  Ekstrak menunjukkan "cocok" atau "beda N baris", dan label data di bilah atas dashboard menjadi "Data: … · jumlah cocok/beda"
  serta menguning bila beda atau lewat jadwal (V12).
- **Halaman Akses** (`/akses/`, menu Kelola, khusus Admin): satu halaman berisi dataset berkolom wilayah/pribadi beserta aturan
  barisnya dan jumlah pembaca, daftar pengguna (peran, masuk terakhir, sandi sementara/bawaan), dan status dua langkah.
- **Verifikasi dua langkah untuk Admin** (TOTP, aplikasi autentikator apa pun): pengaturan Keamanan › "Verifikasi dua langkah
  untuk Admin" (bawaan mati). Admin yang masuk dengan sandi diminta kode sekali per sesi, mendaftar sendiri saat pertama,
  mendapat 8 kode cadangan sekali pakai. SSO dan passkey tidak diminta lagi. Lupa perangkat:
  `docker exec sps_superset python /app/pythonpath/sps_dua_langkah.py reset <username>`.
- **Jalur produksi Linux** dinyatakan di panduan (README, docs/02, docs/46) beserta syarat lisensi Docker Desktop untuk
  instansi pemerintah dan perusahaan besar.
- **Pemindai kerentanan** (Trivy) berjalan pada setiap rilis; laporan `laporan-pindai.txt` terlampir di rilis. Rilis bisa
  dihentikan oleh temuan KRITIS yang sudah punya perbaikan bila variabel repo `PINDAI_GAGALKAN=1`.

**Perlu dilakukan setelah memperbarui**
- Jalankan `scripts\terapkan-server.ps1` agar container `sps_antrean` menyala.
- Setelah cadangan pertama, **salin `server\kunci-cadangan.key` ke tempat lain yang aman**. Tanpa kunci itu cadangan terenkripsi
  tidak bisa dipulihkan.

---

## 2026.12.19.79 · Halaman Kesiapan produksi

**Baru**
- **Kelola › Kesiapan produksi** (khusus Admin), halaman pertama di Kelola. Satu kalimat menjawab "bolehkah server ini
  dipakai untuk data asli?", diikuti butir yang diperiksa otomatis dari keadaan server: HTTPS, akun bersandi bawaan,
  sandi sementara yang belum diganti, dataset per wilayah tanpa aturan baris, cadangan, kunci rahasia, batas login,
  ekstrak yang gagal atau macet, dan layanan latar. Tiap butir yang belum beres menyebut akibat dan tautan perbaikan.
  Tombol **Unduh laporan** menyimpan hasil pemeriksaan.

---

## 2026.12.19.78 · Peringatan sebelum mengirim dataset tanpa aturan baris

**Keamanan**
- Mengirim dashboard, chart, atau dataset yang datanya belum dicakup aturan baris (RLS) kini menampilkan peringatan:
  berapa orang dan berapa baris yang akan terbaca. Pengirim memilih **Buat aturan**, **Batal**, atau **Tetap kirim**
  dengan menulis alasan. Alasan dan nama dataset tercatat di jejak audit ("Kirim ... tanpa aturan baris").
- Dataset baru tertutup bagi selain pemilik, Admin, dan role Penyusun Data sampai diberi hak (role Pengguna dan Analis
  tidak memegang akses semua dataset). Kini dijaga oleh uji otomatis agar tidak berubah tanpa disadari.

---

## 2026.12.19.77 · Studio: "% dari total" kini dari seluruh data

**Diperbaiki**
- Pada chart Studio yang dibatasi (mis. 5 teratas), "% dari total" sebelumnya membagi dengan jumlah baris yang tampil,
  sehingga cabang terbesar dari 20 cabang tampil 20,41% padahal sebenarnya 5,52%, dan lima cabang berjumlah 100%.
  Kini pembaginya jumlah **seluruh data** (filter tetap berlaku; Top N tidak), dan layar menyebutkannya.

**Baru**
- Pilihan **% dari yang tampil** untuk perilaku lama, dan **% dari total (seluruh data)** sebagai bawaan.

---

## 2026.12.19.76 · HTTPS bawaan, sandi sementara acak, alamat IP audit yang benar

**Keamanan**
- Pemasangan baru memakai **HTTPS secara bawaan** (kotak Pakai HTTPS tercentang; `.env.example` berisi `SPS_HTTPS=1`).
  Pemasangan yang sudah ada tidak diubah.
- Akun tambahan dengan password dikosongkan tidak lagi memakai `P@ssw0rd`. Installer membuat **sandi sementara acak**
  (14 karakter) yang tampil sekali di layar akhir, dan pemilik akun **dipaksa menggantinya saat masuk pertama**.
  Akun lama yang masih memakai `P@ssw0rd` tidak dipaksa (agar alur kerja yang sudah ada tidak terputus); daftarnya
  akan tampil sebagai peringatan di halaman Kesiapan produksi.
- Alamat IP di jejak audit kini diambil dari sambungan yang sebenarnya, bukan dari header `X-Forwarded-For` yang bisa
  dipalsukan pengirim.

**Perlu dilakukan setelah memperbarui**
- Ganti sandi akun yang masih memakai `P@ssw0rd` (Info pengguna > Ganti sandi).

---

## 2026.12.19.75 · Ekstrak macet pulih sendiri; berkas .aldx jahat ditolak

**Diperbaiki**
- Ekstrak yang terputus di tengah jalan (server mati, worker dimatikan paksa) tidak lagi macet selamanya berstatus
  "berjalan". Selama berjalan, ekstrak mencatat tanda hidup tiap 30 detik. Tanpa tanda hidup 5 menit, tabel sementara
  dibuang, data lama tetap dipakai, dan penyegaran diulang 10 menit kemudian. Terputus 3 kali berturut-turut: status
  **gagal** dan perlu diperiksa. Dua pekerja tidak bisa mengerjakan ekstrak yang sama.
- Tombol **Segarkan** tidak lagi menolak ekstrak yang prosesnya sudah mati.
- Berkas `.ald` / `.aldx` dengan pengaturan kunci yang tidak wajar ditolak sebelum kunci dihitung. Sebelumnya berkas
  sekecil 250 byte bisa membuat server memakai memori berGB dan mematikan proses web.
- Hasil tersimpan Lab ML yang prosesnya terputus ditandai gagal setelah 3,5 jam, tidak berstatus "jalan" selamanya.

**Perlu dilakukan setelah memperbarui**
- Tidak ada. Ekstrak yang sedang macet dipulihkan otomatis dalam 5 menit.

---

## 2026.12.19.74 · Ekstrak inkremental tidak lagi melewatkan baris

**Diperbaiki**
- Ekstrak inkremental dengan kolom yang nilainya bisa sama (tanggal, bulan, periode) tidak lagi kehilangan baris susulan.
  Sebelumnya hanya baris dengan nilai lebih besar dari nilai terakhir yang diambil, sehingga baris yang masuk belakangan
  dengan tanggal yang sama tidak pernah terambil dan tidak ada tanda masalah.
- Kini beberapa hari terakhir diambil ulang dan **menggantikan** barisnya di ekstrak. Data susulan dan koreksi ikut masuk.
  Jumlah baris rentang dicocokkan dengan sumber; bila beda, ekstrak tidak diubah dan statusnya gagal.
- Tiap Minggu jumlah seluruh baris dicocokkan dengan sumber; bila beda, ekstrak diambil penuh.
- Ekstrak inkremental dengan kolom tanggal pada sumber PostgreSQL gagal menulis batas tanggalnya ("No literal value renderer"). Kini batas tanggal ditulis sesuai sintaks tiap database.

**Baru**
- Kolom **Ambil ulang mundur (hari)** pada ekstrak inkremental, bawaan 3 hari.
- Uji emas `tests/emas/uji_s01_inkremental.py` (cetak biru W01).

**Perlu dilakukan setelah memperbarui**
- Ekstrak inkremental yang sudah ada tetap dipakai. Untuk memastikan tidak ada baris yang pernah terlewat, tekan **Penuh**
  sekali pada tiap ekstrak inkremental.

---

## 2026.12.19.73 · Uji sambungan ALDs

**Diperbaiki**
- Uji fungsi "sambungan ALDs" memakai akun sementara; tidak lagi gagal bila akun Admin sedang tersambung ke ALDs.

**Perlu dilakukan setelah memperbarui**
- Tidak ada.

---

## 2026.12.19.72 · Cabut kiriman dan batas percobaan login

**Diperbaiki**
- Mencabut kiriman chart atau dashboard tidak lagi mencabut akses dataset yang diberikan lewat kiriman lain.
- Batas percobaan login per alamat IP kini berlaku di halaman login dan API login; sebelumnya tidak membatasi.
  Hanya percobaan yang gagal yang dihitung.
- Pesan "Forbidden" diganti penjelasan: apa yang kurang dan siapa yang bisa memberikannya.
- Perubahan pengaturan keamanan, termasuk Mode rahasia, kini tercatat di jejak audit.

**Perlu dilakukan setelah memperbarui**
- Bila ada penerima yang kehilangan akses dataset karena pencabutan sebelumnya, kirim ulang dataset itu.

---

## 2026.12.19.71 · Menu Sambungan ALDs dan Lihat sebagai

**Diperbaiki**
- Menu **Kelola › Sambungan ALDs**, **Lihat sebagai…**, dan **Moderasi ulasan** membuka halamannya sendiri, bukan Pusat
  Kendali.

**Baru**
- Halaman Sambungan ALDs memuat petunjuk memercayai sertifikat HTTPS di komputer dan HP.

**Perlu dilakukan setelah memperbarui**
- Tidak ada.

---

## 2026.12.19.70 · Data live untuk ALDs

**Baru**
- ALDs bisa menyusun chart di atas dataset ALDx tanpa mengunduh datanya, lalu meneruskannya menjadi chart dan
  dashboard yang tetap live. Hak dataset, RLS, dan aturan persetujuan berlaku. Lihat
  [48](48-sambungan-aplikasi.md).

**Perlu dilakukan setelah memperbarui**
- Tidak ada.

---

## 2026.12.19.69 · Kiriman data: persetujuan, pengiriman, pelacakan, Mode rahasia

**Baru**
- Menu **Kiriman data**. Unggahan dari ALDs, ALDm, SwarmAI, dan web menunggu persetujuan Admin atau Pengatur Data.
- Riwayat unggahan, dan asal unggahan di **Jejak data**.
- Kirim dashboard, chart, story, atau dataset ke orang atau role; terlacak dibuka dan diunduh; bisa dicabut.
- **Mode rahasia** (bawaan mati): tanda air, cetak dan salin dimatikan, perayap ditolak. Lihat
  [47](47-kiriman-data.md).
- Kontrak sambungan untuk ALDs, ALDm, dan SwarmAI: [48](48-sambungan-aplikasi.md).

**Perlu dilakukan setelah memperbarui**
- Tunjuk **Pengatur Data** di **Kelola › Izin unduh**.
- Unggahan pengguna biasa sekarang **menunggu persetujuan**. Aplikasi pengirim perlu diperbarui agar menampilkan
  status itu; SwarmAI versi lama akan melaporkan galat setelah mengunggah.

---

## 2026.12.19.68 · Beat 1 GB dan jatah server selaras otomatis

**Berubah**
- Jatah memori `beat` (penjadwal) menjadi 1 GB.
- `aldx perbarui` sekarang menghitung ulang jatah CPU/RAM server, sehingga nilai lama di `.env` tidak tertinggal.
- Uji beban juga menguji chart yang belum pernah disimpan (misalnya chart latihan), dengan query susunan.

**Diperbaiki**
- Mode gelap: tombol di kepala dashboard tidak lagi putih polos, dan ikon titik tiga terlihat.

**Perlu dilakukan setelah memperbarui**
- Bila memperbarui dengan `aldx perbarui` atau installer: tidak ada. Bila memakai `git pull` manual, atau pada node
  tambahan: jalankan `scripts\terapkan-server.ps1` (node tambahan: tambahkan `-Tambahan`).

---

## 2026.12.19.67 · Temuan audit 12 peran

**Diperbaiki**
- Uji beban kini menyebut chart mana yang tidak ikut diuji, dan memberi petunjuk bila tidak ada satu pun yang bisa diuji.
- Dokumen ukuran server: jatah memori `beat` yang benar adalah 384 MB.

**Perlu dilakukan setelah memperbarui**
- Bila server dipasang dengan versi lama dan `.env` masih berisi `BEAT_MEM=256m`, jalankan `scripts\terapkan-server.ps1`.

---

## 2026.12.19.66 · Tampilan cerah Tinta & Sakura kembali

**Berubah**
- Warna ungu (manggis) diganti kembali ke **Tinta & Sakura**: putih, hitam, dan pink, berikut logo, ikon, dan palet
  chart sebelumnya. Chart yang sudah berwarna Ruang Nalar dipetakan otomatis ke palet ini.
- Dari identitas rntrn yang tersisa hanya logo perusahaan: "dari rntrn" di login, Beranda, dan sampul dokumentasi.

**Perlu dilakukan setelah memperbarui**
- Tidak ada. Tema yang sudah Anda ubah sendiri tetap seperti semula.

---

## 2026.12.19.65 · Identitas baru "Ruang Nalar"

**Berubah**
- Tampilan bawaan baru: warna manggis, latar daging manggis, mode gelap yang dipilih warnanya satu per satu, warna
  grafik dan status baru, logo ALDx berbentuk lengkung berisi tiga batang, dan "dari rntrn" di login serta Beranda.
- Ikon pintasan komputer dan sampul dokumentasi ikut berganti.
- Tampilan bawaan lama tersedia sebagai preset **Tinta & Sakura**.

**Perlu dilakukan setelah memperbarui**
- Tidak ada. Tema yang sudah Anda ubah sendiri tetap seperti semula; untuk memakai tampilan baru, pilih preset
  *Ruang Nalar* di Pusat Kendali > Identitas & Tema.

---

## 2026.12.19.64 · Lab ML jalan di server kedua

**Diperbaiki**
- Pada pemasangan lebih dari satu server, skrip Lab ML tidak aktif bila permintaan dilayani node tambahan. Node tambahan
  kini menjalankan wadah `sps_ml` sendiri; ukuran log-nya juga dibatasi seperti di node utama.

**Perlu dilakukan setelah memperbarui**
- Hanya bila memakai node tambahan: salin versi baru ke komputer node (tetap pakai `.env` node), lalu jalankan
  `scripts\terapkan-server.ps1 -Tambahan` di sana.

---

## 2026.12.19.63 · Temuan audit 12 peran

**Diperbaiki**
- Permintaan yang sesekali gagal 502 saat banyak pengguna bekerja bersamaan (sambungan lama ke proses web yang sedang
  didaur ulang). Bawaan *Daur ulang proses web* juga dinaikkan dari 1000 ke 10000 permintaan.
- Berkas `.ald`/`.aldx` yang isinya rusak (data bukan Parquet, manifes rusak) kini ditolak dengan pesan yang jelas, bukan
  kesalahan server.

**Perlu dilakukan setelah memperbarui**
- Pemasang: jalankan pembaruan seperti biasa. Bila memasang dari kode, jalankan juga `scripts\terapkan-server.ps1` agar
  pengaturan gateway yang baru dipakai.
- Bila *Daur ulang proses web* pernah disimpan di Pusat Kendali Server, nilainya tidak berubah sendiri.

---

## 2026.12.19.62 · Asisten AI tidak lagi salah menuduh model lambat

**Diperbaiki**
- Saat server sedang dimulai ulang atau sambungan putus sesaat, asisten menunggu dan melanjutkan sendiri
  (sampai ±1 menit). Sebelumnya muncul pesan "model AI terlalu lama" walau modelnya tidak bersalah.
- Permintaan yang sesekali gagal 502 karena sambungan server web ditutup terlalu cepat.

---

## 2026.12.19.61 · Dashboard lebih mulus

**Baru**
- **Dashboard biasa:** saat disaring, angka dan chart lama tetap terlihat memudar sampai yang baru siap (tidak
  lagi kosong), chart muncul halus, dan kartu terangkat saat disentuh.
- **✦ Mode Halus** (tombol di kepala dashboard): filter seketika untuk ukuran jumlah/hitung/terkecil/terbesar,
  angka dan chart bergerak dari nilai lama ke baru, klik irisan/batang/provinsi untuk menyaring, kartu bisa
  diseret dan diubah lebarnya (tersimpan di browser Anda), mode presentasi, dan tema gelap.

**Batasan Mode Halus**
- Jenis chart: angka besar, pie/donat, garis/batang/area/titik, treemap, peta provinsi, peta titik. Jenis lain, atau
  chart dengan persentase kontribusi, rata bergerak, atau pembanding waktu, ditandai "belum didukung".
- Filter yang ada: pilihan nilai. Filter rentang waktu/angka hanya di dashboard biasa.
- Tidak ada unduhan. Hak akses dashboard, dataset, dan per baris sama dengan dashboard biasa.

**Untuk tim TI:** tidak ada perubahan database, API, atau format `.ald`/`.aldx`; ALDs, ALDm, dan SwarmAI tidak
perlu diubah. Tekan `Ctrl + F5` sekali setelah memperbarui.

---

## 2026.12.19.60 · Musik pada video pengenalan

**Baru**
- Video di halaman login diberi musik latar. Video tetap mulai tanpa suara; nyalakan lewat tombol speaker di video.

---

## 2026.12.19.59 · Video pengenalan dan penjelasan fitur

**Baru**
- Halaman **login** memutar video pengenalan ALDx (tanpa suara, bisa dijeda). Berkasnya `branding\pengenalan\aldx-pengenalan.mp4`;
  hapus berkas itu bila tidak ingin ditampilkan. Video tidak muncul bila nama aplikasi sudah diganti.
- **Beranda** memuat bagian *Apa saja yang bisa dilakukan di ALDx*: penjelasan tiap fitur, hanya yang boleh dipakai
  pengguna tersebut.

Video memakai data latihan yang fiktif dan dapat dilihat siapa pun yang membuka halaman login.

---

## 2026.12.19.58 · Label Pie tidak terpotong

**Diperbaiki**
- Chart **Pie** yang disimpan dari Studio atau diunggah dari ALDs tidak lagi menampilkan label terpotong ("Minuman…") di
  dashboard. Persentase kini ada di dalam cincin, nama kategori di legenda atas.

**Perlu dilakukan setelah memperbarui:** chart Pie lama berubah setelah **disimpan ulang** (atau diunggah ulang).

---

## 2026.12.19.57 · Angka gaya Indonesia dan legenda rapi

**Diperbaiki**
- Angka ringkas pada chart dan dashboard tampil **1,5 rb / jt / M / T**, bukan 1.5k / M / B / T.
- Legenda chart batang ber-**Analitik** tidak lagi berawalan "Nilai,".

**Perlu dilakukan setelah memperbarui:** image dibangun ulang (otomatis oleh `scripts\sinkron-laptop.ps1`; bila manual:
`docker compose build superset`). Di browser tekan **Ctrl+F5** sekali agar angka baru terbaca. Chart lama ber-Analitik
perlu **disimpan ulang**.

---

## 2026.12.19.56 · Chart tersimpan sama dengan pratinjau

**Diperbaiki** (ditemukan saat skenario ALDs dijalankan ulang)
- Chart **batang** yang disimpan atau diunggah dari ALDs kini urut *terbesar dulu* seperti pratinjaunya, bukan menurut abjad.
- Batang dengan **Analitik** tersimpan sebagai batang bergaris analitik, bukan berubah menjadi garis. Urutannya tetap
  menurut nama, seperti di Studio.
- **Peta provinsi** pada dashboard kembali bergradasi menurut nilai, bukan warna acak per daerah.
- **Dari ALDx** di ALDs tidak lagi menawarkan dataset bantu `ramalan__…`.

**Perlu dilakukan setelah memperbarui:** chart dan dashboard lama berubah setelah **disimpan ulang** (atau diunggah ulang).

## 2026.12.19.55 · Audit peran dan sambungan ALDs

**Diperbaiki**
- Membuka tautan sematan (`/embedded/…`) tidak lagi mengeluarkan pengguna yang sedang masuk. Rute sematan lama
  `/dashboard/<id>/embedded` yang tidak dipakai kini ditutup.
- Komentar, riwayat versi, dan story pada **dashboard draf** hanya terbuka bagi pemilik dan Admin, sama seperti
  dashboard itu sendiri.
- Sambungan ALDs: **Putuskan** di ALDs kini mencabut sambungan di server; pesan penolakan menyebut token habis
  (30 hari); batas ukuran unggahan berlaku juga untuk kiriman tanpa keterangan panjang.
- Filter dashboard hanya menerima nilai yang ada (ketikan setengah jadi tidak lagi menghasilkan *No data*).
- Daftar izin menampilkan nama akun yang sudah nonaktif; akun latihan `latih_data` juga mendapat peran Analis.
- Modul dan tutorial Level 1–4 diselaraskan dengan hasil gladi di layar (tombol, langkah, kunci jawaban).
- Akses data unggahan milik sendiri tidak berlaku bagi tamu sematan yang namanya sama dengan pengunggah.

**Perlu dilakukan setelah memperbarui:** jalankan `build-dashboards` sekali (filter). Pengguna ALDs memasang ALDs
terbaru agar peringatan data terpotong dan pencabutan otomatis berlaku.

## 2026.12.19.54 · Data unggahan: pengunggah melihat miliknya, chart tren ikut dibagikan, baris kembar utuh

- Pengunggah (ALDs atau berkas `.aldx`) kini melihat data dan chart miliknya tanpa menunggu dibagikan.
- Chart dengan ramalan, tren, atau garis analitik dari data unggahan ikut terbuka bagi role yang menerima datanya.
- Menyalin data (**Dari ALDx**, ekspor `.aldx`, latih dan terapkan model Lab ML) tidak lagi menggabungkan baris yang persis sama.

**Perlu dilakukan setelah memperbarui:** salinan data yang dibuat sebelumnya bisa kurang baris, jadi ambil atau ekspor ulang;
latih ulang model Lab ML bila datanya punya baris kembar. Chart analitik lama dari data unggahan menyesuaikan diri pada
penyegaran malam (pukul 03.00) atau setelah disimpan ulang di Studio.

## 2026.12.19.53 · Latihan diperiksa ulang, presentasi PDF baru

- Latihan yang mengunduh (Level 1 dan 2) menyertakan persiapan izin unduh; kunci Level 5 yang usang diperbarui.
- Modul Level 1, 2, 4, 5 mendapat latihan untuk izin unduh, ALDs, koneksi, dan hak akses.
- PDF presentasi sosialisasi diganti dengan presentasi urut per level.

## 2026.12.19.52 · Bahan pelatihan urut per level akses

- Level: 1 Pengguna, 2 Analis, **3 Pengatur Data (baru)**, 4 Admin data, 5 Admin server. Admin data dan Admin server
  berganti nomor.
- Presentasi, peta menu, peta dokumentasi, dan README mengikuti urutan itu.
- Contoh data baru (target per cabang, gaji fiktif) dan akun latihan per level (`scripts\data-latihan.ps1 -AkunUji`).

## 2026.12.19.51 · Ubah dan hapus koneksi di satu tempat

- **Hubungkan data › Koneksi tersimpan** punya tombol **Ubah** dan **Hapus**; formulir ubah sama dengan formulir tambah.
- Panduan pasang tanpa Docker diperbaiki sesudah diuji di Ubuntu kosong.

## 2026.12.19.50 · Bahan pelatihan baru dan pasang tanpa Docker

- Skenario pelatihan lintas peran (RLS, izin unduh, ALDs) dan presentasi yang bisa disunting.
- Panduan pasang manual di Ubuntu tanpa Docker (belum diuji pada server kosong).
- Nama peran lama di bahan ajar dan tutorial diperbarui.

## 2026.12.19.49 · ALDs mengambil data dari ALDx

- Aplikasi ALDs yang tersambung bisa melihat daftar data yang boleh dibaca akunnya dan menyalinnya (RLS berlaku).
- Menyalin ke laptop perlu izin unduh **data**; setiap pengambilan tercatat.

**Perlu dilakukan setelah memperbarui** — perbarui aplikasi ALDs.

## 2026.12.19.48 · Peran ALDx dan izin unduh

- Peran bawaan Gamma, Alpha, sql_lab diganti **Pengguna**, **Penyusun Data**, **Analis**; anggota dan aksesnya dipindah.
- Peran baru **Pengatur Data** dan menu **Izin unduh**: membawa data atau tampilan keluar perlu izin
  ([45](45-izin-unduh-dan-peran.md)).
- Pengatur Data menentukan siapa boleh melihat data unggahan.

**Perlu dilakukan setelah memperbarui** — sebelum memperbarui, cadangkan database. Sesudahnya: tunjuk Pengatur Data,
dan beri tahu pengguna bahwa unduhan kini perlu izin (selain Admin).

## 2026.12.19.47 · Pengguna ALDs yang disetujui langsung boleh mengunggah

- Menyetujui sambungan memberi akun itu peran **ALDs** (menulis dataset, chart, dan dashboard); peran dicabut saat tidak
  ada lagi komputer yang disetujui. Sebelumnya hanya Admin yang bisa mengunggah data.
- Data unggahan tetap hanya terlihat pengunggah dan Admin.

**Perlu dilakukan setelah memperbarui** — tidak ada. Sambungan yang sudah disetujui sebelumnya: setujui ulang
(cabut, lalu daftar lagi dari ALDs).

## 2026.12.19.46 · Sambungan aplikasi desktop ALDs

- **Baru:** halaman **Kelola › Sambungan ALDs** (`/desktop/`) untuk Admin: menyetujui, menolak, dan mencabut komputer
  yang memakai aplikasi desktop, dengan saran akun yang mirip.
- **Baru:** berkas `.aldx` dari aplikasi desktop menjadi **chart dan dashboard** di ALDx, bukan hanya data.
- Cara pakai: [44 · Sambungan ALDs](44-sambungan-alds.md).

**Perlu dilakukan setelah memperbarui:** nyalakan ulang. Bila selain Admin perlu mengunggah data, tambahkan perannya
di Pusat Kendali › Pengaturan › Berkas (peran yang boleh memuat data).

## 2026.12.19.45 · Pemeriksaan menyeluruh: keamanan, tampilan, ketahanan

- **Keamanan:** impor berkas database diperketat; unduhan CSV/Excel tidak lagi menjalankan teks data sebagai rumus;
  uji model AI ikut kuota per jam; pesan galat server tidak lagi memuat rincian teknis.
- **Ketahanan:** masukan yang rusak dijawab dengan pesan yang jelas, bukan galat server.
- **Tampilan:** tombol **Terapkan** filter di ponsel tidak tertimpa; Riwayat versi dan Tata letak ponsel menampilkan
  pilihan dashboard bila dibuka langsung; petunjuk khusus di Persiapan data; Beranda pengguna biasa lebih rapi;
  tombol dan geseran diberi nama untuk pembaca layar.
- **Operasional:** log container dibatasi 5 × 10 MB; bawaan memori penjadwal 384 MB.

**Perlu dilakukan setelah memperbarui:** nyalakan ulang. Untuk memori penjadwal pada instalasi lama, buka Pusat Kendali
lalu terapkan ulang pengaturan server.

---

## 2026.12.19.44 · Filter global dihapus

- Tombol **corong** dan chip filter global di bilah atas dihapus, begitu juga penerapan otomatis ke semua dashboard.
  Filter global yang pernah disimpan tidak lagi dipakai.
- Tetap ada: filter di dashboard/story/chart, **Tambah filter**, tampilan tersimpan, telusuri ke dashboard lain, dan
  filter pada sematan. **ald** membaca filter dashboard yang sedang aktif.

**Perlu dilakukan setelah memperbarui:** tidak ada selain menyalakan ulang.

---

## 2026.12.19.43 · Perintah siap pakai, ML lebih lengkap

- **`aldx`**: 54 perintah server dari PowerShell (status, cadangan, pengguna, konten, jadwal, pengaturan, pembaruan).
  Panduan dan tutorial: [43](43-perintah.md).
- **Ctrl+K** kini berisi perintah siap pakai untuk pengguna.
- Lab ML: 37 contoh di **Galeri contoh**, lebih banyak model, pengelompokan, dan pendeteksi anomali (juga di Model
  cepat), tampilan kanvas baru, dan **saklar ON/OFF latih ulang**.
- Label kelompok di menu atas diberi warna.

**Perlu dilakukan setelah memperbarui:** tidak ada selain menyalakan ulang (installer dan `aldx perbarui` sudah
melakukannya).

---

## Riwayat versi & rilis di GitHub

Setiap versi punya **rilis tetap** di GitHub bertag `v<VERSI>` (mis. `v2026.11.14`) yang menunjuk commit build-nya, berisi
`ALDx-Setup.exe`, `ALDx-HapusTotal.exe`, dan `ALDx-SHA256.txt`. Versi di kaki halaman login = nama tag. Cara memeriksa:
[29 §1](29-versi-pembaruan-hapus-total.md#versi-yang-bisa-dicocokkan-dengan-rilis-github).

| Versi | Isi utama |
|---|---|
| 2026.12.19.44 | Tombol **filter global** di bilah atas dihapus; menyaring lewat filter di dashboard, story, dan chart |
| 2026.12.19.43 | **Perintah `aldx`** untuk server dan **Ctrl+K** untuk pengguna; contoh dan cara ML diperbanyak; saklar latih ulang |
| 2026.12.19.42 | **Hasil ML jadi dataset**: seluruh baris (sampai 5 juta) dinilai; latih ulang harian/mingguan |
| 2026.12.19.41 | **Kanvas alur ML**: susun model seperti Orange, bandingkan 7 algoritma, klaster, anomali, `.ald` |
| 2026.12.19.40 | **Menu dirapikan**: semua alat pembuat di **Buat**, tab berkelompok; halaman yang dibuka langsung tetap bermenu |
| 2026.12.19.39 | Layar tunggu beranimasi (masuk, buka aplikasi, pindah menu, memuat chart) dan pilihan huruf **Tajam** |
| 2026.12.19.38 | Login cepat yang dimatikan Superadmin kini benar-benar hilang (halaman login, menu akun, Milik Saya) |
| 2026.12.19.37 | **Contoh kasus perpajakan** (data fiktif, +-10,7 juta baris): `scripts\data-latihan.ps1 -Pajak` |
| 2026.12.19.36 | Petunjuk di form koneksi saat alamat diisi `localhost` |
| 2026.12.19.35 | **Suka, Bagikan, Milik Saya, login cepat (passkey), Lab ML** (model siap pakai + skrip Python di wadah terisolasi) |
| 2026.12.19.34 | **Tutorial bergambar**; ald menjawab "mulai dari mana" seketika dan ringkasan peta dibetulkan; posisi Sumber kedua di Kanvas graf dirapikan |
| 2026.12.19.33 | **Dokumentasi siap sebar** (PDF untuk pengguna, installer, programmer); Pusat Kendali pas di layar HP |
| 2026.12.19.32 | **Petunjuk rute** pemakaian di Panduan; Kanvas graf menyisipkan node otomatis, nyaman di ponsel, tanggal terbaca |
| 2026.12.19.31 | **ald serba bisa**: analisa layar aktif, bikin dashboard lalu buka halaman edit, angka terbaru, saran jualan, cetak, cari & buka apa saja, gaya santai |
| 2026.12.19.30 | **Pikir mendalam**: sakelar di panel ald agar model lokal berpikir dulu (bawaan mati) |
| 2026.12.19.29 | **Temuan uji dirapikan**: pesan akses yang jelas, menu Asisten sesuai izin, usulan cepat di Studio Bebas |
| 2026.12.19.28 | Urutan tab Analisis, nomor langkah, petunjuk halaman ALDx, ald per menu |
| 2026.12.19.27 | **ald lancar**: Batal berlaku seketika dan bisa diketik; pertanyaan berikutnya antre, tidak ditolak; model lokal menjawab tanpa mode pikir sehingga jauh lebih cepat |
| 2026.12.19.26 | **Asisten ald**: nama & persona pendengar yang baik; konteks dan keahlian mengikuti halaman; Panduan untuk 10 halaman yang kosong; Ruang Kerja masuk navigasi |
| 2026.12.19.25 | **PK A**: node `sql` baru di kanvas graf alur v2 — query SQL bebas (`SELECT` saja) atas satu/lebih node Sumber yang ada, dirujuk lewat id node sebagai nama tabel; validasi berlapis (satu pernyataan, tolak DDL/DML & tabel di luar `node_masuk`), dijalankan lewat jalur RLS yang sama seperti node lain; kolom hasil dianggap turunan kecuali satu sumber & dipilih apa adanya. Tombol "Buat chart dari sini" melompat ke Kueri Visual dengan dataset terpasang |
| 2026.12.19.24 | **PK B "Coba Prediksi"**: dari panel Properti node hasil mana pun di kanvas graf alur data, pilih satu kolom target lalu latih 2-3 pendekatan model sederhana (regresi linear untuk target angka, klasifikasi logistik untuk target kategori; hanya `numpy`, bukan dependency baru) lewat `POST /studio/api/alur/ml_prediksi`. Akurasi/R² tidak pernah dikirim mentah ke klien — hanya dipakai server memilih mutu kualitatif ("baik"/"sedang"/"lemah") yang mengarahkan ringkasan bahasa biasa (templat jujur dulu, lalu AI pola `saran_ai.py` memperhalusnya); ringkasan WAJIB memuat kata keyakinan ("perkiraan"/"kemungkinan besar") dan tidak pernah menyajikan prediksi seolah pasti. Pendekatan terpilih disimpan sebagai node `ml_prediksi` baru di kanvas yang sama (satu-satunya sisi keluar yang boleh dipunyai node hasil) |
| 2026.12.19.23 | **Kanvas graf (PK D)**: titik status eksekusi terakhir (belum/berhasil/gagal) per node, dan Zona — pengelompokan node lewat seret kotak (multi-select), nama+warna, lipat/buka, hapus; murni visual, ikut terekspor/terimpor di berkas `.ald` tanpa mengubah kompatibilitas mundur |
| 2026.12.19.22 | **README disegarkan**: mencakup kanvas graf alur persiapan data v2 (profil kolom, saran AI pembersihan, ekspor/impor `.ald`) dan Studio Bebas paket 2 (variabel hidup, AI Direktur Kreatif), yang belum tercatat sejak penyegaran README terakhir (2026.12.19.4) |
| 2026.12.19.21 | **PK E — Ruang Kerja kurasi + Mode Aplikasi**: dua fitur baca-saja di atas dashboard yang sudah ada — ruang kerja mengumpulkan beberapa dashboard + catatan pengantar untuk audiens non-teknis; Mode Aplikasi merender satu dashboard dengan filter terkunci lewat formulir sederhana. Keduanya tidak publik secara default dan tidak membuka akses Studio/editor |
| 2026.12.19.19 | **Katalog data** (`/katalog/`, rel Data): halaman ringan untuk mencari & menjelajahi semua dataset yang boleh dilihat pengguna (lewat jalur RLS sama dengan Explore/Studio), dengan pemilik, koneksi, terakhir diubah, jumlah chart/dashboard, dan tanda "dari alur"/"alur turunan" (lineage ke Persiapan data v2). Cari teks + filter pemilik/koneksi/terakhir diubah. Klik dataset membuka Explore, atau Studio (Kanvas graf) langsung dengan alur asalnya dimuat bila dataset itu dibuat dari alur v2. Terhubung ke Ctrl K sebagai sumber hasil tambahan |
| 2026.12.19.16 | **Fase 3 (PK 3.11 + 3.12)**: penutup Fase 3 — uji regresi graf besar (20 node, batas maksimum: 5 sumber, 4 gabung bercabang, pivot, unpivot) memastikan kanvas/kompilator dan ekspor/impor `.ald` tetap benar & tidak lambat; matriks uji hak akses (PK 3.4) diverifikasi ulang mencakup semua kombinasi yang didesain di `docs/35`; audit teks UI (kanvas, panel profil/saran AI) dan dokumentasi Fase 3 — tidak ada perubahan perilaku aplikasi |
| 2026.12.19.14 | **Fase 3 (PK 3.9)**: panel profil kolom & saran AI pembersihan di kanvas graf — Panel Properti node mana pun dapat menampilkan kartu profil (tipe, terisi/kosong/unik, min/maks, histogram 5 nilai teratas) lewat `/studio/api/alur/profil`, dan daftar saran AI pembersihan lewat `/studio/api/alur/saran` yang diterima/ditolak satu per satu (tidak pernah dipasang otomatis); menerima menambah langkah `bersihkan` ke node itu atau ke node `bersihkan` baru |
| 2026.12.19.13 | **Fase 3 (PK 3.10)**: format `.ald` untuk ekspor/impor satu graf alur v2 antar instalasi ALDx (wadah biner sama dengan .ald/.aldx dashboard: AES-256-GCM + tanda tangan). API `POST /studio/api/alur/ekspor` dan `POST /studio/api/alur/impor`. Impor tidak pernah mempercayai `dataset_id`/nama dataset tercatat di berkas (hanya info/saran): tiap node sumber dipetakan eksplisit ke dataset tujuan, diverifikasi ulang (ada & boleh diakses pengimpor) sebelum graf diperiksa ulang penuh. Belum ada perubahan tampilan |
| 2026.12.19.12 | **Fase 3 (PK 3.8)**: *kanvas graf* alur persiapan data v2 di Studio (tab Persiapan data > Kanvas graf): node sumber/bersihkan/gabung/union/pivot/unpivot/hasil, sisi disambung dengan seret, panel properti, pratinjau baris per node, validasi jelas, simpan hasil & muat kembali graf; id/en/ja |
| 2026.12.19.11 | **Fase 3 (PK 3.5 + 3.6)**: profil kolom pada node mana pun di alur v2 (jumlah baris, kosong, unik, min/maks, 5 nilai teratas, tipe; dibaca lewat hak akses pengguna, dibatasi 100.000 baris / 60 kolom / 20 detik) dan saran AI untuk langkah pembersihan (model lokal lebih dulu, hanya nama kolom + statistik, nilai sel hanya bila diminta dan modelnya lokal; usulan divalidasi daftar putih; gagal = daftar kosong, jujur). API `/studio/api/alur/profil` dan `/studio/api/alur/saran`. Belum ada perubahan tampilan |
| 2026.12.19.10 | **Fase 3 (PK 3.7)**: API alur v2 per hasil: pratinjau sampai node mana pun, simpan satu/semua hasil sebagai dataset (hak akses semua sumber diwariskan, graf dicatat di dataset), muat graf kembali. Belum ada perubahan tampilan |
| 2026.12.19.9 | **Fase 3 (PK 3.4)**: uji matriks hak akses alur persiapan data v2 terhadap Superset sungguhan (role Admin/Alpha/Gamma, profil cabang, aturan RLS biasa x 10 bentuk graf, hasil ganda); perbaikan: gabung bersarang di cabang kanan tidak lagi ditolak keliru bila kolom akses dataset dalam cabang berpasangan lewat kunci gabung. Belum ada perubahan tampilan |
| 2026.12.19.8 | **Studio Bebas (paket 2)**: *variabel hidup* (klik kartu, peta, atau batang: judul, angka, grafik garis, dan narasi ikut berubah; token {nama} {porsi} {total} {tumbuh} {tempo}; data variabel bisa diedit) dan *AI Direktur Kreatif* (tulis suasana/cerita: AI mengusulkan palet, huruf, judul, dan varian Gelap/Terang/Kontras; hanya kolom dataset nyata, kontras teks >= 4,5:1 dijamin server, satu klik bisa diurungkan; tanpa model AI jatuh ke mode kata kunci dengan keterangan jujur) |
| 2026.12.19.7 | **Fase 3 (PK 3.3)**: alur persiapan data v2 mendapat cabang di sisi kanan gabung, node **union** (kolom dicocokkan nama, tipe disamakan), **pivot** dan **unpivot**, serta hasil ganda dari cabang bersama; hak akses/RLS semua sumber cabang ikut diwariskan. Belum ada perubahan tampilan |
| 2026.12.19.6 | **Fase 3 awal (PK 3.1 + 3.2)**: alur persiapan data v2 sebagai graf node (skema, validasi asiklik / maks. 20 node / satu database, konversi alur lama, kompilator); belum ada perubahan tampilan |
| 2026.12.19.4 | **README disegarkan**: rel 6 tujuan & Ctrl K, tema Lumen, Studio tiga bagian + perintah cepat + Wawasan, Studio Bebas, panel Asisten AI melayang; tautan ke docs |
| 2026.12.19.3 | **terjemahan Fase 2 lengkap (PK 2.10)**: teks baru rel 6 tujuan, Ctrl K, menu ⋯, Beranda (Siapkan ALDx), Studio (bilah perintah cepat, Wawasan, popover) kini tampil dalam English & 日本語; uji otomatis gagal bila ada teks Fase 2 tanpa terjemahan |
| 2026.12.19.1 | **Studio Bebas (paket 1)**: kanvas objek bebas seret & ubah ukuran (teks, angka, chart, peta, filter, gambar), 4 template, 6 tema x 3 varian, simpan/muat di /studio-bebas/ |
| 2026.12.19 | **perbaikan konteks Asisten AI**: objek & filter global yang sedang dibuka kini benar-benar sampai ke asisten; filter rentang tampil benar; nilai filter tidak dikirim ke model tanpa izin data |
| 2026.12.18.25 | **tab Wawasan di inspektur Studio**: temuan data (porsi terbesar, puncak, lonjakan, kategori tumbuh tercepat) dihitung server dari baris yang sama dengan Lihat data |
| 2026.12.18.23 | **tinggi kotak chart di Studio Dashboard berfungsi**: pilihan Pendek…Sangat tinggi kini mengubah tinggi pratinjau |
| 2026.12.18.21 | **aksi objek di satu menu ⋯**: menu ⋯ di kepala dashboard kini memuat PowerPoint, ekspor .aldx, Langganan, Peringatan, Sematkan (admin), Riwayat versi, Tata ponsel, Tambah filter; tombol PowerPoint di bilah atas dipindah ke sana; Ctrl K menampilkan aksi dashboard yang sedang dibuka. Dataset & chart belum (menyusul) |
| 2026.12.18.20 | **Ctrl K mengenal 6 tujuan**: nama menu lama & sinonim (mis. 'alur', 'sumber') menemukan tempat barunya, hasil bertanda 'Tujuan › Halaman' |
| 2026.12.18.19 | **pemilih jenis chart Studio jadi popover**: ikon + nama jenis yang cocok dengan kolom di rak, bisa dengan keyboard (panah/Enter/Esc), terang & gelap, id/en/ja |
| 2026.12.18.18 | **perintah cepat Studio dengan AI**: kalimat bebas yang tidak dikenali diteruskan ke AI lokal, ditandai 'disarankan AI' + alasan |
| 2026.12.18.16 | **bilah perintah cepat Studio**: ketik 'urutkan dari terbesar', '5 teratas', 'jadikan garis', 'hanya Jawa Barat' |
| 2026.12.18.15 | **Studio tiga bagian**: rak data (bisa dilipat), kanvas lebih lebar, inspektur bertab Tampilan / Filter / Analitik |
| 2026.12.18.14 | uji tampilan CI disesuaikan dengan rel menu (tanpa perubahan perilaku aplikasi) |
| 2026.12.18.13 | **Beranda baru**: kalimat status isi ALDx, 4 contoh pertanyaan AI menurut peran, 3 terakhir dibuka, ruang Wawasan |
| 2026.12.18.12 | label rel menu (mis. "Dashboard") tidak lagi terpotong |
| 2026.12.18.11 | **rel menu 6 tujuan**: menu samping jadi satu ikon per tujuan, item lama menjadi tab di atas halaman (bisa kembali ke menu klasik) |
| 2026.12.18.10 | **Fase 2 dimulai**: fondasi model navigasi 6 tujuan (Beranda, Data, Analisis, Dashboard, Asisten, Kelola); menu belum berubah tampilan |
| 2026.12.18.9 | terjemahan baris Konteks; panduan panel AI melayang & filter global satu kali muat diperbarui |
| 2026.12.18.8 | huruf **Inter variabel** penuh (semua berat 100–900, dibundel lokal) |
| 2026.12.18.7 | halaman Superset (daftar, modal, menu, Explore, SQL Lab) bergaya Lumen; uji visual 6 halaman × terang/gelap di CI |
| 2026.12.18.6 | dashboard dengan **filter global** terbuka sekali muat (filter dipasang sebelum halaman dimuat, bukan muat dua kali) |
| 2026.12.18.5 | **panel Asisten AI melayang** (tidak lagi menyempitkan isi), baris Konteks, dan asisten tahu objek & filter global yang sedang dibuka |
| 2026.12.18.4 | **pengukur kinerja** otomatis di CI (Beranda & dashboard dingin/hangat, lebar kanvas Studio) |
| 2026.12.18.3 | **aturan desain chart** untuk Auto chart/dashboard (tanpa sebar 1 gelembung, kode kategori tidak jadi sumbu angka, garis harian dihaluskan, pie hanya 2–6 bagian, batang terurut 15 teratas) + filter dashboard horizontal bawaan |
| 2026.12.18.2 | kepala dashboard ringkas (aksi tambahan dalam satu menu ⋯), Beranda lebih cepat dibuka (cek versi & persiapan tidak menunggu internet) |
| 2026.12.18 | **Lumen** (Fase 1 tampilan baru): preset tema Lumen, huruf Inter lokal, warna netral & mode gelap dirapikan |
| 2026.11.20.5 | skrip klik-dua-kali untuk lupa/ganti password: akun login ALDx & layanan (ClickHouse, PostgreSQL, Redis, SMTP) |
| 2026.11.20.4 | **Orchestrator** Asisten AI: mode Otomatis memilih peran ahli (agent) yang tepat untuk setiap pertanyaan |
| 2026.11.20.3 | Asisten AI tidak lagi mengaku sudah membuat chart tanpa benar-benar membuatnya; saran & instruksi mengikuti kemampuan peran; bahasa jawaban ditegaskan |
| 2026.11.20.2 | AI lokal lebih tangguh untuk model kecil/lambat: kolom filter ditebak dari kalimat, jawaban langsung setelah rencana, chat didahulukan dari ringkasan otomatis, batas waktu lokal 420 dtk |
| 2026.11.20 | Asisten AI bisa mengubah dashboard & chart (pratinjau, Simpan, Urungkan), Studio Visual satu-satunya tempat membangun chart, Susun dashboard tanpa kehilangan isi editor Superset, Explore tidak terpotong, AI lokal: token, model dimuat, antrean |
| 2026.11.14.4 | perbaikan pemasang: port web otomatis tidak lagi memilih 8089 (bentrok dengan port diagnosa ALDx) |
| 2026.11.14.3 | perbaikan pemasang: gagal *Membuat akun admin* bila nama Superadmin berisi spasi (atau password berkarakter khusus) |
| 2026.11.14.2 | ringkasan AI otomatis di dashboard, skenario what-if tersimpan, mini-chart di tooltip, uji tampilan otomatis di CI |
| 2026.11.14 | ambang berwarna (format bersyarat), template per bidang, rilis tetap per versi + SHA-256, peta fitur tanpa perbandingan merek |
| 2026.11.13.8 | AI: pekerjaan yang prosesnya mati dilaporkan |
| 2026.11.13.7 | README baru, peta menu, alur pelatihan, tutorial & bahan ajar lengkap |
| 2026.11.13.6 | AI: adaptasi model (think / tanpa tools / konteks kecil) + keamanan |
| 2026.11.13.5 | AI andal semua model: coba ulang, model cadangan, pindai tabel |
| 2026.11.13.4 | AI di latar: progres langsung + Batalkan |
| 2026.11.13.3 | AI: gabung dataset, batas waktu rapi |
| 2026.11.13.2 | tab dashboard, jelaskan perubahan, analitik per Warna, PowerPoint, Kesehatan kueri, SSO |
| 2026.11.13 | telusuri lewat klik kanan; versi wajib naik tiap pembaruan |

Rilis tetap `v<VERSI>` dibuat mulai versi **2026.11.14**; versi sebelumnya hanya tercatat di tabel ini.

---

## 2026.12.19.42 · Hasil ML jadi dataset

- Kanvas ML › **Simpan jadi dataset**: model dilatih dengan sampel, lalu semua baris (sampai 5 juta) dinilai di latar
  belakang dan menjadi dataset siap dibuat chart.
- Jadwal latih ulang: manual, tiap hari, atau tiap minggu (dini hari, 04.00 WIB).
- Dataset hasil hanya terlihat oleh pengguna dengan lingkup akses yang sama dengan pembuatnya.

## 2026.12.19.41 · Kanvas alur ML

- **Buat › Lab ML › Kanvas alur**: kotak disambung (data, pilih kolom, bersihkan, bagi, model, evaluasi, prediksi).
- Model: regresi linear/logistik, pohon, random forest, gradient boosting, SVM, k-NN, naive Bayes.
- Perbandingan model, validasi silang, matriks salah-benar, kurva ROC, kolom paling berpengaruh.
- Kelompokkan data dan cari data tidak lazim. Alur disimpan/dibuka sebagai `.ald` tanpa data.
- ald bisa membaca alur dan hasilnya. **Perlu membangun ulang image** (scikit-learn): installer dan
  `scripts/init.ps1` melakukannya.

## 2026.12.19.40 · Menu dirapikan

- Menu kiri: **Beranda, Data, Buat, Dashboard, Bantuan, Kelola**. Studio Visual, Studio Bebas, Auto chart, dan Story
  kini satu kelompok di **Buat**; **Dashboard** berisi yang dilihat dan dibagikan.
- Tab diberi judul kelompok; angka langkah di tab dihapus (langkah tetap ada di Beranda).
- Halaman yang dibuka langsung (bookmark, ketik alamat, tab baru) kini tetap memakai menu dan Beranda.

## 2026.12.19.39 · Layar tunggu dan huruf tajam

- Animasi batang data saat masuk, saat aplikasi dibuka, saat pindah menu, dan saat chart dimuat.
- Huruf baru **Tajam (Segoe UI Variable)** di Identitas & Tema; teks abu-abu dibuat lebih gelap.

## 2026.12.19.38 · Login cepat mati benar-benar hilang

- Perbaikan: tombol **Masuk cepat** tetap tampil di halaman login walau sudah dimatikan (gaya tombol menimpa sembunyi).
- Menu akun dan tab **Login cepat** di Milik Saya juga disembunyikan saat dimatikan.

## 2026.12.19.37 · Contoh kasus perpajakan

- `scripts\data-latihan.ps1 -Pajak` membuat database `pajak_contoh` (terpisah dari metadata ALDx) berisi data
  perpajakan **fiktif**, 13 tabel saling terhubung, dan koneksi hanya-baca **Contoh Pajak (PostgreSQL)**.
- Penjelasan tabel, soal latihan, dan kunci jawaban: `docs/42-contoh-kasus-pajak.md`.

## 2026.12.19.36 · Petunjuk alamat localhost

- Form **Hubungkan data** menjelaskan bahwa `localhost` menunjuk server ALDx sendiri, dan menyarankan
  `host.docker.internal` untuk database di komputer yang sama.

## 2026.12.19.35 · Berbagi, login cepat, Lab ML

- Suka; komentar bisa disunting Admin, dan dimatikan per halaman (Admin/pemilik) atau seluruh aplikasi.
- Bagikan dashboard & story: hanya saya / tertentu / semua pengguna. Halaman **Milik Saya**.
- Login cepat dengan passkey (Windows Hello, sidik jari); akun lokal, localhost atau HTTPS.
- **Lab ML**: regresi, logistik, k-NN, pohon keputusan, k-means; skrip Python di wadah `sps_ml` tanpa jaringan
  (bawaan mati). R belum terpasang.
- Perlu `docker compose up -d` (wadah dan volume baru). Modul: docs/41.

## 2026.12.19.34 · Tutorial bergambar & polesan demo

- Tutorial bergambar (Panduan dan `docs\pdf\sebar\0-tutorial-bergambar.pdf`).
- ald: "saya baru di sini, mulai dari mana" dijawab seketika; ringkasan peta titik tidak lagi menampilkan koordinat.
- Kanvas graf: Sumber kedua ditaruh di kiri-bawah Gabung sehingga garis tidak memutar.

## 2026.12.19.33 · Dokumentasi siap sebar

- PDF untuk disebarkan di `docs\pdf\sebar\`: rute pemakaian, pengguna, installer, programmer.
- Panduan baru "Panduan pengembang"; tutorial memuat ald, Kanvas graf, dan sakelar Jawaban berpola.
- Pusat Kendali (Hubungkan data, ringkasan, Jejak audit) tidak lagi melebar di layar HP.

## 2026.12.19.32 · Rute pemakaian & Kanvas graf

- Panduan baru "Rute pemakaian" dan "Analisis menu".
- Sakelar Superadmin **Jawaban berpola** (Pusat Kendali › Asisten AI): Otomatis, Selalu, atau Matikan.
- Kanvas graf: node baru tersisip ke alur, Sumber kedua tersambung ke Gabung, tampilan ponsel diperbaiki, tanggal tampil 2025-07-01.

## 2026.12.19.31 · ald serba bisa

Permintaan berikut dijawab dalam hitungan detik tanpa menunggu model AI, dari halaman mana pun:

- Analisa chart yang sedang disusun (Studio Visual, Explore), dashboard, dataset, atau tabel di halaman aktif.
- "Bikinin dashboard dari ..." (boleh beberapa dataset): dibuat sebagai draf, lalu halaman editnya terbuka.
- "Keuntungan toko hari ini", "besok mending jualan apa": dari data yang boleh Anda lihat; bila data hari itu belum ada, disebutkan tanggal terakhirnya.
- "Cetak dashboard ...", "buka menu ...", "cari ...", "dashboard yang kemarin dikerjakan".
- "Siapa yang lagi aktif" (khusus Admin).
- Password/API key tidak pernah ditampilkan; hapus massal ditolak.

Pertanyaan lain tetap dijawab model AI. Bahasa jawaban ald dibuat santai.

## 2026.12.19.30 · Pilihan Pikir mendalam

- Panel ald punya sakelar "Pikir mendalam". Bawaannya mati agar jawaban cepat; bila dinyalakan, model lokal berpikir dulu dan jauh lebih lama.

## 2026.12.19.29 · Temuan uji dirapikan

- Menu yang tidak diizinkan menampilkan pesan yang jelas, bukan halaman kosong atau pindah ke Beranda.
- Menu Asisten dan Story tersembunyi untuk akun yang tidak diberi akses ald.
- AI Direktur Kreatif menampilkan usulan cepat seketika; hasil AI menyusul.
- Model lokal yang kehabisan memori dijelaskan dengan bahasa yang jelas.
- Script data latihan memberi peringatan bahwa dataset latihan terbuka untuk role Gamma.

## 2026.12.19.28 · Menu lebih jelas, ald mengikuti tiap halaman

- Tab Analisis berurutan Studio Visual, lalu Kueri Visual, SQL Lab, Kueri tersimpan, dengan label Visual dan Kueri.
- Tab menampilkan nomor langkah kerja 1-5.
- Studio Bebas dan Susun dashboard menjelaskan gunanya dan saling menautkan.
- Studio Bebas, Studio, dan Ruang Kerja menampilkan petunjuk pada kunjungan pertama.
- ald menawarkan contoh pertanyaan sesuai halaman; panel bantuan punya tombol Tanya ald.
- Batang "Perbandingan wilayah" di Studio Bebas kembali proporsional.

## 2026.12.19.27 · Asisten ald lebih lancar

- **Batalkan** berlaku seketika dan sambungan ke model lokal diputus, sehingga model berhenti bekerja.
- Mengetik "batal", "cancel", atau "stop" di panel juga menghentikan pertanyaan yang berjalan.
- Pertanyaan berikutnya (mis. dari tab lain) menunggu giliran, tidak lagi ditolak; paling banyak 3.
- Model lokal diminta menjawab tanpa mode pikir. Di komputer tanpa GPU: dari lebih dari 3 menit tanpa jawaban menjadi puluhan detik.

## 2026.12.19.26 · Asisten ald mengenali halaman

- Asisten AI kini bernama **ald** dan bersikap sebagai pendengar yang baik; keahlian /analis, /panduan, dan lainnya tetap.
- ald mengenali halaman yang dibuka (termasuk Studio Bebas) dan membaca ringkasan panduannya. Pertanyaan seperti
  "apa yang bisa saya lakukan di halaman ini?" dijawab keahlian /panduan.
- Di Studio Visual, alamat memuat chart yang terbuka, sehingga "chart ini" mengenai chart yang benar.
- Panduan (tombol ?) terisi untuk Studio Bebas, Ruang Kerja, Jejak data, Katalog data, Langganan, Peringatan,
  Sematkan, Sambungan AI, Kesehatan kueri, dan Lihat sebagai.
- Ruang Kerja tampil di navigasi.

**Perlu dilakukan setelah memperbarui:** tidak ada.

## 2026.12.19.25 · PK A: node SQL di kanvas graf + lompat ke Kueri Visual

- **Node sql baru** (`sps_studio/alur.py`): query SQL bebas (hanya `SELECT`) atas satu atau lebih node **Sumber** yang sudah ada di graf, dirujuk di query itu memakai id node-nya sendiri sebagai nama tabel (mis. `SELECT s1.a, s2.b FROM s1 JOIN s2 ON s1.k=s2.k`). Field: `sql_teks` + `node_masuk` (daftar id node sumber yang boleh dirujuk; sisi masuk digraf harus persis sama). Sisi masuk pertama = jalur utama (dataset utama), sisanya ditempel sebagai CTE tambahan — mengikuti pola cabang kanan gabung/union (PK 3.3), jadi bisa diikuti/diikuti node lain seperti node biasa.
- **Validasi berlapis** (`sps_studio/prep.py`, fungsi `periksa_sql`, dipanggil statis saat `alur.periksa()` DAN lagi saat kompilasi): menolak lebih dari satu pernyataan, komentar SQL, apa pun selain `SELECT` (DDL/DML apa pun — `INSERT`/`UPDATE`/`DELETE`/`DROP`/`ALTER`/`TRUNCATE`/`CREATE`/dst.), dan rujukan tabel di luar `node_masuk` (termasuk skema/katalog lain). Kolom hasil wajib diberi nama eksplisit (`SELECT *` ditolak). Dijalankan lewat jalur Superset yang sudah kena RLS (`_dasar_rls`/`_dasar_mentah`, sama seperti node lain) — **bukan** koneksi database mentah.
- **Warisan hak akses**: kolom hasil node sql dianggap TURUNAN (bukan kolom asli) kecuali node sql hanya memakai SATU sumber dan kolom itu dipilih apa adanya (tanpa fungsi/cast, lewat/tanpa alias) — sama persis seperti kolom hasil `hitung`/`ubah_tipe`. Sumber tambahan (gabung dua node sumber atau lebih) selalu dianggap turunan: penyimpanan sebagai dataset akan ditolak bila kolom hak akses dataset itu hilang, kecuali dipertahankan apa adanya lewat kolom hasil yang bernama sama. Jika ragu, lebih ketat lebih baik daripada longgar.
- **Kanvas** (`static/alurgraf.js`): tipe node baru "SQL" (tombol `+ SQL`), editor berisi daftar centang node Sumber yang dipakai (`node_masuk`, otomatis menjaga sisi graf tetap sinkron) + textarea SQL monospace + tombol **Jalankan** (pratinjau tidak otomatis jalan tiap ketikan, hanya validasi struktur; isi query baru benar-benar dijalankan saat tombol ditekan atau node dipilih lagi).
- **"Buat chart dari sini"**: tombol di panel properti node Sumber (dataset sudah ada) melompat ke tab Kueri Visual dengan dataset itu terpasang (`Studio.lembar.gantiDataset`, pola yang sama dengan Persiapan data klasik). Setelah **Simpan hasil** (termasuk hasil yang melalui node sql) berhasil, notifikasi menyertakan tautan yang sama untuk dataset yang baru tersimpan.
- **Format `.ald`**: tidak ada perubahan di `sps_berkas/alur.py` — node sql ikut terekspor/terimpor otomatis karena arsitekturnya generik (hanya node `sumber` yang dipetakan ulang `dataset_id`-nya saat impor; `sql_teks`/`node_masuk` merujuk id node, bukan id dataset, jadi tidak pernah butuh terjemahan). Dibuktikan lewat uji bolak-balik baru.
- Uji: `sps_studio/alur_uji.py` (`_uji_node_sql`: satu & dua sumber dijalankan di SQLite, passthrough hak akses, 7 kasus penolakan) + `tests/e2e/uji_tampilan.py` (`uji_node_sql`: + SQL otomatis tersambung, query sah dipratinjau lewat API sungguhan, tabel di luar `node_masuk` & DDL/DML ditolak server).

## 2026.12.19.24 · PK B: "Coba Prediksi" (ML praktis) di kanvas graf alur v2

- **Fitur**: panel Properti node hasil mana pun punya bagian "Coba Prediksi (ML)": pilih satu kolom target, lalu server melatih 2-3 pendekatan model sederhana lewat `POST /studio/api/alur/ml_prediksi` (`config/sps_studio/ml_prediksi.py`): regresi linear untuk target angka, klasifikasi logistik untuk target kategori; hanya `numpy`, bukan dependency baru.
- **Jujur**: akurasi/R² tidak pernah dikirim mentah ke klien, hanya dipakai server memilih mutu kualitatif ("baik"/"sedang"/"lemah") untuk ringkasan bahasa biasa; ringkasan WAJIB memuat kata keyakinan ("perkiraan"/"kemungkinan besar") dan tidak pernah menyajikan prediksi seolah pasti. AI (pola `saran_ai.py`) hanya memperhalus kalimat dan hanya menerima nama fitur + mutu kualitatif, tanpa data.
- **Hasil**: pendekatan terpilih disimpan sebagai node `ml_prediksi` di kanvas yang sama (satu-satunya sisi keluar yang boleh dipunyai node hasil). Detail: `docs/35`.
- **Perlu dilakukan setelah memperbarui**: tidak ada.

## 2026.12.19.23 · Kanvas graf (PK D): status node & Zona

- **Titik status eksekusi terakhir** di tiap kartu node (Kanvas graf): abu (belum pernah dipratinjau), hijau (pratinjau terakhir berhasil), merah (pratinjau terakhir gagal — kursor di titik menampilkan pesan galat server). Status murni di sisi klien (`G.statusNode`, dari pratinjau yang sudah otomatis terjadi saat node dipilih); tidak ada riwayat eksekusi tersimpan di server.
- **Zona**: seret kotak (drag-select) dari kanvas kosong memilih beberapa node sekaligus; bilah "N node terpilih" menawarkan **Kelompokkan jadi Zona** (nama + warna lewat dialog) atau **Batal**. Zona digambar sebagai kotak berlabel di belakang anggotanya, bisa dilipat (▾/▸, menyembunyikan sementara node & sisi anggotanya) atau dihapus (✕, anggota TETAP ada di kanvas — hanya keluar dari zona). Panel Properti menampilkan zona node terpilih + tombol "Keluar dari zona".
- **Skema**: `graf["zona"]` (daftar `{id, nama, warna '#rrggbb', terlipat}`) dan `zona_id` opsional per node, divalidasi di `alur.periksa()` (`_periksa_zona`, referensi id harus ada) tapi tidak wajib — graf lama tanpa field ini tetap sah. Murni kosmetik: tidak ikut dikompilasi/disusun ke SQL. "Simpan hasil" hanya membawa zona yang anggotanya termasuk hulu hasil itu.
- **Berkas `.ald`** (`sps_berkas/alur.py`, PK 3.10): `zona`/`zona_id` ikut terekspor/terimpor apa adanya (graf diperlakukan sebagai data opak selain divalidasi); berkas lama tanpa field ini tetap bisa diimpor tanpa galat (uji regresi di `alur_uji.py`).
- Berkas: `config/sps_studio/alur.py` (`_periksa_zona`), `config/sps_studio/static/alurgraf.js`, `halaman.html` (CSS), `config/sps_berkas/alur.py` (dokumentasi, tanpa ubah kode), `config/sps_studio/alur_uji.py`, `tests/e2e/uji_tampilan.py` (`uji_status_node`, `uji_zona_kanvas`), `docs/35`.

## 2026.12.19.22 · README disegarkan: kanvas graf alur v2 & Studio Bebas paket 2

- **README**: bagian fitur kini mencakup kanvas graf alur persiapan data v2 (profil kolom, saran AI pembersihan, ekspor/impor `.ald`) dan Studio Bebas paket 2 (variabel hidup, AI Direktur Kreatif), yang belum tercatat sejak penyegaran README terakhir (2026.12.19.4); baris Data juga menyebut Katalog data (PK C).
- Tidak ada perubahan perilaku aplikasi; `VERSI` dinaikkan karena `config/sps_versi_aplikasi.py` ikut berubah.
- **Perlu dilakukan setelah memperbarui**: tidak ada.

## 2026.12.19.21 · PK E: Ruang Kerja kurasi + Mode Aplikasi (baca-saja)

- **Ruang Kerja** (`config/sps_ruang_kerja/`, `/ruang-kerja/`): pemilik dashboard mengumpulkan satu atau lebih dashboard miliknya + catatan pengantar (markdown sederhana) jadi satu halaman baca-saja untuk audiens non-teknis — tidak ada editor Studio di dalamnya. Dibuat dari aksi baru **"Tambah ke Ruang Kerja"** di menu ⋯ halaman dashboard, atau lewat `/ruang-kerja/`.
- **Mode Aplikasi** (`config/sps_ruang_kerja/aplikasi.py`, `/ruang-kerja/aplikasi/<id>`): pemilik dashboard mendefinisikan satu atau lebih **parameter aplikasi** (nama, tipe dropdown/tanggal/teks) dipetakan ke filter native dashboard yang sudah ada (`sps_filter_global`). Sistem menghasilkan tautan formulir terpisah: pengguna memilih nilai, sistem merender dashboard dengan filter terkunci sesuai pilihan — tanpa akses ke Studio/editor sama sekali. Dibuat dari aksi baru **"Jalankan sebagai Aplikasi"** di menu ⋯.
- **Izin**: default TIDAK publik — hanya pemilik & Admin bisa membuka sampai pemilik menambahkan peran (role FAB) dan/atau pengguna tertentu ke daftar boleh-lihat. Ini murni daftar tambahan di atas (tidak menggantikan) hak akses dashboard asli Superset: pengguna tetap harus lolos kedua pemeriksaan — daftar boleh-lihat ruang kerja/aplikasi, DAN `can_access_dashboard`/RLS Superset yang sudah ada — sebelum konten dashboard ditampilkan.
- Berkas baru: `config/sps_ruang_kerja/` (modul lengkap: `akses.py`, `model.py`, `simpanan.py`, `aplikasi.py`, `tampilan.py`, `halaman.html`, `aplikasi.html`, `static/`); diregistrasi di `superset_config.py`. Diberi entri menu "Ruang Kerja" (`sps_menu.py`), dibingkai dalam shell `/app/` (`sps_app/tampilan.py`), dan dua aksi baru di menu ⋯ dashboard (`sps_app/static/bingkai.js`). Uji baru `uji_ruang_kerja`/`uji_mode_aplikasi` di `tests/e2e/uji_tampilan.py` (termasuk kasus pengguna tanpa izin ditolak, lalu diberi izin eksplisit dan berhasil).
- Dokumentasi: lihat `docs/36-ruang-kerja-mode-aplikasi.md`.
- **Perlu dilakukan setelah memperbarui**: tidak ada (fitur baru, tidak mengubah perilaku dashboard yang sudah ada).

## 2026.12.19.19 · Katalog data (PK C)

- **Halaman baru** `/katalog/` (`config/sps_katalog.py` + `sps_katalog.html`, rel Data, menu "Katalog data"): indeks ringan atas metadata dataset yang sudah ada (ala "Catalog" Dataiku, bukan sistem baru) — tanpa perubahan pada tabel/model Superset.
- **RLS**: daftar dataset dibaca lewat `security_manager.can_access_datasource`, jalur yang SAMA dengan `sps_ai.alat.daftar_dataset` (Explore/Studio) dan `sps_jejak`; dataset yang tidak boleh diakses pengguna tidak pernah muncul, maupun dihitung sebagai "alur turunan" dataset lain.
- **Fitur**: cari teks (nama, keterangan, pemilik) + filter pemilik/koneksi/terakhir diubah (7/30/90 hari); kolom "dipakai di" (jumlah chart & dashboard, seperti `sps_jejak`) dan lencana "dari alur" / "N alur turunan" dari lineage `extra.aldx_alur` (`sps_studio/alur.py`, dicatat sejak PK 3.7). Klik dataset membuka Explore, atau Studio Kanvas graf dengan graf asalnya langsung dimuat (`?tab=prep&alur=graf&muat=<id>`, dukungan baru di `alurgraf.js`) bila dataset itu dibuat dari alur persiapan data v2.
- **Ctrl K**: sumber hasil tambahan "Katalog" (cocok lewat nama/keterangan/pemilik, bukan hanya nama tabel seperti hasil Dataset bawaan), membuka alur asal langsung bila ada.
- **Data latihan & uji**: dataset latihan kini dimiliki akun admin (`sps_latihan._daftarkan`), sehingga filter pemilik Katalog terisi di instalasi baru; tiga teks Katalog ('Katalog', 'Katalog data', 'dari alur') ditambahkan ke kamus id/en/ja; uji tampilan Katalog memakai API pengguna Superset 6.1 (tanpa `conf_password`).
- **Perlu dilakukan setelah memperbarui**: tidak ada.

## 2026.12.19.16 · Fase 3 (PK 3.11 + 3.12): penutup Fase 3 — regresi/RLS/kinerja, terjemahan & docs

- **PK 3.11 — uji regresi graf besar** (`sps_studio/alur_uji.py`, `_uji_besar`): graf persis di batas `alur.MAKS_NODE` (20 node: 5 sumber, chain bersihkan + 4 gabung masing-masing dengan cabang kanan kecil, pivot, unpivot, hasil) disusun dan dijalankan di SQLite, lalu diekspor/diimpor sebagai `.ald` (PK 3.10) dan dibandingkan bolak-balik — harus identik dan tidak lambat tak wajar (< 5 detik tiap tahap).
- **PK 3.11 — matriks hak akses (PK 3.4)** (`alur_uji.jalankan_nyata`): dijalankan ulang terhadap Superset sungguhan dan diverifikasi mencakup semua kombinasi yang dijelaskan di `docs/35-alur-v2-graf.md` ("Uji matriks hak akses"): gabung inner/left ke sumber langsung, ke dataset beraturan RLS biasa, ke cabang (bersihkan) dan ke cabang bersarang (gabung di dalam cabang), union, pivot, unpivot, hasil ganda — untuk role Admin/Alpha/Gamma dengan/tanpa profil akses; serta penolakan saat kolom akses hilang (pivot/unpivot/bersihkan/union/cabang) dan saat pengguna tidak punya akses ke salah satu sumber. Tidak ada celah ditemukan; tidak ada kode produksi yang berubah untuk bagian ini.
- **PK 3.12 — audit teks UI**: `static/alurgraf.js`, `halaman.html`, dan panel profil/saran AI (PK 3.9) diperiksa — semua teks tampil konsisten Bahasa Indonesia, tidak ada sisa teks Inggris atau placeholder pengembangan; `terjemahan.py` dibangun ulang (en/ja tetap sinkron, tidak ada perubahan).
- **PK 3.12 — audit `docs/35-alur-v2-graf.md`**: dicocokkan ulang dengan kode yang sudah merge (PK 3.1-3.10); dokumen sudah akurat, hanya bagian "Belum dikerjakan" diperbarui menandai PK 3.11/3.12 selesai.
- Berkas: `config/sps_studio/alur_uji.py`, `config/sps_versi_aplikasi.py`, `docs/31`, `docs/35`. Tidak ada perubahan backend/tampilan untuk pengguna.
- **Perlu dilakukan setelah memperbarui**: tidak ada.

## 2026.12.19.14 · Fase 3 (PK 3.9): panel profil kolom & saran AI di kanvas graf

- **Panel Properti** (`static/alurgraf.js`, fungsi `renderProfilSaran`), untuk node apa pun yang terpilih di Kanvas graf: tombol "Tampilkan profil kolom" memanggil `/studio/api/alur/profil` (PK 3.5) dan menampilkan satu kartu per kolom (tipe, terisi, kosong + persen, unik, "(semua unik)", min/maks, histogram sederhana dari 5 nilai teratas); galat satu kolom tidak menggagalkan kartu lain; catatan bila baris/kolom dibatasi.
- Tombol "Minta saran AI" (+ kotak centang opsional "Sertakan contoh nilai", hanya berarti bila model AI lokal) memanggil `/studio/api/alur/saran` (PK 3.6); tiap usulan tampil dengan kolom, ringkasan langkah, dan alasan, dengan **Terima** atau **Tolak** satu per satu — tidak pernah dipasang otomatis. **Terima** pada node Bersihkan menambah langkah ke node itu; pada node lain, membuat node Bersihkan baru yang tersambung dari node terpilih lalu memuat langkah itu. Node Hasil tidak punya sisi keluar untuk disisipi, jadi tombol Terima dinonaktifkan di situ.
- Kedua pemanggilan manual lewat tombol (tidak otomatis saat memilih node), supaya anggaran waktu di `profil.py` dan pemanggilan AI di `saran_ai.py` hanya terjadi saat diminta pengguna.
- Berkas: `config/sps_studio/static/alurgraf.js`, `halaman.html` (CSS panel), `terjemahan.py` (+ JSON en/ja), `tests/e2e/uji_tampilan.py` (`uji_alur_graf` diperluas), `docs/35`. Tidak ada perubahan backend (API PK 3.5/3.6 sudah ada).
- **Perlu dilakukan setelah memperbarui**: tidak ada.

## 2026.12.19.13 · Fase 3 (PK 3.10): berkas .ald untuk alur v2

- **Ekspor/impor** (`sps_berkas/alur.py`, `POST /studio/api/alur/ekspor` `{graf, judul, sandi?, catatan?}`, `POST /studio/api/alur/impor` `{isi (base64), sandi?, peta_dataset?, judul?}`): satu graf alur v2 dibungkus sebagai berkas `.ald`, wadah biner yang sama dengan `.ald`/`.aldx` dashboard (`sandi.py`: AES-256-GCM + tanda tangan HMAC) — tanpa data, alamat server, atau koneksi.
- **Keamanan impor**: `dataset_id`/nama dataset yang tercatat di berkas (dibuat di mesin lain) HANYA informasi/saran, tidak pernah dipercaya untuk memilih dataset. Tiap node sumber harus dipetakan eksplisit (`peta_dataset`) ke dataset tujuan yang diverifikasi ulang (ADA & BOLEH diakses pengimpor) sebelum graf hasil pemetaan diperiksa ulang penuh (`alur.periksa`: batas 20 node, asiklik, satu database). Tanpa pemetaan lengkap, impor belum mengubah apa pun (`selesai: false` + daftar yang perlu dipetakan).
- Belum ada perubahan tampilan; kanvas (PK 3.8-3.9) akan memakai kedua API ini.
- **Perlu dilakukan setelah memperbarui**: tidak ada.

## 2026.12.19.12 · Fase 3 (PK 3.8): kanvas graf alur persiapan data

- **Studio > Persiapan data > Kanvas graf** (alur klasik tetap ada di tab sebelahnya): tambah node Sumber, Bersihkan, Gabung, Union, Pivot, Unpivot, Hasil; seret titik keluaran (kanan) ke titik masukan (kiri) node lain untuk menyambung (kurva); node baru otomatis tersambung dari node terpilih; Rapikan, zoom (tombol atau Ctrl + roda).
- Panel properti per node (dataset sumber, langkah Bersihkan yang bisa diurutkan/dihapus, kunci Gabung dengan usulan kolom sama nama, nilai Pivot, dst.) dan pilihan "Masuk" sebagai jalur papan ketik untuk menyambung.
- Pratinjau baris di node terpilih (hanya bagian hulunya yang diperiksa, jadi bagian lain yang belum lengkap tidak menghalangi), tombol Lihat SQL.
- Validasi tampil terus: siklus (sambungan berputar ditolak), gabung/union harus 2 sisi, satu database, batas 20 node, nama hasil; klik pesan untuk menuju node.
- **Simpan hasil** (satu hasil, graf hulunya dicatat di dataset) / **Simpan semua hasil**; **Muat graf** dari dataset hasil mengembalikan node beserta posisinya.
- Papan ketik: Delete menghapus node/sisi terpilih, Esc membatalkan, panah menggeser node (Shift = lompat besar), Enter memilih; ARIA pada tab mode, toolbar, node, status validasi.
- Berkas: `config/sps_studio/static/alurgraf.js` (baru), `halaman.html` (tab mode + CSS), `terjemahan.py` (+ JSON en/ja), `tests/e2e/uji_tampilan.py` (`uji_alur_graf`), `docs/35`. Tidak ada perubahan backend.
- Belum: profil kolom berhistogram & kartu saran AI (PK 3.5/3.6/3.9 bagian bawah), konversi alur klasik -> kanvas.

**Perlu dilakukan setelah memperbarui:** tidak ada (git: `git pull`, lalu `docker compose restart superset`).

## 2026.12.19.11 · Fase 3 (PK 3.5 + 3.6): profil kolom dan saran AI pembersihan

- **Profil kolom** (`sps_studio/profil.py`, `POST /studio/api/alur/profil` `{graf, node, kolom?}`): untuk node mana pun, per kolom: tipe, terisi, kosong (jumlah + persen), unik, min, maks, 5 nilai teratas. SELECT-nya sama dengan pratinjau node dan dibaca lewat RLS pengguna yang membuka (diuji di Superset sungguhan untuk tiap pengguna x bentuk graf). Batas: 100.000 baris pertama (`terpotong` bila mungkin lebih), 60 kolom, 20 detik (`tidak_lengkap` bila nilai teratas tak sempat dihitung).
- **Saran AI** (`sps_studio/saran_ai.py`, `POST /studio/api/alur/saran` `{graf, node, kolom?, nilai?}`): model lokal lebih dulu; hanya nama kolom + statistik yang dikirim, nilai sel (min/maks/teratas) hanya bila `nilai: true` dan modelnya lokal. Usulan dibatasi daftar putih (trim/besar/kecil/isi kosong, ubah tipe, filter kosong/tidak kosong) dan harus bisa disusun atas kolom node; tidak ada yang dipasang otomatis. Gagal/model mati/data bersih = `saran: []` dengan pesan jujur. Tercatat di audit AI.
- Belum ada perubahan tampilan; kanvas akan memakai kedua API ini.
- **Perlu dilakukan setelah memperbarui**: tidak ada.

## 2026.12.19.10 · Fase 3 (PK 3.7): API alur v2 per hasil

- `POST /studio/api/alur/pratinjau` (`graf`, `node` opsional): contoh baris sampai node mana pun, lewat RLS pengguna.
- `POST /studio/api/alur/simpan` (`graf`, `hasil`, `nama`; atau `semua: true`): simpan hasil sebagai dataset virtual, hak akses semua sumber (termasuk cabang) diwariskan; nama diperiksa dulu agar tidak setengah jadi.
- `GET /studio/api/alur/muat?dataset_id=`: graf yang dicatat di dataset hasil (`extra.aldx_alur`), atau `null`.
- Belum ada perubahan tampilan; alur lama (`/api/prep/*`) tetap berjalan.

**Perlu dilakukan setelah memperbarui:** tidak ada.
## 2026.12.19.9 · Fase 3: uji matriks hak akses alur v2 (PK 3.4)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Uji | `alur_uji.jalankan_nyata()` (dipanggil `sps_uji.py`): membuat database SQLite sementara, 7 dataset sumber, role & pengguna sungguhan (Gamma, Alpha, tanpa profil, akses sebagian, tanpa akses), lalu menguji 12 bentuk graf (sumber, bersihkan, gabung inner/left, kanan cabang & bersarang, union, pivot, unpivot, hasil ganda) x 5 pengguna: baris dataset tersimpan sesuai hitungan, tidak pernah melebihi pratinjau pengguna itu, role tanpa semua sumber tidak diberi dataset hasil, 6 graf yang membuang/mengubah kolom akses ditolak | [35](35-alur-v2-graf.md) |

### Diperbaiki

| Area | Perbaikan |
|---|---|
| Hak akses | Gabung bersarang di cabang kanan (mis. `jual ⨝ (cabang ⨝ target)`): aturan akses dataset terdalam kini terpenuhi lewat kolom kiri yang berpasangan dengan kunci cabang (`prep._entri_cabang`); sebelumnya penyimpanan ditolak padahal aman. Tidak ada kebocoran baris yang ditemukan |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.19.8 · Studio Bebas, paket 2: variabel hidup + AI Direktur Kreatif

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Dashboard & Story | **Variabel hidup**: klik kartu, peta, atau batang yang terikat mengubah judul, angka (KPI), grafik garis, dan narasi (token `{nama} {porsi} {total} {tumbuh} {tempo}`). Pilihan aktif tersimpan bersama kanvas; klik variabel tidak masuk riwayat urungkan | |
| Dashboard & Story | **AI Direktur Kreatif**: dari suasana/cerita yang ditulis pengguna, AI mengusulkan palet, font, dan judul dengan varian Gelap/Terang/Kontras. Hanya kolom dataset yang nyata, kontras teks dikoreksi server hingga ≥ 4,5:1, model lokal lebih dulu, tanpa model memakai mode kata kunci, satu klik bisa diurungkan | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.19.7 · Fase 3: cabang, union, pivot, unpivot (PK 3.3)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Persiapan data | Alur v2 kini mendukung **cabang di sisi kanan gabung** (sumber, bersihkan, gabung lain, union, pivot...), node **union** (kolom dicocokkan nama tanpa membedakan huruf besar/kecil, tipe disamakan lewat peta `tipe`, UNION ALL atau UNION), node **pivot** (nilai terpilih menjadi kolom) dan **unpivot** (kolom menjadi baris). Validasi baru: batas penyusunan ulang per hasil (sisi yang dipakai berulang) dan larangan langkah gabung/union/pivot/unpivot di dalam node bersihkan. Alur lama tetap menghasilkan SQL yang sama persis. Belum ada perubahan tampilan | [35](35-alur-v2-graf.md) |
| Hak akses | Dataset di cabang kanan ikut membatasi hasil (AND): aturan akses terpenuhi lewat kolom kunci gabung atau kolom bernama sama (union); hasil tanpa kolom akses ditolak seperti sebelumnya | [35](35-alur-v2-graf.md) |
| Uji | `alur_uji.py` (dipanggil `sps_uji.py`): gabung cabang bersarang, union, pivot, unpivot dijalankan di SQLite sementara, pemetaan hak akses, batas ekspansi | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.19.6 · Fase 3 awal: alur data v2 sebagai graf (PK 3.1 + 3.2)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Persiapan data | Fondasi **alur v2**: alur disimpan sebagai graf node (sumber, bersihkan, gabung, hasil) dengan validasi (asiklik, maks. 20 node, gabung tepat 2 sisi masuk, satu database). Alur lama (daftar langkah) otomatis terbaca sebagai graf satu garis dan menghasilkan SQL yang sama persis. Belum ada perubahan tampilan; kanvas alur, union, pivot, dan hasil ganda menyusul di paket berikutnya | [35](35-alur-v2-graf.md) |
| Uji | `sps_uji.py` kelompok *Persiapan data*: konversi alur lama → graf → SQL identik, dan aturan validasi | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.19.4 · README disegarkan

### Diperbaiki

| Area | Perubahan | Dokumen |
|---|---|---|
| Dokumentasi | `README.md` di akar repo disesuaikan dengan aplikasi saat ini: bagian *Navigasi: rel 6 tujuan* (isi tiap tujuan, `Ctrl + K`, kembali ke menu klasik), baris fitur Studio (tiga bagian, perintah cepat, popover jenis chart, Wawasan) dan Studio Bebas, preset tema **Lumen**, panel Asisten AI melayang, Beranda baru, serta ringkasan teknis & struktur folder (`sps_studio_bebas/`, `terjemahan.py`). Tidak ada perubahan perilaku aplikasi | [22](22-cangkang-aplikasi.md) |

### Perlu dilakukan setelah memperbarui

Tidak ada: hanya dokumentasi.

---

## 2026.12.19.3 · Terjemahan Fase 2 lengkap (PK 2.10)

### Diperbaiki

| Area | Perubahan | Dokumen |
|---|---|---|
| Bahasa | Teks Fase 2 yang sebelumnya tetap berbahasa Indonesia saat bahasa diganti ke English / 日本語 kini diterjemahkan: rel *Analisis* & *Studio Bebas*, kelompok & aksi Ctrl K (*Dashboard ini*), kartu *Siapkan ALDx* di Beranda, tombol & petunjuk Studio (rak data, cari chart, Mode lanjutan, Hapus chart), bilah perintah cepat (*Dilakukan*, *Disarankan AI*, *Urungkan*, hasil & contoh), dan tooltip menu ⋯ dashboard |
| Bahasa | **Kalimat Wawasan** (porsi terbesar, puncak, perubahan terakhir, lonjakan, pesan "data belum cukup") dan pesan perintah cepat (*Tampilkan 5 teratas*, *Jenis chart: …*, alasan jenis chart tidak cocok) diterjemahkan lewat pola; nama kolom, nilai, dan angka tetap apa adanya (angka ringkas masih memakai kata *juta/miliar*) |
| Uji | `sps_uji.py` kelompok *Terjemahan*: gagal bila teks baru di `app.js`/`beranda.js`/halaman Studio tidak ada di kamus, bila contoh kalimat Wawasan/perintah tidak lagi cocok polanya, atau bila `en.json`/`ja.json` belum dibangun ulang (`python config/sps_app/terjemahan.py`) |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.19.1 · Studio Bebas, paket 1: fondasi kanvas objek

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Dashboard & Story | Halaman baru **Studio Bebas** (`/studio-bebas/`, menu *Dashboard & Story*): kanvas tanpa grid kaku. Objek **teks, angka (KPI), chart, peta, filter, dan gambar** bisa digeser, diubah ukurannya (tarik sudut kanan-bawah), diberi lapisan (ke depan/belakang), digandakan, dan dihapus; keyboard: panah menggeser, Delete menghapus, Ctrl+Z mengurungkan. Inspektur di kanan mengatur isi & posisi objek terpilih. Objek *chart/peta* bisa menyematkan chart dari Studio Visual atau tampil sebagai contoh | |
| Dashboard & Story | **4 template** (Laporan Bersih, Esai Data, Peta Utama, Poster Arkade) dan **6 suasana warna x 3 varian** (terang, gelap, kontras) dengan huruf bawaan lokal. Kanvas disimpan di metadb (tabel `sps_kanvas`, ikut cadangan), hanya terlihat oleh pemilik & Admin; menyimpan butuh izin membuat dashboard. Variabel hidup, AI Direktur Kreatif, Story, dan Bagikan menyusul di paket berikutnya | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.19 · Perbaikan konteks Asisten AI

### Diperbaiki

| Area | Perubahan | Dokumen |
|---|---|---|
| Asisten AI | Objek aktif dan **filter global** di baris Konteks kini benar-benar diterima asisten. Sejak 2026.12.18.5 keduanya tampil di panel tetapi dibuang server | [10](10-asisten-ai.md) |
| Asisten AI | Filter rentang angka tampil benar (mis. *tahun = 2023 – 2025*, sebelumnya *[object Object]*); dashboard yang dikecualikan tidak lagi menampilkan filter global di baris Konteks | [10](10-asisten-ai.md) |
| Privasi | Model tanpa izin data (`kirim_data: false`) hanya menerima **nama kolom** filter. Nilai filter dan parameter alamat halaman tidak dikirim | [10](10-asisten-ai.md) |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset superset-worker` |

---

## 2026.12.18.25 · Kartu Wawasan di inspektur Studio (Fase 2, PK 2.9)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Studio | Tab **Wawasan** di inspektur (di samping Tampilan, Filter, Analitik): temuan otomatis dari data lembar kerja yang sedang tampil. Satu dimensi kategori: **porsi terbesar** (nilai, % dari total, porsi tiga teratas). Satu dimensi waktu (min. 3 periode): **puncak**, **perubahan terakhir**, dan **lonjakan terbesar** antar periode. Waktu + kategori: kategori **tumbuh tercepat** dan porsi terbesar pada periode terakhir | |
| Studio | Angka dihitung di server dari baris hasil yang sama dengan tabel **Lihat data** (tanpa kueri tambahan; hak akses dan RLS ikut). Kalimat disusun dari angka itu lewat templat, bukan ditulis model bahasa | |
| Studio | Jujur bila data kurang: satu baris, kurang dari 3 periode, ukuran bukan SUM/COUNT (porsi tidak dihitung), atau **Hitung** bukan Nilai asli (wawasan dimatikan) akan tampil sebagai keterangan, bukan kartu | |
| Studio | Tombol **Pasang ke lembar** menaruh kalimat temuan sebagai keterangan di bawah grafik (hanya di Studio; belum ikut tersimpan ke chart) | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.18.23 · Tinggi kotak chart di Studio Dashboard

### Diperbaiki

| Area | Perubahan | Dokumen |
|---|---|---|
| Studio Dashboard | Pilihan **Tinggi** pada kotak chart (Pendek … Sangat tinggi) sebelumnya tersimpan tetapi tidak mengubah tampilan; pratinjau selalu 190 px. Kini tinggi pratinjau mengikuti pilihan (otomatis = 190 px) dan chart digambar ulang saat diganti | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.18.21 · Aksi objek di satu menu ⋯ (Fase 2, PK 2.3)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Dashboard | Menu **⋯** di kepala dashboard menampung semua aksi: Ekspor ke PowerPoint, Ekspor berkas .aldx, Langganan laporan, Peringatan data, Sematkan (Admin), Riwayat versi, Tata ponsel, Tambah filter. Tombol PowerPoint di bilah atas dipindah ke sini | |
| Navigasi | Ctrl K menampilkan aksi dashboard yang sedang dibuka (kelompok *Dashboard ini*) | |
| Catatan | Aksi dataset (Ekstrak, Jejak, RLS, Buat alur) dan chart (Lihat data, Mode lanjutan, Tambah ke dashboard) belum dipindah; menunya tetap di tempat lama | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.18.20 · Ctrl K mengindeks tujuan & nama lama (Fase 2, PK 2.4)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Navigasi | Palet **Ctrl K** kini memuat 6 **tujuan** (Beranda, Data, Analisis, Dashboard, Asisten, Kelola; hanya yang boleh dilihat pengguna) di samping semua halaman. Tiap halaman bertanda **Tujuan › Halaman** (mis. *Data › Persiapan data*), sehingga mengetik nama tujuan menampilkan seluruh isinya | |
| Navigasi | Nama lama dan sinonim ikut dicari (mis. *alur*, *pipeline* → Persiapan data; *sumber* → Hubungkan data; *rls* → Hak akses data; *embed* → Sematkan). Nama Indonesia asli tetap dicari walau antarmuka berbahasa Inggris/Jepang | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.18.19 · Popover jenis chart Studio (Fase 2, PK 2.7)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Studio | Pemilih jenis chart di inspektur (tab Tampilan) kini **popover**: tombol menampilkan ikon + nama jenis aktif; daftarnya hanya memuat jenis yang **cocok dengan kolom di rak** (aturan `ATURAN_TANDA`), ditambah *Otomatis* dan jenis yang sedang dipakai; rekomendasi bertanda ★. Bisa dengan keyboard (↑ ↓ Home End, Enter/Spasi memilih, Esc menutup), memakai peran ARIA listbox/option, tampil di mode terang & gelap, dan diterjemahkan id/en/ja. Perilaku data tidak berubah | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.18.18 · Perintah cepat Studio dengan AI (Fase 2, PK 2.8)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Studio | Kalimat bebas yang tidak dikenali pengurai cepat kini diteruskan ke model AI (lokal lebih dulu). Hasilnya ditandai **disarankan AI** beserta alasan singkat dan tetap bisa **Urungkan**. AI hanya menerima nama kolom + spec (tanpa baris data), hanya boleh memakai kolom yang ada di dataset, nilai filter dicek ke data, dan spec hasil divalidasi (`dari_dict` + `periksa_tanda`) sebelum dipasang. Model mati/lambat (maks. 45 dtk)/jawaban tak sah = pesan jujur + 3 contoh, tanpa perubahan | |
| Studio | "Per bulan" belum ada: spec lembar belum punya butir waktu, jadi tidak ditambahkan | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.18.16 · Bilah perintah cepat Studio (Fase 2, bagian 5)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Studio | Kotak **Perintah cepat** di atas kanvas mengubah lembar dari kalimat pendek (Indonesia/Inggris): *urutkan dari terbesar/terkecil*, *5 teratas*, *jadikan garis/batang/pie/tabel…*, *bandingkan dengan tahun lalu*, *hanya Jawa Barat* (nilai dicek ke data), *tampilkan/sembunyikan label*, *hapus filter*. Hasil tampil sebagai "Dilakukan: …" dengan tombol **Urungkan**. Kalimat tidak dikenali tidak mengubah apa pun dan menampilkan contoh; jenis chart yang tidak cocok dengan isi rak ditolak beserta alasannya. Nilai ganda (ada di beberapa kolom) ditanyakan lewat chip pilihan | |
| API | `POST /studio/api/perintah` (tidak menyimpan apa pun; kueri tetap lewat jalur biasa sebagai pengguna yang login). Belum memakai model AI untuk kalimat bebas | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.18.15 · Studio tiga bagian (Fase 2, bagian 4)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Studio | Tab **Lembar kerja** kini tiga bagian: **rak data** di kiri (220 px, bisa dilipat jadi 48 px; memuat sumber data, hierarki, dimensi, ukuran, dan chart tersimpan), **kanvas** di tengah, dan **inspektur** di kanan (244 px) dengan tab **Tampilan** (Marks, Tampilkan saya, Saran), **Filter**, dan **Analitik**. Kanvas jauh lebih lebar di layar 1280 px. Cara kerja seret-lepas dan spesifikasi lembar tidak berubah | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.18.14 · Uji tampilan mengikuti rel menu

### Diperbaiki

| Area | Perubahan | Dokumen |
|---|---|---|
| Pengujian | `uji_tampilan.py` menghitung item rel (6 tujuan) dan memeriksa tab tujuan Data, bukan lagi 15+ item menu lama. Tanpa perubahan perilaku aplikasi | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull` |

---

## 2026.12.18.13 · Beranda baru (Fase 2, bagian 3)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Beranda | Di bawah salam ada kalimat status (jumlah dashboard, chart, dataset). Empat **contoh pertanyaan** untuk Asisten AI menyesuaikan peran (pembuat, pembaca saja, Admin) dan langsung membuka panel AI. Bagian **Lanjutkan** menampilkan 3 yang terakhir dibuka. Kartu **Wawasan** disiapkan sebagai ruang kosong bertanda (diisi di fase berikutnya) | [22](22-cangkang-aplikasi.md) |
| Bahasa | Semua teks baru tersedia dalam Inggris & Jepang | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.18.12 · Label rel tidak terpotong

### Diperbaiki

| Area | Perubahan | Dokumen |
|---|---|---|
| Cangkang | Label di rel menu (mis. "Dashboard") muat penuh: huruf 10 px dan ruang sisi rel dipersempit | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.18.11 · Rel menu 6 tujuan (Fase 2, bagian 2)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Cangkang | Di layar lebar, menu samping kini **rel 68 px**: satu ikon per tujuan (Beranda, Data, Analisis, Dashboard, Asisten, Kelola; hanya yang boleh dilihat akun itu). Halaman lain dalam tujuan yang sama tampil sebagai **tab** di atas isi (mis. Data: Dataset, Persiapan data, Jejak data…). Alamat, izin, dan tautan lama tidak berubah; ponsel tetap memakai laci menu lama | [22](22-cangkang-aplikasi.md) |
| Cangkang | Kembali ke menu lama kapan saja: **Ctrl K › Ganti tampilan menu** atau buka `/app/?nav=klasik` (`?nav=rel` untuk rel lagi) | [22](22-cangkang-aplikasi.md) |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.18.10 · Fondasi navigasi 6 tujuan (Fase 2, bagian 1)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Cangkang | Setiap item menu kini punya **tujuan**: Beranda, Data, Analisis, Dashboard, Asisten, atau Kelola (`SPS.tujuan`). Id, alamat, izin, dan tautan `/app/?p=…` lama **tidak berubah**; tampilan menu belum berubah. Rel kiri satu-ikon-per-tujuan dan tab di halaman tujuan menyusul di versi berikutnya | [22](22-cangkang-aplikasi.md) |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.18.9 · Terjemahan & panduan Fase 1 (bagian 9)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Bahasa | Teks baru panel AI ("Konteks") tersedia dalam Inggris & Jepang | |
| Panduan | Panel AI melayang + Konteks, penanda rencana, dan filter global satu kali muat dijelaskan | [10](10-asisten-ai.md), [22](22-cangkang-aplikasi.md), [25](25-berkas-filter-global-ulasan.md) |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.18.8 · Inter variabel (Fase 1, bagian 8)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Tampilan | Huruf Inter kini satu berkas variabel (`inter-latin-wght-normal.woff2`, 48 KB, berat 100–900), menggantikan dua berkas statis 400/700; berat 500/600 kini tampil sebenarnya. Lisensi SIL OFL, dibundel lokal (tanpa CDN saat berjalan) | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.18.7 · Halaman Superset bergaya Lumen + uji visual (Fase 1, bagian 7)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Tampilan | Tabel daftar, modal, menu, tombol/isian, garis Explore dan SQL Lab mengikuti gaya Lumen (sudut halus, garis tipis, bayangan lembut). Hanya kulit; tata letak tidak berubah | |
| Pengujian | `uji_tampilan.py` memotret 6 halaman × tema terang/gelap ke artefak CI (`hasil/visual-*.png`) dan memeriksa tema berganti serta tidak ada luapan ke samping | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.18.6 · Filter global tanpa muat ulang (Fase 1, bagian 6)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Filter global | Cangkang menyiapkan filter global **sebelum** dashboard dimuat, jadi dashboard terbuka dengan satu navigasi (dulu: muat polos, lalu dimuat ulang dengan filter). Bila server lambat (> 1,5 dtk) atau gagal, dashboard dibuka seperti biasa dan jaring pengaman lama tetap bekerja | |
| Cache | Pemanasan cache terjadwal sudah ada di Pusat Kendali › Cache (bawaan mati); tidak ada perubahan | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.18.5 · Asisten AI sebagai partner yang melayang (Fase 1, bagian 5)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Asisten AI | Panel kini **melayang** di atas isi sebagai kartu (isi tidak menyempit lagi di layar lebar, dan sedikit diredupkan saat panel terbuka). Di ponsel tetap layar penuh | [10](10-asisten-ai.md) |
| Asisten AI | Baris **Konteks** di panel: objek yang sedang dibuka (Dashboard, Chart, Studio…) dan filter global yang aktif. Keduanya ikut dikirim ke asisten, sehingga "jelaskan ini" langsung merujuk ke objek yang benar | [10](10-asisten-ai.md) |
| Asisten AI | Kartu **Rencana perubahan** diberi penanda **+** (tambah), **~** (ubah), **−** (buang) di tiap baris | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.18.4 · Pengukur kinerja (Fase 1, bagian 4)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Pengujian | `tests/e2e/uji_kinerja.py`: mengukur waktu Beranda dan dashboard (cache dingin & hangat) dan lebar kanvas Studio pada layar 1280 × 800; hasil di `tests/e2e/hasil/kinerja.json` (artefak CI). Batas atas yang longgar menggagalkan uji; sasaran rencana (mis. dashboard hangat ≤ 1,5 dtk, kanvas ≥ 640 px) hanya dilaporkan sampai fasenya selesai | |

Tidak ada perubahan perilaku aplikasi.

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull` |

---

## 2026.12.18.3 · Aturan desain chart & filter horizontal (Fase 1, bagian 3)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Asisten AI | **7 aturan desain chart** menyaring saran Auto chart/dashboard: sebar butuh ≥ 8 titik, kolom kode (0–4) tidak dipakai sebagai sumbu garis/angka, garis dengan > 90 titik diberi rata-rata bergerak + tren, pie hanya 2–6 bagian tanpa bagian dominan (≥ 85%) dan selain itu menjadi batang, batang diurutkan & maksimal 15 teratas, dua ukuran berskala beda > 50× tidak digabung, chart kosong/satu kategori dibuang | [10](10-asisten-ai.md) |
| Dashboard | Dashboard baru dari Studio dan Asisten AI memakai **filter horizontal** (baris di atas, lebih lega untuk chart). Dashboard yang sudah ada tidak berubah | [12](12-studio-visual.md) |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.18.2 · Kepala dashboard ringkas & Beranda lebih cepat (Fase 1, bagian 2)

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Dashboard | **Riwayat versi, Tata ponsel, Tambah filter** pindah ke satu menu **⋯** di kepala dashboard (papan ketik: Enter membuka, Esc menutup). Fungsinya sama | [26](26-langganan-versi-ponsel-lihat-sebagai.md) |
| Kinerja | Pemeriksaan "versi terbaru" tidak lagi menahan Beranda: dijawab segera dan diperiksa di latar belakang (dulu bisa menunggu hingga 3 detik tanpa internet). Hasil "Siapkan ALDx" disimpan 5 menit | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |

---

## 2026.12.18 · Lumen: tampilan baru (Fase 1, bagian 1)

Bagian pertama rencana pengembangan "ALDx baru" (Sprint 1): dasar tampilan yang akan dipakai semua halaman berikutnya.

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Tema | **Preset "Lumen"** di Pusat Kendali › Identitas & Tema: kanvas abu sangat terang, tinta hampir hitam, satu aksen pink, sudut 12 px. Preset lama tetap ada dan tampilan yang sudah dipilih tidak berubah | [09](09-identitas-tema.md) |
| Huruf | Pilihan huruf **Inter (Lumen)**, dibundel lokal (tanpa internet; berat 400 dan 700) + opsi sudut "halus" (12 px) | [09](09-identitas-tema.md) |
| Cangkang | Warna abu cangkang /app/ kini netral (tanpa semburat biru); mode gelap memakai hitam netral dan mengikuti warna aksen tema, bukan biru tetap | |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull`, lalu `docker compose restart superset` |
| Mencoba Lumen | Pusat Kendali › Identitas & Tema › Preset › Lumen › Simpan |

---

## 2026.11.20.5 · Lupa / ganti username & password

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Akun | **`scripts\atur-password.cmd`**: klik dua kali untuk mengatur ulang password akun login ALDx sekaligus membuka kunci akun | [scripts/CARA-ATUR-PASSWORD.md](../scripts/CARA-ATUR-PASSWORD.md) |
| Layanan | **`scripts\ganti-password-layanan.cmd`** (`.ps1`): lihat (`-Lihat`) atau ganti user/password ClickHouse (ALDx Engine), PostgreSQL metadata, Redis, SMTP. Semua tempat yang memakainya ikut disamakan (`.env`, layanan itu sendiri, koneksi ALDx Engine di aplikasi), `.env` dicadangkan, dan semuanya dikembalikan otomatis bila ada langkah yang gagal | [14 §4.4](14-akun-dan-akses.md) |

### Diperbaiki

| Masalah | Penyebab & perbaikan |
|---|---|
| Petunjuk mengganti password ClickHouse dengan `ALTER USER` (docs/14) tidak berfungsi | user ClickHouse dibuat ulang dari `.env` setiap container menyala; petunjuk diganti dengan skrip di atas |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama |
| git | `git pull` (skrip langsung bisa dipakai; tidak perlu restart) |

---

## 2026.11.20.4 · Orchestrator Asisten AI

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Asisten AI | **Orchestrator** (`sps_ai/orkestrator.py`): chip baru **Otomatis** (bawaan) memilih peran ahli untuk SETIAP pertanyaan tanpa memanggil model AI. Dasarnya: perintah ubah yang dikenali, kata kunci tiap bidang (*bagaimana cara…* → /panduan, chart/angka → /analis, dataset/SQL/koneksi → /data-engineer, warna/tema → /ahli-ui-ux, CPU/RAM/server → /hw-engineer), halaman yang dibuka, dan kelanjutan percakapan (*ya*, *lanjut*). Hanya peran yang boleh dipakai akun itu. Setiap jawaban menampilkan *Dijawab /peran · alasan*. Chip peran atau `/peran` tetap memaksa peran tertentu | [23 §2](23-asisten-ai-peran-ahli.md#2-peran-ahli) |
| Dokumentasi | README, manual (00, 10, 12, 32, 33, 34), tutorial & bahan ajar, **bantuan di aplikasi** (tombol `?`, Indonesia/English/日本語) dan semua PDF disesuaikan dengan Studio sebagai satu editor chart, ALDx Rencana, tombol Tambah filter, dan Orchestrator | [00](00-mulai-di-sini.md) |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama, lalu `Ctrl + F5` |
| git | `git pull`, `docker compose restart superset superset-worker superset-beat`, `Ctrl + F5` |

---

## 2026.11.20.3 · Asisten AI jujur soal yang dibuat

### Diperbaiki

| Masalah | Penyebab & perbaikan |
|---|---|
| Di `/data-engineer`, tombol saran *Buat chart dari data tadi* → *yes* → AI menjawab "chart has been created", padahal tidak ada chart | peran itu tidak punya alat pembuat chart, tetapi sarannya tetap ditawarkan, dan model kecil mengarang hasilnya. Kini: (1) saran lanjutan hanya yang alatnya dimiliki peran aktif; (2) jawaban yang mengaku membuat/mengubah/menyimpan **tanpa memanggil alat** (saat pengguna meminta tindakan atau menjawab *ya/yes*) diganti pesan jujur *Belum ada yang dibuat* + arahan **/analis**; (3) instruksi peran tanpa alat chart menyatakan batasnya |
| Model lokal kecil menjawab dalam bahasa Inggris | instruksi diakhiri penegasan bahasa jawaban (bagian paling diingat model kecil) |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama, lalu `Ctrl + F5` |
| git | `git pull`, `docker compose restart superset superset-worker superset-beat`, `Ctrl + F5` |

---

## 2026.11.20.2 · AI lokal tangguh untuk model kecil

Ditemukan saat menguji Asisten AI dengan model lokal Gemma-4-e4b di laptop tanpa GPU (±2–4 menit per langkah).

### Diperbaiki

| Masalah | Penyebab & perbaikan |
|---|---|
| *"…pengguna bisa memilih saluran penjualan untuk semua grafik"*: AI bertanya "kolom apa?" padahal kolomnya disebut | model kecil memanggil `rencanakan` tanpa mengisi kolom. Kini kolom **ditebak dari kalimat pengguna** (hanya kolom milik chart di dashboard itu, frasa terpanjang; kembar → tetap bertanya). Kartu rencana menyebut *kolom ditebak dari kalimat Anda* |
| Setelah rencana dibuat, model butuh satu langkah lagi (menit di CPU) dan kadang menjawab dalam bahasa Inggris | setelah `rencanakan` menghasilkan pratinjau atau pertanyaan balik, **jawaban disusun ALDx langsung** (tanpa putaran model berikutnya) |
| Chat tertahan beberapa menit di belakang **ringkasan AI otomatis** dashboard, lalu pindah ke model lain yang gagal dimuat | ringkasan otomatis kini **prioritas rendah**: tidak dijalankan bila server lokal sedang dipakai atau ada chat menunggu (*klik Perbarui nanti*). Saat server lokal sibuk/terlalu lama, model cadangan tidak lagi dipilih dari server yang sama (antreannya sama dan memaksa ganti model) |
| *"terlalu lama menjawab"* untuk model lokal di CPU | `batas_detik_lokal` bawaan 240 → **420 dtk** per langkah |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama, lalu `Ctrl + F5` |
| git | `git pull`, `docker compose restart superset superset-worker superset-beat`, `Ctrl + F5` |
| `config\ai.yaml` sudah diubah sendiri | naikkan `batas_detik_lokal` ke 420 bila masih 240 |

---

## 2026.11.20 · Asisten AI mengubah dashboard & chart, Studio Visual satu pintu chart, AI lokal stabil

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Studio | **Studio Visual = satu-satunya tempat membangun & mengedit chart.** Menu *Daftar chart* dihapus; panel *Chart tersimpan* memuat semua chart (dengan cari), tombol **Mode lanjutan** membuka Explore bila perlu. *Tambah chart*, daftar chart, Explore dari dataset, tombol *Edit chart*, cari `Ctrl + K` dan tautan Asisten diarahkan ke Studio | [12](12-studio-visual.md#satu-tempat-untuk-membangun--mengedit-chart) |
| Studio | **Chart dari editor lanjutan dibuka sebagai lembar kerja** (jenis umum, metrik AGREGAT/tersimpan, filter sederhana; sisanya tetap Mode lanjutan); perubahan di Mode lanjutan terdeteksi (dibangun ulang, atau peringatan sebelum menimpa); chart Asisten AI semua jenis dibangun dengan pembangun Studio | [12](12-studio-visual.md#satu-tempat-untuk-membangun--mengedit-chart) |
| Studio | **Susun dashboard membuka semua dashboard yang boleh Anda ubah** (editor Superset, Asisten AI, impor) dan menyimpannya **tanpa kehilangan isi**: kolom, markdown, tab bertingkat jadi kotak 🔒 terkunci yang disalin utuh; lebar/tinggi bebas, judul pengganti, baris di luar tab, filter editor, skema warna & klik-filter dipertahankan; cakupan semua filter dihitung ulang sehingga chart baru ikut terfilter | [12 §2](12-studio-visual.md#membuka--menyimpan-dashboard-dari-mana-pun-tanpa-kehilangan-isi) |
| Asisten AI | **Model lokal**: token server lokal (LM Studio *Require Authentication*) diisi di Sambungkan AI; status jujur (*butuh token*, *token ditolak*); model yang sedang dimuat ditandai *· dimuat* & didahulukan; **antrean** satu permintaan sekaligus per server lokal (chat, ringkasan, uji tidak berebut) | [28 §2.3](28-sambungkan-asisten-ai.md#23-lm-studio-ada-tampilan-mudah-dipantau) |
| Dashboard | **Tambah filter** langsung di kepala dashboard (pemilik/Admin): pilih kolom (*N dari M chart*), pratinjau, Simpan, notifikasi dengan **Urungkan**; filter baru langsung dipakai filter global | [25 §2a](25-berkas-filter-global-ulasan.md#2a-tambah-filter-langsung-di-dashboard) |
| Asisten AI | **ALDx Rencana fase 4**: tambah ukuran/dimensi terdefinisi & ganti label kolom dataset, buat/ubah/hapus story, **hapus chart/dashboard** dengan snapshot `.ald` (Urungkan mengimpornya kembali, chart dipasang lagi di dashboard-nya); tombol **Unduh .ald (sebelum)** di setiap perubahan tersimpan (snapshot dihapus otomatis setelah 7 hari); perintah juga dipahami tanpa model AI | [23 §2b](23-asisten-ai-peran-ahli.md#2b-mengubah-dashboard--chart-lewat-asisten-aldx-rencana) |
| Asisten AI | **ALDx Rencana**: `/analis` bisa menambah/menghapus filter dashboard (otomatis berlaku di semua chart yang punya kolomnya), mengganti judul dashboard/chart, mengubah jenis chart, serta menambah/mengeluarkan chart di dashboard. Selalu lewat kartu **Rencana perubahan** → **Simpan perubahan** → **Urungkan**. Perintah umum dipahami **tanpa model AI**; bila informasi kurang, Asisten bertanya dengan tombol pilihan | [23 §2b](23-asisten-ai-peran-ahli.md#2b-mengubah-dashboard--chart-lewat-asisten-aldx-rencana) |

### Diperbaiki

| Masalah | Penyebab & perbaikan |
|---|---|
| Editor chart (Explore) terpotong di kanan, chart tidak terlihat, pada layar sempit atau saat panel AI terbuka | Explore butuh lebar minimal ±1130 px. Kini: bingkai 900–1180 px → panel kiri dipersempit; < 900 px → chart di atas, sumber data & kontrol bertumpuk di bawahnya |
| Asisten AI: *Model '…' mengembalikan error (400)* dengan LM Studio | LM Studio memutus permintaan (`terminated`) saat model diganti/dibongkar. Kini dikenali sebagai galat sementara (dicoba ulang/dialihkan), dan model cadangan tidak lagi dipilih dari server lokal yang sama. *Failed to load model* diberi pesan jelas |
| Jejak audit Asisten AI (`sps_ai_log`) tidak tercatat untuk model lokal yang ditemukan otomatis | id model lebih dari 64 huruf; kini dipotong |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama (Next-Next), lalu `Ctrl + F5` |
| git | `git pull`, `docker compose restart superset superset-worker superset-beat`, `Ctrl + F5` |
| Memakai LM Studio | Server Settings: matikan *Only Keep Last JIT Loaded Model* (atau muat satu model lewat *Load Model*) agar permintaan tidak diputus saat model berganti |

---

## 2026.11.14.4 · Perbaikan pemasang: port web bentrok

### Diperbaiki

| Masalah | Penyebab & perbaikan |
|---|---|
| Pasang gagal di *Menyalakan semua container*: *Bind for 127.0.0.1:8089 failed: port is already allocated* (`sps_gateway`) | port 8088 dipakai program lain, wizard otomatis memilih 8089, padahal 8089 adalah port diagnosa web ALDx (`NODE_WEB_PORT`). Kini port web otomatis melewati semua port ALDx (8089, 5433, 8124, 6379); isian port web yang bentrok ditolak dengan pesan jelas; pemasangan yang terlanjur memakai 8089 dipindah otomatis ke port bebas berikutnya saat `PASANG.cmd` dijalankan lagi |

### Perlu dilakukan setelah memperbarui

| Keadaan | Langkah |
|---|---|
| Pemasangan sempat gagal karena port 8089 | ambil versi ini (`git pull` / Setup terbaru), jalankan `PASANG.cmd` lagi di folder yang sama; alamat web baru tertulis di halaman Selesai (mis. `http://localhost:8090`) |
| Sudah terpasang normal | tidak ada |

---

## 2026.11.14.3 · Perbaikan pemasang: akun admin

### Diperbaiki

| Masalah | Penyebab & perbaikan |
|---|---|
| Pasang berhenti di *Membuat akun admin* dengan *Error: Got unexpected extra argument (…)*, lalu login tidak bisa karena akun admin belum ada | nama Superadmin tiga kata atau lebih (mis. *Budi Santoso S*), atau password berisi spasi / karakter `$ * ;`, terpecah saat dikirim ke container. Akun admin kini dibuat oleh `config/sps_buat_admin.sh` sehingga nilai sampai utuh |

### Perlu dilakukan setelah memperbarui

| Keadaan | Langkah |
|---|---|
| Pemasangan sempat gagal di *Membuat akun admin* | ambil versi ini (`git pull`, atau unduh Setup terbaru), lalu jalankan `PASANG.cmd` / Setup lagi di folder yang sama; data yang sudah terbentuk dipakai, akun admin dibuat |
| Sudah terpasang normal | tidak ada |

---

## 2026.11.14.2 · Ringkasan AI otomatis, skenario what-if, mini-chart tooltip, uji tampilan

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Asisten AI | **Ringkasan AI otomatis** saat dashboard dibuka: chip ✦ di bilah atas → 3–5 poin berangka + *Perlu perhatian*, **Perbarui**, **Tanya lanjut**. Sesuai hak akses (RLS), hanya model yang boleh membaca angka, model cadangan, disimpan 60 menit. `ai.yaml`: `ringkasan_dashboard` (`otomatis`/`klik`/`mati`), `ringkasan_menit` | [23 §1c](23-asisten-ai-peran-ahli.md#1c-ringkasan-ai-otomatis-di-dashboard) |
| Studio | **Simulasi what-if bisa disimpan sebagai skenario**: centang *Simpan sebagai skenario* → chart berisi `(agregat) × faktor`, berlabel mis. `SUM(total) (+10%)` | [12](12-studio-visual.md#simulasi-what-if) |
| Studio | **Mini-chart di tooltip** Batang/Pie: tren 12 bulan terakhir kategori di bawah kursor | [12](12-studio-visual.md#tooltip-kaya) |
| Pengujian | **Uji tampilan otomatis di CI** (workflow *uji* di setiap pull request): ALDx dipasang dari nol di Linux, `sps_uji.py` + uji Playwright (`tests/e2e`); `scripts/uji-ci.sh` | [pengujian §1b](pengujian/README.md#1b-uji-tampilan-otomatis-ci) |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama (Next-Next), lalu `Ctrl + F5` |
| git | `git pull`, `docker compose restart superset superset-worker superset-beat`, `Ctrl + F5` |
| Memakai model AI berbayar | pertimbangkan `ringkasan_dashboard: klik` di `config\ai.yaml` agar ringkasan hanya dibuat saat diminta |

---

## 2026.11.14 · Ambang berwarna, template per bidang, rilis per versi

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Studio | **Ambang** (format bersyarat) untuk Angka, Angka + tren, dan Tabel: hijau ▲ bila nilai ≥ batas hijau, merah ▼ bila ≤ batas merah; ikut tersimpan ke chart & dashboard (warna mengikuti tema/mode gelap) | [12](12-studio-visual.md#ambang-format-bersyarat) |
| Dashboard | **Template per bidang**: *Penjualan*, *Keuangan*, *SDM*, *Operasional*; kolom dipilih dari nama (mis. *omzet*, *biaya*, *departemen*, *durasi*), ukuran utama bisa *Otomatis* | [12 §2](12-studio-visual.md#2-susun-dashboard) |
| Rilis | **Rilis tetap per versi** `v<VERSI>` di GitHub (tag = commit build) + **`ALDx-SHA256.txt`** (sidik SHA-256 semua berkas, termasuk offline) di rilis *terbaru*, *offline*, dan `v<VERSI>`; catatan rilis diambil dari dokumen ini | [29 §1](29-versi-pembaruan-hapus-total.md#versi-yang-bisa-dicocokkan-dengan-rilis-github) |
| Beranda | Nomor versi di bawah Beranda kini tautan ke rilis versi itu; *Unduh installer* membuka rilis versi terbaru | [29](29-versi-pembaruan-hapus-total.md) |
| Dokumentasi | Bab 32 menjadi **Peta fitur & peta jalan** (tanpa perbandingan dengan produk lain); tutorial, bahan ajar, peta menu, alur pelatihan, README diperbarui | [32](32-peta-fitur.md) |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| ALDx-Setup.exe / Offline | jalankan installer versi baru di atas instalasi lama (Next-Next), lalu `Ctrl + F5` di browser |
| git | `git pull` lalu `docker compose restart superset superset-worker superset-beat`, `Ctrl + F5` |
| Semua | opsional: periksa unduhan dengan `Get-FileHash` terhadap `ALDx-SHA256.txt` |

---

## November 2026 · BI lanjutan

### Baru

| Area | Perubahan | Dokumen |
|---|---|---|
| Sematkan | Dashboard tampil di web/aplikasi lain (`<iframe>` + token tamu), **RLS per penonton**, filter dari URL, hanya domain yang diizinkan | [30](30-sematkan-dashboard.md) |
| Tema | Preset **Neon malam** (gelap, pink + cyan), **warna aksen kedua**, kombinasi warna manual, warna teks otomatis paling kontras, palet chart *ALDx Neon* | [09](09-identitas-tema.md) |
| Studio | **Saran chart** mencakup hampir semua jenis (bukan 1–2), masing-masing berlabel jenis | [12](12-studio-visual.md), [10](10-asisten-ai.md) |
| Studio | **Hierarki dimensi** (provinsi › kabupaten › kecamatan › …): klik chart untuk menelusuri, ◂/▸ naik/turun level | [12](12-studio-visual.md#hierarki-dimensi-telusur-bertingkat) |
| Studio | **Objek desain dashboard**: Teks (10 huruf lokal, ukuran, warna, latar, rata), Gambar (unggah), Garis pemisah | [12](12-studio-visual.md#objek-desain-teks-gambar-garis) |
| Filter global | Nilai dipilih dari **daftar yang bisa dicari** (RLS berlaku), **chip filter aktif** di bilah atas, *Kecualikan dashboard ini* | [25](25-berkas-filter-global-ulasan.md) |
| Dashboard | Klik-filter antar-chart, **drill to detail**, **drill by** aktif bawaan | [12](12-studio-visual.md) |
| Studio | **Hierarki seret-tumpuk**: seret satu dimensi ke atas dimensi lain → beri nama; seret ke atas hierarki = tambah level | [12](12-studio-visual.md#hierarki-dimensi-telusur-bertingkat) |
| Studio | **Tampilkan saya** tidak lagi mematikan jenis saat kolom berlebih: kolom ekstra tidak dipakai & ditandai pudar (±19 dari 23 jenis aktif dengan 3 dimensi) | [12](12-studio-visual.md#tampilkan-saya-dengan-banyak-kolom) |
| Analitik | Opsi baru: **rata bergerak**, **garis rata-rata**, **median**, **target**, **tertinggi & terendah** (ikut tersimpan ke chart Superset); tombol **Siapkan agar analitik aktif** | [17 §4](17-katalog-chart-peta-prediksi.md#4-analitik-prediktif) |
| Studio | **+ Ukuran / + Dimensi**: definisikan ukuran (rumus agregat) & dimensi (rumus per baris), dengan uji rumus | [12](12-studio-visual.md#ukuran--dimensi-terdefinisi) |
| Dashboard | **Telusuri ke dashboard lain** (drill-through): filter & klik-filter aktif dibawa ke dashboard lain | [25 §2b](25-berkas-filter-global-ulasan.md) |
| Studio | **N teratas** (Top N) | [12](12-studio-visual.md#n-teratas-top-n) |
| Studio | **Kalkulasi cepat**: *% dari total* & *Kumulatif* (pilihan **Hitung**), ikut tersimpan ke chart | [12](12-studio-visual.md#kalkulasi-cepat--dari-total-kumulatif--yoy) |
| Studio | **Skala warna sel** pada Tabel; **Kelompokkan nilai…** (klik kanan dimensi → kelompok bernama tanpa menulis rumus) | [12](12-studio-visual.md#skala-warna-tabel) |
| Dashboard | **Dari template…**: Ringkasan eksekutif, Tren & ramalan, Perbandingan kategori; kolom dipilih otomatis, kanvas & filter terisi | [12 §2](12-studio-visual.md#2-susun-dashboard) |
| Studio | Kalkulasi cepat **% vs tahun lalu (YoY)**; batang mendatar tersimpan kini terbesar di atas (sama dengan pratinjau) | [12](12-studio-visual.md) |
| Dashboard | **Tampilan tersimpan** (bookmark): simpan keadaan filter dengan nama, buka lagi satu klik | [25 §2c](25-berkas-filter-global-ulasan.md) |
| Dashboard | Menu **Peringatan data**: email bila angka melewati ambang | [26 §1b](26-langganan-versi-ponsel-lihat-sebagai.md) |
| Data | Halaman **Jejak data** (lineage): sumber → dataset → chart → dashboard, untuk melihat dampak sebelum mengubah dataset | [26 §7](26-langganan-versi-ponsel-lihat-sebagai.md) |
| Dashboard | **Label kesegaran data** di bilah atas (*Data: 2 jam lalu* / *Data langsung*), rincian per dataset | [26 §7b](26-langganan-versi-ponsel-lihat-sebagai.md) |
| Studio | **Simulasi what-if**: geser satu ukuran −50%…+100% (hanya pratinjau) | [12](12-studio-visual.md#simulasi-what-if) |
| Asisten AI | Pertanyaan yang prosesnya mati (server dimulai ulang / pekerja web didaur ulang) kini dilaporkan *"Proses Asisten terhenti"* dalam ±45 detik, tidak lagi menunggu selamanya | [23](23-asisten-ai-peran-ahli.md) |
| Dokumentasi | README ditulis ulang (lebih menarik & mudah dipahami); **[Peta menu per level](33-peta-menu-per-level.md)** (29 menu); **[Alur pelatihan](bahan-ajar/alur-pelatihan.md)**; tutorial & bahan ajar kini mencakup semua menu (Daftar chart, Langganan laporan, Peringatan data, Auto chart, Jejak data, Sematkan, Kesehatan kueri, SSO, dll.) dengan latihan **T1…**, kunci, dan kuis tambahan | [33](33-peta-menu-per-level.md) |
| Asisten AI | Menyesuaikan diri dengan model apa pun: blok `<think>` dibuang, **mode teks** untuk model tanpa function calling, **ringkas otomatis** untuk model berkonteks kecil, tabel markdown dirender rapi | [23](23-asisten-ai-peran-ahli.md) |
| Asisten AI | Keamanan: pertahanan *prompt injection*, rahasia disamarkan di jawaban, maks. 12 objek baru per pertanyaan, maks. 60 pertanyaan/pengguna/jam (Admin bebas) | [23](23-asisten-ai-peran-ahli.md), [27](27-daftar-periksa-audit-keamanan.md) |
| Asisten AI | Andal di semua jenis model: **coba ulang** saat penyedia sibuk (429/5xx, mis. Gemini 503), **beralih otomatis ke model cadangan** (aturan privasi dijaga), pesan galat per jenis | [23](23-asisten-ai-peran-ahli.md) |
| Asisten AI | Ketepatan model lokal: pemanggilan alat yang ditulis sebagai teks dibaca, nama dataset dirapikan jadi id | [23](23-asisten-ai-peran-ahli.md) |
| Asisten AI | Alat **cari_tabel** & **daftarkan_tabel** (pindai tabel database, mis. berawalan `data_penerbangan`); **tombol langkah berikutnya** & **Buka di Studio Visual** di bawah jawaban | [23](23-asisten-ai-peran-ahli.md) |
| Asisten AI | **Progres langsung** (waktu & langkah yang selesai) dan tombol **Batalkan**; pertanyaan berjalan di latar belakang hingga 15 menit, tidak lagi terpotong batas web | [23](23-asisten-ai-peran-ahli.md) |
| Asisten AI | Alat **gabung dataset** (denormal/detail): kunci otomatis, banyak-ke-banyak dilewati, RLS ikut. Pertanyaan berhenti rapi sebelum batas server (pesan langkah yang sudah selesai) | [23](23-asisten-ai-peran-ahli.md) |
| Persiapan data | Aturan RLS biasa per role kini ikut disalin saat menggabung/menyimpan dataset (sebelumnya ditolak) | [12](12-studio-visual.md#gabung-data-join) |
| Studio | Penyusun dashboard: **tab** dan **tinggi kotak** per chart | [12 §2](12-studio-visual.md#2-susun-dashboard) |
| Studio | **Tooltip kaya** (porsi dari total, porsi di titik, ▲/▼ vs sebelumnya); **Jelaskan perubahan** (klik kanan periode → penyumbang terbesar per dimensi) | [12](12-studio-visual.md#jelaskan-perubahan) |
| Analitik | Analitik **per Warna** (ramalan/tren per nilai dimensi warna) | [17 §4](17-katalog-chart-peta-prediksi.md#4-analitik-prediktif) |
| Dashboard | **Ekspor ke PowerPoint** (satu chart per slide) | [26 §7c](26-langganan-versi-ponsel-lihat-sebagai.md) |
| Admin | **Kesehatan kueri**: chart/dashboard lambat (p95), kueri gagal, saran perbaikan | [26 §7d](26-langganan-versi-ponsel-lihat-sebagai.md) |
| Login | **Masuk dengan SSO** (OpenID Connect: Microsoft Entra ID, Google, Okta, Keycloak), tambahan di samping login password | [05](05-login-ldap.md#masuk-dengan-sso-openid-connect) |
| Dashboard | **Klik kanan chart → Telusuri ke dashboard lain…** (drill-through satu gerakan) | [25 §2b](25-berkas-filter-global-ulasan.md) |
| Rilis | `VERSI` wajib naik tiap pembaruan (dijaga GitHub Actions); tanggal & judul di halaman Releases selalu build terakhir; versi mendukung nomor urut harian (`2026.11.13.2`) | [29 §1](29-versi-pembaruan-hapus-total.md) |
| Asisten AI | Tombol cepat di dashboard: **Ringkas dashboard ini dalam 5 poin** & *Apa yang janggal…* | [23](23-asisten-ai-peran-ahli.md) |
| Peta jalan | Peta fitur & peta jalan | [32](32-peta-fitur.md) |
| Installer | Installer online, offline & HapusTotal kini **dibangun dan diterbitkan otomatis** oleh GitHub Actions di setiap perubahan `main` | [29 §1](29-versi-pembaruan-hapus-total.md) |
| Versi | Versi terpasang tampil di **halaman login** & **Beranda**, dengan status *Versi terbaru* / *Pembaruan tersedia* (dicek ke GitHub) | [29](29-versi-pembaruan-hapus-total.md) |
| Ekstrak | **Impor banyak tabel sekaligus** dari satu koneksi, dengan **cek kapasitas** (perkiraan ukuran vs sisa kuota & disk engine: Cukup / Mendekati / Tidak cukup) sebelum impor | [13 §2.5](13-sps-engine-ekstrak.md) |
| Data latihan | **Database sumber contoh** (*Contoh sumber (PostgreSQL)*, akun hanya-baca) untuk latihan Hubungkan data, Ekstrak & impor banyak tabel; **role RLS contoh** per cabang (`-AkunUji`); dashboard Wilayah kini punya filter **rentang Tahun** & **Rentang waktu** | [bahan ajar](bahan-ajar/README.md#peta-fitur--data-contoh) |
| Data latihan | **`latihan_penjualan_harian`**: ±2,3 juta baris harian 2021–2025, hierarki Wilayah/Kalender/Produk, pola Lebaran & anomali, dashboard *Latihan: Wilayah & Prediksi*; dimuat otomatis oleh installer (`-Skala` s.d. ±23 juta baris) | [bahan ajar](bahan-ajar/README.md) |

### Perbaikan

| Masalah | Penyebab & perbaikan |
|---|---|
| **Ramalan / tren / anomali tidak bisa dipakai** pada data ALDx Engine (mis. `latihan_penjualan`) | Superset 6.1 tidak mengenali kolom ClickHouse `Float32/Float64` (termasuk di dalam `Nullable(...)`) sebagai angka. Kolom seperti `total` masuk **Dimensi**, tidak bisa dijumlah, dan panel Analitik mati. Sekarang dikenali sebagai angka (`config/sps_dialek.py` §5), juga di Explore |
| Filter **Rentang waktu** dashboard tidak berpengaruh pada chart buatan Studio | chart tidak mencatat kolom waktu dataset; kini dicatat saat chart disimpan (simpan ulang chart lama agar ikut) |
| Label sumbu tanggal panjang ("Sat, 01 Mar 2025 00:00:00 GMT") | Kolom `Date/Date32` kini dikirim sebagai `2025-03-01` (`config/sps_ai/alat.py`) |
| **Pilih preset Tinta & Sakura (pink) tapi warna tetap hijau** | preset ini ikut mengosongkan nama perusahaan sehingga ditolak validasi; kini preset hanya mengubah tampilan, dan tiap preset menetapkan keempat warnanya |
| Kolom `ID_…` (mis. `t1.ID_Penerbangan` hasil gabung Kueri Visual) masuk **Ukuran** | awalan alias tabel `t1.` membuat ID tidak dikenali; pengenal ID/kode kini membuang awalan & mengenali `ID_x`, `x_id`, `idX`, `XId`, `kode_`, `NIK` |

### Perlu dilakukan setelah memperbarui

| Cara memasang | Langkah |
|---|---|
| **git** | `Set-ExecutionPolicy -Scope Process Bypass -Force; .\scripts\sinkron-laptop.ps1` (folder hasil Setup.exe: tambah `-JadikanGit` sekali; ambil versi baru, terapkan, uji: harus **84/84 LULUS**) → browser `Ctrl + F5` |
| **ALDx-Setup.exe** (online) | pastikan tanggal exe di Releases **setelah** rilis ini → jalankan di atas instalasi lama (folder sama; data & `.env` dipertahankan) → `Ctrl + F5` |
| **ALDx-Setup-Offline.exe** + `.bin` | sama dengan online; semua fitur baru jalan **tanpa internet** (huruf, peta, ECharts, gambar tersimpan lokal) |

Tidak ada langkah manual lain:
- Tabel baru `sps_hierarki` (hierarki) dan `sps_gambar` (gambar dashboard) dibuat otomatis di metadb.
- Data latihan harian & dashboard *Latihan: Wilayah & Prediksi*: dimuat otomatis oleh Setup; instalasi git jalankan
  `scripts\data-latihan.ps1` sekali (± 20 detik).
- Kolom desimal di ALDx Engine otomatis pindah ke **Ukuran** di Studio. Chart lama yang sudah disimpan tidak berubah.
- Role tamu *Penonton Sematan* dibuat otomatis oleh `build-dashboards`.

Opsional, hanya bila memakai fitur **Sematkan**: isi di `.env` lalu `docker compose up -d`:

```ini
SPS_SEMATKAN_DOMAIN=https://portal.kantor.co.id     # domain yang boleh menyematkan, pisah spasi
SPS_SEMATKAN_KUNCI=<string acak panjang>            # kunci server Anda untuk meminta token tamu (RAHASIA)
SPS_SEMATKAN_MENIT=15                               # umur token tamu (menit)
```

### Menghapus versi ini

Tidak ada yang berbeda dari [29 §2–3](29-versi-pembaruan-hapus-total.md):
- **Uninstall biasa** (*hapus data = Tidak*): hierarki, gambar dashboard, dan filter global tetap ada di volume data
  dan kembali saat dipasang ulang.
- **Hapus total / `ALDx-HapusTotal.exe`**: semuanya ikut **dicadangkan** (di dalam cadangan metadb) sebelum dihapus,
  dan kembali saat cadangan dipulihkan.
