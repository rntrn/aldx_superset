// Halaman "Milik Saya": daftar milik sendiri & yang bisa dibuka, tombol Bagikan, dan perangkat login cepat.
(function () {
  "use strict";
  const $ = s => document.querySelector(s), CSRF = window.SAYA.csrf;
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const TAB = [["dashboard", "Dashboard"], ["chart", "Chart"], ["dataset", "Data (dataset)"], ["story", "Story"], ...(window.SAYA.cepat ? [["login", "Login cepat"]] : [])];
  let tab = new URLSearchParams(location.search).get("tab") || "dashboard", saring = "milik", isi = null, passkey = null;
  if (!TAB.some(x => x[0] === tab)) tab = "dashboard";

  async function minta(alamat, method, body) {
    const r = await fetch(alamat, {method: method || "GET", credentials: "same-origin",
      headers: method ? {"Content-Type": "application/json", "X-CSRFToken": CSRF} : {}, body: body ? JSON.stringify(body) : undefined});
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(d.error || "Gagal memuat");
    return d;
  }
  function gambar() {
    $("#tab").innerHTML = TAB.map(([k, n]) => `<button type="button" role="tab" data-tab="${k}" class="${k === tab ? "aktif" : ""}">${n}${isi && isi[k] ? ` (${isi[k].filter(x => x.milik).length})` : ""}</button>`).join("");
    $("#saring").hidden = tab === "login";
    if (tab === "login") return gambarLogin();
    if (!isi) return;
    const q = $("#cari").value.trim().toLowerCase();
    const daftar = isi[tab].filter(x => x.milik === (saring === "milik") && x.nama.toLowerCase().includes(q));
    $("#isi").innerHTML = daftar.map(x => `<div class="kartu"><a href="/app/?p=${encodeURIComponent(x.alamat)}" data-buka="${esc(x.alamat)}">${esc(x.nama)}</a>` +
      `<div class="bawah"><span>${x.terbit === false ? "Draf · " : ""}👍 ${x.suka}</span>` +
      (x.bagikan ? `<button type="button" data-bagi="${x.jenis}" data-id="${x.id}">Bagikan</button>` : "") + `</div></div>`).join("") ||
      `<div class="kosong">${saring === "milik" ? "Belum ada yang Anda buat di sini." : "Belum ada milik orang lain yang bisa Anda buka."}</div>`;
  }

  const keB64 = b => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  const dariB64 = s => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0));
  async function gambarLogin(pesan) {
    try { passkey = await minta("/passkey/api/daftar"); } catch (e) { $("#isi").innerHTML = `<div class="kosong">${esc(e.message)}</div>`; return; }
    const bisa = passkey.tersedia && passkey.alamat_cocok && window.PublicKeyCredential && window.isSecureContext;
    $("#isi").innerHTML = `<div class="kotak"><p><b>Masuk tanpa mengetik password</b> dengan sidik jari, wajah, atau PIN perangkat ini (Windows Hello / HP).
      Sidik jari dan wajah tidak pernah dikirim ke server.</p>` +
      (!passkey.tersedia ? `<p class="galat">Login cepat dimatikan Superadmin, atau aplikasi memakai login LDAP.</p>`
        : !bisa ? `<p class="galat">Alamat ini tidak bisa dipakai. Buka lewat http://localhost atau alamat HTTPS bernama (bukan angka IP).</p>`
        : `<div class="baris"><input type="text" id="namaPerangkat" placeholder="Nama perangkat, mis. Laptop kantor" maxlength="80">
           <input type="password" id="sandi" placeholder="Password Anda saat ini" autocomplete="current-password">
           <button type="button" class="utama" id="daftarkan">Daftarkan perangkat ini</button></div>`) +
      `<p class="galat">${esc(pesan || "")}</p>` +
      passkey.daftar.map(p => `<div class="baris"><b>${esc(p.nama)}</b><small>didaftarkan ${esc(new Date(p.dibuat).toLocaleDateString("id-ID"))}${p.dipakai ? ", terakhir dipakai " + esc(new Date(p.dipakai).toLocaleDateString("id-ID")) : ""}</small>
        <button type="button" data-hapus="${p.id}">Hapus</button></div>`).join("") + `</div>`;
  }
  async function daftarkan() {
    try {
      const nama = $("#namaPerangkat").value.trim() || "Perangkat";
      const o = await minta("/passkey/api/daftar/mulai", "POST", {sandi: $("#sandi").value});
      const k = await navigator.credentials.create({publicKey: {
        challenge: dariB64(o.challenge), rp: {id: o.rpId, name: "ALDx"}, user: {...o.user, id: dariB64(o.user.id)},
        pubKeyCredParams: [{type: "public-key", alg: -7}, {type: "public-key", alg: -257}], attestation: "none",
        excludeCredentials: o.sudah.map(i => ({type: "public-key", id: dariB64(i)})),
        authenticatorSelection: {residentKey: "required", userVerification: "required"}}});
      await minta("/passkey/api/daftar/selesai", "POST", {nama, id: keB64(k.rawId), clientDataJSON: keB64(k.response.clientDataJSON),
        authenticatorData: keB64(k.response.getAuthenticatorData()), publicKey: keB64(k.response.getPublicKey())});
      gambarLogin("Perangkat terdaftar. Coba keluar, lalu tekan Masuk cepat.");
    } catch (e) {
      gambarLogin(e.name === "NotAllowedError" ? "Dibatalkan." : e.name === "InvalidStateError" ? "Perangkat ini sudah terdaftar." : e.message);
    }
  }

  document.addEventListener("click", async e => {
    const tb = e.target.closest("[data-tab]"), s = e.target.closest("[data-saring]"), b = e.target.closest("[data-buka]"),
          bg = e.target.closest("[data-bagi]"), h = e.target.closest("[data-hapus]");
    if (tb) { tab = tb.dataset.tab; gambar(); }
    else if (s) { saring = s.dataset.saring; document.querySelectorAll("[data-saring]").forEach(x => x.classList.toggle("aktif", x === s)); gambar(); }
    else if (b && window.parent !== window && window.parent.SPS) { e.preventDefault(); window.parent.SPS.buka(b.dataset.buka); }
    else if (bg) {
      e.stopPropagation();
      if (window.parent !== window && window.parent.SPS && window.parent.SPS.bagikan) window.parent.SPS.bagikan(bg.dataset.bagi, bg.dataset.id);
      else location.href = "/app/?p=%2Fsaya%2F";
    }
    else if (h) { await minta(`/passkey/api/${h.dataset.hapus}`, "DELETE"); gambarLogin(); }
    else if (e.target.id === "daftarkan") daftarkan();
  });
  $("#cari").addEventListener("input", gambar);
  gambar();
  minta("/saya/api/isi").then(d => { isi = d; gambar(); }).catch(e => { $("#isi").innerHTML = `<div class="kosong">${esc(e.message)}</div>`; });
})();
