# 46 · Pasang manual tanpa Docker (Ubuntu Server)

> **Ini jalur produksi yang dianjurkan** untuk server kantor/instansi: tidak butuh Docker Desktop (berlisensi berbayar untuk
> instansi pemerintah dan perusahaan besar). Docker Desktop di Windows tetap sah untuk latihan dan laptop. Lihat [02-instalasi.md](02-instalasi.md).

> **Status: diuji 24 Desember 2026** di Ubuntu 22.04 kosong (wadah dengan systemd): pemasangan, 139/139 uji aplikasi,
> HTTPS dengan sertifikat buatan sendiri, cadangan lalu pulihkan, pembaruan, dan penghapusan. **Belum diuji** di server
> fisik atau mesin virtual, dan aturan `ufw` belum diuji. Bila bisa memakai Docker, pakailah [cara biasa](02-instalasi.md):
> jauh lebih sedikit langkah.

**Windows tanpa Docker tidak didukung** (Apache Superset dan Gunicorn tidak berjalan di Windows). Di komputer Windows,
pasang Ubuntu 22.04 sebagai mesin virtual (Hyper-V, VirtualBox) atau WSL2, lalu ikuti panduan ini di dalamnya.

## 1. Yang akan terpasang

| Komponen | Versi | Port | Tugas | Layanan systemd |
|---|---|---|---|---|
| nginx | bawaan Ubuntu | 80 / 443 | pintu masuk | `nginx` |
| ALDx web (Gunicorn) | Superset 6.1.0, Python 3.10 | 8088 (lokal) | halaman & API | `aldx-web` |
| ALDx worker (Celery) | sama | - | tugas latar | `aldx-worker` |
| ALDx beat (Celery) | sama | - | penjadwal | `aldx-beat` |
| PostgreSQL | 17 | 5432 (lokal) | metadata | `postgresql` |
| Redis | bawaan Ubuntu | 6379 (lokal) | cache & antrean | `redis-server` |
| ClickHouse | 25.8 | 8123 (lokal) | ALDx Engine: upload & ekstrak | `clickhouse-server` |
| Lab ML (opsional) | - | - | skrip Python pengguna | `aldx-ml` |

| Folder | Isi |
|---|---|
| `/opt/aldx/app` | kode dari GitHub |
| `/opt/aldx/venv` | Python & semua paket |
| `/etc/aldx/aldx.env` | pengaturan dan **rahasia** |
| `/var/lib/aldx` | berkas yang ditulis aplikasi |
| `/app/...` | tautan ke folder di atas (kode ALDx memakai alamat ini) |

**Kebutuhan:** Ubuntu Server 22.04 LTS (64-bit), 4 CPU, RAM 8 GB, disk 40 GB, akses `sudo`, dan internet selama
pemasangan (tanpa internet: lihat bagian 16). Ukuran lebih besar: [15 · Sizing](15-sizing.md).

## 2. Siapkan sistem

```bash
sudo apt update && sudo apt upgrade -y
sudo DEBIAN_FRONTEND=noninteractive apt install -y git curl ca-certificates gnupg lsb-release openssl \
  python3.10 python3.10-venv python3.10-dev build-essential pkg-config \
  libpq-dev libssl-dev libffi-dev libsasl2-dev libldap2-dev default-libmysqlclient-dev tzdata
sudo timedatectl set-timezone Asia/Jakarta
python3.10 -V          # harus 3.10.x
```

## 3. PostgreSQL 17 (metadata)

```bash
sudo install -d /usr/share/postgresql-common/pgdg
sudo curl -fsSL https://www.postgresql.org/media/keys/ACCC4CF8.asc -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc
echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt $(lsb_release -cs)-pgdg main" \
  | sudo tee /etc/apt/sources.list.d/pgdg.list
sudo apt update && sudo apt install -y postgresql-17
sudo systemctl enable --now postgresql
```

Buat tiga sandi acak sekarang, **catat di tempat aman**, dipakai di bagian 3, 4, 5, dan 8:

