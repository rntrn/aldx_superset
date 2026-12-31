"""Halaman & API Studio Visual (/studio/).

Semua pengguna yang login boleh membuka Studio; data yang terlihat tetap dibatasi
hak akses (RLS). Menyimpan chart/dashboard/dataset butuh izin masing-masing
(lihat Pusat Kendali Server → Hak akses).
"""

from __future__ import annotations

import logging
import os
from functools import wraps
from pathlib import Path

from flask import Blueprint, g, jsonify, redirect, render_template_string, request

from sps_ai import alat
from sps_studio import (alur, bidang, dasbor, definisi, jelaskan, lembar, ml_prediksi, objek, perintah, perintah_ai,
                        prep, profil, saran_ai, templat)

log = logging.getLogger(__name__)
FOLDER = Path(__file__).resolve().parent
MENU = "Studio Visual"
ROLE_MENU = [os.environ.get("SPS_ROLE_PENGGUNA") or "Pengguna"]   # role dasar pengguna (.env)

bp = Blueprint("sps_studio", __name__, url_prefix="/studio",
               static_folder=str(FOLDER / "static"), static_url_path="/static")


def _login(halaman: bool = False):
    def dekor(fungsi):
        @wraps(fungsi)
        def bungkus(*args, **kwargs):
            from flask_login import current_user
            from sps_ai.tampilan import _aman
            if not current_user.is_authenticated:
                return redirect(f"/login/?next={request.path}") if halaman else (jsonify(error="Belum login"), 401)
            g.user = current_user._get_current_object()
            return _aman(fungsi, *args, **kwargs)
        return bungkus
    return dekor


def _data() -> dict:
    return request.get_json(silent=True) or {}


@bp.route("/")
@_login(halaman=True)
def beranda():
    from flask import current_app
    from flask_wtf.csrf import generate_csrf
    html = (FOLDER / "halaman.html").read_text(encoding="utf-8")
    from superset import security_manager as sm
    return render_template_string(html, csrf=generate_csrf(), bebas=sm.can_access("menu_access", "Studio Bebas"),
                                  app_name=current_app.config.get("APP_NAME", "ALDx"))


@bp.route("/api/awal")
@_login()
def api_awal():
    from superset import security_manager as sm
    return jsonify(dataset=alat.daftar_dataset(batas=500), aturan=lembar.ATURAN_TANDA, warna=lembar.WARNA,
                   lembar=lembar.daftar(), dashboard=dasbor.daftar(), user=g.user.username,
                   huruf=objek.daftar_huruf(), templat=templat.TEMPLAT,
                   izin={"chart": sm.can_access("can_write", "Chart"),
                         "dashboard": sm.can_access("can_write", "Dashboard"),
                         "dataset": sm.can_access("can_write", "Dataset")})


@bp.route("/api/bidang/<int:dataset_id>")
@_login()
def api_bidang(dataset_id: int):
    return jsonify(bidang.daftar(dataset_id))


@bp.route("/api/nilai/<int:dataset_id>")
@_login()
def api_nilai(dataset_id: int):
    return jsonify(lembar.nilai_unik(alat._dataset(dataset_id), request.args.get("kolom", "")))


@bp.route("/api/hierarki/<int:dataset_id>")
@_login()
def api_hierarki(dataset_id: int):
    from sps_studio import hierarki
    return jsonify(hierarki=hierarki.daftar(dataset_id))


@bp.route("/api/hierarki/<int:dataset_id>", methods=["POST"])
@_login()
def api_hierarki_simpan(dataset_id: int):
    from sps_studio import hierarki
    d = _data()
    hierarki.simpan(dataset_id, d.get("nama", ""), d.get("kolom") or [])
    return jsonify(hierarki=hierarki.daftar(dataset_id))


@bp.route("/api/hierarki/<int:dataset_id>/hapus", methods=["POST"])
@_login()
def api_hierarki_hapus(dataset_id: int):
    from sps_studio import hierarki
    hierarki.hapus(dataset_id, _data().get("nama", ""))
    return jsonify(hierarki=hierarki.daftar(dataset_id))


