"""/desktop/api/live/*: ALDs menyusun chart di atas dataset ALDx tanpa mengunduh data.

Semua kueri dijalankan ALDx sebagai akun yang dipautkan (hak dataset dan RLS berlaku). Melihat hasil bukan
unduhan. `terbit` hanya membuat chart & dashboard di atas dataset yang sudah ada; tidak menyalin data.
Kontrak: docs/48-sambungan-aplikasi.md.
"""

from __future__ import annotations

import json
import logging
import math

from flask import g, jsonify, request

import sps_audit
from sps_desktop.tampilan import DITOLAK, _penyambung, bp

log = logging.getLogger(__name__)
MAKS_BADAN = 64 * 1024
MAKS_LEMBAR = 20
CSRF_BEBAS = ("api_live_kueri", "api_live_terbit")      # pengamannya token, bukan cookie
_JENIS = {"geo": "angka"}                               # kolom peta: koordinat angka; wilayah tetap teks


def _jalankan(fungsi):
    """Jalankan `fungsi(baris_perangkat, user)` sebagai akun yang dipautkan; galat jadi {"error": ...}."""
    from superset.exceptions import SupersetException
    from superset.utils.core import override_user

    from sps_ai import alat

    s = _penyambung()
    if s is None:
        return jsonify(error=DITOLAK), 403
    r, user = s
    with override_user(user):
        g._login_user = user
        try:
            return fungsi(r, user)
        except alat.IzinDitolak as exc:
            return jsonify(error=str(exc)), 403
        except (ValueError, TypeError, KeyError) as exc:        # termasuk alat.InputSalah
            return jsonify(error=str(exc)[:300]), 400
        except SupersetException as exc:
            log.warning("ALDs live: %s", exc)
            return jsonify(error=str(getattr(exc, "message", exc))[:300]), getattr(exc, "status", 400) or 400


def _badan() -> dict:
    if (request.content_length or 0) > MAKS_BADAN or len(request.get_data()) > MAKS_BADAN:
        raise ValueError("Permintaan terlalu besar.")
    d = request.get_json(silent=True)
    if not isinstance(d, dict):
        raise ValueError("Permintaan tidak sah.")
    return d


def _nilai(v):
    if isinstance(v, float) and not math.isfinite(v):
        return None                                             # NaN bukan JSON yang sah
    return v


def _rahasia() -> bool:
    from sps_kiriman import jalur
    return jalur.mode_rahasia()


@bp.route("/api/live/<int:dataset_id>")
def api_live(dataset_id: int):
    def kerja(_r, user):
        from sps_ai import alat
        from sps_kiriman import data as kiriman
        from sps_studio import bidang

        t = alat._dataset(dataset_id)
        kolom = []
        for c in sorted((c for c in t.columns if c.is_active is not False), key=lambda c: c.column_name.lower()):
            jenis = bidang._jenis(c)
            if jenis == "geo" and not c.is_numeric:
                jenis = "teks"
            elif "BOOL" in str(c.type or "").upper():
                jenis = "boolean"
            kolom.append({"nama": c.column_name, "jenis": _JENIS.get(jenis, jenis)})
        kiriman.tandai(user.username, [("dataset", t.id)], False)
        return jsonify(id=t.id, nama=t.table_name, kolom=kolom, rahasia=_rahasia())
    return _jalankan(kerja)


@bp.route("/api/live/<int:dataset_id>/kueri", methods=["POST"])
def api_live_kueri(dataset_id: int):
    def kerja(_r, _user):
        from sps_studio import lembar

        t, spek = lembar.dari_dict({**_badan(), "dataset_id": dataset_id})
        lembar.periksa_tanda(spek)
        hasil = lembar.jalankan(t, spek)
        kolom = list(dict.fromkeys([p.label for p in spek.dimensi] + [p.label for p in spek.ukuran_semua]))
        # X4: beri tahu bila hasil berhenti di batas baris (jangan dikira seluruh data)
        return jsonify(kolom=kolom, baris=[[_nilai(b.get(k)) for k in kolom] for b in hasil["baris"]],
                       terpotong=bool(spek.batas) and len(hasil["baris"]) >= spek.batas, batas=spek.batas, rahasia=_rahasia())
    return _jalankan(kerja)


