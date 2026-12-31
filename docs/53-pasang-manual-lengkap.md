# 53 · Pasang dan atur ALDx secara manual (Windows, Linux, tanpa installer)

Satu panduan untuk tiga jalur. Pilih sesuai keadaan:

| Jalur | Untuk | Cara |
|---|---|---|
| **A. Installer Windows** | laptop/latihan, pengguna awam | `ALDx-Setup.exe` atau `PASANG.cmd` ([18](18-installer.md), [CARA-PASANG](../CARA-PASANG.md)) |
| **B. Skrip Linux + Docker Engine** | **server produksi (disarankan)** | `bash scripts/pasang-linux.sh` (bagian 2) |
| **C. Langkah manual penuh** | bila skrip tidak boleh dipakai, atau ingin paham tiap langkah | bagian 3 |
| D. Tanpa Docker (Ubuntu, systemd) | kebijakan melarang Docker | [46](46-pasang-tanpa-docker.md) |

> Status uji jujur: jalur A dan langkah manual di Windows diuji berulang. `pasang-linux.sh` lolos pemeriksaan sintaks
> tetapi **belum dijalankan di server Linux sungguhan** (mesin ini Windows). Jalankan pertama kali di server uji, bukan produksi.

## 1. Prasyarat

- 64-bit, RAM 8 GB (disarankan 16), disk kosong 40 GB+, akses internet saat membangun image (atau paket offline, [18](18-installer.md)).
- **Linux**: Docker Engine + plugin compose (`docker compose version`), bukan Docker Desktop. Windows: Docker Desktop + WSL2 (hanya latihan).
- Port: 8088 (web, atau yang Anda pilih). Redis/metadata/engine hanya mendengarkan 127.0.0.1.
- Folder ALDx dari rilis (zip/tar) atau `git clone` dari repo resmi.

## 2. Jalur B: satu skrip Linux

```bash
cd /opt/aldx                      # folder ALDx
ADMIN_EMAIL=anda@kantor.go.id SPS_HTTPS=1 bash scripts/pasang-linux.sh
```

Skrip membuat `.env` (semua sandi acak), membangun image, menyalakan database, membuat tabel, akun admin, peran dasar,
menghitung jatah CPU/RAM, lalu menyalakan semua. Aman diulang. Sandi admin sementara ada di `.env` (`ADMIN_PASSWORD`);
ganti saat masuk pertama (ALDx memaksanya). Akhir skrip mencetak alamatnya.

## 3. Jalur C: langkah manual (Linux; di Windows ganti `cp` dengan `copy`)

```bash
cd /opt/aldx
cp .env.example .env && chmod 600 .env
# Isi nilai rahasia (ulangi perintah untuk tiap kunci; jangan memakai tanda =, / atau +):
openssl rand -base64 48 | tr -d '/+=\n'     # → SUPERSET_SECRET_KEY (jangan diubah setelah ada data)
openssl rand -base64 24 | tr -d '/+=\n'     # → REDIS_PASSWORD, METADB_PASSWORD, ENGINE_PASSWORD (masing-masing)
nano .env      # ubah juga ADMIN_USERNAME, ADMIN_EMAIL, ADMIN_PASSWORD (bukan GantiPasswordIni123)

docker compose build
docker compose up -d --wait metadb engine redis antrean
docker compose run --rm superset superset db upgrade
docker compose run --rm superset sh /app/pythonpath/sps_buat_admin.sh
docker compose run --rm superset superset init
docker compose run --rm --no-deps -T superset python -m sps_server.terapkan utama   # keluaran KUNCI=NILAI → tempel di akhir .env
docker compose up -d
docker compose ps                  # semua "healthy"
```

Buka `http(s)://<alamat-server>:8088`. Masuk sebagai admin, ganti sandi, lalu buka **Kelola › Kesiapan produksi**: halaman itu
menilai HTTPS, sandi, cadangan, aturan baris, dan layanan latar.

## 4. Pengaturan penting (`.env`, lalu `docker compose up -d`)

