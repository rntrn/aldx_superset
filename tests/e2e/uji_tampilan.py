"""Uji tampilan ALDx (end-to-end) dengan Playwright: membuka halaman seperti pengguna dan memeriksa hasilnya.

Menangkap regresi yang tidak terlihat oleh sps_uji.py (uji API/modul), terutama setelah Superset dinaikkan versinya:
menu, Studio, dashboard (termasuk sisipan klik kanan & bilah atas ALDx), Panduan, dan galat JavaScript.

Pakai:
    pip install playwright && python -m playwright install chromium
    ALDX_URL=http://localhost:8088 ALDX_USER=admin ALDX_PASSWORD=... python tests/e2e/uji_tampilan.py
    (opsional) ALDX_CHROMIUM=/jalur/chrome   memakai Chromium yang sudah terpasang

Keluar 0 = semua lulus. Tangkapan layar tiap uji: tests/e2e/hasil/<nama>.png (diunggah CI sebagai artefak).
Menambah uji: tulis fungsi `uji_<nama>(hal)` di bawah; `periksa(syarat, pesan)` menggagalkan uji.
"""

from __future__ import annotations

import os
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import Frame, Page, sync_playwright

URL = os.environ.get("ALDX_URL", "http://localhost:8088").rstrip("/")
PENGGUNA, SANDI = os.environ.get("ALDX_USER", "admin"), os.environ.get("ALDX_PASSWORD", "")
HASIL = Path(__file__).with_name("hasil")
TUNGGU_MS = 30000


class Gagal(AssertionError):
    pass


def periksa(syarat: bool, pesan: str) -> None:
    if not syarat:
        raise Gagal(pesan)


def bingkai(hal: Page, bagian: str) -> Frame:
    """Halaman ALDx tampil di dalam bingkai cangkang (/app/?p=...): cari frame yang alamatnya memuat `bagian`."""
    batas = time.monotonic() + TUNGGU_MS / 1000
    while time.monotonic() < batas:
        for f in hal.frames:
            if bagian in f.url:
                return f
        hal.wait_for_timeout(300)
    raise Gagal(f"bingkai {bagian} tidak terbuka")


# --- Uji -----------------------------------------------------------------------------------------
def uji_login_dan_beranda(hal: Page) -> str:
    hal.goto(f"{URL}/login/")
    kaki = hal.inner_text(".kaki")
    periksa(re.search(r"v\d{4}\.\d{2}\.\d{2}", kaki) is not None, f"versi tidak tampil di kaki login: {kaki!r}")
    hal.fill("#username", PENGGUNA); hal.fill("#password", SANDI); hal.click("#tombol")
    hal.wait_for_url(re.compile(r"/app/"), timeout=TUNGGU_MS)
    hal.wait_for_selector("#versiBeranda a", timeout=TUNGGU_MS)
    href = hal.get_attribute("#versiBeranda a", "href") or ""
    periksa("/releases/tag/v" in href, f"versi Beranda tidak menaut ke rilis: {href}")
    menu = hal.locator(".nav a").count()
    if hal.evaluate("document.body.classList.contains('rel')"):                  # rel 6 tujuan: Admin melihat semuanya
        periksa(menu >= 6, f"rel tujuan terlalu sedikit: {menu}")
        hal.click('.nav a[data-tujuan="data"]')
        hal.wait_for_selector("#tabTujuan:not([hidden]) a", timeout=TUNGGU_MS)
        periksa(hal.locator("#tabTujuan a").count() >= 3, "tab tujuan Data terlalu sedikit")
        hal.goto(f"{URL}/app/")
        hal.wait_for_selector("#versiBeranda a", timeout=TUNGGU_MS)
    else:
        periksa(menu >= 15, f"menu terlalu sedikit: {menu}")
    return f"{menu} menu; versi menaut {href.rsplit('/', 1)[-1]}"


