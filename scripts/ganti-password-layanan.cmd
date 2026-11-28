@echo off
rem Lihat / ganti user & password layanan ALDx (ClickHouse, PostgreSQL metadata, Redis, SMTP), klik dua kali.
rem Semua tempat yang memakai password ikut disamakan. Cara pakai: scripts\CARA-ATUR-PASSWORD.md
cd /d "%~dp0.."
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0ganti-password-layanan.ps1" %*
echo.
pause
