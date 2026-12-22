"""Ekspor & impor berkas .ald untuk alur persiapan data v2 (graf) — Fase 3 PK 3.10.

Memakai wadah biner yang sama dengan .ald/.aldx dashboard (`sandi.py`: AES-256-GCM + tanda tangan HMAC,
lihat `paket.py`), tetapi isinya bukan definisi Superset: hanya graf alur (`sps_studio/alur.py`).

Isi ZIP di dalam berkas (sebelum dienkripsi):
    manifest.json   format, jenis="alur", versi_format, versi_graf, judul, catatan, pembuat, waktu,
                    daftar node sumber (id node + dataset_id & nama/skema DI SERVER PEMBUAT — hanya INFO)
    graf.json        graf alur v2 apa adanya (dataset_id node sumber = id di server PEMBUAT)

Berkas .ald alur tidak pernah membawa data, alamat server, atau koneksi — sama seperti .ald dashboard.

Node ml_prediksi (PK B, "Coba Prediksi" - lihat `sps_studio/ml_prediksi.py`) ikut terekspor/terimpor apa adanya:
tidak punya dataset_id (jadi tidak perlu dipetakan di `impor()`) dan validasinya memakai `alur.periksa()` yang
sama dengan node lain, tanpa kode khusus di sini.

Zona (PK D, pengelompokan visual node di kanvas): `graf["zona"]` dan `zona_id` tiap node ikut terbawa apa
adanya lewat `graf.json` (tidak diapit logika khusus di sini; `_buka`/`ekspor`/`impor` memperlakukan seluruh
`graf` sebagai data opak selain memvalidasinya lewat `alur_v2.periksa`). Berkas .ald versi lama yang tidak
mengenal field ini tetap bisa diimpor tanpa galat karena field itu opsional di `alur_v2.periksa`.

Keamanan impor (K4 — jangan percaya mesin lain):
    `dataset_id` yang tercatat di berkas (baik di `graf.json` maupun `manifest.json`) HANYA informasi
    untuk ditampilkan/disarankan ke pengguna. `impor()` TIDAK PERNAH memakainya untuk memilih dataset: tiap
    node sumber harus dipetakan eksplisit lewat `peta_dataset` ({id_node: dataset_id_tujuan}) yang
    diverifikasi ulang terhadap server tujuan lewat `alat._dataset` (memeriksa dataset itu ADA dan BOLEH
    diakses pengguna pengimpor). Tanpa pemetaan lengkap, `impor()` tidak mengubah apa pun: ia mengembalikan
    daftar node sumber yang masih perlu dipetakan (+ saran dataset BERDASARKAN NAMA, tetap dibatasi dataset
    milik pengguna pengimpor sendiri — tetap sekadar saran, bukan kepercayaan). Graf hasil pemetaan tetap
    diperiksa ulang lewat `alur.periksa()` (batas node, asiklik, satu database, dst).
"""

from __future__ import annotations

import io
import json
import logging
import re
import zipfile
from datetime import datetime, timezone
from typing import Any

import sps_audit
from sps_ai import alat
from sps_berkas import sandi
from sps_berkas.sandi import GalatBerkas
from sps_studio import alur as alur_v2

log = logging.getLogger(__name__)

FORMAT = "ald"
JENIS = "alur"
VERSI_FORMAT = 1
MAKS_ISI_MB = 16          # graf alur kecil (<= 20 node): batas longgar, cukup untuk mencegah "zip bomb"


def _nama_berkas(judul: str) -> str:
    dasar = re.sub(r"[^A-Za-z0-9._-]+", "-", judul).strip("-")[:80] or "alur"
    return f"{dasar}.{FORMAT}"


def _info_sumber(graf: dict) -> list[dict]:
    """Info node sumber HANYA untuk ditampilkan; impor tidak pernah memakainya untuk memilih dataset tujuan."""
    hasil = []
    for n in graf.get("node") or []:
        if not isinstance(n, dict) or n.get("jenis") != "sumber":
            continue
        nama = skema = None
        try:
            t = alat._dataset(int(n.get("dataset_id") or 0))
            nama, skema = t.table_name, t.schema
        except Exception:  # noqa: BLE001 - dataset pembuat sudah tak ada/tak boleh diakses: tetap catat id saja
            pass
        hasil.append({"id_node": n.get("id"), "dataset_id": int(n.get("dataset_id") or 0), "nama": nama, "skema": skema})
    return hasil


def ekspor(graf: Any, judul: str, pengguna: str, kata_sandi: str | None = None, catatan: str = "") -> tuple[str, bytes, dict]:
    """Validasi graf lalu bungkus sebagai .ald. Kembalikan (nama berkas, isi, manifest)."""
    if not alur_v2.adalah_graf(graf):
        raise alat.InputSalah("Alur bukan graf versi 2 (simpan dulu sebagai graf sebelum mengekspor).")
    ind = alur_v2.periksa(graf, lambda i: alat._dataset(i).database_id)      # tolak graf tak sah sebelum dibungkus
    if kata_sandi is not None and len(kata_sandi) < sandi.SANDI_MIN:
        raise GalatBerkas(f"Kata sandi minimal {sandi.SANDI_MIN} karakter.")
    judul = (judul or "alur").strip()[:200] or "alur"
    manifest = {
        "format": FORMAT, "jenis": JENIS, "versi_format": VERSI_FORMAT, "versi_graf": graf.get("versi"),
        "judul": judul, "catatan": catatan[:2000], "dibuat_oleh": pengguna,
        "dibuat": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "jumlah_node": len(graf.get("node") or []), "hasil": list(ind["hasil"]), "sumber": _info_sumber(graf),
    }
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=1))
        z.writestr("graf.json", json.dumps(graf, ensure_ascii=False))
    berkas = sandi.bungkus(zbuf.getvalue(), FORMAT, kata_sandi or None)
    log.info("ALDx berkas: %s mengekspor alur '%s' (%d node, sandi=%s)",
             pengguna, judul, manifest["jumlah_node"], bool(kata_sandi))
    sps_audit.catat("berkas", "Ekspor alur", judul, {"node": manifest["jumlah_node"], "sandi": bool(kata_sandi)}, oleh=pengguna)
    return _nama_berkas(judul), berkas, manifest


