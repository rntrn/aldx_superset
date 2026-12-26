// Kanvas alur ML: kotak disambung seperti Orange. API: /ml/api/alur.
(function () {
  "use strict";
  const $ = s => document.querySelector(s);
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const LEBAR = 184, TINGGI = 66, SIMPAN = "aldx-ml-alur";
  const JENIS = {data: "Data", kolom: "Pilih kolom", bersihkan: "Bersihkan data", bagi: "Bagi latih/uji", model: "Model",
                 evaluasi: "Evaluasi", prediksi: "Prediksi", klaster: "Kelompokkan", anomali: "Cari anomali"};
  const URUT_MODEL = ["linear", "pohon", "hutan", "ekstra", "boosting", "adaboost", "knn", "svm", "bayes", "saraf", "sgd", "lda", "lasso", "elastis", "huber"];
  const IKON = {data: "M4 6c0-4 16-4 16 0v12c0 4-16 4-16 0zM4 6c0 4 16 4 16 0M4 12c0 4 16 4 16 0", kolom: "M4 4h4v16H4zM10 4h4v16h-4zM16 4h4v16h-4z",
    bersihkan: "M4 4h16l-6 8v7l-4-2v-5z", bagi: "M4 12h6l6-6h4M10 12l6 6h4", model: "M7 7h10v10H7zM12 2v5M12 17v5M2 12h5M17 12h5",
    evaluasi: "M4 20V10M10 20V4M16 20v-7M2 20h20", prediksi: "M13 2 4 14h7l-1 8 9-12h-7z", klaster: "M7 7m-3 0a3 3 0 106 0 3 3 0 10-6 0M17 9m-3 0a3 3 0 106 0 3 3 0 10-6 0M10 17m-3 0a3 3 0 106 0 3 3 0 10-6 0",
    anomali: "M12 3 2 20h20zM12 10v4M12 17v.5"};
  const ikon = j => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${IKON[j]}"/></svg>`;
  let skala = 1;
  const INDUK = {kolom: ["data", "bersihkan"], bersihkan: ["data", "kolom"], bagi: ["kolom", "bersihkan"],
                 model: ["kolom", "bersihkan", "bagi"], evaluasi: ["model"], prediksi: ["evaluasi", "model"],
                 klaster: ["data", "kolom", "bersihkan"], anomali: ["data", "kolom", "bersihkan"], data: []};
  let awal = null, graf = {node: [], sisi: []}, pilih = null, sambung = null, hasil = null, csv = "", nomor = 1;

  const ambil = id => graf.node.find(n => n.id === id);
  const dataset = () => { const d = graf.node.find(n => n.jenis === "data");
    return d && awal.dataset.find(x => String(x.id) === String(d.atur.dataset_id)); };
  const kolom = () => (dataset() || {kolom: []}).kolom;
  const simpanLokal = () => { try { localStorage.setItem(SIMPAN, JSON.stringify(graf)); } catch (e) { /* mode privat */ } };
  const pesan = t => { $("#pesanAlur").textContent = t || ""; };

  function judul(n) {
    if (n.jenis === "model") return (awal.model_alur[n.atur.algoritme] || {}).nama || "Model";
    if (n.jenis === "klaster" && n.atur.cara) return awal.klaster[n.atur.cara] || JENIS.klaster;
    if (n.jenis === "anomali" && n.atur.cara) return awal.anomali[n.atur.cara] || JENIS.anomali;
    return JENIS[n.jenis];
  }
  function ringkas(n) {
    const a = n.atur;
    if (n.jenis === "data") return (dataset() || {}).nama || "pilih dataset";
    if (n.jenis === "kolom") return a.target ? `target: ${a.target}` : `${(a.fitur || []).length} fitur`;
    if (n.jenis === "bersihkan") return `kosong: ${a.isi === "mean" ? "rata-rata" : a.isi === "most_frequent" ? "terbanyak" : "median"}`;
    if (n.jenis === "bagi") return `uji ${a.uji || 25}%${a.lipat >= 2 ? `, CV ${a.lipat}` : ""}`;
    if (n.jenis === "klaster") return a.cara === "dbscan" ? "kelompok otomatis" : `${a.k || 4} kelompok`;
    if (n.jenis === "anomali") return `±${a.persen || 2}% teraneh`;
    if (n.jenis === "model" && hasil && hasil.terawasi) {
      const m = hasil.terawasi.model.find(x => x.id === n.id);
      if (m) return `${hasil.terawasi.utama} ${m.metrik[hasil.terawasi.utama]}${hasil.terawasi.terbaik === n.id ? " ★" : ""}`;
    }
    return "";
  }

  function tambah(jenis, atur, x, y, otomatis = true) {
    if (graf.node.length >= 30) return pesan("Maksimal 30 kotak.");
    if (jenis === "data" && graf.node.some(n => n.jenis === "data")) return pesan("Satu alur cukup satu kotak Data.");
    while (ambil("n" + nomor)) nomor++;
    const asal = otomatis && (INDUK[jenis].includes((ambil(pilih) || {}).jenis) ? ambil(pilih)
      : [...graf.node].reverse().find(n => INDUK[jenis].includes(n.jenis)));
    const n = {id: "n" + nomor, jenis, atur: atur || {}, x: x ?? (asal ? asal.x + LEBAR + 40 : 20), y: y ?? (asal ? asal.y : 20)};
    while (graf.node.some(o => Math.abs(o.x - n.x) < 40 && Math.abs(o.y - n.y) < 40)) n.y += TINGGI + 16;
    if (jenis === "model" && !n.atur.algoritme) n.atur.algoritme = "hutan";
    if (jenis === "data" && !n.atur.dataset_id && awal.dataset[0]) Object.assign(n.atur, {dataset_id: awal.dataset[0].id, baris: 10000});
    graf.node.push(n);
    if (asal) graf.sisi.push([asal.id, n.id]);
    pilih = n.id; hasil = null; gambar();
    return n;
  }

  function hapus(id) {
    graf.node = graf.node.filter(n => n.id !== id);
    graf.sisi = graf.sisi.filter(s => s[0] !== id && s[1] !== id);
    if (pilih === id) pilih = null;
    hasil = null; gambar(); gambarHasil();
  }

  function sambungkan(a, b) {
    const x = ambil(a), y = ambil(b);
    if (!x || !y || a === b) return;
    if (!INDUK[y.jenis].includes(x.jenis)) return pesan(`"${judul(x)}" tidak bisa disambung ke "${judul(y)}".`);
    if (!graf.sisi.some(s => s[0] === a && s[1] === b)) graf.sisi.push([a, b]);
    pesan(""); hasil = null; gambar();
  }

  function gambar() {
    const bingkai = $(".bingkai-papan");
    const lebar = Math.max(bingkai.clientWidth / skala - 2, ...graf.node.map(n => n.x + LEBAR + 40));
    const tinggi = Math.max(bingkai.clientHeight / skala - 2, ...graf.node.map(n => n.y + TINGGI + 40));
    const papan = $("#papan");
    papan.style.width = lebar + "px"; papan.style.height = tinggi + "px"; papan.style.zoom = skala;
    const garis = graf.sisi.map(([a, b], i) => {
      const x = ambil(a), y = ambil(b); if (!x || !y) return "";
      const x1 = x.x + LEBAR, y1 = x.y + TINGGI / 2, x2 = y.x, y2 = y.y + TINGGI / 2, t = Math.max(36, Math.abs(x2 - x1) / 2);
      const d = `M${x1} ${y1} C${x1 + t} ${y1} ${x2 - t} ${y2} ${x2} ${y2}`;
      return `<path class="alir" d="${d}"/><path data-sisi="${i}" d="${d}"><title>Klik untuk memutus</title></path>`;
    }).join("");
    papan.innerHTML = `<svg width="${lebar}" height="${tinggi}">${garis}</svg>` + (graf.node.length ? graf.node.map(n =>
      `<div class="simpul j-${n.jenis}${n.id === pilih ? " pilih" : ""}${sambung === n.id ? " menyambung" : ""}" data-id="${esc(n.id)}">
        ${n.jenis === "data" ? "" : `<span class="porta masuk" title="Masukan"></span>`}
        <span class="ikon">${ikon(n.jenis)}</span><span class="isi"><b title="${esc(judul(n))}">${esc(judul(n))}</b><small>${esc(ringkas(n))}</small></span>
        <button type="button" class="buang" title="Hapus kotak" aria-label="Hapus kotak ${esc(judul(n))}">×</button>
        ${n.jenis === "prediksi" ? "" : `<span class="porta keluar" title="Tarik ke kotak berikutnya"></span>`}
      </div>`).join("") : `<div class="kosong"><b>Mulai dari sini</b><br>Buka <b>Galeri contoh</b> untuk alur siap jalan, atau tambahkan kotak dari daftar di samping.</div>`);
    papan.querySelectorAll(".simpul").forEach(e => { const n = ambil(e.dataset.id); e.style.left = n.x + "px"; e.style.top = n.y + "px"; });
    gambarAtur(); simpanLokal();
  }

  function paskan() {                                  // seluruh alur terlihat tanpa menggulir ke samping
    const perlu = Math.max(1, ...graf.node.map(n => n.x + LEBAR + 30)), tinggi = Math.max(1, ...graf.node.map(n => n.y + TINGGI + 30));
    const b = $(".bingkai-papan");
    skala = Math.max(0.42, Math.min(1, (b.clientWidth - 8) / perlu, (b.clientHeight - 8) / tinggi));
    gambar(); b.scrollTo(0, 0);
  }

  const opsi = (daftar, kini) => daftar.map(([v, l]) => `<option value="${esc(v)}"${String(v) === String(kini) ? " selected" : ""}>${esc(l)}</option>`).join("");
  const isian = (nama, label, v, min, maks) => `<label>${label}<input type="number" data-atur="${nama}" value="${esc(v)}" min="${min}" max="${maks}"></label>`;

  function gambarAtur() {
    const n = ambil(pilih), el = $("#aturNode");
    if (!n) { el.innerHTML = `<small>Klik sebuah kotak untuk mengaturnya. Tarik titik di sisi kanan ke kotak lain untuk menyambung.</small>`; return; }
    const a = n.atur;
    let isi = "";
    if (n.jenis === "data") {
      const d = dataset();
      isi = `<label>Dataset<select data-atur="dataset_id">${d ? "" : `<option value="">pilih…</option>`}${opsi(awal.dataset.map(x => [x.id, x.nama]), a.dataset_id)}</select></label>
        ${isian("baris", "Jumlah baris dibaca", a.baris || 10000, 100, awal.maks_baris)}
        <small>Belum ada datanya? <a href="/koneksi/" target="_top">Hubungkan data</a> dulu. Hak akses dan filter baris Anda tetap berlaku.</small>`;
    } else if (n.jenis === "kolom") {
      isi = `<label>Yang ditebak (target)<select data-atur="target"><option value="">tanpa target (kelompok / anomali)</option>${opsi(kolom().map(k => [k, k]), a.target)}</select></label>
        <label>Jenis tebakan<select data-atur="tugas">${opsi([["", "otomatis"], ["klasifikasi", "kategori"], ["regresi", "angka"]], a.tugas || "")}</select></label>
        <small>Fitur (bahan tebakan)</small><div class="pilihan tegak" data-tanpa-terjemah>${kolom().map(k =>
          `<label><input type="checkbox" data-fitur="${esc(k)}"${(a.fitur || []).includes(k) ? " checked" : ""}${k === a.target ? " disabled" : ""}> ${esc(k)}</label>`).join("")}</div>`;
    } else if (n.jenis === "bersihkan") {
      isi = `<label>Nilai kosong diisi dengan<select data-atur="isi">${opsi([["median", "median"], ["mean", "rata-rata"], ["most_frequent", "nilai terbanyak"]], a.isi || "median")}</select></label>
        <label class="centang"><input type="checkbox" data-atur="skala"${a.skala === false ? "" : " checked"}> Samakan skala angka</label>
        <small>Kolom teks otomatis diubah menjadi angka 0/1.</small>`;
    } else if (n.jenis === "bagi") {
      isi = isian("uji", "Porsi data uji (%)", a.uji || 25, 10, 50) +
        `<label>Validasi silang<select data-atur="lipat">${opsi([[0, "tidak"], [3, "3 lipat"], [5, "5 lipat"]], a.lipat || 0)}</select></label>`;
    } else if (n.jenis === "model") {
      isi = `<label>Algoritma<select data-atur="algoritme">${opsi(URUT_MODEL.filter(k => awal.model_alur[k]).map(k => [k, awal.model_alur[k].nama]), a.algoritme)}</select></label>` +
        (["pohon", "hutan", "ekstra", "boosting"].includes(a.algoritme) ? isian("kedalaman", "Kedalaman pohon", a.kedalaman || (a.algoritme === "hutan" ? 12 : 6), 1, 30) : "") +
        (["hutan", "ekstra"].includes(a.algoritme) ? isian("pohon", "Jumlah pohon", a.pohon || 100, 10, 300) : "") +
        (a.algoritme === "knn" ? isian("tetangga", "Jumlah tetangga", a.tetangga || 7, 1, 50) : "") +
        (a.algoritme === "saraf" ? isian("neuron", "Jumlah neuron", a.neuron || 64, 4, 256) : "") +
        `<small>Tambahkan beberapa kotak Model untuk membandingkannya.</small>`;
    } else if (n.jenis === "klaster" || n.jenis === "anomali") {
      const cara = n.jenis === "klaster" ? awal.klaster : awal.anomali;
      isi = `<label>Cara<select data-atur="cara">${opsi(Object.entries(cara), a.cara || Object.keys(cara)[0])}</select></label>` +
        (n.jenis === "klaster" ? (a.cara === "dbscan" ? "" : isian("k", "Jumlah kelompok", a.k || 4, 2, 12)) : isian("persen", "Perkiraan yang aneh (%)", a.persen || 2, 1, 20)) +
        `<small>Fitur</small><div class="pilihan tegak" data-tanpa-terjemah>${kolom().map(k => `<label><input type="checkbox" data-fitur="${esc(k)}"${(a.fitur || []).includes(k) ? " checked" : ""}> ${esc(k)}</label>`).join("")}</div>
         <small>Bila tersambung ke "Pilih kolom", fitur dari sana yang dipakai.</small>`;
    } else if (n.jenis === "evaluasi") {
      isi = `<small>Membandingkan semua model: angka mutu, matriks salah-benar, kurva ROC, dan kolom paling berpengaruh.</small>`;
    } else {
      isi = `<small>Menambahkan kolom tebakan dari model terbaik. Tombol <b>Simpan jadi dataset</b> menilai semua baris (sampai 5 juta) dan bisa dilatih ulang terjadwal.</small>`;
    }
    el.innerHTML = `<b>${esc(judul(n))}</b>${isi}<button type="button" id="hapusNode">Hapus kotak ini</button>`;
  }

  const fiturAwal = () => kolom().filter(k => !/^id(_|$)|_id$/i.test(k)).slice(0, 60);

  function contoh(c) {
    let d = graf.node.find(n => n.jenis === "data"), atur = d ? {...d.atur} : null;
    if (c.data) {
      const ds = awal.dataset.find(x => x.nama === c.data);
      if (!ds) return pesan(`Dataset "${c.data}" belum ada di server ini. Admin memuatnya dengan: aldx data-latihan`);
      atur = {dataset_id: ds.id, baris: 10000};
    }
    graf = {node: [], sisi: []}; hasil = null; csv = ""; pilih = null; nomor = 1;
    const x = i => 20 + i * 222, data = tambah("data", atur, x(0), 170, false);
    const ada = new Set(kolom());
    const fitur = (c.fitur || fiturAwal()).filter(f => ada.has(f));
    const k = tambah("kolom", {fitur, ...(c.target && ada.has(c.target) ? {target: c.target} : {}), ...(c.tugas ? {tugas: c.tugas} : {})}, x(1), 170, false);
    const b = tambah("bersihkan", c.isi ? {isi: c.isi} : {}, x(2), 170, false);
    graf.sisi.push([data.id, k.id], [k.id, b.id]);
    if (c.jenis !== "tebak") {
      graf.sisi.push([b.id, tambah(c.jenis, {cara: c.cara, ...(c.k ? {k: c.k} : {}), ...(c.persen ? {persen: c.persen} : {})}, x(3), 170, false).id]);
    } else {
      const g = tambah("bagi", {uji: c.uji || 25, lipat: c.lipat || 0}, x(3), 170, false);
      graf.sisi.push([b.id, g.id]);
      const e = tambah("evaluasi", {}, x(5), 170, false);
      c.model.forEach((al, i) => {
        const m = tambah("model", {algoritme: al, ...c.atur}, x(4), 170 + (i - (c.model.length - 1) / 2) * 76, false);
        graf.sisi.push([g.id, m.id], [m.id, e.id]);
      });
      graf.sisi.push([e.id, tambah("prediksi", {}, x(6), 170, false).id]);
      const atas = Math.min(...graf.node.map(n => n.y));
      if (atas < 16) graf.node.forEach(n => { n.y += 16 - atas; });
    }
    pilih = k.id; paskan(); gambarHasil();
    const perluTarget = c.jenis === "tebak" && !k.atur.target;
    pesan(perluTarget ? "Pilih kolom target di panel kanan, lalu Jalankan alur." : "Siap. Tekan Jalankan alur.");
  }

  function galeri(buka) {
    const el = $("#galeri");
    el.hidden = buka === undefined ? !el.hidden : !buka;
    if (el.hidden) return;
    const grup = [...new Set(window.ML_CONTOH.map(c => c.grup))];
    el.innerHTML = grup.map(g => `<h4>${esc(g)}</h4><div class="kartu-contoh">${window.ML_CONTOH.map((c, i) => c.grup !== g ? "" :
      `<button type="button" data-contoh="${i}" class="j-${c.jenis === "tebak" ? "model" : c.jenis}"><span class="ikon">${ikon(c.jenis === "tebak" ? "model" : c.jenis)}</span>
        <span><b>${esc(c.nama)}</b><small data-tanpa-terjemah>${esc(c.data || "")}</small></span></button>`).join("")}</div>`).join("");
  }

  // ---------------- Hasil ----------------
  const tabel = t => `<div class="gulir" data-tanpa-terjemah><table><tr>${t.kolom.map(k => `<th>${esc(k)}</th>`).join("")}</tr>` +
    t.baris.map(b => `<tr>${b.map(v => `<td>${esc(v)}</td>`).join("")}</tr>`).join("") + `</table></div>`;
  const WARNA = ["#2563EB", "#E11D74", "#059669", "#D97706", "#7C3AED", "#0891B2", "#DC2626", "#4B5563", "#65A30D", "#9333EA", "#0D9488", "#B45309"];

  function sebar(titik, anomali) {
    if (!titik || !titik.length) return "";
    const xs = titik.map(t => t[0]), ys = titik.map(t => t[1]);
    const x0 = Math.min(...xs), dx = (Math.max(...xs) - x0) || 1, y0 = Math.min(...ys), dy = (Math.max(...ys) - y0) || 1;
    return `<figure><figcaption>Sebaran data (2 sumbu ringkasan, PCA)</figcaption><svg viewBox="0 0 420 260" class="grafik">${titik.map(t =>
      `<circle cx="${(8 + 404 * (t[0] - x0) / dx).toFixed(1)}" cy="${(252 - 244 * (t[1] - y0) / dy).toFixed(1)}" r="${anomali && t[2] ? 4 : 2.5}"
        fill="${anomali ? (t[2] ? "#DC2626" : "#94A3B8") : WARNA[t[2] % WARNA.length]}" fill-opacity=".75"/>`).join("")}</svg></figure>`;
  }

  function roc(model) {
    const ada = model.filter(m => m.roc);
    if (!ada.length) return "";
    return `<figure><figcaption>Kurva ROC (kelas "${esc(ada[0].positif)}")</figcaption><svg viewBox="0 0 260 260" class="grafik roc">
      <path d="M10 250 L250 10" stroke="#CBD5E1" stroke-dasharray="4 4" fill="none"/>${ada.map((m, i) =>
      `<polyline fill="none" stroke="${WARNA[i % WARNA.length]}" stroke-width="2" points="${m.roc.map(p => `${10 + 240 * p[0]},${250 - 240 * p[1]}`).join(" ")}"/>`).join("")}</svg>
      <div class="legenda">${ada.map((m, i) => `<span><i data-warna="${WARNA[i % WARNA.length]}"></i>${esc(m.nama)}</span>`).join("")}</div></figure>`;
  }

  function gambarHasil() {
    const el = $("#hasilAlur");
    if (!hasil) { el.innerHTML = ""; return; }
    let h = "";
    const t = hasil.terawasi;
    if (t) {
      const kunci = [...new Set(t.model.flatMap(m => Object.keys(m.metrik)))];
      h += `<div class="kotak lebar"><b>Perbandingan model</b> <small>${t.tugas === "klasifikasi" ? "tebak kategori" : "tebak angka"} "${esc(t.target)}" · latih ${t.baris_latih}, uji ${t.baris_uji} baris. ${esc(t.banding)}</small>
        ${t.peringatan.map(p => `<div class="galat">${esc(p)}</div>`).join("")}
        <div class="gulir"><table><tr><th>Model</th>${kunci.map(k => `<th>${esc(k)}</th>`).join("")}</tr>${t.model.map(m =>
        `<tr${m.id === t.terbaik ? ` class="terbaik"` : ""}><td>${esc(m.nama)}${m.id === t.terbaik ? " ★" : ""}${m.catatan ? `<br><small>${esc(m.catatan)}</small>` : ""}</td>${kunci.map(k => `<td>${esc(m.metrik[k] ?? "-")}</td>`).join("")}</tr>`).join("")}</table></div></div>`;
      h += `<div class="kotak lebar"><b>Kolom paling berpengaruh</b> <small>menurut model terbaik</small>${t.pengaruh.slice(0, 10).map(p =>
        `<div><small>${esc(p.kolom)} · ${p.persen}%</small><div class="pita" data-lebar="${p.persen}"></div></div>`).join("")}</div>`;
      if (t.tugas === "klasifikasi") {
        h += `<div class="kotak lebar"><b>Matriks salah-benar</b> <small>baris = kenyataan, kolom = tebakan</small><div class="deret">${t.model.map(m => {
          const maks = Math.max(1, ...m.matriks.flat());
          return `<figure><figcaption>${esc(m.nama)}</figcaption><table class="matriks"><tr><th></th>${t.kelas.map(k => `<th>${esc(k)}</th>`).join("")}</tr>${m.matriks.map((b, i) =>
            `<tr><th>${esc(t.kelas[i])}</th>${b.map(v => `<td data-kuat="${(v / maks).toFixed(2)}">${v}</td>`).join("")}</tr>`).join("")}</table></figure>`;
        }).join("")}</div>${roc(t.model)}</div>`;
      }
    }
    for (const r of hasil.tanpa_target) {
      h += r.jenis === "klaster"
        ? `<div class="kotak lebar"><b>Kelompok data</b> <small>${r.baris} baris${r.siluet !== undefined ? ` · skor siluet ${r.siluet} (mendekati 1 = terpisah jelas)` : ""}</small>${tabel(r.ringkasan)}${sebar(r.sebar)}</div>`
        : `<div class="kotak lebar"><b>Data yang tidak lazim</b> <small>${r.anomali} dari ${r.baris} baris ditandai. 50 teratas:</small>${tabel(r.ringkasan)}${sebar(r.sebar, true)}</div>`;
    }
    if (hasil.prediksi) h += `<div class="kotak lebar"><b>Prediksi</b> <small>${esc(hasil.prediksi.catatan)}</small>${tabel(hasil.prediksi.contoh)}</div>`;
    if (csv) h += `<div class="baris"><button type="button" id="unduhAlur">Unduh hasil (CSV)</button></div>`;
    h += `<details class="kotak lebar"${hasil.hanya_data ? " open" : ""}><summary>Profil data (${hasil.data.baris} baris)</summary>` +
      tabel({kolom: ["kolom", "tipe", "kosong", "unik", "min", "rata-rata", "maks"],
             baris: hasil.data.profil.map(p => [p.kolom, p.tipe, p.kosong, p.unik, p.min ?? "", p.rata ?? "", p.maks ?? ""])}) + tabel(hasil.data.contoh) + `</details>`;
    el.innerHTML = h;
    el.querySelectorAll(".pita").forEach(e => { e.style.width = e.dataset.lebar + "%"; });
    el.querySelectorAll("[data-warna]").forEach(e => { e.style.background = e.dataset.warna; });
    el.querySelectorAll("[data-kuat]").forEach(e => { e.style.background = `rgba(37,99,235,${0.08 + 0.45 * e.dataset.kuat})`; });
  }

  // ---------------- Server ----------------
  async function kirim(alamat, isi) {
    try {
      const r = await fetch(alamat, {method: "POST", credentials: "same-origin",
        headers: {"Content-Type": "application/json", "X-CSRFToken": window.ML.csrf}, body: JSON.stringify(isi)});
      const d = await r.json().catch(() => ({}));
      return r.ok ? d : {error: d.error || d.message || (r.status === 413 ? "Berkas terlalu besar." : "Gagal. Coba lagi.")};
    } catch (e) { return {error: "Sambungan terputus."}; }
  }

  async function jalankan() {
    if (!graf.node.length) return pesan("Alur masih kosong.");
    $("#jalankanAlur").disabled = true; $("#papan").classList.add("jalan"); pesan("Menghitung… data besar bisa perlu satu-dua menit.");
    const d = await kirim("/ml/api/alur", graf);
    $("#jalankanAlur").disabled = false; $("#papan").classList.remove("jalan");
    if (d.error) { hasil = null; csv = ""; gambar(); gambarHasil(); return pesan(d.error); }
    hasil = d; csv = d.csv; pesan(d.hanya_data ? "Data terbaca. Sambungkan Model, Kelompokkan, atau Cari anomali untuk menghitung." : "Selesai.");
    gambar(); gambarHasil();
    $("#hasilAlur").scrollIntoView({behavior: "smooth", block: "nearest"});
  }

  function unduh(nama, blob) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = nama; a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  async function ekspor() {
    if (!graf.node.length) return pesan("Alur masih kosong.");
    const sandi = prompt("Kata sandi berkas (boleh dikosongkan):", "");
    if (sandi === null) return;
    const d = await kirim("/ml/api/alur/ekspor", {graf, judul: (dataset() || {}).nama ? `alur-ml-${dataset().nama}` : "alur-ml",
                                                   dataset_id: (dataset() || {}).id, sandi});
    if (d.error) return pesan(d.error);
    unduh(d.nama, new Blob([Uint8Array.from(atob(d.isi), c => c.charCodeAt(0))]));
    pesan("Berkas " + d.nama + " disimpan. Isinya hanya susunan alur, tanpa data.");
  }

  async function impor(berkas) {
    if (!berkas) return;
    if (berkas.size > 2 * 1024 * 1024) return pesan("Berkas terlalu besar untuk alur ML.");
    const isi = await new Promise(ok => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(",")[1] || ""); r.readAsDataURL(berkas); });
    let d = await kirim("/ml/api/alur/impor", {isi});
    if (d.error && /sandi/i.test(d.error)) {
      const sandi = prompt("Berkas ini memakai kata sandi:", "");
      if (sandi === null) return;
      d = await kirim("/ml/api/alur/impor", {isi, sandi});
    }
    if (d.error) return pesan(d.error);
    graf = d.graf; pilih = null; hasil = null; csv = ""; rapikanMuatan(); gambar(); gambarHasil();
    pesan(d.cocok ? "Alur dibuka." : `Alur dibuka, tetapi dataset "${d.dataset}" tidak ada di sini. Pilih dataset di kotak Data.`);
  }

  // Alur dari berkas/penyimpanan peramban: buang bentuk yang tidak dikenal agar halaman tidak macet.
  function rapikanMuatan() {
    graf = {node: (Array.isArray(graf.node) ? graf.node : []).filter(n => n && JENIS[n.jenis] && typeof n.id === "string"),
            sisi: Array.isArray(graf.sisi) ? graf.sisi : []};
    graf.node.forEach((n, i) => { n.atur = n.atur || {}; n.x = Number.isFinite(n.x) ? Math.max(0, n.x) : 20 + i * 170; n.y = Number.isFinite(n.y) ? Math.max(0, n.y) : 150; });
    graf.sisi = graf.sisi.filter(s => Array.isArray(s) && ambil(s[0]) && ambil(s[1]));
  }

  // ---------------- Hasil tersimpan (dataset) ----------------
  let pantau = null;
  async function muatTersimpan() {
    const d = await fetch("/ml/api/tersimpan", {credentials: "same-origin"}).then(r => r.json()).catch(() => ({}));
    const el = $("#tersimpan"), daftar = d.daftar || [];
    el.innerHTML = `<div class="kotak lebar"><b>Hasil tersimpan &amp; latih ulang otomatis</b> <small>Saklar ON = dilatih ulang sendiri (dini hari). OFF = hanya saat Anda menekan Latih ulang.</small>` +
      (daftar.length ? `<div class="gulir"><table><tr><th>Nama</th><th>Status</th><th>Baris</th><th>Keterangan</th><th>Diperbarui</th><th>Latih ulang otomatis</th><th></th></tr>${daftar.map(t => {
        const on = t.jadwal !== "manual";
        return `<tr data-id="${t.id}"><td data-tanpa-terjemah>${t.dataset_id ? `<a href="/explore/?datasource=${t.dataset_id}__table" target="_top">${esc(t.nama)}</a>` : esc(t.nama)}</td>
        <td>${esc({antre: "menunggu", jalan: "menghitung…", selesai: "selesai", gagal: "gagal"}[t.status] || t.status)}</td>
        <td data-tanpa-terjemah>${t.baris == null ? "" : Number(t.baris).toLocaleString("id-ID")}</td><td data-tanpa-terjemah>${esc(t.status === "gagal" ? t.pesan : t.ringkas || "")}</td>
        <td data-tanpa-terjemah>${esc(t.diperbarui ? new Date(t.diperbarui).toLocaleString("id-ID", {dateStyle: "short", timeStyle: "short"}) : "")}</td>
        <td><label class="saklar"><input type="checkbox" data-saklar${on ? " checked" : ""}><i></i><span>${on ? "ON" : "OFF"}</span></label>
          <select data-jadwal${on ? "" : " disabled"} aria-label="Seberapa sering">${opsi([["harian", "tiap hari"], ["mingguan", "tiap minggu"]], t.jadwal)}</select></td>
        <td><button type="button" data-aksi="jalankan">Latih ulang</button> <button type="button" data-aksi="hapus">Hapus</button></td></tr>`;
      }).join("")}</table></div>` : `<p class="kosong-kecil">Belum ada. Jalankan sebuah alur, lalu tekan <b>Simpan jadi dataset</b>. Saklar latih ulang muncul di sini.</p>`) + `</div>`;
    clearTimeout(pantau);
    if (daftar.some(t => t.status === "antre" || t.status === "jalan")) pantau = setTimeout(muatTersimpan, 4000);
  }

  function formSimpan(buka) {
    const el = $("#formSimpan");
    el.hidden = !buka;
    if (!buka) return;
    const d0 = dataset();
    $("#namaHasil").value = d0 ? `hasil ${d0.nama}` : "";
    $("#otomatis").checked = false; $("#seberapa").disabled = true;
    $("#namaHasil").focus();
  }

  async function simpanDataset() {
    const nama = $("#namaHasil").value.trim();
    if (!graf.node.length) return pesan("Alur masih kosong.");
    if (!nama) return pesan("Beri nama hasilnya.");
    const d = await kirim("/ml/api/tersimpan", {graf, nama, jadwal: $("#otomatis").checked ? $("#seberapa").value : "manual"});
    if (d.error) return pesan(d.error);
    formSimpan(false);
    pesan("Diproses di latar belakang. Halaman boleh ditutup; lihat daftar Hasil tersimpan.");
    muatTersimpan();
  }

  async function aksiTersimpan(el, aksi) {
    const id = el.closest("tr[data-id]").dataset.id;
    if (aksi === "hapus" && !confirm("Hapus dari daftar dan hentikan jadwalnya? Dataset hasilnya tetap ada.")) return;
    const d = await kirim(`/ml/api/tersimpan/${id}`, {aksi});
    if (d.error) pesan(d.error);
    muatTersimpan();
  }

  // ---------------- Interaksi ----------------
  function mulai() {
    const papan = $("#papan");
    let geser = null;
    papan.addEventListener("pointerdown", e => {
      const s = e.target.closest(".simpul");
      if (!s || e.target.closest(".buang")) return;
      const n = ambil(s.dataset.id), kotak = papan.getBoundingClientRect();
      const keluar = e.target.classList.contains("keluar");
      geser = {n, keluar, dx: (e.clientX - kotak.left) / skala - n.x, dy: (e.clientY - kotak.top) / skala - n.y, x: e.clientX, y: e.clientY, gerak: false};
      e.preventDefault();
    });
    window.addEventListener("pointermove", e => {
      if (!geser) return;
      if (Math.hypot(e.clientX - geser.x, e.clientY - geser.y) > 4) geser.gerak = true;
      if (!geser.gerak || geser.keluar) return;
      const kotak = $("#papan").getBoundingClientRect();
      geser.n.x = Math.max(0, Math.round((e.clientX - kotak.left) / skala - geser.dx));
      geser.n.y = Math.max(0, Math.round((e.clientY - kotak.top) / skala - geser.dy));
      gambar();
    });
    window.addEventListener("pointerup", e => {
      if (!geser) return;
      const g = geser; geser = null;
      if (g.keluar && g.gerak) {
        const t = document.elementFromPoint(e.clientX, e.clientY);
        const s = t && t.closest(".simpul");
        if (s) sambungkan(g.n.id, s.dataset.id);
        return;
      }
      if (g.gerak) return;
      if (g.keluar) { sambung = g.n.id; pesan("Sekarang klik kotak tujuan."); }
      else { if (sambung) sambungkan(sambung, g.n.id); sambung = null; pilih = g.n.id; }
      gambar();
    });
    window.addEventListener("pointercancel", () => { geser = null; });
    papan.addEventListener("click", e => {
      const s = e.target.closest(".simpul"), p = e.target.closest("path[data-sisi]");
      if (s && e.target.closest(".buang")) hapus(s.dataset.id);
      else if (p) { graf.sisi.splice(Number(p.dataset.sisi), 1); hasil = null; gambar(); }
    });
    $("#aturNode").addEventListener("change", e => {
      const n = ambil(pilih); if (!n) return;
      const el = e.target;
      if (el.dataset.fitur !== undefined) {
        const s = new Set(n.atur.fitur || []);
        if (el.checked) s.add(el.dataset.fitur); else s.delete(el.dataset.fitur);
        n.atur.fitur = [...s];
      } else if (el.dataset.atur) {
        n.atur[el.dataset.atur] = el.type === "checkbox" ? el.checked : el.type === "number" || el.dataset.atur === "lipat" ? Number(el.value) : el.value;
        if (el.dataset.atur === "target") n.atur.fitur = (n.atur.fitur || []).filter(f => f !== el.value);
        if (el.dataset.atur === "dataset_id") graf.node.forEach(x => {          // kolom lama tidak berlaku lagi
          if (x.jenis === "kolom") x.atur = {fitur: fiturAwal()};
          if (x.jenis === "klaster" || x.jenis === "anomali") delete x.atur.fitur;
        });
      }
      hasil = null; gambar(); gambarHasil();
    });
    $("#aturNode").addEventListener("click", e => { if (e.target.id === "hapusNode") hapus(pilih); });
    $("#paletAlur").addEventListener("click", e => {
      const b = e.target.closest("[data-jenis]");
      if (b) tambah(b.dataset.jenis, b.dataset.algoritme ? {algoritme: b.dataset.algoritme} : null);
    });
    $("#tombolGaleri").addEventListener("click", () => galeri());
    $("#galeri").addEventListener("click", e => { const b = e.target.closest("[data-contoh]"); if (b) { galeri(false); contoh(window.ML_CONTOH[b.dataset.contoh]); } });
    $("#paskan").addEventListener("click", paskan);
    $("#perbesar").addEventListener("click", () => { skala = Math.min(1.4, skala + 0.1); gambar(); });
    $("#perkecil").addEventListener("click", () => { skala = Math.max(0.5, skala - 0.1); gambar(); });
    $("#jalankanAlur").addEventListener("click", jalankan);
    $("#simpanDataset").addEventListener("click", () => formSimpan($("#formSimpan").hidden));
    $("#okSimpan").addEventListener("click", simpanDataset);
    $("#batalSimpan").addEventListener("click", () => formSimpan(false));
    $("#otomatis").addEventListener("change", e => { $("#seberapa").disabled = !e.target.checked; });
    $("#tersimpan").addEventListener("click", e => { if (e.target.dataset.aksi) aksiTersimpan(e.target, e.target.dataset.aksi); });
    $("#tersimpan").addEventListener("change", e => {
      if (e.target.dataset.jadwal !== undefined) aksiTersimpan(e.target, e.target.value);
      if (e.target.dataset.saklar !== undefined) aksiTersimpan(e.target, e.target.checked ? "harian" : "manual");
    });
    $("#eksporAlur").addEventListener("click", ekspor);
    $("#imporAlur").addEventListener("change", e => { impor(e.target.files[0]); e.target.value = ""; });
    $("#kosongkanAlur").addEventListener("click", () => { if (!graf.node.length || confirm("Kosongkan kanvas?")) { graf = {node: [], sisi: []}; pilih = null; hasil = null; csv = ""; gambar(); gambarHasil(); pesan(""); } });
    $("#hasilAlur").addEventListener("click", e => { if (e.target.id === "unduhAlur") unduh("hasil-ml.csv", new Blob(["﻿" + csv], {type: "text/csv"})); });
  }

  // Ringkasan untuk asisten ald (dibaca panel AI): isi alur dan hasilnya, tidak terbaca lewat teks halaman saja.
  window.SPS_KONTEKS = () => {
    if (!awal || $("#tabAlur").hidden || !graf.node.length) return "";
    const baris = ["Kanvas ML (kotak: " + graf.node.map(n => `${judul(n)}${ringkas(n) ? ` [${ringkas(n)}]` : ""}`).join(", ") + ")."];
    const t = hasil && hasil.terawasi;
    if (t) {
      baris.push(`Target ${t.target} (${t.tugas}). ${t.banding}`, ...t.model.map(m => `${m.nama}: ${Object.entries(m.metrik).map(([k, v]) => `${k}=${v}`).join(", ")}`),
                 "Kolom berpengaruh: " + t.pengaruh.slice(0, 6).map(p => `${p.kolom} ${p.persen}%`).join(", "), ...t.peringatan);
    }
    for (const r of (hasil && hasil.tanpa_target) || []) {
      baris.push(r.jenis === "klaster" ? `Kelompok (siluet ${r.siluet ?? "-"}): ${r.ringkasan.kolom.join(", ")}` : `Anomali: ${r.anomali} dari ${r.baris} baris. Teratas: ${r.ringkasan.kolom.join(", ")}`,
                 ...r.ringkasan.baris.slice(0, 5).map(b => b.join(", ")));
    }
    baris.push("Kotak yang tersedia: Data, Pilih kolom, Bersihkan, Bagi latih/uji, Model, Evaluasi, Prediksi, Kelompokkan, Cari anomali. Untuk data tidak wajar pakai Contoh alur 'Cari data tidak lazim'.");
    return baris.join("\n");
  };

  fetch("/ml/api/awal", {credentials: "same-origin"}).then(r => r.json()).then(d => {
    awal = d;
    $("#paletAlur").innerHTML = Object.entries(JENIS).map(([k, v]) => k === "model"
      ? `<small>Model</small>` + URUT_MODEL.filter(al => d.model_alur[al]).map(al => `<button type="button" class="j-model" data-jenis="model" data-algoritme="${al}"><span class="ikon">${ikon("model")}</span><span>${esc(d.model_alur[al].nama)}</span></button>`).join("")
      : `<button type="button" class="j-${k}" data-jenis="${k}"><span class="ikon">${ikon(k)}</span><span>${esc(v)}</span></button>`).join("");
    mulai();
    muatTersimpan();
    const minta = new URLSearchParams(location.search).get("dataset");
    try { graf = JSON.parse(localStorage.getItem(SIMPAN)) || graf; } catch (e) { /* abaikan */ }
    rapikanMuatan();
    if (minta && d.dataset.some(x => String(x.id) === minta)) {
      graf = {node: [], sisi: []};
      tambah("data", {dataset_id: Number(minta), baris: 10000}, 20, 150, false);
    }
    paskan();
    const nama = new URLSearchParams(location.search).get("contoh"), c = window.ML_CONTOH.find(x => x.nama === nama);
    if (c) contoh(c);                                          // dari perintah Ctrl+K
  }).catch(() => pesan("Gagal memuat."));
})();