@bp.route("/api/definisi/<int:dataset_id>/uji", methods=["POST"])
@_login()
def api_uji_definisi(dataset_id: int):
    d = _data()
    return jsonify(definisi.uji(alat._dataset(dataset_id), str(d.get("jenis") or ""), d.get("rumus")))


@bp.route("/api/definisi/<int:dataset_id>", methods=["POST"])
@_login()
def api_simpan_definisi(dataset_id: int):
    hasil = definisi.simpan(dataset_id, _data())
    return jsonify(definisi=hasil, bidang=bidang.daftar(dataset_id))


@bp.route("/api/definisi/<int:dataset_id>/hapus", methods=["POST"])
@_login()
def api_hapus_definisi(dataset_id: int):
    d = _data()
    definisi.hapus(dataset_id, str(d.get("jenis") or ""), str(d.get("nama") or ""))
    return jsonify(bidang=bidang.daftar(dataset_id))


@bp.route("/api/saran/<int:dataset_id>")
@_login()
def api_saran(dataset_id: int):
    from sps_ai import auto
    return jsonify(auto.sarankan(dataset_id, "", None, 16))


@bp.route("/api/kueri", methods=["POST"])
@_login()
def api_kueri():
    t, l = lembar.dari_dict(_data())
    lembar.periksa_tanda(l)                     # jumlah dimensi/ukuran & kolom peta sesuai jenis
    return jsonify(lembar.jalankan(t, l))


@bp.route("/api/perintah", methods=["POST"])
@_login()
def api_perintah():
    """{"spec": {...lembar...}, "teks": "urutkan dari terbesar"} -> spec baru + daftar perubahan (PK 2.8).
    Tidak menyimpan apa pun; kueri tetap lewat /api/kueri sebagai pengguna yang login (hak akses data berlaku)."""
    d = _data()
    spec = d.get("spec") or {}
    t = alat._dataset(int(spec.get("dataset_id") or 0))
    teks = str(d.get("teks") or "")[:300]
    nilai = lambda kol: lembar.nilai_unik(t, kol)  # noqa: E731
    hasil = perintah.terapkan(teks, spec, nilai)
    if hasil["perubahan"]:
        hasil = _sahkan(hasil, spec)
    elif not hasil["dikenali"] and teks.strip():
        # Fallback AI: hanya untuk kalimat yang tidak dikenali pengurai cepat. Gagal/timeout/tidak sah -> pesan jujur + contoh.
        usulan = perintah_ai.sarankan(teks, spec, t, nilai, g.user.username)
        if usulan:
            baru = _sahkan({**hasil, "spec": usulan["spec"], "perubahan": usulan["perubahan"], "dikenali": True, "contoh": []}, spec)
            if baru["perubahan"]:
                baru.update(ai=True, alasan=usulan["alasan"], model=usulan["model"])
                hasil = baru
    return jsonify(hasil)


def _sahkan(hasil: dict, spec: dict) -> dict:
    """Spec hasil perubahan harus lolos dari_dict + periksa_tanda; bila tidak, perubahan dibatalkan."""
    try:
        _, l = lembar.dari_dict(hasil["spec"])
        lembar.periksa_tanda(l)
    except alat.InputSalah as exc:
        hasil = {**hasil, "spec": spec, "perubahan": [], "ragu": hasil["ragu"] + [{"pesan": str(exc), "pilihan": []}]}
    return hasil


@bp.route("/api/lembar")
@_login()
def api_daftar_lembar():
    return jsonify(lembar.daftar())


@bp.route("/api/lembar", methods=["POST"])
@_login()
def api_simpan_lembar():
    d = _data()
    t, l = lembar.dari_dict(d.get("spec") or {})
    return jsonify(lembar.simpan(t, l, d.get("chart_id")))


@bp.route("/api/lembar/<int:chart_id>")
@_login()
def api_buka_lembar(chart_id: int):
    return jsonify(lembar.buka(chart_id))


