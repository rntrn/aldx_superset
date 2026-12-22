// ALDx App — tombol Bagikan: siapa boleh membuka dashboard / story. API: /bagikan/api (config/sps_saya/bagikan.py).
// Halaman "Milik Saya" memanggil SPS.bagikan(jenis, id) dari dalam bingkai.
(function () {
  "use strict";
  const SPS = window.SPS, $ = s => document.querySelector(s);
  const {t} = SPS.i18n, ik = SPS.ikon, AWAL = window.SPS_AWAL;
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const tombol = $("#bukaBagikan");
  if (!tombol) return;
  tombol.innerHTML = ik("sambung", 18);
  const panel = document.createElement("div");
  panel.className = "panel-fg panel-ulasan"; panel.hidden = true;
  panel.setAttribute("role", "dialog"); panel.setAttribute("aria-label", t("Bagikan"));
  document.body.appendChild(panel);
  let objek = null, sasaran = null, data = null, orang = [];

  const MODE = {bawaan: ["Sesuai hak data", "yang punya hak atas datanya bisa membuka"], pribadi: ["Hanya saya", "pemilik dan Admin"],
                tertentu: ["Orang atau peran tertentu", "pilih di bawah"], semua: ["Semua pengguna", "semua yang sudah login"]};
  function kenali(alamat) {
    const u = new URL(alamat || "/", location.origin);
    let m = u.pathname.match(/^\/superset\/dashboard\/([^/]+)\/?$/);
    if (m) return {jenis: "dashboard", id: decodeURIComponent(m[1])};
    m = u.pathname.match(/^\/asisten\/story\/(\d+)\/?$/);
    return m ? {jenis: "story", id: m[1]} : null;
  }
  const api = (isi) => fetch(`/bagikan/api/${sasaran.jenis}/${encodeURIComponent(sasaran.id)}`, isi ? {method: "POST", credentials: "same-origin",
    headers: {"Content-Type": "application/json", "X-CSRFToken": AWAL.csrf}, body: JSON.stringify(isi)} : {credentials: "same-origin"});

  function gambar(pesan) {
    const modes = sasaran.jenis === "story" ? ["pribadi", "tertentu", "semua"] : ["bawaan", "pribadi", "tertentu", "semua"];
    panel.innerHTML = `<div class="kepala-fg"><b>${esc(t("Bagikan"))}: ${esc(data.judul)}</b><button type="button" class="tutup-bagi" aria-label="${esc(t("Tutup"))}">${ik("tutup", 14)}</button></div>` +
      modes.map(k => `<label class="pilih-bagi"><input type="radio" name="modeBagi" value="${k}" ${data.mode === k ? "checked" : ""}> <b>${esc(t(MODE[k][0]))}</b> <small>${esc(t(MODE[k][1]))}</small></label>`).join("") +
      `<div class="rinci-bagi" ${data.mode === "tertentu" ? "" : "hidden"}><small>${esc(t("Peran"))}</small><div>` +
      data.daftar_peran.map(p => `<label><input type="checkbox" data-peran="${esc(p)}" ${data.peran.includes(p) ? "checked" : ""}> ${esc(p)}</label>`).join(" ") +
      `</div><small>${esc(t("Orang"))}</small><div class="chip-orang">${orang.map(o => `<button type="button" data-buang="${esc(o)}">${esc(o)} ×</button>`).join(" ")}</div>` +
      `<input type="text" id="cariOrang" placeholder="${esc(t("Ketik nama..."))}" autocomplete="off"><div class="saran-sebut" hidden></div></div>` +
      `<p class="bantu-fg">${esc(t(sasaran.jenis === "story" ? "Dashboard di dalam story tetap mengikuti hak akses masing-masing."
        : "Penerima bisa melihat data di dashboard ini. Pembatasan baris (RLS) tetap berlaku, tetapi orang tanpa aturan RLS melihat semua baris."))}</p>` +
      `<div class="aksi-fg"><small class="bantu-fg">${esc(pesan || "")}</small><button type="button" class="tombol utama simpan-bagi">${esc(t("Simpan"))}</button></div>`;
  }
  async function buka(s) {
    sasaran = s;
    panel.hidden = false;
    panel.innerHTML = `<p class="bantu-fg">${esc(t("Memuat..."))}</p>`;
    const r = await api(), d = await r.json().catch(() => ({}));
    if (!r.ok) { panel.innerHTML = `<p class="bantu-fg">${esc(d.error || t("Gagal memuat"))}</p>`; return; }
    data = d; orang = [...d.orang]; gambar();
  }
  const tutup = () => { panel.hidden = true; };
  const catat = () => {
    data.mode = (panel.querySelector("[name=modeBagi]:checked") || {}).value || data.mode;
    data.peran = [...panel.querySelectorAll("[data-peran]:checked")].map(c => c.dataset.peran);
  };
  panel.addEventListener("change", e => { if (e.target.name === "modeBagi") { catat(); panel.querySelector(".rinci-bagi").hidden = data.mode !== "tertentu"; } });
  let tunda = null;
  panel.addEventListener("input", e => {
    if (e.target.id !== "cariOrang") return;
    clearTimeout(tunda);
    tunda = setTimeout(async () => {
      const kotak = panel.querySelector(".saran-sebut"), q = e.target.value.trim();
      if (!q) { kotak.hidden = true; return; }
      const daftar = await (await fetch(`/ulasan/api/pengguna?q=${encodeURIComponent(q)}`, {credentials: "same-origin"})).json().catch(() => []);
      kotak.innerHTML = daftar.map(p => `<button type="button" data-tambah="${esc(p.username)}">${esc(p.nama || p.username)} <small>@${esc(p.username)}</small></button>`).join("");
      kotak.hidden = !daftar.length;
    }, 200);
  });
  panel.addEventListener("click", async e => {
    e.stopPropagation();                                  // panel digambar ulang: jangan dianggap klik di luar
    if (e.target.closest(".tutup-bagi")) return tutup();
    const tb = e.target.closest("[data-tambah]"), bg = e.target.closest("[data-buang]");
    if (tb || bg) {
      catat();
      orang = bg ? orang.filter(o => o !== bg.dataset.buang) : [...new Set([...orang, tb.dataset.tambah])];
      return gambar();
    }
    if (e.target.closest(".simpan-bagi")) {
      catat();
      const r = await api({mode: data.mode, peran: data.peran, orang}), d = await r.json().catch(() => ({}));
      if (!r.ok) return gambar(d.error || t("Gagal menyimpan"));
      data = d; orang = [...d.orang]; gambar(t("Tersimpan"));
    }
  });
  SPS.bagikan = (jenis, id) => buka({jenis, id: String(id)});
  function perbarui(alamat) { objek = kenali(alamat); tombol.hidden = !objek; tutup(); }
  tombol.addEventListener("click", () => (panel.hidden ? buka(objek) : tutup()));
  document.addEventListener("keydown", e => { if (e.key === "Escape" && !panel.hidden) tutup(); });
  document.addEventListener("click", e => { if (!panel.hidden && e.target.isConnected && !panel.contains(e.target) && !tombol.contains(e.target)) tutup(); });
  window.addEventListener("message", e => { if (e.origin === location.origin && e.data && e.data.sps === "rute") perbarui(e.data.alamat); });
  perbarui(SPS.halaman ? SPS.halaman().alamat : location.pathname);
})();