def uji_studio(hal: Page) -> str:
    hal.goto(f"{URL}/studio/")
    f = bingkai(hal, "/studio/")
    f.wait_for_selector("#daftarDimensi, .daftarBidang, #pilihTanda", timeout=TUNGGU_MS)
    f.select_option("#pilihTanda", "tabel", force=True)   # seleksi asli disembunyikan; popover memakainya
    f.wait_for_timeout(500)
    periksa(f.is_visible("#barisAmbang"), "baris Ambang tidak tampil untuk Tabel")
    f.select_option("#pilihTanda", "garis", force=True)
    f.wait_for_timeout(500)
    periksa(not f.is_visible("#barisAmbang"), "baris Ambang tampil untuk Garis")
    jenis = f.locator("#pilihTanda option").count()
    periksa(jenis >= 20, f"jenis chart di Studio terlalu sedikit: {jenis}")
    return f"{jenis} pilihan jenis; Ambang hanya untuk Angka/Tabel"


def uji_dashboard(hal: Page) -> str:
    hal.goto(f"{URL}/superset/dashboard/latihan-wilayah/")
    f = bingkai(hal, "/superset/dashboard/")
    f.wait_for_selector(".dashboard-component-chart-holder", timeout=TUNGGU_MS)
    f.wait_for_timeout(8000)                                  # chart memuat data
    chart = f.locator(".dashboard-component-chart-holder").count()
    galat = f.locator(".dashboard-component-chart-holder .alert-danger, [data-test='alert-error']").count()
    periksa(chart >= 3, f"chart dashboard terlalu sedikit: {chart}")
    periksa(galat == 0, f"{galat} chart menampilkan galat")
    periksa(hal.locator(".chip-segar").is_visible(), "label kesegaran data tidak tampil")
    periksa(hal.locator("#bukaTelusur").is_visible(), "tombol Telusuri tidak tampil di dashboard")
    return f"{chart} chart tanpa galat; kesegaran & Telusuri tampil"


def uji_panduan(hal: Page) -> str:
    hal.goto(f"{URL}/panduan/32-peta-fitur")
    f = bingkai(hal, "/panduan/")
    teks = f.inner_text("body")
    periksa("Peta Fitur" in teks, "bab 32 tidak tampil")
    periksa(re.search(r"Tableau|Power ?BI|Looker", teks) is None, "panduan masih menyebut merek lain")
    return "bab 32 tampil, bebas merek lain"


def uji_pusat_kendali(hal: Page) -> str:
    hal.goto(f"{URL}/pusat-kendali/")
    f = bingkai(hal, "/pusat-kendali/")
    f.wait_for_load_state("networkidle")
    teks = f.inner_text("body")
    periksa("superset" in teks.lower() or "Status" in teks, "Pusat Kendali kosong")
    return "Pusat Kendali terbuka"


HALAMAN_VISUAL = {"beranda": "/app/", "studio": "/app/?p=%2Fstudio%2F", "dashboard": "/app/?p=%2Fsuperset%2Fdashboard%2Flatihan-wilayah%2F",
                  "daftar-dashboard": "/app/?p=%2Fsuperset%2Fdashboard%2Flist%2F", "panduan": "/panduan/32-peta-fitur", "pusat-kendali": "/pusat-kendali/"}


def uji_visual(hal: Page) -> str:
    """PK 1.14: 6 halaman x terang/gelap. Tangkapan layar masuk artefak (hasil/visual-*.png) untuk ditinjau mata;
    yang diperiksa otomatis: tema cangkang benar-benar berganti dan tidak ada halaman yang meluap ke samping."""
    ringkas = []
    for nama, alamat in HALAMAN_VISUAL.items():
        hal.goto(f"{URL}{alamat}")
        hal.wait_for_timeout(2500)
        warna = {}
        for tema in ("terang", "gelap"):
            hal.evaluate("t => { try { localStorage.setItem('sps_tema', t); } catch (e) {} document.documentElement.dataset.tema = t; }", tema)
            hal.wait_for_timeout(400)
            warna[tema] = hal.evaluate("getComputedStyle(document.body).backgroundColor")
            meluap = hal.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            periksa(meluap <= 2, f"{nama} ({tema}) meluap ke samping {meluap}px")
            hal.screenshot(path=str(HASIL / f"visual-{nama}-{tema}.png"))
        if alamat.startswith("/app/"):                                   # halaman di luar cangkang punya tema sendiri
            periksa(warna["terang"] != warna["gelap"], f"{nama}: tema gelap tidak mengubah latar ({warna['terang']})")
        ringkas.append(nama)
    hal.evaluate("() => { try { localStorage.removeItem('sps_tema'); } catch (e) {} document.documentElement.dataset.tema = 'terang'; }")
    return f"{len(ringkas)} halaman x 2 tema, tanpa luapan; tangkapan di hasil/visual-*.png"