```bash
openssl rand -hex 24    # sandi METADB
openssl rand -hex 24    # sandi REDIS
openssl rand -hex 24    # sandi ENGINE
```

Buat pengguna dan database (ganti `SANDI_METADB`):

```bash
sudo -u postgres psql -c "CREATE ROLE superset LOGIN PASSWORD 'SANDI_METADB';"
sudo -u postgres createdb -O superset -E UTF8 --locale=C.UTF-8 -T template0 sps_superset
PGPASSWORD='SANDI_METADB' psql -h 127.0.0.1 -U superset -d sps_superset -c "select 1;"    # harus tampil 1
```

PostgreSQL bawaan hanya mendengarkan komputer ini. Biarkan begitu.

## 4. Redis

```bash
sudo apt install -y redis-server
sudo tee -a /etc/redis/redis.conf >/dev/null <<'EOF'
requirepass SANDI_REDIS
maxmemory 512mb
maxmemory-policy allkeys-lru
save ""
appendonly no
EOF
sudo nano /etc/redis/redis.conf      # ganti SANDI_REDIS di baris paling bawah
sudo systemctl enable redis-server && sudo systemctl restart redis-server
redis-cli -a 'SANDI_REDIS' --no-auth-warning ping      # PONG
```

## 5. ClickHouse 25.8 (ALDx Engine)

```bash
curl -fsSL https://packages.clickhouse.com/rpm/lts/repodata/repomd.xml.key \
  | sudo gpg --dearmor -o /usr/share/keyrings/clickhouse-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/clickhouse-keyring.gpg arch=amd64] https://packages.clickhouse.com/deb stable main" \
  | sudo tee /etc/apt/sources.list.d/clickhouse.list
sudo apt update
apt-cache madison clickhouse-server | grep ' 25\.8\.' | head -3      # pilih versi 25.8 terbaru
V=$(apt-cache madison clickhouse-server | awk '$3 ~ /^25\.8\./ {print $3; exit}')
sudo apt install -y clickhouse-common-static=$V clickhouse-server=$V clickhouse-client=$V
sudo apt-mark hold clickhouse-common-static clickhouse-server clickhouse-client
```

Saat ditanya sandi pengguna `default`, isi sandi acak lain dan catat.

Bagian 7 mengambil kode ALDx; **setelah bagian 7**, kembali ke sini:

```bash
sudo install -m 644 /opt/aldx/app/server/engine/sps.xml /etc/clickhouse-server/config.d/sps.xml
sudo install -d -o clickhouse -g clickhouse /backups
HASH=$(echo -n 'SANDI_ENGINE' | sha256sum | awk '{print $1}')
sudo tee /etc/clickhouse-server/users.d/aldx.xml >/dev/null <<EOF
<clickhouse>
  <users>
    <sps>
      <password_sha256_hex>$HASH</password_sha256_hex>
      <networks><ip>127.0.0.1</ip><ip>::1</ip></networks>
      <profile>default</profile>
      <quota>default</quota>
      <access_management>1</access_management>
    </sps>
  </users>
</clickhouse>
EOF
sudo systemctl enable clickhouse-server && sudo systemctl restart clickhouse-server
sleep 10
clickhouse-client --user sps --password 'SANDI_ENGINE' -q "CREATE DATABASE IF NOT EXISTS sps_engine"
curl -s http://127.0.0.1:8123/ping      # Ok.
```

## 6. Akun sistem dan folder

```bash
sudo useradd --system --create-home --home-dir /var/lib/aldx/home --shell /usr/sbin/nologin aldx
sudo mkdir -p /opt/aldx /etc/aldx /var/lib/aldx/{ml-kerja,server/status,server/tls,certs}
sudo chown -R aldx:aldx /var/lib/aldx
sudo chown aldx:aldx /opt/aldx
```

## 7. Kode dan paket Python

