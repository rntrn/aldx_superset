"""Alur ML (kanvas): node disambung seperti Orange Data Mining, dijalankan dengan scikit-learn.

    data -> kolom -> bersihkan -> bagi -> model (boleh banyak) -> evaluasi -> prediksi
    data -> [bersihkan] -> klaster / anomali                     (tanpa target)

periksa(graf) memvalidasi bentuk graf; jalankan(graf, baca) menghitung. `baca(dataset_id, maks)` disediakan
pemanggil (tampilan.py) sehingga izin dataset & RLS pengguna berlaku. Benih acak tetap: hasil bisa diulang.
"""

from __future__ import annotations

import sps_csv
from decimal import Decimal

import numpy as np
import pandas as pd

from sps_ml.model import Salah

MAKS_BARIS, MAKS_NODE, MAKS_MODEL, MAKS_FITUR = 50_000, 30, 16, 60
MAKS_KELAS, MAKS_SVM = 20, 5_000
BENIH = 42

MODEL = {  # nama: (label, tugas yang didukung)
    "linear": ("Regresi linear / logistik", ("klasifikasi", "regresi")),
    "pohon": ("Pohon keputusan", ("klasifikasi", "regresi")),
    "hutan": ("Random forest", ("klasifikasi", "regresi")),
    "boosting": ("Gradient boosting", ("klasifikasi", "regresi")),
    "svm": ("SVM", ("klasifikasi", "regresi")),
    "knn": ("k tetangga terdekat", ("klasifikasi", "regresi")),
    "bayes": ("Naive Bayes", ("klasifikasi",)),
    "ekstra": ("Extra trees", ("klasifikasi", "regresi")),
    "adaboost": ("AdaBoost", ("klasifikasi", "regresi")),
    "saraf": ("Jaringan saraf", ("klasifikasi", "regresi")),
    "sgd": ("Linear SGD (data besar)", ("klasifikasi", "regresi")),
    "lda": ("Analisis diskriminan", ("klasifikasi",)),
    "lasso": ("Lasso", ("regresi",)),
    "elastis": ("Elastic Net", ("regresi",)),
    "huber": ("Regresi Huber (tahan pencilan)", ("regresi",)),
}
KLASTER = {"kmeans": "k-means", "gmm": "Campuran Gauss (GMM)", "hirarki": "Hierarki (bertingkat)",
           "birch": "BIRCH (data besar)", "dbscan": "DBSCAN (jumlah kelompok otomatis)"}
ANOMALI = {"isolasi": "Isolation Forest", "lof": "Kepadatan lokal (LOF)", "svm": "SVM satu kelas", "elips": "Selubung elips"}
JENIS = ("data", "kolom", "bersihkan", "bagi", "model", "evaluasi", "prediksi", "klaster", "anomali")


def _angka(v, bawaan, kecil, besar):
    try:
        return min(max(int(v), kecil), besar)
    except (TypeError, ValueError):
        return bawaan


def periksa(graf) -> tuple[dict, dict]:
    """Kembalikan (node per id, induk per id). Salah bila bentuknya tidak sah."""
    if not isinstance(graf, dict) or not isinstance(graf.get("node"), list) or not isinstance(graf.get("sisi"), list):
        raise Salah("Alur tidak terbaca.")
    if not 0 < len(graf["node"]) <= MAKS_NODE:
        raise Salah(f"Alur harus berisi 1 sampai {MAKS_NODE} kotak.")
    node = {}
    for n in graf["node"]:
        if not isinstance(n, dict) or n.get("jenis") not in JENIS or not isinstance(n.get("id"), str):
            raise Salah("Ada kotak yang tidak dikenal.")
        node[n["id"]] = {"id": n["id"], "jenis": n["jenis"], "atur": n.get("atur") if isinstance(n.get("atur"), dict) else {}}
    induk = {i: [] for i in node}
    for s in graf["sisi"]:
        if not (isinstance(s, list) and len(s) == 2 and all(isinstance(x, str) and x in node for x in s)):
            raise Salah("Ada sambungan yang tidak sah.")
        if s[0] not in induk[s[1]]:
            induk[s[1]].append(s[0])
    status: dict[str, int] = {}

    def telusur(i):                                   # deteksi putaran
        if status.get(i) == 1:
            raise Salah("Sambungan membentuk putaran.")
        if status.get(i) != 2:
            status[i] = 1
            for x in induk[i]:
                telusur(x)
            status[i] = 2

    for i in node:
        telusur(i)
    return node, induk


