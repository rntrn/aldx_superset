# Bahan Ajar Pelatihan ALDx

Paket untuk **pengajar/fasilitator** yang menyelenggarakan pelatihan di kantor pusat maupun cabang/unit.
**Mulai dari [Alur pelatihan](alur-pelatihan.md)**: kalender, penilaian, matriks menu × sesi, dan tindak lanjut.
Peserta belajar dari [tutorial](../tutorial/README.md); pengajar memakai modul di folder ini.

| Modul | Peserta | Durasi | Kelas maks. |
|---|---|---|---|
| [Level 1 · Pengguna](level-1-pengguna.md) | semua pengguna | 1 × 90 menit (+15 modul tambahan) | 30 |
| [Level 2 · Analis](level-2-analis.md) | pembuat laporan | 2 × 120 menit (+60 sesi tambahan) | 20 |
| [Level 3 · Pengatur Data](level-3-pengatur-data.md) | petugas hak akses data | 1 × 90 menit | 10 |
| [Level 4 · Admin data](level-4-admin-data.md) | pengelola data | 2 × 120 menit (+45 sesi tambahan) | 12 |
| [Level 5 · Admin server](level-5-admin-server.md) | tim TI | 2 × 150 menit (+60 sesi tambahan) | 8 |
| [Skenario lintas peran & ALDs](skenario-pelatihan.md) | campuran: pengguna, analis, Pengatur Data, Admin | ±3 jam | 16 |
| [Modul khusus · Runbook admin](modul-runbook-admin.md) | admin server & petugas jaga | 1 × 150 menit | 8 |

Setiap modul berisi: tujuan pembelajaran, persiapan, rencana sesi per menit, poin penyampaian,
demo, latihan dengan **kunci jawaban**, kuis dengan kunci, dan daftar periksa kompetensi.
Presentasi terbaru (urut per level, bisa disunting): [`presentasi/ALDx-presentasi.pptx`](presentasi/ALDx-presentasi.pptx).
Presentasi pendukung lama: deck **"ALDx: Sosialisasi"** (versi PDF: [`../pdf/presentasi-sosialisasi.pdf`](../pdf/presentasi-sosialisasi.pdf)).
Semua modul juga tersedia sebagai PDF siap cetak di [`../pdf/`](../pdf/).

## Akun dan contoh data per level

`scripts\data-latihan.ps1 -AkunUji` membuat akun latihan (sandi acak, dicetak sekali; hapus sesudah kelas).

| Level | Akun latihan | Peran | Contoh data |
|---|---|---|---|
| 1 Pengguna | `latih_pengguna` | Pengguna | dashboard *Latihan*, `latihan_penjualan` |
| 2 Analis | `latih_analis` | + Analis | `latihan_penjualan_harian`, [`contoh-target-cabang.csv`](berkas/contoh-target-cabang.csv) |
| 3 Pengatur Data | `latih_pengatur` | + Pengatur Data | [`contoh-gaji-fiktif.csv`](berkas/contoh-gaji-fiktif.csv) (data "sensitif" fiktif) |
| 4 Admin data | `latih_data` | + Penyusun Data | koneksi *Contoh sumber*, [`contoh-target-toko.xlsx`](berkas/contoh-target-toko.xlsx), set penerbangan |
| 5 Admin server | dibuat manual di server uji | Admin | set penerbangan besar (uji beban, cadangan) |
| RLS | `latihan.bandung`, `latihan.jakarta` | Pengguna + Latihan Cabang | tiga dataset latihan ber-RLS |

## Persiapan umum (H-3)

| Siapa | Apa |
|---|---|
| Admin server | jalankan `scripts\data-latihan.ps1` dan `scripts\uji.ps1` (semua LULUS) |
| Admin server | buat akun/role peserta (tanpa LDAP: Settings → List Users → +): Level 1 → Pengguna; Level 2 → + Analis; Level 3 → + Pengatur Data (ditunjuk Admin); Level 4 → + Penyusun Data (kelas latihan saja); Level 5 → server uji terpisah |
| Pengajar | coba seluruh latihan di modul dengan akun peserta |
| Pengajar | siapkan proyektor; buka dashboard latihan & Studio di tab terpisah |
| Panitia | pastikan semua komputer peserta bisa membuka alamat aplikasi (jaringan kantor/VPN) |

## Data latihan

Contoh kasus perpajakan (opsional, fiktif): `scripts\data-latihan.ps1 -Pajak`, dipakai pada sesi kasus Level 2.

Semua latihan memakai data **fiktif** perusahaan ritel rekaan *PT Contoh Sejahtera*
(`latihan_penjualan`, `latihan_lokasi_pelanggan`) dengan angka tetap. Peserta boleh mencoba apa saja
tanpa risiko membocorkan data perusahaan. Berkas latihan impor: [`berkas/contoh-target-toko.xlsx`](berkas/contoh-target-toko.xlsx).

Untuk latihan gabung tabel & demo data besar tersedia set **Penerbangan** (fiktif): 6 lembar saling terhubung
(maskapai, bandara, penerbangan, jadwal, penumpang, tiket) dalam tiga ukuran, 1.000 sampai 1 juta tiket lebih.
Kamus data, cara impor, dan angka kunci: [`berkas/README.md`](berkas/README.md).

Untuk latihan **hierarki, ramalan, dan data besar** tersedia `latihan_penjualan_harian` (fiktif, dimuat otomatis
oleh installer): penjualan harian 2021–2025 di 138 outlet, 17 provinsi, 30 kab/kota, 68 kecamatan, 10 subkategori,
**2.337.380 baris**, dengan hierarki bawaan *Wilayah*, *Kalender*, *Produk* dan dashboard
*Latihan: Wilayah & Prediksi*. Lebih besar untuk demo kecepatan: `scripts\data-latihan.ps1 -Skala 4` (± 9,3 juta baris).

