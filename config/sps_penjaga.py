"""Penjaga masukan untuk alamat buatan ALDx: permintaan yang bentuknya salah dijawab 400, bukan galat server (500).

Ditolak: karakter NUL di alamat/isian, badan JSON yang rusak atau bukan objek ({...}).
"""

from __future__ import annotations

from flask import jsonify, request

PESAN = "Data yang dikirim tidak dikenali. Muat ulang halaman lalu coba lagi."


def pasang(app) -> None:
    @app.before_request
    def _periksa_masukan():
        fungsi = app.view_functions.get(request.endpoint or "")
        if fungsi is None or not str(getattr(fungsi, "__module__", "")).startswith("sps"):
            return None
        if any("\x00" in k or "\x00" in v for k, v in request.args.items(multi=True)):
            return jsonify(error=PESAN), 400
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.mimetype == "application/json":
            if not request.get_data(cache=True).strip():
                return None
            isi = request.get_json(silent=True)
            if not isinstance(isi, dict):
                return jsonify(error=PESAN), 400
            riwayat = isi.get("riwayat")                     # percakapan asisten: daftar {role, content}
            if riwayat is not None and not (isinstance(riwayat, list) and all(isinstance(m, dict) for m in riwayat)):
                return jsonify(error=PESAN), 400
        return None
