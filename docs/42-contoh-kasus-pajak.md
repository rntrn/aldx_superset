# Contoh kasus perpajakan (data fiktif)

Latihan analisis dari sudut pandang fiskus. **Semua data rekaan**: NPWP diawali `99`, nama memuat kata "Dummy" atau
"Contoh". Tidak ada data wajib pajak sungguhan.

## Memuat

```powershell
powershell -ExecutionPolicy Bypass -File scripts\data-latihan.ps1 -Pajak
```

Membuat database `pajak_contoh` (terpisah dari metadata ALDx, skema `pajak`, sekitar 10,7 juta baris, 1,5 GB) dan koneksi
**Contoh Pajak (PostgreSQL)** yang hanya bisa membaca. Aman diulang: isinya dibuat ulang. Installer tidak memuatnya
otomatis. Dataset terbuka untuk role Pengguna dan Penyusun Data, jadi jangan dimuat di server produksi.

## Tabel

| Tabel | Isi | Kunci penghubung |
|---|---|---|
| `wajib_pajak` | 200 ribu WP | `id_wp`, `kd_kpp`, `kd_klu` |
| `kpp`, `klu`, `jenis_pajak` | referensi | `kd_kpp`, `kd_klu`, `kd_jenis` |
| `faktur_pajak` | 3 juta faktur 2022-2025 | `id_penjual`, `id_pembeli` -> `wajib_pajak.id_wp` |
| `spt_masa_ppn` | SPT Masa PPN bulanan | `id_wp`, `masa` |
| `spt_tahunan` | SPT Tahunan | `id_wp`, `tahun_pajak` |
| `setoran` | setoran pajak | `id_wp`, `kd_jenis`, `masa_pajak` |
| `sp2dk`, `pemeriksaan`, `ketetapan` | tindakan pengawasan | `id_wp` |
| `rekon_ppn` | DPP faktur dibanding DPP SPT per PKP per bulan | `id_wp`, `masa` |
| `kepatuhan_wp` | ringkasan per WP per tahun, sudah gabung referensi | `id_wp`, `tahun` |

Chart di ALDx memakai satu dataset. Untuk analisis lintas tabel pakai `kepatuhan_wp` atau `rekon_ppn`, atau gabungkan
sendiri di SQL Lab lalu simpan sebagai dataset.

## Soal latihan

1. PKP mana yang melaporkan DPP jauh di bawah fakturnya? (`rekon_ppn`, `hasil_rekon = 'Kurang lapor'`)
2. Adakah PKP baru terdaftar yang menerbitkan faktur besar tanpa pernah setor PPN? Siapa pembeli fakturnya?
3. Sektor dan Kanwil mana yang paling banyak terlambat atau tidak lapor SPT Tahunan?
4. Tunggakan terbesar ada di KPP mana, dan berapa yang sudah masuk penagihan aktif?
5. Berapa nilai potensi SP2DK yang belum selesai, per dasar penerbitan?

## Kunci jawaban (untuk pengajar)

- Kurang lapor: WP dengan `id_wp % 485 = 95` hanya melaporkan 35-65% DPP fakturnya.
- Penerbit bermasalah: WP dengan `id_wp % 1000 = 5` (terdaftar 2025), faktur sejak Mei 2025, tanpa setoran.
