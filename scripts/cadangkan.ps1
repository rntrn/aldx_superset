<#
.SYNOPSIS
    Mencadangkan / memulihkan metadata (metadb) dan, bila diminta, ALDx Engine.

.DESCRIPTION
    metadb  : user, role, koneksi, dataset, chart, dashboard, pengaturan Pusat Kendali,
              daftar ekstrak -> backup\metadb-<waktu>.dump (PostgreSQL, 14 terakhir disimpan)
    engine  : (-Engine) isi ALDx Engine: ekstrak, upload Excel/CSV, ramalan, data latihan
              -> backup\engine\engine-<waktu>.zip (5 terakhir disimpan)
              Ekstrak bisa dibuat ulang dari sumber, tetapi data UPLOAD hanya ada di engine.

    Jadwal harian + uji pulih mingguan otomatis: scripts\jadwal-cadangan.ps1. WAJIB juga sebelum upgrade.

    ENKRIPSI (bawaan): berkas cadangan disimpan terenkripsi (.dump.enc / .zip.enc, AES-256 + tanda HMAC) dengan kunci
    server\kunci-cadangan.key (dibuat otomatis sekali). SALIN kunci itu ke tempat lain yang aman: tanpa kunci cadangan
    tidak bisa dipulihkan. Kunci TIDAK ikut disalin ke -Salin. -TanpaEnkripsi = cadangan polos seperti dulu.

    -UjiPulih  membuktikan cadangan bisa dipulihkan: dipulihkan ke database SEMENTARA (aplikasi tidak disentuh),
               isi pentingnya dihitung, lalu dihapus. Tanpa nama berkas = cadangan terbaru.
    -Salin     salin cadangan ke lokasi kedua (mis. \\server-arsip\aldx), agar selamat bila disk server rusak.
    -Simpan    jumlah cadangan metadb yang disimpan (bawaan 14; engine 5).
    Hasil setiap jalan dicatat di backup\cadangan.log dan server\status\cadangan.json (tampil di Pusat Kendali).

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\cadangkan.ps1            # metadb saja
    powershell -ExecutionPolicy Bypass -File scripts\cadangkan.ps1 -Engine    # metadb + engine
    powershell -ExecutionPolicy Bypass -File scripts\cadangkan.ps1 -Pulihkan backup\metadb-20260101-0200.dump
    powershell -ExecutionPolicy Bypass -File scripts\cadangkan.ps1 -PulihkanEngine backup\engine\engine-20260101-0200.zip
    powershell -ExecutionPolicy Bypass -File scripts\cadangkan.ps1 -UjiPulih                  # uji cadangan terbaru
    powershell -ExecutionPolicy Bypass -File scripts\cadangkan.ps1 -Engine -Salin \\arsip\aldx  # + salinan kedua
#>
param([switch]$Engine, [string]$Pulihkan, [string]$PulihkanEngine, [switch]$UjiPulih, [string]$Berkas,
      [string]$Salin, [int]$Simpan = 14, [switch]$TanpaEnkripsi)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
New-Item -ItemType Directory -Force "backup\engine" | Out-Null
. "$PSScriptRoot\_sandi-cadangan.ps1"

function Siapkan-Polos([string]$jalur) {
    <# Berkas cadangan terenkripsi -> salinan polos sementara di folder yang sama (agar container bisa membacanya).
       Mengembalikan @{ Nama = nama untuk container; Sementara = jalur yang harus dihapus (atau $null) }. #>
    if ($jalur -notlike "*.enc") { return @{ Nama = (Split-Path $jalur -Leaf); Sementara = $null } }
    $polos = $jalur.Substring(0, $jalur.Length - 4)
    if (Test-Path $polos) { throw "$polos sudah ada; pindahkan dulu agar tidak tertimpa." }
    Unprotect-BerkasCadangan $jalur $polos
    return @{ Nama = (Split-Path $polos -Leaf); Sementara = $polos }
}
function Hapus-Sementara($p) { if ($p.Sementara -and (Test-Path $p.Sementara)) { Remove-Item $p.Sementara -Force } }
function Berkas-Cadangan([string]$pola, [string]$folder = "backup") {
    # Cadangan terenkripsi maupun polos, terbaru dulu.
    Get-ChildItem "$folder\$pola" -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '\.(dump|zip)(\.enc)?$' } | Sort-Object Name -Descending
}

