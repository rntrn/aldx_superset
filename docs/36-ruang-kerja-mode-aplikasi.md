# 36 · Ruang Kerja (kurasi) & Mode Aplikasi

Dua fitur **baca-saja** di atas dashboard yang sudah ada, untuk audiens yang tidak perlu (dan tidak boleh)
membuka Studio/editor Superset. Keduanya di modul `config/sps_ruang_kerja/`, menu **"SPS Dashboard" → Ruang
Kerja** atau lewat aksi baru di menu ⋯ halaman dashboard.

## 1. Ruang Kerja (kurasi)

Pemilik dashboard mengumpulkan satu atau lebih dashboard **miliknya sendiri** + catatan pengantar (markdown
sederhana: `**tebal**`, baris baru) jadi satu halaman yang bisa dibagikan ke audiens non-teknis — tanpa
editor Studio, tanpa kontrol tambahan selain filter dashboard asli.

1. Di halaman dashboard: menu ⋯ → **"Tambah ke Ruang Kerja"** (atau tombol **+ Ruang kerja baru** di
   `/ruang-kerja/`).
2. Isi nama, catatan pengantar, pilih dashboard yang disertakan (hanya dashboard yang Anda miliki/Anda Admin),
   lalu atur siapa yang boleh membaca (lihat §3).
3. Ruang kerja tampil di `/ruang-kerja/a/<id>`: judul, catatan, lalu setiap dashboard dirender apa adanya
   (`standalone=1`, chrome Superset minimum) — bukan salinan data, bukan cache; selalu data & filter terkini
   dashboard aslinya.

## 2. Mode Aplikasi

Pemilik dashboard mendefinisikan satu atau lebih **parameter aplikasi** yang dipetakan ke filter native yang
*sudah ada* di dashboard itu (dropdown → filter pilihan, tanggal → filter rentang waktu, teks → filter
pilihan dengan nilai bebas). Sistem lalu membuat tautan formulir terpisah: pengguna mengisi formulir
sederhana, sistem merender dashboard itu dengan filter **terkunci** sesuai nilai yang dipilih — tanpa akses
ke Studio/editor sama sekali.

1. Di halaman dashboard: menu ⋯ → **"Jalankan sebagai Aplikasi"**.
2. Untuk tiap parameter: nama tampilan, kolom filter dashboard yang dipetakan, dan tipe (dropdown/tanggal/teks).
   Pilihan dropdown diambil otomatis dari nilai kolom (dibatasi 200 nilai).
3. Atur siapa yang boleh menjalankan (§3), simpan. Tautan viewer: `/ruang-kerja/aplikasi/<id_dashboard>`.
4. Viewer mengisi formulir → **Jalankan** → dashboard dirender dengan `native_filters` terkunci ke pilihan itu
   (mekanisme yang sama dengan [filter dashboard](25-berkas-filter-global-ulasan.md)); viewer tidak melihat
   panel filter lain atau kontrol edit.

## 3. Izin

Default **TIDAK publik**: hanya pemilik dashboard & Admin yang bisa membuka ruang kerja/aplikasi baru. Pemilik
harus eksplisit menambahkan:

- satu atau lebih **role** Superset yang sudah ada (mis. `Penyusun Data`, `Pengguna`, role kustom cabang), dan/atau
- satu atau lebih **username** tertentu,

sebelum pengguna lain bisa membuka tautannya. Ini **bukan** sistem izin baru: daftar boleh-lihat di atas hanya
mempersempit — tidak pernah melebihi — hak akses dashboard asli Superset. Setiap pembukaan selalu melalui
**dua pemeriksaan**:

1. Daftar boleh-lihat ruang kerja/aplikasi (role/username di atas, atau pemilik/Admin), **dan**
2. `security_manager.can_access_dashboard()` Superset (termasuk RLS, `DASHBOARD_RBAC`) untuk dashboard itu
   sendiri.

Pengguna yang lolos (1) tetapi tidak lolos (2) — mis. dashboard itu dibatasi role yang tidak dia punya — tetap
tidak melihat isi dashboard tersebut di dalam ruang kerja.

## 4. Masalah umum

| Gejala | Penyebab | Tindakan |
|---|---|---|
| "Anda tidak diberi akses ke ruang kerja ini" | pengguna tidak ada di daftar boleh-lihat (atau belum ditambahkan) | pemilik menambahkan role/username pengguna itu di pengaturan ruang kerja/aplikasi |
| Dashboard tidak muncul di dalam ruang kerja padahal daftar boleh-lihat sudah benar | pengguna tidak lolos hak akses Superset asli dashboard itu (RLS/role) | periksa hak akses dashboard itu sendiri, bukan ruang kerja |
| Dashboard tidak muncul di daftar "milik Anda" saat membuat ruang kerja/aplikasi | pengguna bukan pemilik dashboard itu (dan bukan Admin) | hanya pemilik/Admin bisa menyertakan dashboard ke ruang kerja atau mengatur Mode Aplikasi-nya |
| Parameter aplikasi tidak bisa dipilih untuk suatu kolom | kolom itu bukan filter native yang sudah ada di dashboard | tambahkan filter native untuk kolom itu dulu di dashboard, baru petakan sebagai parameter |

## 5. Untuk pengembang

| Berkas | Isi |
|---|---|
| `config/sps_ruang_kerja/akses.py` | daftar peran/pengguna boleh-lihat (`boleh_lihat`), dipakai Ruang Kerja & Mode Aplikasi |
| `config/sps_ruang_kerja/model.py` | validasi/pembersihan input |
| `config/sps_ruang_kerja/simpanan.py` | tabel `sps_ruang_kerja`, CRUD ruang kerja |
| `config/sps_ruang_kerja/aplikasi.py` | tabel `sps_parameter_aplikasi`, pemetaan parameter → filter native, render `native_filters` terkunci |
| `config/sps_ruang_kerja/tampilan.py` | Blueprint `/ruang-kerja/` (halaman + API JSON) |
| `config/sps_app/static/bingkai.js` | dua aksi baru di menu ⋯ dashboard (pemilik/Admin) |

Mode Aplikasi memakai mekanisme filter native yang sama dengan [filter dashboard](25-berkas-filter-global-ulasan.md)
(`sps_filter_global.native_filters`) — tidak ada mesin filter baru.
