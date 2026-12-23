<#
.SYNOPSIS
    aldx: kumpulan perintah server ALDx.
.EXAMPLE
    .\aldx.cmd                      # daftar semua perintah
    .\aldx.cmd bantuan cadangkan    # penjelasan satu perintah
    .\aldx.cmd status
#>
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
$Perintah = if ($args.Count) { "$($args[0])".ToLower() } else { "bantuan" }
$Sisa = @(); if ($args.Count -gt 1) { $Sisa = @($args[1..($args.Count - 1)] | ForEach-Object { "$_" }) }
$PS = (Get-Process -Id $PID).Path
$Layanan = "superset", "superset-worker", "superset-beat", "gateway", "engine", "metadb", "redis", "ml"

function Skrip([string]$nama, [string[]]$a) { & $PS -NoProfile -ExecutionPolicy Bypass -File "scripts\$nama.ps1" @a }
function Aplikasi([string[]]$a) { docker compose exec -T superset python /app/pythonpath/sps_cli.py @a }
function Cek-Layanan([string]$n) {
    if ($n -and $Layanan -notcontains $n) { throw "Layanan '$n' tidak dikenal. Pilihan: $($Layanan -join ', ')" }
}
function Wajib([int]$n) { if ($Sisa.Count -lt $n) { throw "Argumen kurang. Lihat: aldx bantuan $Perintah" } }
function Yakin([string]$pesan) { if ((Read-Host "$pesan Ketik YA untuk lanjut") -cne "YA") { Write-Host "Dibatalkan."; exit 0 } }

# Nama | kelompok | argumen | penjelasan | aksi
$Daftar = [ordered]@{}
function P($nama, $grup, $arg, $ket, [scriptblock]$aksi) { $Daftar[$nama] = @{ grup = $grup; arg = $arg; ket = $ket; aksi = $aksi } }

P "status"        "Layanan" ""          "Keadaan semua container." { docker compose ps --format "table {{.Service}}\t{{.Status}}" }
P "mulai"         "Layanan" ""          "Menyalakan semua layanan." { Skrip "start" @() }
P "henti"         "Layanan" ""          "Mematikan semua layanan (data tetap ada)." { Yakin "Semua pengguna akan terputus."; Skrip "stop" @() }
P "mulai-ulang"   "Layanan" "[layanan]" "Menyalakan ulang web & backgrounder, atau satu layanan." {
    Cek-Layanan $Sisa[0]; if ($Sisa.Count) { docker compose restart $Sisa[0] } else { docker compose restart superset superset-worker superset-beat } }
P "log"           "Layanan" "[layanan] [jumlah]" "Baris log terakhir (bawaan superset, 100)." {
    $n = if ($Sisa.Count) { $Sisa[0] } else { "superset" }; Cek-Layanan $n
    $b = if ($Sisa.Count -gt 1) { [int]$Sisa[1] } else { 100 }; docker compose logs --tail $b $n }
P "log-langsung"  "Layanan" "[layanan]" "Log berjalan terus (Ctrl+C untuk keluar)." { Skrip "logs" $Sisa }

P "alamat"        "Layanan" ""          "Alamat web dan IP komputer ini, serta port layanan." {
    Write-Host "Di komputer ini : http://localhost:8089"
    Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -notmatch "^(127|169\.254)\." -and $_.InterfaceAlias -notmatch "vEthernet|Loopback" } |
        ForEach-Object { Write-Host "IP komputer     : $($_.IPAddress)  ($($_.InterfaceAlias))" }
    Write-Host "`nPort yang dibuka (127.0.0.1 = hanya dari komputer ini; nama layanan dipakai antar-container):"
    docker compose ps --format "table {{.Service}}\t{{.Ports}}" }
P "periksa"       "Kesehatan" ""  "Cek cepat: web menjawab, container sehat, ruang disk." {
    docker compose ps --format "table {{.Service}}\t{{.Status}}"
    try { $k = (Invoke-WebRequest "http://localhost:8089/health" -UseBasicParsing -TimeoutSec 10).StatusCode; Write-Host "Web: $k" -ForegroundColor Green }
    catch { Write-Host "Web: tidak menjawab di http://localhost:8089" -ForegroundColor Red }
    Get-PSDrive -PSProvider FileSystem | Where-Object Used | ForEach-Object { "{0}: kosong {1:N1} GB" -f $_.Name, ($_.Free / 1GB) } }