function Catat([string]$aksi, [string]$hasil, [string]$rincian) {
    # Log teks + status terakhir (dibaca Pusat Kendali > Status).
    $baris = "{0}  {1,-10} {2,-6} {3}" -f (Get-Date -Format "yyyy-MM-dd HH:mm"), $aksi, $hasil, $rincian
    Add-Content -Path "backup\cadangan.log" -Value $baris -Encoding UTF8
    New-Item -ItemType Directory -Force "server\status" | Out-Null
    $berkasStatus = "server\status\cadangan.json"
    $status = @{}
    if (Test-Path $berkasStatus) {
        (Get-Content $berkasStatus -Raw | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $status[$_.Name] = $_.Value }
    }
    $status[$aksi] = @{ waktu = (Get-Date -Format "yyyy-MM-dd HH:mm"); hasil = $hasil; rincian = $rincian }
    $status | ConvertTo-Json -Depth 4 | Set-Content -Path $berkasStatus -Encoding UTF8
}

function Konfirmasi([string]$pesan) {
    $jawab = Read-Host "$pesan Ketik YA untuk lanjut"
    if ($jawab -ne "YA") { Write-Host "Dibatalkan."; exit 0 }
}

# --- Uji pemulihan (tidak mengubah apa pun) ----------------------------------------------
if ($UjiPulih) {
    $pilih = if ($Berkas) { Get-Item "backup\$(Split-Path $Berkas -Leaf)" } else { Berkas-Cadangan "metadb-*" | Select-Object -First 1 }
    if (-not $pilih) { Catat "uji-pulih" "GAGAL" "belum ada cadangan"; throw "Belum ada cadangan di backup\." }
    $polos = Siapkan-Polos $pilih.FullName
    try {
        $env:BERKAS = $polos.Nama
        docker compose exec -T -e BERKAS metadb sh /sps/sps.sh ujipulih
        if ($LASTEXITCODE -ne 0) { Catat "uji-pulih" "GAGAL" $pilih.Name; throw "Uji pulih $($pilih.Name) GAGAL." }
    } finally { Hapus-Sementara $polos }
    $mesin = Berkas-Cadangan "engine-*" "backup\engine" | Select-Object -First 1
    if ($mesin -and -not $Berkas) {
        $polosE = Siapkan-Polos $mesin.FullName
        try {
            $env:BERKAS = $polosE.Nama
            docker compose exec -T -e BERKAS engine sh /sps/sps.sh ujipulih
            if ($LASTEXITCODE -ne 0) { Catat "uji-pulih" "GAGAL" $mesin.Name; throw "Uji pulih $($mesin.Name) GAGAL." }
        } finally { Hapus-Sementara $polosE }
    }
    Catat "uji-pulih" "OK" ($pilih.Name + $(if ($mesin -and -not $Berkas) { " + " + $mesin.Name } else { "" }))
    Write-Host "Uji pulih berhasil: cadangan bisa dipulihkan." -ForegroundColor Green
    exit 0
}

# --- Pemulihan --------------------------------------------------------------------------
if ($Pulihkan) {
    $nama = Split-Path $Pulihkan -Leaf
    if (-not (Test-Path "backup\$nama")) { throw "Berkas backup\$nama tidak ada." }
    $polos = Siapkan-Polos (Resolve-Path "backup\$nama").Path
    try {
        $env:BERKAS = $polos.Nama
        if ((Select-String -Path "backup\$($polos.Nama)" -Pattern "MariaDB dump|MySQL dump" -SimpleMatch -List -Quiet)) {
            throw "Berkas ini cadangan MariaDB versi lama. Pulihkan lewat: scripts\pindah-metadata.ps1 -DariBerkas $Pulihkan"
        }
        Konfirmasi "Semua metadata sekarang akan DIGANTI isi $nama."
        docker compose stop superset superset-worker superset-beat
        docker compose exec -T -e BERKAS metadb sh /sps/sps.sh pulihkan
        if ($LASTEXITCODE -ne 0) { throw "Pemulihan metadb gagal." }
        docker compose up -d
    } finally { Hapus-Sementara $polos }
    Write-Host "Metadata dipulihkan dari backup\$nama." -ForegroundColor Green
    exit 0
}
if ($PulihkanEngine) {
    $nama = Split-Path $PulihkanEngine -Leaf
    if (-not (Test-Path "backup\engine\$nama")) { throw "Berkas backup\engine\$nama tidak ada." }
    $polos = Siapkan-Polos (Resolve-Path "backup\engine\$nama").Path
    try {
        $env:BERKAS = $polos.Nama
        Konfirmasi "Seluruh isi ALDx Engine akan DIGANTI isi $nama."
        docker compose exec -T -e BERKAS engine sh /sps/sps.sh pulihkan
        if ($LASTEXITCODE -ne 0) { throw "Pemulihan engine gagal." }
    } finally { Hapus-Sementara $polos }
    Write-Host "ALDx Engine dipulihkan dari backup\engine\$nama." -ForegroundColor Green
    exit 0
}