```bash
sudo -u aldx git clone https://github.com/rntrn/aldx_superset.git /opt/aldx/app
sudo -u aldx python3.10 -m venv /opt/aldx/venv
sudo -u aldx /opt/aldx/venv/bin/pip install --upgrade pip wheel
sudo -u aldx /opt/aldx/venv/bin/pip install -r /opt/aldx/app/docs/pasang-manual/kunci-versi.txt
sudo -u aldx /opt/aldx/venv/bin/pip check
```

[`kunci-versi.txt`](pasang-manual/kunci-versi.txt) berisi versi **persis** yang berjalan di image ALDx. Pemasangan paket
perlu 5–15 menit. Bila satu paket driver sumber data gagal dibangun dan sumber itu tidak Anda pakai, hapus barisnya
lalu ulangi.

Tautan folder yang dicari kode:

```bash
STATIS=$(/opt/aldx/venv/bin/python -c "import os,superset;print(os.path.dirname(superset.__file__))")/static/assets/images
sudo mkdir -p /app/superset/static/assets/images /app/docs-akar
sudo ln -sfn /opt/aldx/app/config          /app/pythonpath
sudo ln -sfn /opt/aldx/app/docs            /app/docs
sudo ln -sfn /opt/aldx/app/CARA-PASANG.md  /app/docs-akar/CARA-PASANG.md
sudo ln -sfn /var/lib/aldx/server          /app/server
sudo ln -sfn /var/lib/aldx/ml-kerja        /app/ml-kerja
sudo ln -sfn /var/lib/aldx/certs           /app/certs
sudo ln -sfn /opt/aldx/app/branding        $STATIS/sps
sudo ln -sfn /opt/aldx/app/branding        /app/superset/static/assets/images/sps
```

Sekarang kerjakan lanjutan bagian 5.

## 8. Berkas pengaturan `/etc/aldx/aldx.env`

```bash
openssl rand -base64 42      # nilai SUPERSET_SECRET_KEY
sudo nano /etc/aldx/aldx.env
```

Isi (ganti semua yang berhuruf besar; nilai berspasi **harus** diapit tanda kutip):

```ini
SUPERSET_SECRET_KEY='HASIL_OPENSSL_DI_ATAS'

METADB_HOST=127.0.0.1
METADB_PORT=5432
METADB_DATABASE=sps_superset
METADB_USER=superset
METADB_PASSWORD=SANDI_METADB

REDIS_HOST=127.0.0.1
REDIS_PORT=6379
REDIS_PASSWORD=SANDI_REDIS

ENGINE_HOST=127.0.0.1
ENGINE_PORT=8123
ENGINE_DATABASE=sps_engine
ENGINE_USER=sps
ENGINE_PASSWORD=SANDI_ENGINE

ADMIN_USERNAME=admin
ADMIN_PASSWORD='SANDI_ADMIN_PERTAMA'
ADMIN_EMAIL=admin@kantor.local
ADMIN_FIRSTNAME=Admin
ADMIN_LASTNAME=ALDx
AUTH_LOCAL_USERS=admin

SPS_NAMA_APLIKASI=ALDx
SPS_NAMA_PERUSAHAAN='Nama Perusahaan'
SPS_PRESET=netral
SPS_HTTPS=
SPS_DOCS_DIR=/app/docs

NODE_NAMA=aldx-1
NODE_PERAN=utama
NODE_ALAMAT=127.0.0.1:8088

SUPERSET_CONFIG_PATH=/app/pythonpath/superset_config.py
SUPERSET_HOME=/var/lib/aldx/home
PYTHONPATH=/app/pythonpath
FLASK_APP='superset.app:create_app()'
SUPERSET_ENV=production
LANG=C.UTF-8
PATH=/opt/aldx/venv/bin:/usr/local/bin:/usr/bin:/bin
```

Variabel lain (LDAP, SSO, SMTP, kunci AI, peta): salin dari `/opt/aldx/app/.env.example`.

```bash
sudo chown root:aldx /etc/aldx/aldx.env && sudo chmod 640 /etc/aldx/aldx.env
```

