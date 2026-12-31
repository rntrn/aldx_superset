"""Halaman /ml/ dan API-nya. Data selalu dibaca sebagai pengguna yang login (izin dataset + RLS)."""

from __future__ import annotations

import sps_peran

import sps_csv
import base64
import binascii
from pathlib import Path

from flask import Blueprint, current_app, g, jsonify, redirect, render_template_string, request, send_from_directory

import sps_audit
from sps_berkas.sandi import GalatBerkas
from sps_izin import data as sps_izin
from sps_ml import alur, model, pelari

FOLDER = Path(__file__).resolve().parent
bp = Blueprint("sps_ml", __name__, url_prefix="/ml")


@bp.after_request
def _tanpa_csv(jawaban):
    """Hasil tetap tampil di layar; salinan CSV utuhnya hanya dikirim ke yang boleh mengunduh data."""
    isi = jawaban.get_json(silent=True) if jawaban.is_json else None
    if isinstance(isi, dict) and isi.get("csv") and not sps_izin.boleh("data"):
        jawaban.set_data(current_app.json.dumps({**isi, "csv": ""}))
    return jawaban
MAKS_BARIS = 20_000
MAKS_KODE = 20_000


@bp.before_request
def _wajib_login():
    from flask_login import current_user
    if not current_user.is_authenticated:
        return (jsonify(error="Silakan login"), 401) if "/api/" in request.path else redirect("/login/?next=/ml/")
    return None


@bp.errorhandler(model.Salah)
def _salah(e):
    return jsonify(error=str(e)), 400


def boleh_skrip() -> bool:
    """Menjalankan kode sendiri: fitur harus dinyalakan Superadmin, dan peran pengguna termasuk yang diizinkan."""
    from sps_server import penyimpanan
    atur = penyimpanan.nilai_semua()
    peran = {sps_peran.nama(p) for p in atur.get("ml.skrip_peran") or ["Admin"]}
    return bool(atur.get("ml.skrip_aktif", False)) and bool({r.name for r in g.user.roles} & peran)


def _dataset(dataset_id):
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import SqlaTable
    t = db.session.get(SqlaTable, int(dataset_id)) if str(dataset_id or "").isdigit() else None
    if t is None or not sm.can_access_datasource(t):
        raise model.Salah("Dataset tidak ditemukan atau tidak boleh Anda akses.")
    return t


def baca(t, kolom: list[str], maks: int = MAKS_BARIS):
    """Baris dataset lewat jalur kueri Superset, sehingga RLS pengguna berlaku."""
    ada = {c.column_name for c in t.columns}
    kolom = [c for c in dict.fromkeys(kolom) if c in ada] or [c.column_name for c in t.columns]
    r = t.query({"columns": kolom, "metrics": None, "row_limit": maks, "is_timeseries": False, "filter": [],
                 "from_dttm": None, "to_dttm": None, "extras": {}, "orderby": []})
    if r.error_message:
        raise model.Salah("Data tidak bisa dibaca: " + str(r.error_message)[:200])
    return r.df


def _tabel(df, batas=100) -> dict:
    potong = df.head(batas)
    return {"kolom": [str(c) for c in potong.columns],
            "baris": potong.astype(object).where(potong.notna(), None).astype(str).values.tolist(), "total": len(df)}


@bp.route("/")
def halaman():
    from flask_wtf.csrf import generate_csrf
    return render_template_string((FOLDER / "halaman.html").read_text(encoding="utf-8"), csrf=generate_csrf(),
                                  app_name=current_app.config.get("APP_NAME", "ALDx"))


@bp.route("/static/<path:nama>")
def statis(nama):
    return send_from_directory(FOLDER / "static", nama)


@bp.route("/api/awal")
def api_awal():
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import SqlaTable
    dataset = [{"id": t.id, "nama": t.table_name, "kolom": [c.column_name for c in t.columns]}
               for t in db.session.query(SqlaTable).order_by(SqlaTable.table_name).limit(500) if sm.can_access_datasource(t)]
    return jsonify(dataset=dataset, algoritme=model.ALGORITME, skrip={"boleh": boleh_skrip(), **pelari.keadaan()},
                   model_alur={k: {"nama": v[0], "tugas": v[1]} for k, v in alur.MODEL.items()},
                   klaster=alur.KLASTER, anomali=alur.ANOMALI, jelajah=alur.JELAJAH, setel=sorted(alur.KISI), maks_baris=alur.MAKS_BARIS)


@bp.route("/media")
def halaman_media():
    from flask_wtf.csrf import generate_csrf
    return render_template_string((FOLDER / "media.html").read_text(encoding="utf-8"), csrf=generate_csrf())