def _rantai(i: str, node: dict, induk: dict) -> dict:
    """Semua leluhur node i, dikelompokkan per jenis (yang terdekat menang)."""
    hasil, antre, lihat = {}, list(induk[i]), set()
    while antre:
        x = antre.pop(0)
        if x in lihat:
            continue
        lihat.add(x)
        hasil.setdefault(node[x]["jenis"], node[x])
        antre += induk[x]
    return hasil


def _rapikan(df: pd.DataFrame) -> pd.DataFrame:
    """Decimal -> angka, tanggal -> jumlah hari, teks tetap teks."""
    df = df.copy()
    for c in df.columns:
        s = df[c]
        if s.dtype == object and s.dropna().head(1).map(lambda v: isinstance(v, Decimal)).any():
            s = pd.to_numeric(s, errors="coerce")
        elif s.dtype == object and s.dropna().head(1).map(lambda v: hasattr(v, "isoformat")).any():
            s = pd.to_datetime(s, errors="coerce")
        if pd.api.types.is_datetime64_any_dtype(s):
            s = (s.dt.tz_localize(None) - pd.Timestamp("2000-01-01")).dt.days
        if pd.api.types.is_bool_dtype(s):
            s = s.map({True: "ya", False: "tidak"})
        if not pd.api.types.is_numeric_dtype(s):
            s = s.astype(object).where(s.notna(), np.nan).map(lambda v: v if v is np.nan or v != v else str(v))
        df[c] = s
    return df


def profil(df: pd.DataFrame) -> list[dict]:
    hasil = []
    for c in df.columns:
        s = df[c]
        angka = pd.api.types.is_numeric_dtype(s)
        butir = {"kolom": str(c), "tipe": "angka" if angka else "teks", "kosong": int(s.isna().sum()), "unik": int(s.nunique())}
        if angka and s.notna().any():
            butir.update(min=float(s.min()), maks=float(s.max()), rata=round(float(s.mean()), 2))
        hasil.append(butir)
    return hasil


def _penyiap(x: pd.DataFrame, bersih: dict, skala_wajib: bool):
    """ColumnTransformer: isi nilai kosong, skala angka, ubah teks jadi kolom 0/1."""
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    angka = [c for c in x.columns if pd.api.types.is_numeric_dtype(x[c])]
    teks = [c for c in x.columns if c not in angka]
    isi = bersih.get("isi") if bersih.get("isi") in ("median", "mean", "most_frequent") else "median"
    langkah = [("isi", SimpleImputer(strategy=isi, keep_empty_features=True))]
    if skala_wajib or bersih.get("skala", True):
        langkah.append(("skala", StandardScaler()))
    bagian = []
    if angka:
        bagian.append(("angka", Pipeline(langkah), angka))
    if teks:
        bagian.append(("teks", Pipeline([("isi", SimpleImputer(strategy="most_frequent", keep_empty_features=True)),
                                         ("kode", OneHotEncoder(handle_unknown="infrequent_if_exist", max_categories=30,
                                                                sparse_output=False))]), teks))
    return ColumnTransformer(bagian)