**Simpan salinan `SUPERSET_SECRET_KEY` di luar server.** Bila hilang, sandi koneksi data tersimpan tidak terbaca lagi.

## 9. Menyiapkan database aplikasi (sekali)

Perintah bantu agar setiap perintah memakai pengaturan di atas:

```bash
sudo tee /usr/local/bin/aldx-jalankan >/dev/null <<'EOF'
#!/bin/sh
# Menjalankan perintah sebagai akun aldx dengan /etc/aldx/aldx.env
exec sudo -u aldx sh -c 'set -a; . /etc/aldx/aldx.env; set +a; cd /var/lib/aldx/home; exec "$@"' sh "$@"
EOF
sudo chmod 755 /usr/local/bin/aldx-jalankan

aldx-jalankan superset db upgrade
aldx-jalankan sh /app/pythonpath/sps_buat_admin.sh
aldx-jalankan superset init
aldx-jalankan python /app/pythonpath/sps_build_dashboards.py
```

Urutannya penting. Perintah terakhir membuat menu, peran ALDx, koneksi ALDx Engine, dan identitas; semua barisnya
harus berawalan `OK` atau `--`. Aman diulang.

Sesudah admin berhasil login, kosongkan `ADMIN_PASSWORD` di `aldx.env`.

## 10. Layanan systemd

```bash
for L in web worker beat; do
sudo tee /etc/systemd/system/aldx-$L.service >/dev/null <<EOF
[Unit]
Description=ALDx $L
After=network-online.target postgresql.service redis-server.service clickhouse-server.service
Wants=network-online.target

[Service]
User=aldx
Group=aldx
EnvironmentFile=/etc/aldx/aldx.env
Environment=NODE_LAYANAN=$L
WorkingDirectory=/var/lib/aldx/home
ExecStart=/opt/aldx/venv/bin/python -m sps_server.jalankan $L
Restart=always
RestartSec=10
PrivateTmp=true
NoNewPrivileges=true
LimitNOFILE=65536

[Install]
WantedBy=multi-user.target
EOF
done
sudo systemctl daemon-reload
sudo systemctl enable --now aldx-web aldx-worker aldx-beat
sleep 60
systemctl --no-pager status aldx-web aldx-worker aldx-beat | grep -E "●|Active"
curl -s http://127.0.0.1:8088/health      # OK
```

## 11. nginx (pintu masuk)

```bash
sudo apt install -y nginx
sudo tee /etc/nginx/sites-available/aldx >/dev/null <<'EOF'
server {
    listen 80 default_server;
    server_name _;
    client_max_body_size 115m;          # samakan dengan batas unggah di Pusat Kendali
    large_client_header_buffers 8 64k;
    proxy_buffer_size 64k;
    proxy_buffers 16 64k;
    proxy_busy_buffers_size 128k;
    proxy_read_timeout 335s;
    proxy_send_timeout 335s;

    location / {
        proxy_pass http://127.0.0.1:8088;
        proxy_http_version 1.1;
        proxy_set_header Host $http_host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
EOF
sudo ln -sfn /etc/nginx/sites-available/aldx /etc/nginx/sites-enabled/aldx
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl enable nginx && sudo systemctl restart nginx
```

Tutup semua port selain web dan SSH (Gunicorn mendengarkan di semua antarmuka, jadi **langkah ini wajib**):

```bash
sudo ufw allow OpenSSH && sudo ufw allow 80/tcp && sudo ufw allow 443/tcp && sudo ufw --force enable
```

### HTTPS (wajib bila diakses lewat jaringan, dan wajib untuk ALDs)

Minta sertifikat ke TI kantor (berkas `.crt` + `.key`), lalu:

