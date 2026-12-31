<#
.SYNOPSIS
    Menyiapkan paket untuk PINDAH ke server baru (W40): cadangan penuh terenkripsi + daftar yang harus disalin.
.DESCRIPTION
    Menjalankan cadangkan.ps1 -Engine (metadb + engine), lalu menulis backup\PINDAH-DAFTAR.txt berisi apa saja yang disalin ke server baru
    dan langkah pemulihannya. Kunci cadangan (server\kunci-cadangan.key) TIDAK ikut: bawa terpisah (flashdisk), jangan lewat jaringan yang sama.
    Panduan lengkap: docs/16-upgrade-downgrade.md bagian "Pindah ke server baru".
#>
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
& powershell -ExecutionPolicy Bypass -File scripts\cadangkan.ps1 -Engine
if ($LASTEXITCODE -ne 0) { throw "Cadangan gagal; pindah dibatalkan." }
$daftar = @"
PAKET PINDAH ALDx  ($(Get-Date -Format 'yyyy-MM-dd HH:mm'))
Salin ke server baru:
  1. Folder proyek ALDx (tanpa .git) termasuk .env dan server\tls
  2. backup\metadb-*.dump(.enc) dan backup\engine\engine-*.zip(.enc) TERBARU
  3. server\kunci-cadangan.key  (lewat flashdisk, TERPISAH dari cadangan)
Di server baru:
  1. Pasang Docker dan jalankan scripts\terapkan-server.ps1 (atau docker compose up -d)
  2. scripts\cadangkan.ps1 -Pulihkan backup\metadb-....dump
  3. scripts\cadangkan.ps1 -PulihkanEngine backup\engine\engine-....zip
  4. Buka https://<alamat-baru>/ , cek Pusat Kendali > Status dan halaman Kesiapan produksi
  5. Arahkan DNS/alamat; ALDs/ALDm: sambung ulang bila alamat berubah
"@
Set-Content -Path backup\PINDAH-DAFTAR.txt -Value $daftar -Encoding UTF8
Write-Host "Paket pindah siap. Lihat backup\PINDAH-DAFTAR.txt"