@bp.route("/api/gambar", methods=["POST"])
def api_gambar():
    from sps_ml import media
    if (request.content_length or 0) > 40 * 1024 * 1024:
        return jsonify(error="Unggahan lebih dari 40 MB. Kurangi jumlah atau ukuran gambar."), 413
    try:
        berkas = [(f.filename or "gambar", f.read(media.MAKS_BYTE_GAMBAR + 1)) for f in request.files.getlist("gambar")[:media.MAKS_GAMBAR + 1]]
        return jsonify(media.analisis_gambar(berkas))
    except media.Salah as e:
        return jsonify(error=str(e)), 400


@bp.route("/api/sekuens", methods=["POST"])
def api_sekuens():
    from sps_ml import media
    d = request.get_json(silent=True) or {}
    try:
        return jsonify(media.analisis_sekuens(str(d.get("teks") or ""), str(d.get("motif") or "")))
    except media.Salah as e:
        return jsonify(error=str(e)), 400


@bp.route("/api/alur", methods=["POST"])
def api_alur():
    d = request.get_json(silent=True)
    d = d if isinstance(d, dict) else {}
    dipakai = []

    def sumber(dataset_id, maks):
        t = _dataset(dataset_id)
        dipakai.append(t.table_name)
        return baca(t, [], maks)

    try:
        hasil = alur.jalankan(d, sumber)
    except model.Salah:
        raise
    except (ValueError, TypeError, KeyError) as e:       # data tidak cocok dengan model: pesan, bukan galat 500
        return jsonify(error="Alur tidak bisa dihitung: " + str(e).splitlines()[0][:250]), 400
    sps_audit.catat("data", "Jalankan alur ML", ", ".join(dipakai), {"baris": hasil["data"]["baris"]})
    return jsonify(hasil)


@bp.route("/api/alur/ekspor", methods=["POST"])
def api_alur_ekspor():
    from sps_ml import berkas
    if pesan := sps_izin.tolak("tampilan"):
        return jsonify(error=pesan), 403
    d = request.get_json(silent=True)
    d = d if isinstance(d, dict) else {}
    nama_ds = _dataset(d.get("dataset_id")).table_name if d.get("dataset_id") else ""
    try:
        nama, isi = berkas.ekspor(d.get("graf"), str(d.get("judul") or ""), nama_ds, g.user.username, str(d.get("sandi") or "") or None)
    except GalatBerkas as e:
        return jsonify(error=str(e)), 400
    return jsonify(nama=nama, isi=base64.b64encode(isi).decode())


@bp.route("/api/alur/impor", methods=["POST"])
def api_alur_impor():
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import SqlaTable
    from sps_ml import berkas
    d = request.get_json(silent=True)
    d = d if isinstance(d, dict) else {}
    try:
        data = base64.b64decode(str(d.get("isi") or "")[:3_000_000], validate=True)
        boleh = {t.table_name: t.id for t in db.session.query(SqlaTable).limit(2000) if sm.can_access_datasource(t)}
        return jsonify(berkas.impor(data, str(d.get("sandi") or "") or None, boleh, g.user.username))
    except (GalatBerkas, binascii.Error) as e:
        return jsonify(error=str(e) if isinstance(e, GalatBerkas) else "Berkas tidak terbaca."), 400


def _boleh_simpan() -> None:
    from superset import security_manager as sm
    if not sm.can_access("can_write", "Dataset"):
        raise model.Salah("Peran Anda tidak boleh membuat dataset. Minta Admin, atau unduh hasilnya sebagai CSV.")


@bp.route("/api/tersimpan")
def api_tersimpan():
    from sps_ml import simpan
    return jsonify(daftar=simpan.daftar(g.user.username))


@bp.route("/api/tersimpan", methods=["POST"])
def api_simpan():
    from sps_ml import simpan, tugas
    _boleh_simpan()
    d = request.get_json(silent=True)
    d = d if isinstance(d, dict) else {}
    nomor = simpan.catat(d.get("graf"), str(d.get("nama") or ""), str(d.get("jadwal") or ""), g.user.username)
    tugas.kirim(nomor)
    return jsonify(id=nomor)


@bp.route("/api/tersimpan/<int:nomor>", methods=["POST"])
def api_tersimpan_ubah(nomor: int):
    from sps_ml import simpan, tugas
    _boleh_simpan()
    d = request.get_json(silent=True)
    d = d if isinstance(d, dict) else {}
    aksi = str(d.get("aksi") or "")
    simpan.milik(nomor, g.user.username)
    if aksi == "hapus":
        simpan.hapus(nomor)
    elif aksi == "jalankan":
        simpan.ubah(nomor, status="antre", pesan=None)
        tugas.kirim(nomor)
    elif aksi in simpan.JADWAL:
        simpan.ubah(nomor, jadwal=aksi)
    else:
        raise model.Salah("Aksi tidak dikenal.")
    return jsonify(ok=True)


