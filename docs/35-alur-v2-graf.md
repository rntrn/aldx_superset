# 35 · Alur data v2 (graf) — Fase 3

Dokumen desain singkat untuk Fase 3 rencana ALDx Lumen (PK 3.1 - 3.4). Kode: `config/sps_studio/alur.py`.
Tampilan: **Kanvas graf** (PK 3.8, bagian bawah); alur lama di Studio tetap berjalan lewat `prep.py` seperti biasa.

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
| `sql` (PK A) | `sql_teks` (query bebas, hanya `SELECT`), `node_masuk` (id node sumber yang boleh dirujuk sebagai nama tabel) | N (persis `node_masuk`, tanpa label kiri/kanan) |
| `hasil` | `nama` | 1 (sisi keluar HANYA boleh ke satu node `ml_prediksi`) |
| `ml_prediksi` | `kolom_target`, `pendekatan_terpilih`, `ringkasan_ai` | 1, HARUS dari node `hasil` (tanpa sisi keluar) |

Aturan: asiklik, maksimal 20 node, semua sumber satu database, id node unik, nama hasil unik. Satu graf boleh punya
lebih dari satu hasil. Sisi kanan gabung/union boleh node apa saja (**cabang**); satu node boleh dipakai beberapa
pemakai. Karena sisi yang dipakai berulang disusun ulang, ada batas 60 node yang disusun per hasil (3 x batas node).
Langkah gabung/union/pivot/unpivot tidak boleh ditulis di dalam node bersihkan. Node `ml_prediksi` (PK B, lihat di
bawah) murni catatan "Coba Prediksi" di kanvas: tidak ikut disusun jadi SQL (dilewati begitu saja bila ditelusuri
kompilator), dan satu-satunya node yang boleh tersambung DARI `hasil`.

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

## Node sql (PK A)

Query SQL bebas (hanya `SELECT`) atas satu atau lebih node **sumber** yang sudah ada di graf (bukan node lain), dirujuk
di query itu memakai id node-nya sendiri sebagai nama tabel, mis.:

```sql
SELECT s1.kd_cabang, s2.nm_cabang FROM s1 JOIN s2 ON s1.kd_cabang = s2.kd_cabang
```

- Sisi masuk pertama di `node_masuk` dipakai sebagai jalur utama (dataset utama kompilator, sama seperti node lain);
  sisanya ditempel sebagai CTE tambahan — mengikuti pola **cabang** kanan gabung/union (PK 3.3). Node sql bisa diikuti
  node lain (mis. `bersihkan`) seperti node biasa, dan sisi masuknya hanya boleh berasal dari node `sumber` (bukan
  hasil node lain) supaya kompilator tidak perlu menelusuri cabang bertingkat untuk query bebas.
- **Validasi berlapis** (`prep.periksa_sql`, dipanggil statis di `alur.periksa()` DAN lagi saat kompilasi — pertahanan
  berlapis, bukan percaya satu jalur saja): tolak lebih dari satu pernyataan, komentar SQL, apa pun selain `SELECT`
  (DDL/DML apa pun lewat `DILARANG_SQL`: `INSERT`/`UPDATE`/`DELETE`/`DROP`/`ALTER`/`TRUNCATE`/`CREATE`/`MERGE`/`GRANT`/dst.),
  dan rujukan tabel (`exp.Table`) di luar `node_masuk` (skema/katalog lain juga ditolak). Kolom hasil wajib diberi nama
  eksplisit lewat SELECT list (`SELECT *` ditolak) supaya kolom keluaran selalu diketahui statis tanpa menjalankan query.
- Dijalankan sebagai dataset virtual lewat jalur Superset yang sudah kena RLS (`_dasar_rls`/`_dasar_mentah`, sama dengan
  node lain) — **bukan** koneksi database mentah: `WITH <alias_node_masuk1> AS (<query RLS sumber 1>), ... <query pengguna>`.