P "diagnosa"      "Kesehatan" ""  "Kumpulkan informasi untuk mencari penyebab masalah." { Skrip "diagnose" @() }
P "uji"           "Kesehatan" ""  "Uji otomatis seluruh fungsi (beberapa menit)." { Skrip "uji" $Sisa }
P "uji-beban"     "Kesehatan" "[-Akun email] [-Pengguna n] [-Detik n]" "Simulasi banyak pengguna membuka dashboard." { Skrip "uji-beban" $Sisa }
P "sumber-daya"   "Kesehatan" ""  "CPU & memori tiap container saat ini." { docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}" }
P "disk"          "Kesehatan" ""  "Ruang yang dipakai Docker." { docker system df }
P "antrean"       "Kesehatan" ""  "Tugas latar belakang yang sedang berjalan." { Aplikasi @("antrean") }
P "statistik"     "Kesehatan" ""  "Jumlah pengguna, dataset, chart, dashboard." { Aplikasi @("statistik") }

P "cadangkan"       "Cadangan" "[-Engine] [-Salin folder]" "Cadangkan metadata (dan data ALDx Engine)." { Skrip "cadangkan" $Sisa }
P "cadangan-daftar" "Cadangan" ""       "Berkas cadangan yang ada." {
    Get-ChildItem backup\*.dump, backup\engine\*.zip -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending |
        Format-Table Name, @{n="MB";e={[math]::Round($_.Length / 1MB, 1)}}, LastWriteTime -AutoSize }
P "uji-pulih"       "Cadangan" "[-Berkas nama]" "Buktikan cadangan bisa dipulihkan (tidak mengubah apa pun)." { Skrip "cadangkan" (@("-UjiPulih") + $Sisa) }
P "pulihkan"        "Cadangan" "<berkas.dump>"  "Pulihkan metadata dari cadangan (menimpa; diminta konfirmasi)." { Wajib 1; Skrip "cadangkan" @("-Pulihkan", $Sisa[0]) }
P "jadwal-cadangan" "Cadangan" "[-Jam 02:00] [-Hapus]" "Cadangan harian otomatis lewat Task Scheduler." { Skrip "jadwal-cadangan" $Sisa }

P "pengguna-daftar"      "Pengguna" "[cari]"  "Daftar akun, peran, login terakhir." { Aplikasi (@("pengguna-daftar") + $Sisa) }
P "pengguna-aktifkan"    "Pengguna" "<akun>"  "Mengaktifkan akun." { Wajib 1; Aplikasi @("pengguna-aktif", $Sisa[0], "1") }
P "pengguna-nonaktifkan" "Pengguna" "<akun>"  "Menonaktifkan akun." { Wajib 1; Yakin "Nonaktifkan $($Sisa[0])?"; Aplikasi @("pengguna-aktif", $Sisa[0], "0") }
P "peran-daftar"         "Pengguna" ""        "Semua peran." { Aplikasi @("peran-daftar") }
P "peran-beri"           "Pengguna" "<akun> <peran>" "Menambah peran ke akun." { Wajib 2; Yakin "Beri peran $($Sisa[1]) ke $($Sisa[0])?"; Aplikasi @("peran-ubah", $Sisa[0], $Sisa[1], "beri") }
P "peran-cabut"          "Pengguna" "<akun> <peran>" "Mencabut peran dari akun." { Wajib 2; Yakin "Cabut peran $($Sisa[1]) dari $($Sisa[0])?"; Aplikasi @("peran-ubah", $Sisa[0], $Sisa[1], "cabut") }
P "atur-password"        "Pengguna" "[-Akun email] [-Peran nama]" "Atur ulang password, atau buat akun baru (password diketik di layar)." { Skrip "atur-password" $Sisa }
P "buka-kunci"           "Pengguna" "[-Akun email]" "Buka akun yang terkunci." { Skrip "buka-kunci" $Sisa }
P "tes-ldap"             "Pengguna" ""        "Uji login LDAP / Active Directory." { Skrip "test-ldap" @() }

P "dataset-daftar"   "Konten" "[cari]"  "Daftar dataset." { Aplikasi (@("dataset-daftar") + $Sisa) }
P "chart-daftar"     "Konten" "[cari]"  "Daftar chart." { Aplikasi (@("chart-daftar") + $Sisa) }
P "dashboard-daftar" "Konten" "[cari]"  "Daftar dashboard." { Aplikasi (@("dashboard-daftar") + $Sisa) }
P "koneksi-daftar"   "Konten" ""        "Daftar koneksi data (tanpa alamat & password)." { Aplikasi @("koneksi-daftar") }
P "koneksi-tes"      "Konten" "<id>"    "Uji apakah satu koneksi menjawab." { Wajib 1; Aplikasi @("koneksi-tes", $Sisa[0]) }