def _buka(data: bytes, kata_sandi: str | None) -> tuple[dict, dict, dict, bool]:
    """Buka wadah (sandi.py) lalu ZIP; validasi dasar SEBELUM dipercaya (jenis, ukuran, bentuk graf)."""
    kepala, isi, terverifikasi = sandi.buka(data, kata_sandi)
    try:
        z = zipfile.ZipFile(io.BytesIO(isi))
    except zipfile.BadZipFile as exc:
        raise GalatBerkas("Isi berkas rusak.") from exc
    if sum(i.file_size for i in z.infolist()) > MAKS_ISI_MB * 1024 * 1024:
        raise GalatBerkas("Isi berkas terlalu besar.")
    daftar = set(z.namelist())
    if "manifest.json" not in daftar or "graf.json" not in daftar:
        raise GalatBerkas("Berkas tidak punya manifest/graf alur.")
    try:
        manifest = json.loads(z.read("manifest.json"))
        graf = json.loads(z.read("graf.json"))
    except ValueError as exc:
        raise GalatBerkas("Isi berkas rusak.") from exc
    if not isinstance(manifest, dict) or manifest.get("format") != FORMAT or manifest.get("jenis") != JENIS:
        raise GalatBerkas("Berkas ini bukan berkas alur (.ald).")
    if not isinstance(graf, dict) or not isinstance(graf.get("node"), list) or not (1 <= len(graf["node"]) <= alur_v2.MAKS_NODE):
        raise GalatBerkas("Graf alur di berkas tidak sah.")
    return kepala, manifest, graf, terverifikasi


def periksa(data: bytes, kata_sandi: str | None = None) -> dict:
    """Ringkasan berkas tanpa mengubah apa pun (dipakai layar impor sebelum memetakan dataset)."""
    kepala, manifest, graf, terverifikasi = _buka(data, kata_sandi)
    return {"kepala": kepala, "manifest": manifest, "terverifikasi": terverifikasi,
            "jumlah_node": len(graf["node"]), "sumber": manifest.get("sumber") or []}


def impor(data: bytes, kata_sandi: str | None, peta_dataset: dict[str, int] | None, pengguna: str,
          judul: str | None = None) -> dict:
    """Buka berkas & petakan tiap node sumber ke dataset_id TUJUAN yang dipilih & boleh diakses `pengguna`.

    `peta_dataset`: {id_node_sumber: dataset_id tujuan}. Node sumber yang belum dipetakan: impor BELUM
    selesai (`selesai: False`), dikembalikan sebagai daftar `sumber` (+ saran berdasarkan nama, dibatasi
    dataset milik `pengguna` sendiri) agar pemanggil bisa menanyakannya lebih dulu -- tidak ada yang
    disimpan/diubah pada percobaan ini. Dataset_id/nama yang tercatat DI BERKAS tidak pernah dipercaya
    untuk memilih dataset: hanya dipakai sebagai saran yang tetap diverifikasi ulang."""
    kepala, manifest, graf, terverifikasi = _buka(data, kata_sandi)
    peta = {}
    for k, v in (peta_dataset or {}).items():
        try:
            peta[str(k)] = int(v)
        except (TypeError, ValueError):
            raise alat.InputSalah("Pemetaan dataset tidak valid.") from None

    id_sumber = [str(n.get("id")) for n in graf["node"] if isinstance(n, dict) and n.get("jenis") == "sumber"]
    belum = [nid for nid in id_sumber if nid not in peta]
    if belum:
        info = {str(s.get("id_node")): s for s in manifest.get("sumber") or [] if isinstance(s, dict)}
        boleh = {d["nama"]: d["id"] for d in alat.daftar_dataset(batas=10000)}       # hanya milik `pengguna`
        return {"selesai": False, "terverifikasi": terverifikasi, "manifest": manifest,
                "sumber": [{"id_node": nid, "dataset_id": (info.get(nid) or {}).get("dataset_id"),
                           "nama": (info.get(nid) or {}).get("nama"), "skema": (info.get(nid) or {}).get("skema"),
                           "saran_dataset_id": boleh.get((info.get(nid) or {}).get("nama"))} for nid in belum]}

    node_baru = []
    for n in graf["node"]:
        if isinstance(n, dict) and n.get("jenis") == "sumber":
            tujuan = alat._dataset(peta[str(n.get("id"))])          # memeriksa dataset ADA & BOLEH diakses pengguna
            n = {**n, "dataset_id": tujuan.id}
        node_baru.append(n)
    graf_baru = {**graf, "node": node_baru}
    ind = alur_v2.periksa(graf_baru, lambda i: alat._dataset(i).database_id)   # ulangi SEMUA validasi graf (batas, asiklik, 1 database, ...)

    judul = (judul or manifest.get("judul") or "alur")
    log.info("ALDx berkas: %s mengimpor alur '%s' (%d node)", pengguna, judul, len(node_baru))
    sps_audit.catat("berkas", "Impor alur", judul, {"node": len(node_baru), "hasil": ind["hasil"]}, oleh=pengguna)
    return {"selesai": True, "terverifikasi": terverifikasi, "judul": judul, "graf": graf_baru, "hasil": ind["hasil"]}
