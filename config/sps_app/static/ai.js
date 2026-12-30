// ALDx App — panel Asisten AI di setiap halaman dengan peran ahli.
//
//   Buka: tombol ✦ di bilah atas, atau Ctrl + I. Peran dipilih dengan chip atau diketik: /hw-engineer ...
//   Peran & alatnya ditentukan server (/asisten/api/peran, sps_ai/peran.py); hanya peran yang boleh yang tampil.
//   Pertanyaan dikirim ke /asisten/api/chat bersama halaman yang sedang dibuka (konteks).
//   Belum ada model aktif -> layar "Sambungkan AI" (/asisten/api/sambungan): model lokal yang terdeteksi
//   otomatis + langkah memasangnya, dan isian key cloud gratis/berbayar (Admin, tersimpan terenkripsi).
//   Usulan perubahan (tema / pengaturan server) tampil sebagai kartu: baru berlaku setelah pengguna menekan
//   "Terapkan", lewat API biasa yang memeriksa hak aksesnya sendiri.
(function () {
  "use strict";
  const SPS = window.SPS, $ = s => document.querySelector(s);
  const {t} = SPS.i18n, ik = SPS.ikon, AWAL = window.SPS_AWAL;
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const fmt = new Intl.NumberFormat("id-ID", {maximumFractionDigits: 2});

  // Sinergi per halaman (kunci = id NAV): keahlian bawaan dan contoh prompt yang tampil di sapaan ald.
  const SINERGI = {
    "beranda": {peran: null, contoh: ["Saya mau lihat penjualan bulan ini, mulai dari mana?", "Cari dashboard tentang penjualan"]},
    "hubungkan": {peran: "data-engineer", contoh: ["Bagaimana menghubungkan database baru?", "Koneksi mana yang sudah tersimpan?"]},
    "ekstrak": {peran: "data-engineer", contoh: ["Dataset mana yang cocok dijadikan ekstrak?", "Apa gunanya ekstrak ke ALDx Engine?"]},
    "dataset": {peran: "data-engineer", contoh: ["Cek kolom kosong dan duplikat di dataset ini", "Jelaskan arti kolom dataset ini"]},
    "saya": {peran: "panduan", contoh: ["Dashboard apa yang saya buat?", "Bagaimana membagikan dashboard ke rekan?"]},
    "ml": {peran: "analis", contoh: ["Jelaskan hasil perbandingan model ini", "Alur apa yang cocok untuk mencari data tidak wajar?"]},
    "metrik": {peran: "data-engineer", contoh: ["Metrik resmi mana yang menunggu persetujuan?", "Bagaimana cara mengubah rumus metrik resmi?"]},
    "katalog": {peran: "data-engineer", contoh: ["Dataset apa yang berisi data penjualan?", "Siapa pemilik dataset ini?"]},
    "jejak": {peran: "data-engineer", contoh: ["Chart apa saja yang memakai dataset ini?", "Jelaskan jejak data di halaman ini"]},
    "prep": {peran: "data-engineer", contoh: ["Bagaimana cara menggabung dua tabel di sini?", "Bagaimana membersihkan data yang kosong di sini?"]},
    "kueri": {peran: "data-engineer", contoh: ["Tuliskan SQL total penjualan per bulan", "Jelaskan hasil kueri ini"]},
    "sqllab": {peran: "data-engineer", contoh: ["Tuliskan SQL total penjualan per bulan", "Kenapa kueri ini gagal?"]},
    "tersimpan": {peran: "data-engineer", contoh: ["Jelaskan kueri tersimpan di halaman ini", "Bagaimana memakai kueri tersimpan lagi?"]},
    "studio": {peran: "analis", contoh: ["Buatkan grafik batang penjualan per cabang", "Jelaskan chart ini"]},
    "explore": {peran: "analis", contoh: ["Jelaskan chart ini", "Ubah chart ini jadi pie"]},
    "dashboard": {peran: "analis", contoh: ["Dashboard mana yang membahas penjualan?", "Bagaimana membuat dashboard baru?"]},
    "lihat-dashboard": {peran: "analis", contoh: ["Ringkas dashboard ini dalam 5 poin", "Apa yang janggal atau perlu ditindaklanjuti di dashboard ini?"]},
    "story": {peran: "analis", contoh: ["Buat story dari dashboard ini", "Bagaimana menyusun story yang jelas?"]},
    "studiobebas": {peran: "panduan", contoh: ["Apa bedanya halaman ini dengan Susun dashboard?", "Bagaimana cara memakai halaman ini?"]},
    "kiriman": {peran: "panduan", contoh: ["Bagaimana menyetujui unggahan?", "Bagaimana mengirim dashboard ke tim saya?"]},
    "ruangkerja": {peran: "panduan", contoh: ["Apa gunanya Ruang Kerja?", "Bagaimana cara memakai halaman ini?"]},
    "langganan": {peran: "panduan", contoh: ["Bagaimana mengirim laporan ini tiap Senin?", "Bagaimana cara memakai halaman ini?"]},
    "peringatan": {peran: "panduan", contoh: ["Bagaimana membuat peringatan saat penjualan turun?", "Bagaimana cara memakai halaman ini?"]},
    "berkas": {peran: "panduan", contoh: ["Bagaimana memindahkan dashboard ke server lain?", "Bagaimana cara memakai halaman ini?"]},
    "izin": {peran: "panduan", contoh: ["Bagaimana meminta izin mengunduh data?", "Bagaimana cara memakai halaman ini?"]},
    "desktop": {peran: "panduan", contoh: ["Bagaimana menyambungkan aplikasi ALDs?", "Bagaimana cara memakai halaman ini?"]},
    "sematkan": {peran: "panduan", contoh: ["Bagaimana menyematkan dashboard di web lain?", "Bagaimana cara memakai halaman ini?"]},
    "asisten": {peran: "analis", contoh: ["Buatkan dashboard penjualan otomatis", "Bagaimana cara memakai halaman ini?"]},
    "panduan": {peran: "panduan", contoh: ["Saya pengguna baru, mulai dari mana?", "Bagaimana urutan membuat laporan?"]},
    "sambungai": {peran: "panduan", contoh: ["Bagaimana menyambungkan model AI?", "Apa bedanya model lokal dan cloud?"]},
    "pusat": {peran: "hw-engineer", contoh: ["Server terasa lambat, apa yang perlu dicek?", "Jelaskan status server di halaman ini"]},
    "pengguna": {peran: "panduan", contoh: ["Bagaimana menambah pengguna baru?", "Bagaimana cara memakai halaman ini?"]},
    "role": {peran: "panduan", contoh: ["Apa bedanya role Analis dan Viewer?", "Bagaimana cara memakai halaman ini?"]},
    "lihatsebagai": {peran: "panduan", contoh: ["Bagaimana memeriksa tampilan pengguna lain?", "Bagaimana cara memakai halaman ini?"]},
    "rls": {peran: "panduan", contoh: ["Bagaimana membatasi data per cabang?", "Bagaimana cara memakai halaman ini?"]},
    "akses": {peran: "hw-engineer", contoh: ["Dataset mana yang belum punya aturan baris?", "Bagaimana cara memakai halaman ini?"]},
    "siap": {peran: "hw-engineer", contoh: ["Apa yang masih perlu dibereskan sebelum dipakai untuk data asli?", "Bagaimana cara memakai halaman ini?"]},
    "kesehatan": {peran: "hw-engineer", contoh: ["Kueri mana yang paling lambat?", "Server terasa lambat, apa yang perlu dicek?"]},
    "riwayat": {peran: "data-engineer", contoh: ["Jelaskan riwayat kueri di halaman ini", "Bagaimana cara memakai halaman ini?"]},
    "moderasi": {peran: "panduan", contoh: ["Bagaimana memoderasi ulasan?", "Bagaimana cara memakai halaman ini?"]},
    "log": {peran: "panduan", contoh: ["Apa saja yang dicatat di jejak audit?", "Bagaimana cara memakai halaman ini?"]},
  };
  // id halaman yang sedang dibuka: id NAV, dengan dua pengecualian yang punya isi sendiri.
  function idHalaman() {
    const h = SPS.halaman ? SPS.halaman() : {};
    if (/^\/superset\/dashboard\//.test(h.alamat || "")) return "lihat-dashboard";
    if (/^\/explore/.test(h.alamat || "")) return "explore";
    return h.alamat === "/app/" ? "beranda" : h.rute || "";
  }

  let daftarPeran = [], model = [], peranAktif = "analis", peranDipilih = false, riwayat = [], sibuk = false, siap = null;

  // ---------------- Data awal ----------------
  async function muat() {
    if (siap) return siap;
    siap = fetch("/asisten/api/peran", {credentials: "same-origin"}).then(r => (r.ok ? r.json() : null)).then(j => {
      if (!j) return false;
      // Otomatis (bawaan): Orchestrator di server memilih peran untuk setiap pertanyaan (sps_ai/orkestrator.py).
      const contohOtomatis = j.peran.map(p => (p.contoh || [])[0]).filter(Boolean).slice(0, 4);
      daftarPeran = [{id: "otomatis", perintah: "/otomatis", nama: "Otomatis", ikon: "ai", contoh: contohOtomatis,
                      ringkas: "Orchestrator memilih peran ahli yang paling tepat untuk setiap pertanyaan"}, ...j.peran];
      model = j.model;
      $("#modelAi").innerHTML = model.map(m => `<option value="${esc(m.id)}" ${m.id === j.bawaan ? "selected" : ""}>${esc(m.nama)}</option>`).join("");
      $("#modelAi").hidden = model.length < 2;
      infoModel();
      return true;
    }).catch(() => false);
    return siap;
  }
  function infoModel() {
    const m = model.find(x => x.id === $("#modelAi").value) || model[0];
    $("#privasiAi").textContent = !m ? t("Belum ada model AI yang aktif.") : m.kirim_data ? t("Data boleh dianalisis model")
      : t("Angka tidak dikirim ke model (privasi)");
  }
  const peran = id => daftarPeran.find(p => p.id === id);

  function peranUntukHalaman() {
    if (peran("otomatis")) return "otomatis";      // halaman yang dibuka ikut dipertimbangkan Orchestrator
    const bawaan = (SINERGI[idHalaman()] || {}).peran;
    if (bawaan && peran(bawaan)) return bawaan;
    return "analis";
  }

  // ---------------- Tampilan ----------------
  function gambarPeran() {
    $("#daftarPeran").innerHTML = daftarPeran.map(p =>
      `<button type="button" class="chip-peran ${p.id === peranAktif ? "aktif" : ""}" data-peran="${p.id}" title="${esc(t(p.ringkas))}">` +
      `${ik(p.ikon, 15)}<span>${esc(t(p.nama))}</span></button>`).join("");
    document.querySelectorAll("[data-peran]").forEach(b => b.onclick = () => { pilihPeran(b.dataset.peran, true); $("#masukanAi").focus(); });
    const p = peran(peranAktif);
    $("#peranAiNama").textContent = p ? `${p.perintah} · ${t(p.ringkas)}` : "";
    if (!riwayat.length) sapaan();
  }
  function pilihPeran(id, manual) {
    if (!peran(id)) return;
    peranAktif = id; peranDipilih = peranDipilih || manual;
    gambarPeran();
  }
  // Tombol cepat sesuai halaman: dua contoh milik halaman, lalu contoh milik peran.
  let halamanSapa = "";
  const contohHalaman = () => (SINERGI[idHalaman()] || {}).contoh || [];
  function sapaan() {
    const p = peran(peranAktif);
    if (!p) return;
    halamanSapa = idHalaman();
    $("#obrolanAi").innerHTML = `<div class="sapa-ai"><div class="ikon-bulat">${ik(p.ikon, 22)}</div>
      <b>${esc(t(p.nama))}</b><p>${esc(t("Halo, aku ald. Lagi ngerjain apa nih?"))}</p><p>${esc(t(p.ringkas))}</p>
      <div class="contoh-ai">${[...new Set([...contohHalaman(), ...p.contoh.slice(0, 2)])].map(c => `<button type="button" data-contoh="${esc(c)}">${esc(t(c))}</button>`).join("")}</div>
      <small>${esc(t("Ketik / untuk berganti peran"))}: ${daftarPeran.map(x => `<code>${esc(x.perintah)}</code>`).join(" ")}</small></div>`;
    document.querySelectorAll("[data-contoh]").forEach(b => b.onclick = () => kirim(t(b.dataset.contoh)));
  }

  function md(teks) {
    // Markdown ringan: blok ```kode```, `kode`, **tebal**, daftar "- ", baris baru.
    const bagian = String(teks || "").split(/```(\w*)\n?([\s\S]*?)```/g);
    let html = "";
    for (let i = 0; i < bagian.length; i++) {
      if (i % 3 === 0) {
        // Tabel markdown (| a | b |) -> tabel kecil; judul "## x" -> tebal. Semua teks tetap di-escape.
        const teks = bagian[i].replace(/((?:^\|.*\|[ \t]*\n?)+)/gm, blok => {
          const baris = blok.trim().split("\n").filter(b => !/^\|[\s:|-]+\|$/.test(b.trim()));
          const sel = b => b.trim().replace(/^\||\|$/g, "").split("|").map(x => x.trim());
          return baris.length < 2 ? blok : `\u0000${btoa(unescape(encodeURIComponent(JSON.stringify(baris.map(sel)))))}\u0000\n`;
        });
        html += esc(teks).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/`([^`]+)`/g, "<code>$1</code>")
          .replace(/^#{1,4}\s+(.*)$/gm, "<b>$1</b>")
          .replace(/^\s*[-*] (.*)$/gm, "• $1").replace(/\n/g, "<br>")
          .replace(/\u0000([A-Za-z0-9+/=]+)\u0000/g, (_, k) => {
            const [kepala, ...isi] = JSON.parse(decodeURIComponent(escape(atob(k))));
            return `<div class="tabel-ai"><table><tr>${kepala.map(x => `<th>${esc(x)}</th>`).join("")}</tr>` +
              isi.map(b => `<tr>${b.map(x => `<td>${esc(x)}</td>`).join("")}</tr>`).join("") + "</table></div>";
          }).replace(/<\/div><br>/g, "</div>");
      } else if (i % 3 === 2) {
        html += `<div class="kode-ai" data-ekspor="${esc(bagian[i - 1] || "kode")}"><pre>${esc(bagian[i].trim())}</pre>` +
                `<button type="button" class="salin-kode">${esc(t("Salin"))}</button></div>`;
      }
    }
    return html;
  }
  function gelembung(kelas, html) {
    const d = document.createElement("div");
    d.className = "pesan-ai " + kelas; d.innerHTML = html;
    $("#obrolanAi").appendChild(d);
    d.querySelectorAll(".salin-kode").forEach(b => b.onclick = () => {
      navigator.clipboard.writeText(b.previousElementSibling.textContent).then(() => SPS.notif(t("Tersalin")));
    });
    $("#obrolanAi").scrollTop = 1e9;
    return d;
  }
  function tabel(p) {
    const kolom = p.kolom || [], baris = (p.baris || []).slice(0, 200);
    const sel = v => typeof v === "number" ? `<td class="n">${fmt.format(v)}</td>` : `<td>${esc(v)}</td>`;
    return `<div class="tabel-ai" data-ekspor="${esc(p.judul || "Hasil Asisten AI")}"><table><tr>${kolom.map(k => `<th>${esc(k)}</th>`).join("")}</tr>` +
      baris.map(b => "<tr>" + kolom.map(k => sel(Array.isArray(b) ? b[kolom.indexOf(k)] : b[k])).join("") + "</tr>").join("") + "</table></div>" +
      ((p.baris || []).length > 200 ? `<small>${esc(t("Menampilkan 200 baris pertama"))}</small>` : "");
  }
  const nilaiTampil = v => v === true ? t("Ya") : v === false ? t("Tidak") : Array.isArray(v) ? v.join(", ") : typeof v === "number" ? fmt.format(v) : String(v ?? "–");

  // WCAG: teks ≥ 4,5 : 1 (AA), teks besar ≥ 3 : 1; elemen non-teks (garis fokus, sorotan) ≥ 3 : 1.
  function kartuKontras(k) {
    const kelas = k.non_teks ? (k.AA_non_teks ? "lulus" : "gagal") : k.AA_teks_normal ? "lulus" : k.AA_teks_besar ? "sedang" : "gagal";
    const tanda = kelas === "lulus" ? "✓ AA" : kelas === "sedang" ? t("AA teks besar") : "✗ " + t("kurang kontras");
    return `<div class="kontras ${kelas}">${esc(t(k.pasangan))}: ${String(k.rasio).replace(".", ",")} : 1 ${esc(tanda)}</div>`;
  }
  function kartuUsulan(p) {
    const judul = p.jenis === "tema" ? t("Usulan perubahan tema") : t("Usulan perubahan pengaturan server");
    const warna = v => /^#[0-9A-F]{6}$/i.test(v) ? `<i class="cuplik" style="background:${v}"></i>` : "";
    const d = gelembung("usulan", `<b>${esc(judul)}</b>${p.alasan ? `<p>${esc(p.alasan)}</p>` : ""}
      <table>${p.rincian.map(r => `<tr><td>${esc(t(r.label))}</td><td>${warna(r.lama)}${esc(nilaiTampil(r.lama))}</td><td>→</td>
        <td><b>${warna(r.baru)}${esc(nilaiTampil(r.baru))}</b> ${r.satuan ? esc(r.satuan) : ""}${r.berlaku === "terapkan" ? ` <span class="lencana-ai">${esc(t("perlu diterapkan"))}</span>` : ""}</td></tr>`).join("")}</table>
      ${(p.kontras || []).map(kartuKontras).join("")}
      ${(p.galat || []).map(g => `<div class="galat-ai">${esc(g)}</div>`).join("")}
      <div class="aksi-usulan"><button type="button" class="tombol utama" data-terapkan ${(p.galat || []).length && p.jenis === "pengaturan" ? "disabled" : ""}>${ik("centang", 16)}${esc(t("Terapkan"))}</button>
      <button type="button" class="tombol" data-abaikan>${esc(t("Abaikan"))}</button></div>`);
    d.querySelector("[data-abaikan]").onclick = () => { d.classList.add("selesai"); d.querySelector(".aksi-usulan").innerHTML = `<small>${esc(t("Diabaikan"))}</small>`; };
    d.querySelector("[data-terapkan]").onclick = async e => {
      e.currentTarget.disabled = true;
      try {
        const r = await fetch(p.api, {method: "POST", credentials: "same-origin",
          headers: {"Content-Type": "application/json", "X-CSRFToken": AWAL.csrf}, body: JSON.stringify({perubahan: p.perubahan})});
        const j = await r.json().catch(() => ({}));
        if (!r.ok) throw new Error(j.error || j.message || r.status);
        let ket = t("Diterapkan.");
        if (p.jenis === "tema") { segarkanTema(); ket += " " + t("Tekan F5 bila ada bagian yang belum berubah."); }
        if (p.jenis === "pengaturan" && j.terapkan && j.terapkan.length) ket += " " + t("Sebagian perlu scripts\\terapkan-server.ps1 (restart).");
        d.classList.add("selesai"); d.querySelector(".aksi-usulan").innerHTML = `<span class="sukses-ai">${ik("centang", 16)} ${esc(ket)}</span>`;
        riwayat.push({role: "user", content: "(Usulan sudah diterapkan oleh pengguna.)"});
      } catch (err) {
        e.currentTarget.disabled = false;
        d.querySelector(".aksi-usulan").insertAdjacentHTML("beforeend", `<div class="galat-ai">${esc(t("Gagal menerapkan"))}: ${esc(err.message)}</div>`);
      }
    };
  }
  function segarkanTema() {
    const v = "?v=" + Date.now(), docs = [document];
    try { docs.push($("#bingkai").contentDocument); } catch (e) { /* abaikan */ }
    docs.forEach(d => d && d.querySelectorAll("link#sps-tema, link[href*='/identitas/tema.css']").forEach(l => { l.href = "/identitas/tema.css" + v; }));
  }

  function tampilPeristiwa(p, wadah) {
    if (p.tipe === "langkah") {
      let l = wadah.querySelector(".langkah-ai");
      if (!l) { l = document.createElement("div"); l.className = "langkah-ai"; wadah.appendChild(l); }
      l.insertAdjacentHTML("beforeend", `<span>${ik("centang", 13)}${esc(t(p.teks))}</span>`);
    }
    if (p.tipe === "tabel") wadah.insertAdjacentHTML("beforeend", tabel(p));
    if (p.tipe === "chart" || p.tipe === "dashboard" || p.tipe === "dataset") {
      const label = p.tipe === "dashboard" ? t("Dashboard") : p.tipe === "dataset" ? t("Dataset") : p.disimpan ? t("Chart") : t("Pratinjau chart");
      const a = document.createElement("a");
      a.className = "tautan-ai"; a.href = "/app/?p=" + encodeURIComponent(p.url);
      a.innerHTML = `${ik({dashboard: "dashboard", dataset: "tabel"}[p.tipe] || "chart", 16)}${esc(label)}: ${esc(p.judul)}`;
      if (p.tipe === "dataset" && p.id) {                      // integrasi: lanjutkan dataset di Studio Visual
        const s = document.createElement("a"), alamat = `/studio/?dataset=${p.id}`;
        s.className = "tautan-ai"; s.href = "/app/?p=" + encodeURIComponent(alamat);
        s.innerHTML = `${ik("studio", 16)}${esc(t("Buka di Studio Visual"))}`;
        s.onclick = e => { e.preventDefault(); SPS.buka(alamat); };
        setTimeout(() => a.after(s));
      }
      a.onclick = e => { e.preventDefault(); SPS.buka(p.url); };
      wadah.appendChild(a);
      if (p.id && (p.tipe === "dashboard" || (p.tipe === "chart" && p.disimpan))) {        // simpan hasil AI sebagai berkas .ald/.aldx
        const b = document.createElement("a");
        const alamat = `/berkas/?jenis=${p.tipe}&id=${p.id}`;
        b.className = "tautan-ai"; b.href = "/app/?p=" + encodeURIComponent(alamat);
        b.innerHTML = `${ik("simpan", 16)}${esc(t("Simpan sebagai berkas .ald / .aldx"))}`;
        b.onclick = e => { e.preventDefault(); SPS.buka(alamat); };
        wadah.appendChild(b);
      }
    }
    if (p.tipe === "cetak") {                              // buka versi cetak di bingkai lalu panggil dialog cetak
      const cetak = () => {
        SPS.buka(p.url);
        setTimeout(() => { try { const w = $("#bingkai").contentWindow; w.focus(); w.print(); } catch (e) { /* abaikan */ } }, 7000);
      };
      const b = document.createElement("button");
      b.type = "button"; b.className = "tautan-ai"; b.innerHTML = `${ik("simpan", 16)}${esc(t("Cetak"))}: ${esc(p.judul)}`;
      b.onclick = cetak;
      wadah.appendChild(b);
      if (p.langsung) cetak();
    }
    if (p.tipe === "tautan" || p.tipe === "buka") {
      const a = document.createElement("a");
      a.className = "tautan-ai"; a.href = "/app/?p=" + encodeURIComponent(p.url);
      a.innerHTML = `${ik("bukaTab", 16)}${esc(p.judul)}`;
      a.onclick = e => { e.preventDefault(); SPS.buka(p.url); };
      wadah.appendChild(a);
      if (p.tipe === "buka") SPS.buka(p.url);                   // pengguna memintanya ("buka ...")
    }
    if (p.tipe === "saran") wadah.insertAdjacentHTML("beforeend",
      `<div class="langkah-ai"><span>${esc(p.saran.length + " " + t("saran chart ditemukan (Asisten AI › Auto Chart)"))}</span></div>` +
      (p.wawasan || []).map(w => `<div class="wawasan-ai">${esc(w)}</div>`).join(""));
    if (p.tipe === "usulan") kartuUsulan(p);
    if (p.tipe === "rencana") kartuRencana(p);
    if (p.tipe === "pilihan" && (p.pilihan || []).length) {          // pertanyaan balik: satu klik = perintah lengkap
      const baris = document.createElement("div");
      baris.className = "contoh-ai lanjutan-ai";
      p.pilihan.forEach(x => { const b = document.createElement("button"); b.type = "button"; b.textContent = x; b.onclick = () => kirim(x); baris.appendChild(b); });
      wadah.appendChild(baris);
    }
  }

  // Hasil yang baru dibuat langsung dibuka di halaman editnya. Di halaman editor tidak dipindah otomatis
  // (pekerjaan yang belum disimpan bisa hilang): cukup tombolnya.
  function bukaHasil(peristiwa, wadah) {
    const dash = peristiwa.filter(x => x.tipe === "dashboard").pop();
    const chart = peristiwa.filter(x => x.tipe === "chart" && x.disimpan);
    const tuju = dash ? {url: dash.url + "?edit=true", label: "Buka halaman edit dashboard"}
      : chart.length === 1 ? {url: chart[0].url, label: "Buka halaman edit chart"} : null;
    if (!tuju) return;
    const a = document.createElement("a");
    a.className = "tautan-ai"; a.href = "/app/?p=" + encodeURIComponent(tuju.url);
    a.innerHTML = `${ik("studio", 16)}${esc(t(tuju.label))}`;
    a.onclick = e => { e.preventDefault(); SPS.buka(tuju.url); };
    wadah.appendChild(a);
    const kini = (SPS.halaman ? SPS.halaman().alamat : "") || "";
    if (!/^\/(explore|studio|sqllab|kueri|superset\/dashboard)/.test(kini)) SPS.buka(tuju.url);
  }

  // ---------------- Rencana perubahan (sps_ai/rencana.py) ----------------
  // Belum ada yang berubah sampai "Simpan perubahan"; sesudahnya bisa "Urungkan".
  const sebaris = s => esc(s).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/`(.+?)`/g, "<code>$1</code>");
  function segarkanHalaman(alamat) {
    try {
      const l = $("#bingkai").contentWindow.location, kini = l.pathname + l.search;
      if (alamat && kini.startsWith(alamat)) l.reload();
    } catch (e) { /* halaman lain origin */ }
  }
  // Penanda + / ~ / − di depan tiap baris rencana (tambah, ubah, buang) agar perubahan terbaca sekilas.
  const jenisBaris = b => (/^\W*(tambah|buat|pasang|add|create|追加|作成)/i.test(b) ? "tambah"
    : /^\W*(buang|hapus|lepas|remove|delete|削除)/i.test(b) ? "buang" : "ubah");
  function kartuRencana(p) {
    const d = gelembung("usulan rencana-ai", `<b>${esc(t("Rencana perubahan"))}</b>
      <ul>${p.baris.map(b => `<li data-jenis="${jenisBaris(b)}">${sebaris(b)}</li>`).join("")}</ul>
      ${(p.peringatan || []).map(w => `<div class="lencana-ai blok">${sebaris(w)}</div>`).join("")}
      <div class="aksi-usulan"></div>`);
    const aksi = d.querySelector(".aksi-usulan");
    const tombolBuka = () => p.buka ? `<button type="button" class="tombol" data-buka>${esc(t("Buka"))}</button>` : "";
    const kirimAksi = async (nama, tombol) => {
      tombol.disabled = true;
      try {
        const r = await kirimJson(`/asisten/api/rencana/${encodeURIComponent(p.id)}/${nama}`, "{}"), j = await bacaJson(r);
        if (!r.ok) throw new Error(j.error || r.status);
        return j;
      } catch (err) {
        tombol.disabled = false;
        aksi.querySelector(".galat-ai")?.remove();
        aksi.insertAdjacentHTML("beforeend", `<div class="galat-ai">${esc(err.message)}</div>`);
        return null;
      }
    };
    const pasangBuka = () => { const b = aksi.querySelector("[data-buka]"); if (b) b.onclick = () => SPS.buka(p.buka); };
    const tahapUsulan = () => {
      aksi.innerHTML = `<button type="button" class="tombol utama" data-simpan>${ik("centang", 16)}${esc(t("Simpan perubahan"))}</button>
        <button type="button" class="tombol" data-batal>${esc(t("Batal"))}</button>`;
      aksi.querySelector("[data-simpan]").onclick = async e => {
        const j = await kirimAksi("simpan", e.currentTarget);
        if (!j) return;
        riwayat.push({role: "user", content: "(Pengguna menekan Simpan; perubahan sudah tersimpan.)"});
        segarkanHalaman(j.buka || p.buka);
        tahapTersimpan(j);
      };
      aksi.querySelector("[data-batal]").onclick = async e => {
        if (!await kirimAksi("batal", e.currentTarget)) return;
        d.classList.add("selesai"); aksi.innerHTML = `<small>${esc(t("Dibatalkan, tidak ada yang berubah."))}</small>`;
      };
    };
    // Snapshot .ald SEBELUM perubahan (dihapus otomatis setelah 7 hari): bisa diunduh & diimpor lewat menu Berkas.
    const tombolUnduh = j => Array.from({length: Math.min(Number(j?.unduh) || 0, 3)}, (_, i) =>
      `<a class="tombol" href="/asisten/api/rencana/${encodeURIComponent(p.id)}/unduh?i=${i}" download
          title="${esc(t("Berkas .ald berisi kondisi sebelum perubahan (dihapus otomatis setelah 7 hari)"))}">${ik("simpan", 16)}${esc(t("Unduh .ald (sebelum)"))}</a>`).join("");
    const tahapTersimpan = j => {
      d.classList.add("selesai");
      aksi.innerHTML = `<span class="sukses-ai">${ik("centang", 16)} ${esc(t("Tersimpan di aplikasi."))}</span>
        ${tombolBuka()}<button type="button" class="tombol" data-urungkan>${esc(t("Urungkan"))}</button>${tombolUnduh(j)}`;
      pasangBuka();
      aksi.querySelector("[data-urungkan]").onclick = async e => {
        const j = await kirimAksi("urungkan", e.currentTarget);
        if (!j) return;
        riwayat.push({role: "user", content: "(Pengguna mengurungkan perubahan tadi.)"});
        segarkanHalaman(j.buka || p.buka);
        aksi.innerHTML = `<small>${esc(t("Diurungkan, kembali seperti semula."))}</small>${tombolBuka()}`;
        pasangBuka();
      };
    };
    tahapUsulan();
  }

  // ---------------- Sambungkan AI ----------------
  const PANDUAN = "/panduan/28-sambungkan-asisten-ai";
  let tabSambung = "lokal";

  async function layarSambung(segarkan) {
    $("#panelAi").classList.add("mode-sambung");
    $("#obrolanAi").innerHTML = `<div class="pesan-ai memuat"><span class="titik"><i></i><i></i><i></i></span> ${esc(t("Memeriksa model AI…"))}</div>`;
    let d;
    try {
      const r = await fetch(`/asisten/api/sambungan${segarkan ? "?segarkan=1" : ""}`, {credentials: "same-origin"});
      d = await r.json();
      if (!r.ok) throw new Error(d.error || r.status);
    } catch (e) { $("#obrolanAi").innerHTML = `<div class="galat-ai">${esc(e.message)}</div>`; return; }

    const adaModel = d.model.length > 0;
    const hidup = d.lokal.filter(x => x.aktif);
    const kartuLokal = d.lokal.map(x => {
      const p = x.langkah ? x : null;
      const siapPakai = x.aktif && x.model.length;
      const status = x.butuh_token ? `<span class="lencana peringatan">${esc(t(x.token_terisi ? "token ditolak" : "butuh token"))}</span>`
        : !x.aktif ? `<span class="lencana">${esc(t("belum menyala"))}</span>`
        : x.model.length ? `<span class="lencana ok">${esc(t("siap"))} · ${x.model.length} model</span>`
        : `<span class="lencana peringatan">${esc(t("menyala, belum ada model"))}</span>`;
      const formToken = d.boleh_atur ? `<form class="isi-key" data-env="${esc(x.env)}">
          <input type="password" autocomplete="off" spellcheck="false" placeholder="${esc(t(x.token_terisi ? "Ganti token…" : "Tempel token server lokal"))}" aria-label="Token ${esc(x.nama)}">
          <button class="tombol utama" type="submit">${esc(t("Simpan"))}</button>
          ${x.token_terisi ? `<button class="tombol" type="button" data-hapus="${esc(x.env)}">${esc(t("Hapus"))}</button>` : ""}
        </form>` : "";
      const isi = x.butuh_token
        ? `<p class="redup">${esc(t("Server ini meminta token (mis. LM Studio › Server Settings › Require Authentication). Buat token di Manage Tokens lalu tempel di sini, atau matikan Require Authentication."))}</p>${formToken}`
        : siapPakai
        ? `<div class="model-temuan">${x.model.map(m => `<code>${esc(m)}${(x.dimuat || []).includes(m) ? ` · ${esc(t("dimuat"))}` : ""}</code>`).join("")}</div>${x.token_terisi ? formToken : ""}`
        : p ? `<ol>${p.langkah.map(l => Array.isArray(l)
            ? `<li>${esc(t(l[0]))}<span class="perintah"><code>${esc(l[1])}</code><button type="button" data-salin="${esc(l[1])}">${esc(t("Salin"))}</button></span></li>`
            : `<li>${esc(t(l))}</li>`).join("")}</ol>` : "";
      const buka = (!hidup.length && x.nama === "Ollama") || (x.aktif && !x.model.length) || siapPakai || x.butuh_token;
      return `<details class="kartu-sambung" ${buka ? "open" : ""}>
        <summary><b>${esc(x.nama)}</b><small>port ${esc(x.port)}</small>${status}</summary>${isi}
        ${p && !siapPakai ? `<a class="tautan" href="${p.unduh}" target="_blank" rel="noopener">${esc(t("Unduh"))} ${esc(x.nama)} ↗</a>` : ""}</details>`;
    }).join("");

    const kartuCloud = kat => d.cloud.filter(c => c.kategori === kat).map(c => `
      <div class="kartu-sambung">
        <div class="kepala"><b>${esc(c.layanan)}</b>${c.terisi ? `<span class="lencana ok">${esc(t("tersambung"))}${c.samar ? ` · ${esc(c.samar)}` : ""}</span>` : ""}</div>
        <small class="redup">${c.model.map(esc).join(" · ")}</small>
        ${d.boleh_atur ? (c.sumber === "env" ? `<small class="redup">${esc(t("Diatur di berkas .env server."))}</small>` : `
        <form class="isi-key" data-env="${esc(c.env)}">
          <input type="password" autocomplete="off" spellcheck="false" placeholder="${esc(c.terisi ? t("Ganti key…") : t("Tempel key di sini"))}" aria-label="API key ${esc(c.layanan)}">
          <button class="tombol utama" type="submit">${esc(t("Simpan"))}</button>
          ${c.terisi ? `<button class="tombol" type="button" data-hapus="${esc(c.env)}">${esc(t("Hapus"))}</button>` : ""}
        </form>`) : ""}
        ${c.url_key && !c.terisi ? `<a class="tautan" href="${esc(c.url_key)}" target="_blank" rel="noopener">${esc(t("Buat key"))} ↗</a>` : ""}
      </div>`).join("");

    const tab = (id, label) => `<button type="button" role="tab" aria-selected="${tabSambung === id}" class="${tabSambung === id ? "aktif" : ""}" data-tab="${id}">${esc(t(label))}</button>`;
    const isiTab = {
      lokal: `<p class="redup">${esc(t("Gratis, data tidak keluar dari kantor. Pasang salah satu di komputer server ini; semua model yang sudah diunduh terdeteksi otomatis."))}</p>${kartuLokal}`,
      gratis: `<p class="redup">${esc(t("Kuota harian gratis, cukup daftar & buat key. Angka hasil query tidak dikirim ke layanan cloud."))}</p>${kartuCloud("gratis")}`,
      berbayar: `<p class="redup">${esc(t("Kualitas terbaik, dibayar per pemakaian. Isi saldo di penyedia, lalu tempel key-nya."))}</p>${kartuCloud("berbayar")}`,
    };
    $("#obrolanAi").innerHTML = `<div class="sambung-ai">
      <div class="sapa-ai rapat"><div class="ikon-bulat">${ik("sambung", 22)}</div>
        <b>${esc(adaModel ? t("Sambungan AI") : t("Sambungkan Asisten AI"))}</b>
        <p>${esc(adaModel ? `${d.model.length} ${t("model siap dipakai.")}` : d.boleh_atur
          ? t("Belum ada model AI. Pilih satu cara di bawah, bisa diganti kapan saja.")
          : t("Belum ada model AI. Admin dapat menyambungkannya; langkahnya ada di bawah."))}</p></div>
      <div class="tab-sambung" role="tablist">${tab("lokal", "Lokal")}${tab("gratis", "Cloud gratis")}${tab("berbayar", "Cloud berbayar")}</div>
      <div class="isi-sambung">${isiTab[tabSambung]}</div>
      <div class="aksi-sambung">
        <button class="tombol" type="button" id="periksaAi">${ik("segarkan", 16)} ${esc(t("Periksa lagi"))}</button>
        ${adaModel ? `<button class="tombol utama" type="button" id="mulaiAi">${esc(t("Mulai bertanya"))}</button>` : ""}
        <a class="tautan" href="${PANDUAN}" target="_blank" rel="noopener">${esc(t("Panduan lengkap"))} ↗</a>
        ${d.boleh_atur ? `<a class="tautan" href="/pusat-kendali/?tab=ai" target="_blank" rel="noopener">${esc(t("Pusat Kendali"))} ↗</a>` : ""}
      </div></div>`;

    const o = $("#obrolanAi");
    o.querySelectorAll("[data-tab]").forEach(b => b.onclick = () => { tabSambung = b.dataset.tab; layarSambung(); });
    o.querySelectorAll("[data-salin]").forEach(b => b.onclick = () => navigator.clipboard.writeText(b.dataset.salin).then(() => SPS.notif(t("Tersalin"))));
    $("#periksaAi").onclick = () => segarSambungan();
    if ($("#mulaiAi")) $("#mulaiAi").onclick = keluarSambung;
    o.querySelectorAll("form.isi-key").forEach(f => f.onsubmit = e => {
      e.preventDefault();
      const key = f.querySelector("input").value.trim();
      if (key) simpanKey(f.dataset.env, key, f.querySelector("button[type=submit]"));
    });
    o.querySelectorAll("[data-hapus]").forEach(b => b.onclick = () => simpanKey(b.dataset.hapus, "", b));
  }

  async function simpanKey(env, key, tombol) {
    tombol.disabled = true;
    const label = tombol.textContent;
    tombol.textContent = key ? t("Menguji…") : t("Menghapus…");
    try {
      const r = await fetch("/asisten/api/sambungan", {method: "POST", credentials: "same-origin",
        headers: {"Content-Type": "application/json", "X-CSRFToken": AWAL.csrf}, body: JSON.stringify({env, key})});
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(j.error || r.status);
      SPS.notif(key ? t("Key tersimpan dan diterima penyedia.") : t("Key dihapus."));
      await segarSambungan();
    } catch (e) {
      SPS.notif(e.message);
      tombol.disabled = false; tombol.textContent = label;
    }
  }

  async function segarSambungan() {
    siap = null;
    const sebelum = model.length;
    await layarSambung(true);
    await muat();
    if (!sebelum && model.length) SPS.notif(t("Asisten AI tersambung."));
  }

  function keluarSambung() {
    $("#panelAi").classList.remove("mode-sambung");
    riwayat = [];
    gambarPeran();
    $("#masukanAi").focus();
  }

  // Halaman yang sedang dibuka: alamat, judul, dan teks yang tampil (dari bingkai, satu origin; maks 4.000 huruf).
  // Server hanya meneruskan teks ke model yang boleh menerima data (kirim_data).
  // Konteks bersama (PK A.1): objek aktif + filter dashboard yang sedang dipasang ikut terkirim, jadi "jelaskan ini"
  // tidak perlu penjelasan ulang. [{kolom, nilai}]; server hanya meneruskan nilainya ke model yang boleh menerima data.
  function ringkasFilter() {
    try {
      const f = document.getElementById("bingkai").contentWindow.__spsFilterAktif;
      return Object.entries(f ? f() : {}).slice(0, 6).map(([k, v]) => ({
        kolom: k === "__waktu__" ? t("Waktu") : k,
        nilai: Array.isArray(v) ? v.slice(0, 4).join(", ") + (v.length > 4 ? ` +${v.length - 4}` : "")
          : typeof v === "string" ? v : `${v.min ?? "…"} – ${v.max ?? "…"}`}));
    } catch (e) { return []; }
  }
  function labelKonteks() {
    const h = SPS.halaman ? SPS.halaman() : {};
    const id = idHalaman(), item = (SPS.nav || []).find(n => n.id === id);
    const jenis = id === "lihat-dashboard" ? "Dashboard" : id === "explore" ? "Chart" : (item || {}).label || "";
    return {jenis, nama: h.judul || "", filter: ringkasFilter()};
  }
  function gambarKonteks() {
    const el = $("#konteksAi"), k = labelKonteks();
    if (!k.jenis) { el.hidden = true; return; }
    el.hidden = false;
    el.innerHTML = `<b>${esc(t("Konteks"))}</b><span>${esc(t(k.jenis))}${k.nama && k.jenis !== "Beranda" ? " · " + esc(k.nama) : ""}` +
      `${k.filter.length ? " · " + esc(t("Filter")) + ": " + esc(k.filter.map(f => `${f.kolom} = ${f.nilai}`).join("; ")) : ""}</span>`;
  }

  // Tabel yang tampil di halaman aktif (HTML biasa maupun grid ber-role), untuk analisis halaman apa pun.
  function bacaTabel(akar) {
    const teks = e => (e.innerText || "").replace(/\s+/g, " ").trim().slice(0, 60);
    const hasil = [];
    akar.querySelectorAll("table, [role=table], [role=grid]").forEach(tb => {
      if (hasil.length >= 3 || !tb.offsetParent) return;
      const baris = [...tb.querySelectorAll("tr, [role=row]")].slice(0, 101)
        .map(r => [...r.querySelectorAll("th, td, [role=columnheader], [role=gridcell], [role=cell]")].slice(0, 12).map(teks))
        .filter(r => r.some(Boolean));
      if (baris.length < 2) return;
      const judul = tb.closest("section, .kartu, .ant-card")?.querySelector("h1, h2, h3, h4, .ant-card-head-title");
      hasil.push({judul: judul ? teks(judul) : "", kolom: baris[0], baris: baris.slice(1)});
    });
    return hasil;
  }

  function konteksHalaman() {
    const k = SPS.halaman ? {...SPS.halaman()} : {};
    const c = labelKonteks();
    k.objek = {jenis: c.jenis, nama: c.nama}; if (c.filter.length) k.filter = c.filter;
    try {
      const f = document.querySelector("iframe#bingkai, .isi iframe");
      const dok = f && !f.hidden && f.contentDocument;
      if (dok) {                                                  // alamat nyata editor (Explore menggantinya sendiri)
        const l = f.contentWindow.location;
        if (/^\/(explore|studio|superset\/dashboard)/.test(l.pathname)) k.alamat = l.pathname + l.search;
        if (f.contentWindow.SPS_LEMBAR) { const s = f.contentWindow.SPS_LEMBAR(); if (s) k.lembar = s; }
      }
      const sumber = dok ? dok.body : document.querySelector("#beranda");
      // Halaman editor memberi ringkasan isinya sendiri (SPS_KONTEKS): pilihan & isian tidak terbaca lewat innerText.
      let ringkas = dok && f.contentWindow.SPS_KONTEKS ? String(f.contentWindow.SPS_KONTEKS() || "") : "";
      const ace = dok && dok.querySelector(".ace_editor");                  // SQL Lab: SQL yang sedang ditulis
      const sql = ace && ace.env && ace.env.editor ? ace.env.editor.getValue() : "";
      if (sql) ringkas = `SQL yang sedang ditulis:\n${sql.slice(0, 1500)}\n${ringkas}`;
      if (sumber) k.tabel = bacaTabel(sumber);
      if (sumber) k.teks = [ringkas, (sumber.innerText || "").replace(/\n{3,}/g, "\n\n")].filter(Boolean).join("\n").slice(0, 4000);
    } catch (e) { /* halaman lain origin: cukup alamat & judul */ }
    return k;
  }

  // ---------------- Kirim ----------------
  const kirimJson = (alamat, isi) => fetch(alamat, {method: "POST", credentials: "same-origin",
    headers: {"Content-Type": "application/json", "X-CSRFToken": AWAL.csrf}, body: isi});
  const jedaMs = ms => new Promise(r => setTimeout(r, ms));
  // Bukan JSON = permintaan diputus di tengah jalan. 504 = melewati batas waktu gateway (model terlalu lama);
  // 502/503 = server web tidak bisa dihubungi (biasanya sedang dimulai ulang), bukan salah model.
  const bacaJson = r => r.json().catch(() => ({error: r.status === 504
    ? t("Server memutus permintaan karena model AI terlalu lama menjawab. Pakai model yang lebih cepat atau pecah permintaan menjadi langkah lebih kecil.")
    : [502, 503].includes(r.status) ? t("Server sedang tidak bisa dihubungi (mungkin baru dimulai ulang). Coba lagi sebentar lagi.")
      : `${t("Jawaban server tidak terbaca")} (HTTP ${r.status})`}));
  // Menanyakan status hanya membaca: gangguan sesaat (server dimulai ulang, jaringan putus) diulang sampai ~1 menit.
  async function bacaStatus(id) {
    for (let coba = 1; ; coba++) {
      const r = await fetch(`/asisten/api/chat/status/${id}`, {credentials: "same-origin"}).catch(() => null);
      if (r && ![502, 503, 504].includes(r.status)) return bacaJson(r);
      if (coba >= 30) return r ? bacaJson(r) : {error: t("Server sedang tidak bisa dihubungi (mungkin baru dimulai ulang). Coba lagi sebentar lagi.")};
      await jedaMs(2000);
    }
  }

  // Mode latar (sps_ai/latar.py): pertanyaan berjalan di server, panel menanyakan statusnya tiap 1,5 detik
  // -> langkah tampil langsung, tidak terikat timeout web, bisa dibatalkan. null = server tanpa mode latar.
  async function tanyaLatar(isi, tunggu) {
    const r = await kirimJson("/asisten/api/chat/mulai", isi), awal = await bacaJson(r);
    if (!r.ok) throw new Error(awal.error || r.status);
    if (awal.sinkron) return null;
    const tombol = tunggu.querySelector(".batal-ai"), jejak = tunggu.querySelector(".langkah-ai"), teks = tunggu.querySelector(".status-ai");
    tombol.hidden = false;
    tombol.onclick = () => { tombol.disabled = true; teks.textContent = t("Membatalkan…"); kirimJson(`/asisten/api/chat/batal/${awal.id}`, "{}"); };
    let tampil = 0;
    for (;;) {
      await jedaMs(1500);
      const s = await bacaStatus(awal.id);
      if (s.error) throw new Error(s.error);
      (s.peristiwa || []).slice(tampil).forEach(x => jejak.insertAdjacentHTML("beforeend", `<span>${ik("centang", 13)}${esc(t(x.teks))}</span>`));
      tampil = (s.peristiwa || []).length;
      if (!tombol.disabled && s.detik != null) teks.textContent = `${t("Berpikir…")} ${Math.floor(s.detik / 60)}:${String(s.detik % 60).padStart(2, "0")}`;
      $("#obrolanAi").scrollTop = 1e9;
      if (s.status === "selesai") return s.hasil;
      if (s.status === "gagal") throw new Error(s.galat || t("Asisten gagal menjawab"));
    }
  }
  async function tanyaLangsung(isi) {
    const r = await kirimJson("/asisten/api/chat", isi), j = await bacaJson(r);
    if (!r.ok) throw new Error(j.error || r.status);
    return j;
  }

  // "batal", "cancel perintah saya tadi", "stop": menghentikan, bukan pertanyaan baru.
  const POLA_BATAL = /^\s*(batal(kan)?|cancel|stop|hentikan)(\s+(perintah|pertanyaan|permintaan|saya|yang|itu|ini|tadi|sebelumnya|dulu|my|the|last|previous|request|question))*\s*[.!]*\s*$/i;
  async function batalkan(teks) {
    gelembung("saya", esc(teks));
    $("#masukanAi").value = ""; ukurMasukan(); tutupSaran();
    const r = await kirimJson("/asisten/api/chat/batal", "{}"), j = await bacaJson(r);
    gelembung("ai", `<div class="teks-ai">${esc(t(j.error ? j.error : j.dibatalkan ? "Baik, pertanyaan sebelumnya saya hentikan." : "Tidak ada pertanyaan yang sedang berjalan."))}</div>`);
    $("#obrolanAi").scrollTop = 1e9;
  }

  async function kirim(teks) {
    teks = String(teks || "").trim();
    if (!teks) return;
    if (POLA_BATAL.test(teks)) return batalkan(teks);
    if (sibuk) { SPS.notif(t("ald masih menjawab. Ketik batal untuk menghentikan.")); return; }
    const m = teks.match(/^\/([\w-]+)\s*/);
    if (m && peran(m[1])) { pilihPeran(m[1], true); teks = teks.slice(m[0].length).trim(); if (!teks) return; }
    if (!model.length) { layarSambung(); return; }
    if (!riwayat.length) $("#obrolanAi").innerHTML = ""; gambarKonteks();
    $("#masukanAi").value = ""; ukurMasukan(); tutupSaran();
    const p = peran(peranAktif);
    gelembung("saya", `${riwayat.length && riwayat.peranTerakhir === peranAktif ? "" : `<span class="label-peran">${esc(p.perintah)}</span>`}${esc(teks)}`);
    riwayat.peranTerakhir = peranAktif;
    riwayat.push({role: "user", content: teks});
    const tunggu = gelembung("ai memuat", `<span class="titik"><i></i><i></i><i></i></span> <span class="status-ai">${esc(t("Berpikir…"))}</span>
      <div class="langkah-ai langsung"></div><button type="button" class="batal-ai" hidden>${esc(t("Batalkan"))}</button>`);
    sibuk = true;
    try {
      const isi = JSON.stringify({riwayat, model: $("#modelAi").value, peran: peranAktif, konteks: konteksHalaman(),
                                  pikir: $("#pikirAi").checked, peran_terakhir: riwayat.peranDipakai || ""});
      const j = await tanyaLatar(isi, tunggu) || await tanyaLangsung(isi);
      tunggu.remove();
      const wadah = gelembung("ai", "");
      riwayat.peranDipakai = j.peran || riwayat.peranDipakai;
      if (j.otomatis) {                                         // Orchestrator: agent mana yang menjawab & kenapa
        const dipakai = peran(j.peran);
        wadah.insertAdjacentHTML("beforeend", `<div class="peran-otomatis" title="${esc(t("Pilih chip peran atau ketik / untuk memaksa peran tertentu"))}">` +
          `${ik(dipakai?.ikon || "ai", 13)}<span>${esc(t("Dijawab"))} <b>${esc(dipakai?.perintah || "/" + j.peran)}</b>` +
          `${j.peran_alasan ? ` · ${esc(t(j.peran_alasan))}` : ""}</span></div>`);
      }
      (j.peristiwa || []).filter(x => x.tipe === "langkah").forEach(x => tampilPeristiwa(x, wadah));
      wadah.insertAdjacentHTML("beforeend", `<div class="teks-ai">${md(j.jawaban)}</div>`);
      (j.peristiwa || []).filter(x => x.tipe !== "langkah").forEach(x => tampilPeristiwa(x, wadah));
      bukaHasil(j.peristiwa || [], wadah);
      wadah.querySelectorAll(".salin-kode").forEach(b => b.onclick = () => navigator.clipboard.writeText(b.previousElementSibling.textContent).then(() => SPS.notif(t("Tersalin"))));
      if ((j.lanjutan || []).length) {                         // saran langkah berikutnya: satu klik = kirim
        const baris = document.createElement("div");
        baris.className = "contoh-ai lanjutan-ai";
        j.lanjutan.forEach(x => { const b = document.createElement("button"); b.type = "button"; b.textContent = t(x); b.onclick = () => kirim(x); baris.appendChild(b); });
        wadah.appendChild(baris);
      }
      if (j.status === "ok" && j.model && j.model !== $("#modelAi").value && [...$("#modelAi").options].some(o => o.value === j.model)) {
        $("#modelAi").value = j.model;                         // model cadangan dipakai: lanjutkan dengannya
      }
      riwayat.push({role: "assistant", content: j.jawaban || ""});
    } catch (e) {
      tunggu.remove();
      gelembung("galat", esc(e.message));
      riwayat.pop();
    }
    sibuk = false; $("#obrolanAi").scrollTop = 1e9;
  }

  // ---------------- Saran perintah "/" ----------------
  let sorot = 0;
  function saranTampil() {
    const v = $("#masukanAi").value;
    const m = v.match(/^\/([\w-]*)$/);
    if (!m) return tutupSaran();
    const cocok = daftarPeran.filter(p => p.id.startsWith(m[1].toLowerCase()) || t(p.nama).toLowerCase().includes(m[1].toLowerCase()));
    if (!cocok.length) return tutupSaran();
    sorot = Math.min(sorot, cocok.length - 1);
    const s = $("#saranPerintah");
    s.innerHTML = cocok.map((p, i) => `<button type="button" class="${i === sorot ? "sorot" : ""}" data-pilih="${p.id}">${ik(p.ikon, 16)}<b>${esc(p.perintah)}</b><span>${esc(t(p.nama))} · ${esc(t(p.ringkas))}</span></button>`).join("");
    s.classList.add("tampil");
    s.querySelectorAll("[data-pilih]").forEach(b => b.onmousedown = e => { e.preventDefault(); terimaSaran(b.dataset.pilih); });
  }
  function terimaSaran(id) { pilihPeran(id, true); $("#masukanAi").value = ""; tutupSaran(); $("#masukanAi").focus(); }
  function tutupSaran() { $("#saranPerintah").classList.remove("tampil"); sorot = 0; }
  function ukurMasukan() { const m = $("#masukanAi"); m.style.height = "auto"; m.style.height = Math.min(160, m.scrollHeight) + "px"; }

  // ---------------- Buka / tutup ----------------
  async function buka(pertanyaan) {
    document.body.classList.add("ai-buka");
    $("#panelAi").setAttribute("aria-hidden", "false");
    $("#bukaAi").classList.add("aktif");
    if (!(await muat())) { $("#obrolanAi").innerHTML = `<div class="galat-ai">${esc(t("Asisten AI belum bisa dihubungi."))}</div>`; return; }
    if (!riwayat.length && !peranDipilih) peranAktif = peranUntukHalaman();
    gambarPeran(); gambarKonteks();
    clearInterval(pantau); pantau = setInterval(() => {
      if (!terbuka() || $("#panelAi").classList.contains("mode-sambung")) return;
      gambarKonteks();
      if (!riwayat.length && halamanSapa !== idHalaman()) sapaan();      // pindah halaman: contoh ikut berganti
    }, 1500);
    if (!model.length) return layarSambung();
    if (pertanyaan) kirim(pertanyaan); else setTimeout(() => $("#masukanAi").focus(), 60);
  }
  let pantau = null;
  function tutup() {
    document.body.classList.remove("ai-buka");
    clearInterval(pantau);
    $("#panelAi").setAttribute("aria-hidden", "true");
    $("#bukaAi").classList.remove("aktif");
  }
  const terbuka = () => document.body.classList.contains("ai-buka");
  function baru() { $("#panelAi").classList.remove("mode-sambung"); riwayat = []; peranDipilih = false; peranAktif = peranUntukHalaman(); gambarPeran(); gambarKonteks(); $("#masukanAi").focus(); }

  function pasang() {
    $("#bukaAi").innerHTML = ik("ai");
    $("#bukaAi").hidden = false;
    $("#tutupAi").innerHTML = ik("tutup");
    $("#baruAi").innerHTML = ik("tambah");
    $("#sambungAi").innerHTML = ik("sambung");
    $("#sambungAi").onclick = () => ($("#panelAi").classList.contains("mode-sambung") && model.length ? keluarSambung() : layarSambung());
    $("#kirimAi").innerHTML = ik("kirim", 18);
    $("#ikonJudulAi").innerHTML = ik("ai", 18);
    $("#masukanAi").placeholder = t("Tanya ald, atau ketik / untuk memilih peran…");   // textarea dilewati penerjemah DOM
    $("#bukaAi").onclick = () => (terbuka() ? tutup() : buka());
    $("#tutupAi").onclick = tutup;
    $("#baruAi").onclick = baru;
    $("#modelAi").onchange = infoModel;
    $("#formAi").onsubmit = e => { e.preventDefault(); kirim($("#masukanAi").value); };
    const m = $("#masukanAi");
    m.addEventListener("input", () => { ukurMasukan(); saranTampil(); });
    m.addEventListener("keydown", e => {
      const s = $("#saranPerintah"), ada = s.classList.contains("tampil"), pilihan = [...s.querySelectorAll("[data-pilih]")];
      if (ada && (e.key === "ArrowDown" || e.key === "ArrowUp")) {
        e.preventDefault(); sorot = (sorot + (e.key === "ArrowDown" ? 1 : -1) + pilihan.length) % pilihan.length; saranTampil(); return;
      }
      if (ada && (e.key === "Enter" || e.key === "Tab")) { e.preventDefault(); terimaSaran(pilihan[sorot].dataset.pilih); return; }
      if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); kirim(m.value); }
      if (e.key === "Escape") { e.stopPropagation(); ada ? tutupSaran() : tutup(); }
    });
  }

  SPS.ai = {buka, tutup, sambungkan: () => buka().then(() => layarSambung()), alih: () => (terbuka() ? tutup() : buka()), tanya: q => buka(q)};
  SPS.siapAi = () => { if (SPS.bisa("Asisten AI")) pasang(); };
})();
