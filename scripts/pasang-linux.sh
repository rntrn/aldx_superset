#!/usr/bin/env bash
# ALDx · pemasang satu-jalan untuk Linux (Ubuntu/Debian/RHEL) dengan Docker Engine + plugin compose.
# Pakai: sudo-bebas bila pengguna sudah di grup "docker".   bash scripts/pasang-linux.sh
# Pilihan lewat variabel: ADMIN_EMAIL=..  ADMIN_PASSWORD=..  SUPERSET_PORT=8088  SPS_HTTPS=1  bash scripts/pasang-linux.sh
# Aman dijalankan ulang: nilai .env yang sudah ada tidak diubah. Panduan lengkap: docs/53-pasang-manual-lengkap.md
set -euo pipefail
cd "$(dirname "$0")/.."

say() { printf '\n==> %s\n' "$*"; }
gagal() { printf 'GAGAL: %s\n' "$*" >&2; exit 1; }
acak() { head -c 48 /dev/urandom | base64 | tr -d '/+=\n' | cut -c1-"${1:-32}"; }
ambil() { grep -E "^$1=" .env | head -1 | cut -d= -f2- || true; }
setel() {  # setel KUNCI NILAI  (ganti baris atau tambahkan)
  if grep -qE "^$1=" .env; then
    awk -v k="$1" -v v="$2" 'BEGIN{FS=OFS="="} $1==k{print k"="v; next} {print}' .env > .env.tmp && mv .env.tmp .env
  else printf '%s=%s\n' "$1" "$2" >> .env; fi
}
isi_bila_kosong() {  # isi_bila_kosong KUNCI NILAI PLACEHOLDER
  local sekarang; sekarang="$(ambil "$1")"
  if [ -z "$sekarang" ] || [ "$sekarang" = "${3:-}" ]; then setel "$1" "$2"; echo "    $1 dibuat otomatis."; fi
}

say "1/8 Memeriksa prasyarat"
command -v docker >/dev/null || gagal "Docker belum terpasang. Ubuntu: https://docs.docker.com/engine/install/ubuntu/ (Docker Engine, bukan Docker Desktop)."
docker compose version >/dev/null 2>&1 || gagal "Plugin 'docker compose' belum ada (paket docker-compose-plugin)."
docker info >/dev/null 2>&1 || gagal "Tidak bisa bicara ke Docker. Tambahkan pengguna ke grup docker lalu masuk ulang, atau jalankan dengan sudo."
mem_kb=$(awk '/MemTotal/{print $2}' /proc/meminfo); [ "${mem_kb:-0}" -ge 7000000 ] || echo "    PERINGATAN: RAM < 8 GB; ALDx bisa lambat."
disk_gb=$(df -Pk . | awk 'NR==2{printf "%d", $4/1048576}'); [ "$disk_gb" -ge 40 ] || echo "    PERINGATAN: ruang disk kosong ${disk_gb} GB (< 40 GB)."
[ -f docker-compose.yml ] || gagal "Jalankan dari folder ALDx (docker-compose.yml tidak ditemukan)."

say "2/8 Menyiapkan .env"
[ -f .env ] || { cp .env.example .env; echo "    .env dibuat dari .env.example"; }
chmod 600 .env
isi_bila_kosong SUPERSET_SECRET_KEY "$(acak 48)" GANTI_DENGAN_SECRET_KEY
isi_bila_kosong REDIS_PASSWORD  "$(acak 32)" GANTI_DENGAN_PASSWORD_REDIS
isi_bila_kosong METADB_PASSWORD "$(acak 32)" GANTI_DENGAN_PASSWORD_METADB
isi_bila_kosong ENGINE_PASSWORD "$(acak 32)" GANTI_DENGAN_PASSWORD_ENGINE
[ -n "$(ambil SPS_ROLE_PENGGUNA)" ] || setel SPS_ROLE_PENGGUNA Pengguna
[ -n "$(ambil NODE_NAMA)" ] || setel NODE_NAMA "$(hostname)"
[ -z "${SUPERSET_PORT:-}" ] || setel SUPERSET_PORT "$SUPERSET_PORT"
[ -z "${SPS_HTTPS:-}" ] || setel SPS_HTTPS "$SPS_HTTPS"
[ -z "${ADMIN_EMAIL:-}" ] || { setel ADMIN_EMAIL "$ADMIN_EMAIL"; setel ADMIN_USERNAME "$ADMIN_EMAIL"; }
if [ -n "${ADMIN_PASSWORD:-}" ]; then setel ADMIN_PASSWORD "$ADMIN_PASSWORD"
elif [ "$(ambil ADMIN_PASSWORD)" = "GantiPasswordIni123" ]; then
  pw="Aldx-$(acak 14)"; setel ADMIN_PASSWORD "$pw"; echo "    Sandi admin sementara dibuat di .env (ADMIN_PASSWORD). Wajib diganti saat masuk pertama."
fi

say "3/8 Membangun image (beberapa menit, butuh internet)"
docker compose build

say "4/8 Menyalakan database, mesin ekstrak, dan Redis"
docker compose up -d --wait metadb engine redis antrean

say "5/8 Membuat tabel metadata"
docker compose run --rm superset superset db upgrade

say "6/8 Membuat akun admin dan peran dasar"
docker compose run --rm superset sh /app/pythonpath/sps_buat_admin.sh
docker compose run --rm superset superset init

say "7/8 Menghitung jatah CPU/RAM dan menulis gateway"
hasil="$(docker compose run --rm --no-deps -T superset python -m sps_server.terapkan utama 2>/dev/null | grep -E '^[A-Z_]+=' || true)"
if [ -n "$hasil" ]; then
  sed -i '/^# >>> SERVER/,/^# <<< SERVER/d' .env
  { echo; echo "# >>> SERVER (dikelola pasang-linux.sh / terapkan-server - jangan diedit manual)"; echo "$hasil"; echo "# <<< SERVER"; } >> .env
fi

say "8/8 Menyalakan semuanya"
docker compose up -d --wait
port="$(ambil SUPERSET_PORT)"; port="${port:-8088}"
skema=http; [ "$(ambil SPS_HTTPS)" = "1" ] && skema=https
printf '\nSelesai. Buka %s://%s:%s\nMasuk sebagai: %s  (sandi ada di .env, kunci ADMIN_PASSWORD; ganti saat masuk pertama).\n' \
  "$skema" "$(hostname -I 2>/dev/null | awk '{print $1}' || echo localhost)" "$port" "$(ambil ADMIN_USERNAME)"
echo "Cadangan rutin dan pembaruan: docs/53-pasang-manual-lengkap.md"
