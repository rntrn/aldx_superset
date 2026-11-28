@echo off
rem Atur ulang password akun ALDx + buka kunci akun (klik dua kali). Logika di atur-password.ps1.
rem Cara pakai & catatan: scripts\CARA-ATUR-PASSWORD.md
cd /d "%~dp0.."
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0atur-password.ps1" %*
echo.
pause