def uji_studio_bebas(hal: Page) -> str:
    """Studio Bebas: template, tambah objek, seret, ubah ukuran, ganti tema, simpan, muat ulang."""
    catatan: list[str] = []
    hal.on("console", lambda m: catatan.append(f"console.{m.type}: {m.text[:200]}") if m.type in ("error", "warning") else None)
    hal.on("pageerror", lambda e: catatan.append(f"pageerror: {str(e)[:200]}"))
    hal.on("response", lambda r: catatan.append(f"{r.status} {r.url[-70:]}") if "/studio-bebas/" in r.url and r.status != 200 or "/studio-bebas/api/" in r.url else None)
    hal.goto(f"{URL}/studio-bebas/")                 # dibuka di dalam cangkang /app/: semua aksi lewat bingkainya
    g = bingkai(hal, "/studio-bebas/")
    try:
        g.wait_for_selector("#panggung .ob", timeout=TUNGGU_MS)
    except Exception as exc:  # noqa: BLE001 - jelaskan keadaan halaman di log CI
        def ambil(js: str) -> str:
            try:
                return str(g.evaluate(js))[:300]
            except Exception as e2:  # noqa: BLE001
                return f"(gagal: {str(e2)[:80]})"
        raise Gagal("objek kanvas tidak muncul: " + str(exc).splitlines()[0] + " | bingkai=" + g.url[-60:]
                    + " | panggung=" + ambil("document.querySelector('#panggung')?.innerHTML.slice(0,300)")
                    + " | ukuran=" + ambil("(() => { const p = document.querySelector('#panggung'); const o = document.querySelector('#panggung .ob'); return JSON.stringify([p && p.clientWidth, o && o.getBoundingClientRect().toJSON()]); })()")
                    + " | teks=" + ambil("document.body.innerText")
                    + " | catatan=" + "; ".join(catatan[-12:])) from None
    awal = g.locator("#panggung .ob").count()
    periksa(awal >= 6, f"template Laporan Bersih terlalu sedikit objek: {awal}")
    for k in ("laporan", "esai", "peta", "poster"):
        periksa(g.locator(f'#daftarTemplat [data-k="{k}"]').count() == 1, f"template {k} tidak ada")
    g.click('#daftarTemplat [data-k="peta"]')
    g.wait_for_function("() => document.querySelector('#daftarTemplat [data-k=peta]').getAttribute('aria-pressed') === 'true'")
    g.click('#daftarTambah [data-jenis="kpi"]')
    periksa(g.locator("#panggung .ob").count() == 7, "tambah objek KPI gagal")
    ob = g.locator("#panggung .ob.pilihan")
    periksa(ob.count() == 1, "objek baru tidak terpilih")
    kotak = ob.bounding_box()
    hal.mouse.move(kotak["x"] + 20, kotak["y"] + 20)
    hal.mouse.down(); hal.mouse.move(kotak["x"] + 120, kotak["y"] + 90, steps=6); hal.mouse.up()
    geser = g.locator("#panggung .ob.pilihan").bounding_box()
    periksa(geser["x"] - kotak["x"] > 60 and geser["y"] - kotak["y"] > 40, f"seret tidak memindahkan objek: {kotak} -> {geser}")
    hal.mouse.move(geser["x"] + geser["width"] - 8, geser["y"] + geser["height"] - 8)
    hal.mouse.down(); hal.mouse.move(geser["x"] + geser["width"] + 60, geser["y"] + geser["height"] + 40, steps=6); hal.mouse.up()
    besar = g.locator("#panggung .ob.pilihan").bounding_box()
    periksa(besar["width"] > geser["width"] + 30, f"tarik sudut tidak mengubah ukuran: {geser['width']} -> {besar['width']}")
    g.click('#daftarSuasana [data-k="arkade"]'); g.click('#daftarVarian [data-k="gelap"]')
    periksa("0, 0, 0" not in (g.evaluate("getComputedStyle(document.querySelector('#panggung')).backgroundColor") or ""), "tema tidak berubah")
    g.fill("#nama", "Uji tampilan Studio Bebas"); g.press("#nama", "Tab")
    g.click("#simpan")
    g.wait_for_function("() => document.querySelector('#status').textContent === 'Tersimpan'", timeout=TUNGGU_MS)
    id_ = g.evaluate("() => window.StudioBebas.S.id")
    periksa(id_, "kanvas tidak mendapat id setelah simpan")
    hal.goto(f"{URL}/app/?p=%2Fstudio-bebas%2F%3Fkanvas%3D{id_}")
    g = bingkai(hal, f"kanvas={id_}")
    g.wait_for_selector("#panggung .ob", timeout=TUNGGU_MS)
    periksa(g.locator("#panggung .ob").count() == 7, "kanvas yang dimuat ulang tidak sama")
    periksa(g.input_value("#nama") == "Uji tampilan Studio Bebas", "nama kanvas tidak kembali")
    g.click("#panggung .ob >> nth=0"); g.click("#hapusObjek")
    periksa(g.locator("#panggung .ob").count() == 6, "hapus objek gagal")
    csrf = g.evaluate("document.body.dataset.csrf")
    g.evaluate("([id, c]) => fetch(`/studio-bebas/api/kanvas/${id}/hapus`, {method: 'POST', headers: {'X-CSRFToken': c, 'Content-Type': 'application/json'}, body: '{}'})", [id_, csrf])
    return f"template, tambah, seret, ubah ukuran, tema, simpan & muat (id {id_}), hapus"