- **Hak akses**: kolom hasil dianggap TURUNAN (`asal = None`, sama seperti kolom hasil `hitung`/`ubah_tipe`) KECUALI node
  sql hanya memakai SATU sumber dan kolom itu dipilih apa adanya (kolom polos, boleh diberi alias, tanpa fungsi/cast) —
  baru dikenali sebagai passthrough (`prep._passthrough_sql`) dan ikut mewarisi hak akses seperti biasa. Node sql dengan
  dua sumber atau lebih SELALU dianggap turunan untuk sumber tambahannya: penyimpanan sebagai dataset ditolak bila kolom
  hak akses sumber tambahan itu hilang dari hasil, lewat mekanisme `Alur.gabung` yang sama dengan cabang gabung/union
  (lihat "Hak akses pada cabang" di atas) — konservatif dengan sengaja, bukan bug.
- Kanvas: tipe node "SQL" (`+ SQL`), daftar centang node Sumber dipakai (`node_masuk`, otomatis menjaga sisi graf tetap
  sinkron lewat `sambungkan`/`hapusSisi`) + textarea monospace + tombol **Jalankan** (mengetik hanya memperbarui validasi
  struktur; isi query baru benar-benar dipratinjau lewat API saat tombol ditekan atau node dipilih lagi, supaya query
  yang sedang diketik tidak dijalankan berulang-ulang).
- **"Buat chart dari sini"**: tombol di panel properti node Sumber (dataset sudah ada) dan tautan di notifikasi setelah
  **Simpan hasil** berhasil (termasuk hasil yang melalui node sql) melompat ke tab Kueri Visual dengan dataset itu
  terpasang (`Studio.lembar.gantiDataset`, pola yang sama dengan link "Buat grafik dari dataset ini" di Persiapan data
  klasik, `prep.js`). Kueri Visual tetap satu-satunya pembuat chart visual — tombol ini hanya melompat, tidak menduplikasi
  logikanya di Kanvas graf.
- **Format .ald**: tidak perlu kode baru — `sps_berkas/alur.py` hanya memetakan ulang `dataset_id` node `sumber` saat
  impor; `sql_teks`/`node_masuk` merujuk id node (stabil lintas server), bukan id dataset, jadi ikut terekspor/terimpor
  apa adanya secara generik (dibuktikan uji bolak-balik di `alur_uji._uji_berkas`).

## Status Fase 3

Semua paket (3.1 - 3.12) selesai. 3.5 profil kolom dan 3.6 saran AI (lihat bawah); 3.7 API simpan per hasil
(`alur.pratinjau/simpan/simpan_semua/muat`); 3.8 kanvas (lihat di bawah); 3.9 panel profil/saran di kanvas (lihat di
bawah); 3.10 format .ald/.aldx (lihat di bawah); 3.11 uji regresi graf besar + matriks hak akses diverifikasi ulang
(lihat "Uji graf besar" di bawah dan "Uji matriks hak akses" di atas); 3.12 audit teks UI & dokumen ini (tidak ada
teks Inggris/placeholder tersisa, dokumen dicocokkan ulang dengan kode). Tambahan pasca-Fase-3: node sql (PK A, lihat
di atas) selesai; PK D status node & Zona (selesai, lihat di bawah); PK B "Coba Prediksi" (selesai, lihat di bawah).

## Berkas .ald (PK 3.10)

`config/sps_berkas/alur.py`, `POST /studio/api/alur/ekspor` dan `POST /studio/api/alur/impor`: graf dibungkus
sebagai .ald memakai wadah biner yang sama dengan .ald/.aldx dashboard (`sps_berkas/sandi.py`). Berkas tidak
pernah membawa data, alamat server, atau koneksi. Keamanan impor: `dataset_id`/nama yang tercatat di berkas
(dibuat di mesin lain) HANYA informasi/saran; setiap node sumber harus dipetakan eksplisit ke dataset tujuan
(`peta_dataset`) yang diverifikasi ulang lewat `alat._dataset` (ada & boleh diakses pengimpor) sebelum graf
hasil pemetaan diperiksa ulang penuh (`alur.periksa`: batas node, asiklik, satu database, dst).

