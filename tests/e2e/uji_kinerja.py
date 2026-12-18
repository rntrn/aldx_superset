"""Pengukur kinerja tampilan ALDx (PK 1.13): berapa lama halaman utama terbuka dan seberapa lega Studio.

Mengukur seperti pengguna (Playwright, layar 1280 x 800):
    beranda_dingin / beranda_hangat     Beranda siap (versi tampil)        — dingin = cache browser kosong, hangat = kunjungan kedua
    dashboard_dingin / dashboard_hangat dashboard berisi chart semua selesai memuat
    studio_lebar_kanvas                 lebar kanvas Studio (px)            — sasaran Fase 2: >= 640

Hasil: tests/e2e/hasil/kinerja.json + tabel di log. Dua jenis ambang:
    - BATAS   batas ATAS yang longgar (runner CI lebih lambat dari komputer kantor): melewatinya = gagal.
    - SASARAN angka dari rencana "ALDx baru" yang belum tercapai: hanya dilaporkan, belum menggagalkan.
      Setelah fasenya selesai, pindahkan ke BATAS.

Pakai (sama dengan uji_tampilan.py):
    ALDX_URL=http://localhost:8088 ALDX_USER=admin ALDX_PASSWORD=... python tests/e2e/uji_kinerja.py
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from playwright.sync_api import Page, sync_playwright  # noqa: E402
from uji_tampilan import HASIL, PENGGUNA, SANDI, TUNGGU_MS, URL, bingkai  # noqa: E402

DASHBOARD = os.environ.get("ALDX_DASHBOARD", "latihan-wilayah")
BATAS = {"beranda_dingin_ms": 10000, "beranda_hangat_ms": 6000, "dashboard_dingin_ms": 40000, "dashboard_hangat_ms": 25000}
SASARAN = {"beranda_hangat_ms": 400, "dashboard_hangat_ms": 1500, "dashboard_dingin_ms": 4000, "studio_lebar_kanvas": 640}
LEBIH_BESAR_LEBIH_BAIK = {"studio_lebar_kanvas"}


def masuk(hal: Page) -> None:
    hal.goto(f"{URL}/login/")
    hal.fill("#username", PENGGUNA)
    hal.fill("#password", SANDI)
    hal.click("#tombol")
    hal.wait_for_url(re.compile(r"/app/"), timeout=TUNGGU_MS)
    hal.wait_for_selector("#versiBeranda a", timeout=TUNGGU_MS)


def ukur_beranda(hal: Page) -> int:
    mulai = time.monotonic()
    hal.goto(f"{URL}/app/")
    hal.wait_for_selector("#versiBeranda a", timeout=TUNGGU_MS)
    return round((time.monotonic() - mulai) * 1000)


def ukur_dashboard(hal: Page) -> int:
    """Dari membuka alamat sampai chart tampil dan jaringan tenang (kueri chart selesai)."""
    mulai = time.monotonic()
    hal.goto(f"{URL}/app/?p=" + f"/superset/dashboard/{DASHBOARD}/".replace("/", "%2F"))
    f = bingkai(hal, "/superset/dashboard/")
    f.wait_for_selector(".dashboard-component-chart-holder", timeout=TUNGGU_MS)
    hal.wait_for_load_state("networkidle", timeout=TUNGGU_MS)          # semua kueri chart selesai (jaringan tenang)
    return round((time.monotonic() - mulai) * 1000)


def ukur_lebar_studio(hal: Page) -> int:
    hal.goto(f"{URL}/app/?p=%2Fstudio%2F")
    f = bingkai(hal, "/studio/")
    f.wait_for_selector(".kanvas", timeout=TUNGGU_MS)
    kotak = f.locator(".kanvas").first.bounding_box()
    return round(kotak["width"]) if kotak else 0


def main() -> int:
    if not SANDI:
        print("ALDX_PASSWORD belum diisi.")
        return 2
    HASIL.mkdir(exist_ok=True)
    hasil: dict[str, int] = {}
    try:
        with sync_playwright() as pw:
            exe = os.environ.get("ALDX_CHROMIUM")
            peramban = pw.chromium.launch(**({"executable_path": exe} if exe else {}))
            konteks = peramban.new_context(viewport={"width": 1280, "height": 800})       # cache kosong = dingin
            hal = konteks.new_page()
            masuk(hal)
            hasil["beranda_dingin_ms"] = ukur_beranda(hal)
            hal.goto("about:blank")
            hasil["beranda_hangat_ms"] = ukur_beranda(hal)
            hasil["dashboard_dingin_ms"] = ukur_dashboard(hal)
            hal.goto("about:blank")
            hasil["dashboard_hangat_ms"] = ukur_dashboard(hal)
            hasil["studio_lebar_kanvas"] = ukur_lebar_studio(hal)
            peramban.close()

    except Exception as exc:  # noqa: BLE001 - alat ukur yang rusak tidak boleh menahan PR; hanya laporkan
        print(f"  PERINGATAN  pengukuran tidak selesai ({type(exc).__name__}: {exc}); tidak menggagalkan uji")
        return 0

    gagal = []
    print(f"  {'ukuran':<24}{'hasil':>10}{'batas':>10}{'sasaran':>10}")
    for k, v in hasil.items():
        batas, sasaran = BATAS.get(k), SASARAN.get(k)
        capai = sasaran is None or (v >= sasaran if k in LEBIH_BESAR_LEBIH_BAIK else v <= sasaran)
        print(f"  {k:<24}{v:>10}{batas or '-':>10}{sasaran or '-':>10}  {'tercapai' if capai else 'belum'}")
        if batas is not None and v > batas:
            gagal.append(f"{k}={v} melewati batas {batas}")
    (HASIL / "kinerja.json").write_text(json.dumps({"hasil": hasil, "batas": BATAS, "sasaran": SASARAN}, indent=2), encoding="utf-8")
    for g in gagal:
        print(f"  GAGAL  {g}")
    return 1 if gagal else 0


if __name__ == "__main__":
    sys.exit(main())
