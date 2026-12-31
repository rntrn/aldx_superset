/* =============================================================================
   Studio Visual — LEMBAR KERJA
     Panel Data -> seret ke rak Kolom / Baris / Filter / Warna / Ukuran
     "Tampilkan saya" memilih jenis grafik; "Otomatis" = rekomendasi
   ============================================================================= */
"use strict";

(() => {
  const AGG = {SUM: "Jumlah", AVG: "Rata-rata", COUNT: "Hitung", COUNT_DISTINCT: "Hitung unik", MIN: "Minimum", MAX: "Maksimum"};
  const RAK_BANYAK = ["kolom", "baris"], RAK_SATU = ["warna", "ukuran"];
  const URUT = {"": "Urutkan", turun: "Urut: terbesar dulu", naik: "Urut: terkecil dulu"};
  const BATAS_PRATINJAU = 2000;

  const L = {ds: null, bidang: null, hierarki: [], kolom: [], baris: [], warna: null, ukuran: null, filter: [],
             tanda: "otomatis", label: false, urut: "", chartId: null, hasil: null, nomorKueri: 0,
             analitik: {}, pasang: []};
  const TANDA_ANALITIK = ["garis", "area", "batang"];
  const TANDA_AMBANG = ["angka", "angka_tren", "tabel"];            // = lembar.py TANDA_AMBANG

  /* ---------- Pil ---------- */
  // Kunci kolom hasil query (sama dengan Pil.label di lembar.py): untuk menandai pil yang diabaikan.
  const kunciPil = p => p.peran === "dimensi" || p.metrik ? p.field : p.field === "__baris__" ? "Jumlah baris" : `${p.agg}(${p.field})`;
  const labelPil = p => p.hierarki ? `${p.hierarki} › ${(p.jalur || []).map(v => `${v} › `).join("")}${p.field}`
    : p.peran === "dimensi" || p.metrik ? (p.label || p.field)
    : p.field === "__baris__" ? "Jumlah baris" : `${p.agg}(${p.field})`;
  const salin = p => ({field: p.field, peran: p.peran, agg: p.agg || "SUM", metrik: !!p.metrik,
                       label: p.label, waktu: !!p.waktu, geo: p.geo || "", dttm: !!p.dttm,
                       ...(p.hierarki ? {hierarki: p.hierarki, kolomH: [...p.kolomH], level: p.level || 0, jalur: [...(p.jalur || [])]} : {})});
  const keSpec = p => p && {field: p.field, peran: p.peran, agg: p.agg, metrik: p.metrik};

  function dimensi() {
    const d = [...L.kolom, ...L.baris].filter(p => p.peran === "dimensi");
    if (L.warna?.peran === "dimensi") d.push(L.warna);
    return [...new Map(d.map(p => [labelPil(p), p])).values()];
  }
  function ukuran() {
    const u = [...L.kolom, ...L.baris].filter(p => p.peran === "ukuran");
    [L.ukuran, L.warna].forEach(p => { if (p?.peran === "ukuran") u.push(p); });
    return [...new Map(u.map(p => [labelPil(p), p])).values()];
  }

  /* ---------- Tampilkan saya ---------- */
  const punyaGeo = (d, peran) => d.some(p => p.geo === peran);
  const sah = (t, nd, nu) => {
    const a = Studio.awal.aturan[t], d = dimensi();
    // Hanya kebutuhan MINIMAL: kolom yang melebihi kapasitas jenis ini tidak dipakai (server: lembar.pangkas).
    // Dulu batas maksimal membuat hampir semua jenis mati begitu ada kolom ketiga.
    if (!(nd >= a.dim[0] && nu >= a.ukuran[0] && nd + nu > 0)) return false;
    if (a.geo === "titik" && !(punyaGeo(d, "lintang") && punyaGeo(d, "bujur"))) return false;
    if (a.waktu && !d.some(p => p.waktu)) return false;
    return true;
  };
  function rekomendasi() {
    const d = dimensi(), nd = d.length, nu = ukuran().length;
    if (nd + nu === 0) return null;
    if (nd === 0) return nu === 1 ? "angka" : "tabel";
    const ukKolom = L.kolom.some(p => p.peran === "ukuran"), ukBaris = L.baris.some(p => p.peran === "ukuran");
    const dimKolom = L.kolom.some(p => p.peran === "dimensi"), dimBaris = L.baris.some(p => p.peran === "dimensi");
    // kolom geografis -> peta (lintang/bujur langsung jadi peta)
    if (sah("peta_titik", nd, nu)) return "peta_titik";
    if (nd === 1 && nu === 1 && punyaGeo(d, "wilayah")) return "peta_wilayah";
    if (nd === 1 && nu >= 2 && ukKolom && ukBaris && sah("sebar", nd, nu)) return "sebar";
    // dimensi di Kolom & Baris, ukuran hanya di Warna/Ukuran -> tabel sorot (peta panas)
    if (nd === 2 && nu === 1 && dimKolom && dimBaris && !ukKolom && !ukBaris) return "peta_panas";
    if (nd >= 3 && dimKolom && dimBaris && sah("tabel_pivot", nd, nu)) return "tabel_pivot";
    if (d.some(p => p.waktu) && nu >= 1 && sah("garis", nd, nu)) return "garis";
    if (sah("batang", nd, nu)) return "batang";
    if (sah("tabel_pivot", nd, nu)) return "tabel_pivot";
    return "tabel";
  }
  const tandaEfektif = () => L.tanda === "otomatis" ? rekomendasi() : L.tanda;
  const kebutuhan = t => {
    const a = Studio.awal.aturan[t];
    const r = (x, n) => x[0] === x[1] ? `${x[0]} ${n}` : `${x[0]}–${x[1]} ${n}`;
    const tambahan = a.geo === "titik" ? " (termasuk lintang & bujur)" : a.waktu ? " (termasuk tanggal)" : "";
    return `${a.label}: ${r(a.dim, "dimensi")}${tambahan}, ${r(a.ukuran, "ukuran")}. Kolom lebih dari itu tidak dipakai (ditandai pudar)`;
  };

  function renderShowMe() {
    const nd = dimensi().length, nu = ukuran().length, rek = rekomendasi(), efektif = tandaEfektif();
    const grup = {};
    Object.entries(Studio.awal.aturan).forEach(([t, a]) => (grup[a.grup] ??= []).push(t));
    $("#showme").innerHTML = Object.entries(grup).map(([g, daftar]) => `<div class="grupJenis">${esc(g)}</div>` +
      daftar.map(t => `<button class="jenis ${t === rek ? "saran" : ""} ${t === efektif ? "aktif" : ""}" data-t="${t}"
        ${sah(t, nd, nu) ? "" : "disabled"} title="${esc(kebutuhan(t))}">
        <svg viewBox="0 0 40 26" style="color:var(--navy2)">${Studio.ikonTanda[t]}</svg>${esc(Studio.awal.aturan[t].label)}</button>`).join("")).join("");
    $$("#showme .jenis").forEach(b => {
      b.onclick = () => { L.tanda = b.dataset.t; $("#pilihTanda").value = L.tanda; perbarui(); };
      b.onmouseenter = () => { $("#butuh").textContent = kebutuhan(b.dataset.t); };
      b.onmouseleave = tulisButuh;
    });
    tulisButuh();
    renderJenis();
  }
  /* Popover jenis chart (PK 2.7): hanya jenis yang kompatibel dengan pil saat ini (sah()), plus "Otomatis" dan jenis aktif. */
  let fokusJ = -1;
  const daftarJenis = () => {
    const nd = dimensi().length, nu = ukuran().length, rek = rekomendasi();
    const semua = [["otomatis", "Otomatis", "", ""], ...Object.entries(Studio.awal.aturan)
      .filter(([t]) => t === L.tanda || sah(t, nd, nu)).map(([t, a]) => [t, a.label, a.grup, t === rek ? "saran" : ""])];
    return semua;
  };
  function renderJenis() {
    const tb = $("#tombolJenis"); if (!tb) return;
    const aktif = L.tanda, a = Studio.awal.aturan[aktif], efektif = tandaEfektif();
    tb.querySelector(".nmJ").innerHTML = aktif === "otomatis" ? `<span>Otomatis</span>${efektif && Studio.awal.aturan[efektif] ? ` · <span>${esc(Studio.awal.aturan[efektif].label)}</span>` : ""}` : `<span>${esc(a.label)}</span>`;
    const ik = aktif === "otomatis" ? efektif : aktif;
    tb.querySelector(".ikJ").innerHTML = ik && Studio.ikonTanda[ik] ? `<svg viewBox="0 0 40 26">${Studio.ikonTanda[ik]}</svg>` : "";
    const pop = $("#popJenis"); let g = null;
    pop.innerHTML = daftarJenis().map(([t, lb, grup, cls], i) => (grup && grup !== g ? (g = grup, `<div class="grupJ" role="presentation">${esc(grup)}</div>`) : "") +
      `<div class="pilJenis ${cls}" role="option" id="pj_${t}" data-t="${t}" data-i="${i}" aria-selected="${t === aktif}" title="${t === "otomatis" ? "" : esc(kebutuhan(t))}">` +
      `${t !== "otomatis" && Studio.ikonTanda[t] ? `<svg viewBox="0 0 40 26">${Studio.ikonTanda[t]}</svg>` : ""}<span>${esc(lb)}</span></div>`).join("");
    pop.querySelectorAll(".pilJenis").forEach(el => { el.onclick = () => pilihJenis(el.dataset.t); });
  }
  function bukaJenis(buka) {
    const pop = $("#popJenis"), tb = $("#tombolJenis");
    pop.hidden = !buka; tb.setAttribute("aria-expanded", String(buka));
    if (buka) { renderJenis(); const o = [...pop.querySelectorAll(".pilJenis")]; fokusJ = Math.max(0, o.findIndex(e => e.dataset.t === L.tanda)); aturFokusJ(); }
    else tb.removeAttribute("aria-activedescendant");
  }
  function aturFokusJ() {
    const o = [...$("#popJenis").querySelectorAll(".pilJenis")];
    o.forEach((e, i) => e.classList.toggle("fokus", i === fokusJ));
    if (o[fokusJ]) { $("#tombolJenis").setAttribute("aria-activedescendant", o[fokusJ].id); o[fokusJ].scrollIntoView({block: "nearest"}); }
  }
  function pilihJenis(t) {
    bukaJenis(false); $("#tombolJenis").focus();
    if (t === L.tanda) return;
    L.tanda = t; $("#pilihTanda").value = t; perbarui();
  }
  function pasangJenis() {
    const tb = $("#tombolJenis"), pop = $("#popJenis");
    tb.onclick = () => bukaJenis(pop.hidden);
    tb.onkeydown = e => {
      const n = pop.querySelectorAll(".pilJenis").length;
      if (pop.hidden) { if (["ArrowDown", "ArrowUp"].includes(e.key)) { e.preventDefault(); bukaJenis(true); } return; }
      if (e.key === "ArrowDown") { e.preventDefault(); fokusJ = (fokusJ + 1) % n; aturFokusJ(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); fokusJ = (fokusJ - 1 + n) % n; aturFokusJ(); }
      else if (e.key === "Home") { e.preventDefault(); fokusJ = 0; aturFokusJ(); }
      else if (e.key === "End") { e.preventDefault(); fokusJ = n - 1; aturFokusJ(); }
      else if (e.key === "Enter" || e.key === " ") { e.preventDefault(); const el = pop.querySelectorAll(".pilJenis")[fokusJ]; if (el) pilihJenis(el.dataset.t); }
      else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); bukaJenis(false); }
      else if (e.key === "Tab") bukaJenis(false);
    };
    document.addEventListener("click", e => { if (!pop.hidden && !e.target.closest(".jenisWrap")) bukaJenis(false); });
  }
  function tulisButuh() {
    const rek = rekomendasi();
    $("#butuh").innerHTML = rek ? `Bingkai emas = rekomendasi (<b>${esc(Studio.awal.aturan[rek].label)}</b>). Arahkan ke jenis lain untuk melihat kebutuhannya.`
      : "Seret kolom ke rak untuk melihat jenis grafik yang cocok.";
  }

  /* ---------- Panel Data ---------- */
  async function gantiDataset(id, spec = null) {
    L.ds = Number(id);
    L.bidang = await Studio.api(`/studio/api/bidang/${L.ds}`);
    L.hierarki = (await Studio.api(`/studio/api/hierarki/${L.ds}`).catch(() => ({hierarki: []}))).hierarki;
    $("#pilihDataset").value = L.ds;
    if (spec) terapkanSpec(spec); else bersihkan(false);
    renderBidang(); muatSaran();
  }

  function renderBidang() {
    const cari = $("#cariBidang").value.trim().toLowerCase();
    const tag = b => b.jenis === "geo" ? "Geo" : b.jenis === "tanggal" ? "Tgl" : b.jenis === "metrik" ? "f(x)" : b.jenis === "angka" ? "#" : "Abc";
    const isi = daftar => daftar.filter(b => !cari || (b.label || b.field).toLowerCase().includes(cari)).map(b =>
      `<div class="bidang ${b.peran}" draggable="true" data-f="${esc(b.field)}" data-p="${b.peran}" title="${esc(b.keterangan || b.field)}">
        <span class="tag">${tag(b)}</span>${esc(b.label || b.field)}${b.hitung ? '<span class="tandaHitung" title="Definisi Studio. Klik kanan: ubah / hapus">ƒ</span>' : ""}</div>`).join("") || '<div class="ket">–</div>';
    $("#daftarHierarki").innerHTML = L.hierarki.map(h => `<div class="bidang dimensi hierarki" draggable="true" data-h="${esc(h.nama)}"
        title="Seret ke rak. Klik kanan: hapus."><span class="tag">⛬</span>${esc(h.nama)}<small>${h.kolom.map(esc).join(" › ")}</small></div>`).join("")
      || '<div class="ket">Belum ada. Seret satu dimensi ke atas dimensi lain (mis. kecamatan ke atas kab_kota) untuk membuat hierarki.</div>';
    $$("#daftarHierarki .bidang").forEach(el => {
      const h = L.hierarki.find(x => x.nama === el.dataset.h);
      el.ondragstart = e => e.dataTransfer.setData("text/plain", JSON.stringify({sumber: "panel", pil: pilHierarki(h)}));
      el.ondblclick = () => { L.kolom.push(pilHierarki(h)); perbarui(); };
      el.oncontextmenu = e => { e.preventDefault(); Studio.menu(e.clientX, e.clientY, [
        {label: "Ubah hierarki…", aksi: () => dialogHierarki(h)}, {label: "Hapus hierarki", aksi: () => hapusHierarki(h)}]); };
    });
    $("#daftarDimensi").innerHTML = isi(L.bidang.dimensi);
    $("#daftarUkuran").innerHTML = isi(L.bidang.ukuran);
    $$("#panelData .bidang[data-f]").forEach(el => {           // kolom biasa (item hierarki diurus di atas)
      const b = cariBidang(el.dataset.f, el.dataset.p);
      el.ondragstart = e => e.dataTransfer.setData("text/plain", JSON.stringify({sumber: "panel", pil: salin(b)}));
      el.ondblclick = () => { (b.peran === "dimensi" ? L.kolom : L.baris).push(salin(b)); perbarui(); };
      const menuBidang = [
        ...(b.hitung ? [{label: "Ubah rumus…", aksi: () => dialogDefinisi(b.peran, b)}, {label: "Hapus definisi", aksi: () => hapusDefinisi(b)}] : []),
        ...(b.peran === "dimensi" && b.jenis === "teks" && !b.hitung && Studio.awal.izin.dataset
          ? [{label: "Kelompokkan nilai…", aksi: () => dialogKelompok(b)}] : [])];
      if (menuBidang.length) el.oncontextmenu = e => { e.preventDefault(); Studio.menu(e.clientX, e.clientY, menuBidang); };
      if (b.peran === "dimensi") zonaTumpuk(el, d => dialogHierarki(null, {kolom: [b.field, d.field],
        saran: `${b.label || b.field} › ${d.label || d.field}`}));
    });
    $$("#daftarHierarki .bidang").forEach(el => {
      const h = L.hierarki.find(x => x.nama === el.dataset.h);
      zonaTumpuk(el, d => tambahLevel(h, d.field));
    });
  }
  /* ---------- Ukuran & dimensi terdefinisi (definisi.py) ---------- */
  const CONTOH_DEF = {
    ukuran: [["Rasio", "SUM(a) / SUM(b)"], ["Rata-rata", "AVG(a)"], ["Hitung unik", "COUNT(DISTINCT a)"],
             ["Jumlah bersyarat", "SUM(CASE WHEN a > 0 THEN b ELSE 0 END)"], ["Selisih", "SUM(a) - SUM(b)"]],
    dimensi: [["Kelompok nilai", "CASE WHEN a >= 1000000 THEN 'Besar' WHEN a >= 100000 THEN 'Sedang' ELSE 'Kecil' END"],
              ["Gabung teks", "concat(a, ' - ', b)"], ["Hitung per baris", "a * b"], ["Ya/Tidak", "CASE WHEN a > 0 THEN 'Ya' ELSE 'Tidak' END"]],
  };
  function dialogDefinisi(jenis, lama = null) {
    const ukuran = jenis === "ukuran";
    const kolom = [...L.bidang.dimensi, ...L.bidang.ukuran].filter(b => !b.metrik && b.field !== "__baris__");
    Studio.dialog({judul: lama ? `Ubah ${jenis}: ${lama.field}` : (ukuran ? "Ukuran baru" : "Dimensi baru"), ok: "Simpan", isi: `<div class="dlgDef">
      <div class="duaKolom"><label>Nama<input type="text" id="dfNama" value="${esc(lama?.field || "")}" placeholder="${ukuran ? "mis. margin_persen" : "mis. kelompok_harga"}" maxlength="60"></label>
        ${ukuran ? `<label>Format<select id="dfFormat"><option value="angka">Angka ringkas (1,2 jt)</option><option value="ribuan">Ribuan (1.234)</option><option value="desimal">Desimal (1.234,56)</option><option value="persen">Persen (12,3%)</option><option value="rupiah">Mata uang</option></select></label>` : "<span></span>"}</div>
      <label style="display:block;margin-top:8px">Rumus ${ukuran ? "(agregat: SUM, AVG, COUNT, MIN, MAX…)" : "(per baris, tanpa SUM/AVG)"}
        <textarea id="dfRumus" spellcheck="false" placeholder="${esc(CONTOH_DEF[jenis][0][1])}">${esc(lama?.rumus || "")}</textarea></label>
      <div class="ket">Klik kolom untuk menyisipkan:</div>
      <div class="chipKolom" id="dfKolom">${kolom.map(b => `<button type="button" data-k="${esc(b.field)}">${esc(b.field)}</button>`).join("")}</div>
      <div class="ket">Contoh rumus (ganti a, b dengan kolom):</div>
      <div class="chipKolom" id="dfContoh">${CONTOH_DEF[jenis].map(([n, r]) => `<button type="button" data-r="${esc(r)}" title="${esc(r)}">${esc(n)}</button>`).join("")}</div>
      <button type="button" class="kedua kecil" id="dfUji">Uji rumus</button><div class="hasilUji" id="dfHasil"></div>
      <p class="ket">${ukuran ? "Ukuran dihitung ulang di setiap pengelompokan, jadi rasio tetap benar per cabang, per bulan, dan total."
        : "Dimensi dihitung per baris data, lalu bisa dipakai di rak, filter, dan hierarki."} Tersimpan di dataset: tersedia untuk semua chart & pengguna dataset ini.</p></div>`,
      padaOk: () => { simpanDefinisi(jenis, lama); return false; }});
    const ta = $("#dfRumus");
    const sisip = teks => { const a = ta.selectionStart, z = ta.selectionEnd; ta.value = ta.value.slice(0, a) + teks + ta.value.slice(z); ta.focus(); ta.selectionStart = ta.selectionEnd = a + teks.length; };
    $("#dfKolom").onclick = e => { const b = e.target.closest("[data-k]"); if (b) sisip(b.dataset.k); };
    $("#dfContoh").onclick = e => { const b = e.target.closest("[data-r]"); if (b) { ta.value = b.dataset.r; ta.focus(); } };
    $("#dfUji").onclick = async () => {
      $("#dfHasil").innerHTML = "Menguji…";
      try {
        const r = await Studio.api(`/studio/api/definisi/${L.ds}/uji`, {jenis, rumus: ta.value});
        $("#dfHasil").innerHTML = `<span style="color:#12805C">✓ Rumus sah.</span> Contoh hasil: <b>${r.contoh.map(v => esc(v == null ? "(kosong)" : tampilNilai(v))).join(", ") || "(tanpa baris)"}</b>`;
      } catch (e) { $("#dfHasil").innerHTML = `<span style="color:var(--merah)">${esc(e.message)}</span>`; }
    };
  }
  // Kelompokkan nilai: pilih nilai -> kelompok bernama, tanpa menulis rumus.
  // Hasilnya dimensi terdefinisi biasa (CASE WHEN ... END), jadi bisa diubah lewat "Ubah rumus…".
  async function dialogKelompok(b) {
    let nilai;
    try { nilai = (await Studio.api(`/studio/api/nilai/${L.ds}?kolom=${encodeURIComponent(b.field)}`)).filter(v => v != null); }
    catch (e) { Studio.notif(esc(e.message), true); return; }
    if (nilai.length > 300) { Studio.notif("Kolom ini punya lebih dari 300 nilai; kelompokkan lewat + Dimensi dengan rumus.", true); return; }
    const N = 4, opsi = `<option value="">(tidak dikelompokkan)</option>` + [...Array(N)].map((_, i) => `<option value="${i}">Kelompok ${i + 1}</option>`).join("");
    Studio.dialog({judul: `Kelompokkan nilai: ${b.field}`, ok: "Buat dimensi", isi: `<div class="dlgDef">
      <div class="duaKolom"><label>Nama dimensi baru<input type="text" id="kgNama" value="${esc(b.field)}_kelompok" maxlength="60"></label>
        <label>Nilai lain<select id="kgSisa"><option value="asli">tetap nilai aslinya</option><option value="lain">gabung jadi "Lainnya"</option></select></label></div>
      <div class="duaKolom" style="margin-top:8px">${[...Array(N)].map((_, i) => `<label>Nama kelompok ${i + 1}<input type="text" class="kgJudul" data-i="${i}" placeholder="mis. ${["Jawa", "Luar Jawa", "Prioritas", "Lain-lain"][i]}"></label>`).join("")}</div>
      <p class="ket" style="margin:8px 0 4px">Pilih kelompok untuk tiap nilai:</p>
      <div class="nilaiList" id="kgNilai" style="max-height:220px">${nilai.map((v, i) => `<label style="display:flex;justify-content:space-between;gap:8px">
        <span>${esc(v)}</span><select data-n="${i}">${opsi}</select></label>`).join("")}</div>
      <div class="hasilUji" id="dfHasil"></div></div>`,
      padaOk: () => {
        const q = s => "'" + String(s).replace(/'/g, "''") + "'";
        const judul = $$(".kgJudul").map(x => x.value.trim()), anggota = judul.map(() => []);
        $$("#kgNilai select").forEach(s => { if (s.value !== "") anggota[+s.value].push(nilai[+s.dataset.n]); });
        const cabang = anggota.map((a, i) => (a.length ? `WHEN ${b.field} IN (${a.map(q).join(", ")}) THEN ${q(judul[i] || `Kelompok ${i + 1}`)}` : "")).filter(Boolean);
        if (!cabang.length) { $("#dfHasil").innerHTML = '<span style="color:var(--merah)">Pilih kelompok untuk minimal satu nilai.</span>'; return false; }
        const rumus = `CASE ${cabang.join(" ")} ELSE ${$("#kgSisa").value === "lain" ? "'Lainnya'" : b.field} END`;
        Studio.api(`/studio/api/definisi/${L.ds}`, {jenis: "dimensi", nama: $("#kgNama").value.trim(), rumus, lama: ""}).then(r => {
          L.bidang = r.bidang; renderBidang(); Studio.tutupDialog();
          Studio.notif(`Dimensi <b>${esc(r.definisi.nama)}</b> dibuat dari ${cabang.length} kelompok. Seret ke rak; klik kanan untuk mengubah rumusnya.`);
        }).catch(e => { $("#dfHasil").innerHTML = `<span style="color:var(--merah)">${esc(e.message)}</span>`; });
        return false;
      }});
  }
  /* ---------- Jelaskan perubahan (klik kanan titik pada sumbu waktu) ----------
     Server membandingkan titik ini dengan titik sebelumnya per nilai tiap dimensi lain (sps_studio/jelaskan.py). */
  function menuJelaskan(nama, ev) {
    const xs = urutX(), n = xs.findIndex(v => String(v) === String(nama)), x = xs[n], sebelum = n > 0 ? xs[n - 1] : undefined;   // "sebelumnya" = urut waktu
    if (x === undefined) return;                                // ramalan / di luar data
    if (sebelum === undefined) { Studio.notif("Titik pertama tidak punya titik sebelumnya untuk dibandingkan.", true); return; }
    Studio.menu(ev.clientX, ev.clientY, [{label: `Jelaskan perubahan ${x}`, aksi: () => dialogJelaskan(x, sebelum)}]);
  }
  const urutX = () => {
    const dx = L.hasil.dimensi[0];
    return [...new Set(L.hasil.baris.map(b => b[dx]))].sort((a, b) => (String(a) < String(b) ? -1 : 1));
  };
  async function dialogJelaskan(x, sebelum) {
    Studio.dialog({judul: `Jelaskan perubahan: ${x}`, ok: "Tutup", isi: '<div id="hasilJelaskan" class="ket">Membandingkan dengan titik sebelumnya per dimensi…</div>', padaOk: () => {}});
    let j;
    try { j = await Studio.api("/studio/api/jelaskan", {spec: spec(), x, x_sebelum: sebelum}); }
    catch (e) { $("#hasilJelaskan").innerHTML = `<span style="color:var(--merah)">${esc(e.message)}</span>`; return; }
    const tanda = v => (v >= 0 ? "▲ +" : "▼ ") + fmtRingkas.format(v);
    $("#hasilJelaskan").innerHTML = `<p><b>${esc(j.ukuran)}</b> ${j.selisih >= 0 ? "naik" : "turun"} <b>${tanda(j.selisih)}</b>
        ${j.persen != null ? `(${j.persen >= 0 ? "+" : ""}${(Math.round(j.persen * 10) / 10).toLocaleString("id-ID")}%)` : ""} dari ${esc(j.x_sebelum)} ke ${esc(j.x)}.</p>` +
      (j.rincian.length ? j.rincian.map((r, n) => `<div style="margin-top:10px"><b>${n === 0 ? "Paling menjelaskan: " : ""}${esc(r.dimensi)}</b>
        <span class="ket">(${Math.round(r.pusat)}% perubahan terpusat di 2 nilai teratas)</span>
        <table class="data" style="margin-top:4px"><tr><th>Nilai</th><th>${esc(j.x_sebelum)}</th><th>${esc(j.x)}</th><th>Selisih</th><th>Sumbangan</th></tr>
        ${r.teratas.map(b => `<tr><td>${esc(b.nilai ?? "(kosong)")}</td><td class="n">${fmtRingkas.format(b.dulu)}</td><td class="n">${fmtRingkas.format(b.kini)}</td>
          <td class="n" style="color:${b.selisih >= 0 ? "var(--hijau,#0B7A52)" : "var(--merah)"}">${tanda(b.selisih)}</td>
          <td class="n">${b.porsi == null ? "–" : Math.round(b.porsi) + "%"}</td></tr>`).join("")}</table></div>`).join("")
        : '<p class="ket">Tidak ada dimensi lain (teks dengan 2–50 nilai) untuk merinci perubahan.</p>');
  }

  /* ---------- Simulasi what-if ----------
     Menggeser satu ukuran naik/turun sekian persen di browser, di atas hasil kueri. Tidak menyentuh dataset
     (tetap bisa diekstrak & di-cache). Bawaan: hanya pratinjau. "Simpan sebagai skenario" = ikut tersimpan ke chart
     (server: lembar._metrik_simpan, SQL "(agregat) * faktor"). Garis analitik disembunyikan selama simulasi
     karena dihitung dari nilai asli. */
  function simulasiAktif() {
    const s = L.simulasi;
    return s && s.persen && L.hasil?.ukuran?.includes(s.ukuran) ? s : null;
  }
  function denganSimulasi(h) {
    const s = simulasiAktif();
    if (!s) return h;
    const faktor = 1 + s.persen / 100;
    return {...h, analitik: null, baris: h.baris.map(b => (typeof b[s.ukuran] === "number" ? {...b, [s.ukuran]: b[s.ukuran] * faktor} : b))};
  }
  function isiSimulasi() {
    const ukuran = L.hasil?.ukuran || [], s = L.simulasi || {ukuran: "", persen: 0};
    if (!ukuran.includes(s.ukuran)) L.simulasi = {ukuran: ukuran[0] || "", persen: ukuran.length ? s.persen : 0};
    $("#simUkuran").innerHTML = ukuran.map(u => `<option ${u === L.simulasi.ukuran ? "selected" : ""}>${esc(u)}</option>`).join("");
    $("#simUkuran").disabled = $("#simPersen").disabled = !ukuran.length || L.hasil.kalkulasi !== "";
    if ($("#simPersen").disabled) L.simulasi.persen = 0;
    $("#simSimpan").disabled = !L.simulasi.persen; $("#simSimpan").checked = !!L.simSimpan;
    $("#simPersen").value = L.simulasi.persen; $("#simNilai").textContent = `${L.simulasi.persen > 0 ? "+" : ""}${L.simulasi.persen}%`;
  }
  async function simpanDefinisi(jenis, lama) {
    try {
      const r = await Studio.api(`/studio/api/definisi/${L.ds}`, {jenis, nama: $("#dfNama").value.trim(), rumus: $("#dfRumus").value,
        format: $("#dfFormat")?.value, lama: lama?.field || ""});
      L.bidang = r.bidang; renderBidang(); Studio.tutupDialog();
      Studio.notif(`${jenis === "ukuran" ? "Ukuran" : "Dimensi"} <b>${esc(r.definisi.nama)}</b> tersimpan. Seret ke rak untuk memakainya.`);
      if (lama) perbarui();
    } catch (e) { $("#dfHasil").innerHTML = `<span style="color:var(--merah)">${esc(e.message)}</span>`; }
  }
  async function hapusDefinisi(b) {
    if (!confirm(`Hapus ${b.peran} "${b.field}" dari dataset?`)) return;
    try {
      L.bidang = (await Studio.api(`/studio/api/definisi/${L.ds}/hapus`, {jenis: b.peran, nama: b.field})).bidang;
      renderBidang(); Studio.notif(`"${esc(b.field)}" dihapus.`);
    } catch (e) { Studio.notif(esc(e.message), true); }
  }

  // Seret dimensi dari panel ke atas dimensi lain = hierarki baru; ke atas hierarki = tambah level.
  function zonaTumpuk(el, aksi) {
    el.ondragover = e => { e.preventDefault(); e.stopPropagation(); el.classList.add("tumpuk"); };
    el.ondragleave = () => el.classList.remove("tumpuk");
    el.ondrop = e => {
      e.preventDefault(); e.stopPropagation(); el.classList.remove("tumpuk");
      let d;
      try { d = JSON.parse(e.dataTransfer.getData("text/plain")); } catch (x) { return; }
      const p = d.sumber === "panel" ? d.pil : null;
      if (!p || p.peran !== "dimensi" || p.hierarki || p.field === el.dataset.f) {
        if (d.sumber !== "panel") { buang(d.sumber, d.idx); perbarui(); }      // pil dari rak tetap = buang
        return;
      }
      aksi(p);
    };
  }
  async function tambahLevel(h, field) {
    if (h.kolom.includes(field)) { Studio.notif(`${esc(field)} sudah ada di hierarki ${esc(h.nama)}.`, true); return; }
    try {
      L.hierarki = (await Studio.api(`/studio/api/hierarki/${L.ds}`, {nama: h.nama, kolom: [...h.kolom, field]})).hierarki;
      renderBidang();
      Studio.notif(`<b>${esc(field)}</b> jadi level ke-${h.kolom.length + 1} hierarki <b>${esc(h.nama)}</b>. Klik kanan hierarki untuk mengubah urutan.`);
    } catch (e) { Studio.notif(esc(e.message), true); }
  }
  const cariBidang = (f, peran) => L.bidang[peran].find(b => b.field === f);

  /* ---------- Hierarki: beberapa kolom bertingkat dipakai seperti satu kolom ---------- */
  function pilHierarki(h, level = 0, jalur = []) {
    const b = cariBidang(h.kolom[level], "dimensi") || {field: h.kolom[level], peran: "dimensi"};
    return {...salin(b), hierarki: h.nama, kolomH: [...h.kolom], level, jalur: [...jalur]};
  }
  function telusuri(p, arah, nilai = null) {
    // arah +1 = turun satu level (semua nilai, atau ke dalam `nilai`); -1 = naik satu level
    const level = p.level + arah;
    if (level < 0 || level >= p.kolomH.length) return false;
    if (arah > 0 && nilai !== null) p.jalur.push(String(nilai));
    if (arah < 0 && p.jalur.length > level) p.jalur = p.jalur.slice(0, level);
    const b = cariBidang(p.kolomH[level], "dimensi") || {};
    Object.assign(p, {field: p.kolomH[level], level, waktu: !!b.waktu, geo: b.geo || "", dttm: !!b.dttm, label: b.label});
    return true;
  }
  const pilTelusur = () => [...L.kolom, ...L.baris, L.warna].find(p => p?.hierarki && p.level < p.kolomH.length - 1);
  // lama = hierarki yang diubah; awal = {kolom, saran} dari seret-tumpuk (kolom sudah berurutan, tinggal beri nama).
  function dialogHierarki(lama = null, awal = null) {
    const urut = [...(lama?.kolom || awal?.kolom || [])];
    const tulis = () => $$("#hKolom label").forEach(l => {
      const i = urut.indexOf(l.dataset.f), no = $(".no", l);
      no.textContent = i + 1; no.classList.toggle("ada", i >= 0); $("input", l).checked = i >= 0;
    });
    Studio.dialog({judul: lama ? `Ubah hierarki: ${lama.nama}` : "Hierarki baru", ok: "Simpan", isi: `
      <label>Nama hierarki (nama kolom baru)<input type="text" id="hNama" value="${esc(lama?.nama || awal?.saran || "")}" placeholder="mis. Wilayah" maxlength="80"></label>
      <p class="ket">Centang kolom berurutan dari yang paling umum ke paling rinci (mis. provinsi, kabupaten, kecamatan, kelurahan).</p>
      <div class="nilaiList urutHierarki" id="hKolom">${L.bidang.dimensi.map(b => `<label data-f="${esc(b.field)}">
        <input type="checkbox"><span class="no"></span>${esc(b.label || b.field)}</label>`).join("")}</div>`,
      padaOk: async () => {
        const nama = $("#hNama").value.trim();
        if (!nama || urut.length < 2) { Studio.notif("Isi nama dan pilih minimal 2 kolom berurutan.", true); return false; }
        try {
          if (lama && lama.nama !== nama) await Studio.api(`/studio/api/hierarki/${L.ds}/hapus`, {nama: lama.nama});
          L.hierarki = (await Studio.api(`/studio/api/hierarki/${L.ds}`, {nama, kolom: urut})).hierarki;
          renderBidang(); Studio.notif(`Hierarki <b>${esc(nama)}</b> tersimpan. Seret ke rak, lalu klik batang/irisan untuk menelusuri.`);
        } catch (e) { Studio.notif(esc(e.message), true); return false; }
      }});
    if (awal) { const n = $("#hNama"); n.focus(); n.select(); }
    $$("#hKolom label").forEach(l => { $("input", l).onchange = () => {
      const f = l.dataset.f, i = urut.indexOf(f);
      if (i >= 0) urut.splice(i, 1); else urut.push(f);
      tulis();
    }; });
    tulis();
  }
  async function hapusHierarki(h) {
    if (!confirm(`Hapus hierarki "${h.nama}"? Lembar kerja yang memakainya tetap memakai kolom biasa.`)) return;
    try { L.hierarki = (await Studio.api(`/studio/api/hierarki/${L.ds}/hapus`, {nama: h.nama})).hierarki; renderBidang(); }
    catch (e) { Studio.notif(esc(e.message), true); }
  }

  /* ---------- Rak ---------- */
  function renderRak() {
    $$(".rak").forEach(z => {
      const rak = z.dataset.rak;
      const isi = rak === "filter" ? L.filter.map(f => f.pil) : RAK_SATU.includes(rak) ? [L[rak]].filter(Boolean) : L[rak];
      z.innerHTML = "";
      isi.forEach((p, i) => z.appendChild(elPil(p, rak, i)));
      z.classList.toggle("kosong", !isi.length);
    });
  }

  function elPil(p, rak, i) {
    const el = document.createElement("div");
    el.className = `pil ${p.peran}`; el.draggable = true; el.dataset.kunci = kunciPil(p);
    const f = rak === "filter" ? L.filter[i] : null;
    const teks = f ? `${labelPil(p)}${f.nilai ? ` (${f.nilai.length})` : ""}` : labelPil(p);
    const tombolH = p.hierarki && rak !== "filter"
      ? `<button class="telusur naik" title="Naik level" ${p.level ? "" : "disabled"}>◂</button>`
        + `<button class="telusur turun" title="Telusuri ke ${esc(p.kolomH[p.level + 1] || "")}" ${p.level < p.kolomH.length - 1 ? "" : "disabled"}>▸</button>` : "";
    el.innerHTML = `${tombolH}<span>${esc(teks)}</span><button class="x" title="Buang">×</button>`;
    if (tombolH) {
      $(".naik", el).onclick = e => { e.stopPropagation(); if (telusuri(p, -1)) perbarui(); };
      $(".turun", el).onclick = e => { e.stopPropagation(); if (telusuri(p, 1)) perbarui(); };
    }
    el.ondragstart = e => e.dataTransfer.setData("text/plain", JSON.stringify({sumber: rak, idx: i}));
    $(".x", el).onclick = e => { e.stopPropagation(); buang(rak, i); perbarui(); };
    el.onclick = e => menuPil(e, p, rak, i);
    return el;
  }

  function menuPil(e, p, rak, i) {
    const item = [];
    if (rak === "filter") item.push({label: "Ubah filter…", aksi: () => bukaFilter(p, i)});
    else {
      if (p.peran === "ukuran" && !p.metrik && p.field !== "__baris__")
        Object.entries(AGG).forEach(([k, v]) => item.push({label: `${v} (${k})`, pilih: p.agg === k, aksi: () => { p.agg = k; perbarui(); }}));
      if (item.length) item.push("-");
      if (p.hierarki) {
        if (p.level < p.kolomH.length - 1) item.push({label: `Telusuri ke ${p.kolomH[p.level + 1]}`, aksi: () => { telusuri(p, 1); perbarui(); }});
        if (p.level) item.push({label: "Naik satu level", aksi: () => { telusuri(p, -1); perbarui(); }});
        if (p.jalur.length) item.push({label: "Kembali ke level teratas", aksi: () => { Object.assign(p, pilHierarki({nama: p.hierarki, kolom: p.kolomH})); perbarui(); }});
        item.push("-");
      } else if (p.peran === "dimensi") item.push({label: "Buat hierarki dari kolom ini…", aksi: () => dialogHierarki({nama: "", kolom: [p.field]})});
      item.push({label: "Saring dengan kolom ini…", aksi: () => bukaFilter(salin(p))});
    }
    item.push({label: "Buang", aksi: () => { buang(rak, i); perbarui(); }});
    Studio.menu(e.clientX, e.clientY, item);
  }

  function ambil(sumber, idx) {
    if (sumber === "filter") return L.filter[idx].pil;
    return RAK_SATU.includes(sumber) ? L[sumber] : L[sumber][idx];
  }
  function buang(rak, i) {
    if (rak === "filter") L.filter.splice(i, 1);
    else if (RAK_SATU.includes(rak)) L[rak] = null;
    else L[rak].splice(i, 1);
  }

  function terima(rak, d) {
    const pindah = d.sumber !== "panel";
    const pil = pindah ? ambil(d.sumber, d.idx) : d.pil;
    if (!pil) return;
    if (rak === "filter") { bukaFilter(salin(pil)); return; }     // filter = salinan, rak asal tetap
    if (pindah) buang(d.sumber, d.idx);
    if (RAK_SATU.includes(rak)) L[rak] = pil;
    else if (!L[rak].some(p => labelPil(p) === labelPil(pil))) L[rak].push(pil);
    perbarui();
  }

  function pasangSeret() {
    $$(".rak").forEach(z => {
      z.ondragover = e => { e.preventDefault(); z.classList.add("over"); };
      z.ondragleave = () => z.classList.remove("over");
      z.ondrop = e => { e.preventDefault(); z.classList.remove("over"); terima(z.dataset.rak, JSON.parse(e.dataTransfer.getData("text/plain"))); };
    });
    const pd = $("#panelData");                 // seret pil kembali ke panel Data = buang
    pd.ondragover = e => { e.preventDefault(); pd.classList.add("over"); };
    pd.ondragleave = () => pd.classList.remove("over");
    pd.ondrop = e => {
      e.preventDefault(); pd.classList.remove("over");
      const d = JSON.parse(e.dataTransfer.getData("text/plain"));
      if (d.sumber !== "panel") { buang(d.sumber, d.idx); perbarui(); }
    };
  }

  /* ---------- Filter ---------- */
  async function bukaFilter(pil, idx = null) {
    const lama = idx !== null ? L.filter[idx] : null;
    if (pil.peran === "dimensi") {
      let nilai;
      try { nilai = await Studio.api(`/studio/api/nilai/${L.ds}?kolom=${encodeURIComponent(pil.field)}`); }
      catch (e) { Studio.notif(esc(e.message), true); return; }
      const dipilih = new Set((lama?.nilai || nilai).map(String));
      let sets = [];
      try { sets = ((await Studio.api("/metrik/api/set")).set || []).filter(s => s.kolom === pil.field); } catch (e) { sets = []; }
      Studio.dialog({judul: `Filter: ${labelPil(pil)}`, isi: `
        <input type="text" id="fCari" placeholder="Cari nilai">
        <div style="margin:8px 0"><button class="kecil" id="fSemua">Semua</button> <button class="kecil" id="fKosong">Tidak ada</button>
          <button class="kecil" id="fSimpanSet" title="Simpan nilai yang dicentang sebagai set bernama, dipakai ulang di chart lain">Simpan sebagai set…</button>
          ${sets.length ? `<select id="fPakaiSet"><option value="">Pakai set…</option>${sets.map(s => `<option value="${esc(s.nama)}">${esc(s.nama)} (${s.jumlah})</option>`).join("")}</select>` : ""}</div>
        <div class="nilaiList" id="fNilai">${nilai.map(v => `<label><input type="checkbox" value="${esc(v)}" ${dipilih.has(String(v)) ? "checked" : ""}> ${esc(v ?? "(kosong)")}</label>`).join("")}</div>`,
        padaOk: () => {
          const pilih = $$("#fNilai input:checked").map(c => nilai.find(v => String(v) === c.value));
          if (!pilih.length) { Studio.notif("Pilih minimal satu nilai.", true); return false; }
          simpanFilter(idx, {pil, nilai: pilih});
        }});
      $("#fCari").oninput = () => $$("#fNilai label").forEach(l => { l.style.display = l.textContent.toLowerCase().includes($("#fCari").value.toLowerCase()) ? "" : "none"; });
      $("#fSemua").onclick = () => $$("#fNilai input").forEach(c => { c.checked = true; });
      $("#fKosong").onclick = () => $$("#fNilai input").forEach(c => { c.checked = false; });
      $("#fSimpanSet").onclick = async () => {
        const pilih = $$("#fNilai input:checked").map(c => c.value);
        if (!pilih.length) { Studio.notif("Centang minimal satu nilai.", true); return; }
        const nama = (prompt("Nama set (huruf, angka, garis bawah):") || "").trim();
        if (!nama) return;
        try { await Studio.api("/metrik/api/set", {nama, kolom: pil.field, nilai: pilih}); Studio.notif(`Set '${esc(nama)}' tersimpan.`); }
        catch (e) { Studio.notif(esc(e.message), true); }
      };
      if ($("#fPakaiSet")) $("#fPakaiSet").onchange = async () => {
        const n = $("#fPakaiSet").value; if (!n) return;
        try {
          const s = (await Studio.api(`/metrik/api/set?nama=${encodeURIComponent(n)}`)).set;
          const ada = new Set((s?.nilai || []).map(String));
          $$("#fNilai input").forEach(c => { c.checked = ada.has(c.value); });
        } catch (e) { Studio.notif(esc(e.message), true); }
      };
    } else {
      Studio.dialog({judul: `Filter: ${pil.field}`, isi: `
        <p class="ket">Menyaring baris data sebelum dijumlahkan. Kosongkan untuk tanpa batas.</p>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px">
          <label>Minimal<input type="number" id="fMin" value="${lama?.min ?? ""}"></label>
          <label>Maksimal<input type="number" id="fMaks" value="${lama?.max ?? ""}"></label></div>`,
        padaOk: () => {
          const min = $("#fMin").value === "" ? null : Number($("#fMin").value);
          const max = $("#fMaks").value === "" ? null : Number($("#fMaks").value);
          if (min === null && max === null) { Studio.notif("Isi minimal atau maksimal.", true); return false; }
          simpanFilter(idx, {pil, min, max});
        }});
    }
  }
  function simpanFilter(idx, f) {
    if (idx === null) L.filter.push(f); else L.filter[idx] = f;
    perbarui();
  }
  const filterSpec = () => [...L.filter.flatMap(f => f.nilai ? [{field: f.pil.field, op: "IN", nilai: f.nilai}]
    : [f.min !== null && {field: f.pil.field, op: ">=", nilai: f.min}, f.max !== null && {field: f.pil.field, op: "<=", nilai: f.max}].filter(Boolean)),
    // jalur penelusuran hierarki = filter tambahan per level di atasnya
    ...[...L.kolom, ...L.baris, L.warna].filter(p => p?.hierarki).flatMap(p => p.jalur.map((v, i) => ({field: p.kolomH[i], op: "IN", nilai: [v]})))];

  /* ---------- Spesifikasi & query ---------- */
  const spec = () => ({dataset_id: L.ds, judul: $("#judulLembar").value.trim(), tanda: tandaEfektif(),
    kolom: L.kolom.map(keSpec), baris: L.baris.map(keSpec), warna: keSpec(L.warna), ukuran: keSpec(L.ukuran),
    label: L.label, filter: filterSpec(), urut: L.urut, batas: L.topN || BATAS_PRATINJAU, analitik: L.analitik,
    kalkulasi: L.kalkulasi || "", skala_warna: !!L.skala, peta_batas: tandaEfektif() === "peta_batas" ? (+L.batas || 0) : 0, kustom: tandaEfektif() === "kustom" ? (+L.kustom || 0) : 0, ambang: TANDA_AMBANG.includes(tandaEfektif()) ? L.ambang : {},
    bertingkat: bertingkatSah(),
    simulasi: L.simSimpan && simulasiAktif() ? {ukuran: L.simulasi.ukuran, persen: L.simulasi.persen} : null});
  /* ---------- Kalkulasi bertingkat (total tetap per kelompok, setara LOD) ---------- */
  const bertingkatSah = () => (L.bertingkat || []).filter(b => b.kelompok.every(k => dimensi().some(d => d.field === k))
    && (b.field === "__baris__" || ukuran().some(u => u.field === b.field)));
  function renderBertingkat() {
    const u = ukuran(), d = dimensi();
    $("#barisBertingkat").style.display = d.length && u.length && tandaEfektif() === "tabel" || d.length >= 2 && u.length ? "" : "none";
    $("#btUkuran").innerHTML = u.map((p, i) => `<option value="${i}">${esc(p.agg || "SUM")}(${esc(p.nama || p.field)})</option>`).join("");
    $("#btKelompok").innerHTML = `<option value="">per seluruh data</option>` + d.map(p => `<option value="${esc(p.field)}">per ${esc(p.nama || p.field)}</option>`).join("");
    const sah = new Set(bertingkatSah());
    $("#daftarBertingkat").innerHTML = (L.bertingkat || []).map((b, i) =>
      `<span class="chip" style="${sah.has(b) ? "" : "opacity:.5"}" title="${sah.has(b) ? "" : "Tidak dipakai: kolom tidak ada di rak"}">${esc(b.nama)} <button type="button" data-hb="${i}" aria-label="Hapus">×</button></span>`).join("");
    $$("#daftarBertingkat [data-hb]").forEach(t => t.onclick = () => { L.bertingkat.splice(+t.dataset.hb, 1); perbarui(); });
  }
  function tambahBertingkat() {
    const p = ukuran()[+$("#btUkuran").value]; if (!p) return;
    const k = $("#btKelompok").value, dim = dimensi().find(x => x.field === k);
    if ((L.bertingkat || []).length >= 5) return;
    (L.bertingkat = L.bertingkat || []).push({nama: `Tetap ${p.agg || "SUM"}(${p.nama || p.field})${k ? " per " + (dim?.nama || k) : ""}`.slice(0, 60),
      field: p.field, agg: p.agg || "SUM", kelompok: k ? [k] : [], ikut_filter: false});
    perbarui();
  }
  const horizontal = () => L.baris.some(p => p.peran === "dimensi") && !L.kolom.some(p => p.peran === "dimensi");

  /* ---------- Wawasan (PK 2.9) ----------
     Temuan dihitung server dari baris hasil yang sama dengan tabel "Lihat data" (sps_studio/wawasan.py);
     kalimat disusun dari angka itu, tanpa LLM. "Pasang" menaruh kalimat sebagai keterangan di bawah grafik. */
  function renderWawasan() {
    const el = $("#panelWawasan"), w = L.hasil?.wawasan;
    if (!el) return;
    if (!w) { el.innerHTML = '<p class="ket">Susun lembar kerja untuk melihat temuan dari datanya.</p>'; return; }
    const sim = simulasiAktif() ? '<p class="ket">Simulasi aktif: wawasan memakai data asli, bukan angka simulasi.</p>' : "";
    el.innerHTML = sim + (w.kartu.length ? w.kartu.map((k, i) => `<div class="kartuW" data-i="${i}"><h4>${esc(k.judul)}</h4>
        <p>${esc(k.kalimat)}</p><button type="button" class="kedua kecil" data-pasang="${i}">${L.pasang.includes(k.kalimat) ? "Lepas dari lembar" : "Pasang ke lembar"}</button></div>`).join("") : "") +
      (w.pesan ? `<p class="ket">${esc(w.pesan)}</p>` : "") + (w.catatan || []).map(c => `<p class="ket">${esc(c)}</p>`).join("") +
      (w.kartu.length ? '<p class="ket">Dihitung dari baris yang sama dengan tabel Lihat data.</p>' : "");
    $$("#panelWawasan [data-pasang]").forEach(b => b.onclick = () => {
      const kal = w.kartu[Number(b.dataset.pasang)].kalimat, n = L.pasang.indexOf(kal);
      if (n >= 0) L.pasang.splice(n, 1); else L.pasang.push(kal);
      renderWawasan(); renderPasang();
    });
  }
  function renderPasang() {
    const el = $("#keteranganPasang"); if (!el) return;
    el.hidden = !L.pasang.length;
    el.innerHTML = L.pasang.map(k => `<span>${esc(k)}</span>`).join("");
  }

  const kueri = Studio.tunda(async () => {
    const nd = dimensi().length, nu = ukuran().length, t = tandaEfektif();
    const pesan = $("#pesanKanvas");
    if (!L.ds || nd + nu === 0) { tampilPesan("Seret <b>&nbsp;Dimensi&nbsp;</b> ke rak Kolom dan <b>&nbsp;Ukuran&nbsp;</b> ke rak Baris."); return; }
    if (!sah(t, nd, nu)) { tampilPesan(`${esc(kebutuhan(t))}.<br>Sekarang: ${nd} dimensi, ${nu} ukuran. Pilih jenis lain di "Tampilkan saya".`); return; }
    const mulai = performance.now(), nomor = ++L.nomorKueri;
    try {
      const hasil = await Studio.api("/studio/api/kueri", spec());
      if (nomor !== L.nomorKueri) return;                      // ada permintaan lebih baru
      L.hasil = hasil;
      const dataEkspor = {kolom: hasil.kolom, baris: hasil.baris.map(b => hasil.kolom.map(k => b[k]))};
      if (window.SPS && SPS.ekspor) ["#tabelData"].concat(".lukis").forEach(s => SPS.ekspor.data($(s), dataEkspor));
      pesan.style.display = "none";
      isiSimulasi();
      const sim = simulasiAktif();
      Studio.bisaJelaskan = TANDA_ANALITIK.includes(t) && hasil.dimensi.length === 1 && (hasil.waktu || []).length === 1 && !sim;
      const info = Studio.gambar($("#grafik"), denganSimulasi(L.hasil), t, {horizontal: horizontal(), label: L.label, skala: L.skala,
        ambang: TANDA_AMBANG.includes(t) && Object.keys(L.ambang || {}).length ? L.ambang : null, batasId: t === "peta_batas" ? (+L.batas || 0) : 0, kustomId: t === "kustom" ? (+L.kustom || 0) : 0,
        klik: pilTelusur() ? nama => { const p = pilTelusur(); if (p && telusuri(p, 1, nama)) perbarui(); } : null,
        klikKanan: Studio.bisaJelaskan ? (i, nama, ev) => menuJelaskan(nama, ev) : null}) || {};
      if (sim) info.catatan = `Simulasi: ${sim.ukuran} ${sim.persen > 0 ? "+" : ""}${sim.persen}% ` +
        (L.simSimpan ? "(ikut tersimpan sebagai skenario)" : "(hanya pratinjau, tidak ikut tersimpan)") + (info.catatan ? ". " + info.catatan : "");
      $("#statusLembar").innerHTML = `<span>${fmtPenuh.format(L.hasil.baris.length)} baris</span><span>${esc(Studio.awal.aturan[t].label)}</span>
        <span>${Math.round(performance.now() - mulai)} ms</span>${L.topN ? `<span>${L.topN} teratas</span>` : L.hasil.baris.length >= BATAS_PRATINJAU ? "<span>Dibatasi " + BATAS_PRATINJAU + " baris</span>" : ""}
        ${info.catatan ? `<span class="peringatan">${esc(info.catatan)}</span>` : ""}
        ${L.hasil.catatan_persen ? `<span class="peringatan">${esc(L.hasil.catatan_persen)}</span>` : ""}
        ${hasil.diabaikan?.length ? `<span class="peringatan" title="Jenis ini memakai lebih sedikit kolom. Pilih jenis lain di Tampilkan saya untuk memakai semuanya.">Tidak dipakai ${esc(Studio.awal.aturan[t].label)}: ${esc(hasil.diabaikan.join(", "))}</span>` : ""}`;
      const abaikan = new Set(hasil.diabaikan || []);
      $$(".rak:not([data-rak=filter]) .pil").forEach(el => el.classList.toggle("diabaikan", abaikan.has(el.dataset.kunci)));
      renderAnalitik(); renderWawasan();
      if ($("#tabelData").classList.contains("tampil")) $("#tabelData").innerHTML = Studio.tabelHtml(L.hasil.kolom, L.hasil.baris);
    } catch (e) { if (nomor === L.nomorKueri) tampilPesan(`<span style="color:var(--merah)">${esc(e.message)}</span>`); }
  }, 300);

  function tampilPesan(html) {
    Studio.hapusGrafik($("#grafik"));
    $("#grafik").innerHTML = "";
    $("#pesanKanvas").innerHTML = html; $("#pesanKanvas").style.display = "flex";
    $("#statusLembar").innerHTML = "";
    if ($("#panelWawasan")) $("#panelWawasan").innerHTML = '<p class="ket">Susun lembar kerja untuk melihat temuan dari datanya.</p>';
  }

  /* ---------- Panel Analitik (ramalan, tren, anomali) ---------- */
  const bacaAnalitik = () => {
    const target = $("#anNilaiTarget").value.trim();
    const a = {ramalan: $("#anRamalan").checked ? Math.max(1, Math.min(36, +$("#anPeriode").value || 6)) : 0,
               tren: $("#anTren").checked, anomali: $("#anAnomali").checked,
               rata_bergerak: $("#anGerak").checked ? Math.max(2, Math.min(24, +$("#anJendela").value || 3)) : 0,
               rata_rata: $("#anRata").checked, median: $("#anMedian").checked, ekstrem: $("#anEkstrem").checked,
               target: $("#anTarget").checked && target !== "" ? Number(target) : null};
    L.analitik = Object.values(a).some(v => v && v !== 0) ? a : {};
  };
  // Panel pudar? Satu klik: pilih dimensi waktu (atau dimensi pertama), lepas dimensi lain, ukuran ke Baris, jenis Garis.
  function siapkanAnalitik() {
    const d = dimensi(), utama = d.find(p => p.waktu || p.dttm) || d[0];
    if (!utama) { Studio.notif("Seret kolom tanggal/periode (Tgl) ke rak Kolom dulu.", true); return; }
    const uk = [...L.kolom, ...L.baris].filter(p => p.peran === "ukuran");
    if (!uk.length && !(L.ukuran && L.ukuran.peran === "ukuran")) { Studio.notif("Seret satu ukuran (mis. total) ke rak Baris dulu.", true); return; }
    const dilepas = d.filter(p => p !== utama).map(labelPil);
    L.kolom = [utama];
    L.baris = uk.length ? uk : [L.ukuran];
    if (L.warna && L.warna.peran === "dimensi") L.warna = null;
    if (!TANDA_ANALITIK.includes(tandaEfektif())) { L.tanda = "garis"; $("#pilihTanda").value = "garis"; }
    perbarui();
    Studio.notif(`Siap untuk analitik: ${esc(labelPil(utama))} di Kolom, jenis ${esc(Studio.awal.aturan[tandaEfektif()].label)}.` +
      (dilepas.length ? ` Dilepas: ${esc(dilepas.join(", "))} (pakai rak Filter untuk menyaring per nilai).` : ""));
  }
  function renderAnalitik() {
    const satu = TANDA_ANALITIK.includes(tandaEfektif()) && dimensi().length === 1 && L.warna?.peran !== "dimensi";
    // Analitik juga boleh per nilai Warna: 2 dimensi (sumbu + Warna) dan satu ukuran -> garis bantu per seri.
    const perWarna = TANDA_ANALITIK.includes(tandaEfektif()) && dimensi().length === 2 && L.warna?.peran === "dimensi" && ukuran().length === 1;
    const bisa = satu || perWarna;
    $("#panelAnalitik").classList.toggle("mati", !bisa);
    $$("#panelAnalitik input").forEach(i => { i.disabled = !bisa; });
    const a = L.analitik;
    $("#anRamalan").checked = !!a.ramalan; if (a.ramalan) $("#anPeriode").value = a.ramalan;
    $("#anTren").checked = !!a.tren; $("#anAnomali").checked = !!a.anomali;
    $("#anGerak").checked = !!a.rata_bergerak; if (a.rata_bergerak) $("#anJendela").value = a.rata_bergerak;
    $("#anRata").checked = !!a.rata_rata; $("#anMedian").checked = !!a.median; $("#anEkstrem").checked = !!a.ekstrem;
    $("#anTarget").checked = a.target != null; if (a.target != null) $("#anNilaiTarget").value = a.target;
    $("#anSiapkan").hidden = bisa || !dimensi().length;
    $("#pilihKalkulasi").disabled = !satu;                       // kalkulasi cepat: 1 dimensi, Garis/Area/Batang
    const dimWaktu = satu && !!dimensi()[0]?.waktu;            // YoY butuh dimensi tanggal
    $('#pilihKalkulasi option[value="yoy"]').disabled = !dimWaktu;
    if (L.kalkulasi === "yoy" && satu && !dimWaktu) { L.kalkulasi = ""; $("#pilihKalkulasi").value = ""; }
    renderBertingkat();
    $("#barisSkala").style.display = tandaEfektif() === "tabel" ? "" : "none";
    $("#barisAmbang").style.display = TANDA_AMBANG.includes(tandaEfektif()) ? "" : "none";
    $("#barisBatas").style.display = tandaEfektif() === "peta_batas" ? "" : "none";
    $("#barisKustom").style.display = tandaEfektif() === "kustom" ? "" : "none";
    const r = Object.values(L.hasil?.analitik?.seri || {}).find(x => x.ramalan)?.ramalan;
    $("#anKet").innerHTML = !bisa ? "Untuk Garis, Area, atau Batang dengan satu dimensi berurutan (mis. bulan), boleh ditambah satu dimensi di Warna."
      : perWarna && !L.hasil?.analitik ? "Dihitung per nilai Warna (maks. 8 terbesar). Hanya tampil di Studio; chart tersimpan berisi data aslinya."
      : r ? `Metode: ${esc(r.metode)}. Pita = keyakinan 80% &amp; 95%.` + (L.hasil.analitik.catatan.length ? `<br>${esc(L.hasil.analitik.catatan.join(" "))}` : "")
      : (L.hasil?.analitik?.catatan || []).map(esc).join("<br>") || "Ramalan memakai pola tren &amp; musiman data.";
  }

  function perbarui() {
    renderRak(); renderShowMe(); renderAnalitik();
    $("#urut").textContent = URUT[L.urut];
    kueri();
  }

  /* ---------- Simpan / buka ---------- */
  async function simpan(baru) {
    if (!L.ds) return;
    try {
      const j = await Studio.api("/studio/api/lembar", {spec: spec(), chart_id: baru ? null : L.chartId});
      if (j.disimpan) {
        L.chartId = j.id; sinkronAlamat();
        Studio.notif(`Tersimpan. ${j.catatan ? esc(j.catatan) : ""}`);
        await Studio.muatAwal(); renderDaftar(); tombolLanjutan(); window.dispatchEvent(new Event("lembar-berubah"));
      } else Studio.notif(`${esc(j.catatan)} <a href="${esc(j.url)}" target="_blank">Buka</a>`);
    } catch (e) { Studio.notif(esc(e.message), true); }
  }

  // Alamat memuat chart yang terbuka, agar "chart ini" di Asisten AI mengenai chart yang benar.
  function sinkronAlamat() {
    const u = new URL(location.href);
    if (L.chartId) u.searchParams.set("chart", L.chartId); else u.searchParams.delete("chart");
    if (u.href !== location.href) history.replaceState(history.state, "", u);
  }

  function terapkanSpec(s) {
    const pil = d => {
      if (!d) return null;
      const b = cariBidang(d.field, d.peran) || {};
      return {...salin({...b, ...d}), agg: d.agg || b.agg || "SUM"};
    };
    L.kolom = (s.kolom || []).map(pil); L.baris = (s.baris || []).map(pil);
    L.warna = pil(s.warna); L.ukuran = pil(s.ukuran); L.label = !!s.label; L.urut = s.urut || "";
    L.topN = s.batas && s.batas < BATAS_PRATINJAU ? s.batas : 0; $("#topN").value = L.topN || "";
    L.kalkulasi = s.kalkulasi || ""; L.skala = !!s.skala_warna; L.bertingkat = (s.bertingkat || []).map(b => ({...b}));
    $("#pilihKalkulasi").value = L.kalkulasi; $("#pakaiSkala").checked = L.skala;
    L.simulasi = s.simulasi && s.simulasi.persen ? {...s.simulasi} : null; L.simSimpan = !!L.simulasi;
    L.batas = s.peta_batas || 0; $("#pilihBatas").value = String(L.batas);
    L.kustom = s.kustom || 0; $("#pilihKustom").value = String(L.kustom);
    L.ambang = s.ambang || {}; $("#ambangAtas").value = L.ambang.atas ?? ""; $("#ambangBawah").value = L.ambang.bawah ?? "";
    L.filter = [];
    const kelompok = {};
    (s.filter || []).forEach(f => {
      const b = cariBidang(f.field, "dimensi") || cariBidang(f.field, "ukuran");
      if (f.op === "IN") L.filter.push({pil: salin(b || {field: f.field, peran: "dimensi"}), nilai: f.nilai});
      else { const k = (kelompok[f.field] ??= {pil: salin(b || {field: f.field, peran: "ukuran"}), min: null, max: null});
             if (f.op === ">=") k.min = f.nilai; else k.max = f.nilai; }
    });
    L.filter.push(...Object.values(kelompok));
    L.tanda = s.tanda || "otomatis"; L.chartId = s.chart_id || null; L.analitik = s.analitik || {}; tombolLanjutan(); sinkronAlamat();
    $("#judulLembar").value = s.judul || ""; $("#pakaiLabel").checked = L.label; $("#pilihTanda").value = L.tanda;
    perbarui();
  }

  // Semua chart yang boleh dibuka. Chart Studio -> lembar kerja; chart dari editor lanjutan -> Mode lanjutan (Explore).
  const alamatLanjutan = id => `/explore/?slice_id=${id}&lanjutan=1`;
  function tombolLanjutan() {
    const b = $("#modeLanjutan"), h = $("#hapusChart");
    b.hidden = h.hidden = !L.chartId;
    b.onclick = () => { if (L.chartId) location.href = alamatLanjutan(L.chartId); };
    h.onclick = async () => {
      const id = L.chartId, judul = $("#judulLembar").value || "chart ini";
      if (!id || !confirm(`Hapus "${judul}"? Chart juga hilang dari dashboard yang memakainya. Tidak bisa dibatalkan.`)) return;
      try {
        await Studio.api(`/studio/api/lembar/${id}/hapus`, {});
        L.chartId = null; tombolLanjutan(); sinkronAlamat();
        await Studio.muatAwal(); renderDaftar(); window.dispatchEvent(new Event("lembar-berubah"));
        Studio.notif(`Chart <b>${esc(judul)}</b> dihapus. Lembar kerja tetap terbuka; Simpan untuk membuatnya lagi.`);
      } catch (e) { Studio.notif(esc(e.message), true); }
    };
  }
  async function bukaChart(id) {
    const l = Studio.awal.lembar.find(x => x.id === Number(id));
    if (l && !l.studio) { location.href = alamatLanjutan(id); return; }
    try {
      const s = await Studio.api(`/studio/api/lembar/${id}`);
      await gantiDataset(s.dataset_id, s);
      if (s.catatan) Studio.notif(esc(s.catatan), !!s.basi);   // dikonversi / diubah di Mode lanjutan
    }
    catch (e) {
      if (/tidak dibuat di Studio/.test(e.message)) location.href = alamatLanjutan(id);
      else Studio.notif(esc(e.message), true);
    }
  }
  function renderDaftar() {
    const cari = ($("#cariLembar").value || "").trim().toLowerCase();
    const daftar = Studio.awal.lembar.filter(l => !cari || l.judul.toLowerCase().includes(cari)).slice(0, 120);
    $("#daftarLembar").innerHTML = daftar.map(l => `<div data-id="${l.id}" title="${l.studio ? "Buka di lembar kerja" : "Dibuat di editor lanjutan: dibuka di Mode lanjutan"}">
        <b>${esc(l.judul)}${l.studio ? "" : '<span class="lanjutan">lanjutan</span>'}</b>
        <span class="ket">${esc(Studio.awal.aturan[l.tanda]?.label || l.jenis || "")} · ${esc(l.diubah)}</span></div>`).join("")
      || `<div class="ket">${cari ? "Tidak ada chart yang cocok." : "Belum ada. Simpan lembar kerja pertama Anda."}</div>`;
    $$("#daftarLembar [data-id]").forEach(el => el.onclick = () => bukaChart(el.dataset.id));
  }

  /* ---------- Saran dari data (auto chart ML ringan) ---------- */
  async function muatSaran() {
    const ds = L.ds;
    $("#saranData").innerHTML = '<div class="ket">Mempelajari data…</div>';
    try {
      const h = await Studio.api(`/studio/api/saran/${ds}`);
      if (ds !== L.ds) return;                                 // dataset sudah diganti: abaikan jawaban lama
      const label = h.label_jenis || {};
      $("#saranData").innerHTML = h.saran.map((s, i) => `<div data-i="${i}"><b>${esc(s.judul)}</b>
        <span class="ket"><span class="lencanaJenis">${esc(label[s.jenis] || s.jenis)}</span> ${esc(s.alasan)}</span></div>`).join("")
        || '<div class="ket">Tidak ada saran.</div>';
      $$("#saranData [data-i]").forEach(el => el.onclick = () => terapkanSaran(h.saran[el.dataset.i]));
    } catch (e) { if (ds === L.ds) $("#saranData").innerHTML = `<div class="ket">${esc(e.message)}</div>`; }
  }
  function terapkanSaran(s) {
    if (s.spec && s.jenis in Studio.awal.aturan) {
      return terapkanSpec({kolom: s.spec.kolom || [], baris: s.spec.baris || [], warna: s.spec.warna || null,
                           ukuran: s.spec.ukuran || null, tanda: s.jenis, judul: s.judul});
    }
    const uk = s.metrik.map(m => {
      const c = /^(\w+)\((.+)\)$/.exec(m);
      return c ? {field: c[2], peran: "ukuran", agg: c[1].toUpperCase()} : {field: m, peran: "ukuran", metrik: true};
    });
    const [d1, d2] = s.kelompok.map(k => ({field: k, peran: "dimensi"}));
    terapkanSpec({kolom: d1 ? [d1] : [], baris: uk, warna: d2 || null, tanda: s.jenis in Studio.awal.aturan ? s.jenis : "otomatis", judul: s.judul});
  }

  /* ---------- Tombol ---------- */
  function bersihkan(render = true) {
    Object.assign(L, {kolom: [], baris: [], warna: null, ukuran: null, filter: [], tanda: "otomatis", label: false, urut: "",
                      chartId: null, analitik: {}, topN: 0, kalkulasi: "", bertingkat: [], skala: false, batas: 0, ambang: {}, simulasi: null, simSimpan: false, pasang: []});
    sinkronAlamat();
    $("#topN").value = ""; $("#pilihKalkulasi").value = ""; $("#pakaiSkala").checked = false;
    renderPasang(); $("#judulLembar").value = ""; $("#pakaiLabel").checked = false; $("#pilihTanda").value = "otomatis";
    if (render) perbarui(); else { renderRak(); renderShowMe(); renderAnalitik(); tampilPesan("Seret <b>&nbsp;Dimensi&nbsp;</b> ke rak Kolom dan <b>&nbsp;Ukuran&nbsp;</b> ke rak Baris."); }
  }

  Studio.saatMulai.push(() => {
    const ds = Studio.awal.dataset;
    $("#pilihDataset").innerHTML = ds.map(d => `<option value="${d.id}">${esc(d.nama)}</option>`).join("");
    $("#pilihTanda").innerHTML = '<option value="otomatis">Otomatis</option>' +
      Object.entries(Studio.awal.aturan).map(([k, a]) => `<option value="${k}">${esc(a.label)}</option>`).join("");
    $("#pilihDataset").onchange = () => gantiDataset($("#pilihDataset").value);
    $("#cariBidang").oninput = renderBidang;
    $("#tambahHierarki").onclick = () => { if (L.ds) dialogHierarki(); else Studio.notif("Pilih sumber data dulu.", true); };
    $("#pilihTanda").onchange = () => { L.tanda = $("#pilihTanda").value; perbarui(); };
    pasangJenis(); renderJenis();
    $("#pakaiLabel").onchange = () => { L.label = $("#pakaiLabel").checked; perbarui(); };
    $("#btTambah").onclick = tambahBertingkat;
    $("#pilihKalkulasi").onchange = () => { L.kalkulasi = $("#pilihKalkulasi").value; perbarui(); };
    $("#pakaiSkala").onchange = () => { L.skala = $("#pakaiSkala").checked; perbarui(); };
    // Ambang (format bersyarat): kosong = tidak dipakai; hijau harus > merah (dicek juga di server).
    const ubahAmbang = () => {
      const a = {}, atas = $("#ambangAtas").value, bawah = $("#ambangBawah").value;
      if (atas !== "") a.atas = +atas;
      if (bawah !== "") a.bawah = +bawah;
      if (a.atas != null && a.bawah != null && a.atas <= a.bawah) { Studio.notif("Ambang hijau harus lebih besar daripada ambang merah.", true); return; }
      L.ambang = a; perbarui();
    };
    $("#ambangAtas").onchange = ubahAmbang; $("#ambangBawah").onchange = ubahAmbang;
    $("#pilihBatas").onchange = () => { L.batas = +$("#pilihBatas").value || 0; perbarui(); };
    Studio.api("/studio/api/batas").then(d => { const s = $("#pilihBatas"); d.forEach(b => s.append(new Option(`${b.nama} (${b.jumlah} wilayah)`, String(b.id)))); s.value = String(L.batas || 0); }).catch(() => {});
    $("#pilihKustom").onchange = () => { L.kustom = +$("#pilihKustom").value || 0; perbarui(); };
    Studio.api("/studio/api/visual").then(d => { const s = $("#pilihKustom"); d.forEach(b => s.append(new Option(b.nama, String(b.id)))); s.value = String(L.kustom || 0); }).catch(() => {});
    $("#simUkuran").onchange = () => { L.simulasi = {ukuran: $("#simUkuran").value, persen: Number($("#simPersen").value)}; perbarui(); };
    $("#simPersen").oninput = () => { $("#simNilai").textContent = `${$("#simPersen").value > 0 ? "+" : ""}${$("#simPersen").value}%`; };
    $("#simSimpan").onchange = () => { L.simSimpan = $("#simSimpan").checked; perbarui(); };
    $("#simPersen").onchange = () => { L.simulasi = {ukuran: $("#simUkuran").value, persen: Number($("#simPersen").value)}; perbarui(); };
    ["anRamalan", "anTren", "anAnomali", "anPeriode", "anGerak", "anJendela", "anRata", "anMedian", "anEkstrem", "anTarget", "anNilaiTarget"]
      .forEach(id => { $("#" + id).onchange = () => { bacaAnalitik(); perbarui(); }; });
    $("#anSiapkan").onclick = siapkanAnalitik;
    $("#tambahUkuran").onclick = () => (L.ds ? dialogDefinisi("ukuran") : Studio.notif("Pilih sumber data dulu.", true));
    $("#tambahDimensi").onclick = () => (L.ds ? dialogDefinisi("dimensi") : Studio.notif("Pilih sumber data dulu.", true));
    const bolehDef = Studio.awal.izin.dataset;
    ["tambahUkuran", "tambahDimensi"].forEach(id => { $("#" + id).disabled = !bolehDef; if (!bolehDef) $("#" + id).title = "Butuh izin mengubah dataset (role Alpha/Admin)"; });
    $("#tukar").onclick = () => { [L.kolom, L.baris] = [L.baris, L.kolom]; perbarui(); };
    $("#urut").onclick = () => { L.urut = {"": "turun", turun: "naik", naik: ""}[L.urut]; perbarui(); };
    // N teratas (Top N): batas baris hasil; ikut tersimpan ke chart (row_limit).
    $("#topN").onchange = () => { const n = Math.floor(+$("#topN").value); L.topN = n >= 1 ? Math.min(n, BATAS_PRATINJAU - 1) : 0; $("#topN").value = L.topN || ""; perbarui(); };
    $("#lihatData").onclick = () => {
      const t = $("#tabelData"); t.classList.toggle("tampil");
      $("#lihatData").textContent = t.classList.contains("tampil") ? "Sembunyikan data" : "Lihat data";
      if (L.hasil) t.innerHTML = Studio.tabelHtml(L.hasil.kolom, L.hasil.baris);
      window.dispatchEvent(new Event("resize"));
    };
    $("#bersihkan").onclick = () => bersihkan();
    $("#simpanLembar").onclick = () => simpan(false);
    $("#simpanBaru").onclick = () => simpan(true);
    pasangSeret(); renderDaftar(); tombolLanjutan();
    $("#cariLembar").oninput = renderDaftar;
    // ?chart=ID membuka chart itu (tombol Edit di mana pun diarahkan ke sini); ?dataset=ID memilih dataset itu
    // (mis. dari Kueri Visual); selain itu dataset pertama.
    const q = new URLSearchParams(location.search);
    if (Number(q.get("chart"))) { bukaChart(Number(q.get("chart"))); return; }
    const minta = Number(q.get("dataset"));
    const awalDs = ds.find(d => d.id === minta) || ds[0];
    if (awalDs) gantiDataset(awalDs.id); else tampilPesan("Belum ada dataset yang boleh Anda akses.");
  });
  window.SPS_LEMBAR = () => (L.ds && L.kolom.length + L.baris.length      // dibaca panel Asisten AI
    && document.querySelector("#grafik")?.offsetParent ? spec() : null);
  Studio.lembar = {gantiDataset, ambilSpec: () => ({...spec(), chart_id: L.chartId}), pasangSpec: terapkanSpec};
})();
