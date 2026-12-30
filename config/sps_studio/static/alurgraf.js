/* =============================================================================
   Studio Visual — KANVAS ALUR DATA v2 (Fase 3, PK 3.8 + 3.9; PK A: node sql; PK B: "Coba Prediksi")
     Node (sumber, bersihkan, gabung, union, pivot, unpivot, sql, hasil) + sisi yang disambung dengan seret.
     Node sql: query SQL bebas (hanya SELECT) atas satu/lebih node Sumber, dirujuk sebagai id node-nya sendiri;
     validasi (tabel di luar node_masuk, DDL/DML) di server (prep.periksa_sql), lihat docs/35.
     Panel properti juga menampilkan profil kolom & saran AI pembersihan untuk node terpilih (PK 3.9):
     saran tidak pernah dipasang otomatis, hanya diusulkan untuk diterima (jadi langkah `bersihkan` baru) atau ditolak.
     Node hasil juga punya tombol "Coba Prediksi" (PK B): latih model sederhana lalu simpan pendekatan terpilih
     sebagai node ml_prediksi baru (satu-satunya node yang boleh tersambung DARI hasil), murni catatan di kanvas.
     API: POST /studio/api/alur/pratinjau | POST /studio/api/alur/simpan | GET /studio/api/alur/muat
          POST /studio/api/alur/profil | POST /studio/api/alur/saran | POST /studio/api/alur/ml_prediksi
   Tanpa pustaka luar: node = <div>, sisi = <path> SVG (kurva). Warna lewat token CSS halaman (tema gelap
   ditangani bingkai.js dengan membalik warna halaman, jadi tidak ada warna gelap terpisah di sini).
   ============================================================================= */
"use strict";

