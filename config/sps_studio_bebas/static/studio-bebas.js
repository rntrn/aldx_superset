/* Studio Bebas — kanvas objek: seret, ubah ukuran, inspektur, template & tema. Semua teks pengguna ditulis lewat
   textContent (tidak pernah innerHTML), gambar hanya dari /studio/gambar/<id 32 hex>. */
"use strict";
(() => {
  const LEBAR = 900, TINGGI = 600;
  const $ = (s, el = document) => el.querySelector(s);
  const CSRF = document.body.dataset.csrf;
  const S = {awal: null, k: null, id: null, sel: null, kotor: false, urung: [], skala: 1, hitung: {}, usul: null};

  const api = async (url, data) => {
    const opsi = data === undefined ? {} : {method: "POST", body: JSON.stringify(data),
      headers: {"Content-Type": "application/json", "X-CSRFToken": CSRF}};
    const r = await fetch(url, opsi);
    const j = await r.json().catch(() => ({error: `Jawaban server tidak terbaca (${r.status})`}));
    if (!r.ok) throw new Error(j.error || `Error ${r.status}`);
    return j;
  };
  const el = (tag, kelas, teks, attr) => {
    const e = document.createElement(tag);
    if (kelas) e.className = kelas;
    if (teks != null) e.textContent = teks;
    if (attr) Object.entries(attr).forEach(([k, v]) => e.setAttribute(k, v));
    return e;
  };
  const svg = (tag, attr) => { const e = document.createElementNS("http://www.w3.org/2000/svg", tag); Object.entries(attr || {}).forEach(([k, v]) => e.setAttribute(k, v)); return e; };
  let notifT;
  const notif = (teks, galat) => {
    const n = $("#notif"); n.textContent = teks; n.className = "notif" + (galat ? " galat" : ""); n.style.display = "block";
    clearTimeout(notifT); notifT = setTimeout(() => { n.style.display = "none"; }, galat ? 7000 : 3500);
  };

  const kunciKustom = k => JSON.stringify(k || null);
  const tema = () => {
    const t = S.k.tema;
    if (t.suasana === "kustom") { const h = S.hitung[kunciKustom(t.kustom)]; if (h && h[t.varian]) return h[t.varian]; }
    return S.awal.tema[t.suasana in S.awal.tema ? t.suasana : "biru"][t.varian];
  };
  const simpanHitung = (kustom, hitung) => { if (kustom && hitung) S.hitung[kunciKustom(kustom)] = hitung; };

  /* ---------- Variabel hidup: token {nama} {porsi} {total} {tumbuh} {tempo} dari pilihan aktif ---------- */
  const vAktif = () => S.k.variabel.data[S.k.variabel.aktif] || null;
  const koma = n => String(n).replace(".", ",");
  function token(txt) {
    if (!txt || txt.indexOf("{") < 0) return txt || "";
    const d = vAktif(), semua = S.k.variabel.data, tertinggi = Math.max(...semua.map(x => x.tumbuh));
    const nilai = d ? {nama: d.n, porsi: koma(d.porsi), total: koma(d.total.toFixed(1)), tumbuh: koma(d.tumbuh),
      tempo: semua.length > 1 && d.tumbuh === tertinggi ? "Ini yang melaju paling cepat." : "Pertumbuhannya stabil."}
      : {nama: "—", porsi: "—", total: "—", tumbuh: "—", tempo: ""};
    return txt.replace(/\{(nama|porsi|total|tumbuh|tempo)\}/g, (_, k) => nilai[k]);
  }
  /* Klik kartu/peta/batang: ubah variabel. Ini tampilan (bukan suntingan): tanpa urungkan & tanpa tanda "belum disimpan". */
  function pilihVariabel(i) {
    if (!S.k.variabel.data[i] || S.k.variabel.aktif === i) return;
    S.k.variabel.aktif = i; gambar();
  }
  const tahan = e => { e.addEventListener("pointerdown", ev => ev.stopPropagation()); return e; };
  const tombolVar = (kelas, teks, i, attr) => {
    const b = el("button", kelas, teks, {type: "button", "aria-pressed": String(i === S.k.variabel.aktif), ...(attr || {})});
    b.addEventListener("click", ev => { ev.stopPropagation(); pilihVariabel(i); }); return tahan(b);
  };
  const objek = id => S.k.objek.find(o => o.id === id);
  const maksZ = () => S.k.objek.reduce((m, o) => Math.max(m, o.z), 0);
  const kunciId = () => { let i; do { i = "o" + Math.random().toString(36).slice(2, 8); } while (objek(i)); return i; };

  /* ---------- Riwayat (urungkan) & status ---------- */
  const potret = () => JSON.stringify(S.k);
  const catatUrung = () => { S.urung.push(potret()); if (S.urung.length > 60) S.urung.shift(); };
  const tandaiKotor = () => { S.kotor = true; $("#status").textContent = "Belum disimpan"; };
  const ubah = fungsi => { catatUrung(); fungsi(); tandaiKotor(); gambar(); };
  const urungkan = () => {
    const p = S.urung.pop(); if (!p) return;
    S.k = JSON.parse(p); if (!objek(S.sel)) S.sel = null; tandaiKotor(); gambar();
  };

  /* ---------- Gambar kanvas ---------- */
  function gaya(o, t) {
    const sk = S.skala, p = t.piksel;
    const e = o.elemen;
    Object.assign(e.style, {left: o.x * sk + "px", top: o.y * sk + "px", width: o.w * sk + "px", height: o.h * sk + "px", zIndex: o.z});
    const polos = o.jenis === "teks" || o.jenis === "gambar";
    e.style.padding = polos ? "0" : 12 * sk + "px " + 14 * sk + "px";
    e.style.borderRadius = (p ? 6 : 14) * sk + "px";
    e.style.background = polos ? "transparent" : t.kartu;
    e.style.border = polos ? "0" : p ? `2px solid ${t.a1}` : `1px solid ${t.garis}`;
    e.style.boxShadow = polos ? "none" : p ? `4px 4px 0 ${t.a2}` : "0 2px 10px rgba(0,0,0,.08)";
    e.style.color = t.teks;
    e.style.fontFamily = `'${t.huruf}',Inter,sans-serif`;
    e.style.fontSize = 13 * sk + "px";
  }

  const HURUF_DASAR = {kpi: 30};
  function isi(o, t) {
    const e = o.elemen, sk = S.skala, mata = (txt) => { const m = el("div", "mata", txt); m.style.color = t.a1; m.style.fontSize = 11 * sk + "px"; return m; };
    const redup = txt => { const m = el("div", "redup", txt); m.style.color = t.redup; m.style.fontSize = 12 * sk + "px"; return m; };
    const J = token(o.judul), N = token(o.nilai), K = token(o.ket), TX = token(o.teks), V = S.k.variabel, ikat = !!o.ikat && V.data.length > 0;
    const sig = JSON.stringify([o.jenis, J, N, K, TX, o.peran, o.bentuk, o.chart_id, o.pilihan, o.aktif, o.gambar, o.alt, (o.jenis === "kpi" || o.jenis === "teks") ? o.h : 0, sk, t.nama, t.a1, t.bg,
      ikat ? [V.aktif, V.data] : 0]);
    const endIsi = () => penanda(o, t);
    e.querySelectorAll(".label,.pegangan").forEach(x => x.remove());
    if (e._sig !== sig) {
    e._sig = sig;
    e.replaceChildren();
    if (o.jenis === "teks") {
      const judul = o.peran === "judul";
      const d = el("div", "teks", TX || "(teks kosong)");
      d.style.fontSize = (judul ? Math.max(18, Math.min(46, o.h * 0.5)) : 16) * sk + "px";
      d.style.fontWeight = judul ? "700" : "400";
      d.style.letterSpacing = judul ? "-.01em" : "0";
      if (t.piksel && judul) d.style.textTransform = "uppercase";
      d.style.color = t.teks; e.append(d);
    } else if (o.jenis === "kpi") {
      e.append(mata(J || "Judul"));
      const b = el("div", "besar", N || "—"); b.style.fontSize = Math.min(HURUF_DASAR.kpi, Math.max(16, o.h * 0.38)) * sk + "px"; b.style.margin = 4 * sk + "px 0 2px"; e.append(b);
      e.append(redup(K));
    } else if (o.jenis === "chart" || o.jenis === "peta") {
      e.append(mata(J || (o.jenis === "peta" ? "Peta" : "Chart")));
      if (o.chart_id) {
        const f = el("iframe", "", null, {title: J || "Chart", loading: "lazy", sandbox: "allow-scripts allow-same-origin",
          src: `/explore/?slice_id=${encodeURIComponent(o.chart_id)}&standalone=1`});
        f.style.marginTop = 6 * sk + "px"; e.append(f);
      } else if (o.jenis === "peta" && ikat) {
        const w = el("div", "petak"), n = V.data.length, kol = Math.ceil(Math.sqrt(n));
        const pos = n <= 5 ? [[4, 8, 30, 46], [28, 62, 38, 22], [38, 6, 28, 46], [70, 14, 26, 44], [72, 66, 24, 26]]
          : V.data.map((_, i) => [(i % kol) * 100 / kol + 1, Math.floor(i / kol) * 100 / Math.ceil(n / kol) + 1, 100 / kol - 2, 100 / Math.ceil(n / kol) - 2]);
        V.data.forEach((d, i) => { const on = i === V.aktif;
          const b = tombolVar("petak-wilayah", `${d.n} ${koma(d.porsi)}%`, i, {title: `Pilih ${d.n}`});
          Object.assign(b.style, {left: pos[i][0] + "%", top: pos[i][1] + "%", width: pos[i][2] + "%", height: pos[i][3] + "%",
            borderRadius: ["60% 30% 55% 40%", "40% 60% 30% 70%", "50% 40% 60% 30%", "30% 60% 40% 55%", "55% 45% 60% 35%"][i % 5],
            border: `2px solid ${on ? t.teks : "transparent"}`, background: on ? t.a1 : t.a2, opacity: on ? 1 : 0.55, color: on ? t.di1 : t.di2, fontSize: 12 * sk + "px"}); w.append(b); });
        e.append(w);
        e.append(redup("Klik wilayah untuk mengubah variabel. Data contoh."));
      } else if (o.jenis === "peta") {
        const w = el("div", "petak"), pos = [[4, 8, 30, 46], [28, 62, 38, 22], [38, 6, 28, 46], [70, 14, 26, 44], [72, 66, 24, 26]];
        pos.forEach((p, i) => { const s = el("span", "", ["Jawa", "Sumatera", "Kalimantan", "Sulawesi", "Timur"][i]);
          Object.assign(s.style, {left: p[0] + "%", top: p[1] + "%", width: p[2] + "%", height: p[3] + "%", borderRadius: ["60% 30% 55% 40%", "40% 60% 30% 70%", "50% 40% 60% 30%", "30% 60% 40% 55%", "55% 45% 60% 35%"][i],
            background: i === 0 ? t.a1 : t.a2, opacity: i === 0 ? 1 : 0.55}); w.append(s); });
        e.append(w);
        e.append(redup("Contoh. Pilih chart peta di inspektur."));
      } else {
        if (ikat && o.bentuk === "batang") {
          const w = el("div", "batangvar"), mak = Math.max(...V.data.map(d => d.porsi), 1);
          V.data.forEach((d, i) => { const on = i === V.aktif;
            const b = tombolVar("baris-var", null, i, {title: `Pilih ${d.n}`}); b.style.fontSize = 11 * sk + "px"; b.style.color = on ? t.teks : t.redup;
            const nm = el("span", "", d.n); nm.style.fontWeight = on ? "700" : "500";
            const bar = el("span", "lajur"); const isi2 = el("i"); Object.assign(isi2.style, {width: d.porsi / mak * 100 + "%", background: on ? t.a1 : t.a2, opacity: on ? 1 : 0.55}); bar.append(isi2);
            b.append(nm, bar, el("span", "", koma(d.porsi) + "%")); w.append(b); });
          e.append(w); e.append(redup("Klik batang untuk mengubah variabel. Data contoh.")); return endIsi();
        }
        const sv = svg("svg", {viewBox: "0 0 300 120", preserveAspectRatio: "none", role: "img", "aria-label": o.judul || "Chart contoh"});
        sv.style.cssText = `flex:1;width:100%;min-height:0;margin-top:${6 * sk}px`;
        if (o.bentuk === "batang") {
          [90, 60, 75, 40, 55, 30].forEach((v, i) => sv.append(svg("rect", {x: 8 + i * 48, y: 118 - v, width: 34, height: v, rx: 4, fill: i % 2 ? t.a2 : t.a1, "fill-opacity": 0.9})));
        } else {
          const seri = ikat && vAktif() && vAktif().seri.length > 1 ? vAktif().seri : [30, 34, 33, 40, 44, 48], mk = Math.max(...seri, 1);
          const pts = seri.map((v, i) => `${(i * 300 / (seri.length - 1)).toFixed(0)},${(112 - v / mk * 96).toFixed(0)}`).join(" ");
          sv.append(svg("polygon", {points: `0,120 ${pts} 300,120`, fill: t.a1, "fill-opacity": 0.18}));
          sv.append(svg("polyline", {points: pts, fill: "none", stroke: t.a1, "stroke-width": 3, "vector-effect": "non-scaling-stroke"}));
        }
        e.append(sv); e.append(redup("Contoh. Pilih chart di inspektur."));
      }
    } else if (o.jenis === "filter") {
      e.append(mata(J || "Filter"));
      if (ikat) {
        const w = el("div", "kartuvar"), ring = Math.max(34, Math.min(68, o.h * 0.5)) * sk;
        V.data.forEach((d, i) => { const on = i === V.aktif;
          const b = tombolVar("kartu-var", null, i, {title: `Pilih ${d.n}`}); b.style.fontSize = 11 * sk + "px"; b.style.color = t.teks;
          const r = el("span", "ring"); Object.assign(r.style, {width: ring + "px", height: ring + "px", opacity: on ? 1 : 0.65,
            background: `conic-gradient(${on ? t.a1 : t.a2} ${Math.min(100, d.porsi * 2)}%, ${t.garis} 0)`});
          const dalam = el("span", "dalam", koma(d.porsi) + "%"); Object.assign(dalam.style, {width: ring * 0.8 + "px", height: ring * 0.8 + "px", background: t.kartu, color: t.teks, fontSize: 12 * sk + "px"}); r.append(dalam);
          const nm = el("span", "", d.n); nm.style.fontWeight = on ? "700" : "500"; b.append(r, nm); w.append(b); });
        e.append(w); return endIsi();
      }
      const w = el("div", "tabel");
      (o.pilihan.length ? o.pilihan : ["(belum ada pilihan)"]).forEach((p, i) => {
        const c = el("button", "chip", p, {type: "button", "aria-pressed": String(i === o.aktif)});
        const on = i === o.aktif;
        Object.assign(c.style, {borderColor: on ? t.a1 : t.garis, background: on ? t.a1 : "transparent", color: on ? t.di1 : t.teks, fontFamily: "inherit", fontSize: 12 * sk + "px", fontWeight: on ? "700" : "500"});
        c.addEventListener("click", ev => { ev.stopPropagation(); if (o.pilihan.length) ubah(() => { o.aktif = i; S.sel = o.id; }); });
        c.addEventListener("pointerdown", ev => ev.stopPropagation());
        w.append(c);
      });
      e.append(w);
    } else if (o.jenis === "gambar") {
      if (o.gambar) { const im = el("img", "", null, {alt: o.alt || "", src: `/studio/gambar/${o.gambar}`, draggable: "false"}); e.append(im); }
      else { const k = el("div", "kosong", "Gambar: pilih berkas di inspektur"); k.style.borderColor = t.a1; k.style.color = t.redup; e.append(k); }
    }
    }
    penanda(o, t);
  }
  function penanda(o, t) {
    if (S.sel !== o.id) return;
    const e = o.elemen, lb = el("span", "label", S.awal.jenis[o.jenis].toUpperCase()); lb.style.background = t.a1; lb.style.color = t.di1; e.append(lb);
    const pg = el("span", "pegangan"); pg.style.background = t.a1; pg.style.boxShadow = `0 0 0 1px ${t.di1}`; pg.dataset.ubah = "1"; e.append(pg);
  }

  function gambar() {
    const p = $("#panggung"), t = tema();
    S.skala = (p.clientWidth || p.parentElement.clientWidth || LEBAR) / LEBAR;      // bingkai yang masih tersembunyi: lebar 0 -> jangan runtuhkan objek
    p.style.background = t.bg;
    const ada = new Map([...p.children].map(c => [c.dataset.id, c]));
    S.k.objek.forEach(o => { o.elemen = ada.get(o.id) || el("div", "ob", null, {"data-id": o.id, tabindex: "0", role: "group"}); ada.delete(o.id);
      o.elemen.classList.toggle("pilihan", S.sel === o.id); o.elemen.style.setProperty("--a1", t.a1);
      o.elemen.setAttribute("aria-label", `${S.awal.jenis[o.jenis]}${o.judul ? ": " + token(o.judul) : ""}`);
      gaya(o, t); isi(o, t); if (o.elemen.parentNode !== p) p.append(o.elemen); });
    ada.forEach(c => c.remove());
    $("#nama").value = S.k.nama;
    $("#infoTema").textContent = `${t.nama} · huruf ${t.huruf}`;
    ["#daftarTemplat", "#daftarSuasana", "#daftarVarian"].forEach(() => {});
    document.querySelectorAll("#daftarTemplat .pilih").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.k === S.k.templat)));
    tulisVar();
    document.querySelectorAll("#daftarSuasana .pilih").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.k === S.k.tema.suasana)));
    document.querySelectorAll("#daftarVarian .pilih").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.k === S.k.tema.varian)));
    inspektur();
  }

  /* ---------- Seret & ubah ukuran ---------- */
  let seret = null;
  const MIN = {teks: [60, 30], kpi: [90, 60], chart: [120, 80], peta: [120, 80], filter: [100, 50], gambar: [40, 40]};
  function mulaiSeret(ev) {
    const eo = ev.target.closest(".ob"); if (!eo || ev.button > 0) return;
    const o = objek(eo.dataset.id); if (!o) return;
    const ubahUkuran = !!ev.target.closest("[data-ubah]");
    if (S.sel !== o.id) { S.sel = o.id; gambar(); }
    seret = {id: o.id, ubahUkuran, sx: ev.clientX, sy: ev.clientY, ox: o.x, oy: o.y, ow: o.w, oh: o.h, gerak: false, awal: potret()};
    $("#panggung").setPointerCapture?.(ev.pointerId);
    ev.preventDefault();
  }
  function geserSeret(ev) {
    if (!seret) return;
    const o = objek(seret.id), dx = (ev.clientX - seret.sx) / S.skala, dy = (ev.clientY - seret.sy) / S.skala;
    if (!seret.gerak && Math.abs(dx) + Math.abs(dy) < 3 / S.skala) return;
    seret.gerak = true;
    if (seret.ubahUkuran) { const [mw, mh] = MIN[o.jenis]; o.w = Math.max(mw, Math.round(seret.ow + dx)); o.h = Math.max(mh, Math.round(seret.oh + dy)); }
    else { o.x = Math.max(0, Math.round(seret.ox + dx)); o.y = Math.max(0, Math.round(seret.oy + dy)); }
    gaya(o, tema()); if (seret.ubahUkuran) isi(o, tema()); o.elemen.classList.add("geser");
  }
  function akhiriSeret() {
    if (!seret) return;
    const o = objek(seret.id);
    if (seret.gerak) { S.urung.push(seret.awal); tandaiKotor(); }
    if (o && o.elemen) o.elemen.classList.remove("geser");
    seret = null; if (o) { inspektur(); }
  }

  /* ---------- Inspektur ---------- */
  const kolom = (label, input, id) => { const l = el("label", "", label, {for: id}); return [l, input]; };
  const masukan = (tipe, nilai, id, pada, attr) => { const i = el("input", "", null, {type: tipe, id, ...(attr || {})}); i.value = nilai; i.addEventListener("change", () => pada(i.value)); return i; };
  function inspektur() {
    const w = $("#inspektur"), o = objek(S.sel);
    w.replaceChildren();
    if (!o) { w.append(el("p", "ket", "Klik objek di kanvas, lalu seret untuk memindahkan. Tanpa grid kaku: letakkan di mana saja.")); return; }
    w.append(el("div", "", S.awal.jenis[o.jenis], {style: "font-weight:700;margin-bottom:4px"}));
    const sunting = (kunci, ubahNilai) => v => ubah(() => { o[kunci] = ubahNilai ? ubahNilai(v) : v; });
    const teksField = (label, kunci, maks) => w.append(...kolom(label, masukan("text", o[kunci] || "", "f-" + kunci, sunting(kunci), {maxlength: maks}), "f-" + kunci));
    if (o.jenis === "teks") {
      const ta = el("textarea", "", null, {id: "f-teks", rows: "4", maxlength: "2000"}); ta.value = o.teks; ta.addEventListener("change", () => ubah(() => { o.teks = ta.value; }));
      w.append(...kolom("Isi teks", ta, "f-teks"));
      const sel = el("select", "", null, {id: "f-peran"}); [["judul", "Judul (besar)"], ["isi", "Isi (biasa)"]].forEach(([v, n]) => sel.append(new Option(n, v, false, o.peran === v)));
      sel.addEventListener("change", () => ubah(() => { o.peran = sel.value; })); w.append(...kolom("Gaya", sel, "f-peran"));
    }
    const ikatField = () => { const l = el("label", "", null, {for: "f-ikat"}); const cb = el("input", "", null, {type: "checkbox", id: "f-ikat"}); cb.checked = !!o.ikat;
      cb.addEventListener("change", () => ubah(() => { o.ikat = cb.checked; })); l.append(cb, " Ikat ke variabel hidup (klik mengubah variabel)"); w.append(l); };
    if (o.jenis === "kpi") { teksField("Judul", "judul", 80); teksField("Angka", "nilai", 40); teksField("Keterangan", "ket", 120); }
    if (o.jenis === "chart" || o.jenis === "peta") {
      teksField("Judul", "judul", 80);
      ikatField();
      if (o.jenis === "chart") {
        const b = el("select", "", null, {id: "f-bentuk"}); [["garis", "Garis (contoh)"], ["batang", "Batang (contoh)"]].forEach(([v, n]) => b.append(new Option(n, v, false, o.bentuk === v)));
        b.addEventListener("change", () => ubah(() => { o.bentuk = b.value; })); w.append(...kolom("Bentuk contoh", b, "f-bentuk"));
      }
      const c = el("select", "", null, {id: "f-chart"}); c.append(new Option("Contoh (tanpa data)", "0", false, !o.chart_id));
      S.awal.chart.forEach(x => c.append(new Option(x.judul, String(x.id), false, x.id === o.chart_id)));
      c.addEventListener("change", () => ubah(() => { o.chart_id = parseInt(c.value, 10) || 0; })); w.append(...kolom("Chart dari Studio Visual", c, "f-chart"));
    }
    if (o.jenis === "filter") {
      teksField("Judul", "judul", 80);
      ikatField();
      const ta = el("textarea", "", null, {id: "f-pilihan", rows: "5"}); ta.value = o.pilihan.join("\n");
      ta.addEventListener("change", () => ubah(() => { o.pilihan = ta.value.split("\n").map(s => s.trim()).filter(Boolean).slice(0, 12); o.aktif = Math.min(o.aktif, Math.max(o.pilihan.length - 1, 0)); }));
      w.append(...kolom("Pilihan (satu per baris)", ta, "f-pilihan"));
    }
    if (o.jenis === "gambar") {
      const f = el("input", "", null, {type: "file", id: "f-berkas", accept: "image/png,image/jpeg,image/webp,image/gif"});
      f.addEventListener("change", () => unggah(o, f.files[0])); w.append(...kolom("Berkas gambar (PNG/JPEG/WebP/GIF, maks 3 MB)", f, "f-berkas"));
      teksField("Teks pengganti (aksesibilitas)", "alt", 120);
    }
    const d = el("div", "dua");
    [["x", "Kiri (X)"], ["y", "Atas (Y)"], ["w", "Lebar"], ["h", "Tinggi"]].forEach(([k, n]) => {
      const box = el("div"); const [l, i] = kolom(n, masukan("number", o[k], "f-" + k, v => ubah(() => {
        const [mw, mh] = MIN[o.jenis]; let n2 = Math.round(Number(v)) || 0; o[k] = k === "w" ? Math.max(mw, n2) : k === "h" ? Math.max(mh, n2) : Math.max(0, n2); })), "f-" + k); i.step = "1"; box.append(l, i); d.append(box); });
    w.append(d);
    const tb = el("div", "tombol");
    [["Ke depan", () => ubah(() => { o.z = maksZ() + 1; })], ["Ke belakang", () => ubah(() => { S.k.objek.forEach(x => { x.z += 1; }); o.z = 0; })],
     ["Gandakan", () => ubah(() => { const n = {...o, id: kunciId(), x: o.x + 20, y: o.y + 20, z: maksZ() + 1}; delete n.elemen; S.k.objek.push(n); S.sel = n.id; })]]
      .forEach(([n, f]) => { const b = el("button", "mini", n, {type: "button"}); b.addEventListener("click", f); tb.append(b); });
    const h = el("button", "mini bahaya", "Hapus objek", {type: "button", id: "hapusObjek"}); h.addEventListener("click", hapusTerpilih); tb.append(h);
    w.append(tb);
  }
  const hapusTerpilih = () => { if (S.sel) ubah(() => { S.k.objek = S.k.objek.filter(o => o.id !== S.sel); S.sel = null; }); };

  function unggah(o, berkas) {
    if (!berkas) return;
    const r = new FileReader();
    r.onload = async () => {
      try { const j = await api("/studio/api/gambar", {data: r.result}); ubah(() => { o.gambar = j.id; }); notif("Gambar terpasang."); }
      catch (e) { notif(e.message, true); }
    };
    r.readAsDataURL(berkas);
  }

  /* ---------- Variabel hidup: panel data ---------- */
  function tulisVar() {
    const V = S.k.variabel, d = vAktif();
    $("#infoVar").textContent = V.data.length ? `${V.label} aktif: ${d ? d.n : "—"} (data contoh; ganti dengan data Anda).` : "Belum ada data variabel. Isi di bawah, atau pilih template.";
    const ta = $("#dataVar");
    if (document.activeElement !== ta) ta.value = V.data.map(x => `${x.n}; ${koma(x.porsi)}; ${koma(x.total)}; ${koma(x.tumbuh)}; ${x.seri.map(koma).join(" ")}`).join("\n");
  }
  function terapkanVar() {
    const angka = t => { const n = Number(String(t).trim().replace(",", ".")); return Number.isFinite(n) ? n : null; };
    const baris = $("#dataVar").value.split("\n").map(b => b.trim()).filter(Boolean);
    if (baris.length > 12) return notif("Maksimal 12 pilihan.", true);
    const data = [];
    for (const [i, b] of baris.entries()) {
      const p = b.split(";").map(x => x.trim());
      const seri = (p[4] || "").split(/\s+/).filter(Boolean).map(angka);
      const v = [p[1], p[2], p[3]].map(angka);
      if (!p[0] || v.includes(null) || seri.includes(null)) return notif(`Baris ${i + 1} tidak terbaca. Format: nama; porsi; total; tumbuh; seri.`, true);
      data.push({n: p[0].slice(0, 40), porsi: v[0], total: v[1], tumbuh: v[2], seri});
    }
    ubah(() => { S.k.variabel.data = data; S.k.variabel.aktif = Math.min(S.k.variabel.aktif, Math.max(data.length - 1, 0)); });
    notif(`${data.length} pilihan variabel dipasang.`);
  }

  /* ---------- AI Direktur Kreatif ---------- */
  const warnaKecil = (t) => { const w = el("div", "sw"); [t.bg, t.kartu, t.a1, t.a2, t.teks].forEach(c => { const i = el("i"); i.style.background = c; i.title = c; w.append(i); }); return w; };
  async function mintaUsulan() {
    const cerita = $("#cerita").value.trim();
    if (!cerita) return notif("Tulis dulu suasana atau cerita yang diinginkan.", true);
    const ids = [...new Set(S.k.objek.filter(o => o.chart_id).map(o => o.chart_id))];
    $("#minta").disabled = true; $("#infoDirektur").textContent = "Menyusun usulan…";
    try {
      S.usul = await api("/studio-bebas/api/direktur", {cerita, chart_ids: ids, cepat: true}); tampilUsulan();
      const cepat = S.usul;
      try {
        const ai = await api("/studio-bebas/api/direktur", {cerita, chart_ids: ids});
        if (S.usul !== cepat) return;                                     // kanvas lain sudah dimuat: abaikan
        if (ai.mode === "ai") { S.usul = ai; tampilUsulan(); }
        else $("#infoDirektur").textContent = "AI belum memberi usulan; usulan cepat di bawah tetap bisa dipakai.";
      } catch (e) { if (S.usul === cepat) $("#infoDirektur").textContent = "AI belum menjawab; usulan cepat di bawah tetap bisa dipakai."; }
    }
    catch (e) { S.usul = null; $("#usulan").replaceChildren(); $("#infoDirektur").textContent = ""; notif(e.message, true); }
    finally { $("#minta").disabled = false; }
  }
  function tampilUsulan() {
    const u = S.usul, w = $("#usulan"); w.replaceChildren();
    if (!u) return;
    $("#infoDirektur").textContent = (u.mode === "ai" ? `Usulan AI (${u.model}). ` : "") + u.catatan;
    const kepala = el("div", "usul"); kepala.append(el("b", "", `${u.nama} · huruf ${u.huruf}`), el("p", "ket", `Judul: “${u.headline}”`));
    if (u.alasan) kepala.append(el("p", "ket", u.alasan));
    if (u.kolom.length) kepala.append(el("p", "ket", `Kolom dataset yang cocok: ${u.kolom.join(", ")}`));
    if (u.kolom_ditolak.length) kepala.append(el("p", "ket", `Dibuang karena tidak ada di dataset: ${u.kolom_ditolak.join(", ")}`));
    w.append(kepala);
    ["gelap", "terang", "kontras"].forEach(v => { const t = u.varian[v], k = el("div", "usul", null, {"data-varian": v});
      k.append(el("b", "", v[0].toUpperCase() + v.slice(1) + (u.disarankan === v ? " (disarankan)" : "")), warnaKecil(t), el("p", "ket", `Kontras teks terendah ${String(t.kontras_min).replace(".", ",")}:1 (batas 4,5:1)`));
      const b = el("button", "mini", "Pakai varian ini", {type: "button"}); b.addEventListener("click", () => pakaiUsulan(v)); k.append(b); w.append(k); });
  }
  function pakaiUsulan(v) {
    const u = S.usul; if (!u) return;
    const judul = S.k.objek.find(o => o.jenis === "teks" && o.peran === "judul");
    ubah(() => {
      simpanHitung(u.kustom, u.varian);
      S.k.tema = u.kustom ? {suasana: "kustom", varian: v, kustom: u.kustom} : {suasana: u.suasana, varian: v};
      if (judul) judul.teks = u.headline + (judul.teks.includes("{nama}") ? " · {nama}" : "");
    });
    notif(judul ? "Tema & judul dipasang. Urungkan bila kurang pas." : "Tema dipasang (kanvas tanpa objek Judul, jadi judul tidak diganti).");
  }

  /* ---------- Tindakan ---------- */
  function muat(k, id, hitung) { simpanHitung(k.tema.kustom, hitung); S.usul = null; S.k = k; S.id = id || null; S.sel = null; S.urung = []; S.kotor = false; $("#status").textContent = id ? "Tersimpan" : ""; gambar(); }
  async function pakaiTemplat(kunci) {
    if (S.kotor && S.k.objek.length && !confirm("Ganti isi kanvas dengan template ini? Perubahan yang belum disimpan akan hilang.")) return;
    try { const j = await api(`/studio-bebas/api/templat/${kunci}`); const nama = S.k.nama; muat(j.kanvas, S.id, j.hitung); if (S.id || nama !== "Kanvas tanpa judul") S.k.nama = nama; tandaiKotor(); gambar(); }
    catch (e) { notif(e.message, true); }
  }
  function tambah(jenis) {
    const dasar = {teks: {w: 420, h: 70, teks: "Tulis teks di sini", peran: "isi"}, kpi: {w: 240, h: 92, judul: "Penjualan", nilai: "Rp 0", ket: "keterangan"},
      chart: {w: 360, h: 220, judul: "Chart", bentuk: "garis", chart_id: 0}, peta: {w: 400, h: 300, judul: "Peta", chart_id: 0},
      filter: {w: 360, h: 80, judul: "Filter", pilihan: ["Semua", "Pilihan 1", "Pilihan 2"], aktif: 0}, gambar: {w: 200, h: 140, gambar: "", alt: ""}}[jenis];
    ubah(() => { const n = S.k.objek.length * 14 % 120; S.k.objek.push({id: kunciId(), jenis, x: 40 + n, y: 40 + n, z: maksZ() + 1, ...dasar}); S.sel = S.k.objek[S.k.objek.length - 1].id; });
  }
  async function simpan() {
    S.k.nama = $("#nama").value.trim() || "Kanvas tanpa judul";
    const kirim = {...S.k, objek: S.k.objek.map(({elemen, ...o}) => o)};
    try {
      const j = await api("/studio-bebas/api/kanvas", {kanvas: kirim, id: S.id});
      S.id = j.id; S.kotor = false; $("#status").textContent = "Tersimpan"; notif("Kanvas tersimpan."); await segarkanDaftar(); $("#buka").value = String(S.id);
      history.replaceState(null, "", `?kanvas=${S.id}`);
    } catch (e) { notif(e.message, true); }
  }
  async function jadikanDashboard() {
    const kirim = {...S.k, objek: S.k.objek.map(({elemen, ...o}) => o)};
    S.k.nama = $("#nama").value.trim() || S.k.nama;
    if (S.dashId && !confirm("Kanvas ini dibuka dari dashboard #" + S.dashId + ".\nOK = timpa dashboard itu (tata letak bisa sedikit berubah).\nBatal = buat dashboard BARU.")) S.dashId = null;
    try {
      const j = await api("/studio-bebas/api/jadikan-dashboard", {kanvas: {...kirim, nama: S.k.nama}, dashboard_id: S.dashId || null});
      S.dashId = j.id;
      const cat = (j.catatan || []).length ? " Tidak ikut: " + j.catatan.join("; ") : "";
      notif(`Dashboard “${j.judul}” dibuat.${cat}`);
      const a = el("a", "", " Buka dashboard", {href: j.url, target: "_top"}); $("#notif").append(a);
    } catch (e) { notif(e.message, true); }
  }
  async function bukaDashboard(id) {
    try {
      const j = await api(`/studio-bebas/api/dari-dashboard/${id}`);
      muat(j.kanvas || j, null, {}); S.dashId = Number(id); tandaiKotor();
      if (j.catatan && j.catatan.length) notif("Tidak ikut: " + j.catatan.join("; "));
    } catch (e) { notif(e.message, true); }
  }
  async function daftarDashboard() {
    try { const d = await api("/studio/api/dashboard"), s = $("#bukaDash");
      d.forEach(x => s.append(new Option(x.judul, String(x.id)))); } catch (e) { /* tanpa izin: daftar kosong */ }
  }
  async function segarkanDaftar() {
    const d = await api("/studio-bebas/api/kanvas"), s = $("#buka");
    s.replaceChildren(new Option("Buka kanvas tersimpan…", ""));
    d.forEach(k => s.append(new Option(k.nama + (k.pemilik !== S.awal.user ? ` (${k.pemilik})` : ""), String(k.id))));
  }
  async function bukaId(id) {
    try { const j = await api(`/studio-bebas/api/kanvas/${id}`); muat(j.kanvas, j.id, j.hitung); $("#buka").value = String(j.id); }
    catch (e) { notif(e.message, true); }
  }

  /* ---------- Mulai ---------- */
  async function mulai() {
    S.awal = await api("/studio-bebas/api/awal");
    const warna = {biru: "#3b5bdb", senja: "#c8553d", samudra: "#38bdf8", arkade: "#ffcc29", hutan: "#4ade80", mawar: "#f472b6"};
    Object.entries(S.awal.templat).forEach(([k, v]) => { const b = el("button", "pilih", null, {type: "button", "data-k": k, "aria-pressed": "false", title: v.ket});
      const i = el("i"); i.style.background = warna[v.suasana]; b.append(i, el("span", "", v.nama)); b.addEventListener("click", () => pakaiTemplat(k)); $("#daftarTemplat").append(b); });
    Object.keys(S.awal.tema).forEach(k => { const b = el("button", "pilih", null, {type: "button", "data-k": k, "aria-pressed": "false"});
      const i = el("i"); i.style.background = S.awal.tema[k].terang.a1; b.append(i, el("span", "", S.awal.tema[k].terang.nama.split(" · ")[0]));
      b.addEventListener("click", () => ubah(() => { S.k.tema = {suasana: k, varian: S.k.tema.varian}; })); $("#daftarSuasana").append(b); });
    ["terang", "gelap", "kontras"].forEach(v => { const b = el("button", "pilih", v[0].toUpperCase() + v.slice(1), {type: "button", "data-k": v, "aria-pressed": "false"});
      b.addEventListener("click", () => ubah(() => { S.k.tema.varian = v; })); $("#daftarVarian").append(b); });
    Object.entries(S.awal.jenis).forEach(([k, n]) => { const b = el("button", "mini", "+ " + n, {type: "button", "data-jenis": k}); b.addEventListener("click", () => tambah(k)); $("#daftarTambah").append(b); });
    $("#simpan").disabled = !S.awal.izin.simpan;
    if (!S.awal.izin.simpan) $("#simpan").title = "Menyimpan butuh izin membuat dashboard";
    await segarkanDaftar();
    const p = $("#panggung");
    p.addEventListener("pointerdown", mulaiSeret); p.addEventListener("pointermove", geserSeret);
    p.addEventListener("pointerup", akhiriSeret); p.addEventListener("pointercancel", akhiriSeret);
    p.addEventListener("pointerdown", ev => { if (ev.target === p) { S.sel = null; gambar(); } });
    p.addEventListener("keydown", ev => {
      const o = objek(S.sel); if (!o || /INPUT|TEXTAREA|SELECT/.test(ev.target.tagName)) return;
      const j = ev.shiftKey ? 20 : 4, g = {ArrowLeft: [-j, 0], ArrowRight: [j, 0], ArrowUp: [0, -j], ArrowDown: [0, j]}[ev.key];
      if (g) { ev.preventDefault(); ubah(() => { o.x = Math.max(0, o.x + g[0]); o.y = Math.max(0, o.y + g[1]); }); objek(S.sel).elemen.focus(); }
      else if (ev.key === "Delete" || ev.key === "Backspace") { ev.preventDefault(); hapusTerpilih(); }
    });
    p.addEventListener("focusin", ev => { const eo = ev.target.closest(".ob"); if (eo && S.sel !== eo.dataset.id) { S.sel = eo.dataset.id; gambar(); objek(S.sel).elemen.focus(); } });
    document.addEventListener("keydown", ev => { if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "z" && !/INPUT|TEXTAREA/.test(ev.target.tagName)) { ev.preventDefault(); urungkan(); } });
    $("#minta").addEventListener("click", mintaUsulan); $("#urungTema").addEventListener("click", urungkan);
    $("#terapkanVar").addEventListener("click", terapkanVar);
    [["Laut yang tenang", "Penjualan hasil laut: tenang seperti laut, dari pantai Jawa sampai Timur."], ["Kopi hangat", "Cerita kopi nusantara: dari Jawa yang hangat sampai Timur."], ["Laporan resmi", "Laporan keuangan resmi triwulan: stabil di Jawa, naik di Timur."]]
      .forEach(([n, t]) => { const b = el("button", "mini", n, {type: "button"}); b.addEventListener("click", () => { $("#cerita").value = t; }); $("#contohCerita").append(b); });
    $("#jadiDash").addEventListener("click", jadikanDashboard);
    $("#bukaDash").addEventListener("change", ev => { if (ev.target.value) { if (S.kotor && !confirm("Buka dashboard di kanvas? Perubahan yang belum disimpan akan hilang.")) { ev.target.value = ""; return; } bukaDashboard(ev.target.value); ev.target.value = ""; } });
    daftarDashboard();
    $("#simpan").addEventListener("click", simpan); $("#batal").addEventListener("click", urungkan);
    $("#nama").addEventListener("change", () => ubah(() => { S.k.nama = $("#nama").value.trim() || "Kanvas tanpa judul"; }));
    $("#buka").addEventListener("change", ev => { if (ev.target.value) { if (S.kotor && !confirm("Buka kanvas lain? Perubahan yang belum disimpan akan hilang.")) { ev.target.value = S.id || ""; return; } bukaId(ev.target.value); } });
    let lebarTerakhir = 0;       // ukuran panggung berubah (jendela, panel, atau bingkai cangkang baru tampil): gambar ulang
    new ResizeObserver(() => { const w = p.clientWidth; if (w && w !== lebarTerakhir && S.k) { lebarTerakhir = w; gambar(); } }).observe(p);
    window.addEventListener("beforeunload", ev => { if (S.kotor) { ev.preventDefault(); ev.returnValue = ""; } });
    const dari = new URLSearchParams(location.search).get("kanvas");
    if (dari && /^\d+$/.test(dari)) await bukaId(dari);
    else { const j = await api("/studio-bebas/api/templat/laporan"); muat(j.kanvas, null, j.hitung); }
    window.StudioBebas = {S, objek};     // untuk uji otomatis
    window.SPS_KONTEKS = () => {         // dibaca panel Asisten AI
      if (!S.k) return "";
      const uraian = o => `${o.jenis}${o.judul || o.teks ? ": " + token(o.judul || o.teks).slice(0, 80) : ""}`;
      const pilih = S.sel && objek(S.sel);
      return `Kanvas "${S.k.nama}" berisi ${S.k.objek.length} objek: ${S.k.objek.slice(0, 20).map(uraian).join("; ")}.` +
        (pilih ? ` Objek terpilih: ${uraian(pilih)}.` : "");
    };
  }
  mulai().catch(e => notif(e.message, true));
})();