def uji_studio_bebas_variabel_ai(hal: Page) -> str:
    """Studio Bebas paket 2: klik kartu/batang mengubah judul, KPI & narasi (variabel hidup); AI Direktur Kreatif
    mengusulkan tema (model bila ada, kata kunci bila tidak), diterapkan sekali klik & bisa diurungkan."""
    catatan: list[str] = []
    hal.on("pageerror", lambda e: catatan.append(f"pageerror: {str(e)[:200]}"))
    hal.on("dialog", lambda d: d.accept())                         # konfirmasi "ganti isi kanvas" saat ganti template
    hal.goto(f"{URL}/studio-bebas/")
    g = bingkai(hal, "/studio-bebas/")
    g.wait_for_selector("#panggung .ob", timeout=TUNGGU_MS)
    g.click('#daftarTemplat [data-k="poster"]')
    g.wait_for_selector("#panggung .kartu-var", timeout=TUNGGU_MS)
    periksa(g.locator("#panggung .kartu-var").count() == 5, "kartu wilayah (filter terikat) tidak tampil di template Poster")
    judul = lambda: g.locator("#panggung .ob >> nth=0").inner_text().upper()  # noqa: E731
    periksa("JAWA" in judul(), f"judul awal tidak memuat wilayah aktif: {judul()}")
    g.locator("#panggung .kartu-var >> nth=4").click()
    periksa("TIMUR" in judul(), f"klik kartu tidak mengubah judul: {judul()}")
    teks = g.locator("#panggung").inner_text()
    periksa("Rp 0,8 M" in teks and "tumbuh 21%" in teks, "KPI/narasi tidak ikut berubah ke Timur")
    g.locator("#panggung .baris-var >> nth=1").click()               # klik batang Sumatera
    periksa("SUMATERA" in judul() and "Rp 2,2 M" in g.locator("#panggung").inner_text(), "klik batang tidak mengubah variabel")
    g.click('#daftarTemplat [data-k="peta"]')
    g.wait_for_selector("#panggung .petak-wilayah", timeout=TUNGGU_MS)
    g.locator("#panggung .petak-wilayah >> nth=2").click()
    periksa("KALIMANTAN" in judul(), f"klik peta tidak mengubah judul: {judul()}")
    # AI Direktur Kreatif
    awal = g.evaluate("() => JSON.stringify(window.StudioBebas.S.k.tema)")
    g.fill("#cerita", "Penjualan hasil laut: tenang seperti laut dari pantai Jawa sampai Timur")
    g.click("#minta")
    g.wait_for_selector("#usulan [data-varian]", timeout=TUNGGU_MS)
    periksa(g.locator("#usulan [data-varian]").count() == 3, "usulan harus punya 3 varian (Gelap/Terang/Kontras)")
    periksa(g.locator("#infoDirektur").inner_text().strip() != "", "mode usulan (AI/kata kunci) tidak diberitahukan")
    kontras = g.evaluate("() => Object.values(window.StudioBebas.S.usul.varian).map(v => v.kontras_min)")
    periksa(all(k >= 4.5 for k in kontras), f"kontras usulan < 4,5:1: {kontras}")
    g.locator('#usulan [data-varian="kontras"] button').click()           # tema bawaan template bisa sama dengan Gelap
    sesudah = g.evaluate("() => JSON.stringify(window.StudioBebas.S.k.tema)")
    periksa(sesudah != awal, "usulan tidak diterapkan")
    g.click("#urungTema")
    periksa(g.evaluate("() => JSON.stringify(window.StudioBebas.S.k.tema)") == awal, "urungkan tidak mengembalikan tema")
    periksa(not catatan, "galat JS: " + "; ".join(catatan[:3]))
    return "kartu/batang/peta mengubah judul-KPI-narasi; Direktur Kreatif: 3 varian, kontras >= 4,5, terapkan & urungkan"


