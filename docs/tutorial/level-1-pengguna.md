# Level 1 · Pengguna: Membaca Dashboard

**Untuk:** semua pengguna · **Waktu:** ± 1 jam · **Hasil:** bisa login, membuka dashboard,
menyaring data, mengunduh, dan bertanya ke Asisten AI.

> Beberapa tombol bawaan Superset berbahasa Inggris. Terjemahannya ditulis dalam kurung.

---

## 1. Masuk (login)

![Halaman login](../gambar/tutorial/l1-01-login.png)

1. Buka browser (Chrome/Edge), ketik alamat yang diberikan admin, misalnya `http://analytics.perusahaan.local:8088`.
2. **(1) Nama pengguna**: akun yang diberikan admin. Bila kantor memakai login jaringan (LDAP/Active
   Directory), pakai username yang sama dengan login komputer kantor.
3. **(2) Password**: password akun tersebut.
4. Klik **Masuk**.

Halaman login menampilkan nama, logo, dan warna perusahaan Anda; latarnya bergerak perlahan.
Bila komputer Anda diatur untuk mengurangi animasi, latar tampil diam. Tampilan bawaan Superset
tetap tersedia di alamat `/login/?klasik=1`.

| Masalah | Penyebab | Yang dilakukan |
|---|---|---|
| "Nama pengguna atau password salah" | salah ketik, atau password baru saja diganti | ulangi; pastikan Caps Lock mati |
| Halaman tidak terbuka | di luar jaringan kantor | sambungkan VPN kantor / tanyakan alamat ke admin |
| Setelah login, dashboard kosong | hak akses belum diatur | hubungi admin data unit Anda |

Setelah login, Anda melihat **Beranda** (atau halaman depan yang ditentukan admin).

**Mengenal layar** ([22](../22-cangkang-aplikasi.md)): menu di **kiri** tersusun sesuai urutan kerja; kotak
**Cari** di atas (`Ctrl + K`) menemukan halaman, dashboard, atau chart; tombol **?** menjelaskan cara pakai
halaman yang sedang dibuka; bahasa (Indonesia, English, 日本語) dan tombol **Keluar** ada di menu **avatar** kanan atas. Di ponsel, menu ada di
bilah bawah dan tombol ☰.

---

## 2. Mencari dashboard

![Daftar dashboard](../gambar/tutorial/l1-02-daftar-dashboard.png)

1. Klik **Daftar dashboard** di menu kiri (grup *Dashboard & Story*). Cara cepat: tekan `Ctrl + K`, ketik nama
   dashboard, lalu `Enter`. Anda hanya melihat menu yang boleh dipakai.
2. Ketik sebagian judul di kotak pencarian, misalnya `latihan`.
3. **(2)** Klik judul **Latihan: Dashboard Penjualan (fiktif)**.

Tips: klik **bintang ☆** di sebelah judul dashboard untuk menjadikannya favorit; dashboard favorit
muncul di Beranda.

---

## 3. Membaca dashboard

![Dashboard](../gambar/tutorial/l1-03-dashboard.png)

| No | Bagian | Fungsi |
|---|---|---|
| 1 | **Filters and controls** (Filter) | menyaring seluruh dashboard |
| 2 | Judul & tombol | nama dashboard, ↻ muat ulang, ⋯ menu lain |

