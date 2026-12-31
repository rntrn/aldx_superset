# 41 · Berbagi, Milik Saya, Login Cepat, dan Lab ML

Modul untuk fitur versi 2026.12.19.35. Semua contoh memakai **data latihan fiktif**.

## 1. Suka dan komentar

Buka dashboard, chart, atau story, lalu tekan tombol **komentar** di bilah atas.

| Ingin | Caranya | Siapa |
|---|---|---|
| Menyukai | tombol 👍 **Suka** (tekan lagi untuk membatalkan) | semua yang boleh membuka |
| Berkomentar, memberi bintang | tulis lalu **Kirim** | semua yang boleh membuka |
| Mematikan komentar atau suka di satu halaman | centang di baris **Untuk halaman ini** | pemilik atau Admin |
| Mematikan di seluruh aplikasi | Pusat Kendali › Pengaturan | Superadmin |
| Menyunting komentar orang | **Sunting** pada komentar (tercatat di jejak audit) | Admin |
| Menghapus | tombol × | penulis atau Admin |

## 2. Bagikan

Tombol **Bagikan** (ikon rantai) muncul saat dashboard atau story terbuka.

| Pilihan | Artinya |
|---|---|
| Sesuai hak data | (dashboard) terbit; yang punya hak atas datanya bisa membuka |
| Hanya saya | pemilik dan Admin |
| Orang atau peran tertentu | pilih nama dan/atau peran |
| Semua pengguna | semua yang sudah login |

> **Perhatikan:** membagikan dashboard berarti penerima boleh melihat data di dalamnya. Aturan baris (RLS) tetap
> berlaku, tetapi orang **tanpa** aturan RLS melihat semua baris. Tidak ada tautan publik tanpa login.

Hanya Admin, atau pemilik yang juga berhak atas semua datanya, yang bisa membagikan. Chart dan dataset tidak dibagikan
satu per satu: aksesnya mengikuti hak data yang diatur Admin. Untuk orang per orang, ALDx membuat peran teknis
`Bagikan dashboard <nomor>`; jangan diubah tangan.

## 3. Milik Saya

**Beranda › Milik Saya** menampilkan dashboard, chart, dataset, dan story dalam dua kelompok: **Milik saya** dan
**Bisa saya buka**. Dari sini bisa langsung **Bagikan**.

## 4. Login cepat (Windows Hello, sidik jari, wajah, PIN perangkat)

1. Menu akun › **Login cepat**.
2. Isi nama perangkat dan password Anda, tekan **Daftarkan perangkat ini**, ikuti permintaan Windows/HP.
3. Lain kali, di halaman login tekan **Masuk cepat**.

Sidik jari dan wajah tidak pernah dikirim ke server; yang disimpan hanya kunci publik. Syarat: akun lokal (bukan
LDAP), dan alamat `http://localhost` atau **HTTPS dengan nama** (bukan angka IP). Perangkat hilang: hapus dari daftar di
halaman yang sama. Admin yang menonaktifkan akun otomatis menutup jalur ini.

## 5. Lab ML

**Buat › Lab ML**.

### 5a. Kanvas alur

Seperti Orange Data Mining: kotak disambung dari kiri ke kanan.

`Data → Pilih kolom → Bersihkan → Bagi latih/uji → Model (boleh banyak) → Evaluasi → Prediksi`

1. Buka **Galeri contoh** (53 alur siap jalan: tebak, kelompokkan, anomali, jelajahi data, latihan pajak dan penjualan), atau tambahkan
   kotak dari daftar. Tombol **−  Paskan  +** mengatur besar kanvas.
2. Klik kotak **Data** untuk memilih dataset dan jumlah baris (100 sampai 50.000).
3. Klik **Pilih kolom**: tentukan yang ditebak (target) dan fiturnya.
4. **Jalankan alur**. Model bertanda ★ paling baik. Tarik titik di sisi kanan kotak untuk menyambung; klik garis
   untuk memutus.

