"""Membuat ALDx-presentasi.pptx (urut per level akses). Jalankan dari akar proyek:
python docs/bahan-ajar/presentasi/buat_presentasi.py   (butuh: pip install python-pptx)"""
from pptx import Presentation
from pptx.util import Inches as I, Pt
from pptx.dml.color import RGBColor as C
from pptx.enum.shapes import MSO_SHAPE

TINTA, AKSEN, ABU, PUTIH, LATAR = C(0x14,0x1B,0x2D), C(0xD6,0x1F,0x69), C(0x5B,0x64,0x75), C(0xFF,0xFF,0xFF), C(0xF4,0xF5,0xF8)
p = Presentation(); p.slide_width, p.slide_height = I(13.333), I(7.5)

def kotak(s, x, y, w, h, isi, warna=LATAR):
    k = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, I(x), I(y), I(w), I(h))
    k.fill.solid(); k.fill.fore_color.rgb = warna; k.line.fill.background(); k.shadow.inherit = False
    return k

def teks(s, x, y, w, h, baris, ukuran=20, warna=TINTA, tebal=False):
    f = s.shapes.add_textbox(I(x), I(y), I(w), I(h)).text_frame; f.word_wrap = True
    for i, t in enumerate(baris if isinstance(baris, list) else [baris]):
        par = f.paragraphs[0] if i == 0 else f.add_paragraph()
        par.text = t; par.space_after = Pt(10); par.font.size = Pt(ukuran); par.font.bold = tebal; par.font.color.rgb = warna

def slide(judul, catatan):
    s = p.slides.add_slide(p.slide_layouts[6])
    kotak(s, 0.6, 0.55, 0.12, 0.8, "", AKSEN); teks(s, 0.9, 0.55, 11.8, 0.9, judul, 32, tebal=True)
    s.notes_slide.notes_text_frame.text = catatan
    return s

def kartu(judul, butir, catatan):
    s = slide(judul, catatan); n = len(butir); w = (12.1 - 0.25*(n-1)) / n
    for i, (j, isi) in enumerate(butir):
        x = 0.6 + i*(w+0.25)
        kotak(s, x, 1.9, w, 4.6, ""); kotak(s, x, 1.9, w, 0.08, "", AKSEN)
        teks(s, x+0.2, 2.2, w-0.4, 0.9, j, 22, tebal=True); teks(s, x+0.2, 3.2, w-0.4, 3.2, isi, 17, ABU)

def tabel(judul, data, lebar, catatan):
    s = slide(judul, catatan)
    t = s.shapes.add_table(len(data), len(data[0]), I(0.6), I(1.8), I(sum(lebar)), I(0.55*len(data))).table
    for j, w in enumerate(lebar): t.columns[j].width = I(w)
    for i, r in enumerate(data):
        for j, v in enumerate(r):
            sel = t.cell(i, j); sel.text = v; sel.fill.solid(); sel.fill.fore_color.rgb = TINTA if i == 0 else (LATAR if i % 2 else PUTIH)
            f = sel.text_frame.paragraphs[0].font; f.size = Pt(17); f.color.rgb = PUTIH if i == 0 else TINTA


def bagian(no, nama, siapa):
    s = p.slides.add_slide(p.slide_layouts[6]); kotak(s, 0, 0, 13.333, 7.5, "", TINTA); kotak(s, 0.9, 2.6, 0.15, 1.8, "", AKSEN)
    teks(s, 1.3, 2.5, 11, 0.9, f"Level {no} · {nama}", 44, PUTIH, True); teks(s, 1.3, 3.6, 11, 0.6, siapa, 22, PUTIH)
    s.notes_slide.notes_text_frame.text = f"Modul: docs/tutorial dan docs/bahan-ajar, level {no}."

def isi_level(no, nama, siapa, butir, latihan, data):
    bagian(no, nama, siapa)
    kartu(f"Level {no}: yang bisa dilakukan", butir, "Demo singkat tiap kartu.")
    tabel(f"Level {no}: latihan dan contoh data", [["Latihan", "Hasil yang diharapkan"]] + latihan + [["Akun dan data", data]],
          [5.6, 6.5], "Kunci lengkap ada di modul ajar.")