def uji_alur_graf(hal: Page) -> str:
    """Fase 3 (PK 3.8 + 3.9): kanvas graf alur data v2 di Studio (di dalam bingkai /app/ dengan CSP bernonce): node, sambung dengan
    seret, validasi, hapus dengan Delete, Esc, pratinjau node lewat API sungguhan, panel profil kolom & saran AI (terima/tolak),
    simpan hasil lalu muat kembali grafnya."""
    hal.goto(f"{URL}/studio/?tab=prep")
    f = bingkai(hal, "/studio/")
    # Di cangkang /app/ tab internal Studio disembunyikan (nav.tab tidak kelihatan); ?tab=prep sudah mengaktifkan Persiapan data.
    f.wait_for_selector('#modeAlur button[data-mode="graf"]', timeout=TUNGGU_MS)
    f.click('#modeAlur button[data-mode="graf"]')
    f.wait_for_selector("#agDunia .agNode", timeout=TUNGGU_MS)
    jumlah = lambda: f.locator("#agDunia .agNode").count()  # noqa: E731
    periksa(jumlah() == 2, f"kanvas awal harus berisi sumber + hasil, ada {jumlah()}")
    periksa(f.get_attribute("#modeAlur button[data-mode='graf']", "aria-selected") == "true", "tab mode graf tidak ditandai terpilih (ARIA)")
    f.wait_for_selector("#agTabel table.data tr", timeout=TUNGGU_MS)       # pratinjau node terpilih (sumber) dari API sungguhan
    periksa("nama" in f.inner_text("#agValidasi").lower(), "validasi tidak meminta nama hasil")
    # + Bersihkan otomatis tersambung dari node terpilih (sumber)
    f.click('.agTambah[data-jenis="bersihkan"]')
    periksa(jumlah() == 3, "node Bersihkan tidak bertambah")
    periksa("belum tersambung" in f.inner_text("#agValidasi"), "node bersihkan yang menggantung tidak dilaporkan")
    # seret sisi: keluaran Bersihkan -> masukan Hasil (menggantikan sisi lama sumber -> hasil)
    asal = f.locator('#agDunia .agNode[data-id="b1"] .agPort.keluar').bounding_box()
    tujuan = f.locator('#agDunia .agNode[data-id="h1"] .agPort.masuk').bounding_box()
    hal.mouse.move(asal["x"] + asal["width"] / 2, asal["y"] + asal["height"] / 2)
    hal.mouse.down()
    hal.mouse.move(tujuan["x"] + 20, tujuan["y"] + 20, steps=8)
    hal.mouse.move(tujuan["x"] + tujuan["width"] / 2, tujuan["y"] + tujuan["height"] / 2, steps=4)
    hal.mouse.up()
    sisi = f.evaluate("() => JSON.stringify(window.alurGraf.G.graf.sisi)")
    periksa('"dari":"b1","ke":"h1"' in sisi and '"dari":"s1","ke":"h1"' not in sisi, f"seret sisi tidak menyambung b1 -> h1: {sisi}")
    periksa("belum tersambung" not in f.inner_text("#agValidasi"), "validasi masih mengeluh setelah node tersambung")
    # gabung dengan satu sisi saja: validasi jelas; Delete menghapus; Esc membatalkan pilihan
    f.click('.agTambah[data-jenis="gabung"]')
    f.wait_for_selector('#agValidasi li.galat', timeout=TUNGGU_MS)
    periksa("tepat 2 sisi masuk" in f.inner_text("#agValidasi"), "validasi gabung tanpa 2 sisi tidak tampil")
    f.focus('#agDunia .agNode[data-id="g1"]')
    hal.keyboard.press("Delete")
    periksa(jumlah() == 3, "Delete tidak menghapus node terpilih")
    f.click('#agDunia .agNode[data-id="b1"]')
    hal.keyboard.press("Escape")
    periksa(f.locator("#agDunia .agNode.pilih").count() == 0, "Escape tidak membatalkan pilihan node")
    # PK 3.9: panel profil kolom & saran AI di panel properti node terpilih
    f.click('#agDunia .agNode[data-id="s1"]')
    f.click('#agProps button:has-text("Tampilkan profil kolom")')
    f.wait_for_selector("#agProfilSaran .profil .pkartu", timeout=TUNGGU_MS)
    periksa(f.locator("#agProfilSaran .profil .pkartu").count() >= 1, "profil kolom (PK 3.9) tidak menampilkan kartu kolom")
    f.click('#agDunia .agNode[data-id="b1"]')
    f.click('#agProps button:has-text("Minta saran AI")')
    f.wait_for_selector("#agProfilSaran .agSaranItem, #agProfilSaran p.ket", timeout=TUNGGU_MS)
    if f.locator("#agProfilSaran .agSaranItem").count():
        sebelum = f.evaluate("() => (window.alurGraf.G.graf.node.find(n => n.id === 'b1').langkah || []).length")
        jml_saran = f.locator("#agProfilSaran .agSaranItem").count()
        f.locator('#agProfilSaran .agSaranItem button:has-text("Terima")').first.click()
        sesudah = f.evaluate("() => (window.alurGraf.G.graf.node.find(n => n.id === 'b1').langkah || []).length")
        periksa(sesudah == sebelum + 1, f"Terima saran AI (PK 3.9) tidak menambah langkah bersihkan: {sebelum} -> {sesudah}")
        periksa(f.locator("#agProfilSaran .agSaranItem").count() == jml_saran - 1, "usulan yang diterima tidak hilang dari daftar")
    else:
        periksa(bool(f.inner_text("#agProfilSaran p.ket").strip()), "tanpa usulan AI, pesan jujur tidak ditampilkan")
    # simpan hasil, kosongkan, muat kembali dari dataset hasil
    nama = f"uji_kanvas_{int(time.time())}"
    f.click('#agDunia .agNode[data-id="h1"]')
    f.fill('#agProps [data-f="nama"]', nama)
    f.wait_for_selector("#agValidasi li.ok", timeout=TUNGGU_MS)
    f.click("#agSimpan")
    f.wait_for_selector(f'#agMuatPilih option:text-is("{nama}")', state="attached", timeout=TUNGGU_MS)
    f.click("#agBaru")
    periksa(jumlah() == 0, "Alur baru tidak mengosongkan kanvas")
    f.select_option("#agMuatPilih", label=nama)
    f.click("#agMuat")
    f.wait_for_selector("#agDunia .agNode", timeout=TUNGGU_MS)
    jenis = f.evaluate("() => window.alurGraf.G.graf.node.map(n => n.jenis).sort().join()")
    periksa(jenis == "bersihkan,hasil,sumber", f"graf yang dimuat tidak sama dengan yang disimpan: {jenis}")
    hal.screenshot(path=str(HASIL / "alur_graf.png"))
    return f"3 node tersambung dengan seret, validasi, Delete/Esc, pratinjau, profil kolom & saran AI, simpan '{nama}' & muat kembali"