def _model_cepat(df, cara: str, target: str, fitur: list[str], k) -> dict:
    """Model cepat = alur kanvas tiga kotak (data, kolom, model) sehingga hitungannya sama persis."""
    import io

    import pandas as pd

    jenis, nama = {"m:": "model", "k:": "klaster", "a:": "anomali"}[cara[:2]], cara[2:]
    simpul = {"id": "m", "jenis": jenis, "atur": {"algoritme": nama, "cara": nama, "fitur": fitur, "k": k, "tetangga": k}}
    node = [{"id": "d", "jenis": "data", "atur": {}}, simpul]
    sisi = [["d", "m"]]
    if jenis == "model":
        node += [{"id": "k", "jenis": "kolom", "atur": {"target": target, "fitur": fitur}}, {"id": "p", "jenis": "prediksi", "atur": {}}]
        sisi = [["d", "k"], ["k", "m"], ["m", "p"]]
    try:
        h = alur.jalankan({"node": node, "sisi": sisi}, lambda *_: df)
    except model.Salah:
        raise
    except (ValueError, TypeError, KeyError) as e:
        raise model.Salah("Tidak bisa dihitung: " + str(e).splitlines()[0][:250]) from None
    hasil = pd.read_csv(io.StringIO(h["csv"]))
    keluar = {"csv": h["csv"], "contoh": _tabel(hasil), "ringkasan": None, "pengaruh": [],
              "baris_dibaca": len(df), "batas_baris": MAKS_BARIS}
    if jenis == "model":
        t = h["terawasi"]
        keluar.update(metrik={**t["model"][0]["metrik"], "baris_latih": t["baris_latih"], "baris_uji": t["baris_uji"]},
                      pengaruh=t["pengaruh"], catatan=" ".join([t["banding"], *t["peringatan"]]))
    else:
        r = h["tanpa_target"][0]
        angka = {"jumlah_kelompok": len(r["ringkasan"]["baris"])} if jenis == "klaster" else {"baris_tidak_lazim": r["anomali"]}
        if "siluet" in r:
            angka["siluet"] = r["siluet"]
        keluar.update(metrik={**angka, "baris": len(df)}, catatan=" ".join(r["peringatan"]) or r["cara"],
                      ringkasan=r["ringkasan"] if jenis == "klaster" else None)
    return keluar


@bp.route("/api/latih", methods=["POST"])
def api_latih():
    d = request.get_json(silent=True)
    d = d if isinstance(d, dict) else {}
    t = _dataset(d.get("dataset_id"))
    fitur = d.get("fitur") if isinstance(d.get("fitur"), list) else []
    fitur = [f for f in fitur if isinstance(f, str)][:50]
    target = str(d.get("target") or "")
    if not fitur:
        raise model.Salah("Pilih minimal satu fitur.")
    df = baca(t, fitur + ([target] if target else []))
    cara = str(d.get("algoritme") or "")
    if cara[:2] in ("m:", "k:", "a:"):
        return jsonify(_model_cepat(df, cara, target, fitur, d.get("k")))
    r = model.jalankan(df, str(d.get("algoritme") or ""), target, fitur, int(d["k"]) if str(d.get("k", "")).isdigit() else 5)
    hasil = r.pop("hasil")
    ringkasan = r.pop("ringkasan")
    return jsonify(**r, contoh=_tabel(hasil), csv=sps_csv.aman_df(hasil).to_csv(index=False),
                   ringkasan=None if ringkasan is None else _tabel(ringkasan), baris_dibaca=len(df), batas_baris=MAKS_BARIS)


@bp.route("/api/skrip", methods=["POST"])
def api_skrip():
    if not boleh_skrip():
        return jsonify(error="Menjalankan skrip dimatikan atau peran Anda belum diizinkan (Pusat Kendali)."), 403
    d = request.get_json(silent=True)
    d = d if isinstance(d, dict) else {}
    bahasa = "r" if d.get("bahasa") == "r" else "python"
    kode = str(d.get("kode") or "")
    if not kode.strip() or len(kode) > MAKS_KODE:
        raise model.Salah("Skrip kosong atau terlalu panjang.")
    keadaan = pelari.keadaan()
    if not keadaan["hidup"] or (bahasa == "r" and not keadaan["r"]):
        raise model.Salah("R belum terpasang." if keadaan["hidup"] else "Wadah ml belum menyala (docker compose up -d ml).")
    t = _dataset(d.get("dataset_id"))
    df = baca(t, [])
    sps_audit.catat("data", f"Jalankan skrip {bahasa}", t.table_name, {"baris": len(df), "kode": kode[:2000]})
    return jsonify(**pelari.jalankan(bahasa, kode, df.to_csv(index=False)), baris_dibaca=len(df))