s = p.slides.add_slide(p.slide_layouts[6]); kotak(s, 0, 0, 13.333, 7.5, "", TINTA); kotak(s, 0.9, 2.2, 0.15, 2.4, "", AKSEN)
teks(s, 1.3, 2.1, 11, 1.2, "ALDx", 66, PUTIH, True); teks(s, 1.3, 3.4, 11, 0.8, "Data beredar di dalam. Keluar perlu izin.", 30, PUTIH)
teks(s, 1.3, 4.3, 11, 0.5, "Analisis data bersama di server kantor, dengan aplikasi laptop ALDs", 18, C(0xC9,0xCE,0xD8))
s.notes_slide.notes_text_frame.text = "Buka dengan pertanyaan: berapa salinan Excel data penjualan yang beredar di email kantor saat ini?"

kartu("Masalah yang dijawab", [("Salinan di mana-mana", "Berkas dikirim lewat email dan chat; tidak ada yang tahu siapa memegang apa."),
    ("Angka tidak sama", "Tiap orang menghitung sendiri dari salinan berbeda."), ("Data sensitif bocor", "Sekali diunduh, tidak bisa ditarik kembali.")],
    "Minta satu contoh nyata dari peserta.")
kartu("Gagasannya: satu tempat bersama", [("Lihat", "Dashboard dan chart mengikuti hak tiap orang."), ("Olah", "Studio Visual, Kueri Visual, SQL Lab, Lab ML."),
    ("Bagikan", "Tautan, komentar, rating, tampilan layar penuh."), ("Jaga", "RLS, izin unduh, jejak audit.")], "Empat kata ini dipakai lagi di penutup.")
tabel("Dari data sampai keputusan", [["Langkah", "Di ALDx", "Siapa"], ["1. Masukkan data", "Hubungkan data, unggah berkas, ekstrak", "Admin, Penyusun Data"],
    ["2. Susun", "Studio Visual, chart, peta, ramalan", "semua pengguna"], ["3. Rangkai", "Dashboard, filter, tab, Story", "semua pengguna"],
    ["4. Sajikan", "Portal, layar penuh, langganan", "semua pengguna"], ["5. Awasi", "Jejak audit, Kesehatan kueri", "Admin"]], [2.8, 6.0, 3.3],
    "Demo singkat: buka satu dashboard latihan.")
tabel("Peran", [["Peran", "Boleh"], ["Pengguna", "melihat, mengolah, membuat, membagikan, menayangkan"], ["Analis", "+ SQL Lab dan Kueri Visual"],
    ["Penyusun Data", "+ membuat dataset dari tabel mana pun"], ["Pengatur Data", "memberi izin unduh; menentukan siapa melihat data unggahan"],
    ["Admin / Superadmin", "mengelola server; boleh menyunting semua"]], [3.2, 8.9], "Peran lama bawaan sudah diganti; hak lama dipindahkan otomatis.")

isi_level(1, "Pengguna", "Semua orang", [("Lihat", "Dashboard, filter, telusuri, tampilan tersimpan."), ("Bagikan", "Tautan, komentar, rating."), ("Minta", "Izin unduh bila perlu membawa keluar.")],
    [["Saring Kategori = Elektronik lalu simpan tampilan", "angka sesuai kunci, tampilan tersimpan"], ["Ajukan izin unduh", "status menunggu"]], "latih_pengguna · dashboard Latihan")
kartu("RLS: satu dashboard, angka sesuai orangnya", [("Kantor pusat", "Melihat seluruh cabang: total ±667 miliar (data latihan)."),
    ("Cabang Bandung", "Dashboard yang sama, hanya baris Cabang Bandung."), ("Berlaku juga di", "Studio, SQL Lab, berkas yang diunduh, dan data yang diambil ALDs.")],
    "Demo: Lihat sebagai...")
isi_level(2, "Analis", "Pembuat laporan", [("Susun", "Studio Visual, peta, ramalan, dashboard."), ("Kueri", "Kueri Visual dan SQL Lab."), ("ALDs", "Menyusun di laptop, unggah, ambil data.")],
    [["Dashboard 4 chart, satu ramalan, satu filter", "semua chart tampil, filter bekerja"], ["Unggah dari ALDs", "data muncul, hanya pemilik dan Admin"]], "latih_analis · latihan_penjualan_harian, contoh-target-cabang.csv")
