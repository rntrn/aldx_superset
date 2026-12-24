# 45 · Peran ALDx dan izin unduh

Data kantor dipakai bersama **di dalam** ALDx. Melihat, mengolah, membuat chart, membagikan, dan menayangkan boleh
dilakukan semua pengguna sesuai hak datanya. Membawanya **keluar** perlu izin.

## Peran

| Peran | Untuk | Menggantikan |
|---|---|---|
| **Pengguna** | semua orang: melihat, mengolah, membuat, membagikan, menayangkan | Gamma |
| **Analis** | tambahan SQL Lab dan Kueri Visual | sql_lab |
| **Penyusun Data** | tambahan membuat dataset dari tabel mana pun (perorangan, hati-hati) | Alpha |
| **Pengatur Data** | memberi izin unduh, menentukan siapa melihat data unggahan | baru |
| **Admin** / **Superadmin** | mengelola server dan boleh menyunting semua | tetap |
| ALDs, Penonton Sematan | otomatis (sambungan ALDs, dashboard sematan); jangan diberikan manual | |

Peran lama bawaan Superset dihapus. Anggota, akses dashboard, aturan RLS, dan akses datanya dipindah otomatis saat
pemasangan atau pembaruan.

Peran per bagian (mis. *Keuangan*) tetap boleh dibuat di Kelola › Role; dipakai untuk berbagi data dan RLS.

## Izin unduh (Kelola › Izin unduh)

| Jenis | Mencakup |
|---|---|
| Data | CSV, Excel, TXT, salin tabel, hasil ML (CSV), membuat langganan atau peringatan |
| Tampilan | gambar, PDF, PowerPoint, berkas `.ald` / `.aldx`, ekspor definisi |

- Berkas `.aldx` yang membawa data perlu **kedua** izin.
- Pengguna mengirim permintaan dengan alasan. Pengatur Data atau Admin menyetujui untuk 1, 7, 30 hari, atau tanpa batas.
- Izin juga bisa diberikan langsung ke seorang pengguna atau semua anggota sebuah role.
- Pengatur Data tidak bisa memberi izin kepada dirinya sendiri (termasuk lewat role yang ia ikuti).
- Admin selalu boleh. Penonton dashboard sematan tidak bisa mengunduh.
- Semua keputusan tercatat di jejak audit (kelompok `izin`).

Hanya Admin yang menunjuk Pengatur Data (di bagian bawah halaman yang sama).

## Siapa melihat data apa (RLS)

- **RLS menyaring baris saat kueri dijalankan**, menurut siapa yang membuka. Berlaku di dashboard, Studio, SQL Lab, dan
  berkas yang diunduh. Pengaturannya di Kelola › Hak akses data (RLS), lihat [08](08-hak-akses-data.md).
- **Data unggahan** (`.aldx` atau ALDs) awalnya hanya terlihat pengunggah dan Admin. Membagikan dashboard saja tidak
  cukup: penerima akan melihat kosong atau ditolak. Di halaman Izin unduh, Pengatur Data mencentang role yang boleh
  melihat datanya. Yang dicentang melihat **seluruh baris** data itu.
- Pembatasan per baris (mis. tiap cabang hanya datanya) dibuat sebagai aturan RLS tambahan.

## Batasnya

- Yang tampil di layar tetap bisa difoto, disalin tangan, atau diambil lewat alat pengembang peramban. Izin unduh
  mencegah pengambilan mudah dan massal, bukan menggantikan aturan kantor.
- Berkas yang sudah diunduh tidak ikut tercabut saat izin dicabut.
- Langganan bergambar yang sudah dibuat tetap terkirim; hapus bila izinnya dicabut.
- Data yang dimuat sendiri di aplikasi desktop ALDs tidak diatur server. Data yang diambil dari ALDx mengikuti izin unduh
  dan tidak bisa diekspor dari ALDs, lihat [44](44-sambungan-alds.md).
