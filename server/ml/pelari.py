"""Pelari skrip Lab ML, berjalan di wadah "ml": tanpa jaringan, tanpa rahasia, hanya volume antrean.

Antrean /kerja (hanya terbaca root & akun aplikasi):  <id>/{data.csv, kode.py|kode.r, siap} -> <id>/{keluaran.txt,
hasil.csv, selesai}. Setiap tugas disalin ke folder sementara milik "nobody" lalu dijalankan sebagai nobody, sehingga
skrip tidak bisa membaca tugas orang lain. Sesudahnya semua proses nobody dimatikan dan berkas sementara dibuang.
"""

import os
import resource
import shutil
import signal
import subprocess
import sys
import time

ANTRE, KERJA = "/kerja", "/tmp/tugas"
AKUN_APLIKASI = int(os.environ.get("UID_APLIKASI", "1000"))
NOBODY = 65534
DETIK = int(os.environ.get("ML_DETIK", "60"))
MAKS_KELUARAN, MAKS_HASIL = 100_000, 20 * 1024 * 1024
PERINTAH = {"kode.py": [sys.executable, "-I", "kode.py"], "kode.r": ["Rscript", "--vanilla", "kode.r"]}


def batasi():
    resource.setrlimit(resource.RLIMIT_CPU, (DETIK, DETIK))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAKS_HASIL, MAKS_HASIL))
    resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
    os.setgroups([])
    os.setgid(NOBODY)
    os.setuid(NOBODY)


def bersihkan():
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                if os.stat(f"/proc/{p}").st_uid == NOBODY:
                    os.kill(int(p), signal.SIGKILL)
            except OSError:
                pass
    for folder in ("/tmp", "/dev/shm"):
        for nama in os.listdir(folder):
            jalur = os.path.join(folder, nama)
            shutil.rmtree(jalur, ignore_errors=True) if os.path.isdir(jalur) and not os.path.islink(jalur) else os.unlink(jalur)


def tulis(tugas, nama, isi: bytes):
    jalur = os.path.join(tugas, nama)
    with open(jalur, "wb") as f:
        f.write(isi)
    os.chown(jalur, AKUN_APLIKASI, AKUN_APLIKASI)


def kerjakan(tugas):
    skrip = next((s for s in PERINTAH if os.path.isfile(os.path.join(tugas, s))), None)
    bersihkan()
    os.mkdir(KERJA)
    for nama in ("data.csv", skrip):
        if nama and os.path.isfile(os.path.join(tugas, nama)):
            shutil.copyfile(os.path.join(tugas, nama), os.path.join(KERJA, nama), follow_symlinks=False)
            os.chown(os.path.join(KERJA, nama), NOBODY, NOBODY)
    os.chown(KERJA, NOBODY, NOBODY)
    keluaran = os.path.join(KERJA, "keluaran.txt")
    try:
        if skrip is None or shutil.which(PERINTAH[skrip][0]) is None:
            pesan = b"R belum terpasang di wadah ml." if skrip == "kode.r" else b"Skrip tidak ditemukan."
        else:
            with open(keluaran, "wb") as f:
                p = subprocess.Popen(PERINTAH[skrip], cwd=KERJA, stdout=f, stderr=subprocess.STDOUT, preexec_fn=batasi,
                                     env={"PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"), "HOME": KERJA, "OPENBLAS_NUM_THREADS": "1"},
                                     start_new_session=True)
                try:
                    p.wait(DETIK + 5)
                    pesan = b"" if p.returncode == 0 else f"\n[skrip berhenti dengan kode {p.returncode}]".encode()
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait()
                    pesan = f"\n[dihentikan: lebih dari {DETIK} detik]".encode()
        isi = b""
        if os.path.isfile(keluaran) and not os.path.islink(keluaran):
            with open(keluaran, "rb") as f:
                isi = f.read(MAKS_KELUARAN)
        tulis(tugas, "keluaran.txt", isi + pesan)
        hasil = os.path.join(KERJA, "hasil.csv")
        if os.path.isfile(hasil) and not os.path.islink(hasil) and os.path.getsize(hasil) <= MAKS_HASIL:
            with open(hasil, "rb") as f:
                tulis(tugas, "hasil.csv", f.read())
    finally:
        bersihkan()
        tulis(tugas, "selesai", b"")


def main():
    os.chown(ANTRE, AKUN_APLIKASI, AKUN_APLIKASI)
    os.chmod(ANTRE, 0o700)
    while True:
        with open(os.path.join(ANTRE, "denyut"), "w") as f:
            f.write(str(int(time.time())) + (" r" if shutil.which("Rscript") else ""))
        os.chmod(os.path.join(ANTRE, "denyut"), 0o644)
        siap = [os.path.join(ANTRE, n) for n in os.listdir(ANTRE) if os.path.isfile(os.path.join(ANTRE, n, "siap"))
                and not os.path.exists(os.path.join(ANTRE, n, "selesai"))]
        for tugas in sorted(siap, key=os.path.getmtime):
            try:
                kerjakan(tugas)
            except Exception as exc:  # noqa: BLE001 - satu tugas rusak tidak boleh mematikan pelari
                print("tugas gagal:", type(exc).__name__, exc, flush=True)
        for n in os.listdir(ANTRE):                                    # sisa lama (> 1 jam) dibuang
            jalur = os.path.join(ANTRE, n)
            if os.path.isdir(jalur) and time.time() - os.path.getmtime(jalur) > 3600:
                shutil.rmtree(jalur, ignore_errors=True)
        time.sleep(0.5)


if __name__ == "__main__":
    main()
