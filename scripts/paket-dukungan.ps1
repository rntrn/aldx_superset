<#
.SYNOPSIS
  Kumpulkan paket diagnosis untuk tim dukungan: versi, status kontainer, log terakhir (sandi disamarkan), ringkasan konfigurasi.
.DESCRIPTION
  Tidak menyertakan: berkas .env, kunci, isi database, atau data pengguna. Log disaring dari pola sandi/token/kunci.
  Hasil: ALDx-dukungan-<tanggal>.zip di folder yang ditunjuk (bawaan: folder Dokumen pengguna). Periksa isinya sebelum dikirim.
#>
param([string]$Tujuan = [Environment]::GetFolderPath('MyDocuments'), [int]$BarisLog = 300)
$ErrorActionPreference = 'Stop'
$akar = Split-Path -Parent $PSScriptRoot
$cap  = Get-Date -Format 'yyyy-MM-dd-HHmm'
$temp = Join-Path $env:TEMP "aldx-dukungan-$cap"
New-Item -ItemType Directory $temp | Out-Null
$samar = '(?i)(password|passwd|sandi|secret|token|api[_-]?key|authorization|cookie|private[_-]?key)(\s*[=:]\s*|"\s*:\s*")[^\s",;]+'
function Samarkan([string[]]$baris) { $baris | ForEach-Object { $_ -replace $samar, '$1$2***' } }

$versi = (Select-String -Path (Join-Path $akar 'config\sps_versi_aplikasi.py') -Pattern 'VERSI\s*=\s*"([^"]+)"').Matches.Groups[1].Value
@("ALDx versi: $versi", "Waktu: $(Get-Date -Format o)", "Windows: $([Environment]::OSVersion.VersionString)", "PowerShell: $($PSVersionTable.PSVersion)") |
  Set-Content (Join-Path $temp 'ringkasan.txt')
try { docker version --format 'Docker {{.Server.Version}}' | Add-Content (Join-Path $temp 'ringkasan.txt') } catch { 'Docker tidak terbaca' | Add-Content (Join-Path $temp 'ringkasan.txt') }
try { docker ps -a --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}' | Set-Content (Join-Path $temp 'kontainer.txt') } catch { }
$ErrorActionPreference = 'Continue'      # docker menulis ke stderr; jangan dianggap gagal
foreach ($n in 'sps_superset','sps_superset_worker','sps_superset_beat','sps_gateway','sps_metadb','sps_engine','sps_ml','sps_redis','sps_antrean') {
  try { Samarkan @(docker logs --tail $BarisLog $n 2>&1 | ForEach-Object { "$_" }) | Set-Content (Join-Path $temp "log-$n.txt") } catch { }
}
$ErrorActionPreference = 'Stop'
# Nama variabel lingkungan saja (tanpa nilai) agar dukungan tahu apa yang diatur
$env_ = Join-Path $akar '.env'
if (Test-Path $env_) { Get-Content $env_ | Where-Object { $_ -match '^\s*[A-Za-z_][A-Za-z0-9_]*\s*=' } | ForEach-Object { ($_ -split '=')[0].Trim() } | Set-Content (Join-Path $temp 'nama-variabel-env.txt') }
$zip = Join-Path $Tujuan "ALDx-dukungan-$cap.zip"
Compress-Archive -Path "$temp\*" -DestinationPath $zip -Force
Remove-Item $temp -Recurse -Force
Write-Host "Paket dukungan: $zip"
Write-Host 'Buka dan periksa isinya sebelum dikirim. Sandi, kunci, dan data pengguna tidak disertakan.'


