# 44 · Sambungan ALDs (aplikasi desktop)

ALDs adalah aplikasi desktop untuk menyusun chart dan dashboard di laptop, lalu mengirimnya ke ALDx.

## 1. Dua akun, satu orang

| | Akun ALDs | Akun ALDx |
|---|---|---|
| Dibuat di | laptop, saat ALDs pertama dibuka | server, oleh Admin |
| Gunanya | mengunci aplikasi di laptop itu | menentukan hak atas data, chart, dashboard |
| Sandi | hanya di laptop, tidak pernah dikirim | hanya di server |

Keduanya **dipautkan** saat Admin menyetujui permintaan sambungan. Sandi tidak perlu sama.

## 2. Menyambungkan

1. Di ALDs: menu pengguna › **Server ALDx**, isi alamat server, lalu ajukan. Alamat wajib `https://`
   (`http://` hanya untuk `localhost`).
2. Di ALDx, Admin membuka **Kelola › Sambungan ALDs**.
3. Halaman itu menampilkan akun ALDx yang mirip (surel, nama pengguna, nama lengkap) beserta perannya, apakah sudah
   punya komputer tersambung.
4. Admin memilih akun lalu **Setujui**. Akun Admin tidak pernah terpilih otomatis.
   Akun itu mendapat peran **ALDs**: boleh mengunggah data, chart, dan dashboard, apa pun peran lainnya. Peran ini juga
   berlaku di web, dan dicabut saat tidak ada lagi komputer yang disetujui.
5. Di ALDs: periksa persetujuan. Setelah disetujui, tujuan **Unggah** tersedia.

> Nama, surel, dan peran dari ALDs diisi sendiri oleh pemohon dan **tidak diverifikasi**. Setujui hanya permintaan
> yang Anda kenal. Bila tidak ada akun yang cocok, buat dulu di **Kelola › Pengguna**.

## 3. Mengunggah dan menyunting

- Di ALDs: **Terbitkan** › Tujuan **Unggah**. Yang dikirim: data dari lembar terpilih, chartnya, dan dashboard.
- Unggahan berjalan sebagai akun ALDx yang dipautkan, sehingga izin dan RLS akun itu berlaku.
- **Mengambil data:** di ALDs, tombol **Dari ALDx**. Yang tampil hanya data yang boleh dibaca akun itu; barisnya
  mengikuti RLS. Menyalinnya perlu [izin unduh data](45-izin-unduh-dan-peran.md). Proyek ALDs tidak menyimpan salinannya:
  setiap dibuka, data diambil lagi dan izin diperiksa lagi.
  Salinan dibatasi **100.000 baris** (Pusat Kendali › Pengaturan › *Berkas .aldx: baris maksimal per dataset*). Bila
  data lebih besar, ALDs memperingatkan bahwa totalnya tidak lengkap.
  Proyek yang memakai data itu tidak bisa diekspor ke berkas di laptop, dan isinya tidak dikirim ke AI di luar laptop.
- Membagikan data unggahan: [45](45-izin-unduh-dan-peran.md).
- Data hanya terlihat oleh pengunggah dan Admin sampai Admin membagikannya. Chart ramalan dan tren dari data itu ikut
  terbagi. Bila Admin kemudian menambah aturan RLS lain pada data tersebut, chart ramalan dan tren kembali hanya terlihat
  oleh pengguna dengan lingkup akses yang sama dengan pembuatnya, mulai penyegaran malam berikutnya.
- Chart bisa dibuka dan disunting di **Studio Visual**; dashboard di **Studio** atau editor dashboard. Dashboard dibuat
  sebagai draf sampai diterbitkan.
- Unggah ulang membuat salinan baru; yang lama tidak ditimpa.

Tanpa sambungan, berkas `.aldx` tetap bisa diimpor lewat menu **Berkas .ald / .aldx**.

## 4. Mencabut

**Sambungan ALDs › Cabut** langsung mematikan token komputer itu. **Putuskan** di ALDs melakukan hal yang sama dari
sisi pengguna (bila server tidak terjangkau, hanya laptop yang lupa tokennya). Menonaktifkan akun ALDx juga menghentikan unggahan.
Token berlaku 30 hari dan diperbarui saat ALDs memeriksa persetujuan.

## 5. Yang belum ada

- Mengambil chart, dashboard, atau story **dari** ALDx ke ALDs (data sudah bisa).
- Mengirim story.
