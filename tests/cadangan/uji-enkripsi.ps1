# Uji enkripsi cadangan (W12). Jalankan: powershell -File tests\cadangan\uji-enkripsi.ps1   (juga dengan pwsh)
# Berkas diubah, kunci hilang, dan kunci salah harus ditolak; hasil dekripsi harus sama persis.
param($Akar = (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent))
$ErrorActionPreference = "Stop"
$tmp = Join-Path $env:TEMP ("aldxbk" + [guid]::NewGuid().ToString("N").Substring(0,6)); New-Item -ItemType Directory $tmp | Out-Null
Set-Location $tmp
. "$Akar\scripts\_sandi-cadangan.ps1"
$isi = New-Object byte[] 5300000; (New-Object Random 7).NextBytes($isi)
[System.Text.Encoding]::ASCII.GetBytes("PGDMP-uji").CopyTo($isi, 0)
[System.IO.File]::WriteAllBytes("$tmp\a.dump", $isi)
Protect-BerkasCadangan "a.dump" "a.dump.enc"
$e = [System.IO.File]::ReadAllBytes("$tmp\a.dump.enc")
"ukuran asli $($isi.Length) enc $($e.Length)"
if ([System.Text.Encoding]::ASCII.GetString($e, 0, 60) -match "PGDMP") { throw "isi terbaca polos" }
Unprotect-BerkasCadangan "a.dump.enc" "b.dump"
if ((Get-FileHash a.dump).Hash -ne (Get-FileHash b.dump).Hash) { throw "hasil dekripsi beda" }
"LULUS bolak-balik"
$e[1000000] = $e[1000000] -bxor 1; [System.IO.File]::WriteAllBytes("$tmp\rusak.enc", $e)
try { Unprotect-BerkasCadangan "rusak.enc" "c.dump"; throw "berkas rusak diterima" } catch { if ($_ -notmatch "tidak cocok") { throw }; "LULUS berkas diubah ditolak" }
Copy-Item "server\kunci-cadangan.key" "kunci.asli"
Remove-Item "server\kunci-cadangan.key"
try { Unprotect-BerkasCadangan "a.dump.enc" "d.dump"; throw "tanpa kunci diterima" } catch { if ($_ -notmatch "Kunci cadangan tidak ada") { throw }; "LULUS tanpa kunci ditolak" }
[System.IO.File]::WriteAllText("$tmp\server\kunci-cadangan.key", [Convert]::ToBase64String((New-Object byte[] 32)))
try { Unprotect-BerkasCadangan "a.dump.enc" "e.dump"; throw "kunci salah diterima" } catch { if ($_ -notmatch "tidak cocok") { throw }; "LULUS kunci salah ditolak" }
Set-Location $env:TEMP; Remove-Item -Recurse -Force $tmp
"SEMUA LULUS ($($PSVersionTable.PSVersion))"
