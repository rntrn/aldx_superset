# Lupa / ganti username & password (ALDx)

Semua skrip dijalankan di **komputer server ALDx**, saat ALDx **menyala** (Docker Desktop berjalan; belum? jalankan
`scripts\start.ps1` dulu). Paling mudah: buka folder ALDx › `scripts` › **klik dua kali** berkas `.cmd`-nya.

| Yang lupa / mau diganti | Skrip (klik dua kali) | Catatan |
|---|---|---|
| **Akun login ALDx** (email + password), akun **terkunci** | `atur-password.cmd` | sekaligus membuka kunci akun |
| **ClickHouse / ALDx Engine**, **PostgreSQL metadata**, **Redis**, **SMTP** (email keluar) | `ganti-password-layanan.cmd` | lihat user & password, atau ganti; semua tempat yang memakainya ikut disamakan |
| Key **Asisten AI** (Gemini, OpenAI, token LM Studio, ...) | di aplikasi: panel AI › **Sambungkan AI** (Admin) | tidak perlu skrip |
| Password **sumber data** kantor (database yang dihubungkan) | di aplikasi: **Hubungkan data** › koneksi › edit | password diganti dulu di database sumber |
| Akun **LDAP / login kantor** | tim TI (Active Directory) | ALDx tidak menyimpan password ini |
| `SUPERSET_SECRET_KEY` | **jangan diganti** | data terenkripsi (key AI, koneksi, berkas .ald) tidak bisa dibuka lagi |

---

## 1. Akun login ALDx (lupa password / terkunci)

Akun dikunci **15 menit** setelah **5 kali** salah password (*"Akun dikunci sementara … Coba lagi pukul …"*).
Ingat passwordnya? cukup tunggu. Lupa? jalankan salah satu:

| Cara | Langkah |
|---|---|
| **Klik dua kali** | `scripts\atur-password.cmd` |
| Menu Start (hasil Setup.exe) | Start › **ALDx** › **Atur ulang password** |
| PowerShell | di folder ALDx: `Set-ExecutionPolicy -Scope Process Bypass -Force; .\scripts\atur-password.ps1` |

Jawab di jendela itu:

1. **Email akun (login)**: untuk Superadmin, email yang diisi saat memasang ALDx (di `.env`: `ADMIN_USERNAME`).
2. **Password baru** (min. 10 karakter; ketikan **tidak tampil**, memang disengaja) → Enter → **ulangi** → Enter.
3. Muncul *Selesai* dan *Kunci akun … dibuka* → login dengan password baru.

Akun belum ada? `.\scripts\atur-password.ps1 -Akun <email> -Peran Pengguna` (Pengguna / Analis / Admin / Superadmin).
Pengguna lain yang lupa: Admin cukup mengubahnya di **Kelola › Pengguna** › edit.

## 2. Akun layanan: ClickHouse, PostgreSQL, Redis, SMTP

**Lihat** user & password (mis. untuk menyambung DBeaver ke ClickHouse):

```powershell
.\scripts\ganti-password-layanan.ps1 -Lihat                       # password tersamar
.\scripts\ganti-password-layanan.ps1 -Lihat -TampilkanPassword    # password terlihat (tutup jendela setelahnya)
```

**Ganti**: klik dua kali `ganti-password-layanan.cmd`, pilih layanan, ketik password baru dua kali. Atau langsung:

```powershell
.\scripts\ganti-password-layanan.ps1 -Layanan engine          # ClickHouse (username juga boleh diganti)
.\scripts\ganti-password-layanan.ps1 -Layanan metadb          # PostgreSQL metadata
.\scripts\ganti-password-layanan.ps1 -Layanan redis -Acak     # password acak yang kuat
.\scripts\ganti-password-layanan.ps1 -Layanan smtp            # setelah diganti di penyedia email
```

Yang dikerjakan skrip (tiap layanan menyimpan password di tempat berbeda):

| Layanan | Langkah otomatis |
|---|---|
| `engine` ClickHouse | ubah `.env` (`ENGINE_USER`/`ENGINE_PASSWORD`) → buat ulang container `engine` (user dibuat ulang dari `.env`) → uji login → perbarui koneksi **ALDx Engine** yang tersimpan di aplikasi → mulai ulang Superset |
| `metadb` PostgreSQL | `ALTER USER` di dalam database (password tersimpan di volume data) → ubah `.env` → mulai ulang Superset |
| `redis` | ubah `.env` → buat ulang Redis & Superset |
| `smtp` | ubah `.env` → mulai ulang Superset (ganti dulu di penyedia email) |

- `.env` dicadangkan dulu ke `backup\env-sebelum-ganti-<layanan>-<waktu>.env`; bila ada langkah yang gagal, semuanya
  **dikembalikan otomatis**. Hapus cadangan itu bila sudah yakin (berisi password lama).
- Password: min. 12 karakter, tanpa spasi dan tanpa tanda `$ " ' \` #` (merusak `.env`).
- Aplikasi tidak bisa dipakai ±1–2 menit selama Superset dimulai ulang. Sesi login tetap.
- **Multi-node**: salin nilai baru ke `.env` setiap node tambahan, lalu jalankan `scripts\terapkan-server.ps1` di sana.

**Menyambung ke ClickHouse dari aplikasi lain** (DBeaver, DataGrip, Excel ODBC, ...): host `127.0.0.1`, **port `8124`**,
protokol **HTTP**, database `sps_engine`, user & password dari `-Lihat`. Port `8123` (di dalam Docker) dan `9000`
(protokol native) tidak dibuka; hanya bisa dari komputer server itu sendiri. Lewat baris perintah:
`docker exec -it sps_engine clickhouse-client --user sps --password`.

## Bila gagal

| Masalah | Penyelesaian |
|---|---|
| Jendela langsung tertutup / skrip diblokir antivirus atau kebijakan kantor | buka **Windows PowerShell** di folder ALDx, jalankan baris PowerShell di atas |
| *"powershell is not recognized"* | buka jendela **Windows PowerShell** langsung (bukan Command Prompt) |
| *"ALDx belum menyala"* | jalankan `scripts\start.ps1`, tunggu selesai, ulangi |
| Login akun ALDx tetap ditolak | pastikan email sama persis; skrip dijalankan di server yang benar (bukan salinan lain) |
| Darurat tanpa skrip (akun ALDx) | `docker compose exec superset superset fab reset-password --username <email> --password <PasswordBaru>` (password tercatat di riwayat terminal; ganti lagi dari menu profil) |

Rincian: [docs/14 §4](../docs/14-akun-dan-akses.md) · [docs/19 Runbook & FAQ admin](../docs/19-runbook-faq-admin.md).