# --- Pencadangan ------------------------------------------------------------------------
$waktu = Get-Date -Format 'yyyyMMdd-HHmm'
$env:BERKAS = "metadb-$waktu.dump"
docker compose exec -T -e BERKAS metadb sh /sps/sps.sh cadangkan
if ($LASTEXITCODE -ne 0) { Catat "cadangan" "GAGAL" "metadb"; throw "Pencadangan metadb gagal. Cek: docker compose ps metadb" }
$nama = $env:BERKAS
if (-not $TanpaEnkripsi) {
    Protect-BerkasCadangan "backup\$nama" "backup\$nama.enc"
    Remove-Item "backup\$nama" -Force                     # yang polos tidak dibiarkan
    $nama = "$nama.enc"
}
Berkas-Cadangan "metadb-*" | Select-Object -Skip $Simpan | Remove-Item
$dibuat = @("backup\$nama")
Write-Host "Cadangan metadata: backup\$nama" -ForegroundColor Green

if ($Engine) {
    $env:BERKAS = "engine-$waktu.zip"
    docker compose exec -T -e BERKAS engine sh /sps/sps.sh cadangkan
    if ($LASTEXITCODE -ne 0) { Catat "cadangan" "GAGAL" "engine"; throw "Pencadangan engine gagal. Cek: docker compose logs engine" }
    $namaE = $env:BERKAS
    if (-not $TanpaEnkripsi) {
        Protect-BerkasCadangan "backup\engine\$namaE" "backup\engine\$namaE.enc"
        Remove-Item "backup\engine\$namaE" -Force
        $namaE = "$namaE.enc"
    }
    Berkas-Cadangan "engine-*" "backup\engine" | Select-Object -Skip 5 | Remove-Item
    Write-Host "Cadangan engine  : backup\engine\$namaE" -ForegroundColor Green
    $dibuat += "backup\engine\$namaE"
}

if ($Salin) {
    # Salinan kedua di luar server (folder jaringan / disk lain). Gagal menyalin tidak membatalkan cadangan.
    try {
        New-Item -ItemType Directory -Force $Salin | Out-Null
        foreach ($b in $dibuat) { Copy-Item -Path $b -Destination $Salin -Recurse -Force }
        # Kepala rantai jejak audit (S17): salinan di luar server membuktikan tidak ada baris akhir yang dihapus.
        if (Test-Path "server\audit-salinan") { Copy-Item -Path "server\audit-salinan" -Destination $Salin -Recurse -Force }
        Write-Host "Disalin ke       : $Salin" -ForegroundColor Green
    } catch {
        Catat "salin" "GAGAL" "$Salin ($($_.Exception.Message))"
        Write-Host "Peringatan: gagal menyalin ke $Salin ($($_.Exception.Message))" -ForegroundColor Yellow
    }
}
Catat "cadangan" "OK" ((($dibuat | ForEach-Object { Split-Path $_ -Leaf }) -join " + ") + $(if ($TanpaEnkripsi) { " (tanpa enkripsi)" } else { " (terenkripsi)" }))
if (-not $TanpaEnkripsi) { Write-Host "Ingat: kunci server\kunci-cadangan.key harus tersimpan di tempat lain; tanpa kunci cadangan tidak bisa dipulihkan." -ForegroundColor Yellow }
