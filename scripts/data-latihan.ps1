<#
.SYNOPSIS
    Memuat data latihan FIKTIF ke ALDx Engine (untuk pelatihan, bahan ajar & pengujian).

.DESCRIPTION
    Membuat (config\sps_latihan.py & config\sps_latihan_wilayah.py):
      latihan_penjualan, latihan_lokasi_pelanggan, latihan_cabang   data bulanan kecil (dashboard "latihan")
      Contoh sumber (PostgreSQL)                                    database SUMBER contoh (skema toko & sdm, 8 tabel)
                                                                     untuk latihan Hubungkan data, Ekstrak, impor banyak tabel
      role "Latihan Cabang Bandung/Jakarta" + aturan RLS            untuk latihan hak akses data
      latihan_outlet, latihan_penjualan_harian                      +-2,3 juta baris harian 2021-2025 dengan
                                                                     hierarki Wilayah/Kalender/Produk
                                                                     (dashboard "latihan-wilayah")
    Dijalankan otomatis oleh installer. Aman diulang: isi tabel diganti dengan data yang sama persis.
    Syarat: Superset menyala (scripts\start.ps1).

.PARAMETER Skala
    1-10: jumlah outlet per kelurahan untuk data harian. 1 = +-2,3 juta baris (bawaan), 4 = +-9,3 juta,
    10 = +-23 juta baris (butuh RAM & disk engine lebih besar; untuk demo kecepatan).

.PARAMETER AkunUji
    Hanya membuat akun uji: per level (latih_pengguna, latih_analis, latih_pengatur, latih_data) dan per cabang
    (latihan.bandung, latihan.jakarta) untuk latihan RLS.
    Sandi ACAK dicetak sekali; hapus akun setelah latihan.

.PARAMETER TambahTransaksi
    Hanya menambah N transaksi bertanggal hari ini ke database sumber contoh (latihan ekstrak inkremental).

.PARAMETER Pajak
    Hanya membuat contoh kasus perpajakan: database `pajak_contoh` (+-10,7 juta baris FIKTIF) dan koneksi
    "Contoh Pajak (PostgreSQL)". Butuh beberapa menit; tidak dimuat otomatis. Lihat docs\42-contoh-kasus-pajak.md.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\data-latihan.ps1
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\data-latihan.ps1 -Pajak
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\data-latihan.ps1 -AkunUji
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\data-latihan.ps1 -TambahTransaksi 500
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\data-latihan.ps1 -Skala 4
#>
param([ValidateRange(1, 10)][int]$Skala = 1, [switch]$AkunUji, [ValidateRange(0, 100000)][int]$TambahTransaksi = 0, [switch]$Pajak)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

if ($Pajak) {
    docker compose exec -T superset python /app/pythonpath/sps_latihan_pajak.py
    if ($LASTEXITCODE -ne 0) { throw "Gagal memuat contoh kasus pajak. Cek: scripts\logs.ps1" }
    Write-Host "`nSelesai. Koneksi 'Contoh Pajak (PostgreSQL)' siap." -ForegroundColor Green
    exit 0
}

$tambahan = @()
if ($AkunUji) { $tambahan = @("--akun-uji") }
elseif ($TambahTransaksi -gt 0) { $tambahan = @("--tambah-transaksi", "$TambahTransaksi") }
docker compose exec -T -e "SPS_LATIHAN_SKALA=$Skala" superset python /app/pythonpath/sps_latihan.py @tambahan
if ($LASTEXITCODE -ne 0) { throw "Gagal memuat data latihan. Cek: scripts\logs.ps1" }
if ($tambahan) { Write-Host "`nSelesai." -ForegroundColor Green }
else { Write-Host "`nSelesai. Dataset latihan, database sumber contoh & role RLS contoh siap (data harian skala $Skala)." -ForegroundColor Green }

exit 0
