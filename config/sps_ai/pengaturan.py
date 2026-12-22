"""Membaca pengaturan asisten AI dari config/ai.yaml (+ API key dari .env)."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

AI_YAML = Path(os.environ.get("AI_CONFIG") or Path(__file__).resolve().parent.parent / "ai.yaml")


@dataclass(frozen=True)
class ModelAI:
    id: str
    nama: str
    base_url: str
    model: str
    api_key: str           # kosong untuk model lokal
    kirim_data: bool
    token: str = ""        # token server LOKAL (mis. LM Studio "Require Authentication"); model tetap dianggap lokal

    @property
    def kunci(self) -> str:
        """Nilai header Authorization: key cloud, atau token server lokal."""
        return self.api_key or self.token

    @property
    def publik(self) -> dict:
        """Info yang aman ditampilkan ke browser (tanpa key/alamat)."""
        return {"id": self.id, "nama": self.nama, "kirim_data": self.kirim_data}


@dataclass(frozen=True)
class Pengaturan:
    model: list[ModelAI]
    bawaan: str
    peran_boleh: list[str]
    langkah_maks: int
    baris_maks: int
    baris_ke_model: int
    batas_detik_model: int
    batas_detik_lokal: int = 420
    batas_latar: int = 900          # detik total satu pertanyaan di latar belakang (tidak terikat timeout web)
    cadangan_otomatis: bool = True  # model sibuk/kuota habis -> lanjut dengan model aktif lain (sps_ai/agen.cadangan)
    batas_per_jam: int = 60         # pertanyaan per pengguna per jam (0 = tanpa batas); Admin tidak dibatasi

    berpola: str = "otomatis"       # jawaban berpola (tanpa model): otomatis | aktif | mati, diatur Superadmin

    def pakai_pola(self, model: "ModelAI") -> bool:
        """Otomatis: pola dipakai kecuali modelnya cloud yang boleh membaca angka (cukup pintar menjawab sendiri)."""
        if self.berpola in ("aktif", "mati"):
            return self.berpola == "aktif"
        return not (model.api_key and model.kirim_data)

    def batas_untuk(self, model: "ModelAI") -> int:
        """Model lokal (tanpa key, sering di CPU) diberi waktu lebih lama daripada layanan cloud."""
        return self.batas_detik_model if model.api_key else max(self.batas_detik_model, self.batas_detik_lokal)

    def cari_model(self, model_id: str | None) -> ModelAI:
        for m in self.model:
            if m.id == (model_id or self.bawaan):
                return m
        if not self.model:
            raise LookupError("Belum ada model AI yang aktif. Periksa config/ai.yaml dan .env.")
        return self.model[0]


def baca_yaml() -> dict:
    with AI_YAML.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def env_token_lokal(nama: str) -> str:
    """Nama variabel token bawaan untuk server lokal, mis. 'LM Studio' -> AI_LOKAL_LM_STUDIO_TOKEN."""
    return "AI_LOKAL_" + re.sub(r"[^A-Z0-9]+", "_", nama.upper()).strip("_") + "_TOKEN"


def sumber_lokal(data: dict | None = None, tersimpan: dict | None = None) -> list[dict]:
    """Server model lokal yang diperiksa otomatis (ai.yaml: temukan_lokal).

    Token (bila server mewajibkan, mis. LM Studio "Require Authentication"): variabel `api_key_env` di ai.yaml
    (bawaan AI_LOKAL_<NAMA>_TOKEN), diisi lewat .env atau panel Sambungkan AI (tersimpan terenkripsi)."""
    data = baca_yaml() if data is None else data
    if tersimpan is None:
        try:
            from sps_ai import kunci_api
            tersimpan = kunci_api.semua()
        except Exception:  # noqa: BLE001 - di luar aplikasi (uji unit) / database belum siap
            tersimpan = {}
    hasil = []
    for s in data.get("temukan_lokal") or []:
        if not s.get("base_url"):
            continue
        env = str(s.get("api_key_env") or env_token_lokal(str(s["nama"])))
        hasil.append({"nama": str(s["nama"]), "base_url": str(s["base_url"]).rstrip("/"), "env": env,
                      "token": os.environ.get(env, "").strip() or tersimpan.get(env, "")})
    return hasil


def muat(hanya_aktif: bool = True) -> Pengaturan:
    """Dibaca ulang setiap permintaan, jadi perubahan ai.yaml langsung berlaku.

    hanya_aktif: hanya model yang servernya menjawab (sps_ai/status.py, disimpan 60 detik),
                 ditambah model lokal yang ditemukan otomatis (temukan_lokal).
    API key: dari .env, atau yang diisi Admin lewat aplikasi (sps_ai/kunci_api.py).
    """
    data = baca_yaml()

    from sps_ai import kunci_api
    tersimpan = kunci_api.semua()            # key cloud & model bawaan yang diisi lewat aplikasi

    aktif = []
    for m in data.get("model") or []:
        key_env = (m.get("api_key_env") or "").strip()
        api_key = (os.environ.get(key_env, "").strip() or tersimpan.get(key_env, "")) if key_env else ""
        if key_env and not api_key:
            continue                                   # butuh key tapi belum diisi
        aktif.append(ModelAI(
            id=str(m["id"]), nama=str(m.get("nama", m["id"])),
            base_url=str(m["base_url"]).rstrip("/"), model=str(m["model"]),
            api_key=api_key, kirim_data=bool(m.get("kirim_data", False)),
        ))
    sumber = sumber_lokal(data, tersimpan)
    token_url = {x["base_url"]: x["token"] for x in sumber if x["token"]}
    aktif = [ModelAI(**{**m.__dict__, "token": token_url.get(m.base_url, "")}) if not m.api_key else m for m in aktif]
    if hanya_aktif:
        from sps_ai import status
        aktif = status.aktif(aktif) if aktif else []
        # Model lokal yang ditemukan otomatis (semua model chat yang sudah diunduh di Ollama, LM Studio, ...).
        sudah = {(m.base_url, m.model.lower()) for m in aktif}
        temuan = []
        for srv in status.temukan(sumber):
            # model yang sudah DIMUAT di server lebih dulu: memakainya tidak memaksa server memuat/membongkar model
            for nama in sorted(srv["model"], key=lambda n: n not in srv.get("dimuat", [])):
                if (srv["base_url"], nama.lower()) in sudah:
                    continue
                tanda = " · dimuat" if nama in srv.get("dimuat", []) else ""
                temuan.append(ModelAI(id=f"lokal:{srv['nama']}:{nama}", nama=f"{nama} — lokal ({srv['nama']}){tanda}",
                                      base_url=srv["base_url"], model=nama, api_key="", kirim_data=True,
                                      token=srv.get("token", "")))
        lokal = [m for m in aktif if not m.api_key]
        aktif = lokal + temuan + [m for m in aktif if m.api_key]
    return Pengaturan(
        model=aktif,
        bawaan=tersimpan.get(kunci_api.BAWAAN) or str(data.get("bawaan", "")),
        peran_boleh=[str(p).replace("{role_pengguna}", os.environ.get("SPS_ROLE_PENGGUNA") or "Pengguna")
                     for p in data.get("peran_boleh") or []],
        langkah_maks=int(data.get("langkah_maks", 6)),
        baris_maks=int(data.get("baris_maks", 500)),
        baris_ke_model=int(data.get("baris_ke_model", 50)),
        batas_detik_model=int(data.get("batas_detik_model", 120)),
        batas_detik_lokal=int(data.get("batas_detik_lokal", 420)),
        batas_latar=max(60, min(int(data.get("batas_latar_detik", 900)), 3600)),
        cadangan_otomatis=bool(data.get("cadangan_otomatis", True)),
        batas_per_jam=max(0, int(data.get("batas_pertanyaan_per_jam", 60))),
        berpola=tersimpan.get(kunci_api.BERPOLA) or "otomatis",
    )