def _estimator(nama: str, tugas: str, a: dict):
    from sklearn.ensemble import (HistGradientBoostingClassifier, HistGradientBoostingRegressor,
                                  RandomForestClassifier, RandomForestRegressor)
    from sklearn.linear_model import LogisticRegression, Ridge
    from sklearn.naive_bayes import GaussianNB
    from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
    from sklearn.svm import SVC, SVR
    from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

    k = tugas == "klasifikasi"
    dalam = _angka(a.get("kedalaman"), 6, 1, 30)
    if nama == "linear":
        return LogisticRegression(max_iter=500) if k else Ridge()
    if nama == "pohon":
        return (DecisionTreeClassifier if k else DecisionTreeRegressor)(max_depth=dalam, min_samples_leaf=5, random_state=BENIH)
    if nama == "hutan":
        return (RandomForestClassifier if k else RandomForestRegressor)(
            n_estimators=_angka(a.get("pohon"), 100, 10, 300), max_depth=_angka(a.get("kedalaman"), 12, 1, 30),
            min_samples_leaf=2, n_jobs=1, random_state=BENIH)
    if nama == "boosting":
        return (HistGradientBoostingClassifier if k else HistGradientBoostingRegressor)(
            max_iter=_angka(a.get("putaran"), 100, 10, 300), max_depth=dalam, random_state=BENIH)
    if nama == "svm":
        return SVC(probability=True, random_state=BENIH) if k else SVR()
    if nama == "knn":
        return (KNeighborsClassifier if k else KNeighborsRegressor)(n_neighbors=_angka(a.get("tetangga"), 7, 1, 50))
    if nama == "bayes":
        return GaussianNB()
    if nama in ("ekstra", "adaboost"):
        from sklearn import ensemble as e
        if nama == "ekstra":
            return (e.ExtraTreesClassifier if k else e.ExtraTreesRegressor)(
                n_estimators=_angka(a.get("pohon"), 100, 10, 300), max_depth=_angka(a.get("kedalaman"), 12, 1, 30),
                min_samples_leaf=2, n_jobs=1, random_state=BENIH)
        return (e.AdaBoostClassifier if k else e.AdaBoostRegressor)(
            n_estimators=_angka(a.get("putaran"), 100, 10, 300), random_state=BENIH)
    if nama == "saraf":
        from sklearn.neural_network import MLPClassifier, MLPRegressor
        return (MLPClassifier if k else MLPRegressor)(hidden_layer_sizes=(_angka(a.get("neuron"), 64, 4, 256),),
                                                      early_stopping=True, max_iter=200, random_state=BENIH)
    if nama in ("sgd", "lasso", "elastis", "huber", "lda"):
        from sklearn import linear_model as lm
        if nama == "sgd":
            return lm.SGDClassifier(loss="log_loss", random_state=BENIH) if k else lm.SGDRegressor(random_state=BENIH)
        if nama == "lasso":
            return lm.Lasso(alpha=0.01, max_iter=5000)
        if nama == "elastis":
            return lm.ElasticNet(alpha=0.01, max_iter=5000)
        if nama == "huber":
            return lm.HuberRegressor(max_iter=500)
        from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
        return LinearDiscriminantAnalysis()
    raise Salah("Model tidak dikenal.")


def _tugas(y: pd.Series, pilihan: str) -> str:
    if pilihan in ("klasifikasi", "regresi"):
        if pilihan == "regresi" and not pd.api.types.is_numeric_dtype(y):
            raise Salah("Regresi butuh target berupa angka.")
        return pilihan
    return "regresi" if pd.api.types.is_numeric_dtype(y) and y.nunique() > MAKS_KELAS else "klasifikasi"


def _bulat(v) -> float:
    return round(float(v), 4)