def uji_status_node(hal: Page) -> str:
    """PK D: status eksekusi terakhir (titik warna di kartu node) -- abu (belum dipratinjau), hijau (pratinjau terakhir
    berhasil), merah (pratinjau terakhir gagal, mis. rumus kolom hitung merujuk kolom yang tidak ada)."""
    hal.goto(f"{URL}/studio/?tab=prep")
    f = bingkai(hal, "/studio/")
    f.wait_for_selector('#modeAlur button[data-mode="graf"]', timeout=TUNGGU_MS)
    f.click('#modeAlur button[data-mode="graf"]')
    f.wait_for_selector("#agDunia .agNode", timeout=TUNGGU_MS)
    # h1 belum pernah dipilih/dipratinjau -> titik "belum" (abu)
    periksa("belum" in (f.get_attribute('#agDunia .agNode[data-id="h1"] .agTitik', "class") or ""),
            "node yang belum dipratinjau seharusnya bertitik status 'belum'")
    # s1 otomatis terpilih saat kanvas dibuka -> pratinjau sungguhan berhasil -> titik hijau (ok)
    f.wait_for_selector('#agDunia .agNode[data-id="s1"] .agTitik.ok', timeout=TUNGGU_MS)
    # node Bersihkan baru dengan langkah "Kolom hitung" ber-rumus kolom asing -> server menolak (periksa_rumus) -> titik merah
    f.click('.agTambah[data-jenis="bersihkan"]')
    f.wait_for_selector('#agDunia .agNode[data-id="b1"]', timeout=TUNGGU_MS)
    f.select_option("#agTambahLs", "hitung")
    f.fill('#agLsIsi0 [data-f="nama"]', "x")
    f.fill('#agLsIsi0 [data-f="rumus"]', "kolom_yang_tidak_pernah_ada + 1")
    f.wait_for_selector('#agDunia .agNode[data-id="b1"] .agTitik.gagal', timeout=TUNGGU_MS)
    judul = (f.get_attribute('#agDunia .agNode[data-id="b1"] .agTitik', "title") or "").lower()
    periksa("tidak ada" in judul, f"tooltip titik 'gagal' tidak menjelaskan sebab galat server: {judul!r}")
    hal.screenshot(path=str(HASIL / "status_node.png"))
    return "titik status node: 'belum' sebelum dipratinjau, 'ok' (hijau) setelah pratinjau sungguhan berhasil, 'gagal' (merah) saat server menolak rumus"