| Kebutuhan | Kunci | Catatan |
|---|---|---|
| HTTPS | `SPS_HTTPS=1`, `SPS_HTTPS_NAMA=nama.server` | sertifikat buatan sendiri dibuat otomatis; sertifikat kantor: letakkan di `server/tls/` ([README](../server/tls/README.md)); percayakan ke klien dengan `scripts\percayai-sertifikat.ps1` |
| Port web | `SUPERSET_PORT` | bawaan 8088 |
| Email (langganan, laporan) | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_MAIL_FROM` | |
| Login kantor | `LDAP_*` (lihat [14](14-akun-dan-akses.md)), atau OpenID | uji dengan `scripts\test-ldap.ps1` |
| Peta (tanpa internet) | `SPS_PETA_UBIN` | alamat server ubin peta lokal |
| Akses dari mesin lain ke Redis/DB | `CLUSTER_BIND=0.0.0.0` | hanya untuk node tambahan ([11](11-pusat-kendali-server.md)); lindungi dengan firewall |
| Jatah memori | blok `# >>> SERVER` | dihitung otomatis; jangan edit manual |

Firewall Linux: izinkan hanya port web (mis. `ufw allow 8088/tcp`); jangan membuka 5433, 6379, 6380, 8124.

## 5. Keamanan kontainer (yang sudah diterapkan)

Semua layanan berjalan **tanpa root**: Superset (web, worker, beat) sebagai `superset`; Redis dan antrean sebagai 999; PostgreSQL 70;
ClickHouse 101; nginx 101 (sistem berkas hanya-baca, berkas sementara di tmpfs). Semua `cap_drop: ALL` dan `no-new-privileges`.
**Satu pengecualian disengaja:** pelari Lab ML (`sps_ml`) memakai root dalam kontainer tanpa jaringan dan sistem berkas hanya-baca; ia menurunkan hak
tiap skrip pengguna menjadi `nobody` lalu menghapus jejaknya. Aman dari luar, tetapi tetap diperhitungkan oleh pemeriksa keamanan.

## 6. Cadangan, pembaruan, pemulihan

| Tugas | Windows | Linux (manual) |
|---|---|---|
| Cadangan sekarang | `scripts\cadangkan.ps1` | `docker compose exec -T metadb sh -c 'pg_dump -U $POSTGRES_USER -Fc $POSTGRES_DB' > backup/metadb-$(date +%F).dump` lalu salin `backup/` dan `.env` ke luar server |
| Cadangan harian | `scripts\jadwal-cadangan.ps1` (Administrator) | `crontab -e`: `30 1 * * * cd /opt/aldx && <perintah di atas>` |
| Pembaruan | `scripts\sinkron-laptop.ps1` | ganti folder dengan rilis baru (pertahankan `.env`, `server/`), `docker compose build && docker compose run --rm superset superset db upgrade && docker compose up -d` |
| Pindah server | `scripts\siapkan-pindah.ps1` ([16](16-upgrade-downgrade.md)) | salin folder + volume cadangan, pulihkan dump, `docker compose up -d` |
| Hapus | `scripts\hapus-aldx.ps1` | `docker compose down` (tambah `-v` hanya bila data memang dibuang) |

Simpan **kunci cadangan** dan `.env` di tempat terpisah dari server. Tanpa keduanya cadangan terenkripsi tidak bisa dipulihkan.

## 7. Bila macet

| Gejala | Periksa |
|---|---|
| `docker compose build` gagal | koneksi internet/proxy; ulangi; paket offline di [18](18-installer.md) |
| Kontainer "unhealthy" | `docker compose logs --tail 50 <layanan>`; memori kurang (`free -h`) |
| gateway restart terus | `docker compose logs gateway`; periksa `server/gateway.conf` dan izin baca `server/tls/*` (harus terbaca pengguna 101) |
| Tidak bisa masuk | `docker compose run --rm superset sh /app/pythonpath/sps_buat_admin.sh` (akun yang ada tidak diubah); atur ulang sandi: [CARA-ATUR-PASSWORD](../scripts/CARA-ATUR-PASSWORD.md) |
| Permission denied di folder `backup/` (Linux) | `sudo chown -R 70:70 backup` untuk metadb; `sudo chown -R 101:101 backup/engine` untuk ClickHouse |
