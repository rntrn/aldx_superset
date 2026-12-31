// Mode Halus (/mulus/<dashboard>): chart tidak pernah dikosongkan saat disaring; data bergerak dari nilai lama
// ke nilai baru. Ukuran yang bisa dijumlahkan (SUM/COUNT/MIN/MAX) disaring di browser tanpa memanggil server;
// yang lain ditanyakan lagi ke server sambil chart lama tetap tampil. Semua data lewat API resmi Superset.
(async function () {
  "use strict";
  const B = document.body.dataset, $ = id => document.getElementById(id);
  const T = {
    id: {muat: "Memuat…", seketika: "kartu tersaring seketika", semua: "Semua", hapus: "Hapus saringan", susun: "Atur ulang susunan", presentasi: "▶ Presentasi", tema: "Gelap/terang", lebar: "Lebar", tak: "Jenis chart ini belum didukung Mode Halus.", kosong: "Tidak ada data untuk saringan ini.", gagal: "Gagal memuat data.", biasa: "Saringan jenis lain (mis. rentang waktu) hanya ada di dashboard biasa.", kembali: "Dashboard biasa"},
    en: {muat: "Loading…", seketika: "cards filter instantly", semua: "All", hapus: "Clear filters", susun: "Reset layout", presentasi: "▶ Present", tema: "Dark/light", lebar: "Width", tak: "This chart type is not supported in Smooth mode yet.", kosong: "No data for this filter.", gagal: "Could not load data.", biasa: "Other filter types (e.g. time range) are only on the regular dashboard.", kembali: "Regular dashboard"},
    ja: {muat: "読み込み中…", seketika: "枚のカードは即時に絞り込み", semua: "すべて", hapus: "絞り込み解除", susun: "配置を戻す", presentasi: "▶ 発表", tema: "ダーク/ライト", lebar: "幅", tak: "この種類のグラフはスムーズモード未対応です。", kosong: "該当データがありません。", gagal: "データを読み込めません。", biasa: "その他のフィルター（期間など）は通常のダッシュボードのみです。", kembali: "通常のダッシュボード"},
  }[B.bahasa] || {};
  const PALET = ["#E11D74", "#0F9488", "#4F63D8", "#B23A5E", "#F59E0B", "#8B47C9", "#2D7DD2", "#64748B"];
  const BATAS_KUBUS = 10000;
  const el = (tag, atr = {}, ...anak) => { const n = document.createElement(tag); for (const k in atr) k === "kelas" ? n.className = atr[k] : n.setAttribute(k, atr[k]); n.append(...anak); return n; };

  const angka = v => {
    if (v === null || v === undefined || Number.isNaN(+v)) return "–";
    const a = Math.abs(+v), f = (x, d) => x.toLocaleString("id-ID", {maximumFractionDigits: d});
    for (const [batas, s] of [[1e12, " T"], [1e9, " M"], [1e6, " jt"], [1e4, " rb"]])
      if (a >= batas) return f(v / (s === " rb" ? 1e3 : batas), 1) + s;
    return f(+v, a < 10 ? 2 : 1);
  };
  const waktu = v => typeof v === "number" && v > 1e11 ? new Date(v).toISOString().slice(0, 10) : String(v ?? "(kosong)");

  async function api(url, isi) {
    const minta = () => fetch(url, isi ? {method: "POST", credentials: "same-origin", headers: {"Content-Type": "application/json", "X-CSRFToken": B.csrf}, body: JSON.stringify(isi)} : {credentials: "same-origin"});
    let r = await minta().catch(() => null);
    if (!r || r.status === 502 || r.status === 503) { await new Promise(ok => setTimeout(ok, 800)); r = await minta(); }   // hanya baca: aman diulang
    if (!r.ok) throw new Error(r.status);
    return r.json();
  }

  $("judul").textContent = T.muat;
  $("kembali").title = T.kembali;
  const [dash, daftar] = await Promise.all([api(`/api/v1/dashboard/${B.dashboard}`), api(`/api/v1/dashboard/${B.dashboard}/charts`)]).catch(() => [null, null]);
  if (!dash) { $("judul").textContent = T.gagal; return; }
  const meta = JSON.parse(dash.result.json_metadata || "{}"), posisi = JSON.parse(dash.result.position_json || "{}");
  $("judul").textContent = dash.result.dashboard_title;
  document.title = dash.result.dashboard_title;
  const warnaLabel = {...meta.shared_label_colors_map, ...meta.map_label_colors, ...meta.label_colors};
  const warnaDari = new Map();
  const warna = nama => warnaLabel[nama] || (warnaDari.has(nama) || warnaDari.set(nama, PALET[warnaDari.size % PALET.length]), warnaDari.get(nama));

  // ---------- definisi chart ----------
  const SUMBER = fd => { const [id, type] = String(fd.datasource || "").split("__"); return {id: +id, type: type || "table"}; };
  const metrikDari = fd => (fd.metrics && fd.metrics.length ? fd.metrics : fd.metric ? [fd.metric] : []);
  const label = m => typeof m === "string" ? m : m.label;
  const gabung = m => typeof m === "object" && m.expressionType === "SIMPLE" && ["SUM", "COUNT", "MIN", "MAX"].includes(m.aggregate) ? m.aggregate : null;
  const dimensi = (viz, fd) => {
    const g = [].concat(fd.groupby || []);
    if (viz.startsWith("big_number")) return [];
    if (viz.startsWith("echarts_timeseries")) return [fd.x_axis, ...g].filter(d => typeof d === "string");
    if (viz === "country_map") return [fd.entity];
    if (viz === "deck_scatter") return [fd.spatial && fd.spatial.lonCol, fd.spatial && fd.spatial.latCol, fd.dimension].filter(Boolean);
    return g;
  };
  const DIDUKUNG = /^(big_number_total|big_number|pie|treemap_v2|country_map|deck_scatter|echarts_timeseries(_bar|_line|_area|_smooth|_scatter|_step)?)$/;

  const kartu = daftar.result.map(c => {
    const fd = c.form_data || {}, viz = fd.viz_type || "";
    const dims = dimensi(viz, fd), metrik = viz === "deck_scatter" ? [] : metrikDari(fd);
    const dasar = [], sql = [];
    (fd.adhoc_filters || []).forEach(f => {
      if (f.expressionType === "SQL") sql.push(`(${f.sqlExpression})`);
      else if (f.operator !== "TEMPORAL_RANGE") dasar.push({col: f.subject, op: f.operator === "EQUALS" ? "==" : f.operator, val: f.comparator});
    });
    // pengolahan di Superset yang tidak ditiru di sini: lebih baik bilang belum didukung daripada angka berbeda
    const diolah = fd.contributionMode || (fd.rolling_type && fd.rolling_type !== "None") || fd.resample_rule || (fd.time_compare || []).length ||
                   (fd.percent_metrics || []).length || fd.show_percent_of_total || dims.some(d => typeof d !== "string");
    return {id: c.id || fd.slice_id, nama: c.slice_name, viz, fd, dims, metrik, dasar, sql, sumber: SUMBER(fd), dukung: DIDUKUNG.test(viz) && !diolah, kubus: null, urut: 0};
  });

  // format & nama tampil metrik tersimpan mengikuti dataset (sama dengan dashboard biasa)
  const format = new Map(), nama_tampil = new Map();
  try {
    (await api(`/api/v1/dashboard/${B.dashboard}/datasets`)).result.forEach(d => (d.metrics || []).forEach(m => {
      format.set(`${d.id}:${m.metric_name}`, m.d3format || ""); nama_tampil.set(`${d.id}:${m.metric_name}`, m.verbose_name || m.metric_name);
    }));
  } catch (e) { /* tanpa izin baca dataset: angka ringkas biasa */ }
  const pemformat = k => {
    const m = k.metrik[0], f = (typeof m === "string" && format.get(`${k.sumber.id}:${m}`)) || k.fd.y_axis_format || k.fd.number_format || "";
    const persen = /\.(\d+)%/.exec(f) || (/%$/.test(f) ? [f, "1"] : null);
    return persen ? v => v === null || v === undefined ? "–" : (v * 100).toLocaleString("id-ID", {maximumFractionDigits: +persen[1], minimumFractionDigits: +persen[1]}) + "%" : angka;
  };

  // ---------- filter dashboard ----------
  const semuaFilter = meta.native_filter_configuration || [];
  const saring = semuaFilter.filter(f => f.filterType === "filter_select" && f.targets && f.targets[0] && f.targets[0].column)
    .map(f => ({id: f.id, nama: f.name, kolom: f.targets[0].column.name, dataset: f.targets[0].datasetId, kena: f.chartsInScope,
                luar: (f.scope && f.scope.excluded) || [], balik: !!(f.controlValues || {}).inverseSelection, awal: !!(f.controlValues || {}).defaultToFirstItem,
                nilai: new Set(((f.defaultDataMask || {}).filterState || {}).value || [])}));
  const berlaku = (f, k) => f.kena ? f.kena.includes(k.id) : !f.luar.includes(k.id);
  let silang = null;                                                   // {kolom, nilai, sumber}

  const klausa = k => {
    const hasil = saring.filter(f => f.nilai.size && berlaku(f, k)).map(f => ({col: f.kolom, op: f.balik ? "NOT IN" : "IN", val: [...f.nilai]}));
    if (silang && silang.sumber !== k.id) hasil.push({col: silang.kolom, op: "IN", val: [silang.nilai]});
    return hasil;
  };

  const kueri = (k, kolom, saringan, batas) => api("/api/v1/chart/data", {
    datasource: k.sumber, result_type: "full", result_format: "json",
    queries: [{columns: kolom.map(c => k.fd.time_grain_sqla && c === k.fd.x_axis ? {timeGrain: k.fd.time_grain_sqla, columnType: "BASE_AXIS", sqlExpression: c, label: c, expressionType: "SQL"} : c), metrics: k.metrik, filters: [...k.dasar, ...saringan], extras: {...(k.sql.length ? {where: k.sql.join(" AND ")} : {}), ...(k.fd.time_grain_sqla ? {time_grain_sqla: k.fd.time_grain_sqla} : {})},
               row_limit: batas, time_range: k.fd.time_range || "No filter", granularity: k.fd.granularity_sqla,
               orderby: k.metrik.length && !k.viz.startsWith("echarts_timeseries") ? [[k.metrik[0], false]] : []}],
  }).then(r => r.result[0].data);

  // Kubus: data sekali ambil berkolom dimensi + kolom filter, supaya saringan dihitung di browser.
  async function siapkan(k) {
    if (!k.dukung || !k.metrik.length || !k.metrik.every(gabung)) return;
    const tambahan = saring.filter(f => berlaku(f, k)).map(f => f.kolom);
    const kolom = [...new Set([...k.dims, ...tambahan])];
    try {
      const data = await kueri(k, kolom, [], BATAS_KUBUS);
      if (data.length < BATAS_KUBUS) k.kubus = {kolom: new Set(kolom), data};
    } catch (e) { /* kolom filter tidak ada di dataset chart ini: tanyakan ke server saja */ }
  }

  function dariKubus(k, saringan) {
    const peta = new Map();
    baris: for (const r of k.kubus.data) {
      for (const s of saringan) if (s.val.map(String).includes(String(r[s.col])) !== (s.op === "IN")) continue baris;
      const kunci = JSON.stringify(k.dims.map(d => r[d]));
      let t = peta.get(kunci);
      if (!t) { t = {}; k.dims.forEach(d => t[d] = r[d]); peta.set(kunci, t); }
      for (const m of k.metrik) {
        const n = label(m), v = r[n], cara = gabung(m);
        if (v === null || v === undefined) continue;
        t[n] = t[n] === undefined ? +v : cara === "MIN" ? Math.min(t[n], v) : cara === "MAX" ? Math.max(t[n], v) : t[n] + +v;
      }
    }
    let hasil = [...peta.values()];
    if (!k.viz.startsWith("echarts_timeseries") && k.metrik.length) hasil.sort((a, b) => b[label(k.metrik[0])] - a[label(k.metrik[0])]);
    return hasil.slice(0, +k.fd.row_limit || 1000);
  }

  async function segarkan(k) {
    const urut = ++k.urut, saringan = klausa(k);
    if (!k.dukung) return;
    if (k.kubus && saringan.every(s => k.kubus.kolom.has(s.col))) return gambar(k, dariKubus(k, saringan));
    k.kotak.classList.add("sibuk");
    try {
      const data = await kueri(k, k.dims, saringan, +k.fd.row_limit || 1000);
      if (urut === k.urut) gambar(k, data);
    } catch (e) {
      if (urut === k.urut) pesan(k, T.gagal);
    } finally {
      if (urut === k.urut) k.kotak.classList.remove("sibuk");
    }
  }

  // ---------- gambar ----------
  const gelap = () => document.documentElement.classList.contains("gelap");
  function pesan(k, teks) { if (k.ec) { k.ec.dispose(); k.ec = null; } k.isi.replaceChildren(el("p", {kelas: "catatan"}, teks)); }

  function hitungNaik(k, nilai) {
    const tulis = pemformat(k);
    const dari = k.nilai || 0, mulai = performance.now(); k.nilai = +nilai;
    const id = ++k.hitung;
    const langkah = t => {
      if (id !== k.hitung) return;
      const p = Math.min(1, (t - mulai) / 700), h = 1 - Math.pow(1 - p, 3);
      k.isi.textContent = tulis(dari + (k.nilai - dari) * h);
      if (p < 1) requestAnimationFrame(langkah);
    };
    requestAnimationFrame(langkah);
  }

  let geo = null;
  const petaSiap = () => geo || (geo = fetch("/studio/static/indonesia.geojson").then(r => r.json()).then(g => { echarts.registerMap("indonesia", g); return g; }));

  async function gambar(k, data) {
    const m = k.metrik.length ? label(k.metrik[0]) : null;
    if (k.viz.startsWith("big_number")) {
      if (!data.length || data[0][m] === undefined || data[0][m] === null) { k.nilai = 0; return pesan(k, T.kosong); }
      return hitungNaik(k, data[0][m]);
    }
    if (!data.length) return pesan(k, T.kosong);
    if (k.viz === "country_map" || k.viz === "deck_scatter") await petaSiap();
    if (!k.ec) {
      k.isi.replaceChildren();
      const wadah = el("div", {style: "position:absolute;inset:0"}); k.isi.append(wadah);
      k.ec = echarts.init(wadah, gelap() ? "dark" : null, {renderer: "canvas"});
      k.ec.on("click", p => {
        const kolom = k.viz.startsWith("echarts_timeseries") ? k.dims[0] : k.viz === "treemap_v2" ? k.dims[(p.treePathInfo || []).length - 2] : k.dims[0];
        const nilai = k.viz === "country_map" ? p.name : p.data && p.data.asli !== undefined ? p.data.asli : p.name;
        if (!kolom || k.viz === "deck_scatter" || nilai === undefined) return;
        if ((typeof nilai === "number" && nilai > 1e11) || /^\d{4}-\d\d-\d\d/.test(String(nilai))) return;   // titik waktu bukan saringan (sama dengan dashboard biasa)
        silang = silang && silang.sumber === k.id && String(silang.nilai) === String(nilai) ? null : {kolom, nilai, sumber: k.id};
        terapkan();
      });
    }
    const umum = {backgroundColor: "transparent", color: PALET, animationDuration: 800, animationDurationUpdate: 650,
                  animationEasing: "cubicOut", animationEasingUpdate: "cubicInOut", textStyle: {fontFamily: "Plus Jakarta Sans, Segoe UI"}};
    let o;
    if (k.viz === "pie") {
      const donat = k.fd.donut;
      o = {tooltip: {trigger: "item", valueFormatter: angka}, legend: {type: "scroll", bottom: 0},
           series: [{type: "pie", id: "s", radius: donat ? ["45%", "70%"] : "68%", center: ["50%", "45%"], universalTransition: true,
                     itemStyle: {borderRadius: 6, borderColor: gelap() ? "#1a1a20" : "#fff", borderWidth: 2},
                     data: data.map(r => { const n = k.dims.map(d => waktu(r[d])).join(", "); return {name: n, value: r[m], asli: r[k.dims[0]], itemStyle: {color: warna(n)}}; })}]};
    } else if (k.viz === "treemap_v2") {
      const akar = [];
      data.forEach(r => {
        let tempat = akar;
        k.dims.forEach((d, i) => {
          const n = waktu(r[d]);
          let s = tempat.find(x => x.name === n);
          if (!s) tempat.push(s = {name: n, value: 0, asli: r[d], children: i < k.dims.length - 1 ? [] : undefined, itemStyle: i === 0 ? {color: warna(n)} : undefined});
          s.value += +r[m] || 0; tempat = s.children || [];
        });
      });
      o = {tooltip: {valueFormatter: angka}, series: [{type: "treemap", id: "s", data: akar, roam: false, nodeClick: false, breadcrumb: {show: false},
           upperLabel: {show: k.dims.length > 1, height: 20, color: gelap() ? "#f2f2f6" : "#1d1d22"}, levels: [{itemStyle: {color: "transparent", borderColor: "transparent", gapWidth: 3}}, {itemStyle: {borderColor: gelap() ? "#1a1a20" : "#fff", gapWidth: 2}}], itemStyle: {gapWidth: 2, borderRadius: 4}, label: {formatter: p => `${p.name}\n${angka(p.value)}`}}]};
    } else if (k.viz === "country_map") {
      const g = await petaSiap(), nama = Object.fromEntries(g.features.map(x => [x.properties.ISO, x.properties.NAME_1]));
      const nilai = data.map(r => +r[m]);
      o = {tooltip: {trigger: "item", formatter: p => `${echarts.format.encodeHTML(String(nama[p.name] || p.name))}<br><b>${angka(p.value)}</b>`},
           visualMap: {min: Math.min(0, ...nilai), max: Math.max(...nilai), left: 0, bottom: 0, formatter: angka, inRange: {color: ["#fde3ef", "#e11d74", "#7a0f3f"]}},
           series: [{type: "map", id: "s", map: "indonesia", nameProperty: "ISO", roam: true, selectedMode: false, label: {show: false}, itemStyle: {areaColor: gelap() ? "#2b2b34" : "#eeeef2"},
                     emphasis: {label: {show: false}}, data: data.map(r => ({name: r[k.dims[0]], value: r[m]}))}]};
    } else if (k.viz === "deck_scatter") {
      await petaSiap();
      const [lon, lat, grup] = k.dims, kelompok = [...new Set(data.map(r => grup ? String(r[grup]) : ""))];
      o = {tooltip: {formatter: p => echarts.format.encodeHTML(String(p.seriesName))}, legend: {bottom: 0}, geo: {map: "indonesia", nameProperty: "ISO", roam: true, itemStyle: {areaColor: gelap() ? "#2b2b34" : "#eeeef2", borderColor: "#c9c9d2"}, emphasis: {disabled: true}},
           series: kelompok.map(n => ({type: "scatter", id: n, name: n, coordinateSystem: "geo", symbolSize: 7, itemStyle: {color: warna(n), opacity: .75},
                                       data: data.filter(r => !grup || String(r[grup]) === n).map(r => [r[lon], r[lat]])}))};
    } else {
      const [x, ...grup] = k.dims, batang = k.viz.endsWith("_bar") || k.fd.seriesType === "bar";
      const sumbu = [...new Set(data.map(r => r[x]))];
      if ((typeof sumbu[0] === "number" && sumbu[0] > 1e11) || /^\d{4}-\d\d/.test(String(sumbu[0]))) sumbu.sort((a, b) => a < b ? -1 : a > b ? 1 : 0);
      const seri = new Map();
      data.forEach(r => k.metrik.forEach(mm => {
        const n = [...(k.metrik.length > 1 || !grup.length ? [label(mm)] : []), ...grup.map(g => String(r[g]))].join(", ");
        if (!seri.has(n)) seri.set(n, new Map());
        seri.get(n).set(r[x], r[label(mm)]);
      }));
      o = {tooltip: {trigger: "axis", valueFormatter: angka}, legend: {type: "scroll", show: seri.size > 1, top: 0},
           grid: {left: 8, right: 12, top: seri.size > 1 ? 34 : 12, bottom: 4, containLabel: true},
           xAxis: {type: "category", data: sumbu.map(waktu), boundaryGap: batang, axisLabel: {hideOverlap: true}},
           yAxis: {type: "value", axisLabel: {formatter: angka}, splitLine: {lineStyle: {opacity: .35}}},
           series: [...seri].map(([n, isi]) => ({type: batang ? "bar" : k.viz.endsWith("_scatter") ? "scatter" : "line", id: n, name: n, smooth: true,
             showSymbol: false, stack: k.fd.stack ? "tumpuk" : undefined, areaStyle: k.viz.endsWith("_area") ? {opacity: .25} : undefined,
             universalTransition: true, itemStyle: {color: seri.size > 1 ? warna(n) : PALET[0], borderRadius: batang && !k.fd.stack ? [5, 5, 0, 0] : 0},
             data: sumbu.map(v => ({value: isi.has(v) ? isi.get(v) : null, asli: v}))}))};
    }
    k.ec.setOption({...umum, ...o}, {replaceMerge: ["series"]});
  }

  // ---------- susunan kartu ----------
  const kunci = `sps-mulus:${B.dashboard}:${B.pengguna}`;
  let susunan = {};
  try { susunan = JSON.parse(localStorage.getItem(kunci)) || {}; } catch (e) { susunan = {}; }
  const simpan = () => localStorage.setItem(kunci, JSON.stringify(susunan));
  const lebarAsal = id => {
    const p = Object.values(posisi).find(x => x && x.type === "CHART" && x.meta && x.meta.chartId === id);
    return p ? Math.max(3, Math.min(12, p.meta.width || 6)) : 6;
  };
  const urutanAsal = [];
  (function jalan(n) { const x = posisi[n]; if (!x) return; if (x.type === "CHART") urutanAsal.push(x.meta.chartId); (x.children || []).forEach(jalan); })("ROOT_ID");

  function geser(aksi) {                                                 // animasi FLIP saat susunan berubah
    const kotak = [...$("papan").children], lama = new Map(kotak.map(n => [n, n.getBoundingClientRect()]));
    aksi();
    kotak.forEach(n => {
      const a = lama.get(n), b = n.getBoundingClientRect();
      if (a && (a.left !== b.left || a.top !== b.top))
        n.animate([{transform: `translate(${a.left - b.left}px,${a.top - b.top}px)`}, {transform: "none"}], {duration: 380, easing: "cubic-bezier(.2,.8,.2,1)"});
    });
  }

  let diseret = null, pindahTerakhir = 0;
  function buatKartu(k, i) {
    k.isi = el("div", {kelas: "isi"}); k.hitung = 0;
    const lebar = el("button", {title: T.lebar}, "↔");
    const judul = el("h2", {}, k.nama, el("span", {}, lebar));
    k.kotak = el("section", {kelas: "kartu" + (k.viz.startsWith("big_number") ? " angka" : ""), style: `animation-delay:${i * 70}ms`, "data-id": k.id}, judul, k.isi);
    const atur = w => { k.kotak.style.gridColumn = `span ${w}`; k.lebar = w; };
    atur((susunan.lebar || {})[k.id] || lebarAsal(k.id));
    lebar.onclick = () => { geser(() => atur(k.lebar >= 12 ? 3 : [3, 4, 6, 8, 12].find(x => x > k.lebar))); (susunan.lebar ||= {})[k.id] = k.lebar; simpan(); };
    judul.draggable = true;
    judul.ondragstart = e => { diseret = k.kotak; k.kotak.classList.add("diseret"); e.dataTransfer.setData("text/plain", k.nama); e.dataTransfer.effectAllowed = "move"; };
    judul.ondragend = () => { k.kotak.classList.remove("diseret"); diseret = null; susunan.urut = [...$("papan").children].map(n => +n.dataset.id); simpan(); };
    k.kotak.ondragover = e => {
      if (!diseret || diseret === k.kotak) return;
      e.preventDefault();
      const semua = [...$("papan").children], dari = semua.indexOf(diseret), ke = semua.indexOf(k.kotak);
      if (performance.now() - pindahTerakhir < 400) return;              // tunggu animasi geser selesai
      pindahTerakhir = performance.now();
      geser(() => k.kotak[dari < ke ? "after" : "before"](diseret));
    };
    new ResizeObserver(() => k.ec && k.ec.resize()).observe(k.isi);
    if (!k.dukung) k.isi.append(el("p", {kelas: "catatan"}, T.tak));
    return k.kotak;
  }

  // ---------- kepala & filter ----------
  function cip() {
    const bar = $("filter");
    bar.querySelectorAll(".cip").forEach(n => n.remove());
    if (silang) { const c = el("button", {kelas: "cip pilih"}, `${waktu(silang.nilai)}  ✕`); c.onclick = () => { silang = null; terapkan(); }; bar.append(c); }
    if (silang || saring.some(f => f.nilai.size)) {
      const c = el("button", {kelas: "cip"}, T.hapus);
      c.onclick = () => { silang = null; saring.forEach(f => { f.nilai.clear(); f.tombol.textContent = `${f.nama}: ${T.semua}`; f.tombol.classList.remove("pilih"); }); terapkan(); };
      bar.append(c);
    }
  }
  function terapkan() { cip(); kartu.forEach(segarkan); }

  const tulisanFilter = f => `${f.nama}: ${f.nilai.size === 0 ? T.semua : (f.balik ? "≠ " : "") + (f.nilai.size === 1 ? waktu([...f.nilai][0]) : f.nilai.size)}`;
  const pilihanDari = f => api("/api/v1/chart/data", {datasource: {id: f.dataset, type: "table"}, result_type: "full", result_format: "json",
    queries: [{columns: [f.kolom], metrics: [], filters: [], row_limit: 1000, orderby: [[f.kolom, true]]}]}).then(r => r.result[0].data.map(x => x[f.kolom]).filter(x => x !== null));
  await Promise.all(saring.filter(f => f.awal && !f.nilai.size).map(f => pilihanDari(f).then(v => { if (v.length) f.nilai.add(v[0]); }).catch(() => {})));

  for (const f of saring) {
    const tombol = el("button", f.nilai.size ? {kelas: "pilih"} : {}, tulisanFilter(f)), wadah = el("div", {kelas: "saring"}, tombol);
    f.tombol = tombol; $("filter").append(wadah);
    let pilihan = null;
    tombol.onclick = async () => {
      const buka = wadah.querySelector("div");
      document.querySelectorAll(".saring>div").forEach(n => n.remove());
      if (buka) return;
      if (!pilihan) pilihan = await pilihanDari(f).catch(() => []);
      wadah.append(el("div", {}, ...pilihan.map(v => {
        const c = el("input", {type: "checkbox"}); c.checked = f.nilai.has(v);
        c.onchange = () => {
          c.checked ? f.nilai.add(v) : f.nilai.delete(v);
          tombol.textContent = tulisanFilter(f);
          tombol.classList.toggle("pilih", f.nilai.size > 0);
          terapkan();
        };
        return el("label", {}, c, waktu(v));
      })));
    };
  }
  document.addEventListener("click", e => { if (!e.target.closest(".saring")) document.querySelectorAll(".saring>div").forEach(n => n.remove()); });
  if (semuaFilter.length > saring.length) $("filter").append(el("span", {kelas: "catatan"}, T.biasa));

  const tombol = (teks, aksi) => { const t = el("button", {}, teks); t.onclick = aksi; $("alat").append(t); return t; };
  let sorot = 0, putar = null;
  const sorotkan = i => {
    const semua = [...$("papan").querySelectorAll(".kartu")];
    sorot = (i + semua.length) % semua.length;
    semua.forEach((n, j) => n.classList.toggle("sorot", j === sorot));
    semua[sorot].animate([{opacity: 0, transform: "scale(.94)"}, {opacity: 1, transform: "none"}], {duration: 450, easing: "ease-out"});
  };
  const berhenti = () => { clearInterval(putar); document.body.classList.remove("presentasi"); if (document.fullscreenElement) document.exitFullscreen(); };
  tombol(T.presentasi, () => {
    document.body.classList.add("presentasi"); sorotkan(0);
    document.documentElement.requestFullscreen && document.documentElement.requestFullscreen().catch(() => {});
    putar = setInterval(() => sorotkan(sorot + 1), 7000);
  });
  tombol(T.susun, () => { susunan = {}; simpan(); location.reload(); });
  tombol(T.tema, () => {
    document.documentElement.classList.toggle("gelap");
    localStorage.setItem("sps-mulus-gelap", gelap() ? "1" : "");
    kartu.forEach(k => { if (k.ec) { k.ec.dispose(); k.ec = null; segarkan(k); } });
  });
  addEventListener("keydown", e => {
    if (!document.body.classList.contains("presentasi")) return;
    clearInterval(putar);
    if (e.key === "Escape") berhenti();
    else if (e.key === "ArrowRight" || e.key === " ") sorotkan(sorot + 1);
    else if (e.key === "ArrowLeft") sorotkan(sorot - 1);
  });
  addEventListener("fullscreenchange", () => { if (!document.fullscreenElement && document.body.classList.contains("presentasi")) berhenti(); });
  if (localStorage.getItem("sps-mulus-gelap")) document.documentElement.classList.add("gelap");

  // ---------- jalankan ----------
  const urut = susunan.urut || urutanAsal, peringkat = id => { const i = urut.indexOf(id); return i < 0 ? 999 : i; };
  kartu.sort((a, b) => peringkat(a.id) - peringkat(b.id));
  const teksBebas = Object.values(posisi).filter(x => x && x.type === "MARKDOWN").map(x => (x.meta.code || "").replace(/<[^>]*>/g, "").replace(/[#*_`>]/g, "").trim()).filter(Boolean);
  if (teksBebas.length) $("filter").after(el("p", {kelas: "markdown"}, teksBebas.join("\n")));
  kartu.forEach((k, i) => $("papan").append(buatKartu(k, i)));
  await Promise.all(kartu.map(async k => { k.kotak.classList.add("sibuk"); await siapkan(k); await segarkan(k); k.kotak.classList.remove("sibuk"); }));
  $("status").textContent = `${kartu.filter(k => k.kubus).length}/${kartu.length} ${T.seketika}`;
})();