| Kotak | Isinya |
|---|---|
| Model kategori | logistik, pohon, random forest, extra trees, gradient boosting, AdaBoost, SVM, k tetangga, naive Bayes, jaringan saraf, SGD, LDA |
| Model angka | linear/ridge, lasso, elastic net, Huber, pohon, random forest, extra trees, boosting, AdaBoost, SVM, k tetangga, jaringan saraf, SGD |
| Evaluasi | akurasi, presisi, recall, F1, AUC (kategori) atau R², MAE, RMSE (angka); matriks salah-benar, ROC, kolom berpengaruh |
| Prediksi | kolom tebakan dan keyakinannya; unduh CSV, atau **Simpan jadi dataset** (di bawah) |
| Kelompokkan | k-means, campuran Gauss, hierarki, BIRCH, DBSCAN: ringkasan tiap kelompok dan peta sebaran |
| Cari anomali | Isolation Forest, LOF, SVM satu kelas, selubung elips: baris paling tidak lazim dan skornya |
| Jelajahi data | **Proyeksi PCA, t-SNE, MDS** (titik 2D diwarnai menurut target bila ada), **matriks korelasi**, **peringkat fitur** terhadap target (informasi bersama), **aturan asosiasi** (jika A dan B maka C: dukungan, keyakinan, lift), **distribusi** (histogram tiap kolom angka dan frekuensi kolom kategori), **topik teks** (kata terbanyak dan tema tersembunyi dari kolom uraian/keterangan), **violin** (bentuk sebaran per kelompok target), **mosaik dan sieve** (dua kolom kategori, uji khi-kuadrat), **dendrogram** (pohon kemiripan baris), **pengaruh fitur** setara nomogram (target dua kategori), **sentimen** teks (kamus kata sederhana, kasar), dan **deret waktu SARIMA(p,d,q)(P,D,Q)m** (ramalan 12 titik dengan pita 95%, uji Ljung-Box; baris dianggap berurutan; selisih musiman otomatis). Tanpa model; tersambung ke Data (dan Pilih kolom) |

**Setel otomatis.** Di kotak Model (pohon, random forest, extra trees, boosting, AdaBoost, k tetangga, SVM, jaringan saraf, linear, lasso, elastic net) centang *Setel otomatis*: ALDx mencoba kisi kecil pengaturan dengan validasi silang 3 lipat (paling banyak 5.000 baris latih) dan memakai yang terbaik. Setelannya tampil di tabel perbandingan. Hasil model Pohon juga menampilkan **aturan jika-maka** (sampai kedalaman 4).

**Baca hasilnya dengan jujur.** Bandingkan dengan "menebak saja": bila tidak lebih baik, ALDx memberi peringatan dan
hasilnya jangan dipakai. Nilai nyaris 1,0 biasanya berarti ada fitur yang membocorkan jawaban.

**Simpan .ald / Buka .ald** menyimpan susunan alur (bisa diberi kata sandi), tanpa data dan tanpa koneksi. Saat dibuka
di server lain, dataset dicocokkan lewat nama dan tetap mengikuti hak akses. Format `.aldx` dipakai untuk dashboard,
bukan untuk alur ML.

**Simpan jadi dataset.** Model dilatih dengan baris sebanyak yang diatur di kotak Data, lalu **semua** baris dataset
(sampai 5 juta) dinilai di latar belakang. Sebagai acuan di satu laptop: 3 juta baris sekitar 2 menit.

- Daftar **Hasil tersimpan** menunjukkan status; klik namanya untuk membuat chart.
- **Saklar latih ulang** ada di kanan tiap hasil tersimpan (bagian bawah halaman), dan juga di formulir simpan.
  **ON** = dilatih ulang sendiri (tiap hari atau tiap minggu) pukul 04.00 WIB sebagai pembuatnya; **OFF** = hanya saat
  Anda menekan **Latih ulang**.