@bp.route("/api/lembar/<int:chart_id>/hapus", methods=["POST"])
@_login()
def api_hapus_lembar(chart_id: int):
    """Hapus chart (menggantikan hapus di daftar chart Superset): perintah resmi Superset, jadi hanya pemilik/Admin,
    dan ditolak bila chart masih dipakai laporan terjadwal."""
    from superset.commands.chart.delete import DeleteChartCommand
    from superset.commands.chart.exceptions import (ChartDeleteFailedReportsExistError, ChartForbiddenError,
                                                    ChartNotFoundError)
    try:
        DeleteChartCommand([chart_id]).run()
    except ChartNotFoundError:
        raise alat.InputSalah("Chart tidak ditemukan.") from None
    except ChartForbiddenError:
        raise alat.IzinDitolak("Hanya pemilik chart atau Admin yang boleh menghapusnya.") from None
    except ChartDeleteFailedReportsExistError:
        raise alat.InputSalah("Chart masih dipakai Langganan laporan / Peringatan data; hapus jadwalnya dulu.") from None
    import sps_audit
    sps_audit.catat("chart", "Hapus chart (Studio)", str(chart_id))
    return jsonify(ok=True)


@bp.route("/api/laporan", methods=["POST"])
@_login()
def api_laporan():
    from sps_studio import laporan
    d = _data()
    return jsonify(laporan.susun(d.get("spec") or {}, str(d.get("arah") or "tegak"), int(d.get("per_halaman") or 0),
                                 str(d.get("pecah") or "")))


@bp.route("/laporan")
@_login(halaman=True)
def halaman_laporan():
    from flask import current_app
    from flask_wtf.csrf import generate_csrf
    html = (FOLDER / "laporan.html").read_text(encoding="utf-8")
    return render_template_string(html, csrf=generate_csrf(), app_name=current_app.config.get("APP_NAME", "ALDx"),
                                  pengguna=g.user.username)


