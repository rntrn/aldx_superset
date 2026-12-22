# 39 · Panduan Pengembang

Untuk programmer yang melanjutkan ALDx. Arsitektur lengkap: [01-arsitektur.md](01-arsitektur.md).

## 1. Susunan singkat

ALDx = Apache Superset + modul `sps_*` di folder `config\`, dijalankan dengan Docker Compose.

| Container | Isi |
|---|---|
| `gateway` | nginx, pintu masuk |
| `superset` | aplikasi web (Superset + modul ALDx) |
| `superset-worker`, `superset-beat` | tugas latar (Celery) dan jadwal |
| `metadb` | PostgreSQL: pengguna, dashboard, pengaturan |
| `engine` | ClickHouse (ALDx Engine) |
| `redis` | cache dan antrean |

## 2. Di mana mengubah apa

| Ingin mengubah | Berkas |
|---|---|
| menu samping | `config\sps_app\static\app.js` (`const NAV`) |
| bantuan `?` per halaman | `config\sps_app\static\bantuan\{id,en,ja}.json` |
| terjemahan | `config\sps_app\terjemahan.py`, lalu `python config\sps_app\terjemahan.py` |
| Studio Visual, persiapan data | `config\sps_studio\` (kanvas graf: `alur.py`, `static\alurgraf.js`) |
| asisten ald | `config\sps_ai\` |
| Pusat Kendali | `config\sps_server\` |
| halaman Panduan | `docs\*.md`; daftar samping di `config\sps_panduan\tampilan.py` |
| PDF | `docs\pdf\buat_pdf.py` |

### Bagian-bagian ald

| Berkas | Tugas |
|---|---|
| `agen.py` | alur satu pertanyaan: jalur berpola dulu, lalu model AI beserta alatnya |
| `layar.py` | membaca layar yang aktif dan mengenali maksud kalimat (`niat`) |
| `usaha.py` | angka usaha, saran jualan, pengguna aktif |
| `alat.py` | alat yang boleh dipanggil model; semuanya memeriksa hak akses pengguna |
| `orkestrator.py`, `peran.py` | memilih peran ahli |
| `llm.py` | memanggil model lokal atau cloud |
| `pengaturan.py`, `kunci_api.py`, `tab.js` | model, key, sakelar *Jawaban berpola* |

Menambah pola baru: tambah regex di `layar.niat`, tangani di `layar.cepat`, lalu tambahkan contoh kalimatnya ke uji
*ald jalur cepat* di `config\sps_uji.py`.

Aturan yang tidak boleh dilanggar: setiap alat ald berjalan dengan hak akses pengguna yang bertanya, dan isi data
diperlakukan sebagai data, bukan perintah.

## 3. Siklus kerja

1. Buat cabang dari `main`.
2. Ubah kode. `config\` terpasang langsung ke container; terapkan dengan:

```powershell
docker compose restart superset
```

3. Uji modul dan API (semua harus LULUS):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\uji.ps1
```

4. Uji tampilan (membutuhkan Playwright; membuat data uji, jadi pakai server uji):

```powershell
python tests\e2e\uji_tampilan.py
```

   Perlu variabel `ALDX_URL`, `ALDX_USER`, `ALDX_PASSWORD`.
5. Naikkan `VERSI` di `config\sps_versi_aplikasi.py` dan tulis bagiannya di [31-catatan-versi.md](31-catatan-versi.md).
6. Buka Pull Request ke `main`. CI (`uji.yml`) memasang ALDx dari nol lalu menjalankan semua uji.
   PR yang hanya mengubah `.md` atau PDF tidak diuji CI.
7. Setelah tergabung, `rilis.yml` membangun installer dan menerbitkan rilis `v<VERSI>`.

## 4. Jebakan yang pernah terjadi

| Jebakan | Cara menghindari |
|---|---|
| aplikasi membaca kode dari folder kerja; pindah ke cabang lama = aplikasi ikut lama | jalankan aplikasi dari cabang terbaru; kembali ke `main` terbaru setelah selesai |
| PR dibuat di atas cabang yang belum tergabung lalu bentrok | rebase ke `main` setelah PR pertama tergabung |
| perilaku tampilan diubah, uji tampilan lama gagal di CI | jalankan uji tampilan yang menyentuh halaman itu sebelum membuka PR |
| waktu di container memakai UTC | pakai zona `SPS_ZONA_WAKTU` (bawaan `Asia/Jakarta`) |
| rahasia ikut ter-commit | `.env` dan cadangan tidak pernah di-commit |

## 5. Pekerjaan yang masih terbuka

Lihat [38-analisis-menu.md](38-analisis-menu.md): menyatukan menu yang mirip, label pada ikon bilah atas, layar pilihan
saat membuat dashboard, dan daftar pilihan nilai pada node Pivot (sekarang diketik).