P "ekstrak-daftar"   "Data & jadwal" ""     "Daftar ekstrak ke ALDx Engine." { Aplikasi @("ekstrak-daftar") }
P "ekstrak-segarkan" "Data & jadwal" "<id>" "Segarkan satu ekstrak sekarang." { Wajib 1; Aplikasi @("ekstrak-segarkan", $Sisa[0]) }
P "ml-daftar"        "Data & jadwal" ""     "Hasil ML tersimpan & jadwalnya." { Aplikasi @("ml-daftar") }
P "ml-latih"         "Data & jadwal" "<id>" "Latih ulang satu hasil ML sekarang." { Wajib 1; Aplikasi @("ml-latih", $Sisa[0]) }
P "cache-kosongkan"  "Data & jadwal" ""     "Kosongkan cache chart (chart dihitung ulang)." { Aplikasi @("cache-kosongkan") }
P "data-latihan"     "Data & jadwal" "[-Pajak]" "Muat data latihan fiktif." { Skrip "data-latihan" $Sisa }

P "pengaturan-daftar" "Pengaturan" "[cari]"          "Semua pengaturan Pusat Kendali dan nilainya." { Aplikasi (@("pengaturan-daftar") + $Sisa) }
P "pengaturan-ubah"   "Pengaturan" "<kunci> <nilai>" "Ubah satu pengaturan (divalidasi & dicatat)." { Wajib 2; Yakin "Ubah $($Sisa[0]) menjadi $($Sisa[1])?"; Aplikasi @("pengaturan-ubah", $Sisa[0], $Sisa[1]) }
P "terapkan"          "Pengaturan" ""                "Terapkan pengaturan bertanda 'Perlu diterapkan'." { Skrip "terapkan-server" $Sisa }
P "audit"             "Pengaturan" "[jumlah] [cari]" "Jejak audit terbaru." { Aplikasi (@("audit") + $Sisa) }
P "password-layanan"  "Pengaturan" "[-Lihat]"        "Lihat/ganti akun layanan (engine, metadb, Redis, SMTP)." { Skrip "ganti-password-layanan" $Sisa }
P "sertifikat"        "Pengaturan" "[-Alamat host]"  "Percayai sertifikat HTTPS buatan sendiri." { Skrip "percayai-sertifikat" $Sisa }

P "versi"      "Pembaruan" ""  "Versi setiap komponen." { Skrip "versi" @() }
P "perbarui"   "Pembaruan" "[-Cabang main]" "Ambil versi terbaru dari GitHub lalu terapkan." { Yakin "ALDx akan diperbarui dan dinyalakan ulang."; Skrip "sinkron-laptop" $Sisa }
P "bangun"     "Pembaruan" ""  "Bangun ulang image (setelah ada pustaka baru)." { docker compose build }
P "bersihkan"  "Pembaruan" ""  "Buang sisa Docker yang tidak terpakai." { Skrip "cleanup" @() }
P "tambah-node" "Pembaruan" "-Utama alamat" "Jadikan komputer ini node tambahan." { Skrip "gabung-node" $Sisa }
P "buka"       "Pembaruan" ""  "Buka ALDx di peramban." { Skrip "buka" @() }

P "bantuan" "Bantuan" "[perintah]" "Daftar perintah, atau penjelasan satu perintah." {
    if ($Sisa.Count -and $Daftar.Contains($Sisa[0])) {
        $d = $Daftar[$Sisa[0]]; Write-Host "`naldx $($Sisa[0]) $($d.arg)" -ForegroundColor Cyan; Write-Host "  $($d.ket)`n"; return }
    Write-Host "`nPemakaian: aldx <perintah> [argumen]     (<wajib>, [boleh dikosongkan])"
    foreach ($g in ($Daftar.Values | ForEach-Object { $_.grup } | Select-Object -Unique)) {
        Write-Host "`n$g" -ForegroundColor Cyan
        foreach ($k in $Daftar.Keys) { if ($Daftar[$k].grup -eq $g) { "  {0,-22} {1}" -f $k, $Daftar[$k].ket } } } }
P "cari" "Bantuan" "<kata>" "Cari perintah menurut kata." {
    Wajib 1; foreach ($k in $Daftar.Keys) { if ("$k $($Daftar[$k].ket)" -like "*$($Sisa[0])*") { "  {0,-22} {1}" -f $k, $Daftar[$k].ket } } }

if (-not $Daftar.Contains($Perintah)) {
    Write-Host "Perintah '$Perintah' tidak dikenal. Coba: aldx cari $Perintah" -ForegroundColor Red; exit 2 }
try { & $Daftar[$Perintah].aksi } catch { Write-Host "GAGAL: $($_.Exception.Message)" -ForegroundColor Red; exit 1 }
exit $LASTEXITCODE
