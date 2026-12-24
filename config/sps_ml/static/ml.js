// Lab ML: model siap pakai & skrip Python/R. API: /ml/api.
(function () {
  "use strict";
  const $ = s => document.querySelector(s);
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const CONTOH = {python: 'import pandas as pd\n\ndata = pd.read_csv("data.csv")\nprint(data.describe(include="all").T)\ndata.head(100).to_csv("hasil.csv", index=False)\n',
                  r: 'data <- read.csv("data.csv")\nprint(summary(data))\nwrite.csv(head(data, 100), "hasil.csv", row.names = FALSE)\n'};
  const NAMA = {R2: "R² (0–1, makin besar makin baik)", galat_rata2: "Rata-rata meleset", galat_bila_tebak_rata2: "Meleset bila tebak rata-rata",
                akurasi: "Tebakan benar", akurasi_bila_tebak_terbanyak: "Benar bila tebak yang terbanyak", baris_latih: "Baris latih",
                baris_uji: "Baris uji", jumlah_kelompok: "Kelompok", baris: "Baris", baris_tidak_lazim: "Baris tidak lazim", siluet: "Siluet (1 = terpisah jelas)"};
  let awal = null, tab = "alur", csv = "";

  function kolom() { return (awal.dataset.find(d => String(d.id) === $("#dataset").value) || {kolom: []}).kolom; }
  function isiKolom() {
    $("#target").innerHTML = kolom().map(k => `<option>${esc(k)}</option>`).join("");
    $("#fitur").innerHTML = kolom().map(k => `<label><input type="checkbox" value="${esc(k)}"> ${esc(k)}</label>`).join("");
  }
  function aturTampilan() {
    document.querySelectorAll("[data-tab]").forEach(b => b.classList.toggle("aktif", b.dataset.tab === tab));
    $("#tabAlur").hidden = tab !== "alur";
    $("#formLama").hidden = tab === "alur";
    $("#hasil").hidden = tab === "alur";
    document.querySelectorAll(".hanya-model").forEach(e => { e.hidden = tab !== "model"; });
    document.querySelectorAll(".hanya-skrip").forEach(e => { e.hidden = tab !== "skrip"; });
    const c = $("#algoritme").value;
    $("#labelTarget").hidden = c[0] !== "m";
    $("#labelK").hidden = !(c[0] === "k" && c !== "k:dbscan" || c === "m:knn");
    const s = awal.skrip, r = $("#bahasa").value === "r";
    let pesan = "";
    if (tab === "skrip") pesan = !s.boleh ? "Skrip dimatikan atau peran Anda belum diizinkan. Superadmin menyalakannya di Pusat Kendali."
      : !s.hidup ? "Wadah ml belum menyala." : r && !s.r ? "R belum terpasang di server ini." : "";
    $("#pesan").textContent = pesan;
    $("#jalankan").disabled = !!pesan;
  }
  const tabel = t => `<div class="gulir"><table><tr>${t.kolom.map(k => `<th>${esc(k)}</th>`).join("")}</tr>` +
    t.baris.map(b => `<tr>${b.map(v => `<td>${esc(v)}</td>`).join("")}</tr>`).join("") + `</table></div>`;
  const unduh = () => `<button type="button" id="unduh">Unduh CSV</button>`;

  async function jalankan() {
    const isi = tab === "model"
      ? {dataset_id: $("#dataset").value, algoritme: $("#algoritme").value, target: $("#algoritme").value[0] === "m" ? $("#target").value : "",
         fitur: [...document.querySelectorAll("#fitur input:checked")].map(c => c.value), k: $("#k").value}
      : {dataset_id: $("#dataset").value, bahasa: $("#bahasa").value, kode: $("#kode").value};
    $("#jalankan").disabled = true; $("#pesan").textContent = ""; $("#hasil").innerHTML = `<div class="kosong">Menghitung...</div>`;
    let d = {}, ok = false;
    try {
      const r = await fetch(tab === "model" ? "/ml/api/latih" : "/ml/api/skrip", {method: "POST", credentials: "same-origin",
        headers: {"Content-Type": "application/json", "X-CSRFToken": window.ML.csrf}, body: JSON.stringify(isi)});
      ok = r.ok; d = await r.json().catch(() => ({}));
    } catch (e) { d = {error: "Sambungan terputus."}; }
    $("#jalankan").disabled = false;
    if (!ok) { $("#hasil").innerHTML = ""; $("#pesan").textContent = d.error || "Gagal. Coba data atau fitur lain."; return; }
    if (tab === "skrip") {
      csv = d.hasil || "";
      $("#hasil").innerHTML = `<div class="kotak lebar"><b>Keluaran</b> <small>(${d.baris_dibaca} baris data)</small><pre>${esc(d.keluaran || "(kosong)")}</pre>${csv ? unduh() : ""}</div>`;
      return;
    }
    csv = d.csv;
    $("#hasil").innerHTML = `<div class="kotak lebar"><div class="angka">${Object.entries(d.metrik).map(([k, v]) => `<div><small>${esc(NAMA[k] || k)}</small><b>${esc(v)}</b></div>`).join("")}</div>
      <small>${esc(d.catatan)}${d.baris_dibaca >= d.batas_baris ? ` Hanya ${d.batas_baris} baris pertama yang dibaca.` : ""}</small></div>` +
      (d.pengaruh.length ? `<div class="kotak lebar"><b>Yang paling berpengaruh</b>${d.pengaruh.slice(0, 10).map(p => `<div><small>${esc(p.kolom)} · ${p.persen}%</small><div class="pita" data-lebar="${p.persen}"></div></div>`).join("")}</div>` : "") +
      (d.ringkasan ? `<div class="kotak lebar"><b>Rata-rata tiap kelompok</b>${tabel(d.ringkasan)}</div>` : "") +
      `<div class="kotak lebar"><b>Contoh hasil</b> <small>(${d.contoh.baris.length} dari ${d.contoh.total})</small>${tabel(d.contoh)}${csv ? unduh() : ""}</div>`;
    document.querySelectorAll(".pita").forEach(e => { e.style.width = e.dataset.lebar + "%"; });
  }

  document.addEventListener("click", e => {
    const t = e.target.closest("[data-tab]");
    if (t) { tab = t.dataset.tab; $("#hasil").innerHTML = ""; aturTampilan(); }
    else if (e.target.id === "jalankan") jalankan();
    else if (e.target.id === "unduh") {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob(["﻿" + csv], {type: "text/csv"})); a.download = "hasil-ml.csv"; a.click();
      URL.revokeObjectURL(a.href);
    }
  });
  $("#dataset").addEventListener("change", isiKolom);
  $("#algoritme").addEventListener("change", aturTampilan);
  $("#bahasa").addEventListener("change", () => { $("#kode").value = CONTOH[$("#bahasa").value]; aturTampilan(); });
  fetch("/ml/api/awal", {credentials: "same-origin"}).then(r => r.json()).then(d => {
    awal = d;
    $("#dataset").innerHTML = d.dataset.map(x => `<option value="${x.id}">${esc(x.nama)}</option>`).join("");
    const grup = (label, awalan, isi) => `<optgroup label="${label}">${isi.map(([k, v]) => `<option value="${awalan}:${k}">${esc(v)}</option>`).join("")}</optgroup>`;
    $("#algoritme").innerHTML = grup("Menebak (angka atau kategori)", "m", Object.entries(d.model_alur).map(([k, v]) =>
        [k, v.nama + (v.tugas.length > 1 ? "" : v.tugas[0] === "regresi" ? " (angka)" : " (kategori)")])) +
      grup("Mengelompokkan", "k", Object.entries(d.klaster)) + grup("Mencari data tidak lazim", "a", Object.entries(d.anomali));
    $("#kode").value = CONTOH.python; isiKolom(); aturTampilan();
  }).catch(() => { $("#pesan").textContent = "Gagal memuat."; });
})();
