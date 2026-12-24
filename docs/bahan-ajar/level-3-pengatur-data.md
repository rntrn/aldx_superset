# Modul ajar Level 3 · Pengatur Data

Peserta: petugas pengatur hak akses data dan cadangannya. Durasi 1 × 90 menit, maksimal 10 orang.
Pegangan peserta: [tutorial Level 3](../tutorial/level-3-pengatur-data.md).

## Tujuan pembelajaran

Sesudah sesi, peserta dapat: memutuskan permintaan izin unduh dengan masa berlaku yang tepat; membedakan izin Data dan
Tampilan; mencabut izin; membagikan data unggahan kepada role yang benar; menjelaskan batas perlindungannya.

## Persiapan (H-1)

| # | Langkah |
|---|---|
| 1 | `scripts\data-latihan.ps1`, lalu `scripts\data-latihan.ps1 -AkunUji` (catat sandi yang dicetak sekali) |
| 2 | Admin menunjuk `latih_pengatur` (atau akun peserta) di Kelola › Izin unduh |
| 3 | Login `latih_pengguna` di jendela privat sebagai pemohon |
| 4 | Unggah [`contoh-gaji-fiktif.csv`](berkas/contoh-gaji-fiktif.csv) lewat ALDs (atau impor `.aldx`) untuk latihan berbagi |

## Rencana sesi

| Menit | Isi | Cara |
|---|---|---|
| 0–15 | Mengapa data beredar di dalam, keluar perlu izin | diskusi kasus kantor |
| 15–30 | Peran dan dua jenis izin | paparan |
| 30–60 | Latihan 1–4 berpasangan (pemohon dan pengatur) | praktik |
| 60–75 | Latihan 5 dan batas perlindungan | praktik dan diskusi |
| 75–90 | Kuis dan daftar periksa | individu |

## Latihan

1. Pemohon meminta izin **Data** dengan alasan; pengatur menyetujui 1 hari.
2. Pemohon mengunduh CSV, lalu mencoba mengunduh gambar.
3. Pengatur mencabut; pemohon mencoba CSV lagi.
4. Pengatur memberi izin **Tampilan** langsung (tanpa permintaan) selama 7 hari.
5. Bagikan data gaji fiktif hanya ke role yang memang berhak; buktikan pemohon lain tidak bisa melihat.

### Kunci jawaban

1. Status *disetujui*, berlaku sampai besok.
2. CSV berhasil; gambar ditolak (jenis izin berbeda).
3. CSV tidak tersedia lagi.
4. Pemohon bisa mengunduh gambar/PDF, tetap tidak bisa CSV.
5. Akun di luar role yang dicentang ditolak atau melihat kosong. Role *Pengguna* **tidak** boleh dicentang untuk data gaji.

## Kuis

| # | Pertanyaan | Kunci |
|---|---|---|
| 1 | Izin apa untuk mengambil data ke ALDs? | Data |
| 2 | Bolehkah Pengatur Data memberi izin kepada dirinya, atau kepada role yang ia anggotanya? | tidak; itu tugas Admin |
| 3 | Siapa melihat data yang baru diunggah? | pengunggah dan Admin |
| 4 | Role dicentang pada data unggahan melihat baris yang mana? | semua baris |
| 5 | Apakah mencabut izin menarik berkas yang sudah diunduh? | tidak |

Lulus bila benar ≥ 4.

## Daftar periksa kompetensi

- [ ] Menyetujui dan menolak permintaan dengan alasan yang masuk akal
- [ ] Memilih masa berlaku terpendek yang cukup
- [ ] Mencabut izin dan membuktikan berlaku
- [ ] Membagikan data unggahan tanpa membuka data sensitif ke semua orang
- [ ] Menyebut tiga hal yang tidak bisa dicegah izin unduh