def _nilai(tugas: str, model, x, y, kelas) -> dict:
    from sklearn import metrics as m
    tebak = model.predict(x)
    if tugas == "regresi":
        return {"R2": _bulat(m.r2_score(y, tebak)), "MAE": _bulat(m.mean_absolute_error(y, tebak)),
                "RMSE": _bulat(m.mean_squared_error(y, tebak) ** 0.5)}
    p, r, f, _ = m.precision_recall_fscore_support(y, tebak, average="macro", zero_division=0)
    hasil = {"akurasi": _bulat(m.accuracy_score(y, tebak)), "presisi": _bulat(p), "recall": _bulat(r), "F1": _bulat(f)}
    if hasattr(model, "predict_proba") and len(set(y)) > 1:
        try:
            prob = model.predict_proba(x)
            hasil["AUC"] = _bulat(m.roc_auc_score(y, prob[:, 1]) if len(kelas) == 2
                                  else m.roc_auc_score(y, prob, multi_class="ovr", labels=model.classes_))
        except ValueError:
            pass                                    # ada kelas yang tidak muncul di data uji
    return hasil


def _terawasi(node_model: list, rantai: dict, df: pd.DataFrame, evaluasi: str | None) -> dict:
    from sklearn import metrics as m
    from sklearn.inspection import permutation_importance
    from sklearn.model_selection import cross_val_score, train_test_split
    from sklearn.pipeline import Pipeline

    kolom = rantai.get("kolom")
    if kolom is None:
        raise Salah("Sambungkan kotak 'Pilih kolom' sebelum model.")
    target = str(kolom["atur"].get("target") or "")
    fitur = [f for f in (kolom["atur"].get("fitur") or []) if f in df.columns and f != target][:MAKS_FITUR]
    if target not in df.columns:
        raise Salah("Pilih kolom target di kotak 'Pilih kolom'.")
    if not fitur:
        raise Salah("Pilih minimal satu fitur di kotak 'Pilih kolom'.")
    data = df.dropna(subset=[target])
    if len(data) < 30:
        raise Salah("Butuh minimal 30 baris yang targetnya terisi.")
    x, y = data[fitur], data[target]
    tugas = _tugas(y, kolom["atur"].get("tugas"))
    kelas = []
    if tugas == "klasifikasi":
        y = y.astype(str)
        jumlah = y.value_counts()
        if not 2 <= len(jumlah) <= MAKS_KELAS:
            raise Salah(f"Target harus punya 2 sampai {MAKS_KELAS} kategori (sekarang {len(jumlah)}).")
        if jumlah.min() < 2:
            raise Salah("Ada kategori target yang hanya muncul sekali.")
        kelas = sorted(jumlah.index)

    bagi = (rantai.get("bagi") or {}).get("atur", {})
    porsi = _angka(bagi.get("uji"), 25, 10, 50) / 100
    lipat = _angka(bagi.get("lipat"), 0, 0, 5)
    x_latih, x_uji, y_latih, y_uji = train_test_split(x, y, test_size=porsi, random_state=BENIH,
                                                      stratify=y if tugas == "klasifikasi" else None)
    bersih = (rantai.get("bersihkan") or {}).get("atur", {})
    utama = "akurasi" if tugas == "klasifikasi" else "R2"
    hasil, latih_ulang = [], {}
    for n in node_model:
        nama = str(n["atur"].get("algoritme") or "hutan")
        if nama not in MODEL or tugas not in MODEL[nama][1]:
            raise Salah(f"{MODEL.get(nama, (nama,))[0]} tidak bisa untuk {tugas}.")
        xl, yl = x_latih, y_latih
        if nama == "svm" and len(xl) > MAKS_SVM:
            xl, yl = xl.iloc[:MAKS_SVM], yl.iloc[:MAKS_SVM]
        pipa = Pipeline([("siap", _penyiap(x, bersih, nama in ("svm", "knn", "linear", "saraf", "sgd", "lasso", "elastis", "huber"))),
                         ("model", _estimator(nama, tugas, n["atur"]))])
        pipa.fit(xl, yl)
        butir = {"id": n["id"], "nama": MODEL[nama][0], "algoritme": nama, "metrik": _nilai(tugas, pipa, x_uji, y_uji, kelas)}
        if len(xl) < len(x_latih):
            butir["catatan"] = f"Dilatih dengan {MAKS_SVM:,} baris pertama (SVM lambat untuk data besar).".replace(",", ".")
        if lipat >= 2:
            nilai = cross_val_score(pipa, xl, yl, cv=lipat, scoring="accuracy" if tugas == "klasifikasi" else "r2")
            butir["metrik"][f"CV {utama}"] = _bulat(nilai.mean())
            butir["cv_simpang"] = _bulat(nilai.std())
        if tugas == "klasifikasi":
            tebak = pipa.predict(x_uji)
            butir["matriks"] = m.confusion_matrix(y_uji, tebak, labels=kelas).tolist()
            if len(kelas) == 2 and hasattr(pipa, "predict_proba"):
                positif = jumlah.idxmin()
                prob = pipa.predict_proba(x_uji)[:, list(pipa.classes_).index(positif)]
                fpr, tpr, _ = m.roc_curve(y_uji == positif, prob)
                ambil = np.unique(np.linspace(0, len(fpr) - 1, min(len(fpr), 60)).astype(int))
                butir["roc"] = [[_bulat(fpr[i]), _bulat(tpr[i])] for i in ambil]
                butir["positif"] = str(positif)
        hasil.append(butir)
        latih_ulang[n["id"]] = pipa

    terbaik = max(hasil, key=lambda h: h["metrik"].get(f"CV {utama}", h["metrik"][utama]))
    contoh = x_uji.iloc[:2000]
    penting = permutation_importance(latih_ulang[terbaik["id"]], contoh, y_uji.iloc[:2000], n_repeats=3,
                                     random_state=BENIH, n_jobs=1).importances_mean
    total = float(np.clip(penting, 0, None).sum()) or 1.0
    pengaruh = [{"kolom": str(c), "persen": round(100 * max(float(v), 0) / total, 1)}
                for c, v in sorted(zip(fitur, penting), key=lambda t: -t[1])][:15]
    if tugas == "klasifikasi":
        dasar = float((y_uji == y_latih.mode().iloc[0]).mean())
        banding = f"Menebak kategori terbanyak saja sudah benar {dasar:.1%}."
    else:
        banding = f"Menebak rata-rata saja meleset {float((y_uji - y_latih.mean()).abs().mean()):,.2f} (MAE)."
    peringatan = []
    if tugas == "klasifikasi":
        lemah = terbaik["metrik"]["akurasi"] <= dasar + 0.005 and terbaik["metrik"].get("AUC", 0) < 0.6
    else:
        lemah = terbaik["metrik"]["R2"] < 0.02
    if lemah:
        peringatan.append("Belum ada model yang lebih baik daripada menebak saja: fitur ini tampaknya tidak menjelaskan target. "
                          "Coba tambah atau ganti fitur, dan jangan pakai hasil prediksinya untuk mengambil keputusan.")
    if terbaik["metrik"][utama] >= 0.999:
        peringatan.append("Nilainya nyaris sempurna: kemungkinan ada fitur yang sebenarnya berisi jawabannya. Keluarkan kolom itu.")
    keluar = {"jenis": "terawasi", "tugas": tugas, "target": target, "kelas": [str(k) for k in kelas], "utama": utama,
              "model": hasil, "terbaik": terbaik["id"], "pengaruh": pengaruh, "banding": banding, "peringatan": peringatan,
              "baris_latih": len(x_latih), "baris_uji": len(x_uji), "evaluasi": evaluasi}
    return {"ringkas": keluar, "pipa": latih_ulang, "data": data, "fitur": fitur, "tugas": tugas}