HALAMAN_BATAS = """<!doctype html><html lang="id"><meta charset="utf-8"><title>Batas wilayah sendiri</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style nonce="{{ csp_nonce() }}">body{font:14px system-ui;margin:24px;max-width:760px}h1{font-size:20px}label{display:block;margin:12px 0 4px;font-weight:600}
input,select,button{font:inherit;padding:7px 10px}table{border-collapse:collapse;width:100%;margin-top:18px}td,th{border-bottom:1px solid #ddd;padding:6px;text-align:left}
#hasil{margin-top:12px;min-height:1.4em}small{color:#555}.g{color:#9b1c1c}.o{color:#14532d}</style>
<h1>Batas wilayah sendiri</h1>
<small>Unggah GeoJSON (Polygon/MultiPolygon, koordinat lintang-bujur WGS84, maks. 8 MB). Hanya satu properti nama yang disimpan. Lalu pakai di Studio:
jenis chart <b>Peta batas sendiri</b>. Pastikan Anda berhak memakai data batas itu (cantumkan sumber/lisensi di dokumentasi Anda).</small>
<form id="f"><label for="nama">Nama batas</label><input id="nama" maxlength="80" required placeholder="mis. Wilayah kerja KPP">
<label for="berkas">Berkas GeoJSON</label><input id="berkas" type="file" accept=".geojson,.json,application/geo+json,application/json" required>
<label for="prop">Properti nama wilayah</label><select id="prop" disabled><option>(pilih berkas dulu)</option></select>
<p><button id="kirim" disabled>Unggah</button></p></form><div id="hasil" role="status"></div>
<table><thead><tr><th>Nama</th><th>Wilayah</th><th>Pemilik</th><th>Dibuat</th><th></th></tr></thead><tbody id="isi"></tbody></table>
<script nonce="{{ csp_nonce() }}">
const $ = i => document.getElementById(i), csrf = "{{ csrf }}"; let geo = null;
const api = async (u, m, b) => { const r = await fetch(u, {method: m || "GET", headers: {"Content-Type": "application/json", "X-CSRFToken": csrf}, body: b ? JSON.stringify(b) : undefined});
  const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || ("Galat " + r.status)); return j; };
const tulis = (t, g) => { $("hasil").textContent = t; $("hasil").className = g ? "g" : "o"; };
async function muat() { const d = await api("/studio/api/batas"); const tb = $("isi"); tb.textContent = "";
  d.forEach(b => { const tr = tb.insertRow(); [b.nama, b.jumlah, b.pemilik, b.dibuat].forEach(v => { tr.insertCell().textContent = v; });
    const x = document.createElement("button"); x.textContent = "Hapus"; x.onclick = async () => { if (!confirm("Hapus batas ini? Chart yang memakainya akan kosong.")) return;
      try { await api("/studio/api/batas/" + b.id + "/hapus", "POST"); muat(); } catch (e) { tulis(e.message, true); } }; tr.insertCell().appendChild(x); });
  if (!d.length) tb.insertRow().insertCell().textContent = "Belum ada batas sendiri."; }
$("berkas").onchange = async e => { geo = null; $("kirim").disabled = true; const f = e.target.files[0]; if (!f) return;
  if (f.size > 8 * 1024 * 1024) { tulis("Berkas lebih dari 8 MB.", true); return; }
  try { geo = JSON.parse(await f.text()); } catch (x) { tulis("Berkas bukan JSON yang sah.", true); return; }
  const fit = geo.type === "FeatureCollection" ? geo.features : (geo.type === "Feature" ? [geo] : []); const hit = {};
  fit.slice(0, 500).forEach(o => Object.entries(o.properties || {}).forEach(([k, v]) => { if (typeof v === "string" && v.trim()) hit[k] = (hit[k] || 0) + 1; }));
  const ks = Object.keys(hit).sort((a, b) => hit[b] - hit[a]); const s = $("prop"); s.textContent = "";
  ks.forEach(k => s.append(new Option(k, k))); s.disabled = !ks.length; if (!ks.length) s.append(new Option("(tidak ada properti teks)", ""));
  $("kirim").disabled = !ks.length; tulis(fit.length + " wilayah terbaca." + (ks.length ? "" : " Tidak ada properti nama."), !ks.length);
  if (!$("nama").value) $("nama").value = f.name.replace(/[.](geo)?json$/i, ""); };
$("f").onsubmit = async e => { e.preventDefault(); if (!geo) return; $("kirim").disabled = true; tulis("Mengunggah…");
  try { const j = await api("/studio/api/batas", "POST", {nama: $("nama").value, properti: $("prop").value, geojson: geo}); tulis("Tersimpan: " + j.nama + " (" + j.jumlah + " wilayah).");
    geo = null; $("f").reset(); muat(); } catch (x) { tulis(x.message, true); $("kirim").disabled = false; } };
muat();
</script></html>"""


@bp.route("/batas")
@_login(halaman=True)
def halaman_batas():
    from flask_wtf.csrf import generate_csrf
    return render_template_string(HALAMAN_BATAS, csrf=generate_csrf())


@bp.route("/api/batas", methods=["GET", "POST"])
@_login()
def api_batas():
    from sps_studio import batas
    if request.method == "GET":
        return jsonify(batas.daftar())
    if (request.content_length or 0) > 12 * 1024 * 1024:      # tolak sebelum JSON dibaca ke memori
        return jsonify(error="Berkas terlalu besar (maksimal sekitar 8 MB). Sederhanakan batasnya dulu."), 413
    d = _data()
    hasil = batas.simpan(str(d.get("nama") or ""), d.get("geojson"), str(d.get("properti") or "") or None, g.user.username)
    import sps_audit
    sps_audit.catat("chart", "Unggah batas wilayah (Studio)", f"{hasil['nama']} ({hasil['jumlah']} wilayah)")
    return jsonify(hasil)