## Hak akses pada cabang

Cabang kanan disusun sebagai alur sendiri, lalu `Alur.asal` dan `Alur.gabung` dibawa ke alur induk: setiap dataset di
cabang tercatat dengan penanda `#id:kolom`, sehingga `klausa_akses` dan `aturan_salinan` (prep.py) tetap mewarisi aturan
SEMUA sumber (AND). Aturan dataset kanan dipenuhi lewat kolom kunci gabung, atau (union) kolom yang namanya sama di sisi
kiri; bila tidak ada pasangan, penyimpanan ditolak seperti alur lama. Sisi kanan left join: baris tanpa pasangan tetap boleh.

## Uji matriks hak akses (PK 3.4)

`alur_uji.jalankan_nyata()` (dipanggil `sps_uji.py`; sendiri: `python -m sps_studio.alur_uji` di folder `/app/pythonpath`)
berjalan di Superset sungguhan dengan database SQLite sementara, lalu membersihkan semuanya. Tiap bentuk graf disimpan
persis seperti `prep.simpan` (`klausa_akses` + `aturan_salinan` + `_salin_akses`) dan dataset tersimpan dibaca SEBAGAI tiap pengguna:

| Pengguna | Role | Profil |
|---|---|---|
| admin | Admin | semua data |
| c02 / c01 | Pengguna + role akses | cabang C02 / C01 |
| alpha_c02 | Penyusun Data + role akses | cabang C02 (Penyusun Data tetap dibatasi RLS) |
| tanpa_profil | Pengguna + role akses | tidak ada -> 0 baris |
| sebagian / tanpa_akses | hanya sebagian / tidak ada dataset sumber | ditolak saat menyusun (`IzinDitolak`), juga bila yang tak boleh ada di sisi kanan atau di dalam cabang |

Bentuk graf: sumber langsung, bersihkan, gabung inner (kanan sumber), gabung left ke dataset beraturan RLS biasa,
gabung left dengan kolom akses kanan bukan kunci, kanan cabang, kanan cabang bersarang, union, pivot, unpivot, hasil ganda (kedua hasil).
Untuk tiap sel diperiksa (1) jumlah baris = hitungan tangan, (2) baris dataset tersimpan selalu termasuk baris pratinjau
pengguna itu (pratinjau = tiap sumber dibaca lewat RLS pengguna), (3) role yang tidak memegang SEMUA sumber tidak diberi
`datasource_access` dataset hasil. Penyimpanan harus ditolak bila: pivot/unpivot/bersihkan membuang atau mengubah kolom akses,
union dengan dataset kanan yang kolom aksesnya tidak ikut hasil, atau cabang kanan yang membuang/mengubah kolom aksesnya.

Sifat yang sengaja konservatif (dataset tersimpan boleh LEBIH SEDIKIT daripada pratinjau, tidak pernah lebih banyak): left join
ke dataset beraturan RLS biasa lewat kunci gabung menyaring baris kiri (pratinjau mempertahankannya dengan kolom kanan kosong).

Gabung bersarang di cabang: dataset di dalam cabang yang berpasangan dengan kolom cabang (mis. `target.KD = cabang.kd_cabang`)
ikut berpasangan dengan kolom kiri yang berpasangan dengan cabang itu, sehingga aturan akses `target` terpenuhi lewat `kd_cabang` kiri.

## Kanvas graf (PK 3.8)

