<#
.SYNOPSIS
    Lihat atau ganti user/password LAYANAN ALDx (ClickHouse/ALDx Engine, PostgreSQL metadata, Redis, SMTP) dan
    samakan SEMUA tempat yang memakainya, lalu mulai ulang layanan yang perlu.

.DESCRIPTION
    Tiap layanan menyimpan password di tempat berbeda; skrip ini mengurus semuanya:

      engine  ClickHouse (ALDx Engine). User dibuat ulang dari .env (ENGINE_USER/ENGINE_PASSWORD) setiap container
              menyala -> ubah .env, buat ulang container engine, perbarui koneksi "ALDx Engine" yang tersimpan di
              aplikasi (daftar database Superset), mulai ulang Superset. Username juga boleh diganti.
      metadb  PostgreSQL metadata. Password tersimpan DI DALAM database -> ALTER USER lewat socket lokal container,
              ubah .env, mulai ulang Superset. Username tidak diganti (berisiko; tidak diperlukan).
      redis   Redis cache & antrean. Password dibaca saat container menyala -> ubah .env, buat ulang Redis & Superset.
      smtp    Email keluar (langganan laporan). Ganti dulu di penyedia email, lalu ubah .env & mulai ulang Superset.

    Keamanan: password diketik tanpa tampil (atau -Acak), tidak pernah ditulis ke log/baris perintah; .env dicadangkan
    ke backup\ dulu dan DIKEMBALIKAN otomatis bila ada langkah yang gagal.

    Bukan untuk: akun login ALDx (pakai atur-password.cmd), key AI (panel AI > Sambungkan AI),
    SUPERSET_SECRET_KEY (jangan diganti: data terenkripsi tidak bisa dibuka lagi).

.EXAMPLE
    .\scripts\ganti-password-layanan.ps1                       # menu pilihan
    .\scripts\ganti-password-layanan.ps1 -Lihat                # user & password (tersamar) semua layanan
    .\scripts\ganti-password-layanan.ps1 -Lihat -TampilkanPassword
    .\scripts\ganti-password-layanan.ps1 -Layanan engine       # ganti password ClickHouse
    .\scripts\ganti-password-layanan.ps1 -Layanan redis -Acak  # password acak yang kuat
#>
param(
    [ValidateSet("", "engine", "metadb", "redis", "smtp")][string]$Layanan = "",
    [switch]$Lihat,
    [switch]$TampilkanPassword,
    [switch]$Acak
)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
. "$PSScriptRoot\_umum.ps1"

$APLIKASI = @("superset", "superset-worker", "superset-beat")
$DAFTAR = [ordered]@{
    engine = @{ Nama = "ALDx Engine (ClickHouse)"; User = "ENGINE_USER"; UserBawaan = "sps"; Pass = "ENGINE_PASSWORD"
                GantiUser = $true; Layanan = @("engine") }
    metadb = @{ Nama = "Database metadata (PostgreSQL)"; User = "METADB_USER"; UserBawaan = "superset"; Pass = "METADB_PASSWORD"
                GantiUser = $false; Layanan = @() }
    redis  = @{ Nama = "Redis (cache & antrean)"; User = ""; UserBawaan = "(tanpa username)"; Pass = "REDIS_PASSWORD"
                GantiUser = $false; Layanan = @("redis", "antrean") }
    smtp   = @{ Nama = "Email keluar (SMTP)"; User = "SMTP_USER"; UserBawaan = ""; Pass = "SMTP_PASSWORD"
                GantiUser = $true; Layanan = @() }
}
$DILARANG = '[\$"''\\`#\s]'      # merusak .env / docker compose

function Teks-Biasa([securestring]$s) {
    $p = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
    try { [Runtime.InteropServices.Marshal]::PtrToStringBSTR($p) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($p) }
}

function Samar([string]$p) {
    if (-not $p) { return "(kosong)" }
    if ($p.Length -le 4) { return ("*" * $p.Length) }
    return $p.Substring(0, 2) + ("*" * [Math]::Min(8, $p.Length - 2)) + "  ($($p.Length) karakter)"
}