def uji_zona_kanvas(hal: Page) -> str:
    """PK D: pengelompokan node jadi Zona di kanvas graf -- seret kotak memilih banyak node, "Kelompokkan jadi Zona"
    (nama+warna), melipat/membuka zona menyembunyikan/menampilkan anggotanya, menghapus zona tidak ikut menghapus node."""
    hal.goto(f"{URL}/studio/?tab=prep")
    f = bingkai(hal, "/studio/")
    f.wait_for_selector('#modeAlur button[data-mode="graf"]', timeout=TUNGGU_MS)
    f.click('#modeAlur button[data-mode="graf"]')
    f.wait_for_selector("#agDunia .agNode", timeout=TUNGGU_MS)
    f.click('.agTambah[data-jenis="bersihkan"]')            # s1 -> b1 (otomatis tersambung), masih ada h1 terpisah
    f.wait_for_selector('#agDunia .agNode[data-id="b1"]', timeout=TUNGGU_MS)
    f.click("#agRapikan")                                    # posisi s1/b1/h1 rapi & bisa diprediksi untuk seret kotak
    s1, b1 = f.locator('#agDunia .agNode[data-id="s1"]').bounding_box(), f.locator('#agDunia .agNode[data-id="b1"]').bounding_box()
    # seret kotak dari kanvas kosong meliputi s1 & b1 saja (bukan h1 yang lebih jauh ke kanan)
    hal.mouse.move(s1["x"] - 15, s1["y"] - 15)
    hal.mouse.down()
    hal.mouse.move(b1["x"] + b1["width"] / 2, b1["y"] + b1["height"] / 2, steps=4)
    hal.mouse.move(b1["x"] + b1["width"] + 15, b1["y"] + b1["height"] + 15, steps=4)
    hal.mouse.up()
    periksa(f.locator("#agDunia .agNode.banyak").count() == 2, "seret kotak tidak memilih tepat 2 node (s1 & b1)")
    periksa("2 node" in f.inner_text("#agBanyak"), "bilah seleksi banyak tidak menampilkan jumlah node terpilih")
    f.click("#agBanyakZona")
    f.wait_for_selector("#dlgZonaNama", timeout=TUNGGU_MS)
    f.fill("#dlgZonaNama", "Zona Uji")
    f.click("#dlgOk")
    f.wait_for_selector(".agZona[data-zona]", timeout=TUNGGU_MS)
    periksa(f.inner_text(".agZona .agZonaNama") == "Zona Uji", "nama zona tidak tampil di kanvas")
    sama = f.evaluate("() => { const g = window.alurGraf.G.graf; const z = g.node.find(n => n.id === 's1').zona_id; "
                       "return z && z === g.node.find(n => n.id === 'b1').zona_id && !g.node.find(n => n.id === 'h1').zona_id; }")
    periksa(bool(sama), "s1 & b1 seharusnya satu zona, h1 (di luar kotak seleksi) seharusnya tidak ikut")
    # lipat zona -> anggotanya (s1, b1) disembunyikan dari kanvas; h1 tetap tampil
    f.click("[data-lipat]")
    periksa(f.locator('#agDunia .agNode[data-id="s1"]').count() == 0, "node anggota zona tidak disembunyikan saat dilipat")
    periksa(f.locator('#agDunia .agNode[data-id="h1"]').count() == 1, "node di luar zona ikut hilang saat zona lain dilipat")
    periksa(f.locator(".agZona.lipat").count() == 1, "zona tidak ditandai terlipat secara visual")
    f.click("[data-lipat]")                                  # buka lagi
    f.wait_for_selector('#agDunia .agNode[data-id="s1"]', timeout=TUNGGU_MS)
    f.click("[data-hapuszona]")                               # hapus zona: anggotanya TETAP ada, hanya keluar dari zona
    periksa(f.locator(".agZona").count() == 0, "zona tidak terhapus dari kanvas")
    periksa(f.locator('#agDunia .agNode[data-id="s1"]').count() == 1 and f.locator('#agDunia .agNode[data-id="b1"]').count() == 1,
            "node ikut terhapus saat zona dihapus (seharusnya hanya keluar dari zona)")
    hal.screenshot(path=str(HASIL / "zona_kanvas.png"))
    return "seret kotak -> Kelompokkan jadi Zona (nama+warna), s1+b1 sezona & h1 tidak, lipat/buka menyembunyikan/menampilkan anggota, hapus zona tidak menghapus node"