kartu("ALDs: menyusun di laptop", [("Sambungkan", "Ajukan dari ALDs; Admin memilih akun ALDx dan menyetujui."),
    ("Kirim", "Data, chart, dan dashboard diunggah sebagai akun itu."), ("Ambil", "Tombol Dari ALDx: perlu izin unduh; RLS berlaku.")],
    "Alamat server wajib https (http hanya localhost).")
kartu("Penjagaan data di ALDs", [("Tidak disimpan", "Proyek menyimpan rujukan; data diambil lagi dan izin diperiksa lagi."),
    ("Tidak diekspor", "Proyek berisi data ALDx tidak bisa ditulis ke CSV, gambar, atau .aldx."), ("Tidak ke AI luar", "Contoh baris tidak dikirim ke model cloud.")],
    "Saat dipakai, data ada di memori laptop.")
isi_level(3, "Pengatur Data", "Petugas hak akses data", [("Putuskan", "Setujui atau tolak, pilih masa berlaku."), ("Cabut", "Kapan saja; berlaku untuk unduhan berikutnya."), ("Bagikan", "Role mana yang melihat data unggahan.")],
    [["Setujui 1 hari, lalu cabut", "CSV bisa lalu tidak bisa"], ["Bagikan data gaji fiktif ke role yang benar", "akun lain tetap ditolak"]], "latih_pengatur · contoh-gaji-fiktif.csv")
tabel("Izin unduh", [["Jenis izin", "Mencakup"], ["Data", "CSV, Excel, salin tabel, hasil ML, langganan/peringatan, ambil data ke ALDs"],
    ["Tampilan", "gambar, PDF, PowerPoint, berkas .ald / .aldx"], ["Berkas .aldx berisi data", "perlu keduanya"]], [3.6, 8.5],
    "Minta > disetujui 1/7/30 hari atau tanpa batas > bisa dicabut. Pengatur Data tidak bisa memberi izin ke dirinya sendiri.")
isi_level(4, "Admin data", "Penyusun Data dan Admin", [("Sambungkan", "Tambah, ubah, hapus koneksi di satu formulir."), ("Siapkan", "Dataset, persiapan data, ekstrak."), ("Batasi", "RLS per cabang, Lihat sebagai.")],
    [["Hubungkan Contoh sumber, buat dataset gabungan", "dataset siap dibuat chart"], ["Aturan RLS per role", "cabang A tidak melihat cabang B"]], "latih_data · Contoh sumber, contoh-target-toko.xlsx, set penerbangan")
isi_level(5, "Admin server", "Tim TI", [("Pasang", "Installer, Docker, atau manual di Ubuntu."), ("Rawat", "Cadangan, pulihkan, perbarui, pantau."), ("Amankan", "HTTPS, sambungan ALDs, jejak audit.")],
    [["Cadangkan, hapus objek, pulihkan", "objek kembali"], ["Setujui sambungan ALDs, tunjuk Pengatur Data", "keduanya tercatat di audit"]], "akun Admin di server uji · set penerbangan besar")
tabel("Pemasangan", [["Cara", "Untuk", "Catatan"], ["Installer Windows", "uji coba, kantor kecil", "perlu Docker Desktop"],
    ["Docker Compose", "server", "cara yang diuji"], ["Manual di Ubuntu", "kantor tanpa Docker", "panduan 46; diuji di Ubuntu kosong"]], [3.4, 3.6, 5.1],
    "Sebelum produksi: HTTPS, cadangan terjadwal, ganti semua sandi bawaan.")
kartu("Rencana mulai", [("Minggu 1", "Pasang, sambungkan satu sumber data, tunjuk Pengatur Data."),
    ("Minggu 2", "Pelatihan; pindahkan 2-3 laporan rutin."), ("Bulan 1", "Tinjau jejak audit dan izin yang masih aktif.")], "Tutup dengan meminta peserta memilih satu laporan untuk dipindahkan.")
kartu("Yang TIDAK bisa dijamin", [("Layar", "Masih bisa difoto atau disalin tangan."), ("Berkas lama", "Yang sudah diunduh tidak ikut tercabut."),
    ("Data lokal sendiri", "Data yang dimuat pengguna sendiri di laptop tidak diatur server.")], "Sampaikan jujur: ini mengurangi kebocoran, bukan menghapus kebutuhan aturan kantor.")
p.save("docs/bahan-ajar/presentasi/ALDx-presentasi.pptx")
print(len(p.slides), "slide")