@bp.route("/api/batas/<int:batas_id>")
@_login()
def api_batas_isi(batas_id: int):
    from sps_studio import batas
    resp = jsonify(batas.ambil(batas_id))
    resp.headers["Cache-Control"] = "private, max-age=300"
    return resp


@bp.route("/api/visual")
@_login()
def api_visual():
    from sps_studio import visual_kustom
    return jsonify(visual_kustom.daftar())


@bp.route("/api/visual/<int:visual_id>")
@_login()
def api_visual_isi(visual_id: int):
    from sps_studio import visual_kustom
    return jsonify(visual_kustom.ambil(visual_id))


@bp.route("/api/visual", methods=["POST"])
@_login()
def api_visual_simpan():
    from sps_studio import visual_kustom
    d = _data()
    hasil = visual_kustom.simpan(str(d.get("nama") or ""), str(d.get("deskripsi") or ""), d.get("templat"), g.user.username)
    import sps_audit
    sps_audit.catat("chart", "Tambah visual kustom (Studio)", hasil["nama"])
    return jsonify(hasil)


@bp.route("/api/visual/<int:visual_id>/hapus", methods=["POST"])
@_login()
def api_visual_hapus(visual_id: int):
    from superset import security_manager as sm
    from sps_studio import visual_kustom
    visual_kustom.hapus(visual_id, g.user.username, sm.is_admin())
    import sps_audit
    sps_audit.catat("chart", "Hapus visual kustom (Studio)", str(visual_id))
    return jsonify(ok=True)


@bp.route("/visual-kustom")
@_login(halaman=True)
def halaman_visual():
    from flask_wtf.csrf import generate_csrf
    return render_template_string((FOLDER / "visual_kustom.html").read_text(encoding="utf-8"), csrf=generate_csrf())


@bp.route("/api/batas/<int:batas_id>/hapus", methods=["POST"])
@_login()
def api_batas_hapus(batas_id: int):
    from superset import security_manager as sm
    from sps_studio import batas
    batas.hapus(batas_id, g.user.username, sm.is_admin())
    import sps_audit
    sps_audit.catat("chart", "Hapus batas wilayah (Studio)", str(batas_id))
    return jsonify(ok=True)


@bp.route("/api/dashboard")
@_login()
def api_daftar_dashboard():
    return jsonify(dasbor.daftar())


@bp.route("/api/dashboard", methods=["POST"])
@_login()
def api_simpan_dashboard():
    d = _data()
    return jsonify(dasbor.simpan(d, d.get("id")))


@bp.route("/api/dashboard/<int:dashboard_id>")
@_login()
def api_buka_dashboard(dashboard_id: int):
    return jsonify(dasbor.buka(dashboard_id))


@bp.route("/api/jelaskan", methods=["POST"])
@_login()
def api_jelaskan():
    """{"spec": {...lembar...}, "x": "2024-03-01", "x_sebelum": "2024-02-01"} -> penyumbang perubahan per dimensi."""
    d = _data()
    return jsonify(jelaskan.jelaskan(d.get("spec") or {}, d.get("x"), d.get("x_sebelum")))


@bp.route("/api/templat", methods=["POST"])
@_login()
def api_templat():
    """{"dataset_id": 13, "templat": "ringkasan", "ukuran": "total"} -> lembar kerja dibuat, susunan untuk kanvas."""
    d = _data()
    return jsonify(templat.buat(int(d.get("dataset_id") or 0), str(d.get("templat") or ""), str(d.get("ukuran") or "")))


@bp.route("/api/gambar", methods=["POST"])
@_login()
def api_unggah_gambar():
    """{"data": "data:image/png;base64,...."} -> {"id": "<32 hex>"} (gambar untuk objek dashboard)."""
    import base64
    import binascii
    teks = str(_data().get("data") or "")
    try:
        isi = base64.b64decode(teks.split(",", 1)[-1], validate=True)
    except (binascii.Error, ValueError):
        raise alat.InputSalah("Berkas gambar tidak terbaca.") from None
    return jsonify(id=objek.simpan_gambar(isi))


