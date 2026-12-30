<#
    Enkripsi berkas cadangan (dipakai scripts\cadangkan.ps1).

    Format .enc : "ALDXBK1" (7 byte) | IV (16 byte) | isi AES-256-CBC | HMAC-SHA256 (32 byte, atas semua byte sebelumnya)
    Kunci       : server\kunci-cadangan.key (32 byte acak, base64). SIMPAN SALINAN DI TEMPAT LAIN (brankas / pengelola
                  sandi), JANGAN di folder backup atau salinan NAS: tanpa kunci ini cadangan tidak bisa dibuka lagi.
    Berjalan di Windows PowerShell 5.1 maupun PowerShell 7 (AES-CBC + HMAC, bukan AES-GCM, agar 5.1 pun bisa).
#>
$script:AWAL_CADANGAN = [System.Text.Encoding]::ASCII.GetBytes("ALDXBK1")
$script:BERKAS_KUNCI = "server\kunci-cadangan.key"

function Get-JalurPenuh([string]$p) {
    # API .NET memakai folder kerja proses, bukan folder kerja PowerShell: selalu pakai jalur penuh.
    if ([System.IO.Path]::IsPathRooted($p)) { return $p }
    return [System.IO.Path]::GetFullPath((Join-Path (Get-Location).Path $p))
}

function Get-KunciCadangan([switch]$Buat) {
    $jalur = Get-JalurPenuh $script:BERKAS_KUNCI
    if (-not (Test-Path $jalur)) {
        if (-not $Buat) { throw "Kunci cadangan tidak ada ($script:BERKAS_KUNCI). Tanpa kunci, cadangan terenkripsi tidak bisa dibuka." }
        New-Item -ItemType Directory -Force (Split-Path $jalur) | Out-Null
        $k = New-Object byte[] 32
        $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create(); $rng.GetBytes($k)
        [System.IO.File]::WriteAllText($jalur, [Convert]::ToBase64String($k))
        & icacls $jalur /inheritance:r /grant:r "$($env:USERNAME):(R,W)" "SYSTEM:(R,W)" "Administrators:(R,W)" 2>&1 | Out-Null
        Write-Host "Kunci cadangan BARU dibuat: $script:BERKAS_KUNCI" -ForegroundColor Yellow
        Write-Host "SALIN kunci ini ke tempat aman yang BERBEDA dari folder backup dan salinan NAS. Tanpa kunci, cadangan tidak bisa dipulihkan." -ForegroundColor Yellow
    }
    $mentah = [Convert]::FromBase64String(([System.IO.File]::ReadAllText($jalur)).Trim())
    if ($mentah.Length -ne 32) { throw "Kunci cadangan rusak (harus 32 byte)." }
    $h = New-Object System.Security.Cryptography.HMACSHA256 (,$mentah)
    try {
        return @{ enc = $h.ComputeHash([System.Text.Encoding]::ASCII.GetBytes("aldx-cadangan-enkripsi"))
                  mac = $h.ComputeHash([System.Text.Encoding]::ASCII.GetBytes("aldx-cadangan-tanda")) }
    } finally { $h.Dispose() }
}

function Protect-BerkasCadangan([string]$Asal, [string]$Tujuan) {
    $Asal = Get-JalurPenuh $Asal; $Tujuan = Get-JalurPenuh $Tujuan
    $kunci = Get-KunciCadangan -Buat
    $aes = [System.Security.Cryptography.Aes]::Create(); $aes.KeySize = 256; $aes.Mode = "CBC"; $aes.Padding = "PKCS7"
    $aes.Key = $kunci.enc; $aes.GenerateIV()
    $masuk = [System.IO.File]::OpenRead($Asal)
    $keluar = [System.IO.File]::Create($Tujuan)
    try {
        $keluar.Write($script:AWAL_CADANGAN, 0, $script:AWAL_CADANGAN.Length); $keluar.Write($aes.IV, 0, 16)
        $cs = New-Object System.Security.Cryptography.CryptoStream($keluar, $aes.CreateEncryptor(), "Write")
        $buf = New-Object byte[] 1048576
        while (($n = $masuk.Read($buf, 0, $buf.Length)) -gt 0) { $cs.Write($buf, 0, $n) }
        $cs.FlushFinalBlock()                         # menulis blok terakhir TANPA menutup berkas tujuan
    } finally { $masuk.Dispose() }
    $keluar.Flush(); $keluar.Position = 0
    $h = New-Object System.Security.Cryptography.HMACSHA256 (,$kunci.mac)
    $tanda = $h.ComputeHash($keluar); $keluar.Seek(0, "End") | Out-Null
    $keluar.Write($tanda, 0, 32); $keluar.Dispose(); $aes.Dispose(); $h.Dispose()
}

function Unprotect-BerkasCadangan([string]$Asal, [string]$Tujuan) {
    $Asal = Get-JalurPenuh $Asal; $Tujuan = Get-JalurPenuh $Tujuan
    $kunci = Get-KunciCadangan
    $info = Get-Item $Asal
    $awal = $script:AWAL_CADANGAN.Length + 16
    if ($info.Length -lt $awal + 16 + 32) { throw "$($info.Name) bukan berkas cadangan ALDx terenkripsi (terlalu kecil)." }
    $masuk = [System.IO.File]::OpenRead($Asal)
    try {
        $kepala = New-Object byte[] $awal; [void]$masuk.Read($kepala, 0, $awal)
        if ([System.Text.Encoding]::ASCII.GetString($kepala, 0, 7) -ne "ALDXBK1") { throw "$($info.Name) bukan berkas cadangan ALDx terenkripsi." }
        # 1) Periksa tanda SEBELUM mendekripsi: berkas yang diubah atau kunci yang salah ditolak.
        $masuk.Position = 0
        $h = New-Object System.Security.Cryptography.HMACSHA256 (,$kunci.mac)
        $sisa = $info.Length - 32; $buf = New-Object byte[] 1048576
        while ($sisa -gt 0) {
            $n = $masuk.Read($buf, 0, [int][Math]::Min($buf.Length, $sisa)); if ($n -le 0) { break }
            [void]$h.TransformBlock($buf, 0, $n, $null, 0); $sisa -= $n
        }
        [void]$h.TransformFinalBlock($buf, 0, 0)
        $tanda = New-Object byte[] 32; [void]$masuk.Read($tanda, 0, 32)
        $beda = 0; for ($i = 0; $i -lt 32; $i++) { $beda = $beda -bor ($h.Hash[$i] -bxor $tanda[$i]) }
        if ($beda -ne 0) { throw "Tanda cadangan tidak cocok: berkas diubah/rusak, atau kunci cadangan salah." }
        # 2) Dekripsi
        $aes = [System.Security.Cryptography.Aes]::Create(); $aes.KeySize = 256; $aes.Mode = "CBC"; $aes.Padding = "PKCS7"
        $aes.Key = $kunci.enc; $aes.IV = $kepala[7..22]
        $masuk.Position = $awal; $sisa = $info.Length - 32 - $awal
        $keluar = [System.IO.File]::Create($Tujuan)
        try {
            $cs = New-Object System.Security.Cryptography.CryptoStream($keluar, $aes.CreateDecryptor(), "Write")
            while ($sisa -gt 0) {
                $n = $masuk.Read($buf, 0, [int][Math]::Min($buf.Length, $sisa)); if ($n -le 0) { break }
                $cs.Write($buf, 0, $n); $sisa -= $n
            }
            $cs.FlushFinalBlock()
        } finally { $keluar.Dispose() }
    } finally { $masuk.Dispose() }
}
