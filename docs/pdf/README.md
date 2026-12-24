# docs/pdf — versi PDF siap cetak / kirim

| Berkas | Isi |
|---|---|
| **`sebar/0-tutorial-bergambar.pdf`** | **tutorial bergambar singkat**, untuk siapa saja |
| **`sebar/5-fitur-baru.pdf`** | berbagi, Milik Saya, login cepat, Lab ML |
| **`sebar/1-rute-pemakaian.pdf`** | **untuk disebarkan**: rute dari nol sampai jadi |
| **`sebar/2-panduan-pengguna.pdf`** | **untuk pengguna**: rute + tutorial membaca dan membuat dashboard |
| **`sebar/3-panduan-installer.pdf`** | **untuk pemasang/TI**: pasang, perbarui, setel, atasi masalah |
| **`sebar/4-panduan-programmer.pdf`** | **untuk programmer**: susunan sistem, siklus kerja, pekerjaan terbuka |
| `manual-lengkap.pdf` | README + CARA-PASANG + dokumen teknis 00–34 dalam satu berkas (sampul, daftar isi, bookmark) |
| `dokumen/33-peta-menu-per-level.pdf` | **peta semua menu**: untuk siapa, fungsinya, belajarnya di mana (cocok dicetak) |
| `dokumen/NN-*.pdf` | setiap dokumen teknis terpisah |
| `dokumen/28-sambungkan-asisten-ai.pdf` | **menyambungkan Asisten AI**: lokal, cloud gratis, cloud berbayar (satu pintu) |
| `dokumen/20-model-ai-lokal.pdf` | **panduan memasang model AI lokal** (Ollama / LM Studio); dibuka dari installer halaman *Asisten AI* |
| `tutorial-semua-level.pdf` | tutorial bergambar level 1–5 |
| `bahan-ajar-lengkap.pdf` | alur pelatihan + bahan ajar level 1–5 + modul runbook admin |
| `per-level/bahan-ajar-alur-pelatihan.pdf` | **alur pelatihan**: kalender, penilaian, matriks menu × sesi, tindak lanjut |
| `per-level/*.pdf` | tutorial & bahan ajar per level (untuk dibagikan ke peserta/pengajar) |
| `pengujian-uat.pdf` | panduan pengujian + 172 skenario UAT (isian tetap di `../pengujian/lembar-uji.xlsx`) |
| `kartu-runbook-admin.pdf` | runbook & FAQ admin (cetak §7 sebagai kartu perintah) |
| `presentasi-sosialisasi.pdf` | presentasi urut per level, 27 slide (PDF dari `bahan-ajar/presentasi/ALDx-presentasi.pptx`) |

Sumber tetap berkas Markdown di `docs\`. Setelah dokumen diubah, buat ulang PDF dengan
[`buat_pdf.py`](buat_pdf.py) (pengembang; butuh Python 3.10+):

```
pip install markdown pypdf playwright
playwright install chromium
python docs/pdf/buat_pdf.py                    # semua PDF (±1 menit)
python docs/pdf/buat_pdf.py --hanya dokumen    # satu kelompok: dokumen | manual | tutorial | bahan-ajar | uji | runbook
```

Daftar PDF yang dibuat ada di fungsi `daftar_berkas()`; gaya (huruf, warna, tabel) di `GAYA`.
Blok kode yang lebar otomatis diperkecil agar diagram tidak terpotong. `presentasi-sosialisasi.pdf`
tidak dibuat skrip ini: ekspor dari PowerPoint sesudah menjalankan `bahan-ajar/presentasi/buat_presentasi.py`.