@bp.route("/gambar/<gid>")
def gambar(gid: str):
    """Sajikan gambar objek dashboard. Tanpa login agar tampil juga di dashboard sematan (id tak bisa ditebak)."""
    from flask import Response
    hasil = objek.baca_gambar(gid)
    if hasil is None:
        return Response("Tidak ada", status=404, mimetype="text/plain")
    isi, mime = hasil
    r = Response(isi, mimetype=mime)
    r.headers["Cache-Control"] = "public, max-age=31536000, immutable"      # id = hash isi: tidak pernah berubah
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return r


@bp.route("/api/prep/pratinjau", methods=["POST"])
@_login()
def api_prep_pratinjau():
    d = _data()
    return jsonify(prep.pratinjau(int(d.get("dataset_id") or 0), d.get("langkah") or []))


@bp.route("/api/prep/simpan", methods=["POST"])
@_login()
def api_prep_simpan():
    d = _data()
    return jsonify(prep.simpan(int(d.get("dataset_id") or 0), d.get("langkah") or [], str(d.get("nama", ""))))


@bp.route("/api/alur/pratinjau", methods=["POST"])
@_login()
def api_alur_pratinjau():
    d = _data()
    return jsonify(alur.pratinjau(d.get("graf"), d.get("node")))


@bp.route("/api/alur/dari-langkah", methods=["POST"])
@_login()
def api_alur_dari_langkah():
    """Alur klasik (daftar langkah) dibuka sebagai graf di kanvas; hasilnya sama karena urutan langkah dipertahankan."""
    d = _data()
    from sps_ai import alat
    dataset_id = int(d.get("dataset_id") or 0)
    langkah = d.get("langkah") or []
    if not dataset_id or not isinstance(langkah, list):
        raise alat.InputSalah("Pilih data asal dan susun langkahnya dulu.")
    graf = alur.dari_langkah(dataset_id, langkah, str(d.get("nama") or "hasil"))
    alur.periksa(graf)                                       # tolak langkah yang tidak sah dengan pesan yang sama seperti di kanvas
    return jsonify(graf=graf)


@bp.route("/api/alur/simpan", methods=["POST"])
@_login()
def api_alur_simpan():
    d = _data()
    if d.get("semua"):
        return jsonify(alur.simpan_semua(d.get("graf")))
    return jsonify(alur.simpan(d.get("graf"), d.get("hasil"), d.get("nama")))


@bp.route("/api/alur/profil", methods=["POST"])
@_login()
def api_alur_profil():
    """Profil kolom pada node mana pun (PK 3.5): baris, null, unik, min/maks, 5 nilai teratas; dibaca lewat RLS pengguna."""
    d = _data()
    return jsonify(profil.profil(d.get("graf"), d.get("node"), d.get("kolom")))


@bp.route("/api/alur/saran", methods=["POST"])
@_login()
def api_alur_saran():
    """Saran AI langkah pembersihan untuk satu node (PK 3.6). Profil dihitung ulang di server (RLS); tanpa usulan sah -> daftar kosong + pesan jujur."""
    d = _data()
    p = profil.profil(d.get("graf"), d.get("node"), d.get("kolom"))
    hasil = saran_ai.sarankan(p, g.user.username, bool(d.get("nilai")))
    if not hasil:
        return jsonify(node=p["node"], saran=[], pesan="Tidak ada saran: model AI belum aktif, gagal menjawab, atau datanya sudah tampak bersih.")
    return jsonify(node=p["node"], **hasil)


@bp.route("/api/alur/ml_prediksi", methods=["POST"])
@_login()
def api_alur_ml_prediksi():
    """"Coba Prediksi" (PK B): latih 2-3 pendekatan (regresi/klasifikasi sederhana) untuk satu kolom target dari
    node HASIL. AI (pola saran_ai.py) menjelaskan hasil dalam bahasa biasa; metrik teknis tidak pernah dikirim
    ke klien."""
    d = _data()
    return jsonify(ml_prediksi.latih(d.get("graf"), d.get("node"), str(d.get("kolom_target") or ""), g.user.username))