function Tampilkan-Daftar {
    Write-Host ""
    Write-Host "Akun layanan ALDx (dari .env):" -ForegroundColor Cyan
    foreach ($k in $DAFTAR.Keys) {
        $d = $DAFTAR[$k]
        $u = if ($d.User) { Get-EnvValue $d.User } else { "" }
        if (-not $u) { $u = $d.UserBawaan }
        $p = Get-EnvValue $d.Pass
        $tampil = if ($TampilkanPassword) { if ($p) { $p } else { "(kosong)" } } else { Samar $p }
        Write-Host ("  {0,-8} {1,-32} user: {2,-22} password: {3}" -f $k, $d.Nama, $u, $tampil)
    }
    $port = Get-EnvValue "ENGINE_PORT_HOST"; if (-not $port) { $port = "8124" }
    Write-Host ""
    Write-Host "  Sambung ke ClickHouse dari aplikasi lain (DBeaver dsb.): host 127.0.0.1, port $port, protokol HTTP," -ForegroundColor DarkGray
    Write-Host "  database $(Get-EnvValue 'ENGINE_DATABASE'), user & password di atas." -ForegroundColor DarkGray
    Write-Host "  Akun login ALDx: scripts\atur-password.cmd  |  Key AI: panel AI > Sambungkan AI" -ForegroundColor DarkGray
    if ($TampilkanPassword) { Write-Host "  Password tampil di layar: tutup jendela ini setelah selesai." -ForegroundColor Yellow }
}