@bp.route("/api/live/<int:dataset_id>/nilai")
def api_live_nilai(dataset_id: int):
    def kerja(_r, _user):
        from sps_ai import alat
        from sps_studio import lembar

        t = alat._dataset(dataset_id)
        return jsonify(nilai=[_nilai(v) for v in lembar.nilai_unik(t, str(request.args.get("kolom", ""))[:250])])
    return _jalankan(kerja)


def susun_berkas(d: dict) -> tuple[dict, list[str]]:
    """Badan `terbit` -> bentuk berkas .aldx tanpa data (dipakai pembuat chart/dashboard yang sama).
    Memvalidasi setiap lembar sebagai pengguna aktif: dataset, kolom, dan jenis chart harus sah."""
    from sps_studio import lembar

    daftar = d.get("lembar")
    if not isinstance(daftar, list) or not 1 <= len(daftar) <= MAKS_LEMBAR:
        raise ValueError(f"Kirim 1 sampai {MAKS_LEMBAR} lembar.")
    berkas, dataset, peta = {}, [], {}
    for i, isi in enumerate(daftar):
        if not isinstance(isi, dict) or not isinstance(isi.get("spek"), dict):
            raise ValueError("Lembar tidak sah.")
        t, spek = lembar.dari_dict({**isi["spek"], "dataset_id": isi.get("dataset_id")})
        lembar.periksa_tanda(spek)
        nama = f"lembar-{i:02d}"
        peta[str(isi.get("id"))] = nama
        berkas[f"studio/{nama}.json"] = json.dumps({**isi["spek"], "dataset_uuid": str(t.uuid)}).encode()
        dataset.append(t.table_name)
    dasbor = d.get("dasbor")
    if isinstance(dasbor, dict) and isinstance(dasbor.get("kartu"), list):
        kartu = [{**k, "lembar": peta.get(str(k.get("lembar")), "")} if isinstance(k, dict) and "lembar" in k else k
                 for k in dasbor["kartu"]]
        berkas["studio/dasbor.json"] = json.dumps({"judul": str(d.get("judul") or "")[:250], "kartu": kartu}).encode()
    return berkas, sorted(set(dataset))


def buat(d: dict) -> dict:
    """Buat chart & dashboard sebagai pengguna aktif. Dipanggil langsung atau saat penyetuju menyetujui."""
    from sps_berkas import studio

    berkas, _ = susun_berkas(d)
    judul = str(d.get("judul") or "Dari ALDs")[:250]
    charts, dilewati = studio.buat_chart(berkas, {})
    if not charts:
        raise ValueError("; ".join(dilewati) or "Tidak ada chart yang bisa dibuat.")
    dasbor, gagal = studio.buat_dashboard(berkas, charts, judul)
    return {"jenis": "dashboard" if dasbor else "chart", "judul": judul, "dataset": [],
            "objek": dasbor + charts, "dilewati": dilewati + gagal,
            "alamat": (dasbor or charts)[0]["alamat"]}


@bp.route("/api/live/terbit", methods=["POST"])
def api_live_terbit():
    def kerja(r, user):
        from superset import security_manager as sm

        from sps_kiriman import data as kiriman, jalur

        if not (sm.can_access("can_write", "Chart") and sm.can_access("can_write", "Dashboard")):
            return jsonify(error="Akun ini tidak boleh membuat chart atau dashboard."), 403
        d = _badan()
        _, dataset = susun_berkas(d)                    # ditolak sekarang juga bila tidak sah
        judul = str(d.get("judul") or "Dari ALDs")[:250]
        isi = json.dumps(d, ensure_ascii=False).encode()
        if kiriman.perlu_persetujuan(user):
            kid = kiriman.antre(user, "ALDs", r.perangkat, sps_audit._alamat(), "live", judul, isi,
                                {"dataset": dataset})
            return jalur.jawaban_menunggu(kid, judul, "dashboard")
        hasil = buat(d)
        kiriman.catat_langsung(user, "ALDs", r.perangkat, sps_audit._alamat(), "live", judul, isi, hasil)
        sps_audit.catat("desktop", "Terbitkan chart live dari ALDs", judul, {"perangkat": r.perangkat},
                        oleh=user.username)
        return jsonify(status="ok", alamat=hasil["alamat"], dilewati=hasil["dilewati"])
    return _jalankan(kerja)
