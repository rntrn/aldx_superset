# 48 · Kontrak sambungan: ALDs, ALDm, SwarmAI ke ALDx

Dokumen ini adalah daftar kerja bagi tiap aplikasi. ALDx sudah menyediakan semua alamat di bawah (versi
2026.12.19.69). Tiap aplikasi menerapkannya dengan gaya proyeknya sendiri; kontraknya yang harus sama.

## 1. Aturan bersama

1. ALDx satu-satunya penentu hak. Aplikasi tidak menyimpan sandi database dan tidak memutuskan akses.
2. Alamat wajib `https://` (`http://` hanya untuk `localhost`).
3. Setiap permintaan mengirim `X-Sps-Aplikasi: ALDs`, `ALDm`, atau `SwarmAI`, supaya riwayat mencatat asalnya.
4. **HTTP 202 dengan `"status": "menunggu"` berarti berhasil diterima, bukan galat.** Tampilkan "Menunggu
   persetujuan" beserta nomornya. Jangan mengulang unggah otomatis, jangan membuat chart atau dataset lanjutan.
5. Bila jawaban membawa `"rahasia": true`, nyalakan Mode rahasia di aplikasi: blokir tangkapan layar, matikan salin,
   bagikan, ekspor, dan cetak, serta tampilkan tanda air nama pengguna dan waktu.
6. Data yang diambil dari ALDx tidak disimpan permanen, tidak diekspor, dan tidak dikirim ke AI di luar perangkat.

## 2. ALDs dan ALDm (token perangkat)

Pendaftaran dan persetujuan tetap seperti [44](44-sambungan-alds.md). Semua di bawah memakai
`Authorization: Bearer <token>`.

| Alamat | Guna | Jawaban |
|---|---|---|
| `POST /desktop/api/terbit` | unggah `.aldx` (header `X-ALDs-Sandi` bila bersandi) | 200 hasil impor, atau **202** menunggu |
| `GET /desktop/api/kiriman` | status unggahan sendiri | `{"unggahan":[{id,dibuat,nama,aplikasi,versi,status,alasan,diputus}]}` |
| `GET /desktop/api/terima` | kiriman dari atas | `{"kiriman":[{id,jenis,objek_id,judul,pesan,pengirim,dibuat,dibuka,alamat}],"rahasia":bool}` |
| `POST /desktop/api/terima/<id>` | lapor dibuka (`{}`) atau disimpan (`{"unduh":true}`) | `{"status":"dicatat"}` |
| `GET /desktop/api/data` | dataset yang boleh dibaca | `{"data":[...],"terpotong":bool,"rahasia":bool}` |
| `GET /desktop/api/data/<id>` | isi dataset (Parquet), perlu izin unduh data | berkas, atau 403 berisi alasan |

### Data live (versi 2026.12.19.70)

ALDs menyusun chart tanpa menyalin data; kueri dijalankan ALDx dengan hak dan RLS akun yang dipautkan.

| Alamat | Isi | Jawaban |
|---|---|---|
| `GET /desktop/api/live/<id>` | | `{id,nama,kolom:[{nama,jenis}],rahasia}`; jenis `angka`, `tanggal`, `teks`, `boolean` |
| `POST /desktop/api/live/<id>/kueri` | spesifikasi lembar Studio | `{kolom:[label],baris:[[nilai]],rahasia}` |
| `GET /desktop/api/live/<id>/nilai?kolom=X` | | `{nilai:[...]}`, terbanyak dulu, maksimal 300 |
| `POST /desktop/api/live/terbit` | `{judul,catatan,lembar:[{id,dataset_id,spek}],dasbor:{kartu:[...]}}` | 200 `{status:"ok",alamat,dilewati}`, atau **202** menunggu |

Melihat hasil bukan unduhan, jadi tidak perlu izin unduh. `terbit` perlu hak membuat chart dan dashboard, mengikuti
aturan persetujuan, maksimal 20 lembar; `catatan` belum disimpan.

`status` bernilai `menunggu`, `disetujui`, `ditolak`, atau `gagal`. Galat selalu `{"error": "..."}`.

### Yang dikerjakan ALDs (Windows)