function Uji-Engine([string]$u, [string]$p) {
    $port = Get-EnvValue "ENGINE_PORT_HOST"; if (-not $port) { $port = "8124" }
    $auth = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("${u}:${p}"))
    for ($i = 0; $i -lt 20; $i++) {
        try {
            $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 5 -Uri "http://127.0.0.1:$port/?query=SELECT%201" `
                -Headers @{ Authorization = "Basic $auth" }
            if ($r.Content.Trim() -eq "1") { return $true }
        } catch { Start-Sleep -Seconds 3 }
    }
    return $false
}

function Sinkron-KoneksiEngine {
    # Koneksi "ALDx Engine" di daftar database Superset menyimpan user & password lama: samakan dengan .env baru.
    $ErrorActionPreference = "Continue"        # log INFO Superset di stderr bukan galat (PowerShell 5.1)
    $py = "from superset.app import create_app; app = create_app(); app.app_context().push(); " +
          "from sps_engine.ekstrak import database_engine; database_engine(); print('KONEKSI_ENGINE_OK')"
    $hasil = docker compose exec -T superset python -c $py 2>&1 | Out-String
    return $hasil -match "KONEKSI_ENGINE_OK"
}

if ($Lihat) { Tampilkan-Daftar; exit 0 }

if (-not $Layanan) {
    Tampilkan-Daftar
    Write-Host ""
    $Layanan = (Read-Host "Ganti password layanan apa? (engine / metadb / redis / smtp, Enter = batal)").Trim().ToLower()
    if (-not $Layanan) { Write-Host "Batal, tidak ada yang diubah."; exit 0 }
    if (-not $DAFTAR.Contains($Layanan)) { Write-Host "Layanan '$Layanan' tidak dikenal." -ForegroundColor Red; exit 1 }
}
$d = $DAFTAR[$Layanan]
if (-not (docker compose ps --status running --format "{{.Service}}" 2>$null | Select-String -SimpleMatch "superset")) {
    Write-Host "ALDx belum menyala. Jalankan scripts\start.ps1 dulu." -ForegroundColor Red; exit 1
}

# --- Nilai baru -----------------------------------------------------------------------------------------
$userLama = if ($d.User) { Get-EnvValue $d.User } else { "" }
$userBaru = $userLama
if ($d.GantiUser) {
    $isi = (Read-Host "Username baru untuk $($d.Nama) (Enter = tetap '$userLama')").Trim()
    if ($isi) {
        if ($isi -notmatch '^[A-Za-z0-9_.@-]{1,64}$') { Write-Host "Username hanya huruf, angka, _ . @ -" -ForegroundColor Red; exit 1 }
        $userBaru = $isi
    }
}
if ($Acak) {
    $pw = New-RandomSecret 24
    Write-Host "Password acak dibuat (28-32 karakter); tersimpan di .env, lihat dengan: -Lihat -TampilkanPassword"
} else {
    $pw = Teks-Biasa (Read-Host "Password baru $($d.Nama) (min. 12 karakter)" -AsSecureString)
    if ($pw -ne (Teks-Biasa (Read-Host "Ulangi password" -AsSecureString))) { Write-Host "Ulangan tidak sama." -ForegroundColor Red; exit 1 }
}
if ($pw.Length -lt 12 -and $Layanan -ne "smtp") { Write-Host "Password minimal 12 karakter." -ForegroundColor Red; exit 1 }
if ($pw -match $DILARANG) { Write-Host "Password tidak boleh berisi spasi atau tanda `$ `" ' \ `` #  (merusak .env)." -ForegroundColor Red; exit 1 }

# --- Cadangkan .env, terapkan, kembalikan bila gagal -----------------------------------------------------
New-Item -ItemType Directory -Force -Path "backup" | Out-Null
$cadangan = "backup\env-sebelum-ganti-$Layanan-$(Get-Date -Format 'yyyyMMdd-HHmmss').env"
Copy-Item ".env" $cadangan
Write-Host "Cadangan .env: $cadangan" -ForegroundColor DarkGray

function Kembalikan([string]$alasan) {
    Write-Host "GAGAL: $alasan" -ForegroundColor Red
    Write-Host "Mengembalikan .env & layanan ke keadaan sebelumnya..." -ForegroundColor Yellow
    Copy-Item $cadangan ".env" -Force
    $ErrorActionPreference = "Continue"
    if ($Layanan -eq "metadb") { Sync-MetadbPassword }
    docker compose up -d @($d.Layanan + $APLIKASI) | Out-Null
    if ($Layanan -eq "engine") { [void](Sinkron-KoneksiEngine) }
    Write-Host "Dikembalikan. Tidak ada yang berubah." -ForegroundColor Yellow
    exit 1
}

try {
    if ($d.User -and $userBaru -ne $userLama) { Set-EnvValue $d.User $userBaru }
    Set-EnvValue $d.Pass $pw

    switch ($Layanan) {
        "metadb" {
            Write-Host "1/3 Mengganti password di PostgreSQL..."
            $ErrorActionPreference = "Continue"
            Sync-MetadbPassword
            $ok = ($LASTEXITCODE -eq 0)
            $ErrorActionPreference = "Stop"
            if (-not $ok) { Kembalikan "PostgreSQL menolak penggantian password." }
        }
        "engine" {
            Write-Host "1/3 Membuat ulang ClickHouse dengan user/password baru..."
            docker compose up -d --force-recreate engine | Out-Null
            if (-not (Uji-Engine $userBaru $pw)) { Kembalikan "ClickHouse tidak menerima user/password baru." }
        }
        "redis" {
            Write-Host "1/3 Membuat ulang Redis dengan password baru..."
            docker compose up -d --force-recreate redis | Out-Null
        }
        "smtp" {
            Write-Host "1/3 SMTP: pastikan password sudah diganti di penyedia email."
        }
    }

    Write-Host "2/3 Memulai ulang aplikasi agar memakai nilai baru..."
    docker compose up -d --force-recreate @APLIKASI | Out-Null
    Wait-Container -Layanan @($d.Layanan + $APLIKASI) -Detik 240

    if ($Layanan -eq "engine") {
        Write-Host "3/3 Memperbarui koneksi 'ALDx Engine' yang tersimpan di aplikasi..."
        if (-not (Sinkron-KoneksiEngine)) { Kembalikan "koneksi ALDx Engine di aplikasi tidak bisa diperbarui." }
    } else {
        Write-Host "3/3 Selesai."
    }
} catch {
    Kembalikan $_.Exception.Message
} finally {
    $pw = $null
}

Write-Host ""
Write-Host "Berhasil: $($d.Nama) memakai password baru$(if ($userBaru -ne $userLama) { " dan user '$userBaru'" })." -ForegroundColor Green
Write-Host "Cadangan .env lama: $cadangan (hapus bila sudah yakin; berisi password lama)." -ForegroundColor DarkGray
if ((Get-EnvValue "NODE_PERAN") -eq "utama") {
    Write-Host "Multi-node: salin nilai baru ke .env node tambahan, lalu jalankan scripts\terapkan-server.ps1 di sana." -ForegroundColor Yellow
}
