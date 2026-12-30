// ALDx App — cangkang: navigasi, bingkai, palet perintah (Ctrl+K), pintasan, bantuan, bahasa, akun.
// Panel Asisten AI ada di ai.js (Ctrl+I), tombol Ekspor di ekspor.js.
//
// Alur singkat:
//   mulai() -> muat kamus bahasa + daftar menu yang boleh (/api/v1/menu/) -> gambar sidebar -> buka rute awal
//   buka(alamat)   "beranda" = Beranda (beranda.js); selain itu alamat halaman di dalam <iframe id="bingkai">
//   Halaman di bingkai melapor lewat postMessage (bingkai.js): alamat & judul baru, pintasan keyboard.
(function () {
  "use strict";
  const $ = s => document.querySelector(s);
  const {t, BAHASA} = SPS.i18n;
  const ik = SPS.ikon;
  const AWAL = window.SPS_AWAL;
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const ambil = url => fetch(url, {credentials: "same-origin"}).then(r => (r.ok ? r.json() : null)).catch(() => null);
  const simpanLokal = (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* mode privat */ } };
  const bacaLokal = k => { try { return localStorage.getItem(k); } catch (e) { return null; } };

  // ---------------- Daftar halaman (urutan = urutan membuat laporan) ----------------
  // izin = nama menu Superset/sps_menu yang harus boleh dibuka; cocok = pola alamat yang termasuk halaman ini.
  const NAV = [
    {id: "beranda", grup: "", label: "Beranda", ikon: "rumah", alamat: "beranda"},
    {id: "saya", grup: "", label: "Milik Saya", ikon: "pengguna", alamat: "/saya/", cocok: /^\/saya/},
    {id: "hubungkan", grup: "Data", label: "Hubungkan data", ikon: "sambung", alamat: "/pusat-kendali/?tab=hubungkan", izin: "Hubungkan data", langkah: 1, admin: true, cocok: /^\/(pusat-kendali\/\?tab=hubungkan|databaseview)/},
    {id: "dataset", grup: "Data", label: "Dataset", ikon: "tabel", alamat: "/tablemodelview/list/", izin: "Datasets", langkah: 1, cocok: /^\/(tablemodelview|dataset\/)/},
    {id: "metrik", grup: "Data", label: "Metrik resmi", ikon: "tabel", alamat: "/metrik/", izin: "Datasets", tetap: true, cocok: /^\/metrik/},
    {id: "jejak", grup: "Data", label: "Jejak data", ikon: "telusur", alamat: "/jejak-data/", izin: "Datasets", tetap: true, cocok: /^\/jejak-data/},
    {id: "katalog", grup: "Data", label: "Katalog data", ikon: "cari", alamat: "/katalog/", izin: "Datasets", tetap: true, cocok: /^\/katalog/},
    {id: "prep", grup: "Data", label: "Persiapan data", ikon: "siapkan", alamat: "/studio/?tab=prep", izin: "Persiapan data", langkah: 2},
    {id: "ekstrak", grup: "Data", label: "Ekstrak ke ALDx Engine", ikon: "ekstrak", alamat: "/pusat-kendali/?tab=ekstrak", izin: "Ekstrak data", admin: true},
    // Studio Visual = satu-satunya menu membangun & mengedit chart (daftar chart ada di dalamnya). Halaman chart/Explore
    // Superset termasuk menu ini; Explore hanya dipakai sebagai "Mode lanjutan" (bingkai.js mengarahkan ke Studio).
    {id: "studio", grup: "Visual", label: "Studio Visual", ikon: "studio", alamat: "/studio/", izin: "Studio Visual", langkah: 3,
     cocok: /^\/(studio\/?(\?(?!tab=prep).*)?$|chart\/|explore)/},
    {id: "ml", grup: "Visual", label: "Lab ML", ikon: "ai", alamat: "/ml/", izin: "Studio Visual", tetap: true, cocok: /^\/ml/},
    {id: "kueri", grup: "Kueri", label: "Kueri Visual", ikon: "kueri", alamat: "/kueri/", izin: "Kueri Visual", cocok: /^\/kueri/},
    {id: "sqllab", grup: "Kueri", label: "SQL Lab", ikon: "sql", alamat: "/sqllab/", izin: "SQL Editor", cocok: /^\/sqllab\/?$|^\/sqllab\/\?/},
    {id: "tersimpan", grup: "Kueri", label: "Kueri tersimpan", ikon: "simpan", alamat: "/savedqueryview/list/", izin: "Saved Queries", cocok: /^\/savedqueryview/},
    {id: "dashboard", grup: "Dashboard & Story", label: "Daftar dashboard", ikon: "dashboard", alamat: "/dashboard/list/", izin: "Dashboards",
     langkah: 4, cocok: /^\/(dashboard\/list|superset\/dashboard)/},
    {id: "ruangkerja", grup: "Dashboard & Story", label: "Ruang Kerja", ikon: "dashboard", alamat: "/ruang-kerja/", izin: "Ruang Kerja", cocok: /^\/ruang-kerja/},
    {id: "studiobebas", grup: "Dashboard & Story", label: "Studio Bebas", ikon: "studio", alamat: "/studio-bebas/", izin: "Studio Bebas", cocok: /^\/studio-bebas/},
    {id: "kiriman", grup: "Dashboard & Story", label: "Kiriman data", ikon: "sambung", alamat: "/kiriman/", izin: "Dashboards", tetap: true, cocok: /^\/kiriman/},
    {id: "story", grup: "Dashboard & Story", label: "Story", ikon: "story", alamat: "/asisten/?tab=story", izin: "Story", langkah: 5},
    {id: "langganan", grup: "Dashboard & Story", label: "Langganan laporan", ikon: "riwayat", alamat: "/report/list/", izin: "Alerts & Report", tetap: true,
     cocok: /^\/report\//},
    {id: "peringatan", grup: "Dashboard & Story", label: "Peringatan data", ikon: "riwayat", alamat: "/alert/list/", izin: "Alerts & Report", tetap: true,   // tetap: alamat sendiri, bukan alamat menu Superset untuk izin itu
     cocok: /^\/alert\//},
    {id: "berkas", grup: "Dashboard & Story", label: "Berkas .ald / .aldx", ikon: "simpan", alamat: "/berkas/", izin: "Berkas ALDx", cocok: /^\/berkas/},
    {id: "sematkan", grup: "Dashboard & Story", label: "Sematkan ke web lain", ikon: "sambung", alamat: "/sematkan/", izin: "Sematkan", admin: true, cocok: /^\/sematkan\/?$/},
    // Tanya-jawab AI ada di panel ✦ (Ctrl + I) di setiap halaman; menu ini untuk membuat chart & dashboard otomatis.
    {id: "asisten", grup: "Asisten", label: "Auto chart & dashboard", ikon: "ai", alamat: "/asisten/?tab=auto", izin: "Asisten AI", cocok: /^\/asisten\/?(\?tab=(auto|tanya))?$/},
    {id: "panduan", grup: "Asisten", label: "Panduan", ikon: "bantuan", alamat: "/panduan/", cocok: /^\/panduan/},
    {id: "sambungai", grup: "Kelola", label: "Asisten AI", ikon: "ai", alamat: "/pusat-kendali/?tab=ai", izin: "Pusat Kendali Server", admin: true,
     cocok: /^\/pusat-kendali\/\?tab=ai/},
    {id: "akses", grup: "Kelola", label: "Akses", ikon: "kunci", alamat: "/akses/", izin: "Pusat Kendali Server", admin: true, tetap: true,
     cocok: /^\/akses/},
    {id: "siap", grup: "Kelola", label: "Kesiapan produksi", ikon: "server", alamat: "/kesiapan/", izin: "Pusat Kendali Server", admin: true, tetap: true,
     cocok: /^\/kesiapan/},
    {id: "pusat", grup: "Kelola", label: "Pusat Kendali", ikon: "server", alamat: "/pusat-kendali/", izin: "Pusat Kendali Server", admin: true},
    {id: "pengguna", grup: "Kelola", label: "Pengguna", ikon: "pengguna", alamat: "/users/", izin: "List Users", cocok: /^\/users/},
    {id: "role", grup: "Kelola", label: "Role", ikon: "kunci", alamat: "/roles/", izin: "List Roles", cocok: /^\/roles/},
    {id: "lihatsebagai", grup: "Kelola", label: "Lihat sebagai…", ikon: "pengguna", alamat: "/lihat-sebagai/", izin: "Pusat Kendali Server", admin: true, tetap: true,
     cocok: /^\/lihat-sebagai/},
    {id: "izin", grup: "Kelola", label: "Izin unduh", ikon: "kunci", alamat: "/izin/", izin: "Dashboards", tetap: true, cocok: /^\/izin/},
    {id: "desktop", grup: "Kelola", label: "Sambungan ALDs", ikon: "sambung", alamat: "/desktop/", izin: "Pusat Kendali Server", admin: true, tetap: true,
     cocok: /^\/desktop/},
    {id: "rls", grup: "Kelola", label: "Hak akses data (RLS)", ikon: "kunci", alamat: "/rowlevelsecurity/list/", izin: "Row Level Security", cocok: /^\/rowlevelsecurity/},
    // Koneksi database (lanjutan) TIDAK jadi menu sendiri: dibuka dari Data › Hubungkan data › Koneksi tersimpan.
    {id: "kesehatan", grup: "Kelola", label: "Kesehatan kueri", ikon: "server", alamat: "/kesehatan-kueri/", izin: "Pusat Kendali Server", admin: true,
     tetap: true, cocok: /^\/kesehatan-kueri/},
    {id: "riwayat", grup: "Kelola", label: "Riwayat kueri", ikon: "riwayat", alamat: "/sqllab/history/", izin: "Query Search", cocok: /^\/sqllab\/history/},
    {id: "moderasi", grup: "Kelola", label: "Moderasi ulasan", ikon: "komentar", alamat: "/ulasan/moderasi/", izin: "Pusat Kendali Server", superadmin: true, tetap: true, cocok: /^\/ulasan\/moderasi/},
    // Log aktivitas versi terbaca = jejak audit (Pusat Kendali › Riwayat); log mentah Superset tetap di /actionlog/list.
    {id: "log", grup: "Kelola", label: "Jejak audit", ikon: "riwayat", alamat: "/pusat-kendali/?tab=riwayat", izin: "Pusat Kendali Server", admin: true,
     cocok: /^\/(actionlog|pusat-kendali\/\?tab=riwayat)/},
  ];
  // Model navigasi Fase 2 (PK 2.1): setiap item menjadi bagian dari satu dari 6 TUJUAN. Id, alamat, izin & rute lama
  // tidak berubah; tujuan hanya mengelompokkan (rel kiri & tab halaman tujuan memakainya di sprint berikutnya).
  const TUJUAN = [
    {id: "beranda", label: "Beranda", ikon: "rumah"}, {id: "data", label: "Data", ikon: "tabel"},
    {id: "analisis", label: "Buat", ikon: "studio"}, {id: "dashboard", label: "Dashboard", ikon: "dashboard"},
    {id: "ai", label: "Bantuan", ikon: "bantuan"}, {id: "kelola", label: "Kelola", ikon: "server"},
  ];
  const TUJUAN_ITEM = {beranda: "beranda", saya: "beranda", hubungkan: "data", dataset: "data", jejak: "data", katalog: "data", metrik: "data", prep: "data", ekstrak: "data",
    kueri: "analisis", sqllab: "analisis", tersimpan: "analisis", studio: "analisis", ml: "analisis",
    studiobebas: "analisis", story: "analisis", asisten: "analisis",
    dashboard: "dashboard", ruangkerja: "dashboard", kiriman: "dashboard", langganan: "dashboard", peringatan: "dashboard", berkas: "dashboard", sematkan: "dashboard",
    panduan: "ai"};
  NAV.forEach(n => { n.tujuan = TUJUAN_ITEM[n.id] || (n.grup === "Kelola" ? "kelola" : ""); });
  // Urutan & kelompok yang tampil (tab di atas isi dan menu ponsel): mengikuti alur kerja, satu kelompok satu maksud.
  const SUSUNAN = [["", ["beranda", "saya"]],
    ["Masukkan data", ["hubungkan", "dataset", "prep", "ekstrak"]], ["Telusuri", ["katalog", "metrik", "jejak"]],
    ["Chart & dashboard", ["studio", "studiobebas", "asisten", "story"]], ["Kueri", ["kueri", "sqllab", "tersimpan"]], ["Prediksi", ["ml"]],
    ["Lihat", ["dashboard", "ruangkerja"]], ["Kirim & bagikan", ["kiriman", "langganan", "peringatan", "berkas", "sematkan"]],
    ["Bantuan", ["panduan"]]];
  const URUT = {};
  SUSUNAN.forEach(([grup, ids]) => ids.forEach(id => { URUT[id] = Object.keys(URUT).length; NAV.find(n => n.id === id).grup = grup; }));
  NAV.sort((a, b) => (URUT[a.id] ?? 99) - (URUT[b.id] ?? 99));             // item Kelola tetap di urutan semula, paling bawah
  // Sinonim / nama lama per item (Ctrl K, PK 2.4): mis. "alur" menemukan Persiapan data, "sumber" menemukan Hubungkan data.
  const ALIAS_NAV = {ml: "machine learning python r model prediksi regresi klasifikasi klaster skrip", saya: "portal pribadi punya saya dibagikan passkey login cepat sidik jari", hubungkan: "sumber koneksi database source connect", dataset: "tabel data set", jejak: "lineage silsilah asal data",
    katalog: "catalog cari jelajah pemilik owner koneksi metadata",
    metrik: "metrik resmi definisi angka versi persetujuan pemilik dataset resmi",
    prep: "alur flow pipeline etl bersihkan", ekstrak: "cache engine clickhouse", kueri: "query builder penyusun kueri",
    sqllab: "sql editor", tersimpan: "saved query simpanan", studio: "visual chart grafik bagan explore analisis",
    dashboard: "papan dasbor", ruangkerja: "workspace kurasi mode aplikasi baca-saja", story: "cerita presentasi", langganan: "laporan email jadwal report",
    peringatan: "alert alarm notifikasi", berkas: "ald aldx impor ekspor import export", sematkan: "embed iframe",
    asisten: "ai auto otomatis", panduan: "bantuan help tutorial", sambungai: "llm model koneksi ai",
    pusat: "admin server kendali control", pengguna: "user akun", role: "peran izin permission", lihatsebagai: "impersonate sebagai",
    rls: "row level security keamanan baris hak akses", kesehatan: "health lambat performa", siap: "readiness produksi keamanan checklist aman", akses: "hak akses siapa melihat apa rls peran pengguna dua langkah", riwayat: "history query log kueri",
    moderasi: "ulasan review komentar", log: "audit action log aktivitas"};
  const TAB_BAWAH = ["beranda", "dataset", "studio", "dashboard"];
  const LABEL_PENDEK = {studio: "Studio", dashboard: "Dashboard"};
  let boleh = new Set(["beranda"]), urlMenu = {}, ruteAktif = null, bantuan = null;

  // ---------------- Hak akses dari menu Superset ----------------
  function kumpulkanMenu(daftar) {
    for (const m of daftar || []) {
      if (m === "-") continue;
      boleh.add(m.name);
      if (m.url) urlMenu[m.name] = m.url;
      kumpulkanMenu(m.childs);
    }
  }
  const terlihat = () => NAV.filter(n => (!n.izin || boleh.has(n.izin)) && (!n.admin || AWAL.pengguna.admin) && (!n.superadmin || AWAL.pengguna.superadmin));

  // ---------------- Sidebar & tab bawah ----------------
  // Grup yang bisa dilipat (isi jarang dipakai harian). Status lipat disimpan per browser.
  const GRUP_LIPAT = {Kelola: true};
  // Rel (PK 2.2): di layar lebar, menu samping = satu ikon per TUJUAN; item lama tampil sebagai tab di atas isi (PK 2.3).
  // Pengguna bisa kembali ke menu klasik (Ctrl K › "Ganti tampilan menu" atau ?nav=klasik). Ponsel tetap memakai laci klasik.
  const layarLebar = window.matchMedia("(min-width: 761px)");
  const modeRel = () => layarLebar.matches && bacaLokal("sps_nav") !== "klasik";
  const TUJUAN_AWAL = {data: "dataset", analisis: "studio", dashboard: "dashboard", ai: "panduan", kelola: "pusat"};
  function itemAwal(d) {
    const ada = terlihat().filter(n => n.tujuan === d.id);
    return ada.find(n => n.id === TUJUAN_AWAL[d.id]) || ada[0];
  }
  const alamatItem = n => (n.alamat === "beranda" ? "beranda" : (urlMenu[n.izin] && !n.alamat.includes("?") && !n.tetap ? urlMenu[n.izin] : n.alamat));
  function gambarRel() {
    $("#nav").innerHTML = SPS.tujuan.terlihat().map(d => {
      const n = itemAwal(d);
      return `<a class="tujuan" href="${esc(tautan(n))}" data-tujuan="${d.id}" title="${esc(t(d.label))}">${ik(d.ikon, 22)}<span class="label">${esc(t(d.label))}</span></a>`;
    }).join("");
    document.querySelectorAll("#nav [data-tujuan]").forEach(a => a.addEventListener("click", e => {
      if (e.ctrlKey || e.metaKey || e.shiftKey || e.button === 1) return;
      e.preventDefault();
      const d = TUJUAN.find(x => x.id === a.dataset.tujuan), n = itemAwal(d);
      if (n) buka(alamatItem(n));
    }));
  }
  // Tab halaman tujuan: item-item satu tujuan yang boleh dilihat pengguna; disembunyikan bila hanya satu.
  function gambarTab(n) {
    const wadah = $("#tabTujuan"), isi = $("#isi");
    if (!n && !beranda.hidden) return;
    if (!n && modeRel() && !wadah.hidden) return;        // mis. form "buat dataset": bilah menu jangan hilang
    const daftar = modeRel() && n && n.tujuan ? terlihat().filter(x => x.tujuan === n.tujuan) : [];
    if (daftar.length < 2) { wadah.hidden = true; isi.classList.remove("ada-tab"); return; }
    wadah.hidden = false; isi.classList.add("ada-tab");
    let grup = null, urutan = -1;
    wadah.innerHTML = daftar.map(x => {
      // Label kecil saat kelompok berganti (mis. "Chart & dashboard" lalu "Kueri").
      const pemisah = ["data", "analisis", "dashboard"].includes(n.tujuan) && x.grup !== grup ? `<span class="pemisah-tab warna-${++urutan % 3}">${esc(t(x.grup))}</span>` : "";
      grup = x.grup;
      return pemisah + `<a href="${esc(tautan(x))}" data-rute="${x.id}" data-terpasang="1" class="${x.id === n.id ? "aktif " : ""}${urutan < 0 ? "" : "warna-" + urutan % 3}">${esc(t(x.label))}</a>`;
    }).join("");
    wadah.querySelectorAll("a").forEach(a => a.addEventListener("click", e => {
      if (e.ctrlKey || e.metaKey || e.shiftKey || e.button === 1) return;
      e.preventDefault(); buka(alamatItem(NAV.find(x => x.id === a.dataset.rute)));
    }));
  }
  function terapkanMode() {
    const rel = modeRel();
    document.body.classList.toggle("rel", rel);
    return rel;
  }
  SPS.alihMenu = () => { simpanLokal("sps_nav", bacaLokal("sps_nav") === "klasik" ? "rel" : "klasik"); terapkanMode(); gambarNav(); };
  layarLebar.addEventListener("change", () => { terapkanMode(); if (typeof gambarNav === "function") gambarNav(); });
  function gambarNav() {
    if (terapkanMode()) gambarRel(); else gambarNavKlasik();
    gambarTabBawah();
    pasangRute();
    tandaiAktif(ruteAktif);
  }
  function gambarNavKlasik() {
    let grup = null, html = "";
    for (const n of terlihat()) {
      if (n.grup !== grup) {
        if (grup && GRUP_LIPAT[grup] !== undefined) html += "</div>";
        grup = n.grup;
        if (grup && GRUP_LIPAT[grup] !== undefined) {
          const lipat = (bacaLokal("sps_lipat_" + grup) ?? (GRUP_LIPAT[grup] ? "1" : "0")) === "1";
          html += `<h6 class="${lipat ? "terlipat" : ""}"><button type="button" class="grup-lipat" data-grup="${esc(grup)}">${esc(t(grup))}${ik("lipat", 14)}</button></h6><div class="isi-grup">`;
        } else if (grup) html += `<h6>${esc(t(grup))}</h6>`;
      }
      html += `<a href="${esc(tautan(n))}" data-rute="${n.id}" title="${esc(t(n.label))}">${ik(n.ikon)}<span class="label">${esc(t(n.label))}</span>` +
              (n.langkah ? `<span class="langkah" title="${esc(t("Langkah ke-") + n.langkah)}">${n.langkah}</span>` : "") + "</a>";
    }
    if (grup && GRUP_LIPAT[grup] !== undefined) html += "</div>";
    $("#nav").innerHTML = html;
    document.querySelectorAll(".grup-lipat").forEach(b => b.onclick = () => {
      const h = b.parentElement; h.classList.toggle("terlipat");
      simpanLokal("sps_lipat_" + b.dataset.grup, h.classList.contains("terlipat") ? "1" : "0");
    });
  }
  function gambarTabBawah() {
    $("#tabBawah").innerHTML = terlihat().filter(n => TAB_BAWAH.includes(n.id)).map(n =>
      `<a href="${esc(tautan(n))}" data-rute="${n.id}">${ik(n.ikon, 22)}<span>${esc(t(LABEL_PENDEK[n.id] || n.label))}</span></a>`).join("") +
      `<button type="button" id="tabLainnya">${ik("menu", 22)}<span>${esc(t("Lainnya"))}</span></button>`;
    $("#tabLainnya").onclick = () => document.body.classList.add("laci-nav");
  }
  function pasangRute() {
    document.querySelectorAll("[data-rute]:not([data-terpasang])").forEach(a => { a.dataset.terpasang = "1"; a.addEventListener("click", e => {
      if (e.ctrlKey || e.metaKey || e.shiftKey || e.button === 1) return;      // buka di tab baru: biarkan
      e.preventDefault();
      const n = NAV.find(x => x.id === a.dataset.rute);
      buka(n.alamat === "beranda" ? "beranda" : (urlMenu[n.izin] && !n.alamat.includes("?") && !n.tetap ? urlMenu[n.izin] : n.alamat));
      document.body.classList.remove("laci-nav");
    }); });
  }
  const tautan = n => (n.alamat === "beranda" ? "/app/" : "/app/?p=" + encodeURIComponent(n.alamat));

  function ruteDari(alamat) {
    if (alamat === "beranda") return NAV[0];
    const u = new URL(alamat, location.origin), tab = u.searchParams.get("tab") || "";
    const cocok = NAV.filter(n => n.alamat !== "beranda" && (n.cocok ? n.cocok.test(u.pathname + u.search)
      : new URL(n.alamat, location.origin).pathname === u.pathname && (new URL(n.alamat, location.origin).searchParams.get("tab") || "") === tab));
    return cocok[0] || null;
  }
  function tandaiAktif(n) {
    ruteAktif = n;
    const a = n && document.querySelector(`.nav [data-rute="${n.id}"]`);
    const isi = a && a.closest(".isi-grup");
    if (isi) isi.previousElementSibling.classList.remove("terlipat");
    document.querySelectorAll("[data-rute]").forEach(a => a.classList.toggle("aktif", !!n && a.dataset.rute === n.id && !a.classList.contains("merek")));
    document.querySelectorAll("#nav [data-tujuan]").forEach(a => a.classList.toggle("aktif", !!n && a.dataset.tujuan === n.tujuan));
    gambarTab(n);
  }

  // ---------------- Bingkai ----------------
  const bingkai = $("#bingkai"), beranda = $("#beranda"), bilah = $("#bilahMuat");
  let alamatBingkai = "";
  const pemuat = $("#pemuat"); let batasMuat = 0;
  function tunggu(teks) {                          // layar tunggu pindah menu; paling lama 15 dtk agar tidak menutupi selamanya
    clearTimeout(batasMuat);
    pemuat.classList.toggle("jalan", teks !== null);
    if (teks !== null) { $("#teksPemuat").textContent = teks; batasMuat = setTimeout(() => tunggu(null), 15000); }
  }
  const tiba = el => { el.classList.remove("tiba"); void el.offsetWidth; el.classList.add("tiba"); };
  function bukaTirai() {                           // layar pembuka hilang begitu isi pertama siap
    const el = $("#pemuatAwal");
    if (el) { el.classList.remove("jalan"); setTimeout(() => el.remove(), 500); }
  }
  setTimeout(bukaTirai, 6000);

  function setJejak(n, judulHalaman) {
    const grup = n && n.grup ? `<span>${esc(t(n.grup))}</span>${ik("kanan", 14)}` : "";
    const judul = judulHalaman || (n ? t(n.label) : "");
    $("#jejak").innerHTML = grup + `<b>${esc(judul)}</b>`;
    document.title = (judul ? judul + " · " : "") + AWAL.app;
    window.dispatchEvent(new Event("sps:halaman"));        // tombol bilah atas menyesuaikan halaman yang dibuka
  }
  let nomorMuat = 0;
  // Halaman yang tanpa izin akan kosong atau dialihkan diam-diam oleh Superset: tampilkan penolakan yang jelas.
  const PERLU_TOLAK = ["sqllab", "tersimpan", "langganan", "peringatan", "rls", "riwayat", "pengguna", "role"];
  const HALAMAN_DAFTAR = /^\/(sqllab(\/history)?|users|roles|[a-z]+(view|security)?\/list|(report|alert)\/list)\/?(\?|$)/;
  const isiBingkai = (n, alamat) => (n && PERLU_TOLAK.includes(n.id) && !boleh.has(n.izin) && HALAMAN_DAFTAR.test(alamat) ? "/app/tidak-tersedia" : alamat);
  function buka(alamat, {dorong = true} = {}) {
    if (alamat.startsWith("/app")) { const p = new URL(alamat, location.origin).searchParams.get("p"); alamat = p || "beranda"; }
    const n = ruteDari(alamat);
    tandaiAktif(n);
    if (alamat === "beranda") {
      bingkai.hidden = true; beranda.hidden = false;
      tunggu(null); tiba(beranda); setTimeout(bukaTirai, 250);
      setJejak(NAV[0], t("Beranda"));
      if (dorong) history.pushState({p: "beranda"}, "", "/app/");
      SPS.beranda && SPS.beranda.tampil();
      return;
    }
    beranda.hidden = true; bingkai.hidden = false;
    setJejak(n, null);
    if (alamat !== alamatBingkai) {
      alamatBingkai = alamat;
      tunggu((n ? t(n.label) : "") + "…");
      bilah.className = "bilah-muat"; void bilah.offsetWidth; bilah.classList.add("jalan");
      bingkai.src = isiBingkai(n, alamat);
    }
    if (dorong) history.pushState({p: alamat}, "", "/app/?p=" + encodeURIComponent(alamat));
  }
  function laporAlamat(alamat, judul) {
    // Pindah halaman di dalam bingkai (klik tautan / navigasi SPA Superset).
    if (alamat.startsWith("/login")) { location.href = "/login/?next=" + encodeURIComponent("/app/?p=" + encodeURIComponent(alamatBingkai)); return; }
    if (alamat.startsWith("/app/tidak-tersedia")) return;
    if (alamat.startsWith("/app")) { buka(alamat); return; }
    alamatBingkai = alamat;
    const n = ruteDari(alamat);
    tandaiAktif(n);
    const judulBersih = judul && !/^(Superset|SPS|ALDx)/.test(judul) ? judul.split(" · ")[0].split(" | ")[0] : null;
    setJejak(n, n && !/dashboard\/(?!list)|explore/.test(alamat) ? t(n.label) : judulBersih || (n ? t(n.label) : ""));
    const kini = "/app/?p=" + encodeURIComponent(alamat);
    if (location.pathname + location.search !== kini) history.replaceState({p: alamat}, "", kini);
  }
  bingkai.addEventListener("load", () => {
    bilah.classList.add("selesai");
    if (alamatBingkai) { tunggu(null); tiba(bingkai); bukaTirai(); }
    try {
      const w = bingkai.contentWindow;
      laporAlamat(w.location.pathname + w.location.search + w.location.hash, w.document.title);
    } catch (e) { /* lain asal: abaikan */ }
  });
  window.addEventListener("popstate", e => buka((e.state && e.state.p) || awalDariUrl(), {dorong: false}));
  const awalDariUrl = () => new URLSearchParams(location.search).get("p") || "beranda";

  // ---------------- Pesan dari bingkai (bingkai.js) ----------------
  window.addEventListener("message", e => {
    if (e.origin !== location.origin || !e.data || !e.data.sps) return;
    const d = e.data;
    if (d.sps === "rute") laporAlamat(d.alamat, d.judul);
    else if (d.sps === "tombol") tanganiTombol(d);
    else if (d.sps === "buka") buka(d.alamat);
    else if (d.sps === "bantuan") bukaBantuan();
    else if (d.sps === "tanya" && SPS.ai && !$("#bukaAi").hidden) SPS.ai.buka();
  });

  // ---------------- Lapisan (tirai, palet, laci, menu) ----------------
  const tirai = $("#tirai");
  function tutupSemua() {
    ["#palet", "#laci", "#menuMengambang"].forEach(s => $(s).classList.remove("tampil"));
    tirai.classList.remove("tampil", "bening"); document.body.classList.remove("laci-nav");
  }
  tirai.onclick = tutupSemua;

  function menuMengambang(tombol, html) {
    const m = $("#menuMengambang");
    m.className = "menu-mengambang";
    m.innerHTML = html;
    const r = tombol.getBoundingClientRect();
    if (r.top < innerHeight / 2) {             // tombol di bilah atas: menu turun, rata kanan tombol
      m.style.left = "auto"; m.style.right = Math.max(8, innerWidth - r.right) + "px";
      m.style.bottom = "auto"; m.style.top = (r.bottom + 8) + "px";
    } else {
      m.style.right = "auto"; m.style.left = Math.min(r.left, innerWidth - 240) + "px";
      m.style.top = "auto"; m.style.bottom = (innerHeight - r.top + 8) + "px";
    }
    m.classList.add("tampil"); tirai.classList.add("tampil", "bening");      // menu kecil: latar tidak diburamkan
    setTimeout(() => { tirai.addEventListener("click", () => tirai.classList.remove("bening"), {once: true}); });
    return m;
  }
  async function gantiBahasa(kode) {
    SPS.i18n.ganti(kode);
    // Halaman bawaan Superset hanya punya Inggris & Jepang; Indonesia diterjemahkan oleh kamus SPS.
    await fetch("/lang/" + (kode === "ja" ? "ja" : "en"), {credentials: "same-origin", redirect: "manual"}).catch(() => null);
    location.reload();
  }
  // ---------------- Tampilan terang / gelap (U25) ----------------
  // Pilihan disimpan di browser. Halaman Superset membaca "superset-theme-mode" (default | dark | system) dari
  // penyimpanan yang sama (satu origin), jadi dashboard & chart ikut berganti tanpa pengaturan lain.
  const TEMA = {terang: "Terang", gelap: "Gelap", sistem: "Ikuti sistem"};
  const temaAktif = () => (TEMA[bacaLokal("sps_tema")] ? bacaLokal("sps_tema") : "terang");
  const gelapSistem = window.matchMedia("(prefers-color-scheme: dark)");
  function terapkanTema(muatUlangIsi = false) {
    const pilih = temaAktif(), gelap = pilih === "gelap" || (pilih === "sistem" && gelapSistem.matches);
    document.documentElement.dataset.tema = gelap ? "gelap" : "terang";
    const logo = document.querySelector(".merek img");          // logo versi putih di latar gelap
    if (logo) logo.src = logo.src.replace(/\/berkas\/logo(_putih)?\?/, gelap ? "/berkas/logo_putih?" : "/berkas/logo?");
    const mode = {terang: "default", gelap: "dark", sistem: "system"}[pilih];
    if (bacaLokal("superset-theme-mode") !== mode) {
      simpanLokal("superset-theme-mode", mode);
      const f = document.querySelector("iframe#bingkai, .isi iframe");
      if (muatUlangIsi && f) f.contentWindow.location.reload();
    }
  }
  gelapSistem.addEventListener("change", () => terapkanTema());
  terapkanTema();

  const inisial = nama => String(nama || "?").trim().split(/\s+/).slice(0, 2).map(x => x[0]).join("").toUpperCase();
  // Menu akun (avatar di kanan bilah atas): profil, bahasa, pintasan, keluar.
  function menuAkun(tombol) {
    const p = AWAL.pengguna, peran = p.superadmin ? "Superadmin" : p.admin ? "Admin" : "";
    menuMengambang(tombol, `<div class="profil-menu"><span class="avatar besar">${esc(inisial(p.nama))}</span>
        <div><b>${esc(p.nama)}</b><small>${esc(p.username)}</small>${peran ? `<span class="peran-menu">${esc(t(peran))}</span>` : ""}</div></div>
      <div class="pilih-bahasa" role="group" aria-label="${esc(t("Bahasa"))}">${ik("bahasa", 16)}${Object.entries(BAHASA).map(([k, v]) =>
        `<button type="button" data-bahasa="${k}" class="${k === SPS.i18n.aktif ? "aktif" : ""}" aria-pressed="${k === SPS.i18n.aktif}" title="${esc(v)}">${esc(k === "id" ? "Indonesia" : v)}</button>`).join("")}</div>
      <div class="pilih-bahasa" role="group" aria-label="${esc(t("Tampilan"))}">${ik("bulan", 16)}${Object.entries(TEMA).map(([k, v]) =>
        `<button type="button" data-tema="${k}" class="${k === temaAktif() ? "aktif" : ""}" aria-pressed="${k === temaAktif()}">${esc(t(v))}</button>`).join("")}</div>
      ${NOTIF.daftar.length ? `<hr><div class="notif-menu" aria-label="${esc(t("Pemberitahuan"))}">${NOTIF.daftar.slice(0, 8).map(x =>
        `<a href="/app/?p=${encodeURIComponent(x.alamat)}" data-notif="${esc(x.alamat)}" class="${x.dibaca ? "" : "baru"}">${esc(x.teks)}<br><small>${esc(new Date(x.dibuat + "Z").toLocaleString("id-ID"))}</small></a>`).join("")}</div>` : ""}
      <hr><a href="/app/?p=${encodeURIComponent("/user_info/")}" data-buka="/user_info/">${ik("pengguna", 18)}${esc(t("Info pengguna"))}</a>
      ${p.cepat ? `<a href="/app/?p=${encodeURIComponent("/saya/?tab=login")}" data-cepat="1">${ik("kunci", 18)}${esc(t("Login cepat"))}</a>` : ""}
      <button type="button" data-aksi="pintasan">${ik("pintasan", 18)}${esc(t("Pintasan keyboard"))}</button>
      <hr><a href="/logout/">${ik("keluar", 18)}${esc(t("Keluar"))}</a>`);
    const m = $("#menuMengambang");
    m.classList.add("menu-akun");
    m.querySelectorAll("[data-bahasa]").forEach(b => b.onclick = () => gantiBahasa(b.dataset.bahasa));
    m.querySelectorAll("[data-notif]").forEach(x => x.onclick = e => { e.preventDefault(); tutupSemua(); buka(x.dataset.notif); });
    if (NOTIF.belum_dibaca) {                                   // menu dibuka = pemberitahuan dianggap dibaca
      fetch("/ulasan/api/notifikasi/baca", {method: "POST", credentials: "same-origin", headers: {"X-CSRFToken": AWAL.csrf}})
        .then(() => { NOTIF.belum_dibaca = 0; tandaAvatar(); }).catch(() => {});
    }
    m.querySelectorAll("[data-tema]").forEach(b => b.onclick = () => { simpanLokal("sps_tema", b.dataset.tema); terapkanTema(true); tutupSemua(); });
    m.querySelector("[data-buka]").onclick = e => { e.preventDefault(); tutupSemua(); buka("/user_info/"); };
    if (p.cepat) m.querySelector("[data-cepat]").onclick = e => { e.preventDefault(); tutupSemua(); buka("/saya/?tab=login"); };
    m.querySelector('[data-aksi="pintasan"]').onclick = () => { tutupSemua(); bukaBantuan("pintasan"); };
  }

  // ---------------- Palet perintah (Ctrl+K) ----------------
  const palet = $("#palet"), masukan = $("#masukanPalet"), hasil = $("#hasilPalet");
  let pilihan = [], sorot = 0, nomorCari = 0;
  const rison = s => "'" + String(s).replace(/!/g, "!!").replace(/'/g, "!'") + "'";

  function bukaPalet(teks = "") {
    tutupSemua();
    palet.classList.add("tampil"); tirai.classList.add("tampil");
    masukan.value = teks; isiPalet(); setTimeout(() => masukan.focus(), 20);
  }
  function perintahDasar() {
    // PK 2.4: palet mengindeks 6 tujuan + semua halaman (ket = "Tujuan › Halaman" agar nama lama menemukan tempat barunya)
    // dan menandai nama lama/sinonim (ALIAS_NAV) serta nama Indonesia asli saat bahasa antarmuka bukan Indonesia.
    const namaT = id => { const d = TUJUAN.find(x => x.id === id); return d ? t(d.label) : ""; };
    const tujuan = SPS.tujuan.terlihat().map(d => {
      const n = itemAwal(d);
      return {kelompok: t("Tujuan"), ikon: d.ikon, label: t(d.label), ket: "", cari: d.label, jalan: () => buka(n.alamat)};
    });
    const halaman = terlihat().map(n => ({kelompok: t("Halaman"), ikon: n.ikon, label: t(n.label),
      ket: n.tujuan ? (n.tujuan === n.id ? namaT(n.tujuan) : namaT(n.tujuan) + " › " + t(n.label)) : (n.grup ? t(n.grup) : ""),
      cari: [n.label, n.grup, n.tujuan && TUJUAN.find(x => x.id === n.tujuan).label, ALIAS_NAV[n.id]].filter(Boolean).join(" "),
      jalan: () => buka(n.alamat)}));
    const aksi = [
      {kelompok: t("Perintah"), ikon: "bantuan", label: t("Cara pakai halaman ini"), ket: "?", jalan: () => bukaBantuan()},
      {kelompok: t("Perintah"), ikon: "pintasan", label: t("Pintasan keyboard"), ket: "", jalan: () => bukaBantuan("pintasan")},
      {kelompok: t("Perintah"), ikon: "menu", label: t("Ganti tampilan menu (rel ikon / klasik)"), ket: "", jalan: () => SPS.alihMenu()},
      {kelompok: t("Perintah"), ikon: "lipat", label: t("Ringkas / lebarkan menu samping"), ket: "Ctrl \\", jalan: () => ringkas()},
      ...Object.entries(BAHASA).map(([k, v]) => ({kelompok: t("Perintah"), ikon: "bahasa", label: t("Bahasa") + ": " + v, ket: "", jalan: () => gantiBahasa(k)})),
      {kelompok: t("Perintah"), ikon: "keluar", label: t("Keluar"), ket: "", jalan: () => { location.href = "/logout/"; }},
    ];
    // PK 2.3: aksi dashboard yang sedang dibuka (sama dengan menu ⋯ di kepala dashboard)
    const dm = (SPS.halaman().alamat || "").match(/^\/superset\/dashboard\/([^/?#]+)/);
    const objek = !dm ? [] : [
      ["presentasi", "Ekspor dashboard ke PowerPoint", () => $("#eksporPptx").click()],
      ...(/^\d+$/.test(dm[1]) ? [["simpan", "Ekspor dashboard ke berkas .aldx", () => buka(`/berkas/?jenis=dashboard&id=${dm[1]}`)]] : []),
      ["riwayat", "Langganan laporan dashboard", () => buka("/report/list/")],
      ["riwayat", "Peringatan data dashboard", () => buka("/alert/list/")],
    ].map(([ikon, label, jalan]) => ({kelompok: t("Dashboard ini"), ikon, label: t(label), ket: "⋯", cari: "aksi objek menu", jalan}));
    return [...objek, ...tujuan, ...halaman, ...perintahPengguna(), ...aksi];
  }
  // Perintah siap pakai (Ctrl+K). [halaman yang harus boleh dibuka, ikon, label, alamat atau fungsi].
  function perintahPengguna() {
    const boleh = new Set(terlihat().map(n => n.id));
    const ald = q => () => SPS.ai && SPS.ai.tanya(t(q));
    const bingkai = () => { const f = $("#bingkai"); try { return f && !f.hidden ? f.contentWindow : null; } catch (e) { return null; } };
    const alamatKini = () => location.origin + (SPS.halaman().alamat || "/app/");
    const daftar = [
      ["Buat", "hubungkan", "tabel", "Hubungkan database baru", "/pusat-kendali/?tab=hubungkan"],
      ["Buat", "dataset", "tabel", "Buat dataset baru", "/dataset/add/"],
      ["Buat", "studio", "chart", "Buat chart baru", "/studio/"],
      ["Buat", "studiobebas", "dashboard", "Buat dashboard bebas baru", "/studio-bebas/"],
      ["Buat", "asisten", "ai", "Buat dashboard otomatis dari dataset", "/asisten/?tab=auto"],
      ["Buat", "sqllab", "chart", "Tulis kueri SQL", "/sqllab/"],
      ["Buat", "ml", "ai", "Bandingkan model (Lab ML)", "/ml/?contoh=Bandingkan 4 model utama"],
      ["Buat", "ml", "ai", "Cari data tidak lazim (Lab ML)", "/ml/?contoh=Isolation Forest, 1% teraneh"],
      ["Buat", "ml", "ai", "Kelompokkan data (Lab ML)", "/ml/?contoh=k-means 4 kelompok"],
      ["Kirim", "langganan", "riwayat", "Jadwalkan kirim laporan", "/report/list/"],
      ["Kirim", "peringatan", "riwayat", "Buat peringatan data", "/alert/list/"],
      ["Kirim", "berkas", "tabel", "Ekspor atau impor berkas .ald / .aldx", "/berkas/"],
      ["Halaman ini", "", "lipat", "Muat ulang halaman ini", () => { const w = bingkai(); if (w) w.location.reload(); else location.reload(); }],
      ["Halaman ini", "", "menu", "Buka halaman ini di tab baru", () => window.open(alamatKini(), "_blank", "noopener")],
      ["Halaman ini", "", "menu", "Salin tautan halaman ini", () => navigator.clipboard.writeText(alamatKini()).then(() => SPS.notif(t("Tersalin")))],
      ["Halaman ini", "", "dashboard", "Layar penuh / keluar layar penuh", () => document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen()],
      ["Halaman ini", "", "cari", "Cetak halaman ini", () => (bingkai() || window).print()],
      ["ald", "", "ai", "Tanya ald: jelaskan halaman ini", ald("Jelaskan halaman ini dan apa yang bisa saya lakukan")],
      ["ald", "", "ai", "Tanya ald: apa yang menarik dari data ini", ald("Apa yang menarik dari data ini?")],
      ["ald", "", "ai", "Tanya ald: bantu buat dashboard", ald("Bagaimana membuat dashboard dari nol?")],
    ];
    return daftar.filter(d => !d[1] || boleh.has(d[1])).map(([k, , ikon, label, ke]) => ({kelompok: t("Perintah") + " · " + t(k), ikon, label: t(label), ket: "",
      cari: "perintah " + label + " " + k, jalan: typeof ke === "function" ? ke : () => buka(ke)}));
  }
  function cocokTeks(item, q) { return !q || (item.label + " " + item.ket + " " + (item.cari || "")).toLowerCase().includes(q); }
  async function isiPalet() {
    const q = masukan.value.trim().toLowerCase(), nomor = ++nomorCari;
    pilihan = perintahDasar().filter(i => cocokTeks(i, q));
    sorot = 0; gambarPalet();
    if (q.length < 2) return;
    const f = (kol, nilai) => `(filters:!((col:${kol},opr:ct,value:${rison(nilai)})),page_size:5,order_column:changed_on_delta_humanized,order_direction:desc)`;
    // Hasil yang disertifikasi ("Resmi") diurutkan lebih dulu (F5).
    const [d, c, s, k] = await Promise.all([
      ambil(`/api/v1/dashboard/?q=${encodeURIComponent(f("dashboard_title", q))}`),
      ambil(`/api/v1/chart/?q=${encodeURIComponent(f("slice_name", q))}`),
      ambil(`/api/v1/dataset/?q=${encodeURIComponent(f("table_name", q))}`),
      ambil(`/katalog/api/daftar?q=${encodeURIComponent(q)}`)]);
    if (nomor !== nomorCari) return;                                             // hasil lama: abaikan
    const tambah = (j, kelompok, ikon, label, alamat) => (j && j.result || [])
      .sort((a, b) => !!b.certified_by - !!a.certified_by).forEach(x =>
        pilihan.push({kelompok, ikon, label: label(x), ket: x.certified_by ? t("Resmi") : "", jalan: () => buka(alamat(x))}));
    tambah(d, t("Dashboard"), "dashboard", x => x.dashboard_title, x => x.url || `/superset/dashboard/${x.id}/`);
    tambah(c, t("Chart"), "chart", x => x.slice_name, x => `/studio/?chart=${x.id}`);
    if (s && s.result) s.result = s.result.filter(x => !/^ramalan__/.test(x.table_name));   // dataset sistem (U17)
    tambah(s, t("Dataset"), "tabel", x => x.table_name, x => `/explore/?datasource_type=table&datasource_id=${x.id}`);
    // Katalog data (PK C): sumber hasil tambahan, cocok lewat nama/keterangan/pemilik (bukan hanya nama tabel) dan
    // membawa metadata (pemilik, "dari alur") yang hasil Dataset di atas tidak punya.
    (k && k.dataset || []).slice(0, 5).forEach(x => pilihan.push({kelompok: t("Katalog"), ikon: "cari", label: x.nama,
      ket: x.pemilik.length ? x.pemilik.join(", ") : (x.dari_alur ? t("dari alur") : ""), jalan: () => buka(x.url_alur || x.url)}));
    gambarPalet();
  }
  function gambarPalet() {
    let kelompok = null, html = "";
    pilihan.forEach((p, i) => {
      if (p.kelompok !== kelompok) { kelompok = p.kelompok; html += `<li class="kepala">${esc(kelompok)}</li>`; }
      html += `<li class="pilihan ${i === sorot ? "sorot" : ""}" data-i="${i}">${ik(p.ikon, 18)}<span>${esc(p.label)}</span><small>${esc(p.ket)}</small></li>`;
    });
    hasil.innerHTML = html || `<li class="kosong">${esc(t("Tidak ditemukan"))}</li>`;
    hasil.querySelectorAll(".pilihan").forEach(li => {
      li.onmouseenter = () => { sorot = +li.dataset.i; tandaiSorot(); };
      li.onclick = () => jalankanPilihan(+li.dataset.i);
    });
  }
  function tandaiSorot() {
    hasil.querySelectorAll(".pilihan").forEach(li => li.classList.toggle("sorot", +li.dataset.i === sorot));
    const el = hasil.querySelector(".sorot"); el && el.scrollIntoView({block: "nearest"});
  }
  function jalankanPilihan(i) { const p = pilihan[i]; if (!p) return; tutupSemua(); p.jalan(); }
  let tundaPalet;
  masukan.addEventListener("input", () => { clearTimeout(tundaPalet); tundaPalet = setTimeout(isiPalet, 160); });
  masukan.addEventListener("keydown", e => {
    if (e.key === "ArrowDown") { sorot = Math.min(pilihan.length - 1, sorot + 1); tandaiSorot(); e.preventDefault(); }
    else if (e.key === "ArrowUp") { sorot = Math.max(0, sorot - 1); tandaiSorot(); e.preventDefault(); }
    else if (e.key === "Enter") { jalankanPilihan(sorot); e.preventDefault(); }
  });

  // ---------------- Bantuan (cara pakai + pintasan) ----------------
  async function muatBantuan() {
    if (bantuan) return bantuan;
    const kode = SPS.i18n.aktif;
    bantuan = await ambil(`/app/static/bantuan/${kode}.json?v=${AWAL.versi}`) || await ambil(`/app/static/bantuan/id.json?v=${AWAL.versi}`) || {};
    return bantuan;
  }
  function topikHalaman() {
    if (!ruteAktif) return /\/superset\/dashboard\//.test(alamatBingkai) ? "lihat-dashboard" : "beranda";
    if (ruteAktif.id === "studio" && /^\/explore/.test(alamatBingkai)) return "explore";
    if (ruteAktif.id === "dashboard" && /\/superset\/dashboard\//.test(alamatBingkai)) return "lihat-dashboard";
    return ruteAktif.id;
  }
  async function bukaBantuan(topik) {
    const b = await muatBantuan(), id = topik || topikHalaman();
    const isi = b[id] || b.umum || {judul: t("Cara pakai"), ringkas: ""};
    const pintas = id === "pintasan" ? [] : (isi.pintasan || []);
    const umum = (b.pintasan && b.pintasan.pintasan) || [];
    // "Ctrl + K" = tekan bersamaan; "g → h" = tekan berurutan
    const tombol = k => k.split(" → ").map(u => u.split(" + ").map(x => `<kbd>${esc(x)}</kbd>`).join(" + ")).join(" → ");
    const baris = daftar => daftar.map(([k, v]) => `<span>${tombol(k)}</span><span>${esc(v)}</span>`).join("");
    $("#judulLaci").textContent = isi.judul || t("Cara pakai");
    const adaAld = SPS.ai && !$("#bukaAi").hidden && id !== "pintasan";
    $("#badanLaci").innerHTML =
      (adaAld ? `<p><button type="button" class="tombol-ald" id="tanyaAld">${ik("ai", 15)}<span>${esc(t("Tanya ald"))}</span></button></p>` : "") +
      (isi.ringkas ? `<p>${esc(isi.ringkas)}</p>` : "") +
      (isi.langkah && isi.langkah.length ? `<section><h4>${esc(t("Langkah"))}</h4><ol>${isi.langkah.map(l => `<li>${esc(l)}</li>`).join("")}</ol></section>` : "") +
      (isi.tips && isi.tips.length ? isi.tips.map(x => `<div class="tip">💡 ${esc(x)}</div>`).join("") : "") +
      (pintas.length ? `<section><h4>${esc(t("Pintasan di halaman ini"))}</h4><div class="pintas">${baris(pintas)}</div></section>` : "") +
      `<section><h4>${esc(t("Pintasan di semua halaman"))}</h4><div class="pintas">${baris(umum)}</div></section>`;
    const tanya = $("#tanyaAld");
    if (tanya) tanya.onclick = () => { tutupSemua(); SPS.ai.buka(); };
    tutupSemua();
    $("#laci").classList.add("tampil"); tirai.classList.add("tampil");
    $("#tutupLaci").focus();
  }

  // ---------------- Pintasan keyboard ----------------
  const LOMPAT = {h: "beranda", d: "dashboard", c: "studio", s: "studio", k: "kueri", q: "sqllab", t: "dataset", y: "story"};
  let tungguG = 0;
  const sedangMengetik = el => el && (/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) || el.isContentEditable);
  function tanganiTombol(e) {
    const mod = e.ctrlKey || e.metaKey;
    if (mod && e.key.toLowerCase() === "k") { bukaPalet(); return true; }
    if (mod && e.key === "\\") { ringkas(); return true; }
    if (mod && e.key.toLowerCase() === "i" && SPS.ai && !$("#bukaAi").hidden) { SPS.ai.alih(); return true; }
    if (e.key === "Escape") { tutupSemua(); return true; }
    if (e.mengetik || mod || e.altKey) return false;
    if (e.key === "?") { bukaBantuan(); return true; }
    if (e.key === "g") { tungguG = Date.now(); return true; }
    if (Date.now() - tungguG < 1200 && LOMPAT[e.key]) {
      tungguG = 0;
      const n = NAV.find(x => x.id === LOMPAT[e.key]);
      if (n && (!n.izin || boleh.has(n.izin))) buka(n.alamat);
      return true;
    }
    return false;
  }
  document.addEventListener("keydown", e => {
    const ditangani = tanganiTombol({key: e.key, ctrlKey: e.ctrlKey, metaKey: e.metaKey, altKey: e.altKey,
                                     mengetik: sedangMengetik(document.activeElement)});
    if (ditangani && (e.ctrlKey || e.metaKey || e.key === "?")) e.preventDefault();
  });

  // ---------------- Lain-lain ----------------
  function ringkas() {
    document.body.classList.toggle("ringkas");
    simpanLokal("sps_ringkas", document.body.classList.contains("ringkas") ? "1" : "0");
  }
  SPS.notif = (teks) => {
    const n = $("#notif"); n.textContent = teks; n.classList.add("tampil");
    clearTimeout(SPS.notif.t); SPS.notif.t = setTimeout(() => n.classList.remove("tampil"), 2600);
  };
  SPS.buka = alamat => buka(alamat);
  SPS.halaman = () => ({alamat: bingkai.hidden ? "/app/" : alamatBingkai, judul: ($("#jejak b") || {}).textContent || "",
                        rute: ruteAktif ? ruteAktif.id : ""});
  SPS.bisa = izin => boleh.has(izin);
  SPS.nav = NAV;
  SPS.tujuan = {daftar: TUJUAN, dari: id => (NAV.find(n => n.id === id) || {}).tujuan || "", terlihat: () => TUJUAN.filter(d => terlihat().some(n => n.tujuan === d.id))};
  // Lencana "Resmi" (F5): dashboard/chart/dataset yang disertifikasi (Ubah properti › Sertifikasi).
  SPS.lencanaResmi = x => (x && x.certified_by ? ` <span class="lencana-resmi" title="${esc(t("Disertifikasi oleh") + " " + x.certified_by +
    (x.certification_details ? ": " + x.certification_details : ""))}">${ik("centang", 12)}${esc(t("Resmi"))}</span>` : "");

  async function mulai() {
    { const pn = new URLSearchParams(location.search).get("nav"); if (pn === "klasik" || pn === "rel") simpanLokal("sps_nav", pn); }
    if (bacaLokal("sps_ringkas") === "1") document.body.classList.add("ringkas");
    await SPS.i18n.siap;
    SPS.i18n.amati(document.body);
    const p = AWAL.pengguna;
    $("#tombolRingkas").innerHTML = ik("lipat", 18);
    $("#tombolRingkas").title = t("Ringkas / lebarkan menu samping") + " (Ctrl + \\)";
    $("#tombolRingkas").setAttribute("aria-label", t("Ringkas menu"));
    $("#tombolAkun").innerHTML = `<span class="avatar">${esc(inisial(p.nama))}</span>`;
    $("#tombolAkun").title = p.nama;
    $("#tombolAkun").setAttribute("aria-label", t("Akun") + ": " + p.nama);
    $("#bukaNav").innerHTML = ik("menu");
    $("#bukaBantuan").innerHTML = ik("bantuan");
    $("#bukaTab").innerHTML = ik("bukaTab", 18);
    $("#bukaLainnya").innerHTML = ik("lainnya");
    $("#bukaLainnya").onclick = () => {                // ponsel: isi menu = tombol bilah atas yang sedang tersedia
      const item = [["bukaUlasan", "komentar", "Komentar & rating"], ["bukaTelusur", "telusur", "Telusuri ke dashboard lain"],
                    ["bukaAi", "ai", "ald (Ctrl + I)"], ["bukaBantuan", "bantuan", "Cara pakai halaman ini"]]
        .filter(([id]) => !$("#" + id).hidden);
      const m = menuMengambang($("#bukaLainnya"), item.map(([id, ikon, label]) =>
        `<button type="button" data-tombol="${id}">${ik(ikon, 18)}<span>${esc(t(label))}</span></button>`).join(""));
      m.querySelectorAll("[data-tombol]").forEach(b => b.onclick = () => {
        m.classList.remove("tampil"); tirai.classList.remove("tampil", "bening"); $("#" + b.dataset.tombol).click();
      });
    };
    $("#ikonCari").innerHTML = ik("cari");
    $("#bukaPalet").insertAdjacentHTML("afterbegin", ik("cari", 18));
    $("#tutupLaci").innerHTML = ik("tutup");
    $("#teksCari").textContent = t("Cari atau jalankan perintah…");
    $("#bukaPalet").querySelector("kbd").textContent = /Mac|iPhone|iPad/.test(navigator.platform) ? "⌘ K" : "Ctrl K";
    $("#bukaPalet").onclick = () => bukaPalet();
    $("#bukaBantuan").onclick = () => bukaBantuan();
    $("#tutupLaci").onclick = tutupSemua;
    $("#tombolAkun").onclick = e => menuAkun(e.currentTarget);
    $("#tombolRingkas").onclick = ringkas;
    $("#bukaNav").onclick = () => { document.body.classList.add("laci-nav"); tirai.classList.add("tampil"); };
    $("#bukaTab").onclick = () => window.open(bingkai.hidden ? "/app/" : "/app/?p=" + encodeURIComponent(alamatBingkai), "_blank");
    document.querySelector(".merek").onclick = e => { e.preventDefault(); buka("beranda"); };

    const menu = await ambil("/api/v1/menu/");
    kumpulkanMenu(menu && menu.result);
    if (AWAL.pengguna.ai === false) ["Asisten AI", "Story"].forEach(x => boleh.delete(x));
    gambarNav();
    SPS.siapAi && SPS.siapAi();
    buka(awalDariUrl(), {dorong: false});
    history.replaceState({p: awalDariUrl()}, "", location.pathname + location.search);
  }
  // Pemberitahuan (@sebut & balasan komentar) + lencana komentar menunggu moderasi (Superadmin).
  // Titik di avatar = ada yang belum dibaca / ditinjau. Diperbarui tiap 2 menit.
  let NOTIF = {belum_dibaca: 0, daftar: []}, MENUNGGU = 0;
  const tandaAvatar = () => $("#tombolAkun").classList.toggle("ada-tugas", NOTIF.belum_dibaca > 0 || MENUNGGU > 0);
  async function lencanaModerasi() {
    NOTIF = (await ambil("/ulasan/api/notifikasi")) || NOTIF;
    tandaAvatar();
    if (!AWAL.pengguna.superadmin) return;
    const j = await ambil("/ulasan/api/menunggu");
    const n = (j && j.menunggu) || 0, a = document.querySelector('.nav [data-rute="moderasi"]');
    if (a) {
      let l = a.querySelector(".lencana-nav");
      if (!l) { l = document.createElement("span"); l.className = "lencana-nav"; a.appendChild(l); }
      l.textContent = n > 99 ? "99+" : n; l.hidden = !n;
      l.title = t("Komentar menunggu moderasi");
    }
    MENUNGGU = n; tandaAvatar();
  }

  mulai().then(() => { lencanaModerasi(); setInterval(lencanaModerasi, 120000); });
})();