Studio > Persiapan data > **Kanvas graf** (`static/alurgraf.js`, hook `#modeAlur`/`#prepGraf` di `halaman.html`). Graf disimpan di
memori halaman sebagai `{versi: 2, node: [...], sisi: [...]}`; tiap node membawa `x`/`y` (posisi di kanvas, diabaikan
kompilator, ikut tersimpan di dataset hasil sehingga **Muat graf** memulihkan tata letak).

- Pratinjau dan simpan memakai API PK 3.7. Pratinjau mengirim *subgraf hulu* node terpilih (+ hasil sementara `hpratinjau`),
  jadi cabang lain yang belum lengkap tidak menghalangi. **Simpan hasil** mengirim hanya hulu hasil itu.
- Validasi klien (`validasi()` di alurgraf.js) mencerminkan `alur.periksa` supaya pesan muncul seketika; server tetap penentu
  dan galatnya ditampilkan di panel Validasi (node yang disebut di pesan disorot).
- Sambungan yang membuat siklus ditolak saat diseret; graf yang dimuat bersiklus tetap dilaporkan.
- Papan ketik: Delete (hapus node/sisi), Esc (batal), panah (geser), Enter (pilih); jalur tanpa mouse untuk menyambung ada di
  panel properti ("Masuk kiri/kanan").
- Mode gelap: halaman Studio dibalik warnanya oleh `bingkai.js`, jadi kanvas hanya memakai token CSS halaman.

## Profil kolom dan saran AI (PK 3.5 + 3.6)

`POST /studio/api/alur/profil` `{graf, node, kolom?}` (kode: `profil.py`) memberi profil tiap kolom keluaran SATU node: `tipe`
(angka/tanggal/teks/boolean/lain), `terisi`, `null` + `persen_null`, `unik`, `semua_unik`, `min`, `maks`, `teratas` (5 nilai + jumlah;
dilewati untuk kolom serba unik). Dihitung dari SELECT node yang sama dengan pratinjau, jadi RLS pengguna berlaku untuk tiap sumber.
Batas: 100.000 baris pertama (`terpotong`), 60 kolom (`tidak_lengkap`), 20 detik (nilai teratas yang tak sempat dihitung ->
`tidak_lengkap`). Satu kolom yang gagal dihitung (mis. min() pada boolean) hanya diberi `galat`, kolom lain tetap terisi.

`POST /studio/api/alur/saran` `{graf, node, kolom?, nilai?}` (kode: `saran_ai.py`) menghitung profil di server lalu meminta model
(lokal lebih dulu, pola `perintah_ai.py`) mengusulkan langkah `bersihkan`/`ubah_tipe`/`filter` (TIDAK KOSONG, KOSONG, == / != dari
nilai teratas). Model hanya menerima nama kolom + statistik; nilai sel (min/maks/teratas) hanya bila `nilai: true` DAN model lokal.
Tiap usulan diperiksa daftar putih + dicoba disusun lewat `prep.terapkan`; yang tak sah dibuang. Hasil `{saran: [{langkah, kolom, alasan}],
model, nilai_dikirim}`; tanpa usulan sah `saran: []` + `pesan`. Langkah tidak pernah dipasang otomatis: kanvas yang menampilkannya sebagai
usulan untuk diterima/ditolak pengguna.

## Panel profil & saran AI di kanvas (PK 3.9)

Panel Properti (`static/alurgraf.js`, fungsi `renderProfilSaran`) menampilkan, untuk NODE APA PUN yang terpilih (sumber, bersihkan,
gabung, union, pivot, unpivot, hasil):

