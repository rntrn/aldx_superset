/* Studio Visual — bilah perintah cepat (Fase 2, PK 2.8).
   Kalimat pendek -> /studio/api/perintah -> spec baru dipasang ke lembar (lembar.js), lengkap dengan tombol Urungkan.
   Kalimat tidak dikenali tidak mengubah apa pun dan menampilkan contoh. */
(function () {
  "use strict";
  const $ = s => document.querySelector(s);
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const form = $("#formPerintah"), kotak = $("#perintahAi"), info = $("#hasilPerintah");
  if (!form || !kotak) return;
  let sebelum = null;

  function tampil(html) { info.innerHTML = html; }
  async function kirim(teks) {
    const L = Studio.lembar;
    if (!L || !L.ambilSpec) return;
    const spec = L.ambilSpec();
    if (!spec.dataset_id) { tampil("Pilih sumber data dulu."); return; }
    tampil("Memproses…");
    let j;
    try { j = await Studio.api("/studio/api/perintah", {spec, teks}); }
    catch (e) { tampil(`<span style="color:var(--merah)">${esc(e.message)}</span>`); return; }
    if (j.perubahan && j.perubahan.length) {
      sebelum = spec;
      L.pasangSpec(j.spec);
      kotak.value = "";
      tampil(`<b>Dilakukan:</b> ${j.perubahan.map(esc).join("; ")} <button type="button" class="kedua kecil" id="urungkanPerintah">Urungkan</button>`);
    }
    for (const r of j.ragu || []) {
      tampil((info.innerHTML.startsWith("<b>") ? info.innerHTML + " · " : "") + esc(r.pesan) +
        (r.pilihan || []).map(p => ` <button type="button" class="chipRagu" data-pilih="${esc(p)}">${esc(p)}</button>`).join(""));
      info.querySelectorAll("[data-pilih]").forEach(b => b.onclick = () => kirim("filter " + b.dataset.pilih));
    }
    if (!j.dikenali) {
      tampil(`Belum dikenali. Coba: ${(j.contoh || []).map(c => `<button type="button" class="chipRagu" data-contoh="${esc(c)}">${esc(c)}</button>`).join(" ")}`);
      info.querySelectorAll("[data-contoh]").forEach(b => b.onclick = () => { kotak.value = b.dataset.contoh; kotak.focus(); });
    }
  }
  info.addEventListener("click", e => {                       // delegasi: tombol ikut diganti saat teks hasil berubah
    if (!e.target.closest("#urungkanPerintah") || !sebelum) return;
    Studio.lembar.pasangSpec(sebelum); sebelum = null; tampil("Dikembalikan seperti semula.");
  });
  form.onsubmit = e => { e.preventDefault(); const t = kotak.value.trim(); if (t) kirim(t); };
})();
