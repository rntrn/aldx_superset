"""Model machine learning ringkas dengan numpy saja (scikit-learn bukan bagian image ALDx).

    jalankan(df, algoritme, target, fitur, k) -> {"jenis", "metrik", "pengaruh", "hasil" (DataFrame), "catatan"}
Data dibagi 75% latih / 25% uji (benih tetap, hasil bisa diulang).
"""

from __future__ import annotations

from decimal import Decimal

import numpy as np
import pandas as pd

ALGORITME = {"linear": "Regresi linear (tebak angka)", "logistik": "Regresi logistik (tebak kategori)",
             "knn": "k tetangga terdekat", "pohon": "Pohon keputusan", "kmeans": "k-means (kelompokkan baris)"}
MIN_BARIS, MAKS_KATEGORI, MAKS_KELAS, MAKS_KOLOM = 20, 30, 20, 100


class Salah(ValueError):
    pass


def _matriks(df: pd.DataFrame, fitur: list[str]) -> tuple[np.ndarray, list[str]]:
    """Angka dipakai apa adanya; teks jadi kolom 0/1 (kategori terlalu banyak dilewati)."""
    bagian, asal = [], []
    for f in fitur:
        s = df[f]
        if pd.api.types.is_datetime64_any_dtype(s):
            s = (s - pd.Timestamp("2000-01-01")).dt.days
        if pd.api.types.is_numeric_dtype(s):
            bagian.append(s.astype(float).to_numpy())
            asal.append(f)
        else:
            nilai = sorted(s.astype(str).unique())
            if len(nilai) > MAKS_KATEGORI:
                continue
            for v in nilai[1:]:
                bagian.append((s.astype(str) == v).astype(float).to_numpy())
                asal.append(f)
    if not bagian:
        raise Salah("Tidak ada fitur yang bisa dipakai (pilih kolom angka, tanggal, atau kategori sedikit).")
    if len(bagian) > MAKS_KOLOM:
        raise Salah("Fitur terlalu banyak. Kurangi kolom kategori.")
    return np.column_stack(bagian), asal


def _baku(latih: np.ndarray, semua: np.ndarray) -> np.ndarray:
    rata, simpang = latih.mean(axis=0), latih.std(axis=0)
    return (semua - rata) / np.where(simpang == 0, 1, simpang)


def _bagi(n: int) -> tuple[np.ndarray, np.ndarray]:
    urut = np.random.default_rng(42).permutation(n)
    batas = int(n * 0.75)
    return urut[:batas], urut[batas:]


# --- pohon keputusan (CART) --------------------------------------------------------------------
def _galat(y: np.ndarray, kelas: int) -> float:
    if kelas:
        p = np.bincount(y.astype(int), minlength=kelas) / len(y)
        return float(1 - (p ** 2).sum())
    return float(y.var())


def _pohon(x, y, kelas, dalam, pengaruh):
    daun = int(np.bincount(y.astype(int)).argmax()) if kelas else float(y.mean())
    if dalam == 0 or len(y) < 10 or _galat(y, kelas) == 0:
        return daun
    terbaik = None
    for j in range(x.shape[1]):
        calon = np.unique(np.quantile(x[:, j], np.linspace(0.05, 0.95, 19)))
        for t in calon:
            kiri = x[:, j] <= t
            n = int(kiri.sum())
            if n < 3 or len(y) - n < 3:
                continue
            skor = (n * _galat(y[kiri], kelas) + (len(y) - n) * _galat(y[~kiri], kelas)) / len(y)
            if terbaik is None or skor < terbaik[0]:
                terbaik = (skor, j, t, kiri)
    if terbaik is None or terbaik[0] >= _galat(y, kelas):
        return daun
    skor, j, t, kiri = terbaik
    pengaruh[j] += len(y) * (_galat(y, kelas) - skor)
    return (j, t, _pohon(x[kiri], y[kiri], kelas, dalam - 1, pengaruh), _pohon(x[~kiri], y[~kiri], kelas, dalam - 1, pengaruh))


def _tebak_pohon(simpul, baris):
    while isinstance(simpul, tuple):
        j, t, kiri, kanan = simpul
        simpul = kiri if baris[j] <= t else kanan
    return simpul


def _kmeans(x: np.ndarray, k: int) -> np.ndarray:
    acak = np.random.default_rng(42)
    pusat = x[[acak.integers(len(x))]]
    for _ in range(1, k):                       # awal k-means++: titik yang jauh dari pusat lain
        jarak = ((x[:, None, :] - pusat[None]) ** 2).sum(axis=2).min(axis=1)
        p = jarak / jarak.sum() if jarak.sum() else None
        pusat = np.vstack([pusat, x[acak.choice(len(x), p=p)]])
    for _ in range(100):
        label = ((x[:, None, :] - pusat[None]) ** 2).sum(axis=2).argmin(axis=1)
        baru = np.array([x[label == i].mean(axis=0) if (label == i).any() else pusat[i] for i in range(k)])
        if np.allclose(baru, pusat):
            break
        pusat = baru
    return label


def _ringkas_pengaruh(asal: list[str], nilai: np.ndarray) -> list[dict]:
    jumlah: dict[str, float] = {}
    for nama, v in zip(asal, nilai):
        jumlah[nama] = jumlah.get(nama, 0) + abs(float(v))
    total = sum(jumlah.values())
    if not total:
        return []
    return [{"kolom": n, "persen": round(100 * v / total, 1)} for n, v in sorted(jumlah.items(), key=lambda a: -a[1])]