- [ ] Kirim `X-Sps-Aplikasi: ALDs`.
- [ ] Tangani 202: tampilkan status menunggu; layar riwayat unggahan dari `/desktop/api/kiriman`, termasuk alasan tolak.
- [ ] Kotak masuk "Kiriman" dari `/desktop/api/terima`; lapor dibuka lewat `POST`.
- [ ] Untuk dataset kiriman pakai `/desktop/api/data/<objek_id>`; dashboard, chart, dan story dibuka di peramban (`alamat`).
- [ ] Mode rahasia: `SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE)`, matikan salin, ekspor, cetak; tanda air.

### Yang dikerjakan ALDm (Android)

- [ ] Sama seperti ALDs, dengan `X-Sps-Aplikasi: ALDm`.
- [ ] Mode rahasia: `window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)` pada semua layar yang menampilkan
      data ALDx; matikan bagikan dan salin; tanda air.
- [ ] Simpan status `rahasia` terakhir; saat luring anggap aktif.

Klien yang masuk lewat web (cookie sesi) atau token API, bukan token perangkat, membaca status Mode rahasia dari
`GET /kiriman/api/mode`, yang menghasilkan `{"rahasia": true|false}`. Jangan menebaknya dari isi halaman.

## 3. SwarmAI (nama dan sandi)

| Langkah | Alamat |
|---|---|
| Masuk | `POST /api/v1/security/login`, lalu `GET /api/v1/security/csrf_token/` |
| Kirim CSV | `POST /api/v1/database/<id>/upload/` |
| Status | `GET /kiriman/api/status/<nomor>` menghasilkan `{id,status,alasan,nama}` |

### Yang dikerjakan SwarmAI

- [ ] Kirim `X-Sps-Aplikasi: SwarmAI`.
- [ ] Setelah unggah, periksa status 202. Saat ini kode langsung mencari dataset lalu membuat chart; itu harus
      **ditunda** sampai status `disetujui`. Simpan nomor, judul, dan rencana chart, lalu lanjutkan saat disetujui
      (tombol "Periksa persetujuan" atau pemeriksaan berkala).
- [ ] Tampilkan alasan bila ditolak.
- [ ] Jangan mengirim ulang otomatis selama menunggu.
- [ ] Pakai akun ALDx **bukan** Admin atau Pengatur Data, supaya persetujuan berlaku.

## 4. Kesiapan di server ALDx

- [ ] Akun untuk tiap orang dibuat; peran **Pengatur Data** ditunjuk (minimal satu selain Admin).
- [ ] Koneksi tujuan unggah CSV mengizinkan unggah berkas; akun pengirim punya hak unggah.
- [ ] HTTPS terpasang untuk perangkat di luar komputer server.
- [ ] Mode rahasia diputuskan menyala atau tidak.

## 5. Uji terima bersama

1. Aplikasi mengunggah, muncul "menunggu", data belum terlihat di ALDx.
2. Pengatur Data menyetujui; status di aplikasi berubah; asal unggahan tampil di Jejak data.
3. Unggahan kedua ditolak dengan alasan; alasan tampil di aplikasi.
4. Atasan mengirim dashboard; penerima melihatnya; kolom "Dibuka" terisi.
5. Mode rahasia menyala: tangkapan layar gagal di ALDm dan ALDs.


## Kontrak sambungan bersama (ALDx, ALDs, ALDm, Alira)

Berkas `docs/kontrak/sambungan-aldx.json` mendefinisikan permintaan sambungan (kunci `aplikasi`: ALDs, ALDm, Alira), pengambilan data
(kepala `X-ALDs-Total-Baris`, `X-ALDs-Diperbarui`, `X-ALDs-Ada-Lagi`, parameter `?awal=&jumlah=` untuk pengambilan bertahap), dan kueri
live (`terpotong`, `batas`). Ujinya ada di sps_uji ("Kontrak sambungan"). Menjalankan uji yang sama dari repo ALDs, ALDm, dan Alira belum dikerjakan.

Tambahan (.85): `X-ALDs-Terbitan` pada `/desktop/api/terbit` (terbitan diganti, bukan digandakan), `GET /desktop/api/metrik`, `GET /desktop/api/versi`.