- Setiap kotak adalah satu chart. Arahkan kursor ke batang/titik untuk melihat angka lengkapnya.
- Angka **667B** artinya Rp667 miliar (lihat [kamus singkatan](README.md#membaca-singkatan-angka)).
- Gulir ke bawah untuk chart berikutnya, termasuk peta.

![Dashboard lengkap](../gambar/tutorial/l1-03b-dashboard-penuh.png)

> **Data yang Anda lihat sesuai hak akses Anda.** Bila admin mengatur hak akses data, pengguna
> cabang hanya melihat data cabangnya. Dua orang bisa membuka dashboard yang sama dengan angka berbeda; itu normal.

---

## 4. Menyaring data (filter)

![Filter dibuka](../gambar/tutorial/l1-03c-filter-dibuka.png)

1. Di panel kiri, klik kotak **Cabang**.
2. Centang satu atau beberapa nilai, misalnya `Cabang Jakarta`.
3. Klik **Apply filters** (Terapkan filter) di bawah panel.
4. Semua chart berubah. Untuk mengembalikan: **Clear all** (Hapus semua) → **Apply filters**.

**Klik-filter (cross filter):** klik satu batang/potongan pie, misalnya `Elektronik`. Chart lain ikut
tersaring ke Elektronik. Klik lagi bagian yang sama untuk membatalkan.

Panel filter bisa disembunyikan dengan ikon **|←** agar chart lebih lebar.

---

## 5. Menu setiap chart: unduh, layar penuh, lihat tabel

![Menu chart](../gambar/tutorial/l1-04-menu-chart.png)

Arahkan kursor ke chart, klik **⋮** di pojok kanan atas.

| Menu | Arti |
|---|---|
| Force refresh | ambil data terbaru (abaikan cache) |
| Enter fullscreen | perbesar chart ke layar penuh |
| View as table | lihat angka chart sebagai tabel |
| Drill to detail | lihat baris data rinci di balik chart |
| **(2) Download → Export to .CSV / Excel** | unduh data chart |
| **Download → Download as image** | unduh gambar chart (untuk bahan paparan) |

Menu **Download** hanya muncul bila Anda diberi izin unduh. Data yang terunduh tetap mengikuti hak
akses Anda. Simpan file unduhan sesuai ketentuan kerahasiaan data perusahaan.

---

## 6. Bertanya ke Asisten AI

![Panel Asisten AI](../gambar/app/a10-panel-ai.png)

1. Klik **✦** di bilah atas, atau tekan `Ctrl + I`. Panel muncul di kanan, di halaman mana pun.
   (Tombol ini muncul bila admin mengizinkan role Anda. Bila panel menampilkan **Sambungkan Asisten AI**,
   artinya AI belum disambungkan: minta admin mengikuti [28-sambungkan-asisten-ai.md](../28-sambungkan-asisten-ai.md).)
2. Panel dibuka dalam mode **Otomatis**: Anda cukup bertanya, ALDx memilih peran ahli yang tepat (analis, panduan,
   data engineer, ...) dan menuliskannya di atas jawaban, mis. *Dijawab /analis · menyebut 'penjualan'*.
   Klik salah satu contoh, atau ketik pertanyaan sehari-hari, misalnya: *"Berapa total penjualan tiap cabang tahun 2025?"*
3. Asisten mencari dataset, menjalankan query **dengan hak akses Anda**, lalu menjawab beserta tabel.
   Tabel jawaban punya tombol **Ekspor** (Excel, CSV, gambar, ...).
4. Bingung cara memakai menu? Tanyakan saja, mis. *"bagaimana cara membuat dashboard?"*: otomatis dijawab `/panduan`.
   Ingin memaksa satu peran? Klik chip perannya atau ketik `/panduan`, `/analis`, ... di depan pertanyaan.
5. Pemilik dashboard bisa meminta perubahan, mis. *"tambah filter cabang di dashboard ini"*: muncul kartu **Rencana
   perubahan** → **Simpan perubahan** → bisa **Urungkan**. Belum ada yang berubah sebelum Anda menekan Simpan.

Tips bertanya:
- Asisten sudah tahu dataset, chart, dan dashboard yang boleh Anda buka, serta halaman yang sedang terbuka.
  Buka dashboard lalu tanya *"jelaskan dashboard ini"* atau *"kategori mana yang paling turun?"*.
- Sebut ukuran, pengelompokan, dan periode: *"penjualan Elektronik per bulan 2025"*.
- Bila jawaban kurang tepat, perjelas: *"hanya Cabang Jakarta"*.
- Asisten bisa salah. Cocokkan angka penting dengan dashboard resmi.
- Di Beranda, ketik pertanyaan di kotak Cari lalu klik **Tanya AI**.

![ald merangkum dashboard](../gambar/tutorial/t-ald-analisa.png)

**Yang dijawab ald dalam hitungan detik** (tidak perlu menunggu model AI), dari halaman mana pun:

| Tulis | Hasil |
|---|---|
| *"analisa halaman ini"* / *"ringkas dashboard ini"* | poin berangka dari yang sedang tampil |
| *"omzet bulan ini berapa"* · *"besok mending jualan apa"* | angka dan saran dari data penjualan yang boleh Anda lihat |
| *"dashboard yang kemarin saya kerjakan"* · *"cariin yang soal cabang"* | daftar beserta tautannya |
| *"cetak dashboard wilayah"* · *"buka topologi"* | membuka halaman cetak atau menu yang diminta |
| *"bikinin dashboard dari penjualan"* | dashboard baru, halaman edit terbuka |

Pertanyaan lain dijawab model AI dan bisa lebih lama. Superadmin bisa mengubah cara ini lewat *Jawaban berpola*.

**Ringkasan AI otomatis.** Saat membuka dashboard, chip **✦ Ringkasan AI** di bilah atas menulis *Meringkas…*,
lalu siap diklik: kartu berisi 3–5 poin berangka dan satu baris **Perlu perhatian**. **Perbarui** membuat ulang,
**Tanya lanjut** membuka panel Asisten. Angkanya mengikuti hak akses Anda, dari keadaan awal dashboard (tanpa filter).
Bila admin memilih mode *klik*, ringkasan baru dibuat setelah Anda menekan **Buat ringkasan**.

Penjelasan lengkap peran: [23-asisten-ai-peran-ahli.md](../23-asisten-ai-peran-ahli.md).

---

## 6a. Ekspor tabel & grafik halaman ALDx

![Menu ekspor](../gambar/app/a15-menu-ekspor.png)

Di halaman ALDx (Kueri Visual, Studio Visual, Asisten AI, ...) arahkan kursor ke tabel atau grafik, klik
**Ekspor** di pojok kanan atas: **Gambar** (PNG), **PDF / cetak**, **Excel**, **CSV**, **Teks**, atau **Salin tabel**.
Isi berkas = data yang tampil di layar Anda (hak akses tetap berlaku).

## 6b. Menyaring dashboard

1. Buka dashboard, pilih nilai di panel filter (mis. **Cabang** = `Cabang Bandung`), lalu **Apply filters**.
2. Atau klik batang/irisan pada chart untuk menyaring chart lain.
3. Belum ada filternya? Pemilik dashboard menambahkannya lewat menu **⋯** › **Tambah filter**.

## 6c. Komentar & rating

Saat dashboard terbuka, klik tombol **komentar** di bilah atas → pilih bintang → tulis komentar → **Kirim**.
Komentar tampil untuk orang lain setelah disetujui Superadmin. Detail: [docs/25](../25-berkas-filter-global-ulasan.md).

- **Balas** komentar orang lain; ketik **@** lalu nama untuk menyebut rekan (pilih dari saran).
- Titik biru di avatar = ada pemberitahuan (Anda disebut / komentar Anda dibalas). Klik avatar untuk membacanya.

## 6d. Mode gelap & ponsel

- Avatar › **Tampilan** › *Gelap* (atau *Ikuti sistem*). Dashboard ikut gelap; nyaman untuk layar pantau.
- Di ponsel, tombol komentar, filter, Asisten & bantuan ada di tombol **…** kanan atas.

## 6e. Dashboard lebih dalam: telusuri, tampilan tersimpan, kesegaran data, PowerPoint

![Tampilan tersimpan](../gambar/app/n2-tampilan-tersimpan.png)

| Ingin | Cara | Hasil yang benar |
|---|---|---|
| Melihat angka yang sama di dashboard lain | klik batang/irisan (mis. *Elektronik*) → **klik kanan** → **Telusuri ke dashboard lain…** → pilih dashboard tujuan | tujuan terbuka **sudah tersaring**; chip **← nama dashboard asal** di bilah atas mengantar pulang |
| Menyimpan kombinasi filter | atur filter → tombol **Telusuri** (ikon dua kotak berpanah) → **Tampilan tersimpan** → ketik nama → **Simpan tampilan ini** | nama tampil di daftar; klik = dashboard terbuka dengan filter itu; **×** menghapus |
| Tahu seberapa baru datanya | lihat bilah atas dashboard | **Data: 2 jam lalu** = data di ALDx Engine paling lama diperbarui 2 jam lalu · **Data langsung** = dibaca langsung dari sumber · bingkai jingga = lebih dari 2 hari atau penyegaran terakhir gagal |
| Membuat slide presentasi | tombol **PowerPoint** (ikon layar presentasi) di bilah atas | berkas `.pptx`: sampul (judul, filter aktif, waktu) + **satu chart per slide** |

Catatan:
- Tampilan tersimpan **milik akun Anda** (maksimal 20 per dashboard); orang lain tidak melihatnya.
- PowerPoint memuat chart pada **tab yang sedang tampil**; buka tab lain lalu ekspor lagi bila perlu.
- Arahkan kursor ke label kesegaran untuk rincian per dataset. Detail: [docs/25 §2b–2c](../25-berkas-filter-global-ulasan.md),
  [docs/26 §7b–7c](../26-langganan-versi-ponsel-lihat-sebagai.md).

---

## 7. Latihan mandiri

Kerjakan di dashboard **Latihan: Dashboard Penjualan (fiktif)**. Jawaban di
[bahan ajar Level 1](../bahan-ajar/level-1-pengguna.md#kunci-jawaban); latihan **T1–T5**: [kunci tambahan](../bahan-ajar/level-1-pengguna.md#kunci-jawaban-tambahan).

1. Berapa total penjualan seluruh data latihan?
2. Cabang mana penjualannya paling besar?
3. Kategori apa yang paling besar porsinya?
4. Saring **Kategori = Kesehatan & Kecantikan**. Berapa kira-kira total penjualannya?
5. Unduh data chart "Penjualan per cabang" sebagai CSV (perlu [izin unduh](#mengunduh-perlu-izin)), lalu buka di Excel.
6. Buka panel Asisten AI (`Ctrl + I`), tanyakan *"penjualan per cabang"*, lalu ekspor tabel jawabannya ke Excel.
7. Tulis komentar di dashboard latihan yang menyebut rekan Anda dengan `@`. Apa yang terlihat di avatar rekan itu
   setelah komentar disetujui?
- **T1.** Di dashboard **Latihan: Dashboard Penjualan (fiktif)**, klik irisan **Elektronik** pada pie, **klik kanan** → *Telusuri ke
   dashboard lain…* → pilih tujuan. Dashboard apa yang terbuka dan berapa total penjualannya?
- **T2.** Simpan keadaan itu sebagai **tampilan tersimpan** bernama `Elektronik`, hapus semua filter, lalu buka tampilan itu lagi.
- **T3.** Baca label kesegaran di dashboard *Latihan: Wilayah & Prediksi*. Apa artinya?
- **T4.** Ekspor dashboard *Latihan: Wilayah & Prediksi* ke **PowerPoint**. Berapa slide yang dihasilkan?
- **T5.** Buka dashboard *Latihan: Wilayah & Prediksi*, tunggu chip **✦ Ringkasan AI** siap, lalu klik. Berapa poin yang tampil,
   apa isi baris *Perlu perhatian*, dan cocokkan satu angkanya dengan chart di dashboard.

## 8. Ringkasan

- Login dengan akun Anda → **Dashboards** → pilih dashboard.
- Saring dengan panel kiri (**Apply filters**) atau klik bagian chart.
- **⋮** di tiap chart: unduh, layar penuh, lihat tabel.
- **✦ / `Ctrl + I`**: Asisten AI di halaman mana pun; **Ekspor** di tabel & grafik halaman ALDx.
- Angka mengikuti hak akses Anda secara otomatis.
- **Klik kanan** chart → telusuri ke dashboard lain; **Tampilan tersimpan** menyimpan filter bernama; label **Data: … lalu**
  menunjukkan kesegaran; tombol **PowerPoint** membuat slide dari dashboard.
- Peta semua menu & siapa yang memakainya: [docs/33](../33-peta-menu-per-level.md).

Lanjut ke [Level 2 · Analis](level-2-analis.md) untuk membuat chart sendiri.

## Fitur baru: suka, Milik Saya, login cepat

- **Suka & komentar:** tombol komentar di bilah atas dashboard.
- **Milik Saya** (Beranda): semua milik Anda dan yang bisa Anda buka.
- **Login cepat:** menu akun › Login cepat, lalu di halaman login tekan *Masuk cepat*.

Langkah lengkap: [modul 41](../41-berbagi-portal-login-ml.md).

## Tampilan baru

- **Halaman masuk:** isi email atau nama pengguna dan password di kiri, lalu **Masuk**. Tombol **Lihat** menampilkan password.
- **Layar tunggu** dengan batang bergerak berarti halaman sedang dimuat; tidak perlu mengeklik ulang.
- Menu yang sedang dibuka ditandai kotak gelap di sisi kiri.

## Perintah cepat (Ctrl+K)

Tekan **Ctrl+K**, ketik `perintah`, lalu pilih yang dibutuhkan. Daftarnya ada di
[43 · Perintah siap pakai](../43-perintah.md#4-untuk-pengguna-ctrlk).

## Mengunduh perlu izin

Melihat, menyaring, dan berbagi tautan boleh. **Mengunduh** (CSV, Excel, gambar, PDF, PowerPoint) perlu izin:
menu **Kelola › Izin unduh › Minta izin**, pilih jenisnya, tulis alasan, kirim. Sesudah disetujui, muat ulang halaman.
Izin ada masa berlakunya. Data yang Anda lihat bisa berbeda dengan rekan: itu aturan hak akses, bukan galat.
