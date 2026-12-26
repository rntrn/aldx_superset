# 47 · Kiriman data: persetujuan, pengiriman, pelacakan, Mode rahasia

Menu **Dashboard & Story › Kiriman data** (`/kiriman/`).

## 1. Alur

```mermaid
flowchart LR
  A[ALDs / ALDm / SwarmAI / web] -->|unggah| Q{Pengunggah penyetuju?}
  Q -->|ya| X[(ALDx)]
  Q -->|tidak| M[Menunggu]
  M -->|disetujui| X
  M -->|ditolak + alasan| R[Selesai, isi dibuang]
  X -->|Kirim| P[Penerima]
  P -->|dibuka / diunduh| L[Pelacakan]
```

## 2. Siapa berperan apa

| Peran | Bisa | Ditunjuk oleh |
|---|---|---|
| **Admin** / **Superadmin** | menyetujui, mengirim apa pun, melacak semua, Mode rahasia | Admin |
| **Pengatur Data** | menyetujui, mengirim apa pun, melacak semua, memberi izin unduh | Admin, di bagian bawah **Kelola › Izin unduh** |
| Pemilik objek | mengirim dashboard, chart, story miliknya dan melacak kirimannya | otomatis |
| Pengguna lain | mengunggah (lewat persetujuan), menerima | otomatis |

Unggahan sendiri tidak bisa disetujui sendiri. Unggahan penyetuju langsung masuk, tetap tercatat di riwayat.

## 3. Unggahan (bawah ke atas)

Yang ditahan: impor `.ald` / `.aldx` (web), unggahan ALDs dan ALDm, serta unggah CSV, Excel, atau Parquet
(web dan SwarmAI). Selama menunggu, data **belum** ada di ALDx.

Penyetuju membuka unggahannya, melihat pratinjau (kolom dan 20 baris, atau isi berkas), lalu **Setujui** atau
**Tolak** dengan alasan. Persetujuan mengimpor berkas sebagai akun pengunggah, sehingga hak dan RLS akun itu berlaku.

Riwayat menyimpan: waktu, pengunggah, aplikasi, komputer atau ponsel, alamat, nama berkas, sidik SHA-256, ukuran,
urutan unggahan dengan nama sama, pemutus, dan alasan. Asal unggahan tampil di **Jejak data** pada dataset yang
terbentuk. Isi berkas dibuang dari antrean setelah diputuskan.

Dimatikan hanya bila perlu: `SPS_PERSETUJUAN_UNGGAH=0` pada lingkungan container web.

## 4. Pengiriman (atas ke bawah)

Pilih dashboard, chart, story, atau dataset (dataset khusus penyetuju), penerima (orang atau role), lalu **Kirim**.

- Penerima mendapat hak baca data objek itu. Aturan per baris (RLS) tetap berlaku. Data unggahan yang terkunci
  dibuka untuk penerima kiriman.
- **Cabut** melepas hak yang diberikan kiriman, bila tidak ada kiriman aktif lain untuk objek yang sama.
- Anggota role yang masuk **setelah** pengiriman tidak ikut menerima.

## 5. Pelacakan

| Tercatat | Tidak tercatat |
|---|---|
| dibuka (pertama dan jumlahnya) | foto layar, tangkapan layar di peramban |
| unduhan data chart (CSV, Excel) | salin tangan |
| ekspor definisi, data diambil ALDs/ALDm | gambar atau PDF yang dibuat di dalam peramban |

Halaman juga menampilkan apakah tiap penerima saat ini punya [izin unduh](45-izin-unduh-dan-peran.md).

## 6. Mode rahasia

**Pusat Kendali › Pengaturan › Mode rahasia** (bawaan mati).

| Perlindungan | Peramban | ALDm (Android) | ALDs (Windows) |
|---|---|---|---|
| Tanda air nama dan waktu | ya | di aplikasi | di aplikasi |
| Cetak, salin, klik kanan dimatikan | ya | ya | ya |
| Tangkapan layar benar-benar diblokir | **tidak bisa** | ya (`FLAG_SECURE`) | ya (`SetWindowDisplayAffinity`) |
| Perayap dan bot ditolak, `robots.txt`, tanpa indeks | ya | - | - |
| Jawaban data tidak disimpan cache | ya | - | - |

Kolom ALDm dan ALDs berlaku setelah aplikasinya menerapkan [48](48-sambungan-aplikasi.md). Peramban tidak punya
cara melarang tangkapan layar sistem operasi; bila data tidak boleh bisa difoto dari layar komputer, batasi aksesnya
ke aplikasi atau perangkat kantor yang dikelola. Kamera dari luar tidak bisa dicegah oleh perangkat lunak mana pun.

Penolakan perayap berdasarkan nama klien (`User-Agent`) dan bisa dipalsukan. Pengaman utamanya tetap login, hak
akses, dan batas permintaan per detik.

## 7. Batas yang perlu diketahui

- Impor definisi lewat menu bawaan (dashboard, chart, dataset berformat ZIP) tidak melewati antrean.
- Belum ada pemberitahuan surel atau dorong; penerima dan penyetuju melihatnya di menu Kiriman data.
- Antrean menyimpan berkas di metadb sampai diputuskan, maksimal 20 per orang.
