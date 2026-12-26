/* Mode rahasia: tanda air bernama, cetak & salin dimatikan, layar ditutup saat pindah aplikasi.
   Peramban TIDAK bisa melarang tangkapan layar sistem operasi; tanda air membuat bocorannya bisa dilacak. */
(function () {
  "use strict";
  if (window.spsRahasia) return;
  window.spsRahasia = true;
  var siapa = document.currentScript ? document.currentScript.dataset.siapa : "";
  var diBingkai = window !== window.parent;

  function bisaKetik(el) {
    return el && el.closest && el.closest("input,textarea,[contenteditable=true],.ace_editor");
  }
  function tolak(e) {
    if (!bisaKetik(e.target)) { e.preventDefault(); e.stopPropagation(); }
  }
  ["copy", "cut", "contextmenu", "dragstart"].forEach(function (n) { document.addEventListener(n, tolak, true); });
  document.addEventListener("keydown", function (e) {
    var k = (e.key || "").toLowerCase();
    if ((e.ctrlKey || e.metaKey) && (k === "p" || k === "s" || k === "u")) { e.preventDefault(); e.stopPropagation(); }
  }, true);

  var gaya = document.createElement("style");
  var nonce = document.currentScript && document.currentScript.nonce;
  if (nonce) gaya.setAttribute("nonce", nonce);
  gaya.textContent = "@media print{html,body{display:none!important}}" +
    "body{-webkit-user-select:none;user-select:none}" +
    "input,textarea,[contenteditable=true],.ace_editor{-webkit-user-select:text;user-select:text}" +
    "html.sps-tutup body{filter:blur(18px)}";
  document.head.appendChild(gaya);

  function tutup(ya) { document.documentElement.classList.toggle("sps-tutup", ya); }
  if (!diBingkai) {
    // Fokus pindah ke bingkai ALDx sendiri tetap dihitung "masih di aplikasi" oleh hasFocus().
    window.addEventListener("blur", function () { setTimeout(function () { tutup(!document.hasFocus()); }, 150); });
    window.addEventListener("focus", function () { tutup(false); });
    document.addEventListener("visibilitychange", function () { tutup(document.hidden); });
  }
  document.addEventListener("keyup", function (e) {
    if (e.key !== "PrintScreen") return;
    tutup(true);
    if (navigator.clipboard) navigator.clipboard.writeText("Tangkapan layar tidak diizinkan.").catch(function () {});
    setTimeout(function () { tutup(false); }, 1500);
  }, true);

  if (diBingkai) return;          // tanda air cukup sekali, di lapisan terluar
  var lapis = document.createElement("div");
  lapis.setAttribute("aria-hidden", "true");
  lapis.style.cssText = "position:fixed;inset:0;pointer-events:none;z-index:2147483647;opacity:.09;overflow:hidden";
  function gambar() {
    var teks = (siapa || "ALDx") + " · " + new Date().toLocaleString("id-ID") + " · RAHASIA";
    var c = document.createElement("canvas");
    c.width = 420; c.height = 220;
    var x = c.getContext("2d");
    x.translate(210, 110); x.rotate(-0.4); x.textAlign = "center";
    x.font = "15px system-ui"; x.fillStyle = "#808080"; x.fillText(teks, 0, 0);
    lapis.style.backgroundImage = "url(" + c.toDataURL() + ")";
  }
  document.body.appendChild(lapis);
  gambar();
  setInterval(gambar, 60000);
})();
