/* Ruang Kerja & Mode Aplikasi — baca-saja di atas dashboard yang sudah ada. Teks pengguna selalu lewat
   textContent (tidak pernah innerHTML) kecuali catatan markdown sederhana (escapeHtml dulu, baru tanda). */
"use strict";
(() => {
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
  const CSRF = document.body.dataset.csrf;

  const api = async (url, data) => {
    const opsi = data === undefined ? {} : {method: "POST", body: JSON.stringify(data),
      headers: {"Content-Type": "application/json", "X-CSRFToken": CSRF}};
    const r = await fetch(url, opsi);
    const j = await r.json().catch(() => ({error: `Jawaban server tidak terbaca (${r.status})`}));
    if (!r.ok) { const e = new Error(j.error || `Error ${r.status}`); e.status = r.status; throw e; }
    return j;
  };
  let notifT;
  const notif = (teks, galat) => {
    const n = $("#notif"); if (!n) return;
    n.textContent = teks; n.className = "notif" + (galat ? " galat" : ""); n.style.display = "block";
    clearTimeout(notifT); notifT = setTimeout(() => { n.style.display = "none"; }, galat ? 7000 : 3500);
  };
  const el = (tag, kelas, teks) => { const e = document.createElement(tag); if (kelas) e.className = kelas; if (teks != null) e.textContent = teks; return e; };
  const escapeHtml = (s) => String(s || "").replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  // Markdown sangat sederhana: **tebal**, baris kosong = paragraf baru. Masukan di-escape lebih dulu.
  const markdownRingan = (teks) => escapeHtml(teks).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/\n/g, "<br>");

  // ---------------------------------------------------------------- Halaman daftar / buka ruang kerja
  if ($("#viewDaftar")) {
    const idBuka = document.body.dataset.ruangKerjaId;

    const kartuRuangKerja = (r, tautan, bisaUbah) => {
      const k = el("div", "kartu");
      k.appendChild(el("h3", null, r.nama));
      k.appendChild(el("p", "ket", `Pemilik: ${r.pemilik} · ${r.jumlah_dashboard} dashboard`));
      const a = document.createElement("a"); a.href = tautan(r); a.textContent = "Buka →";
      k.appendChild(a);
      if (bisaUbah) {
        const b = document.createElement("button"); b.type = "button"; b.className = "kedua";
        b.textContent = "Ubah"; b.addEventListener("click", () => ubahRuangKerja(r.id));
        k.appendChild(b);
        const h = document.createElement("button"); h.type = "button"; h.className = "kedua";
        h.textContent = "Hapus";
        h.addEventListener("click", async () => {
          if (!confirm(`Hapus ruang kerja "${r.nama}"?`)) return;
          try { await api(`/ruang-kerja/api/ruang-kerja/${r.id}/hapus`, {}); notif("Ruang kerja dihapus."); await muatDaftar(); }
          catch (e) { notif(e.message, true); }
        });
        k.appendChild(h);
      }
      return k;
    };

    const muatDaftar = async () => {
      const j = await api("/ruang-kerja/api/awal");
      const daftar = $("#daftarRuangKerja"); daftar.innerHTML = "";
      if (!j.ruang_kerja.length) daftar.appendChild(el("p", "ket", "Belum ada ruang kerja yang bisa Anda buka."));
      j.ruang_kerja.forEach((r) => daftar.appendChild(kartuRuangKerja(r, (x) => `/ruang-kerja/a/${x.id}`)));
      if (j.milik_saya.length) {
        $("#sectionMilikSaya").hidden = false;
        const milik = $("#daftarMilikSaya"); milik.innerHTML = "";
        j.milik_saya.forEach((r) => milik.appendChild(kartuRuangKerja(r, (x) => `/ruang-kerja/a/${x.id}`, true)));
      }
      return j;
    };

    const muatBuka = async (id) => {
      const r = await api(`/ruang-kerja/api/ruang-kerja/${id}`);
      $("#viewDaftar").hidden = true; $("#viewBuka").hidden = false;
      $("#judulBuka").textContent = r.nama;
      $("#catatanBuka").innerHTML = markdownRingan(r.catatan || "");
      const daftar = $("#dashboardBuka"); daftar.innerHTML = "";
      r.dashboard.forEach((d) => {
        const bingkai = el("div", "bingkai");
        bingkai.appendChild(el("h4", null, d.judul));
        if (d.boleh_lihat) {
          const f = document.createElement("iframe");
          f.title = d.judul; f.src = `/superset/dashboard/${d.slug || d.id}/?standalone=1`;
          bingkai.appendChild(f);
        } else {
          bingkai.appendChild(el("p", "tanpa-akses", "Anda tidak memiliki akses ke dashboard ini."));
        }
        daftar.appendChild(bingkai);
      });
    };

    let idUbah = null;
    const bukaDialog = (j, isi) => {
      idUbah = isi ? isi.id : null;
      $("#judulDialog").textContent = isi ? "Ubah ruang kerja" : "Ruang kerja baru";
      $("#fNama").value = isi ? isi.nama : "";
      $("#fCatatan").value = isi ? (isi.catatan || "") : "";
      $("#fPengguna").value = isi ? (isi.pengguna_boleh || []).join(", ") : "";
      const fd = $("#fDashboard"); fd.innerHTML = "";
      j.dashboard_saya.forEach((d) => {
        const o = document.createElement("option"); o.value = d.id; o.textContent = d.judul;
        if (isi && isi.dashboard_ids.includes(d.id)) o.selected = true;
        fd.appendChild(o);
      });
      const fp = $("#fPeran"); fp.innerHTML = "";
      j.peran.forEach((p) => {
        const o = document.createElement("option"); o.value = p; o.textContent = p;
        if (isi && (isi.peran_boleh || []).includes(p)) o.selected = true;
        fp.appendChild(o);
      });
      $("#dialogBuat").showModal();
    };

    const ubahRuangKerja = async (id) => {
      try {
        const [j, isi] = await Promise.all([awal || api("/ruang-kerja/api/awal"), api(`/ruang-kerja/api/ruang-kerja/${id}`)]);
        awal = j;
        bukaDialog(j, isi);
      } catch (e) { notif(e.message, true); }
    };

    let awal = null;
    const dashboardAwal = new URLSearchParams(location.search).get("dashboard");
    muatDaftar().then((j) => {
      awal = j;
      if (dashboardAwal && !idBuka) {
        if (!j.izin.buat) { notif("Membuat ruang kerja butuh izin membuat dashboard.", true); return; }
        bukaDialog(j);
        const opt = $(`#fDashboard option[value="${CSS.escape(dashboardAwal)}"]`);
        if (opt) opt.selected = true;
      }
    }).catch((e) => notif(e.message, true));
    if (idBuka) muatBuka(idBuka).catch((e) => notif(e.message, true));

    $("#btnBuat").addEventListener("click", async () => {
      if (!awal) awal = await api("/ruang-kerja/api/awal").catch(() => null);
      if (!awal || !awal.izin.buat) { notif("Membuat ruang kerja butuh izin membuat dashboard.", true); return; }
      if (!awal.dashboard_saya.length) { notif("Anda belum memiliki dashboard untuk disertakan.", true); return; }
      bukaDialog(awal);
    });
    $("#btnBatalDialog").addEventListener("click", () => $("#dialogBuat").close());
    $("#formBuat").addEventListener("submit", async (e) => {
      e.preventDefault();
      const ruang_kerja = {
        nama: $("#fNama").value, catatan: $("#fCatatan").value,
        dashboard_ids: $$("#fDashboard option:checked").map((o) => Number(o.value)),
        peran_boleh: $$("#fPeran option:checked").map((o) => o.value),
        pengguna_boleh: $("#fPengguna").value.split(",").map((s) => s.trim()).filter(Boolean),
      };
      try {
        await api("/ruang-kerja/api/simpan", {ruang_kerja, id: idUbah});
        $("#dialogBuat").close();
        notif("Ruang kerja disimpan.");
        await muatDaftar();
      } catch (e2) { notif(e2.message, true); }
    });
  }

  // ---------------------------------------------------------------- Halaman Mode Aplikasi
  if ($("#viewFormulir") || $("#viewAtur")) {
    const dashboardId = document.body.dataset.dashboardId;

    const tampilkanFormulir = async () => {
      const j = await api(`/ruang-kerja/api/aplikasi/${dashboardId}/formulir`);
      $("#judulDashboard").textContent = j.judul;
      const form = $("#formJalankan"); form.innerHTML = "";
      j.parameter.forEach((p) => {
        const lbl = el("label", null, p.nama); lbl.htmlFor = "p_" + p.kolom;
        let campo;
        if (p.tipe === "dropdown") {
          campo = document.createElement("select"); campo.id = "p_" + p.kolom;
          campo.appendChild(el("option", null, "(semua)")).value = "";
          (p.pilihan || []).forEach((v) => { const o = document.createElement("option"); o.value = v; o.textContent = v; campo.appendChild(o); });
        } else if (p.tipe === "tanggal") {
          campo = document.createElement("input"); campo.type = "text"; campo.id = "p_" + p.kolom;
          campo.placeholder = "mis. Last month, atau 2025-01-01 : 2025-12-31";
        } else {
          campo = document.createElement("input"); campo.type = "text"; campo.id = "p_" + p.kolom; campo.maxLength = 200;
        }
        campo.dataset.nama = p.nama;
        form.appendChild(lbl); form.appendChild(campo);
      });
    };

    const tampilkanAtur = async () => {
      $("#viewFormulir").hidden = true; $("#viewAtur").hidden = false;
      const [kolomJ, aturJ] = await Promise.all([
        api(`/ruang-kerja/api/aplikasi/${dashboardId}/kolom`),
        api(`/ruang-kerja/api/aplikasi/${dashboardId}/pengaturan`),
      ]);
      $("#judulDashboard").textContent = kolomJ.judul;
      const ap = $("#aPeran"); ap.innerHTML = "";
      aturJ.peran.forEach((p) => { const o = document.createElement("option"); o.value = p; o.textContent = p; ap.appendChild(o); });

      const baris = (p) => {
        const tpl = $("#tplParam").content.cloneNode(true);
        const linha = tpl.querySelector(".baris-param");
        const selKolom = tpl.querySelector(".pKolom");
        kolomJ.kolom.forEach((k) => { const o = document.createElement("option"); o.value = k.kolom; o.textContent = `${k.label} (${k.kolom})`; selKolom.appendChild(o); });
        if (p) {
          tpl.querySelector(".pNama").value = p.nama;
          selKolom.value = p.kolom;
          tpl.querySelector(".pTipe").value = p.tipe;
        }
        tpl.querySelector(".pHapus").addEventListener("click", () => linha.remove());
        $("#daftarParameter").appendChild(tpl);
      };
      $("#daftarParameter").innerHTML = "";
      const pengaturan = aturJ.pengaturan;
      if (pengaturan) {
        pengaturan.parameter.forEach(baris);
        $$("#aPeran option").forEach((o) => { o.selected = pengaturan.peran_boleh.includes(o.value); });
        $("#aPengguna").value = (pengaturan.pengguna_boleh || []).join(", ");
      } else {
        baris(null);
      }

      $("#btnTambahParam").onclick = () => baris(null);
      $("#btnSimpanAtur").onclick = async () => {
        const parameter = $$(".baris-param").map((linha) => ({
          nama: linha.querySelector(".pNama").value, kolom: linha.querySelector(".pKolom").value,
          tipe: linha.querySelector(".pTipe").value,
        }));
        const body = {parameter, peran_boleh: $$("#aPeran option:checked").map((o) => o.value),
          pengguna_boleh: $("#aPengguna").value.split(",").map((s) => s.trim()).filter(Boolean)};
        try { await api(`/ruang-kerja/api/aplikasi/${dashboardId}/pengaturan`, body); notif("Pengaturan disimpan."); }
        catch (e) { notif(e.message, true); }
      };
      $("#btnHapusAtur").onclick = async () => {
        try { await api(`/ruang-kerja/api/aplikasi/${dashboardId}/hapus`, {}); notif("Mode Aplikasi dinonaktifkan."); $("#daftarParameter").innerHTML = ""; baris(null); }
        catch (e) { notif(e.message, true); }
      };
    };

    // Pemilik dashboard melihat pengaturan lewat ?atur=1; penonton biasa langsung mendapat formulir.
    if (new URLSearchParams(location.search).get("atur") === "1") {
      tampilkanAtur().catch((e) => notif(e.message, true));
    } else {
      tampilkanFormulir().catch((e) => notif(e.message, true));
      $("#btnJalankan")?.addEventListener("click", async () => {
        const nilai = {};
        $$("#formJalankan [data-nama]").forEach((campo) => { if (campo.value) nilai[campo.dataset.nama] = campo.value; });
        try {
          const r = await api(`/ruang-kerja/api/aplikasi/${dashboardId}/jalankan`, {nilai});
          $("#viewFormulir").hidden = true; $("#viewHasil").hidden = false;
          $("#bingkaiHasil").src = r.url;
        } catch (e) { notif(e.message, true); }
      });
    }
  }
})();
