# 43 · Perintah siap pakai (server dan pengguna)

Ada dua kumpulan: **`aldx`** untuk mengurus server dari PowerShell, dan **Ctrl+K**
untuk pengguna di dalam aplikasi.

## 1. Tutorial: 10 menit pertama dengan `aldx`

1. Buka PowerShell, masuk ke folder ALDx (bawaan installer `D:\superset`):

```powershell
cd D:\superset
```

2. Lihat semua perintah:

```powershell
.\aldx
```

3. Pastikan sehat: container, web, dan ruang disk.

```powershell
.\aldx periksa
```

4. Lupa nama perintah? Cari menurut kata.

```powershell
.\aldx cari cadang
```

5. Penjelasan satu perintah:

```powershell
.\aldx bantuan pulihkan
```

6. Buat cadangan, lalu buktikan bisa dipulihkan.

```powershell
.\aldx cadangkan
```

```powershell
.\aldx uji-pulih
```

Semua perintah dijalankan di komputer server oleh orang yang boleh menjalankan Docker. Perintah yang memutus pengguna
atau mengubah hak akses meminta Anda mengetik `YA`. Password tidak pernah ditulis sebagai argumen.

## 2. Resep sehari-hari

| Keadaan | Perintah |
|---|---|
| Web tidak bisa dibuka | `.\aldx periksa`, lalu `.\aldx log superset`, lalu `.\aldx mulai-ulang` |
| Orang lain mau mengakses, butuh alamat | `.\aldx alamat` |
| Akun terkunci | `.\aldx buka-kunci -Akun nama@kantor.id` |
| Lupa password | `.\aldx atur-password -Akun nama@kantor.id` |
| Pegawai pindah atau keluar | `.\aldx pengguna-nonaktifkan nama@kantor.id` |
| Beri peran | `.\aldx peran-beri nama@kantor.id Analis` |
| Chart menampilkan angka lama | `.\aldx cache-kosongkan` |
| Koneksi data bermasalah | `.\aldx koneksi-daftar`, lalu `.\aldx koneksi-tes 1` |
| Cadangan otomatis tiap malam | `.\aldx jadwal-cadangan -Jam 02:00` |
| Sebelum memperbarui | `.\aldx cadangkan`, lalu `.\aldx perbarui` |
| Siapa mengubah apa | `.\aldx audit 50` |
| Server terasa lambat | `.\aldx sumber-daya`, `.\aldx antrean`, `.\aldx disk` |

## 3. Daftar lengkap

`<wajib diisi>`, `[boleh dikosongkan]`.

### Layanan

| Perintah | Kegunaan |
|---|---|
| `status` | Keadaan semua container. |
| `mulai` | Menyalakan semua layanan. |
| `henti` | Mematikan semua layanan (data tetap ada). |
| `mulai-ulang [layanan]` | Menyalakan ulang web & backgrounder, atau satu layanan. |
| `log [layanan] [jumlah]` | Baris log terakhir (bawaan superset, 100). |
| `log-langsung [layanan]` | Log berjalan terus (Ctrl+C untuk keluar). |
| `alamat` | Alamat web dan IP komputer ini, serta port layanan. |

### Kesehatan

| Perintah | Kegunaan |
|---|---|
| `periksa` | Cek cepat: web menjawab, container sehat, ruang disk. |
| `diagnosa` | Kumpulkan informasi untuk mencari penyebab masalah. |
| `uji` | Uji otomatis seluruh fungsi (beberapa menit). |
| `uji-beban [-Akun email] [-Pengguna n] [-Detik n]` | Simulasi banyak pengguna membuka dashboard. |
| `sumber-daya` | CPU & memori tiap container saat ini. |
| `disk` | Ruang yang dipakai Docker. |
| `antrean` | Tugas latar belakang yang sedang berjalan. |
| `statistik` | Jumlah pengguna, dataset, chart, dashboard. |

### Cadangan

| Perintah | Kegunaan |
|---|---|
| `cadangkan [-Engine] [-Salin folder]` | Cadangkan metadata (dan data ALDx Engine). |
| `cadangan-daftar` | Berkas cadangan yang ada. |
| `uji-pulih [-Berkas nama]` | Buktikan cadangan bisa dipulihkan (tidak mengubah apa pun). |
| `pulihkan <berkas.dump>` | Pulihkan metadata dari cadangan (menimpa; diminta konfirmasi). |
| `jadwal-cadangan [-Jam 02:00] [-Hapus]` | Cadangan harian otomatis lewat Task Scheduler. |

### Pengguna

