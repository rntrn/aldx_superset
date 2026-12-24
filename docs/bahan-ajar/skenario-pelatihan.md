# Skenario pelatihan: "Data beredar di dalam, keluar perlu izin"

Satu cerita dari awal sampai akhir, ±3 jam, untuk kelas campuran. Melengkapi modul per level di
[alur pelatihan](alur-pelatihan.md); fokusnya kerja bersama antar peran dan sambungan ALDs.

## Cerita

*PT Contoh Sejahtera* (fiktif) akan rapat evaluasi penjualan. **Sari** (analis pusat) menyusun laporan, **Budi**
(Cabang Bandung) hanya boleh melihat cabangnya, **Dewi** (Pengatur Data) menentukan siapa boleh melihat dan mengunduh,
**Admin** menyiapkan akun.

## Persiapan pengajar (H-1)

| # | Langkah | Cek |
|---|---|---|
| 1 | Muat data latihan: `scripts\data-latihan.ps1` | dataset `latihan_penjualan` ada |
| 2 | Kelola › Pengguna: akun `sari` (Pengguna + Analis), `budi` (Pengguna + Latihan Cabang Bandung), `dewi` (Pengguna) | ketiganya bisa login |
| 3 | Kelola › Izin unduh › Pengatur Data: jadikan `dewi` | nama Dewi tampil |
| 4 | Komputer demo terpasang ALDs, sudah dibuat akun lokalnya | ALDs terbuka |
| 5 | Alamat server `https://` bila ALDs di komputer lain (`http://` hanya `localhost`) | halaman login terbuka |
| 6 | Siapkan CSV kecil (kolom: cabang, bulan, target) | terbuka di Excel |

Sandi akun latihan dibuat saat persiapan, **dihapus atau dinonaktifkan** setelah kelas.

## Babak 1 · Sari membuat laporan (40 menit)

| Langkah | Yang dilakukan | Hasil yang diharapkan |
|---|---|---|
| 1.1 | Login `sari`, buka Studio Visual, pilih `latihan_penjualan` | kolom tampil |
| 1.2 | Batang: total per cabang. Simpan *Total per cabang – [nama]* | total seluruh data ±667 miliar |
| 1.3 | Garis: total per bulan. Simpan | puncak Maret 2025 |
| 1.4 | Susun dashboard *Evaluasi – [nama]* berisi dua chart + filter Kategori, terbitkan | filter mengubah kedua chart |

**Tanya kelas:** angka total dan cabang terbesar? *(Kunci: ±667 miliar; Cabang Jakarta 234,2 miliar.)*

## Babak 2 · Budi membuka dashboard yang sama: RLS (20 menit)

| Langkah | Yang dilakukan | Hasil yang diharapkan |
|---|---|---|
| 2.1 | Login `budi`, buka dashboard Sari | hanya Cabang Bandung yang tampil |
| 2.2 | Bandingkan totalnya dengan layar Sari | lebih kecil |
| 2.3 | Admin: **Lihat sebagai…** `budi` | sama dengan layar Budi |

**Pesan inti:** satu dashboard, angka mengikuti siapa yang membuka. Tidak perlu membuat salinan per cabang.

## Babak 3 · Mengunduh perlu izin (30 menit)

| Langkah | Siapa | Yang dilakukan | Hasil yang diharapkan |
|---|---|---|---|
| 3.1 | Budi | cari menu unduh CSV / gambar di dashboard | menu **Unduh** tidak ada; minta lewat **Kelola › Izin unduh** |
| 3.2 | Budi | Kelola › Izin unduh › **Minta izin**: jenis Data, alasan "rapat cabang" | status *menunggu* |
| 3.3 | Dewi | Izin unduh › **Setujui** selama 1 hari | status *disetujui* |
| 3.4 | Budi | muat ulang, unduh CSV | berhasil, **isinya hanya Cabang Bandung** |
| 3.5 | Budi | coba unduh gambar | tetap ditolak (izin Data bukan Tampilan) |
| 3.6 | Dewi | **Cabut** | CSV tidak tersedia lagi |

**Diskusi:** apa yang tidak bisa dicegah izin unduh? *(Foto layar, salin tangan, berkas yang sudah terlanjur diunduh.)*

## Babak 4 · Menyusun di laptop dengan ALDs (45 menit)

| Langkah | Siapa | Yang dilakukan | Hasil yang diharapkan |
|---|---|---|---|
| 4.1 | Sari | ALDs: menu pengguna › **Server ALDx…**, isi alamat, **Ajukan sinkronisasi** | *menunggu* |
| 4.2 | Admin | ALDx: Kelola › **Sambungan ALDs**, pilih akun `sari`, **Setujui** | tersambung |
| 4.3 | Sari | ALDs: periksa persetujuan; **+ Data** → CSV target; buat chart dan dashboard | tampil di ALDs |
| 4.4 | Sari | **Terbitkan** › Tujuan **Unggah** | muncul di ALDx |
| 4.5 | Budi | cari data unggahan Sari | **belum terlihat** |
| 4.6 | Dewi | Izin unduh › **Data unggahan: siapa boleh melihat**, centang *Pengguna*, **Simpan** | Budi bisa melihat |
| 4.7 | Sari | ALDs: **Dari ALDx**, pilih `latihan_penjualan` | ditolak: belum diizinkan |
| 4.8 | Dewi | beri `sari` izin **Data**, 1 hari | - |
| 4.9 | Sari | ulangi **Dari ALDx** | data dimuat |
| 4.10 | Sari | coba ekspor chart ke PNG | ditolak: data dari ALDx tidak keluar ke berkas |

Catatan pengajar: data unggahan yang dibagikan terlihat **seluruh barisnya** oleh role yang dicentang. Pembatasan per
cabang atas data itu perlu aturan RLS tambahan.

## Babak 5 · Menyajikan (20 menit)

1. Sari membuka dashboard dalam mode layar penuh dan menyampaikan 3 temuan (1 menit per temuan).
2. Sari membagikan tautan dashboard ke Budi; Budi memberi komentar.
3. Tanya panel ✦: "cabang mana yang turun bulan ini?" dan **cocokkan** jawabannya dengan chart.

## Penutup: kuis (15 menit)

| # | Pertanyaan | Kunci |
|---|---|---|
| 1 | Mengapa Budi dan Sari melihat angka berbeda? | RLS menurut pembuka |
| 2 | Izin apa untuk mengunduh PDF? | Tampilan |
| 3 | Siapa yang boleh memberi izin unduh? | Pengatur Data dan Admin |
| 4 | Bolehkah Dewi memberi izin kepada dirinya? | tidak |
| 5 | Data unggahan baru terlihat oleh siapa? | pengunggah dan Admin |
| 6 | Mengambil data ke ALDs butuh apa? | sambungan disetujui, akses data, izin unduh Data |
| 7 | Berkas yang sudah diunduh ikut tercabut? | tidak |

Lulus bila benar ≥ 5.

## Setelah kelas

Cabut izin yang tersisa, putuskan sambungan ALDs demo, nonaktifkan akun `sari`, `budi`, `dewi`, hapus data unggahan
latihan.