(() => {
  const W = 176, H = 58, MAKS_NODE = 20, MAKS_NILAI_PIVOT = 30;
  const JENIS = {sumber: "Sumber", bersihkan: "Bersihkan", gabung: "Gabung", union: "Union", pivot: "Pivot", unpivot: "Unpivot", sql: "SQL", hasil: "Hasil", ml_prediksi: "ML Prediksi"};
  const JENIS_TOOLBAR = Object.fromEntries(Object.entries(JENIS).filter(([k]) => k !== "ml_prediksi"));   // ml_prediksi hanya dibuat lewat "Coba Prediksi", bukan tombol "+ Tambah node"
  const AWALAN = {sumber: "s", bersihkan: "b", gabung: "g", union: "u", pivot: "p", unpivot: "v", sql: "q", hasil: "h", ml_prediksi: "m"};
  const LANGKAH = {pilih: "Pilih kolom", ganti_nama: "Ganti nama", ubah_tipe: "Ubah tipe", bersihkan: "Bersihkan",
                   filter: "Filter baris", hitung: "Kolom hitung", agregasi: "Agregasi"};
  const OP = ["==", "!=", ">", "<", ">=", "<=", "IN", "NOT IN", "LIKE", "KOSONG", "TIDAK KOSONG"];
  const AKSI = {trim: "Hapus spasi tepi", besar: "HURUF BESAR", kecil: "huruf kecil", isi_kosong: "Isi nilai kosong"};
  const AGG = ["SUM", "AVG", "MIN", "MAX", "COUNT"];
  const TIPE = ["teks", "angka", "tanggal"];

  const G = {graf: {versi: 2, node: [], sisi: [], zona: []}, pilih: null, sisiPilih: null, zoom: 1, sambung: null, buka: null,
             galatServer: null, cache: new Map(), seqPratinjau: 0, seqProps: 0, siap: false, sql: false,
             profil: null, profilMemuat: null, profilGalat: null, saran: null, saranMemuat: null, saranGalat: null, saranNilai: false,
             banyak: new Set(), statusNode: {},
             mlTarget: null, ml: null, mlMemuat: null, mlGalat: null};               // banyak = seleksi kotak (multi-node) untuk "Kelompokkan jadi Zona"; statusNode = status pratinjau terakhir per node (PK D)
  const node = id => G.graf.node.find(n => n.id === id);
  const masukKe = id => G.graf.sisi.filter(e => e.ke === id);
  const zonaDari = id => (G.graf.zona || []).find(z => z.id === id);
  const tersembunyiLipat = () => {                 // id node yang disembunyikan karena zona-nya dilipat (PK D)
    const h = new Set();
    (G.graf.zona || []).forEach(z => { if (z.terlipat) G.graf.node.forEach(n => { if (n.zona_id === z.id) h.add(n.id); }); });
    return h;
  };
  const dua = n => n.jenis === "gabung" || n.jenis === "union";
  const slot = n => dua(n) ? ["kiri", "kanan"] : (n.jenis === "sumber" ? [] : (n.jenis === "sql" ? (n.node_masuk || []) : [null]));
  const dataset = id => Studio.awal.dataset.find(d => d.id === Number(id));
  const namaDs = id => dataset(id)?.nama || `dataset ${id}`;
  const nilaiKetik = v => { const t = String(v ?? "").trim(); return t !== "" && !isNaN(Number(t)) ? Number(t) : t; };

  /* ---------- Graf: operasi dasar ---------- */
  function idBaru(jenis) {
    for (let i = 1; ; i++) { const id = `${AWALAN[jenis]}${i}`; if (!node(id)) return id; }
  }
  function mencapai(dari, tujuan, lihat = new Set()) {           // apakah `tujuan` dapat dicapai dari `dari` lewat sisi keluar
    if (dari === tujuan) return true;
    if (lihat.has(dari)) return false;
    lihat.add(dari);
    return G.graf.sisi.some(e => e.dari === dari && mencapai(e.ke, tujuan, lihat));
  }
  function isiAwal(jenis) {
    return {
      sumber: () => {
        const lain = G.graf.node.find(n => n.jenis === "sumber" && dataset(n.dataset_id));
        const db = lain ? dataset(lain.dataset_id).database_id : null;
        const pilihan = Studio.awal.dataset.filter(d => db === null || d.database_id === db);
        const minta = Number(new URLSearchParams(location.search).get("dataset"));
        return {dataset_id: (pilihan.find(d => d.id === minta) || pilihan[0] || {}).id || null};
      },
      bersihkan: () => ({langkah: []}),
      gabung: () => ({tipe: "left", kunci: [], kolom: []}),
      union: () => ({semua: true}),
      pivot: () => ({kelompok: [], kolom: "", nilai: [], ukuran: {kolom: "", agg: "SUM"}}),
      unpivot: () => ({tetap: [], kolom: [], nama_kolom: "atribut", nama_nilai: "nilai", tipe: "teks"}),
      sql: () => ({sql_teks: "", node_masuk: []}),
      hasil: () => ({nama: ""}),
      ml_prediksi: () => ({kolom_target: "", pendekatan_terpilih: "", ringkasan_ai: ""}),
    }[jenis]();
  }
  function tempatKosong(dekatDari) {
    let x = dekatDari ? dekatDari.x + W + 70 : 40, y = dekatDari ? dekatDari.y : 40;
    const bentrok = () => G.graf.node.some(n => Math.abs(n.x - x) < W + 20 && Math.abs(n.y - y) < H + 16);
    for (let i = 0; bentrok() && i < 60; i++) y += H + 22;
    return {x, y};
  }
  function tambahNode(jenis) {
    if (G.graf.node.length >= MAKS_NODE) { Studio.notif(`Maksimal ${MAKS_NODE} node dalam satu alur.`, true); return null; }
    const sel = node(G.pilih);
    const n = {id: idBaru(jenis), jenis, ...isiAwal(jenis), ...tempatKosong(sel)};
    G.graf.node.push(n);
    // Node baru DISISIPKAN ke alur (bukan jadi cabang gantung): sumber -> [baru] -> hasil.
    const keHasil = sel && G.graf.sisi.filter(e => e.dari === sel.id && node(e.ke)?.jenis === "hasil");
    if (sel && sel.jenis !== "hasil" && !["sumber", "hasil", "sql"].includes(jenis) && keHasil.length === 1) {
      const h = node(keHasil[0].ke);
      G.graf.sisi = G.graf.sisi.filter(e => e !== keHasil[0]);
      Object.assign(n, {x: h.x, y: h.y});
      h.x += W + 70;
      sambungkan(sel.id, n.id, dua(n) ? "kiri" : undefined, true);
      sambungkan(n.id, h.id, undefined, true);
    } else if (sel && jenis === "sumber" && dua(sel) && !G.graf.sisi.some(e => e.ke === sel.id && e.sisi === "kanan")) {
      sambungkan(n.id, sel.id, "kanan", true);                    // sumber baru mengisi sisi kanan Gabung/Union
      Object.assign(n, {x: Math.max(40, sel.x - W - 90), y: sel.y + H + 40});   // di kiri-bawahnya, agar garis tidak memutar
    } else if (sel && sel.jenis !== "hasil" && jenis !== "sumber") sambungkan(sel.id, n.id, dua(n) ? "kiri" : undefined, true);
    pilihNode(n.id, true);
    ubah();
    return n;
  }
  function hapusNode(id) {
    G.graf.node = G.graf.node.filter(n => n.id !== id);
    G.graf.sisi = G.graf.sisi.filter(e => e.dari !== id && e.ke !== id);
    G.graf.node.forEach(n => { if (n.jenis === "sql" && (n.node_masuk || []).includes(id)) n.node_masuk = n.node_masuk.filter(x => x !== id); });
    if (G.pilih === id) G.pilih = null;
    G.sisiPilih = null;
    G.banyak.delete(id);
    delete G.statusNode[id];
    if (G.profil?.node === id) G.profil = null;
    if (G.profilGalat?.node === id) G.profilGalat = null;
    if (G.saran?.node === id) G.saran = null;
    if (G.saranGalat?.node === id) G.saranGalat = null;
    if (G.ml?.node === id) G.ml = null;
    if (G.mlGalat?.node === id) G.mlGalat = null;
    ubah();
  }

  /* ---------- Zona (PK D): pengelompokan visual node, murni kosmetik -- tidak ikut dikompilasi ---------- */
  function idZonaBaru() {
    for (let i = 1; ; i++) { const id = `z${i}`; if (!(G.graf.zona || []).some(z => z.id === id)) return id; }
  }
  function bukaDialogZona() {
    if (!G.banyak.size) return;
    Studio.dialog({
      judul: `Kelompokkan ${G.banyak.size} node jadi Zona`,
      isi: `<div class="agBaris"><label>Nama zona</label><div><input type="text" id="dlgZonaNama" value="Zona baru"></div></div>
            <div class="agBaris"><label>Warna</label><div><input type="color" id="dlgZonaWarna" value="#2B5DB0"></div></div>`,
      ok: "Buat",
      padaOk: () => {
        const nama = $("#dlgZonaNama").value.trim();
        if (!nama) { Studio.notif("Beri nama zona.", true); return false; }
        const warna = $("#dlgZonaWarna").value, zid = idZonaBaru();
        G.graf.zona = G.graf.zona || [];
        G.graf.zona.push({id: zid, nama, warna, terlipat: false});
        G.banyak.forEach(nid => { const n = node(nid); if (n) n.zona_id = zid; });
        G.banyak.clear();
        ubah(); renderBanyak();
      },
    });
  }
  function hapusZona(zid) {                                   // zona hilang; anggotanya TETAP ada di kanvas, hanya keluar dari zona
    G.graf.node.forEach(n => { if (n.zona_id === zid) delete n.zona_id; });
    G.graf.zona = (G.graf.zona || []).filter(z => z.id !== zid);
    ubah();
  }
  function lipatZona(zid) {
    const z = zonaDari(zid);
    if (!z) return;
    z.terlipat = !z.terlipat;
    gambar();
  }
  function keluarZona(nid) {
    const n = node(nid);
    if (n) delete n.zona_id;
    ubah();
  }
  function renderBanyak() {
    const bar = $("#agBanyak");
    if (!bar) return;
    bar.hidden = G.banyak.size === 0;
    if (!bar.hidden) $("#agBanyakJml").textContent = `${G.banyak.size} node terpilih`;
  }
  /** Sambungkan dari -> ke. Mengembalikan teks galat (atau null bila berhasil). */
  function sambungkan(dari, ke, sisi, diam = false) {
    const a = node(dari), b = node(ke);
    const tolak = pesan => { if (!diam) Studio.notif(esc(pesan), true); G.galatServer = null; return pesan; };
    if (!a || !b) return tolak("Node tidak ditemukan.");
    if (dari === ke) return tolak("Node tidak boleh tersambung ke dirinya sendiri.");
    if (a.jenis === "hasil") return tolak("Hasil adalah ujung alur: tidak punya sisi keluar.");
    if (b.jenis === "sumber") return tolak("Sumber tidak punya sisi masuk.");
    if (b.jenis === "ml_prediksi") return tolak("Node ML Prediksi hanya dibuat lewat tombol \"Coba Prediksi\" di node Hasil.");
    if (mencapai(ke, dari)) return tolak("Sambungan ini membuat alur berputar (siklus). Alur harus searah.");
    if (dua(b)) {
      const terisi = masukKe(ke).map(e => e.sisi);
      sisi = sisi || (!terisi.includes("kiri") ? "kiri" : (!terisi.includes("kanan") ? "kanan" : "kanan"));
      G.graf.sisi = G.graf.sisi.filter(e => !(e.ke === ke && e.sisi === sisi));
    } else if (b.jenis === "sql") {
      if (a.jenis !== "sumber") return tolak("Node SQL hanya menerima sisi masuk dari node Sumber.");
      if ((b.node_masuk || []).includes(dari)) return tolak("Sumber ini sudah dipakai di node SQL ini.");
      b.node_masuk = [...(b.node_masuk || []), dari];
      sisi = dari;
    } else {
      sisi = undefined;
      G.graf.sisi = G.graf.sisi.filter(e => e.ke !== ke);
    }
    G.graf.sisi.push(sisi ? {dari, ke, sisi} : {dari, ke});
    if (!diam) ubah();
    return null;
  }
  /** Hapus satu sisi (lewat index-nya di G.graf.sisi); jaga node_masuk node sql tujuan tetap sinkron. */
  function hapusSisi(i) {
    const e = G.graf.sisi[i];
    if (e) {
      const b = node(e.ke);
      if (b && b.jenis === "sql") b.node_masuk = (b.node_masuk || []).filter(x => x !== e.dari);
    }
    G.graf.sisi.splice(i, 1);
  }

  /* ---------- Validasi di sisi klien (cermin alur.periksa; server tetap yang menentukan) ---------- */
  function validasi(graf = G.graf) {
    const hasil = [], tambah = (n, pesan, tingkat = "galat") => hasil.push({node: n, pesan, tingkat});
    const idx = Object.fromEntries(graf.node.map(n => [n.id, n]));
    if (graf.node.length > MAKS_NODE) tambah(null, `Alur punya ${graf.node.length} node; batasnya ${MAKS_NODE}.`);
    const masuk = Object.fromEntries(graf.node.map(n => [n.id, []]));
    const keluar = Object.fromEntries(graf.node.map(n => [n.id, 0]));
    graf.sisi.forEach(e => { if (masuk[e.ke] && idx[e.dari]) { masuk[e.ke].push(e); keluar[e.dari] += 1; } });
    graf.node.forEach(n => {
      const m = masuk[n.id], j = n.jenis, nm = `${JENIS[j]} ${n.id}`;
      if (j === "sumber") {
        if (!dataset(n.dataset_id)) tambah(n.id, `${nm}: pilih dataset.`);
      } else if (dua(n)) {
        if (m.length !== 2 || new Set(m.map(e => e.sisi)).size !== 2) tambah(n.id, `${nm}: harus menerima tepat 2 sisi masuk (kiri dan kanan).`);
      } else if (j === "sql") {
        const ingin = n.node_masuk || [];
        if (!ingin.length) tambah(n.id, `${nm}: pilih minimal satu node Sumber.`);
        else if (new Set(ingin).size !== ingin.length) tambah(n.id, `${nm}: ada node sumber dipakai dua kali.`);
        else if (m.length !== ingin.length || !ingin.every(w => m.some(e => e.dari === w))) tambah(n.id, `${nm}: sambungan belum sesuai node sumber yang dipilih.`);
        ingin.forEach(w => { const wn = idx[w]; if (!wn || wn.jenis !== "sumber") tambah(n.id, `${nm}: '${w}' harus node Sumber.`); });
        if (!String(n.sql_teks || "").trim()) tambah(n.id, `${nm}: isi query SQL.`);
      } else if (m.length !== 1) tambah(n.id, `${nm}: harus menerima tepat 1 sisi masuk (sekarang ${m.length}).`);
      if (j === "gabung" && !(n.kunci || []).length) tambah(n.id, `${nm}: tentukan minimal satu pasangan kolom kunci.`);
      if (j === "gabung" && (n.kunci || []).some(k => !k.kiri || !k.kanan)) tambah(n.id, `${nm}: ada pasangan kunci yang belum lengkap.`);
      if (j === "pivot" && !(Array.isArray(n.nilai) && n.nilai.length >= 1 && n.nilai.length <= MAKS_NILAI_PIVOT)) tambah(n.id, `${nm}: butuh 1-${MAKS_NILAI_PIVOT} nilai yang menjadi kolom baru.`);
      if (j === "pivot" && !n.kolom) tambah(n.id, `${nm}: pilih kolom pivot.`);
      if (j === "unpivot" && !(n.kolom || []).length) tambah(n.id, `${nm}: pilih minimal satu kolom yang dijadikan baris.`);
      if (j !== "hasil" && j !== "sumber" && j !== "ml_prediksi" && !keluar[n.id] && graf.node.length > 1) tambah(n.id, `${nm}: belum tersambung ke node berikutnya.`, "peringatan");
      if (j === "sumber" && !keluar[n.id] && graf.node.length > 1) tambah(n.id, `${nm}: belum tersambung ke mana pun.`, "peringatan");
    });
    // siklus (Kahn)
    const derajat = Object.fromEntries(graf.node.map(n => [n.id, masuk[n.id].length])), antre = graf.node.filter(n => !derajat[n.id]).map(n => n.id);
    let diproses = 0;
    while (antre.length) {
      const x = antre.shift(); diproses += 1;
      graf.sisi.filter(e => e.dari === x && idx[e.ke]).forEach(e => { if (--derajat[e.ke] === 0) antre.push(e.ke); });
    }
    if (diproses < graf.node.length) tambah(null, `Alur berputar (siklus) antara: ${graf.node.filter(n => derajat[n.id] > 0).map(n => n.id).join(", ")}.`);
    // hasil & database
    const daftarHasil = graf.node.filter(n => n.jenis === "hasil");
    if (!daftarHasil.length) tambah(null, "Alur butuh minimal satu node Hasil.");
    const dipakai = new Set();
    daftarHasil.forEach(n => {
      const nama = String(n.nama || "").trim().toLowerCase();
      if (!nama) tambah(n.id, `Hasil ${n.id}: beri nama dataset hasil (huruf kecil, angka, garis bawah).`, "simpan");
      else if (dipakai.has(nama)) tambah(n.id, `Hasil ${n.id}: nama "${nama}" dipakai hasil lain.`);
      dipakai.add(nama);
    });
    const db = new Set(graf.node.filter(n => n.jenis === "sumber" && dataset(n.dataset_id)).map(n => dataset(n.dataset_id).database_id));
    if (db.size > 1) tambah(null, "Semua sumber dalam satu alur harus berada di database yang sama.");
    return hasil;
  }
  const adaGalat = daftar => daftar.some(g => g.tingkat === "galat");

  /* ---------- Subgraf & API ---------- */
  function leluhur(id) {
    const himpunan = new Set(), tumpuk = [id];
    while (tumpuk.length) {
      const x = tumpuk.pop();
      if (himpunan.has(x)) continue;
      himpunan.add(x); masukKe(x).forEach(e => tumpuk.push(e.dari));
    }
    return himpunan;
  }
  /** Graf kecil sampai node `id` (dengan hasil sementara bila id bukan hasil) supaya pratinjau tidak terhalang bagian lain yang belum lengkap. */
  function subgraf(id, {ganti = null, posisi = false} = {}) {
    const him = leluhur(id);
    const salin = n => { const c = JSON.parse(JSON.stringify(ganti && ganti.id === n.id ? ganti : n)); if (!posisi) { delete c.x; delete c.y; } delete c.zona_id; return c; };
    const daftar = G.graf.node.filter(n => him.has(n.id)).map(salin);
    const sisi = G.graf.sisi.filter(e => him.has(e.ke) && him.has(e.dari)).map(e => ({...e}));
    if (node(id)?.jenis !== "hasil") { daftar.push({id: "hpratinjau", jenis: "hasil", nama: "pratinjau"}); sisi.push({dari: id, ke: "hpratinjau"}); }
    return {versi: 2, node: daftar, sisi};
  }
  function pratinjauApi(id, opsi) {
    const graf = subgraf(id, opsi), kunci = JSON.stringify([graf, id]);
    if (!G.cache.has(kunci)) {
      if (G.cache.size > 60) G.cache.clear();
      const p = Studio.api("/studio/api/alur/pratinjau", {graf, node: id});
      G.cache.set(kunci, p);
      p.catch(() => G.cache.delete(kunci));                    // galat tidak disimpan: percobaan berikut dihitung ulang
    }
    return G.cache.get(kunci);
  }
  const kolomDari = async (id, opsi) => { try { return (await pratinjauApi(id, opsi)).kolom; } catch (e) { return []; } };

  /* ---------- Penataan (Rapikan) ---------- */
  function rapikan() {
    const tingkat = {}, lihat = new Set();
    const hitung = id => {
      if (tingkat[id] !== undefined) return tingkat[id];
      if (lihat.has(id)) return 0;
      lihat.add(id);
      tingkat[id] = Math.max(-1, ...masukKe(id).map(e => hitung(e.dari))) + 1;
      return tingkat[id];
    };
    G.graf.node.forEach(n => hitung(n.id));
    const lajur = {};
    G.graf.node.forEach(n => { (lajur[tingkat[n.id]] = lajur[tingkat[n.id]] || []).push(n); });
    Object.entries(lajur).forEach(([t, daftar]) => daftar.forEach((n, i) => { n.x = 40 + t * (W + 70); n.y = 40 + i * (H + 26); }));
  }

  /* ---------- Gambar kanvas ---------- */
  const ringkasNode = n => ({
    sumber: () => namaDs(n.dataset_id),
    bersihkan: () => `${(n.langkah || []).length} langkah`,
    gabung: () => `${n.tipe || "inner"} · ${(n.kunci || []).length} kunci`,
    union: () => n.semua === false ? "UNION (tanpa duplikat)" : "UNION ALL",
    pivot: () => n.kolom ? `kolom ${n.kolom}` : "belum diatur",
    unpivot: () => `${(n.kolom || []).length} kolom jadi baris`,
    sql: () => `${(n.node_masuk || []).length} sumber`,
    hasil: () => n.nama || "(belum bernama)",
    ml_prediksi: () => n.kolom_target ? `Target: ${n.kolom_target}` : "belum diatur",
  }[n.jenis])();
  const fracMasuk = (n, sisi) => {
    if (dua(n)) return sisi === "kanan" ? 0.72 : 0.28;
    if (n.jenis === "sql") {
      const daftar = n.node_masuk || [], i = daftar.indexOf(sisi), total = Math.max(1, daftar.length);
      return total === 1 ? 0.5 : 0.15 + (Math.max(0, i) / (total - 1)) * 0.7;
    }
    return 0.5;
  };
  const titikMasuk = (n, sisi) => ({x: n.x, y: n.y + H * fracMasuk(n, sisi)});
  const titikKeluar = n => ({x: n.x + W, y: n.y + H / 2});
  const kurva = (a, b) => { const d = Math.max(50, Math.abs(b.x - a.x) / 2); return `M${a.x},${a.y} C${a.x + d},${a.y} ${b.x - d},${b.y} ${b.x},${b.y}`; };

  const statusKelas = id => (G.statusNode[id] || {}).tingkat || "belum";
  const statusJudul = id => {
    const s = G.statusNode[id];
    if (!s) return "Belum dijalankan (belum dipratinjau)";
    return s.tingkat === "ok" ? "Pratinjau terakhir berhasil" : `Pratinjau terakhir gagal: ${s.pesan || ""}`;
  };
  function zonaHtml() {
    const grup = {};
    G.graf.node.forEach(n => { if (n.zona_id) (grup[n.zona_id] = grup[n.zona_id] || []).push(n); });
    return (G.graf.zona || []).map(z => {
      const anggota = grup[z.id] || [];
      if (!anggota.length) return "";
      const minX = Math.min(...anggota.map(n => n.x)) - 16, minY = Math.min(...anggota.map(n => n.y)) - 34;
      const maxX = Math.max(...anggota.map(n => n.x + W)) + 16, maxY = Math.max(...anggota.map(n => n.y + H)) + 16;
      const lebar = maxX - minX, tinggi = z.terlipat ? 28 : maxY - minY;
      return `<div class="agZona${z.terlipat ? " lipat" : ""}" data-zona="${esc(z.id)}" style="left:${minX}px;top:${minY}px;width:${lebar}px;height:${tinggi}px;--zwarna:${esc(z.warna || "#2B5DB0")}">
        <div class="agZonaKepala">
          <button type="button" class="agZonaLipat" data-lipat="${esc(z.id)}" aria-label="${z.terlipat ? "Buka" : "Lipat"} zona ${esc(z.nama)}" aria-expanded="${!z.terlipat}">${z.terlipat ? "▸" : "▾"}</button>
          <span class="agZonaNama">${esc(z.nama)}</span><span class="ket">${anggota.length} node</span>
          <button type="button" class="agZonaHapus" data-hapuszona="${esc(z.id)}" aria-label="Hapus zona ${esc(z.nama)} (node tidak ikut terhapus)">✕</button>
        </div></div>`;
    }).join("");
  }
  function gambar() {
    const wadah = $("#agDunia");
    if (!wadah) return;
    const galat = G.galat || [];
    const berGalat = new Set(galat.filter(g => g.node && g.tingkat === "galat").map(g => g.node));
    const berPeringatan = new Set(galat.filter(g => g.node && g.tingkat !== "galat").map(g => g.node));
    const lebar = Math.max(900, ...G.graf.node.map(n => n.x + W + 80)), tinggi = Math.max(420, ...G.graf.node.map(n => n.y + H + 80));
    $("#agSkala").style.width = lebar * G.zoom + "px"; $("#agSkala").style.height = tinggi * G.zoom + "px";
    wadah.style.width = lebar + "px"; wadah.style.height = tinggi + "px"; wadah.style.transform = `scale(${G.zoom})`;
    const tersembunyi = tersembunyiLipat();
    const simpul = G.graf.node.filter(n => !tersembunyi.has(n.id)).map(n => {
      const masuk = slot(n).map(s => `<span class="agPort masuk" data-sisi="${esc(s || "")}" style="top:${H * fracMasuk(n, s) - 7}px" title="${esc(s ? `Sisi masuk ${s}` : "Sisi masuk")}"></span>`).join("");
      const keluar = (n.jenis === "hasil" || n.jenis === "ml_prediksi") ? "" : `<span class="agPort keluar" style="top:${H / 2 - 7}px" title="Seret dari sini ke sisi masuk node lain"></span>`;
      const tanda = berGalat.has(n.id) ? " galat" : (berPeringatan.has(n.id) ? " peringatan" : "");
      const sel = G.pilih === n.id;
      return `<div class="agNode j-${n.jenis}${sel ? " pilih" : ""}${G.banyak.has(n.id) ? " banyak" : ""}${tanda}" data-id="${esc(n.id)}" tabindex="0" role="button" aria-pressed="${sel}"
        aria-label="${esc(`${JENIS[n.jenis]} ${n.id}: ${ringkasNode(n)}${berGalat.has(n.id) ? ". Ada masalah" : ""}`)}"
        style="left:${n.x}px;top:${n.y}px;width:${W}px;height:${H}px"><span class="agJ"><span class="agJLabel"><span class="agTitik ${statusKelas(n.id)}" title="${esc(statusJudul(n.id))}"></span>${esc(JENIS[n.jenis])}</span><span class="agId">${esc(n.id)}</span></span>
        <span class="agR">${esc(ringkasNode(n))}</span>${masuk}${keluar}</div>`;
    }).join("");
    wadah.innerHTML = `<svg id="agSvg" width="${lebar}" height="${tinggi}" aria-hidden="true"><defs><marker id="agPanah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="agPanah"/></marker></defs><g id="agSisi"></g><path id="agSementara" class="agSisi sementara" d=""></path></svg>${zonaHtml()}${simpul}`;
    $$("[data-lipat]", wadah).forEach(b => b.onclick = e => { e.stopPropagation(); lipatZona(b.dataset.lipat); });
    $$("[data-hapuszona]", wadah).forEach(b => b.onclick = e => { e.stopPropagation(); hapusZona(b.dataset.hapuszona); });
    gambarSisi();
    $("#agNol").hidden = G.graf.node.length > 0;
  }
  function gambarSisi() {
    const g = $("#agSisi");
    if (!g) return;
    const tersembunyi = tersembunyiLipat();
    g.innerHTML = G.graf.sisi.map((e, i) => {
      const a = node(e.dari), b = node(e.ke);
      if (!a || !b || tersembunyi.has(e.dari) || tersembunyi.has(e.ke)) return "";
      const d = kurva(titikKeluar(a), titikMasuk(b, e.sisi));
      return `<g class="agSisiG${G.sisiPilih === i ? " pilih" : ""}" data-i="${i}"><path class="agHit" d="${d}"/><path class="agSisi" d="${d}" marker-end="url(#agPanah)"/></g>`;
    }).join("");
  }
  function tandaiPilih() {
    $$("#agDunia .agNode").forEach(el => { const s = el.dataset.id === G.pilih; el.classList.toggle("pilih", s); el.setAttribute("aria-pressed", s); el.classList.toggle("banyak", G.banyak.has(el.dataset.id)); });
    $$("#agSisi .agSisiG").forEach(el => el.classList.toggle("pilih", Number(el.dataset.i) === G.sisiPilih));
  }
  function pilihNode(id, tanpaGambar) {
    G.pilih = id; G.sisiPilih = null; G.buka = null; G.banyak.clear(); renderBanyak();
    if (!tanpaGambar) tandaiPilih();
    renderProps(); jadwalPratinjau();
    $("#agHapus").disabled = !id;
  }

  /* ---------- Validasi tampil ---------- */
  function renderValidasi() {
    G.galat = validasi();
    const daftar = [...(G.galatServer ? [{node: G.galatServer.node, pesan: `Server: ${G.galatServer.pesan}`, tingkat: "galat"}] : []), ...G.galat];
    const ul = $("#agValidasi");
    const galat = daftar.filter(g => g.tingkat === "galat").length, peringatan = daftar.length - galat;
    $("#agStatus").className = "agStatus " + (galat ? "galat" : (peringatan ? "peringatan" : "ok"));
    $("#agStatus").textContent = galat ? `${galat} masalah` : (peringatan ? `${peringatan} catatan` : "Alur valid");
    ul.innerHTML = daftar.length ? daftar.map((g, i) => `<li class="${g.tingkat}"><button type="button" class="teks" data-g="${i}" ${g.node ? "" : "disabled"}>${esc(g.pesan)}</button></li>`).join("")
      : `<li class="ok">Tidak ada masalah. Alur siap dipratinjau dan disimpan.</li>`;
    $$("button[data-g]", ul).forEach(b => b.onclick = () => { const g = daftar[Number(b.dataset.g)]; if (g.node && node(g.node)) { pilihNode(g.node); $(`#agDunia .agNode[data-id="${g.node}"]`)?.focus(); } });
  }
  function ubah({tanpaProps = false, tanpaPratinjau = false} = {}) {
    G.galatServer = null;
    renderValidasi(); gambar();
    if (!tanpaProps) renderProps();
    if (!tanpaPratinjau) jadwalPratinjau();
    $("#agHapus").disabled = !G.pilih;
    tombolSimpan();
  }
  function tombolSimpan() {
    const bisa = Studio.awal.izin.dataset, hasil = G.graf.node.filter(n => n.jenis === "hasil");
    $("#agSimpan").disabled = !bisa || !hasil.length;
    $("#agSimpanSemua").hidden = hasil.length < 2;
    $("#agSimpanSemua").disabled = !bisa;
    const sel = node(G.pilih);
    $("#agSimpan").textContent = sel?.jenis === "hasil" || hasil.length < 2 ? "Simpan hasil" : "Simpan hasil terpilih";
    $("#agSimpan").title = bisa ? "" : "Butuh kemampuan 'Kelola dataset' (Pusat Kendali → Hak akses)";
  }

  /* ---------- Pratinjau baris di node terpilih ---------- */
  const jadwalPratinjau = Studio.tunda(async () => {
    const id = G.pilih, tabel = $("#agTabel"), info = $("#agInfo"), seq = ++G.seqPratinjau;
    if (!id || !node(id)) { tabel.innerHTML = `<p class="ket agKosong">Klik sebuah node untuk melihat contoh barisnya.</p>`; info.textContent = ""; $("#agSql").textContent = ""; return; }
    if (node(id).jenis === "ml_prediksi") { tabel.innerHTML = `<p class="ket agKosong">Node ML Prediksi tidak punya pratinjau baris sendiri: lihat ringkasannya di panel Properti.</p>`; info.textContent = ""; $("#agSql").textContent = ""; return; }
    const masalah = validasi(subgraf(id)).filter(g => g.tingkat === "galat" && g.node !== "hpratinjau");
    if (masalah.length) {
      tabel.innerHTML = `<p class="ket agKosong">Lengkapi dulu node ini: ${esc(masalah[0].pesan)}</p>`; info.textContent = ""; return;
    }
    info.textContent = "Memproses…";
    try {
      const h = await pratinjauApi(id);
      if (seq !== G.seqPratinjau) return;
      tabel.innerHTML = Studio.tabelHtml(h.kolom, h.baris, 100);
      $("#agSql").textContent = h.sql || "";
      info.textContent = `${node(id).id} · ${h.kolom.length} kolom · ${fmtPenuh.format(h.baris.length)} baris contoh (sesuai hak akses Anda)`;
      G.statusNode[id] = {tingkat: "ok"};                 // status eksekusi terakhir node (titik warna di kanvas, PK D)
      if (G.galatServer?.dari === "pratinjau") { G.galatServer = null; renderValidasi(); }
      gambar();
    } catch (e) {
      if (seq !== G.seqPratinjau) return;
      tabel.innerHTML = `<p class="ket agKosong" style="color:var(--merah)">${esc(e.message)}</p>`; info.textContent = "";
      G.statusNode[id] = {tingkat: "gagal", pesan: e.message};
      galatDariServer(e.message, "pratinjau");
    }
  }, 300);
  function galatDariServer(pesan, dari) {
    const m = [...String(pesan).matchAll(/'([A-Za-z][A-Za-z0-9_]*)'/g)].map(x => x[1]).find(i => node(i));
    G.galatServer = {pesan, node: m || null, dari};
    renderValidasi(); gambar();
  }

  /* ---------- Panel properti ---------- */
  const opsiHtml = (daftar, pilih, kosong) => (kosong ? `<option value="">${esc(kosong)}</option>` : "") +
    daftar.map(k => `<option value="${esc(k)}" ${String(k) === String(pilih) ? "selected" : ""}>${esc(k)}</option>`).join("");
  const cekHtml = (daftar, pilih, f) => `<div class="agCek">${daftar.length ? daftar.map(k => `<label><input type="checkbox" data-f="${f}" value="${esc(k)}" ${(pilih || []).includes(k) ? "checked" : ""}> ${esc(k)}</label>`).join("") : `<span class="ket">Kolom belum diketahui (hubungkan sisi masuk).</span>`}</div>`;
  const baris = (label, isi) => `<div class="agBaris"><label>${label}</label><div>${isi}</div></div>`;
  const ambil = (obj, jalur) => jalur.split(".").reduce((o, k) => o?.[k], obj);
  const taruh = (obj, jalur, v) => { const p = jalur.split("."); const akhir = p.pop(); p.reduce((o, k) => (o[k] = o[k] || {}), obj)[akhir] = v; };

  /** Spesifikasi medan per jenis node/langkah: [nama, label, tipe, opsi]. Tipe: kolom, banyak, teks, area, opsi, cek, daftar, ukuran, kunci. */
  function spesifikasi(n, kol) {
    return {
      gabung: [["tipe", "Cara gabung", "opsi", ["left", "inner"]], ["kunci", "Kolom kunci", "kunci"], ["kolom", "Kolom diambil (kosong = semua)", "banyak", kol.kanan]],
      union: [["semua", "Pertahankan duplikat (UNION ALL)", "cek"]],
      pivot: [["kelompok", "Kelompokkan per", "banyak", kol.satu], ["kolom", "Kolom pivot", "kolom", kol.satu], ["nilai", `Nilai jadi kolom (maks. ${MAKS_NILAI_PIVOT}, pisah koma)`, "daftar"],
              ["ukuran.kolom", "Ukuran: kolom", "kolom", kol.satu], ["ukuran.agg", "Ukuran: agregasi", "opsi", AGG]],
      unpivot: [["tetap", "Kolom tetap", "banyak", kol.satu], ["kolom", "Kolom dijadikan baris", "banyak", kol.satu], ["nama_kolom", "Nama kolom atribut", "teks"],
                ["nama_nilai", "Nama kolom nilai", "teks"], ["tipe", "Tipe nilai", "opsi", TIPE]],
      hasil: [["nama", "Nama dataset hasil", "teks"]],
    }[n.jenis] || [];
  }
  function specLangkah(l, kolom) {
    return {
      pilih: [["kolom", "Kolom dipakai", "banyak", kolom]],
      ganti_nama: [["dari", "Kolom", "kolom", kolom], ["ke", "Nama baru", "teks"]],
      ubah_tipe: [["kolom", "Kolom", "kolom", kolom], ["tipe", "Tipe", "opsi", TIPE]],
      bersihkan: [["kolom", "Kolom", "kolom", kolom], ["aksi", "Aksi", "opsi", Object.keys(AKSI), AKSI], ["nilai", "Nilai pengganti", "teks"]],
      filter: [["kolom", "Kolom", "kolom", kolom], ["op", "Operator", "opsi", OP], ["nilai", "Nilai (IN: pisah koma)", "nilaifilter"]],
      hitung: [["nama", "Nama kolom", "teks"], ["rumus", "Rumus", "area"]],
      agregasi: [["kelompok", "Kelompokkan per", "banyak", kolom], ["ukuran", "Ukuran", "ukuran", kolom]],
    }[l.jenis] || [];
  }
  function medanHtml(obj, spec, kol = {}) {
    return spec.map(([f, label, tipe, opsi, label2]) => {
      const v = ambil(obj, f);
      const isi = {
        teks: () => `<input type="text" data-f="${f}" value="${esc(v ?? "")}">`,
        area: () => `<textarea data-f="${f}" rows="2">${esc(v ?? "")}</textarea>`,
        cek: () => `<label><input type="checkbox" data-f="${f}" ${v !== false ? "checked" : ""}> ${esc(label)}</label>`,
        opsi: () => `<select data-f="${f}">${(opsi || []).map(o => `<option value="${esc(o)}" ${o === v ? "selected" : ""}>${esc(label2?.[o] || o)}</option>`).join("")}</select>`,
        kolom: () => `<select data-f="${f}">${opsiHtml(opsi || [], v, "Pilih kolom…")}</select>`,
        banyak: () => cekHtml(opsi || [], v, f),
        daftar: () => `<input type="text" data-f="${f}" data-daftar="1" value="${esc((v || []).join(", "))}" placeholder="mis. 2023, 2024">`,
        nilaifilter: () => `<input type="text" data-f="${f}" data-nilaifilter="1" value="${esc(Array.isArray(v) ? v.join(", ") : (v ?? ""))}">`,
        ukuran: () => `<div data-f="${f}" data-ukuran="1">${((v && v.length) ? v : [{kolom: (opsi || [])[0], agg: "SUM"}]).map(u => `<div class="agPasang"><select class="uAgg">${opsiHtml(AGG, u.agg)}</select><select class="uKolom">${opsiHtml(opsi || [], u.kolom)}</select></div>`).join("")}</div><button type="button" class="kecil" data-aksi="tambahUkuran">Tambah ukuran</button>`,
        kunci: () => `<div data-f="${f}" data-kunci="1">${(v || []).map(k => kunciHtml(k, kol)).join("")}</div><button type="button" class="kecil" data-aksi="tambahKunci">Tambah kunci</button>`,
      }[tipe]();
      return tipe === "cek" ? baris("", isi) : baris(esc(label), isi);
    }).join("");
  }
  const kunciHtml = (k, kol) => `<div class="agPasang kunci"><select class="kKiri" aria-label="Kolom kiri">${opsiHtml(kol.kiri || [], k.kiri, "kiri…")}</select><span>=</span><select class="kKanan" aria-label="Kolom kanan">${opsiHtml(kol.kanan || [], k.kanan, "kanan…")}</select><button type="button" class="kecil" data-aksi="hapusKunci" aria-label="Hapus pasangan kunci">✕</button></div>`;
  /** Baca medan dari panel ke objek (obj) menurut spec. */
  function bacaMedan(wadah, obj, spec) {
    spec.forEach(([f, , tipe]) => {
      const el = $(`[data-f="${f}"]`, wadah);
      if (!el) return;
      const nilai = {
        teks: () => el.value.trim(), area: () => el.value.trim(), opsi: () => el.value, kolom: () => el.value,
        cek: () => el.checked,
        banyak: () => $$(`input[data-f="${f}"]:checked`, wadah).map(c => c.value),
        daftar: () => el.value.split(",").map(s => s.trim()).filter(Boolean).map(nilaiKetik),
        nilaifilter: () => { const op = $('[data-f="op"]', wadah)?.value; return op === "IN" || op === "NOT IN" ? el.value.split(",").map(nilaiKetik).filter(x => x !== "") : nilaiKetik(el.value); },
        ukuran: () => $$(".agPasang", el).map(r => ({kolom: $(".uKolom", r).value, agg: $(".uAgg", r).value})),
        kunci: () => $$(".agPasang", el).map(r => ({kiri: $(".kKiri", r).value, kanan: $(".kKanan", r).value})),
      }[tipe]();
      taruh(obj, f, nilai);
    });
  }

  function ringkasLangkah(l) {
    const j = v => Array.isArray(v) ? v.join(", ") : (v ?? "");
    return ({pilih: () => `${(l.kolom || []).length} kolom`, ganti_nama: () => `${l.dari} → ${l.ke}`, ubah_tipe: () => `${l.kolom}: ${l.tipe}`,
      bersihkan: () => `${l.kolom}: ${AKSI[l.aksi] || l.aksi}`, filter: () => `${l.kolom} ${l.op} ${j(l.nilai)}`, hitung: () => `${l.nama} = ${l.rumus}`,
      agregasi: () => `per ${j(l.kelompok) || "semua"}`}[l.jenis] || (() => ""))();
  }

  async function renderProps() {
    const p = $("#agProps"), n = node(G.pilih), seq = ++G.seqProps;
    p.oninput = p.onchange = p.onclick = null;
    if (!n) { p.innerHTML = `<p class="ket">Pilih node untuk mengatur isinya. Seret titik di sisi kanan node ke titik di sisi kiri node lain untuk menyambung.</p>`; return; }
    if (n.jenis === "ml_prediksi") {
      p.innerHTML = `<div class="agJudul"><b>${esc(JENIS[n.jenis])} ${esc(n.id)}</b><button type="button" class="teks" id="agHapusProps">Hapus node</button></div>${mlNodeHtml(n)}`;
      $("#agHapusProps").onclick = () => hapusNode(n.id);
      return;
    }
    p.innerHTML = `<div class="agJudul"><b>${esc(JENIS[n.jenis])} ${esc(n.id)}</b></div><p class="ket">Memuat kolom…</p>`;
    const kol = {kiri: [], kanan: [], satu: []};
    if (n.jenis !== "sumber") {
      const m = masukKe(n.id), dari = s => m.find(e => (e.sisi || null) === s)?.dari;
      if (dua(n)) { [kol.kiri, kol.kanan] = await Promise.all([dari("kiri") ? kolomDari(dari("kiri")) : [], dari("kanan") ? kolomDari(dari("kanan")) : []]); }
      else if (m[0]) kol.satu = await kolomDari(m[0].dari);
      if (seq !== G.seqProps) return;
    }
    let isi = "";
    if (n.jenis === "sumber") {
      const lain = G.graf.node.find(x => x.jenis === "sumber" && x.id !== n.id && dataset(x.dataset_id));
      const db = lain ? dataset(lain.dataset_id).database_id : null;
      const pilihan = Studio.awal.dataset.filter(d => db === null || d.database_id === db);
      isi = baris("Dataset", `<select data-f="dataset_id"><option value="">Pilih dataset…</option>${pilihan.map(d => `<option value="${d.id}" ${d.id === Number(n.dataset_id) ? "selected" : ""}>${esc(d.nama)}</option>`).join("")}</select>`) +
        (lain ? `<p class="ket">Hanya dataset di database yang sama dengan sumber lain yang bisa dipakai.</p>` : "") +
        (dataset(n.dataset_id) ? `<button type="button" class="kecil" id="agBuatChart">Buat chart dari sini</button>` : "");
    } else if (n.jenis === "sql") {
      const sumberLain = G.graf.node.filter(x => x.jenis === "sumber" && x.id !== n.id);
      isi = baris("Node sumber dipakai", sumberLain.length
          ? `<div class="agCek">${sumberLain.map(x => `<label><input type="checkbox" data-sqlmasuk="${esc(x.id)}" ${(n.node_masuk || []).includes(x.id) ? "checked" : ""}> ${esc(x.id)} · ${esc(namaDs(x.dataset_id))}</label>`).join("")}</div>`
          : `<span class="ket">Belum ada node Sumber di alur ini.</span>`) +
        baris("Query SQL", `<textarea data-f="sql_teks" rows="6" spellcheck="false" style="font-family:monospace">${esc(n.sql_teks || "")}</textarea>`) +
        `<p class="ket">Rujuk node sumber di atas sebagai nama tabel persis id-nya (mis. <code>${esc((n.node_masuk || [])[0] || "s1")}</code>). Hanya SELECT yang diizinkan; tabel di luar daftar di atas ditolak, begitu juga DDL/DML. Kolom hasil wajib diberi nama eksplisit (tanpa <code>SELECT *</code>).</p>` +
        `<button type="button" class="kedua" id="agSqlJalankan">Jalankan</button>`;
    } else if (n.jenis === "bersihkan") {
      isi = `<div class="agLangkah" role="list">${(n.langkah || []).map((l, i) => `<div class="agLs ${G.buka === i ? "buka" : ""}" role="listitem">
          <button type="button" class="agLsKepala" data-buka="${i}" aria-expanded="${G.buka === i}"><b>${i + 1}. ${esc(LANGKAH[l.jenis] || l.jenis)}</b><span class="ket">${esc(ringkasLangkah(l))}</span></button>
          <span class="agLsAksi"><button type="button" class="kecil" data-naik="${i}" aria-label="Naikkan langkah ${i + 1}" ${i ? "" : "disabled"}>↑</button><button type="button" class="kecil" data-turun="${i}" aria-label="Turunkan langkah ${i + 1}" ${i < n.langkah.length - 1 ? "" : "disabled"}>↓</button><button type="button" class="kecil" data-hapusls="${i}" aria-label="Hapus langkah ${i + 1}">✕</button></span>
          <div class="agLsIsi" id="agLsIsi${i}"></div></div>`).join("") || `<p class="ket">Belum ada langkah.</p>`}</div>
        <select id="agTambahLs" aria-label="Tambah langkah"><option value="">+ Tambah langkah…</option>${Object.entries(LANGKAH).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("")}</select>`;
    } else {
      isi = medanHtml(n, spesifikasi(n, kol), kol);
    }
    // sisi masuk lewat pilihan (alternatif papan ketik untuk menyeret); node sql punya kontrol sendiri (checkbox) di atas
    const sisiMasuk = n.jenis === "sql" ? "" : slot(n).map(s => {
      const sekarang = masukKe(n.id).find(e => (e.sisi || null) === s)?.dari || "";
      const calon = G.graf.node.filter(x => x.id !== n.id && x.jenis !== "hasil" && x.jenis !== "ml_prediksi" && !mencapai(n.id, x.id));
      return baris(`Masuk${s ? " " + s : ""}`, `<select data-masuk="${s || ""}"><option value="">(belum tersambung)</option>${calon.map(x => `<option value="${esc(x.id)}" ${x.id === sekarang ? "selected" : ""}>${esc(`${x.id} · ${JENIS[x.jenis]}`)}</option>`).join("")}</select>`);
    }).join("");
    const bagianMl = n.jenis === "hasil" ? `<div class="agJudulKecil">Coba Prediksi (ML)</div><div id="agMlPrediksi"></div>` : "";
    const z = n.zona_id ? zonaDari(n.zona_id) : null;
    const zonaInfo = z ? `<div class="agBarisAntar"><span class="ket">Zona: <b style="color:${esc(z.warna)}">${esc(z.nama)}</b></span><button type="button" class="teks" id="agKeluarZona">Keluar dari zona</button></div>` : "";
    p.innerHTML = `<div class="agJudul"><b>${esc(JENIS[n.jenis])} ${esc(n.id)}</b><button type="button" class="teks" id="agHapusProps">Hapus node</button></div>
      ${zonaInfo}${isi}${sisiMasuk ? `<div class="agJudulKecil">Sambungan</div>${sisiMasuk}` : ""}
      <div class="agJudulKecil">Profil kolom &amp; saran AI</div><div id="agProfilSaran"></div>${bagianMl}`;
    $("#agHapusProps").onclick = () => hapusNode(n.id);
    if ($("#agKeluarZona")) $("#agKeluarZona").onclick = () => keluarZona(n.id);
    pasangProps(n, kol);
    if (n.jenis === "bersihkan" && G.buka !== null) bukaLangkah(n, G.buka, seq);
    renderProfilSaran(n);
    if (n.jenis === "hasil") renderMl(n, kol.satu);
  }

  function pasangProps(n, kol) {
    const p = $("#agProps");
    $$("[data-masuk]", p).forEach(sel => sel.onchange = () => {
      const s = sel.dataset.masuk || undefined;
      G.graf.sisi = G.graf.sisi.filter(e => !(e.ke === n.id && (e.sisi || undefined) === s));
      if (sel.value) { const galat = sambungkan(sel.value, n.id, s, true); if (galat) Studio.notif(esc(galat), true); }
      ubah();
    });
    if (n.jenis === "sumber") {
      $('[data-f="dataset_id"]', p).onchange = e => { n.dataset_id = Number(e.target.value) || null; ubah({tanpaProps: true}); };
      $("#agBuatChart")?.addEventListener("click", () => bukaChartDariDataset(n.dataset_id));
      return;
    }
    if (n.jenis === "sql") {
      $$("[data-sqlmasuk]", p).forEach(cb => cb.onchange = () => {
        const sid = cb.dataset.sqlmasuk;
        if (cb.checked) {
          if (!(n.node_masuk || []).includes(sid)) { n.node_masuk = [...(n.node_masuk || []), sid]; G.graf.sisi.push({dari: sid, ke: n.id, sisi: sid}); }
        } else {
          n.node_masuk = (n.node_masuk || []).filter(x => x !== sid);
          G.graf.sisi = G.graf.sisi.filter(e => !(e.ke === n.id && e.dari === sid));
        }
        ubah();
      });
      $('[data-f="sql_teks"]', p).oninput = e => { n.sql_teks = e.target.value; renderValidasi(); gambar(); };
      $("#agSqlJalankan").onclick = () => ubah({tanpaProps: true});
      return;
    }
    if (n.jenis === "bersihkan") {
      $("#agTambahLs").onchange = e => {
        const k = e.target.value; if (!k) return;
        n.langkah = n.langkah || [];
        n.langkah.push({pilih: {jenis: "pilih", kolom: []}, ganti_nama: {jenis: "ganti_nama", dari: "", ke: ""}, ubah_tipe: {jenis: "ubah_tipe", kolom: "", tipe: "teks"},
          bersihkan: {jenis: "bersihkan", kolom: "", aksi: "trim"}, filter: {jenis: "filter", kolom: "", op: "==", nilai: ""}, hitung: {jenis: "hitung", nama: "", rumus: ""},
          agregasi: {jenis: "agregasi", kelompok: [], ukuran: []}}[k]);
        G.buka = n.langkah.length - 1; ubah();
      };
      $$("[data-buka]", p).forEach(b => b.onclick = () => { G.buka = G.buka === Number(b.dataset.buka) ? null : Number(b.dataset.buka); renderProps(); });
      $$("[data-hapusls]", p).forEach(b => b.onclick = () => { n.langkah.splice(Number(b.dataset.hapusls), 1); G.buka = null; ubah(); });
      const geser = (i, d) => { [n.langkah[i], n.langkah[i + d]] = [n.langkah[i + d], n.langkah[i]]; G.buka = i + d; ubah(); };
      $$("[data-naik]", p).forEach(b => b.onclick = () => geser(Number(b.dataset.naik), -1));
      $$("[data-turun]", p).forEach(b => b.onclick = () => geser(Number(b.dataset.turun), 1));
      return;
    }
    const spec = spesifikasi(n, kol);
    const baca = e => { bacaMedan(p, n, spec); if (e?.target?.dataset?.aksi) return; ubah({tanpaProps: true}); };
    p.oninput = e => { if (e.target.matches("input[type=text],textarea")) baca(e); };
    p.onchange = e => {
      if (e.target.matches("[data-masuk]")) return;
      if (e.target.dataset.aksi) return;
      baca(e);
    };
    p.onclick = e => {
      const a = e.target.dataset?.aksi;
      if (a === "tambahKunci") { $('[data-f="kunci"]', p).insertAdjacentHTML("beforeend", kunciHtml({kiri: kol.kiri[0], kanan: kol.kanan[0]}, kol)); bacaMedan(p, n, spec); ubah({tanpaProps: true}); }
      if (a === "hapusKunci") { e.target.closest(".agPasang").remove(); bacaMedan(p, n, spec); ubah({tanpaProps: true}); }
    };
    if (n.jenis === "gabung" && !(n.kunci || []).length && kol.kiri.length && kol.kanan.length) {          // usulan kunci: kolom bernama sama
      const sama = kol.kiri.find(k => kol.kanan.some(x => x.toLowerCase() === k.toLowerCase()));
      if (sama) { n.kunci = [{kiri: sama, kanan: kol.kanan.find(x => x.toLowerCase() === sama.toLowerCase())}]; renderValidasi(); gambar(); $('[data-f="kunci"]', p).innerHTML = n.kunci.map(k => kunciHtml(k, kol)).join(""); jadwalPratinjau(); }
    }
  }

  async function bukaLangkah(n, i, seq) {
    const l = n.langkah[i], wadah = $(`#agLsIsi${i}`);
    if (!l || !wadah) return;
    const m = masukKe(n.id)[0];
    let kolom = [];
    if (m) kolom = i === 0 ? await kolomDari(m.dari) : await kolomDari(n.id, {ganti: {...n, langkah: n.langkah.slice(0, i)}});
    if (seq !== G.seqProps || G.buka !== i || !$(`#agLsIsi${i}`)) return;
    const spec = specLangkah(l, kolom);
    wadah.innerHTML = medanHtml(l, spec, {}) + (m ? "" : `<p class="ket">Sambungkan sisi masuk dulu supaya kolom terbaca.</p>`);
    const baca = () => { bacaMedan(wadah, l, spec); renderValidasi(); jadwalPratinjau(); $$(".agLsKepala .ket", $("#agProps"))[i].textContent = ringkasLangkah(l); gambar(); };
    wadah.oninput = e => { if (e.target.matches("input[type=text],textarea")) baca(); };
    wadah.onchange = baca;
    wadah.onclick = e => {
      if (e.target.dataset?.aksi === "tambahUkuran") { $('[data-ukuran]', wadah).insertAdjacentHTML("beforeend", `<div class="agPasang"><select class="uAgg">${opsiHtml(AGG, "SUM")}</select><select class="uKolom">${opsiHtml(kolom, kolom[0])}</select></div>`); baca(); }
    };
  }

  /* ---------- Profil kolom & saran AI (PK 3.9) ---------- */
  function kartuProfilHtml(k) {
    if (k.galat) return `<div class="pkartu"><div class="nama"><span title="${esc(k.nama)}">${esc(k.nama)}</span></div><div class="ket" style="color:var(--merah)">Galat: ${esc(k.galat)}</div></div>`;
    const garis = [
      `<div class="ket">${esc(k.tipe)} · ${fmtPenuh.format(k.terisi)} terisi</div>`,
      k.null ? `<div class="ket">${fmtPenuh.format(k.null)} kosong (${k.persen_null}%)</div>` : "",
      `<div class="ket">${fmtPenuh.format(k.unik)} nilai unik</div>`,
      k.semua_unik ? `<div class="ket">(semua unik)</div>` : "",
      (k.min !== null || k.maks !== null) ? `<div class="ket">min ${esc(String(k.min ?? "–"))} · maks ${esc(String(k.maks ?? "–"))}</div>` : "",
    ].join("");
    const puncak = Math.max(1, ...(k.teratas || []).map(t => t.jumlah));
    const hist = (k.teratas || []).length ? `<div style="margin-top:6px">${k.teratas.map(t =>
      `<div class="v" style="cursor:default" title="${t.jumlah} baris"><span class="b" style="width:${Math.max(3, t.jumlah / puncak * 70)}px"></span><span class="t">${esc(String(t.nilai))}</span><span class="ket">${fmtPenuh.format(t.jumlah)}</span></div>`).join("")}</div>` : "";
    return `<div class="pkartu"><div class="nama"><span title="${esc(k.nama)}">${esc(k.nama)}</span></div>${garis}${hist}</div>`;
  }
  function profilHtml(n) {
    if (G.profilMemuat === n.id) return `<p class="ket">Memuat profil…</p>`;
    if (G.profilGalat && G.profilGalat.node === n.id) return `<p class="ket" style="color:var(--merah)">${esc(G.profilGalat.pesan)}</p><button type="button" class="kecil" data-ps="muatProfil">Coba lagi</button>`;
    const p = G.profil && G.profil.node === n.id ? G.profil : null;
    if (!p) return `<button type="button" class="kecil" data-ps="muatProfil">Tampilkan profil kolom</button>`;
    const catatan = [p.terpotong ? "Hanya sebagian baris pertama yang dibaca; alur mungkin punya lebih banyak data." : null,
      p.tidak_lengkap ? "Sebagian kolom tidak lengkap (lewat batas waktu atau jumlah kolom)." : null].filter(Boolean);
    return `<div class="agBarisAntar"><span class="ket">${fmtPenuh.format(p.baris)} baris</span><button type="button" class="kecil" data-ps="muatProfil">Perbarui</button></div>
      ${catatan.map(c => `<p class="ket">${esc(c)}</p>`).join("")}
      <div class="profil">${p.kolom.map(kartuProfilHtml).join("") || '<p class="ket">Tidak ada kolom.</p>'}</div>`;
  }
  function saranHtml(n) {
    const memuat = G.saranMemuat === n.id;
    const tombol = `<div class="agBarisAntar"><label class="ket"><input type="checkbox" id="agSaranNilai" ${G.saranNilai ? "checked" : ""}> Sertakan contoh nilai (hanya model AI lokal)</label>
      <button type="button" class="kecil" data-ps="muatSaran" ${memuat ? "disabled" : ""}>${memuat ? "Meminta…" : "Minta saran AI"}</button></div>`;
    if (G.saranGalat && G.saranGalat.node === n.id) return `${tombol}<p class="ket" style="color:var(--merah)">${esc(G.saranGalat.pesan)}</p>`;
    const s = G.saran && G.saran.node === n.id ? G.saran : null;
    if (!s) return tombol;
    if (!s.saran.length) return `${tombol}<p class="ket">${esc(s.pesan || "Tidak ada saran.")}</p>`;
    const disHasil = n.jenis === "hasil";
    return `${tombol}<p class="ket">Model: ${esc(s.model)}${s.nilai_dikirim ? " · nilai contoh dikirim" : ""}</p>
      <div class="agSaranList">${s.saran.map((x, i) => `<div class="agSaranItem"><div><b>${esc(x.kolom)}</b> <span class="ket">${esc(ringkasLangkah(x.langkah))}</span></div>
        <div class="ket">${esc(x.alasan)}</div>
        <div class="agSaranAksi"><button type="button" class="kecil" data-terima="${i}" ${disHasil ? `disabled title="Pilih node sebelum Hasil untuk menerapkan saran."` : ""}>Terima</button><button type="button" class="teks" data-tolak="${i}">Tolak</button></div></div>`).join("")}</div>`;
  }
  function renderProfilSaran(n) {
    const wadah = $("#agProfilSaran");
    if (!wadah || !n) return;
    wadah.innerHTML = profilHtml(n) + `<hr class="agPisah">` + saranHtml(n);
    $$('[data-ps="muatProfil"]', wadah).forEach(b => b.onclick = e => { e.stopPropagation(); muatProfil(n); });
    $$('[data-ps="muatSaran"]', wadah).forEach(b => b.onclick = e => { e.stopPropagation(); muatSaran(n); });
    const cek = $("#agSaranNilai", wadah);
    if (cek) cek.onchange = e => { e.stopPropagation(); G.saranNilai = cek.checked; };
    $$("[data-terima]", wadah).forEach(b => b.onclick = e => { e.stopPropagation(); terimaSaran(n, Number(b.dataset.terima)); });
    $$("[data-tolak]", wadah).forEach(b => b.onclick = e => { e.stopPropagation(); tolakSaran(n, Number(b.dataset.tolak)); });
  }
  async function muatProfil(n) {
    G.profilMemuat = n.id; G.profilGalat = null; renderProfilSaran(n);
    try {
      const p = await Studio.api("/studio/api/alur/profil", {graf: subgraf(n.id), node: n.id});
      if (G.pilih !== n.id) return;
      G.profil = {node: n.id, ...p};
    } catch (e) {
      if (G.pilih !== n.id) return;
      G.profilGalat = {node: n.id, pesan: e.message};
    } finally {
      if (G.pilih === n.id) { G.profilMemuat = null; renderProfilSaran(node(n.id)); }
    }
  }
  async function muatSaran(n) {
    G.saranMemuat = n.id; G.saranGalat = null; renderProfilSaran(n);
    try {
      const r = await Studio.api("/studio/api/alur/saran", {graf: subgraf(n.id), node: n.id, nilai: G.saranNilai});
      if (G.pilih !== n.id) return;
      G.saran = {node: n.id, ...r};
    } catch (e) {
      if (G.pilih !== n.id) return;
      G.saranGalat = {node: n.id, pesan: e.message};
    } finally {
      if (G.pilih === n.id) { G.saranMemuat = null; renderProfilSaran(node(n.id)); }
    }
  }
  function tolakSaran(n, i) {
    if (!G.saran || G.saran.node !== n.id || !G.saran.saran[i]) return;
    G.saran.saran = G.saran.saran.filter((_, j) => j !== i);
    renderProfilSaran(n);
  }
  function terimaSaran(n, i) {
    if (!G.saran || G.saran.node !== n.id || n.jenis === "hasil") return;
    const s = G.saran.saran[i];
    if (!s) return;
    G.saran.saran = G.saran.saran.filter((_, j) => j !== i);
    if (n.jenis === "bersihkan") {
      n.langkah = n.langkah || [];
      n.langkah.push({...s.langkah});
      G.buka = n.langkah.length - 1;
      ubah();
    } else {
      const baru = tambahNode("bersihkan");
      if (baru) { baru.langkah = [{...s.langkah}]; ubah(); }
    }
  }

  /* ---------- Coba Prediksi (PK B): dari node hasil, latih model sederhana -> node ml_prediksi ---------- */
  function mlHtml(n, kolTarget) {
    const memuat = G.mlMemuat === n.id;
    const pilihTarget = `<select id="agMlTarget">${opsiHtml(kolTarget, G.mlTarget, "Pilih kolom target…")}</select>
      <button type="button" class="kecil" data-ml="latih" ${memuat ? "disabled" : ""}>${memuat ? "Melatih…" : "Latih model"}</button>`;
    if (G.mlGalat && G.mlGalat.node === n.id) return `${pilihTarget}<p class="ket" style="color:var(--merah)">${esc(G.mlGalat.pesan)}</p>`;
    const r = G.ml && G.ml.node === n.id ? G.ml : null;
    if (!r) return pilihTarget;
    if (!r.pendekatan.length) return `${pilihTarget}<p class="ket">${esc(r.pesan || "Tidak ada pendekatan yang bisa dicoba.")}</p>`;
    return `${pilihTarget}<p class="ket">Target: <b>${esc(r.kolom_target)}</b> (${fmtPenuh.format(r.baris_dipakai)} baris data historis)</p>
      <div class="agSaranList">${r.pendekatan.map((p, i) => `<div class="agSaranItem"><div><b>${esc(p.nama)}</b> <span class="ket">fitur: ${esc(p.fitur.join(", "))}</span></div>
        <div class="ket">${esc(p.ringkasan_ai)}</div>
        <div class="agSaranAksi"><button type="button" class="kecil" data-mlpakai="${i}">Pakai pendekatan ini</button></div></div>`).join("")}</div>`;
  }
  function renderMl(n, kolTarget) {
    const wadah = $("#agMlPrediksi");
    if (!wadah || !n) return;
    wadah.innerHTML = mlHtml(n, kolTarget);
    const sel = $("#agMlTarget", wadah);
    if (sel) sel.onchange = e => { e.stopPropagation(); G.mlTarget = e.target.value || null; };
    $('[data-ml="latih"]', wadah).onclick = e => { e.stopPropagation(); muatMl(n); };
    $$("[data-mlpakai]", wadah).forEach(b => b.onclick = e => { e.stopPropagation(); pakaiPendekatan(n, Number(b.dataset.mlpakai)); });
  }
  async function muatMl(n) {
    if (!G.mlTarget) { Studio.notif("Pilih kolom target dulu.", true); return; }
    G.mlMemuat = n.id; G.mlGalat = null; renderProps();
    try {
      const r = await Studio.api("/studio/api/alur/ml_prediksi", {graf: subgraf(n.id), node: n.id, kolom_target: G.mlTarget});
      if (G.pilih !== n.id) return;
      G.ml = {node: n.id, ...r};
    } catch (e) {
      if (G.pilih !== n.id) return;
      G.mlGalat = {node: n.id, pesan: e.message};
    } finally {
      if (G.pilih === n.id) { G.mlMemuat = null; renderProps(); }
    }
  }
  function pakaiPendekatan(n, i) {
    if (!G.ml || G.ml.node !== n.id || !G.ml.pendekatan[i]) return;
    const p = G.ml.pendekatan[i];
    const baru = {id: idBaru("ml_prediksi"), jenis: "ml_prediksi", kolom_target: G.ml.kolom_target,
                 pendekatan_terpilih: p.nama, ringkasan_ai: p.ringkasan_ai, ...tempatKosong(n)};
    G.graf.node.push(baru);
    G.graf.sisi.push({dari: n.id, ke: baru.id});
    G.ml = null; G.mlGalat = null; G.mlTarget = null;
    pilihNode(baru.id, true);
    ubah();
    Studio.notif(`Node <b>${esc(baru.id)}</b> (ML Prediksi) ditambahkan: ${esc(p.nama)}.`);
  }
  function mlNodeHtml(n) {
    const hasil = masukKe(n.id)[0];
    return `<p class="ket">Dari hasil: <b>${esc(hasil ? hasil.dari : "–")}</b></p>
      <p class="ket">Target: <b>${esc(n.kolom_target || "–")}</b></p>
      <p class="ket">Pendekatan: <b>${esc(n.pendekatan_terpilih || "–")}</b></p>
      <div class="agSaranItem"><div class="ket">${esc(n.ringkasan_ai || "(belum ada ringkasan)")}</div></div>
      <p class="ket">Ini hanya catatan hasil "Coba Prediksi": bukan prediksi pasti, melainkan perkiraan dari pola data historis.</p>`;
  }

  /* ---------- Interaksi: seret node & sambung ---------- */
  function titikDunia(e) { const r = $("#agDunia").getBoundingClientRect(); return {x: (e.clientX - r.left) / G.zoom, y: (e.clientY - r.top) / G.zoom}; }

  function mulaiSeret(e) {
    const dunia = $("#agDunia");
    const kel = e.target.closest(".agPort.keluar");
    const elNode = e.target.closest(".agNode");
    if (!elNode) {
      const sisi = e.target.closest(".agSisiG");
      if (sisi) { G.sisiPilih = Number(sisi.dataset.i); G.pilih = null; G.banyak.clear(); renderBanyak(); tandaiPilih(); renderProps(); jadwalPratinjau(); $("#agKanvas").focus(); e.preventDefault(); return; }
      mulaiSeleksiKotak(e);
      return;
    }
    const n = node(elNode.dataset.id);
    if (e.target.closest(".agPort.masuk")) return;
    if (kel) {                                                     // tarik sisi baru dari port keluaran
      G.sambung = {dari: n.id};
      dunia.classList.add("menyambung");
      e.preventDefault();
      const gerak = ev => {
        const a = titikKeluar(n), b = titikDunia(ev);
        $("#agSementara").setAttribute("d", kurva(a, b));
        $$("#agDunia .agNode").forEach(x => x.classList.remove("sasaran"));
        const t = document.elementFromPoint(ev.clientX, ev.clientY)?.closest(".agNode");
        if (t && t.dataset.id !== n.id) t.classList.add("sasaran");
      };
      const selesai = ev => {
        document.removeEventListener("pointermove", gerak); document.removeEventListener("pointerup", selesai);
        dunia.classList.remove("menyambung");
        const el = document.elementFromPoint(ev.clientX, ev.clientY), port = el?.closest(".agPort.masuk"), tujuan = el?.closest(".agNode");
        G.sambung = null; $("#agSementara")?.setAttribute("d", "");
        $$("#agDunia .agNode").forEach(x => x.classList.remove("sasaran"));
        if (ev.type === "pointercancel" || !tujuan) return;
        if (sambungkan(n.id, tujuan.dataset.id, port ? (port.dataset.sisi || undefined) : undefined) === null) pilihNode(tujuan.dataset.id);
      };
      document.addEventListener("pointermove", gerak); document.addEventListener("pointerup", selesai);
      return;
    }
    // seret node (dan pilih)
    const mulai = titikDunia(e), asal = {x: n.x, y: n.y};
    let bergeser = false;
    if (G.pilih !== n.id) pilihNode(n.id);
    const gerak = ev => {
      const t = titikDunia(ev);
      if (!bergeser && Math.hypot(t.x - mulai.x, t.y - mulai.y) < 3) return;
      bergeser = true;
      n.x = Math.max(8, Math.round(asal.x + t.x - mulai.x)); n.y = Math.max(8, Math.round(asal.y + t.y - mulai.y));
      elNode.style.left = n.x + "px"; elNode.style.top = n.y + "px"; gambarSisi();
    };
    const selesai = () => { document.removeEventListener("pointermove", gerak); document.removeEventListener("pointerup", selesai); if (bergeser) { gambar(); } };
    document.addEventListener("pointermove", gerak); document.addEventListener("pointerup", selesai);
  }

  /** Seret di kanvas kosong = kotak seleksi (drag-select) banyak node sekaligus, untuk "Kelompokkan jadi Zona" (PK D).
   * Klik tanpa seret (di kanvas kosong) tetap membatalkan pilihan seperti sebelumnya. */
  function mulaiSeleksiKotak(e) {
    const dunia = $("#agDunia"), mulai = titikDunia(e);
    let bergeser = false, kotak = null;
    const kena = (x0, y0, lb, tb) => G.graf.node.filter(n => n.x < x0 + lb && n.x + W > x0 && n.y < y0 + tb && n.y + H > y0).map(n => n.id);
    const gerak = ev => {
      const t = titikDunia(ev);
      if (!bergeser && Math.hypot(t.x - mulai.x, t.y - mulai.y) < 3) return;
      bergeser = true;
      if (!kotak) { kotak = document.createElement("div"); kotak.id = "agSeleksiKotak"; dunia.appendChild(kotak); }
      const x0 = Math.min(mulai.x, t.x), y0 = Math.min(mulai.y, t.y), lb = Math.abs(t.x - mulai.x), tb = Math.abs(t.y - mulai.y);
      kotak.style.cssText = `left:${x0}px;top:${y0}px;width:${lb}px;height:${tb}px`;
      const terkena = new Set(kena(x0, y0, lb, tb));
      $$("#agDunia .agNode").forEach(el => el.classList.toggle("banyak", terkena.has(el.dataset.id)));
    };
    const selesai = ev => {
      document.removeEventListener("pointermove", gerak); document.removeEventListener("pointerup", selesai);
      kotak?.remove();
      if (!bergeser) {
        if (G.pilih || G.sisiPilih !== null || G.banyak.size) { G.pilih = null; G.sisiPilih = null; G.banyak.clear(); tandaiPilih(); renderProps(); jadwalPratinjau(); $("#agHapus").disabled = true; renderBanyak(); }
        return;
      }
      const t = titikDunia(ev);
      const x0 = Math.min(mulai.x, t.x), y0 = Math.min(mulai.y, t.y), lb = Math.abs(t.x - mulai.x), tb = Math.abs(t.y - mulai.y);
      G.banyak = new Set(kena(x0, y0, lb, tb));
      G.pilih = null; G.sisiPilih = null;
      tandaiPilih(); renderProps(); jadwalPratinjau(); $("#agHapus").disabled = true; renderBanyak();
    };
    document.addEventListener("pointermove", gerak); document.addEventListener("pointerup", selesai);
  }

  function papanKetik(e) {
    const di = e.target;
    if (di.matches?.("input,select,textarea")) return;
    if (e.key === "Escape") {
      if (G.sambung) { G.sambung = null; $("#agSementara")?.setAttribute("d", ""); return; }
      if (G.pilih || G.sisiPilih !== null || G.banyak.size) { G.pilih = null; G.sisiPilih = null; G.banyak.clear(); tandaiPilih(); renderProps(); jadwalPratinjau(); $("#agHapus").disabled = true; renderBanyak(); }
      return;
    }
    if (e.key === "Delete" || e.key === "Backspace") {
      if (G.sisiPilih !== null) { hapusSisi(G.sisiPilih); G.sisiPilih = null; e.preventDefault(); ubah(); return; }
      if (G.pilih) { e.preventDefault(); hapusNode(G.pilih); }
      return;
    }
    const n = node(di.closest?.(".agNode")?.dataset.id);
    if (!n) return;
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pilihNode(n.id); return; }
    const arah = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[e.key];
    if (arah) { e.preventDefault(); n.x = Math.max(8, n.x + arah[0] * (e.shiftKey ? 40 : 10)); n.y = Math.max(8, n.y + arah[1] * (e.shiftKey ? 40 : 10)); gambar(); $(`#agDunia .agNode[data-id="${n.id}"]`)?.focus(); }
  }

  function aturZoom(z) {
    G.zoom = Math.min(1.6, Math.max(0.4, Math.round(z * 100) / 100));
    $("#agZoomNilai").textContent = Math.round(G.zoom * 100) + "%"; gambar();
  }

  /* ---------- Simpan & muat ---------- */
  async function simpan(semua) {
    const daftar = validasi(), galat = daftar.filter(g => g.tingkat !== "peringatan");
    if (galat.length) { Studio.notif(esc(galat[0].pesan), true); $("#agValidasi").scrollIntoView?.({block: "nearest"}); return; }
    const hasil = G.graf.node.filter(n => n.jenis === "hasil");
    const sel = node(G.pilih)?.jenis === "hasil" ? node(G.pilih) : (hasil.length === 1 ? hasil[0] : null);
    if (!semua && !sel) { Studio.notif("Pilih node Hasil yang akan disimpan.", true); return; }
    $("#agSimpan").disabled = true;
    try {
      const j = semua ? await Studio.api("/studio/api/alur/simpan", {graf: subgrafSimpan(null), semua: true})
                      : await Studio.api("/studio/api/alur/simpan", {graf: subgrafSimpan(sel.id), hasil: sel.id, nama: sel.nama});
      const daftarSimpan = semua ? j.hasil : [j];
      Studio.notif(`Dataset <b>${daftarSimpan.map(x => esc(x.nama)).join(", ")}</b> tersimpan. Hak akses semua sumber diwariskan.`
        + (daftarSimpan.length === 1 ? ` <a href="#" id="agBukaChartHasil">Buat chart dari dataset ini</a>` : ""));
      await Studio.segarkanDataset(); isiMuat();      // memperbarui Studio.awal.dataset + pilihan dataset di semua tab
      if (daftarSimpan.length === 1) { const id = daftarSimpan[0].id; $("#agBukaChartHasil").onclick = ev => { ev.preventDefault(); bukaChartDariDataset(id); }; }
    } catch (e) { Studio.notif(esc(e.message), true); galatDariServer(e.message, "simpan"); }
    tombolSimpan();
  }
  function subgrafSimpan(idHasil) {                                // satu hasil: hanya bagian hulunya (graf yang dicatat di dataset)
    if (!idHasil) return {versi: 2, node: JSON.parse(JSON.stringify(G.graf.node)), sisi: JSON.parse(JSON.stringify(G.graf.sisi)), zona: JSON.parse(JSON.stringify(G.graf.zona || []))};
    const him = leluhur(idHasil), simpulNode = G.graf.node.filter(n => him.has(n.id));
    const idZona = new Set(simpulNode.map(n => n.zona_id).filter(Boolean));
    return {versi: 2, node: JSON.parse(JSON.stringify(simpulNode)), sisi: JSON.parse(JSON.stringify(G.graf.sisi.filter(e => him.has(e.ke) && him.has(e.dari)))),
            zona: JSON.parse(JSON.stringify((G.graf.zona || []).filter(z => idZona.has(z.id))))};
  }
  async function muat() {
    const id = Number($("#agMuatPilih").value);
    if (!id) { Studio.notif("Pilih dataset yang dibuat dari alur.", true); return; }
    try {
      const j = await Studio.api(`/studio/api/alur/muat?dataset_id=${id}`);
      if (!j.graf) { Studio.notif(`Dataset <b>${esc(j.nama)}</b> tidak dibuat dari alur v2, jadi tidak ada graf yang bisa dimuat.`, true); return; }
      G.graf = {versi: 2, node: j.graf.node.map(n => ({...n})), sisi: (j.graf.sisi || []).map(e => ({...e})), zona: (j.graf.zona || []).map(z => ({...z}))};
      if (G.graf.node.some(n => typeof n.x !== "number" || typeof n.y !== "number")) rapikan();
      G.pilih = null; G.sisiPilih = null; G.buka = null; G.cache.clear(); G.banyak = new Set(); G.statusNode = {};
      G.profil = null; G.profilGalat = null; G.saran = null; G.saranGalat = null; G.ml = null; G.mlGalat = null; G.mlTarget = null;
      ubah();
      const h = G.graf.node.find(n => n.jenis === "hasil"); if (h) pilihNode(h.id);
      Studio.notif(`Graf dari dataset <b>${esc(j.nama)}</b> dimuat (${G.graf.node.length} node).`);
    } catch (e) { Studio.notif(esc(e.message), true); }
  }
  function isiMuat() {
    const sel = $("#agMuatPilih"), nilai = sel.value;
    sel.innerHTML = `<option value="">Muat dari dataset…</option>` + Studio.awal.dataset.map(d => `<option value="${d.id}">${esc(d.nama)}</option>`).join("");
    sel.value = nilai;
  }
  /** Lompat ke tab Kueri Visual (lembar kerja) dengan dataset ini sudah terpasang (mis. dari node Sumber/Hasil tersimpan). */
  function bukaChartDariDataset(id) {
    if (!id) return;
    $('nav.tab button[data-tab="lembar"]').click();
    Studio.lembar.gantiDataset(id);
  }

  /* ---------- Mode & kerangka ---------- */
  function kerangka() {
    $("#prepGraf").innerHTML = `
      <div class="agAlat" role="toolbar" aria-label="Alat kanvas alur">
        <span class="agGrup" role="group" aria-label="Tambah node">${Object.entries(JENIS_TOOLBAR).map(([k, v]) => `<button type="button" class="kedua agTambah j-${k}" data-jenis="${k}" title="Tambah node ${v}">+ ${esc(v)}</button>`).join("")}</span>
        <button type="button" class="teks" id="agRapikan" title="Susun node menurut urutan alur">Rapikan</button>
        <span class="agGrup" role="group" aria-label="Zoom"><button type="button" class="kecil" id="agZoomKurang" aria-label="Perkecil">−</button><span id="agZoomNilai" class="ket" aria-live="polite">100%</span><button type="button" class="kecil" id="agZoomTambah" aria-label="Perbesar">+</button></span>
        <button type="button" class="teks" id="agHapus" disabled title="Hapus node terpilih (Delete)">Hapus node</button>
        <span style="flex:1"></span>
        <select id="agMuatPilih" aria-label="Muat graf dari dataset hasil" style="width:210px"></select><button type="button" class="kedua" id="agMuat">Muat graf</button>
        <button type="button" class="kedua" id="agBaru" title="Mulai dari kanvas kosong">Alur baru</button>
        <button type="button" class="kedua" id="agSimpanSemua" hidden>Simpan semua hasil</button>
        <button type="button" class="utama" id="agSimpan">Simpan hasil</button>
      </div>
      <div class="agBanyak" id="agBanyak" hidden><span id="agBanyakJml"></span><span style="flex:1"></span>
        <button type="button" class="kecil" id="agBanyakZona">Kelompokkan jadi Zona</button>
        <button type="button" class="teks" id="agBanyakBatal">Batal</button></div>
      <div class="agTengah">
        <div class="agKanvas" id="agKanvas" tabindex="0" role="region" aria-label="Kanvas alur data. Panah menggeser node terpilih, Delete menghapus, Esc membatalkan pilihan.">
          <div id="agSkala"><div id="agDunia"></div></div>
          <p class="ket agNol" id="agNol" hidden>Kanvas kosong. Tambah node Sumber dari tombol di atas.</p>
        </div>
        <aside class="agSamping" aria-label="Properti node"><div class="judulPanel">Properti</div><div id="agProps"></div></aside>
      </div>
      <div class="agBawah">
        <div class="agValid"><div class="agJudulBaris"><b>Validasi</b><span id="agStatus" class="agStatus ok">Alur valid</span></div><ul id="agValidasi" role="status" aria-live="polite"></ul></div>
        <div class="agHasil"><div class="alat"><b>Pratinjau node</b><span class="ket" id="agInfo"></span><span style="flex:1"></span><button type="button" class="teks" id="agLihatSql">Lihat SQL</button></div>
          <pre class="sqlbox" id="agSql"></pre><div class="tabelData tampil" id="agTabel"></div></div>
      </div>`;
    $$(".agTambah").forEach(b => b.onclick = () => tambahNode(b.dataset.jenis));
    $("#agRapikan").onclick = () => { rapikan(); ubah({tanpaProps: true, tanpaPratinjau: true}); };
    $("#agZoomKurang").onclick = () => aturZoom(G.zoom - 0.1);
    $("#agZoomTambah").onclick = () => aturZoom(G.zoom + 0.1);
    $("#agHapus").onclick = () => { if (G.pilih) hapusNode(G.pilih); };
    $("#agMuat").onclick = muat;
    $("#agBaru").onclick = () => { G.graf = {versi: 2, node: [], sisi: [], zona: []}; G.pilih = null; G.cache.clear(); G.banyak = new Set(); G.statusNode = {};
      G.profil = null; G.profilGalat = null; G.saran = null; G.saranGalat = null; G.ml = null; G.mlGalat = null; G.mlTarget = null; ubah(); renderBanyak(); };
    $("#agBanyakZona").onclick = bukaDialogZona;
    $("#agBanyakBatal").onclick = () => { G.banyak.clear(); tandaiPilih(); renderBanyak(); };
    $("#agSimpan").onclick = () => simpan(false);
    $("#agSimpanSemua").onclick = () => simpan(true);
    $("#agLihatSql").onclick = () => { G.sql = !G.sql; $("#agSql").classList.toggle("tampil", G.sql); $("#agLihatSql").textContent = G.sql ? "Sembunyikan SQL" : "Lihat SQL"; };
    $("#agDunia").addEventListener("pointerdown", mulaiSeret);
    $("#agKanvas").addEventListener("keydown", papanKetik);
    $("#agKanvas").addEventListener("wheel", e => { if (e.ctrlKey) { e.preventDefault(); aturZoom(G.zoom + (e.deltaY < 0 ? 0.1 : -0.1)); } }, {passive: false});
    isiMuat();
  }

  function mulaiGraf() {
    if (G.siap) return;
    G.siap = true; kerangka();
    if (G.dariKlasik) return;                                // graf dibawa dari Alur klasik: jangan ditimpa graf awal
    // Deep link dari Katalog data (PK C): ?tab=prep&alur=graf&muat=<dataset_id> langsung memuat graf asalnya.
    const idMuat = Number(new URLSearchParams(location.search).get("muat"));
    if (idMuat && dataset(idMuat)) { $("#agMuatPilih").value = idMuat; muat(); return; }
    if (!Studio.awal.dataset.length) { ubah(); return; }
    const s = {id: "s1", jenis: "sumber", ...isiAwal("sumber"), x: 40, y: 40};
    G.graf = {versi: 2, node: [s, {id: "h1", jenis: "hasil", nama: "", x: 40 + W + 90, y: 40}], sisi: [{dari: "s1", ke: "h1"}]};
    ubah(); pilihNode("s1");
  }
  async function dariKlasik() {                              // D09: alur klasik dibuka di kanvas
    const k = window.SPS_PREP_KLASIK ? window.SPS_PREP_KLASIK() : null;
    if (!k || !k.dataset_id) { Studio.notif("Pilih data asal di Alur klasik dulu.", true); return; }
    try {
      const j = await Studio.api("/studio/api/alur/dari-langkah", {dataset_id: k.dataset_id, langkah: k.langkah, nama: k.nama || "hasil"});
      G.graf = {versi: 2, node: j.graf.node.map(n => ({...n})), sisi: (j.graf.sisi || []).map(e => ({...e})), zona: (j.graf.zona || []).map(z => ({...z}))};
      if (G.graf.node.some(n => typeof n.x !== "number" || typeof n.y !== "number")) rapikan();
      G.pilih = null; G.sisiPilih = null; G.buka = null; G.cache.clear(); G.banyak = new Set(); G.statusNode = {};
      G.profil = null; G.profilGalat = null; G.saran = null; G.saranGalat = null; G.ml = null; G.mlGalat = null; G.mlTarget = null;
      G.dariKlasik = true;                                    // mulaiGraf() tidak menimpa graf yang baru dibawa
      pakaiMode("graf");
      G.dariKlasik = false;
      ubah();
      const h = G.graf.node.find(n => n.jenis === "hasil"); if (h) pilihNode(h.id);
      Studio.notif(`Alur klasik dibuka di kanvas (${k.langkah.length} langkah menjadi ${G.graf.node.length} node).`);
    } catch (e) { Studio.notif(esc(e.message), true); }
  }
  function pakaiMode(mode) {
    const graf = mode === "graf";
    $("#prepKlasik").hidden = graf; $("#prepGraf").hidden = !graf;
    $$("#modeAlur button").forEach(b => { const a = b.dataset.mode === mode; b.classList.toggle("aktif", a); b.setAttribute("aria-selected", a); b.tabIndex = a ? 0 : -1; });
    if (graf) mulaiGraf();
    window.dispatchEvent(new Event("resize"));
  }

  Studio.saatMulai.push(() => {
    if (!$("#modeAlur")) return;
    $$("#modeAlur button").forEach(b => {
      b.onclick = () => pakaiMode(b.dataset.mode);
      b.onkeydown = e => { if (e.key === "ArrowRight" || e.key === "ArrowLeft") { const o = $$("#modeAlur button").find(x => x !== b); o.focus(); o.click(); } };
    });
    if ($("#prepKeKanvas")) $("#prepKeKanvas").onclick = dariKlasik;
    Studio.alurGraf = window.alurGraf = {pakaiMode, G, dariKlasik};            // untuk uji & modul lain (Studio sendiri `const`, bukan properti window)
    if (new URLSearchParams(location.search).get("alur") === "graf" && $('nav.tab button[data-tab="prep"]').classList.contains("aktif")) pakaiMode("graf");
  });
})();