UJI = [uji_login_dan_beranda, uji_studio, uji_dashboard, uji_panduan, uji_pusat_kendali, uji_visual, uji_studio_bebas, uji_studio_bebas_variabel_ai,
       uji_alur_graf, uji_status_node, uji_zona_kanvas]


def main() -> int:
    if not SANDI:
        print("ALDX_PASSWORD belum diisi.")
        return 2
    HASIL.mkdir(exist_ok=True)
    gagal = 0
    with sync_playwright() as pw:
        exe = os.environ.get("ALDX_CHROMIUM")
        peramban = pw.chromium.launch(**({"executable_path": exe} if exe else {}))
        hal = peramban.new_page(viewport={"width": 1440, "height": 900})
        galat_js: list[str] = []
        hal.on("pageerror", lambda e: galat_js.append(str(e)))
        for fungsi in UJI:
            nama, galat_js[:] = fungsi.__name__.removeprefix("uji_"), []
            mulai = time.monotonic()
            try:
                ket = fungsi(hal)
                periksa(not galat_js, f"galat JavaScript: {galat_js[:2]}")
                print(f"  LULUS  {nama:<22} {ket} ({time.monotonic() - mulai:.1f} dtk)")
            except Exception as exc:  # noqa: BLE001 - semua jenis kegagalan dilaporkan, uji lain tetap jalan
                gagal += 1
                print(f"  GAGAL  {nama:<22} {exc}")
            hal.screenshot(path=str(HASIL / f"{nama}.png"))
        peramban.close()
    print(f"{len(UJI) - gagal}/{len(UJI)} uji tampilan lulus")
    return 1 if gagal else 0


if __name__ == "__main__":
    sys.exit(main())
