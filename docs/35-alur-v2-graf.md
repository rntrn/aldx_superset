# 35 · Alur data v2 (graf) — Fase 3, tahap awal

Dokumen desain singkat untuk Fase 3 rencana ALDx Lumen (PK 3.1 dan 3.2). Kode: `config/sps_studio/alur.py`.
Belum terhubung ke tampilan; alur lama di Studio tetap berjalan lewat `prep.py` seperti biasa.

## Skema

Alur disimpan sebagai graf: daftar `node` dan daftar `sisi`.

| Jenis node | Isi | Sisi masuk |
|---|---|---|
| `sumber` | `dataset_id` | tidak ada |
| `bersihkan` | `langkah`: format langkah `prep.py` (pilih, ganti_nama, ubah_tipe, bersihkan, filter, hitung, agregasi) | 1 |
| `gabung` | `tipe` (inner/left), `kunci`, `kolom` | tepat 2: `kiri` lalu `kanan` |
| `hasil` | `nama` | 1 (tanpa sisi keluar) |

Aturan: asiklik, maksimal 20 node, semua sumber satu database, id node unik, nama hasil unik. Satu graf boleh punya
lebih dari satu hasil. Saat ini sisi kanan gabung harus berupa node `sumber`; cabang di sisi kanan (union, pivot)
menyusul di PK 3.3.

## Alur lama

`alur.dari_langkah(dataset_id, langkah)` mengubah daftar langkah menjadi graf satu garis
(sumber → bersihkan → gabung → bersihkan → … → hasil). Urutan langkah tetap persis.

## Kompilator

Tiap hasil disusun dari nol: telusuri sisi kiri ke hulu, ubah tiap node menjadi langkah `prep.py`
(gabung = langkah `gabung`), lalu jalankan `prep.lanjutkan`. Satu subquery per langkah. Karena memakai kompilator
langkah yang sama, SQL alur lama **identik** (diuji di `alur_uji.py`, dijalankan `sps_uji.py`). Hak akses
(`klausa_akses`, `aturan_salinan`) memakai `Alur.asal`/`Alur.gabung` yang sama, sehingga hasil mewarisi aturan semua sumber.

## Belum dikerjakan (paket berikut)

PK 3.3 node union/pivot/cabang; 3.4 uji matriks RLS; 3.5 profil kolom; 3.6 saran AI; 3.7 API simpan per hasil;
3.8-3.9 kanvas; 3.10 format .ald/.aldx.