def jalankan(df: pd.DataFrame, algoritme: str, target: str, fitur: list[str], k: int = 5) -> dict:
    if algoritme not in ALGORITME:
        raise Salah("Algoritme tidak dikenal.")
    fitur = [f for f in dict.fromkeys(fitur) if f in df.columns and f != target]
    if not fitur:
        raise Salah("Pilih minimal satu fitur.")
    kelompok = algoritme == "kmeans"
    if not kelompok and target not in df.columns:
        raise Salah("Pilih kolom yang mau ditebak.")
    df = df[fitur + ([] if kelompok else [target])].copy()
    for c in df.columns:                        # kolom desimal dari database datang sebagai objek Decimal
        if df[c].dtype == object and isinstance(next(iter(df[c].dropna()), None), Decimal):
            df[c] = df[c].astype(float)
    df = df.replace([np.inf, -np.inf], np.nan).dropna().reset_index(drop=True)
    if len(df) < MIN_BARIS:
        raise Salah(f"Data bersih hanya {len(df)} baris; minimal {MIN_BARIS}.")
    x, asal = _matriks(df, fitur)
    k = max(2, min(int(k or 5), 15))

    if kelompok:
        label = _kmeans(_baku(x, x), min(k, len(df) // 2))
        hasil = df.copy()
        hasil["kelompok"] = label + 1
        angka = [f for f in fitur if pd.api.types.is_numeric_dtype(df[f])]
        ringkas = hasil.groupby("kelompok")[angka].mean().round(2) if angka else pd.DataFrame(index=np.unique(label + 1))
        ringkas.insert(0, "jumlah_baris", hasil.groupby("kelompok").size())
        return {"jenis": "kelompok", "metrik": {"jumlah_kelompok": int(len(ringkas)), "baris": len(df)},
                "pengaruh": [], "ringkasan": ringkas.reset_index(), "hasil": hasil,
                "catatan": "Kelompok dibuat dari kemiripan fitur; namai sendiri sesuai isinya."}

    y_asli = df[target]
    angka = pd.api.types.is_numeric_dtype(y_asli) and y_asli.nunique() > 10
    if algoritme == "linear" and not angka:
        raise Salah("Regresi linear butuh target berupa angka.")
    if algoritme == "logistik":
        angka = False
    if angka:
        y, nama_kelas, kelas = y_asli.astype(float).to_numpy(), None, 0
    else:
        nama_kelas = sorted(y_asli.astype(str).unique())
        kelas = len(nama_kelas)
        if not 2 <= kelas <= MAKS_KELAS:
            raise Salah(f"Target kategori harus punya 2 sampai {MAKS_KELAS} nilai berbeda.")
        y = np.searchsorted(nama_kelas, y_asli.astype(str).to_numpy())
    latih, uji = _bagi(len(df))
    z = _baku(x[latih], x)

    if algoritme == "linear":
        a = np.column_stack([np.ones(len(z)), z])
        koef = np.linalg.lstsq(a[latih], y[latih], rcond=None)[0]
        tebak, pengaruh = a[uji] @ koef, koef[1:]
    elif algoritme == "logistik":
        a = np.column_stack([np.ones(len(z)), z])
        bobot = np.zeros((kelas, a.shape[1]))
        satu = np.eye(kelas)[y[latih]]
        for _ in range(400):                    # softmax, turunan gradien
            s = a[latih] @ bobot.T
            p = np.exp(s - s.max(axis=1, keepdims=True))
            p /= p.sum(axis=1, keepdims=True)
            bobot -= 0.3 * ((p - satu).T @ a[latih] / len(latih) + 0.001 * bobot)
        tebak, pengaruh = (a[uji] @ bobot.T).argmax(axis=1), np.abs(bobot[:, 1:]).mean(axis=0)
    elif algoritme == "knn":
        contoh = latih[:5000]
        tebak = []
        for i in uji:
            dekat = contoh[np.argsort(((z[contoh] - z[i]) ** 2).sum(axis=1))[:k]]
            tebak.append(y[dekat].mean() if angka else np.bincount(y[dekat]).argmax())
        tebak, pengaruh = np.array(tebak), np.zeros(x.shape[1])
    else:
        pengaruh = np.zeros(x.shape[1])
        pohon = _pohon(x[latih], y[latih], kelas, 5, pengaruh)
        tebak = np.array([_tebak_pohon(pohon, x[i]) for i in uji])

    hasil = df.iloc[uji][fitur + [target]].copy()
    if angka:
        sisa = y[uji] - tebak
        total = float(((y[uji] - y[latih].mean()) ** 2).sum())
        metrik = {"R2": round(1 - float((sisa ** 2).sum()) / total, 3) if total else None,
                  "galat_rata2": round(float(np.abs(sisa).mean()), 3),
                  "galat_bila_tebak_rata2": round(float(np.abs(y[uji] - y[latih].mean()).mean()), 3)}
        hasil["tebakan"] = np.round(tebak, 3)
        jenis = "angka"
    else:
        tebak = np.asarray(tebak, dtype=int)
        metrik = {"akurasi": round(float((tebak == y[uji]).mean()), 3),
                  "akurasi_bila_tebak_terbanyak": round(float((y[uji] == np.bincount(y[latih]).argmax()).mean()), 3)}
        hasil["tebakan"] = np.array(nama_kelas)[tebak]
        jenis = "kategori"
    metrik.update(baris_latih=len(latih), baris_uji=len(uji))
    return {"jenis": jenis, "metrik": metrik, "pengaruh": _ringkas_pengaruh(asal, pengaruh), "ringkasan": None,
            "hasil": hasil, "catatan": "Dinilai pada data uji yang tidak dipakai melatih. Bandingkan dengan tebakan polos."}
