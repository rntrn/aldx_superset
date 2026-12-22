# 37 · Rute Pemakaian: dari Nol sampai Jadi

Pilih rute yang mirip dengan yang mau Anda kerjakan. Di rute mana pun, kalau mentok, tekan **`Ctrl + I`** dan tanya
**ald**, atau tekan **`?`** untuk panduan halaman yang sedang dibuka.

## Gambar besarnya

```
PASANG          DATA                 OLAH                  TAMPILKAN            BAGIKAN
Superadmin      Admin                Analis                Analis               Semua

Setup.exe  -->  Hubungkan data  -->  Persiapan data  -->  Studio Visual   -->  Story / cetak
Login           Dataset              (Kanvas graf)        Dashboard            Email / PowerPoint
AI, pengguna    Hak akses (RLS)      Kueri Visual / SQL   |                    Sematkan
                                                          +--> pembaca: saring, telusuri, tanya ald
```

## Peta singkat

| Saya… | Rute |
|---|---|
| baru pertama masuk dan bingung | [R0](#r0-baru-pertama-masuk) |
| cuma mau membaca dan menganalisa dashboard | [R1](#r1-membaca--menganalisa-dashboard) |
| punya Excel/CSV dan mau jadi dashboard | [R2](#r2-dari-excelcsv-jadi-dashboard) |
| mau ambil data dari database kantor | [R3](#r3-dari-database-kantor-jadi-dashboard) |
| mau menggabung dan membersihkan data | [R4](#r4-menyiapkan-data-dengan-kanvas-graf) |
| mau kirim laporan, presentasi, atau cetak | [R5](#r5-membagikan-hasil) |
| Superadmin yang memasang dan menyetel server | [R6](#r6-superadmin-pasang-sampai-tuning) |
| Admin yang mengurus pengguna dan hak akses | [R7](#r7-pengguna-dan-hak-akses) |
| menghadapi masalah | [R8](#r8-kalau-ada-yang-tidak-beres) |
| programmer yang mengubah aplikasi | [R9](#r9-programmer-ubah-sampai-terbit) |

## R0. Baru pertama masuk

1. **Login** → Anda sampai di **Beranda**.
2. Buka **Dashboard › Daftar dashboard**, klik dashboard contoh.
3. Klik batang atau irisan pada chart: chart lain ikut tersaring.
4. Tekan `Ctrl + I`, tulis: *"analisa ini"*.

Selesai. Anda sudah bisa memakai 80% fungsi membaca.

## R1. Membaca & menganalisa dashboard

1. **Daftar dashboard** → buka dashboard.
2. Saring: klik chart, atau tombol **corong** (filter global).
3. Gali: klik kanan chart → telusuri.
4. Tanya ald: *"ringkas dashboard ini"*, *"jelaskan lebih dalam yang tampil di layar ini"* (yang kedua memakai model AI,
   lebih lama).
5. Simpan hasil: tombol **Ekspor** di chart, atau *"cetak dashboard ini"*.

## R2. Dari Excel/CSV jadi dashboard

Butuh akun **Admin** untuk langkah 1.

1. **Data › Hubungkan data** → pilih berkas → ikuti wizard sampai tabel masuk.
2. **Data › Dataset** → pastikan datasetnya ada; kolom tanggal dan angka terbaca benar.
3. Pilih salah satu:

    - **Cepat:** `Ctrl + I` → *"bikinin dashboard dari dataset nama_dataset"*. Halaman edit langsung terbuka.
    - **Sendiri:** **Studio Visual** → seret Dimensi ke Kolom, Ukuran ke Baris → **Simpan** → **Susun dashboard**.

4. Rapikan di halaman edit, **Simpan**, lalu **Terbitkan** agar pengguna lain bisa melihat.

## R3. Dari database kantor jadi dashboard

1. **Hubungkan data** → pilih jenis database → isi alamat, port, akun **hanya-baca** → **Tes** → simpan.
2. Pilih tabel yang akan dipakai → menjadi **Dataset**.
3. Data besar atau database sumber lambat? **Ekstrak ke ALDx Engine** dan jadwalkan.
4. Atur siapa boleh melihat baris apa (**Hak akses data**, lihat R7).
5. Lanjut ke R2 langkah 3.

## R4. Menyiapkan data dengan kanvas graf

**Data › Persiapan data** → tab **Kanvas graf**.

1. Kanvas sudah berisi **Sumber → Hasil**. Klik **Sumber**, pilih dataset.
2. Mau menggabung? Dengan Sumber terpilih, klik **+ Gabung**: node tersisip di tengah alur.
3. Dengan Gabung terpilih, klik **+ Sumber**: tersambung ke sisi kanan. Pilih datasetnya.
4. Klik Gabung → **Tambah kunci** → pilih pasangan kolom (mis. `kd_cabang` = `kd_cabang`).
5. Klik **Hasil**, beri nama (huruf kecil, angka, garis bawah).
6. Panel **Validasi** harus bertuliskan *Alur valid* → **Simpan hasil** → *Buat chart dari dataset ini*.

Sumber yang digabung harus berasal dari **database yang sama**. Kalau beda database, ekstrak dulu keduanya ke
ALDx Engine.

Pilih alat yang mana?

| Kebutuhan | Pakai |
|---|---|
| ganti nama, saring, kolom hitung, satu tabel | **Alur klasik** |
| gabung/tumpuk beberapa tabel, ingin melihat alurnya | **Kanvas graf** |
| hanya ingin melihat data gabungan sebentar | **Kueri Visual** |
| sudah bisa SQL | **SQL Lab** |

## R5. Membagikan hasil

| Mau | Lakukan |
|---|---|
| cetak / PDF | *"cetak dashboard nama"* ke ald, atau tombol Ekspor |
| slide presentasi | tombol **PowerPoint** di dashboard |
| cerita berurutan | **Story** |
| email berkala | **Langganan laporan** (perlu email server disetel) |
| email hanya bila angka lewat batas | **Peringatan data** (perlu email server) |
| tayang di web lain | **Sematkan ke web lain** |
| pindah ke server lain | **Berkas .ald / .aldx** |

## R6. Superadmin: pasang sampai tuning

1. Siapkan komputer: Windows 64-bit, RAM ≥ 8 GB, disk kosong ≥ 40 GB, **Docker Desktop**.
2. Jalankan **ALDx-Setup.exe** → isi akun **Superadmin** → **Pasang** ([cara pasang](../CARA-PASANG.md)).
3. Login → kartu **Siapkan ALDx** di Beranda: AI, data kantor, pengguna, nama & logo, cadangan.
4. **Pusat Kendali › Status**: semua layanan hijau.
5. **Sambungkan AI**: model cloud jauh lebih cepat dan pintar; model lokal tanpa GPU bisa beberapa menit per jawaban.
   **Jawaban berpola** (halaman yang sama) biarkan *Otomatis*.
6. **Pusat Kendali › Batas data** dan **Pengaturan**: ikuti rekomendasi, ubah satu hal dalam satu waktu.
7. **Cadangan terjadwal**, lalu uji pulih sekali ([runbook](19-runbook-faq-admin.md)).
8. Rutin: **Kesehatan kueri** (yang lambat → ekstrak), **Jejak audit**.

## R7. Pengguna dan hak akses

1. **Kelola › Pengguna** → tambah akun → beri **Role**.
2. Data dibatasi per cabang/unit? **Hak akses data (RLS)**.
3. Uji dengan **Lihat sebagai…** sebelum dibagikan.
4. Siapa yang sedang aktif? Admin bisa bertanya ke ald: *"siapa yang lagi aktif?"*

## R8. Kalau ada yang tidak beres

| Gejala | Coba |
|---|---|
| menu tidak muncul | role akun tidak punya izinnya; minta Admin |
| chart kosong | cek filter global, lalu hak akses data |
| chart lambat | **Kesehatan kueri** → ekstrak dataset |
| angka terasa lama | lihat label kesegaran di atas dashboard; segarkan ekstrak |
| ald lama sekali | model lokal tanpa GPU: matikan *Pikir mendalam*, atau pakai model cloud |
| lainnya | [Troubleshooting](04-troubleshooting.md) |

## R9. Programmer: ubah sampai terbit

Cabang dari `main` → ubah → uji → naikkan versi → Pull Request → CI hijau → installer terbit otomatis.
Rinci: [panduan pengembang](39-panduan-pengembang.md).

## Contoh yang bisa ditulis ke ald

Dijawab dalam hitungan detik, dari halaman mana pun:

- *"analisa yang lagi saya kerjakan"*, *"ringkas dashboard ini"*, *"analisa halaman ini"*
- *"bikinin dashboard dari penjualan"*
- *"omzet bulan ini berapa"*, *"besok mending jualan apa"*
- *"dashboard yang kemarin saya kerjakan"*, *"cariin yang soal cabang"*, *"buka topologi"*
- *"cetak dashboard wilayah"*, *"ada berapa dashboard"*

Pertanyaan bebas lainnya dijawab model AI, jadi lamanya tergantung model.
