# 35 · Alur data v2 (graf) — Fase 3

Dokumen desain singkat untuk Fase 3 rencana ALDx Lumen (PK 3.1 - 3.3). Kode: `config/sps_studio/alur.py`.
Belum terhubung ke tampilan; alur lama di Studio tetap berjalan lewat `prep.py` seperti biasa.

## Skema

Alur disimpan sebagai graf: daftar `node` dan daftar `sisi`.

| Jenis node | Isi | Sisi masuk |
|---|---|---|
| `sumber` | `dataset_id` | tidak ada |
| `bersihkan` | `langkah`: format langkah `prep.py` (pilih, ganti_nama, ubah_tipe, bersihkan, filter, hitung, agregasi) | 1 |
| `gabung` | `tipe` (inner/left), `kunci`, `kolom` | tepat 2: `kiri` lalu `kanan` |
| `union` | `semua` (UNION ALL bila bukan `false`), `tipe` ({kolom: teks/angka/tanggal}) | tepat 2: `kiri` lalu `kanan` |
| `pivot` | `kelompok`, `kolom` (kolom pivot), `nilai` (1-30 nilai jadi kolom baru), `ukuran` ({kolom, agg}) | 1 |
| `unpivot` | `tetap`, `kolom` (dilebur jadi baris), `nama_kolom`, `nama_nilai`, `tipe` | 1 |
| `hasil` | `nama` | 1 (tanpa sisi keluar) |

Aturan: asiklik, maksimal 20 node, semua sumber satu database, id node unik, nama hasil unik. Satu graf boleh punya
lebih dari satu hasil. Sisi kanan gabung/union boleh node apa saja (**cabang**); satu node boleh dipakai beberapa
pemakai. Karena sisi yang dipakai berulang disusun ulang, ada batas 60 node yang disusun per hasil (3 x batas node).
Langkah gabung/union/pivot/unpivot tidak boleh ditulis di dalam node bersihkan.

Union mencocokkan kolom menurut NAMA (huruf besar/kecil diabaikan) dan hanya memuat kolom yang ada di kedua sisi. Untuk
menyamakan tipe, isi `tipe` dengan kolom yang perlu di-CAST di kedua sisi; kolom lain mengikuti aturan database.
Pivot butuh daftar nilai eksplisit (SQL tidak bisa membuat kolom dinamis); nama kolom baru = nilai dengan karakter
non-huruf/angka diganti `_`.

## Alur lama

`alur.dari_langkah(dataset_id, langkah)` mengubah daftar langkah menjadi graf satu garis
(sumber → bersihkan → gabung → bersihkan → … → hasil). Urutan langkah tetap persis.

## Kompilator

Tiap hasil disusun dari nol: telusuri sisi kiri ke hulu, ubah tiap node menjadi langkah `prep.py`
(gabung = langkah `gabung`), lalu jalankan `prep.lanjutkan`. Satu subquery per langkah. Karena memakai kompilator
langkah yang sama, SQL alur lama **identik** (diuji di `alur_uji.py`, dijalankan `sps_uji.py`). Hak akses
(`klausa_akses`, `aturan_salinan`) memakai `Alur.asal`/`Alur.gabung` yang sama, sehingga hasil mewarisi aturan semua sumber.

## Belum dikerjakan (paket berikut)

3.4 uji matriks RLS; 3.5 profil kolom; 3.6 saran AI; 3.7 API simpan per hasil (selesai: `alur.pratinjau/simpan/simpan_semua/muat`);
3.8-3.9 kanvas; 3.10 format .ald/.aldx.

## Hak akses pada cabang

Cabang kanan disusun sebagai alur sendiri, lalu `Alur.asal` dan `Alur.gabung` dibawa ke alur induk: setiap dataset di
cabang tercatat dengan penanda `#id:kolom`, sehingga `klausa_akses` dan `aturan_salinan` (prep.py) tetap mewarisi aturan
SEMUA sumber (AND). Aturan dataset kanan dipenuhi lewat kolom kunci gabung, atau (union) kolom yang namanya sama di sisi
kiri; bila tidak ada pasangan, penyimpanan ditolak seperti alur lama. Sisi kanan left join: baris tanpa pasangan tetap boleh.