```bash
sudo install -m 644 aldx.crt /etc/ssl/certs/aldx.crt
sudo install -m 600 aldx.key /etc/ssl/private/aldx.key
sudo sed -i 's/    listen 80 default_server;/    listen 443 ssl default_server;\n    ssl_certificate \/etc\/ssl\/certs\/aldx.crt;\n    ssl_certificate_key \/etc\/ssl\/private\/aldx.key;/' /etc/nginx/sites-available/aldx
printf 'server { listen 80; return 301 https://$host$request_uri; }\n' | sudo tee -a /etc/nginx/sites-available/aldx
sudo sed -i 's/^SPS_HTTPS=.*/SPS_HTTPS=1/' /etc/aldx/aldx.env
sudo nginx -t && sudo systemctl reload nginx && sudo systemctl restart aldx-web
```

## 12. Lab ML (opsional, baca dulu)

Lab ML menjalankan skrip buatan pengguna. Di Docker, skrip itu dikurung dalam wadah tanpa jaringan; tanpa Docker
kurungannya **lebih lemah**. Pelarinya juga **menghentikan semua proses milik akun `nobody`** sesudah tiap tugas.
Pasang hanya di server yang dikhususkan untuk ALDx. Bila ragu, lewati: fitur lain tetap jalan.

```bash
sudo ln -sfn /var/lib/aldx/ml-kerja /kerja
sudo tee /etc/systemd/system/aldx-ml.service >/dev/null <<EOF
[Unit]
Description=ALDx Lab ML (pelari skrip terisolasi)

[Service]
Environment=UID_APLIKASI=$(id -u aldx)
ExecStart=/opt/aldx/venv/bin/python -u /opt/aldx/app/server/ml/pelari.py
Restart=always
PrivateNetwork=true
PrivateTmp=true
TemporaryFileSystem=/dev/shm
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/lib/aldx/ml-kerja
InaccessiblePaths=/etc/aldx /var/lib/aldx/home /var/lib/aldx/server /var/lib/aldx/certs
NoNewPrivileges=true
MemoryMax=1G
CPUQuota=100%
TasksMax=128

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload && sudo systemctl enable --now aldx-ml
```

## 13. Daftar periksa

| # | Periksa | Harus |
|---|---|---|
| 1 | `systemctl is-active postgresql redis-server clickhouse-server aldx-web aldx-worker aldx-beat nginx` | semua `active` |
| 2 | Buka `http://alamat-server/` | halaman login ALDx dengan logo |
| 3 | Login admin | masuk ke Beranda |
| 4 | Pusat Kendali Server | node `aldx-1` dengan web, worker, beat |
| 5 | Berkas .ald / .aldx, atau unggah CSV | tabel masuk ke ALDx Engine |
| 6 | Buat chart di Studio, simpan ke dashboard | tampil |
| 7 | Kelola › Pengguna: buat akun peran **Pengguna** | bisa login; tombol unduh tidak ada |
| 8 | Panduan (`/panduan/`) | dokumen dan gambar tampil |
| 9 | `sudo journalctl -u aldx-web -n 50` | tidak ada `Traceback` |

Data latihan (**server percobaan saja**). Database contoh untuk latihan "Hubungkan data" butuh izin membuat database:

```bash
sudo -u postgres psql -c "ALTER ROLE superset CREATEDB CREATEROLE;"
aldx-jalankan python /app/pythonpath/sps_latihan.py
sudo -u postgres psql -c "ALTER ROLE superset NOCREATEDB NOCREATEROLE;"
```

## 14. Cadangan dan pemulihan

```bash
T=$(date +%F); sudo mkdir -p /var/backups/aldx
sudo -u postgres pg_dump -Fc sps_superset | sudo tee /var/backups/aldx/metadb-$T.dump >/dev/null
clickhouse-client --user sps --password 'SANDI_ENGINE' -q "BACKUP DATABASE sps_engine TO File('/backups/engine-$T.zip')"
sudo cp /etc/aldx/aldx.env /var/backups/aldx/aldx.env-$T && sudo chmod 600 /var/backups/aldx/aldx.env-$T
```

Pindahkan hasilnya (`/var/backups/aldx` dan `/backups`) ke komputer lain. Memulihkan:

