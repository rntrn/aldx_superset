# Level 3 · Pengatur Data

Untuk petugas yang memutuskan **siapa boleh mengunduh** dan **siapa boleh melihat data unggahan**.
Prasyarat: [Level 1](level-1-pengguna.md) dan [Level 2](level-2-analis.md). Rujukan lengkap:
[45 · Peran dan izin unduh](../45-izin-unduh-dan-peran.md).

## 1. Apa tugas Anda

| Anda boleh | Anda tidak boleh |
|---|---|
| menyetujui, menolak, dan mencabut izin unduh | memberi izin kepada diri sendiri, atau kepada role yang Anda anggotanya (mis. *Pengguna*) |
| memberi izin langsung kepada orang atau role | menunjuk Pengatur Data lain (hanya Admin) |
| menentukan role yang boleh melihat data unggahan | menyetujui sambungan ALDs (hanya Admin) |

## 2. Membuka halaman

Menu **Kelola › Izin unduh**. Bagian halaman: *Minta izin*, *Permintaan dan izin*, *Beri izin langsung*,
*Data unggahan: siapa boleh melihat*.

## 3. Memutuskan permintaan

1. Baca **siapa**, **jenis**, dan **alasan**. Alasan kosong atau tidak jelas: tolak, minta diajukan lagi.
2. Pilih masa berlaku. Pakai yang **paling pendek** yang cukup (1 hari untuk satu rapat).
3. Tekan **Setujui** atau **Tolak**.

| Jenis | Membolehkan |
|---|---|
| Data | CSV, Excel, salin tabel, hasil ML, langganan dan peringatan, mengambil data ke ALDs |
| Tampilan | gambar, PDF, PowerPoint, berkas `.ald` / `.aldx` |

## 4. Mencabut

Pada daftar izin tekan **Cabut**. Berlaku seketika untuk unduhan berikutnya. Berkas yang **sudah** diunduh tidak
ikut tercabut, dan langganan bergambar yang sudah dibuat tetap terkirim sampai dihapus.

## 5. Membagikan data unggahan

Data dari `.aldx` atau ALDs awalnya hanya terlihat pengunggah dan Admin.

1. Buka bagian **Data unggahan: siapa boleh melihat**.
2. Centang role yang berhak, lalu **Simpan**.
3. Ingat: role yang dicentang melihat **seluruh baris**. Untuk membatasi per cabang, minta Admin data membuat
   aturan RLS ([Level 4](level-4-admin-data.md)).

## 6. Kebiasaan baik

- Seminggu sekali, lihat izin yang masih aktif; cabut yang sudah tidak perlu.
- Jangan beri izin ke seluruh role bila hanya satu orang yang butuh.
- Data berisi nama, gaji, atau nomor identitas: tanyakan dulu kepada pemilik datanya.
