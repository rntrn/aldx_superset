/* Studio Visual — tata letak tiga bagian (Fase 2, PK 2.6): rak data bisa dilipat, inspektur bertab.
   Hanya mengatur tampilan; semua id & spesifikasi lembar tetap dipegang lembar.js. */
(function () {
  "use strict";
  const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
  const ambil = k => { try { return localStorage.getItem(k); } catch (e) { return null; } };
  const simpan = (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* mode privat */ } };

  const rak = $("#panelData"), tombol = $("#lipatRak");
  if (rak && tombol) {
    const atur = lipat => { rak.classList.toggle("lipat", lipat); tombol.setAttribute("aria-expanded", String(!lipat)); };
    atur(ambil("sps_rak_lipat") === "1");
    tombol.onclick = () => { const l = !rak.classList.contains("lipat"); atur(l); simpan("sps_rak_lipat", l ? "1" : "0"); };
  }

  const tab = nama => {
    $$(".tabInsp button").forEach(b => b.classList.toggle("aktif", b.dataset.insp === nama));
    $$(".paneInsp").forEach(p => p.classList.toggle("aktif", p.dataset.pane === nama));
    simpan("sps_insp_tab", nama);
  };
  $$(".tabInsp button").forEach(b => b.onclick = () => tab(b.dataset.insp));
  const awal = ambil("sps_insp_tab");
  if (awal && $(`.tabInsp [data-insp="${awal}"]`)) tab(awal);
})();