@bp.route("/api/alur/muat", methods=["GET"])
@_login()
def api_alur_muat():
    return jsonify(alur.muat(int(request.args.get("dataset_id") or 0)))


@bp.route("/api/alur/ekspor", methods=["POST"])
@_login()
def api_alur_ekspor():
    """Ekspor graf alur v2 sebagai berkas .ald (PK 3.10): {graf, judul, sandi?, catatan?} -> unduhan berkas."""
    from sps_izin import data as izin
    if pesan := izin.tolak("tampilan"):
        return jsonify(error=pesan), 403
    import base64

    from flask import Response
    from sps_berkas import alur as alur_berkas

    d = _data()
    nama, isi, manifest = alur_berkas.ekspor(d.get("graf"), str(d.get("judul") or ""), g.user.username,
                                             d.get("sandi") or None, str(d.get("catatan") or ""))
    if d.get("base64"):          # klien yang tidak bisa membaca unduhan biner (mis. uji) boleh minta base64
        return jsonify(nama=nama, isi=base64.b64encode(isi).decode(), manifest=manifest)
    return Response(isi, mimetype="application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="{nama}"', "X-Nama-Berkas": nama})


@bp.route("/api/alur/impor", methods=["POST"])
@_login()
def api_alur_impor():
    """Impor berkas .ald alur v2 (PK 3.10): {isi (base64), sandi?, peta_dataset?, judul?}.

    peta_dataset: {id_node_sumber: dataset_id_tujuan}, dipilih pengimpor sendiri. Tanpa pemetaan lengkap:
    `selesai: false` + daftar sumber yang masih perlu dipetakan (dataset_id/nama di berkas HANYA saran,
    tidak pernah dipercaya); dengan pemetaan lengkap: graf divalidasi ulang & dikembalikan (`selesai: true`)."""
    import base64
    import binascii

    from sps_berkas import alur as alur_berkas

    d = _data()
    try:
        data = base64.b64decode(str(d.get("isi") or ""), validate=True)
    except (binascii.Error, ValueError):
        raise alat.InputSalah("Berkas .ald tidak terbaca.") from None
    peta = d.get("peta_dataset") or {}
    if not isinstance(peta, dict):
        raise alat.InputSalah("Pemetaan dataset tidak valid.")
    return jsonify(alur_berkas.impor(data, d.get("sandi") or None, peta, g.user.username, d.get("judul")))


# --- Pemasangan --------------------------------------------------------------------------
def daftarkan(app) -> None:
    """FLASK_APP_MUTATOR: halaman /studio/ + menu navbar."""
    app.register_blueprint(bp)
    try:
        from superset.extensions import appbuilder
        appbuilder.add_link(MENU, href="/studio/", label=MENU)
    except Exception:  # noqa: BLE001 - menu gagal tidak boleh mematikan Superset
        log.exception("ALDx Studio: gagal menambah menu")


def siapkan() -> str:
    """Izin menu Studio untuk Admin & pegawai (dipanggil build-dashboards)."""
    from superset import db, security_manager as sm
    pv = sm.add_permission_view_menu("menu_access", MENU)
    for nama in ["Admin", *ROLE_MENU]:
        role = sm.add_role(nama)
        if pv not in role.permissions:
            sm.add_permission_role(role, pv)
    from superset.connectors.sqla.models import RowLevelSecurityFilter
    from sps_studio.ramalan import NAMA_RLS, NAMA_RLS_LAMA
    lama = db.session.query(RowLevelSecurityFilter).filter_by(name=NAMA_RLS_LAMA).one_or_none()
    if lama is not None and not db.session.query(RowLevelSecurityFilter).filter_by(name=NAMA_RLS).first():
        lama.name = NAMA_RLS                         # aturan RLS ramalan: nama lama SPS -> ALDx
    db.session.commit()
    return f"izin menu '{MENU}' untuk Admin & {', '.join(ROLE_MENU)}"