- **Profil kolom**: tombol "Tampilkan profil kolom" memanggil `/studio/api/alur/profil` atas subgraf hulu node itu (sama seperti
  pratinjau). Tiap kolom jadi satu kartu (`.pkartu`, gaya sama dengan histogram `prep.js`): tipe, terisi/kosong (%)/unik (+ "semua
  unik"), min/maks, dan histogram sederhana dari 5 nilai teratas (dilewati untuk kolom serba unik). Galat satu kolom tidak
  menggagalkan kartu lain. Catatan `terpotong`/`tidak_lengkap` ditampilkan sebagai teks di atas kartu. "Perbarui" menghitung ulang.
- **Saran AI**: tombol "Minta saran AI" (+ kotak centang opsional "Sertakan contoh nilai", hanya berarti bila model lokal) memanggil
  `/studio/api/alur/saran`. Tiap usulan tampil sebagai kartu dengan kolom, ringkasan langkah, dan alasan; **Terima** atau **Tolak**
  per usulan — tidak pernah dipasang otomatis. Menerima pada node `bersihkan` menambah langkah ke `n.langkah`; pada node lain,
  membuat node `bersihkan` baru yang tersambung dari node terpilih (seperti tombol "+ Bersihkan") lalu memuat langkah itu. Node
  `hasil` tidak punya sisi keluar untuk disisipi, jadi tombol Terima dinonaktifkan di situ (profil tetap bisa dilihat).
- Kedua pemanggilan manual (tombol), bukan otomatis saat memilih node: mengikuti anggaran waktu/baris di `profil.py` (sampai 20
  detik, 100.000 baris) dan menghindari pemanggilan AI tanpa diminta.

## Status eksekusi & Zona di kanvas (PK D)

Dua tambahan murni visual di kanvas graf (`static/alurgraf.js`), tidak mengubah kompilator maupun skema inti:

- **Titik status per node**: setiap kartu node menampilkan titik kecil di sebelah jenisnya — **abu** (belum pernah
  dipratinjau sejak kanvas dibuka/dimuat), **hijau** (pratinjau terakhir node itu berhasil), **merah** (pratinjau terakhir
  gagal; arahkan kursor ke titik untuk melihat pesan galat server). Ini BUKAN riwayat eksekusi tersimpan di server — `alur.py`
  tidak menyimpan status per node sama sekali — melainkan status pratinjau terakhir di sisi klien (`G.statusNode`), yang
  sudah otomatis terjadi tiap kali sebuah node dipilih (lihat "Pratinjau baris di node terpilih" di atas). Status jadi usang
  (belum tentu masih benar) begitu node atau hulunya diubah lagi, sampai dipratinjau ulang.

- **Zona** (pengelompokan node): seret kotak (drag-select) dari area kanvas kosong untuk memilih beberapa node sekaligus
  (ditandai kotak-kotak putus biru); bilah "N node terpilih" muncul dengan tombol **Kelompokkan jadi Zona** (minta nama +
  warna lewat dialog) atau **Batal**. Zona tersimpan sebagai `graf["zona"]`: daftar `{id, nama, warna ('#rrggbb'),
  terlipat}`; tiap node anggota mendapat `zona_id` yang merujuk ke situ. `alur.periksa()` (`_periksa_zona`) memvalidasi
  referensi ini (id unik, nama/warna terisi, `zona_id` harus ada di daftar) tapi field ini **opsional**: graf lama tanpa
  `zona`/`zona_id` tetap sah, dan `config/sps_berkas/alur.py` (ekspor/impor `.ald`) membawanya apa adanya tanpa logika
  khusus (lihat uji regresi "berkas lama tanpa zona" di `alur_uji.py`). Zona digambar sebagai kotak berlabel **di belakang**
  node anggotanya (bisa dilipat lewat tombol ▾/▸ di labelnya — menyembunyikan sementara node & sisi anggotanya dari kanvas,
  bukan dari data) dan **dihapus** lewat tombol ✕ di labelnya (node anggota TETAP ada di kanvas, hanya keluar dari zona).
  Panel Properti sebuah node menampilkan zona-nya (bila ada) + tombol "Keluar dari zona". Zona murni kosmetik: tidak ikut
  dikompilasi/disusun ke SQL, dan node yang berpindah/keluar zona tidak memengaruhi hasil alur sama sekali.
  "Simpan hasil" hanya membawa zona yang anggotanya masih termasuk hulu hasil itu (zona kosong ditinggalkan).

## Node ML Prediksi — "Coba Prediksi" (PK B)

Dari panel Properti NODE HASIL mana pun, bagian "Coba Prediksi (ML)": pengguna memilih satu kolom target, lalu
`POST /studio/api/alur/ml_prediksi` `{graf, node, kolom_target}` (kode: `ml_prediksi.py`) melatih 2-3 pendekatan
(himpunan fitur berbeda) dari kolom lain hasil itu, dibaca lewat RLS pengguna (sama seperti profil/saran).

- **Model**: hanya `numpy` (pola sama dengan `prediksi.py`: scikit-learn/statsmodels BUKAN dependency Superset, jadi
  tidak dipasang — lihat `docker/wheels/paket.txt`). Target berupa angka → regresi linear (least squares); target
  kategori dengan 2-8 nilai berbeda → klasifikasi logistik (gradient descent; 3+ kelas = satu-lawan-semua). Fitur
  kandidat: kolom angka lain + kolom kategori dengan sedikit nilai berbeda (satu-hot); kolom galat/serba-unik/>50%
  kosong dibuang. Data dilatih dengan pembagian latih/uji 80/20 tetap (benih acak tetap, hasil tidak berubah-ubah).
- **Akurasi/R² tidak pernah dikirim ke klien**: hanya dipakai di server untuk memilih mutu kualitatif ("baik"/"sedang"/
  "lemah"), yang lalu menentukan nada ringkasan — bukan angka metrik mentah.
- **Ringkasan bahasa biasa**: templat jujur (selalu memuat kata keyakinan — "perkiraan"/"kemungkinan besar") dihitung
  lebih dulu; AI (pola `saran_ai.py`: model lokal dulu) hanya menerima NAMA fitur terurut + mutu kualitatif (TANPA data
  atau metrik mentah) untuk memperhalus kalimatnya — jawaban yang kosong/kepanjangan/tanpa kata keyakinan/menyebut
  metrik dibuang, templat dipakai lagi. Prediksi tidak pernah disajikan seolah pasti.
- **Hasil dipilih pengguna** disimpan sebagai node `ml_prediksi` baru di kanvas yang sama (tombol "Pakai pendekatan
  ini"), tersambung dari node hasil itu (satu-satunya sisi keluar yang boleh dipunyai `hasil`). Node ini murni catatan
  (`kolom_target`, `pendekatan_terpilih`, `ringkasan_ai`); panel propertinya menampilkan ringkasan apa adanya, tanpa
  pratinjau SQL (node ini tidak ikut disusun jadi query).

## Uji graf besar (PK 3.11)

`alur_uji._uji_besar()` (dipanggil `alur_uji.jalankan()`, lewat `sps_uji.py`) menyusun graf persis di batas `MAKS_NODE`
(20 node: 5 sumber, rangkaian bersihkan + 4 gabung yang masing-masing kanannya cabang kecil dari sumber berbeda, pivot,
unpivot, hasil) — menjaga kanvas/kompilator tetap benar pada ukuran maksimum yang bisa dibuat pengguna. Tiap cabang
kanan memakai kunci gabung yang unik supaya left join tidak menggandakan baris kiri, sehingga jumlah baris akhir tetap
bisa diperiksa dengan tangan. Graf yang sama kemudian diekspor dan diimpor lagi sebagai `.ald` (PK 3.10) dan harus
bolak-balik identik. Kedua tahap (susun + ekspor/impor) diberi batas waktu longgar (< 5 detik) supaya regresi kinerja
pada ukuran maksimum ketahuan. Matriks hak akses (PK 3.4, bagian di atas) dijalankan ulang terhadap Superset sungguhan
sebagai bagian dari PK 3.11 dan sudah mencakup semua kombinasi cabang/gabung/union/pivot/unpivot x role yang didesain.