```bash
sudo systemctl stop aldx-web aldx-worker aldx-beat
sudo -u postgres pg_restore --clean --if-exists -d sps_superset < /var/backups/aldx/metadb-TANGGAL.dump
clickhouse-client --user sps --password 'SANDI_ENGINE' -q "DROP DATABASE IF EXISTS sps_engine"
clickhouse-client --user sps --password 'SANDI_ENGINE' -q "RESTORE DATABASE sps_engine FROM File('/backups/engine-TANGGAL.zip')"
sudo systemctl start aldx-web aldx-worker aldx-beat
```

## 15. Memperbarui

```bash
# 1. Cadangkan dulu (bagian 14).
sudo systemctl stop aldx-web aldx-worker aldx-beat
sudo -u aldx git -C /opt/aldx/app pull
sudo -u aldx /opt/aldx/venv/bin/pip install -r /opt/aldx/app/docs/pasang-manual/kunci-versi.txt
aldx-jalankan superset db upgrade
aldx-jalankan superset init
aldx-jalankan python /app/pythonpath/sps_build_dashboards.py
sudo systemctl start aldx-web aldx-worker aldx-beat
```

## 16. Server tanpa internet

Di komputer Ubuntu 22.04 lain yang punya internet: unduh paket `.deb` (`apt-get install --download-only`), paket
Python (`pip download -r kunci-versi.txt -d paket/`), dan `git bundle` kode. Pindahkan lewat media kantor, lalu pakai
`dpkg -i` dan `pip install --no-index --find-links paket/ -r kunci-versi.txt`.

## 17. Bila bermasalah

| Gejala | Periksa |
|---|---|
| 502 Bad Gateway | `sudo journalctl -u aldx-web -n 80`; layanan web belum siap atau gagal |
| `Variabel '…' wajib diisi` | baris itu hilang di `aldx.env` |
| `password authentication failed` | sandi `aldx.env` beda dengan yang dibuat di bagian 3–5 |
| Unggah gagal, "Engine" | `curl http://127.0.0.1:8123/ping`; database `sps_engine` belum dibuat |
| `ModuleNotFoundError: sps_server` | tautan `/app/pythonpath` atau `PYTHONPATH` salah |
| Logo atau panduan kosong | tautan di bagian 7 |
| Laporan terjadwal tidak jalan | `aldx-worker` dan `aldx-beat`; SMTP di `aldx.env` |
| Berkas besar ditolak (413) | `client_max_body_size` di nginx |

## 18. Beda dengan pemasangan Docker

- Skrip `scripts\*.ps1` (cadangan, pasang, pembaruan) **tidak berlaku**; pakai perintah di panduan ini.
- Pusat Kendali: pengaturan tersimpan, tetapi penerapan yang butuh mulai ulang dilakukan dengan
  `sudo systemctl restart aldx-web aldx-worker aldx-beat`. Berkas gateway yang ditulisnya tidak dipakai nginx:
  ubah `/etc/nginx/sites-available/aldx` sendiri.
- Node tambahan (scale-out) tidak dibahas di sini.
- Isolasi Lab ML lebih lemah (bagian 12).

## 19. Menghapus

Perintah ini menghapus ALDx. PostgreSQL, Redis, ClickHouse, dan nginx tetap terpasang (hapus dengan `apt purge` bila
server tidak memakainya untuk hal lain).

```bash
sudo systemctl disable --now aldx-web aldx-worker aldx-beat aldx-ml 2>/dev/null
sudo rm -f /etc/systemd/system/aldx-*.service /etc/nginx/sites-enabled/aldx /usr/local/bin/aldx-jalankan /kerja
sudo rm -rf /opt/aldx /app
# Data (tidak bisa dikembalikan; pastikan cadangan ada):
sudo -u postgres dropdb sps_superset
clickhouse-client --user sps --password 'SANDI_ENGINE' -q "DROP DATABASE sps_engine"
sudo rm -rf /var/lib/aldx /etc/aldx
```