| Perintah | Kegunaan |
|---|---|
| `pengguna-daftar [cari]` | Daftar akun, peran, login terakhir. |
| `pengguna-aktifkan <akun>` | Mengaktifkan akun. |
| `pengguna-nonaktifkan <akun>` | Menonaktifkan akun. |
| `peran-daftar` | Semua peran. |
| `peran-beri <akun> <peran>` | Menambah peran ke akun. |
| `peran-cabut <akun> <peran>` | Mencabut peran dari akun. |
| `atur-password [-Akun email] [-Peran nama]` | Atur ulang password, atau buat akun baru (password diketik di layar). |
| `buka-kunci [-Akun email]` | Buka akun yang terkunci. |
| `tes-ldap` | Uji login LDAP / Active Directory. |

### Konten

| Perintah | Kegunaan |
|---|---|
| `dataset-daftar [cari]` | Daftar dataset. |
| `chart-daftar [cari]` | Daftar chart. |
| `dashboard-daftar [cari]` | Daftar dashboard. |
| `koneksi-daftar` | Daftar koneksi data (tanpa alamat & password). |
| `koneksi-tes <id>` | Uji apakah satu koneksi menjawab. |

### Data & jadwal

| Perintah | Kegunaan |
|---|---|
| `ekstrak-daftar` | Daftar ekstrak ke ALDx Engine. |
| `ekstrak-segarkan <id>` | Segarkan satu ekstrak sekarang. |
| `ml-daftar` | Hasil ML tersimpan & jadwalnya. |
| `ml-latih <id>` | Latih ulang satu hasil ML sekarang. |
| `cache-kosongkan` | Kosongkan cache chart (chart dihitung ulang). |
| `data-latihan [-Pajak]` | Muat data latihan fiktif. |

### Pengaturan

| Perintah | Kegunaan |
|---|---|
| `pengaturan-daftar [cari]` | Semua pengaturan Pusat Kendali dan nilainya. |
| `pengaturan-ubah <kunci> <nilai>` | Ubah satu pengaturan (divalidasi & dicatat). |
| `terapkan` | Terapkan pengaturan bertanda 'Perlu diterapkan'. |
| `audit [jumlah] [cari]` | Jejak audit terbaru. |
| `password-layanan [-Lihat]` | Lihat/ganti akun layanan (engine, metadb, Redis, SMTP). |
| `sertifikat [-Alamat host]` | Percayai sertifikat HTTPS buatan sendiri. |

### Pembaruan

| Perintah | Kegunaan |
|---|---|
| `versi` | Versi setiap komponen. |
| `perbarui [-Cabang main]` | Ambil versi terbaru dari GitHub lalu terapkan. |
| `bangun` | Bangun ulang image (setelah ada pustaka baru). |
| `bersihkan` | Buang sisa Docker yang tidak terpakai. |
| `tambah-node -Utama alamat` | Jadikan komputer ini node tambahan. |
| `buka` | Buka ALDx di peramban. |

### Bantuan

| Perintah | Kegunaan |
|---|---|
| `bantuan [perintah]` | Daftar perintah, atau penjelasan satu perintah. |
| `cari <kata>` | Cari perintah menurut kata. |

## 4. Untuk pengguna: Ctrl+K

Tekan **Ctrl+K** (Mac: ⌘K) di halaman mana pun, ketik beberapa huruf, lalu **Enter**. Ketik `perintah` untuk melihat
semuanya. Yang muncul hanya yang boleh dibuka oleh peran Anda.

| Kelompok | Perintah |
|---|---|
| Buat | hubungkan database, dataset baru, chart baru, dashboard bebas, dashboard otomatis, kueri SQL, bandingkan model, cari data tidak lazim, kelompokkan data |
| Kirim | jadwalkan laporan, peringatan data, ekspor atau impor `.ald` / `.aldx` |
| Halaman ini | muat ulang, buka di tab baru, salin tautan, layar penuh, cetak |
| ald | jelaskan halaman ini, apa yang menarik dari data ini, bantu buat dashboard |

Selain perintah, Ctrl+K juga mencari nama halaman, dashboard, chart, dan dataset.

Di panel **ald**, ketik `/` untuk memilih peran: `/otomatis`, `/analis`, `/panduan`, `/data-engineer`, `/ahli-ui-ux`.

## Latihan (10 menit)

1. Jalankan `.\aldx statistik`. Berapa dataset dan dashboard di server Anda?
2. Cari perintah yang berhubungan dengan "log", lalu tampilkan 20 baris terakhir web.
3. Di aplikasi, buka Ctrl+K dan jalankan **Kelompokkan data (Lab ML)**. Kotak apa saja yang muncul di kanvas?

**Kunci:** (1) lihat keluaran perintah. (2) `.\aldx cari log`, `.\aldx log superset 20`. (3) Data, Pilih kolom,
Bersihkan data, k-means.
