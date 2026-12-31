<#
.SYNOPSIS
  Buat daftar bahan perangkat lunak (SBOM, format CycloneDX JSON) dari paket Python di kontainer ALDx.
.DESCRIPTION
  Hasil: laporan\sbom-<versi>.cdx.json (folder laporan tidak masuk repo). Bahan untuk pemeriksaan kerentanan dan audit pihak ketiga.
#>
$ErrorActionPreference = 'Stop'
$akar  = Split-Path -Parent $PSScriptRoot
$versi = (Select-String -Path (Join-Path $akar 'config\sps_versi_aplikasi.py') -Pattern 'VERSI\s*=\s*"([^"]+)"').Matches.Groups[1].Value
$komponen = @()
foreach ($k in 'sps_superset','sps_ml') {
  $kode = "import importlib.metadata as m,json;print(json.dumps([[d.metadata['Name'],d.version] for d in m.distributions()]))"
  $teks = docker exec $k python -c $kode 2>$null
  if (-not $teks) { Write-Warning "Paket di $k tidak terbaca (dilewati)."; continue }
  foreach ($p in ($teks | ConvertFrom-Json)) {
    $komponen += [ordered]@{ type = 'library'; name = $p[0]; version = $p[1]; purl = "pkg:pypi/$($p[0].ToLower())@$($p[1])"; properties = @(@{ name = 'aldx:kontainer'; value = $k }) }
  }
}
$sbom = [ordered]@{
  bomFormat = 'CycloneDX'; specVersion = '1.5'; version = 1
  metadata = [ordered]@{ timestamp = (Get-Date).ToUniversalTime().ToString('o'); component = [ordered]@{ type = 'application'; name = 'ALDx'; version = $versi } }
  components = $komponen
}
$tujuan = Join-Path $akar "laporan\sbom-$versi.cdx.json"
$sbom | ConvertTo-Json -Depth 8 | Set-Content $tujuan -Encoding utf8
Write-Host "SBOM: $tujuan ($($komponen.Count) komponen)"