| Pertanyaan (data harian) | Jawaban |
|---|---|
| Total penjualan 2021–2025 | **Rp20,31 triliun** (`20.3T`); margin **24,5%**; capaian target **100,4%** |
| Per tahun 2021 / 2022 / 2023 / 2024 / 2025 | 2,52 / 3,57 / 4,19 / 4,83 / 5,20 triliun |
| Pulau / provinsi / kab-kota terbesar | Jawa 12,77 T · DKI Jakarta 4,49 T · Jakarta Selatan 1,99 T |
| Kategori / subkategori terbesar | Elektronik 5,45 T · Ponsel 3,73 T |
| Hari rata-rata tertinggi / terendah | **Sabtu** · **Senin** |
| Bulan tertinggi | **Maret 2025**, Rp579,6 miliar (menjelang Lebaran 31 Mar 2025) |
| Hari tertinggi | **29 Maret 2025**, Rp33,0 miliar |
| Anomali yang ditanam | banjir Jakarta Timur 27 Jan–2 Feb 2025 (turun ± 85%); gangguan sistem Sulawesi Selatan 5 Okt 2023 (Rp0,05 miliar); promo 17 Agustus 2024 Gerai Mekarmulya (OT0105) Rp568 juta |
| Outlet buka sejak 1 Jan 2021 | 115 dari 138 (23 menyusul 2022–2024) |

### Peta fitur → data contoh

Semua di bawah ini dimuat otomatis oleh installer (`scripts\data-latihan.ps1`), sehingga setiap fitur di bahan ajar
bisa disimulasikan di instalasi baru tanpa data kantor.

| Fitur yang dilatih | Data contoh |
|---|---|
| Studio (23 jenis chart), ramalan, anomali, dashboard, filter pilihan | `latihan_penjualan`, dashboard *Latihan: Dashboard Penjualan* |
| Peta titik, kepadatan, provinsi | `latihan_lokasi_pelanggan` |
| Gabung tabel di Kueri Visual | `latihan_cabang` + `latihan_lokasi_pelanggan`; set Penerbangan (6 lembar Excel) |
| Kalkulasi cepat, skala warna tabel, ambang, kelompokkan nilai, dashboard dari template (umum & per bidang) | `latihan_penjualan` (angka kunci: total ±667 M; Jawa ±493 M) |
| Hierarki, data besar, analitik lengkap, N teratas, ukuran & dimensi terdefinisi | `latihan_penjualan_harian` (2,3 juta baris), `latihan_outlet` |
| Filter dashboard (pilihan, **rentang angka**, **rentang waktu**), drill-through | dashboard *Latihan* & *Latihan: Wilayah & Prediksi* (sama-sama punya filter Kategori; Wilayah punya Tahun & Rentang waktu) |
| **Hubungkan data**, pilih skema, **Ekstrak penuh & inkremental**, **impor banyak tabel** | koneksi **Contoh sumber (PostgreSQL)**: skema `toko` (cabang, produk, pelanggan, transaksi 200.000 baris, retur, stok) & `sdm` (pegawai, absensi); dataset `transaksi`, `pelanggan`. Tambah baris baru: `scripts\data-latihan.ps1 -TambahTransaksi 500` |
| **RLS / hak akses per cabang**, Lihat sebagai…, .aldx sesuai hak akses | role **Latihan Cabang Bandung** & **Latihan Cabang Jakarta** (aturan `kd_cabang`). Akun uji: `scripts\data-latihan.ps1 -AkunUji` (sandi acak dicetak sekali; hapus setelah latihan) |
| Impor berkas Excel/CSV, banyak lembar, berkas besar | `berkas/contoh-target-toko.xlsx`, `berkas/contoh-penerbangan-*.xlsx`, `scripts\data-penerbangan.ps1` |

Yang tetap butuh bahan dari luar: berkas Microsoft Access (.mdb/.accdb), server LDAP, SMTP untuk langganan email,
dan model AI (Ollama / LM Studio / key cloud).

Akun `Contoh sumber` hanya-baca dan tidak punya hak atas database metadata ALDx. Semua data rekaan.

Angka kunci yang sering dipakai:

| Pertanyaan | Jawaban |
|---|---|
| Total penjualan seluruh data | **Rp667,4 miliar** (`667B` di dashboard) |
| Total per tahun 2023 / 2024 / 2025 | 194,2 / 220,6 / 252,6 miliar |
| Cabang terbesar | Cabang Jakarta, 234,2 miliar |
| Kategori terbesar | Elektronik, 208,8 miliar |
| Saluran terbesar | Online, 227,5 miliar |
| Bulan tertinggi | Maret 2025, 25,9 miliar (ada lonjakan Elektronik Cabang Jakarta) |
| Total jumlah transaksi (dijumlah) | 769.358 |
| Provinsi belanja terbesar (lokasi pelanggan) | ID-JK (DKI Jakarta), 8,8 miliar; 514 pelanggan |

## Evaluasi

- **Kuis** di akhir sesi: lulus bila ≥ 70%.
- **Daftar periksa kompetensi**: pengajar mencentang saat peserta mendemonstrasikan.
- Sertifikat/catatan pelatihan mengikuti ketentuan unit penyelenggara.
- Kumpulkan masukan peserta: apa yang membingungkan → perbaiki tutorial.