def _sampel(z: np.ndarray, maks: int) -> np.ndarray:
    return z if len(z) <= maks else z[np.random.default_rng(BENIH).choice(len(z), maks, replace=False)]


def _pengelompok(cara: str, k: int, z: np.ndarray):
    """Latih, lalu kembalikan fungsi z -> nomor kelompok (mulai 1) yang juga bisa menilai data baru."""
    from sklearn.cluster import DBSCAN, AgglomerativeClustering, Birch, KMeans
    from sklearn.neighbors import NearestNeighbors

    if cara == "gmm":
        from sklearn.mixture import GaussianMixture
        m = GaussianMixture(n_components=k, covariance_type="diag", random_state=BENIH).fit(z)
        return lambda x: m.predict(x) + 1
    if cara == "birch":
        m = Birch(n_clusters=k).fit(_sampel(z, 20_000))
        return lambda x: m.predict(x) + 1
    if cara == "hirarki":                       # hierarki tidak bisa menilai data baru: pakai titik tengah tiap kelompok
        s = _sampel(z, 5_000)
        label = AgglomerativeClustering(n_clusters=k).fit_predict(s)
        tengah = np.stack([s[label == i].mean(axis=0) for i in range(k)])
        return lambda x: np.argmin(((x[:, None, :] - tengah[None]) ** 2).sum(axis=2), axis=1) + 1
    if cara == "dbscan":
        s = _sampel(z, 10_000)
        jarak = NearestNeighbors(n_neighbors=min(10, len(s))).fit(s).kneighbors(s)[0][:, -1]
        eps = float(np.quantile(jarak, 0.9)) or 0.5
        m = DBSCAN(eps=eps, min_samples=10).fit(s)
        if not len(m.components_):
            raise Salah("DBSCAN tidak menemukan kelompok pada data ini. Coba cara lain.")
        inti, label = NearestNeighbors(n_neighbors=1).fit(m.components_), m.labels_[m.core_sample_indices_]

        def terdekat(x):
            d, i = inti.kneighbors(x)
            return np.where(d[:, 0] <= eps, label[i[:, 0]] + 1, 0)

        return terdekat
    m = KMeans(n_clusters=k, n_init=10, random_state=BENIH).fit(z)
    return lambda x: m.predict(x) + 1


