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

**Analisis › Lab ML**.

### 5a. Model siap pakai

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

Data dibaca sesuai hak Anda, maksimal 20.000 baris; 75% untuk melatih, 25% untuk menguji.

### 5b. Skrip Python atau R

**Mati secara bawaan.** Superadmin menyalakannya di Pusat Kendali › Pengaturan (*boleh menjalankan skrip*) dan memilih
peran yang boleh.

```python
import pandas as pd
data = pd.read_csv("data.csv")
print(data.describe())
data.head(100).to_csv("hasil.csv", index=False)
```

Skrip berjalan di wadah `sps_ml`: tanpa jaringan, tanpa berkas rahasia, sistem berkas hanya-baca, batas 60 detik dan
1 GB. Pustaka yang ada: `numpy`, `pandas` (tanpa scikit-learn). Setiap skrip tercatat di jejak audit.

**R belum terpasang.** Pilihan R sudah ada di layar dan akan aktif bila `Rscript` tersedia di wadah `ml`; itu butuh
image tambahan (unduhan ratusan MB).

## 6. Catatan untuk admin server

- Setelah memperbarui dari versi lama: `scripts\start.ps1` (atau `docker compose up -d`) membuat wadah `sps_ml`.
- Kode: `config/sps_saya/` (bagikan, halaman, passkey), `config/sps_ml/`, `server/ml/pelari.py`, `config/sps_ulasan/`.

## Latihan (15 menit)

1. Suka dan komentari dashboard latihan.
2. Bagikan sebuah dashboard buatan Anda ke satu rekan, lalu minta ia membukanya lewat **Milik Saya**.
3. Daftarkan login cepat, keluar, masuk lagi tanpa password.
4. Di Lab ML, tebak `penjualan` dengan dua cara berbeda dan bandingkan.