- Dataset hasil hanya terlihat oleh pengguna dengan lingkup akses yang sama dengan pembuatnya.
- Perlu izin membuat dataset. **Hapus** menghentikan jadwal; datasetnya dihapus lewat menu Dataset.

**ald** di halaman ini membaca susunan kotak dan angka hasilnya: tanyakan *Jelaskan hasil perbandingan model ini*.

### 5b. Model cepat

1. Pilih **Data** (dataset), **Cara**, **Yang ditebak**, dan centang **Fitur**.
2. **Jalankan**. Bandingkan angkanya dengan "tebak polos"; bila tidak jauh lebih baik, model belum berguna.
3. **Unduh CSV** untuk hasilnya.

| Cara | Untuk | Contoh dari `latihan_penjualan_harian` |
|---|---|---|
| Regresi linear | menebak angka | `penjualan` dari `unit`, `transaksi` |
| Pohon keputusan | angka atau kategori, aturan bertingkat | sama |
| k tetangga terdekat | angka atau kategori, mencari yang mirip | sama |
| Regresi logistik | menebak kategori | `kategori` |
| k-means | mengelompokkan baris | kelompok gerai dari `unit`, `penjualan` |

Daftar **Cara** juga memuat semua model, pengelompokan, dan pendeteksi anomali dari kanvas alur.

Data dibaca sesuai hak Anda, maksimal 20.000 baris; 75% untuk melatih, 25% untuk menguji.

### 5c. Skrip Python atau R

**Mati secara bawaan.** Superadmin menyalakannya di Pusat Kendali › Pengaturan (*boleh menjalankan skrip*) dan memilih
peran yang boleh.

```python
import pandas as pd
data = pd.read_csv("data.csv")
print(data.describe())
data.head(100).to_csv("hasil.csv", index=False)
```

Skrip berjalan di wadah `sps_ml`: tanpa jaringan, tanpa berkas rahasia, sistem berkas hanya-baca, batas 60 detik dan
1 GB. Pustaka yang ada: `numpy`, `pandas`, `scikit-learn`. Setiap skrip tercatat di jejak audit.

**R belum terpasang.** Pilihan R sudah ada di layar dan akan aktif bila `Rscript` tersedia di wadah `ml`; itu butuh
image tambahan (unduhan ratusan MB).

## 6. Catatan untuk admin server

- Setelah memperbarui dari versi lama: `scripts\start.ps1` (atau `docker compose up -d`) membuat wadah `sps_ml`.
- Server lebih dari satu: tiap node tambahan punya wadah `sps_ml` sendiri (sudah termasuk di `docker-compose.node.yml`).
- Kanvas alur memakai `scikit-learn`: setelah memperbarui lewat git, `docker compose build` lalu `docker compose up -d`.
- Kode: `config/sps_saya/` (bagikan, halaman, passkey), `config/sps_ml/`, `server/ml/pelari.py`, `config/sps_ulasan/`.

## Latihan (15 menit)

1. Suka dan komentari dashboard latihan.
2. Bagikan sebuah dashboard buatan Anda ke satu rekan, lalu minta ia membukanya lewat **Milik Saya**.
3. Daftarkan login cepat, keluar, masuk lagi tanpa password.
4. Di Lab ML › Kanvas alur, pakai *Contoh alur: Bandingkan model* untuk menebak `penjualan` dari `latihan_penjualan_harian`.
   Model mana yang bertanda ★, dan kolom apa yang paling berpengaruh?

### Gambar dan sekuens
Tautan **Gambar & sekuens** di Lab ML membuka halaman `/ml/media`. Gambar (JPEG, PNG, GIF, WEBP, BMP; paling banyak 24 berkas, 6 MB per berkas) dianalisis: warna dominan, kecerahan, kontras, ketajaman, gambar hampir kembar, dan pengelompokan. Sekuens DNA, RNA, atau protein (FASTA atau huruf saja) dianalisis: komposisi, kadar GC, balik-komplemen, terjemahan, ORF, pencarian motif, massa dan GRAVY protein. Semuanya diproses di memori dan tidak disimpan.