def _pendeteksi(cara: str, porsi: float, z: np.ndarray):
    """Model anomali terlatih dengan predict() (-1 = aneh) dan score_samples()."""
    if cara == "lof":
        from sklearn.neighbors import LocalOutlierFactor
        return LocalOutlierFactor(n_neighbors=35, novelty=True, contamination=porsi).fit(_sampel(z, 20_000))
    if cara == "svm":
        from sklearn.svm import OneClassSVM
        return OneClassSVM(nu=porsi, gamma="scale").fit(_sampel(z, MAKS_SVM))
    if cara == "elips":
        from sklearn.covariance import EllipticEnvelope
        return EllipticEnvelope(contamination=porsi, support_fraction=0.9, random_state=BENIH).fit(_sampel(z, 20_000))
    from sklearn.ensemble import IsolationForest
    return IsolationForest(n_estimators=200, contamination=porsi, random_state=BENIH, n_jobs=1).fit(z)


def _tanpa_target(n: dict, rantai: dict, df: pd.DataFrame) -> tuple[dict, pd.DataFrame, object]:
    from sklearn.decomposition import PCA
    from sklearn.metrics import silhouette_score

    pilih = (rantai.get("kolom") or {}).get("atur", {}).get("fitur") or n["atur"].get("fitur") or []
    fitur = [f for f in pilih if f in df.columns][:MAKS_FITUR]
    if not fitur:
        raise Salah("Pilih kolom (fitur) untuk dikelompokkan atau dicari anomalinya.")
    if len(df) < 30:
        raise Salah("Butuh minimal 30 baris.")
    bersih = (rantai.get("bersihkan") or {}).get("atur", {})
    siap = _penyiap(df[fitur], bersih, True)
    z = siap.fit_transform(df[fitur])
    hasil = df.copy()
    ringkas = {"jenis": n["jenis"], "id": n["id"], "fitur": fitur, "baris": len(df), "peringatan": []}
    cara = n["atur"].get("cara")
    if n["jenis"] == "klaster":
        cara = cara if cara in KLASTER else "kmeans"
        k = _angka(n["atur"].get("k"), 4, 2, 12)
        kelompokkan = _pengelompok(cara, k, z)

        def nilai(x):
            return {"kelompok": kelompokkan(siap.transform(x))}

        label = kelompokkan(z)
        hasil["kelompok"] = label
        ambil = np.random.default_rng(BENIH).choice(len(z), min(len(z), 3000), replace=False)
        if len(set(label[ambil])) > 1:
            ringkas["siluet"] = _bulat(silhouette_score(z[ambil], label[ambil]))
        angka = [f for f in fitur if pd.api.types.is_numeric_dtype(df[f])]
        rata = hasil.groupby("kelompok")[angka].mean().round(2) if angka else pd.DataFrame(index=sorted(hasil["kelompok"].unique()))
        rata.insert(0, "jumlah_baris", hasil.groupby("kelompok").size())
        ringkas["ringkasan"] = tabel(rata.reset_index())
        if cara == "dbscan":
            ringkas["peringatan"].append("Kelompok 0 berisi baris yang tidak masuk kelompok mana pun.")
        warna = label
    else:
        cara = cara if cara in ANOMALI else "isolasi"
        persen = _angka(n["atur"].get("persen"), 2, 1, 20)
        model = _pendeteksi(cara, persen / 100, z)

        def nilai(x):
            zx = siap.transform(x)
            return {"skor_anomali": np.round(-model.score_samples(zx), 4), "anomali": np.where(model.predict(zx) == -1, "ya", "tidak")}

        warna = (model.predict(z) == -1).astype(int)
        hasil["skor_anomali"] = np.round(-model.score_samples(z), 4)
        hasil["anomali"] = np.where(warna == 1, "ya", "tidak")
        hasil = hasil.sort_values("skor_anomali", ascending=False)
        ringkas["anomali"] = int(warna.sum())
        ringkas["ringkasan"] = tabel(hasil.head(50))
    ringkas["cara"] = KLASTER[cara] if n["jenis"] == "klaster" else ANOMALI[cara]
    if z.shape[1] >= 2:                               # peta 2D (PCA) untuk melihat sebaran
        titik = PCA(n_components=2, random_state=BENIH).fit_transform(z)
        ambil = np.random.default_rng(BENIH).choice(len(z), min(len(z), 800), replace=False)
        ringkas["sebar"] = [[_bulat(titik[i, 0]), _bulat(titik[i, 1]), int(warna[i])] for i in ambil]
    return ringkas, hasil, _penilai(df[fitur], nilai)


def _penilai(contoh: pd.DataFrame, nilai):
    """Bungkus model terlatih agar bisa menilai potongan data baru: tipe fitur disamakan dengan saat latih."""
    angka = {c: pd.api.types.is_numeric_dtype(contoh[c]) for c in contoh.columns}

    def jalankan_potongan(df: pd.DataFrame) -> dict:
        x = _rapikan(df[list(angka)])
        for c, a in angka.items():
            x[c] = pd.to_numeric(x[c], errors="coerce") if a else x[c].astype(object).where(x[c].isna(), x[c].astype(str))
        return nilai(x)

    return jalankan_potongan


def tabel(df: pd.DataFrame, batas: int = 100) -> dict:
    potong = df.head(batas)
    return {"kolom": [str(c) for c in potong.columns],
            "baris": potong.astype(object).where(potong.notna(), "").astype(str).values.tolist(), "total": int(len(df))}


def jalankan(graf, baca, penilai: dict | None = None) -> dict:
    """Hitung seluruh alur. Kembalikan {data, terawasi?, tanpa_target[], prediksi?, csv}.

    `penilai` (bila diberikan) diisi {"nilai": fungsi(df) -> kolom tambahan, "apa": keterangan} untuk
    menilai data penuh: model terbaik bila ada model, selain itu kotak klaster/anomali terakhir."""
    try:
        import sklearn  # noqa: F401
    except ImportError:
        raise Salah("scikit-learn belum ada di image ALDx. Jalankan: docker compose build lalu docker compose up -d.") from None
    node, induk = periksa(graf)
    sumber = [n for n in node.values() if n["jenis"] == "data"]
    if len(sumber) != 1:
        raise Salah("Alur butuh tepat satu kotak Data.")
    atur = sumber[0]["atur"]
    df = _rapikan(baca(atur.get("dataset_id"), _angka(atur.get("baris"), 10_000, 100, MAKS_BARIS)))
    if df.empty:
        raise Salah("Dataset tidak berisi baris.")
    hasil = {"data": {"id": sumber[0]["id"], "baris": len(df), "profil": profil(df), "contoh": tabel(df, 20)},
             "tanpa_target": [], "csv": ""}
    for n in node.values():
        if n["jenis"] in ("klaster", "anomali"):
            r = _rantai(n["id"], node, induk)
            if "data" not in r:
                raise Salah("Kotak klaster/anomali belum tersambung ke Data.")
            ringkas, semua, nilai = _tanpa_target(n, r, df)
            if penilai is not None:
                penilai.update(nilai=nilai, apa="kelompok" if n["jenis"] == "klaster" else "anomali", metrik={})
            hasil["tanpa_target"].append(ringkas)
            hasil["csv"] = sps_csv.aman_df(semua).to_csv(index=False)

    model = [n for n in node.values() if n["jenis"] == "model"]
    if len(model) > MAKS_MODEL:
        raise Salah(f"Maksimal {MAKS_MODEL} model dalam satu alur.")
    if model:
        rantai: dict = {}
        for n in model:
            r = _rantai(n["id"], node, induk)
            if "data" not in r:
                raise Salah("Ada model yang belum tersambung ke Data.")
            for jenis, x in r.items():
                if rantai.setdefault(jenis, x)["id"] != x["id"]:
                    raise Salah("Semua model harus memakai persiapan (kolom, bersihkan, bagi) yang sama agar bisa dibandingkan.")
        ev = next((n["id"] for n in node.values() if n["jenis"] == "evaluasi"), None)
        t = _terawasi(model, rantai, df, ev)
        hasil["terawasi"] = t["ringkas"]
        if penilai is not None:
            terbaik = next(m for m in t["ringkas"]["model"] if m["id"] == t["ringkas"]["terbaik"])
            pipa_baik, fitur_baik = t["pipa"][terbaik["id"]], t["fitur"]

            def nilai(x, pipa=pipa_baik):
                keluar = {"prediksi": pipa.predict(x)}
                if t["tugas"] == "klasifikasi" and hasattr(pipa, "predict_proba"):
                    keluar["keyakinan"] = np.round(pipa.predict_proba(x).max(axis=1), 4)
                return keluar

            penilai.update(nilai=_penilai(t["data"][fitur_baik], nilai), apa=f"tebakan {t['ringkas']['target']} ({terbaik['nama']})",
                           metrik=terbaik["metrik"])
        pred = next((n for n in node.values() if n["jenis"] == "prediksi"), None)
        if pred:
            pipa = t["pipa"][t["ringkas"]["terbaik"]]
            data = t["data"].copy()
            data["prediksi"] = pipa.predict(data[t["fitur"]])
            if t["tugas"] == "klasifikasi" and hasattr(pipa, "predict_proba"):
                data["keyakinan"] = np.round(pipa.predict_proba(data[t["fitur"]]).max(axis=1), 4)
            hasil["prediksi"] = {"id": pred["id"], "contoh": tabel(data, 50),
                                 "catatan": "Dihitung dengan model terbaik untuk semua baris, termasuk baris latih."}
            hasil["csv"] = sps_csv.aman_df(data).to_csv(index=False)
    elif not hasil["tanpa_target"]:
        hasil["hanya_data"] = True
    return hasil
