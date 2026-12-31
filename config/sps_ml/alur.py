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
JELAJAH = {"pca": "Proyeksi PCA", "tsne": "Proyeksi t-SNE", "mds": "Proyeksi MDS", "korelasi": "Matriks korelasi",
           "peringkat": "Peringkat fitur (terhadap target)", "asosiasi": "Aturan asosiasi",
           "distribusi": "Distribusi (histogram)", "topik": "Topik teks (kata dan tema)",
           "violin": "Violin (sebaran per kelompok)", "mosaik": "Mosaik dan sieve (dua kolom kategori)",
           "dendrogram": "Dendrogram (pohon kemiripan baris)", "nomogram": "Pengaruh fitur (setara nomogram)",
           "sentimen": "Sentimen teks (kamus)", "deret": "Deret waktu ARIMA dan ramalan"}
KATA_POSITIF = set("""baik bagus puas senang suka cepat mudah lancar terbaik hebat mantap sukses membantu ramah jelas lengkap
    good great excellent happy fast easy love best nice thanks terima kasih berhasil sesuai tepat nyaman murah aman""".split())
KATA_NEGATIF = set("""buruk jelek lambat susah sulit rusak gagal kecewa lelet mahal lama salah error masalah keluhan marah kesal
    bad slow poor terrible hate broken fail failed wrong bug macet hilang tidak_puas ribet bingung telat""".split())
KATA_HENTI = set("""yang dan di ke dari untuk dengan pada ini itu atau dalam adalah sebagai oleh akan tidak ada juga karena sudah telah
    bagi para serta dapat dalam atas bahwa saat sebuah suatu kami kita anda mereka dia ia nya per sd s d the of and to for in""".split())
JENIS = ("data", "kolom", "bersihkan", "bagi", "model", "evaluasi", "prediksi", "klaster", "anomali", "jelajah")
# Kisi kecil untuk "Setel otomatis" (validasi silang 3 lipat pada paling banyak MAKS_SETEL baris latih)
MAKS_SETEL = 5_000
KISI = {"pohon": {"max_depth": [3, 5, 8, 12]}, "hutan": {"max_depth": [6, 12, 20], "min_samples_leaf": [1, 3]},
        "ekstra": {"max_depth": [6, 12, 20], "min_samples_leaf": [1, 3]},
        "boosting": {"max_depth": [3, 6], "learning_rate": [0.05, 0.1, 0.2]}, "knn": {"n_neighbors": [3, 7, 15, 25]},
        "svm": {"C": [0.5, 1, 4]}, "saraf": {"hidden_layer_sizes": [(32,), (64,), (128,)], "alpha": [0.0001, 0.01]},
        "linear": {"C": [0.1, 1, 10], "alpha": [0.1, 1, 10]}, "adaboost": {"learning_rate": [0.3, 1.0]},
        "lasso": {"alpha": [0.001, 0.01, 0.1]}, "elastis": {"alpha": [0.001, 0.01, 0.1]}}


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


def _setel(pipa, nama: str, tugas: str, xl, yl):
    """Cari setelan terbaik dari kisi kecil (validasi silang 3 lipat); kembalikan (pipa terlatih, setelan)."""
    from sklearn.model_selection import GridSearchCV

    kisi = {}
    estimator = pipa.named_steps["model"]
    for k, v in KISI[nama].items():
        if k in estimator.get_params():
            kisi[f"model__{k}"] = v
    if not kisi:
        pipa.fit(xl, yl)
        return pipa, None
    if len(xl) > MAKS_SETEL:
        xs = xl.sample(MAKS_SETEL, random_state=BENIH)
        ys = yl.loc[xs.index]
    else:
        xs, ys = xl, yl
    cari = GridSearchCV(pipa, kisi, cv=3, n_jobs=1, refit=False,
                        scoring="accuracy" if tugas == "klasifikasi" else "r2", error_score="raise").fit(xs, ys)
    terbaik = {k.split("__", 1)[1]: (list(v) if isinstance(v, tuple) else v) for k, v in cari.best_params_.items()}
    pipa.set_params(**cari.best_params_)
    pipa.fit(xl, yl)
    return pipa, {"terbaik": terbaik, "dicoba": int(len(cari.cv_results_["params"])),
                  "skor_cv": _bulat(cari.best_score_), "baris": int(len(xs))}


def _aturan_pohon(pipa) -> str:
    """Aturan jika-maka dari pohon keputusan (padanan 'Tree Viewer' di Orange), dipotong agar tetap terbaca."""
    from sklearn.tree import export_text
    try:
        nama = [str(x).split("__", 1)[-1] for x in pipa.named_steps["siap"].get_feature_names_out()]
        teks = export_text(pipa.named_steps["model"], feature_names=nama, max_depth=4, decimals=2)
    except Exception:  # noqa: BLE001 - tampilan tambahan; kegagalannya tidak boleh menggagalkan alur
        return ""
    return teks if len(teks) <= 6000 else teks[:6000] + "\n… (dipotong)"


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
        setelan = None
        if n["atur"].get("setel") and nama in KISI:
            pipa, setelan = _setel(pipa, nama, tugas, xl, yl)
        else:
            pipa.fit(xl, yl)
        butir = {"id": n["id"], "nama": MODEL[nama][0], "algoritme": nama, "metrik": _nilai(tugas, pipa, x_uji, y_uji, kelas)}
        if setelan:
            butir["setelan"] = setelan
        if nama == "pohon":
            butir["aturan"] = _aturan_pohon(pipa)
        if len(xl) < len(x_latih):
            butir["catatan"] = f"Dilatih dengan {MAKS_SVM:,} baris pertama (SVM lambat untuk data besar).".replace(",", ".")
        if lipat >= 2:
            nilai = cross_val_score(pipa, xl, yl, cv=lipat, scoring="accuracy" if tugas == "klasifikasi" else "r2")
            butir["metrik"][f"CV {utama}"] = _bulat(nilai.mean())
            butir["cv_simpang"] = _bulat(nilai.std())
        ulang, loo = _angka(bagi.get("ulang"), 0, 0, 30), bool(bagi.get("loo"))
        if ulang >= 2:                            # bagi acak berulang: rata-rata dan sebaran nilai uji
            from sklearn.model_selection import ShuffleSplit
            nilai = cross_val_score(pipa, xl, yl, cv=ShuffleSplit(n_splits=ulang, test_size=porsi, random_state=BENIH),
                                    scoring="accuracy" if tugas == "klasifikasi" else "r2")
            butir["metrik"][f"Ulang {utama}"] = _bulat(nilai.mean())
            butir["ulang_simpang"] = _bulat(nilai.std())
        if loo:
            from sklearn.model_selection import LeaveOneOut
            if len(xl) > 300:
                butir["catatan"] = (butir.get("catatan", "") + " Leave-one-out dilewati: baris latih lebih dari 300.").strip()
            else:
                nilai = cross_val_score(pipa, xl, yl, cv=LeaveOneOut(), scoring="accuracy" if tugas == "klasifikasi" else "neg_mean_absolute_error")
                butir["metrik"]["LOO akurasi" if tugas == "klasifikasi" else "LOO MAE"] = _bulat(nilai.mean() if tugas == "klasifikasi" else -nilai.mean())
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
                urut = np.argsort(-prob)
                nyata = (np.asarray(y_uji == positif)[urut]).astype(float)
                dasar_pos = float(nyata.mean()) or 1e-9
                butir["lift"] = []
                for q in range(1, 11):
                    k = max(1, int(round(len(nyata) * q / 10)))
                    butir["lift"].append([q * 10, _bulat(nyata[:k].mean() / dasar_pos), _bulat(100 * nyata[:k].sum() / (nyata.sum() or 1))])
                from sklearn.calibration import calibration_curve
                try:
                    yt, yp = calibration_curve(np.asarray(y_uji == positif).astype(int), prob, n_bins=8, strategy="quantile")
                    butir["kalibrasi"] = [[_bulat(a), _bulat(b)] for a, b in zip(yp, yt)]
                except ValueError:
                    pass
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


def _warna_titik(y: pd.Series | None) -> np.ndarray | None:
    """Nomor kelompok warna untuk target: kategori apa adanya (maks 12), angka dibagi 4 kuartil."""
    if y is None:
        return None
    if pd.api.types.is_numeric_dtype(y) and y.nunique() > MAKS_KELAS:
        return pd.qcut(y.rank(method="first"), 4, labels=False).fillna(0).astype(int).to_numpy()
    kode = pd.Series(y.astype(str)).map({v: i for i, v in enumerate(y.astype(str).value_counts().index[:12])})
    return kode.fillna(11).astype(int).to_numpy()


def _jelajah(n: dict, rantai: dict, df: pd.DataFrame) -> dict:
    """Kotak 'Jelajahi data' (padanan widget visualisasi Orange): proyeksi 2D, korelasi, peringkat fitur, aturan asosiasi."""
    kolom = (rantai.get("kolom") or {}).get("atur", {})
    target = str(kolom.get("target") or "")
    pilih = kolom.get("fitur") or n["atur"].get("fitur") or []
    fitur = [f for f in pilih if f in df.columns and f != target][:MAKS_FITUR] or \
        [c for c in df.columns if c != target][:MAKS_FITUR]
    cara = n["atur"].get("cara") if n["atur"].get("cara") in JELAJAH else "pca"
    if len(df) < 20:
        raise Salah("Butuh minimal 20 baris.")
    keluar = {"jenis": "jelajah", "id": n["id"], "cara": cara, "judul": JELAJAH[cara], "fitur": fitur, "baris": len(df), "peringatan": []}
    bersih = (rantai.get("bersihkan") or {}).get("atur", {})
    y = df[target] if target in df.columns else None
    if cara == "korelasi":
        angka = [f for f in fitur if pd.api.types.is_numeric_dtype(df[f])][:30]
        if len(angka) < 2:
            raise Salah("Matriks korelasi butuh minimal dua kolom angka.")
        r = df[angka].corr().fillna(0)
        keluar["korelasi"] = {"kolom": angka, "nilai": [[_bulat(v) for v in b] for b in r.to_numpy()]}
        pasang = [(angka[i], angka[j], float(r.iat[i, j])) for i in range(len(angka)) for j in range(i + 1, len(angka))]
        pasang.sort(key=lambda t: -abs(t[2]))
        keluar["tabel"] = tabel(pd.DataFrame([(a, b, round(v, 3), "kuat" if abs(v) >= 0.7 else "sedang" if abs(v) >= 0.4 else "lemah")
                                              for a, b, v in pasang[:15]], columns=["kolom A", "kolom B", "korelasi", "kekuatan"]))
        if pasang and abs(pasang[0][2]) >= 0.95:
            keluar["peringatan"].append(f"{pasang[0][0]} dan {pasang[0][1]} nyaris sama (korelasi {pasang[0][2]:.2f}); salah satunya bisa dibuang.")
        return keluar
    if cara == "peringkat":
        return _peringkat(keluar, df, fitur, target, bersih, kolom)
    if cara == "distribusi":
        return _distribusi(keluar, df, fitur)
    if cara == "topik":
        return _topik(keluar, df, fitur, _angka(n["atur"].get("k"), 4, 2, 8))
    if cara == "violin":
        return _violin(keluar, df, fitur, y, target)
    if cara == "mosaik":
        return _mosaik(keluar, df, fitur)
    if cara == "dendrogram":
        return _dendrogram(keluar, df, fitur, bersih)
    if cara == "nomogram":
        return _nomogram(keluar, df, fitur, target, bersih, kolom)
    if cara == "sentimen":
        return _sentimen(keluar, df, fitur)
    if cara == "deret":
        return _deret(keluar, df, fitur)
    if cara == "asosiasi":
        return _asosiasi(keluar, df, fitur, n["atur"])
    # proyeksi: PCA / t-SNE / MDS
    siap = _penyiap(df[fitur], bersih, True)
    z = siap.fit_transform(df[fitur])
    if z.shape[1] < 2:
        raise Salah("Proyeksi butuh minimal dua kolom (setelah teks diubah jadi angka).")
    warna = _warna_titik(y)
    if cara == "pca":
        from sklearn.decomposition import PCA
        k = min(5, z.shape[1])
        m = PCA(n_components=k, random_state=BENIH).fit(z)
        titik = m.transform(z)[:, :2]
        keluar["varians"] = [_bulat(100 * v) for v in m.explained_variance_ratio_]
        nama = [str(x).split("__", 1)[-1] for x in siap.get_feature_names_out()]
        bobot = pd.DataFrame(m.components_[:2].T, index=nama, columns=["PC1", "PC2"])
        urut = bobot.reindex(bobot.abs().max(axis=1).sort_values(ascending=False).index).head(10).round(3)
        keluar["tabel"] = tabel(urut.reset_index().rename(columns={"index": "kolom"}))
    else:
        ambil = np.random.default_rng(BENIH).choice(len(z), min(len(z), 1500 if cara == "tsne" else 400), replace=False)
        z = z[ambil]
        warna = warna[ambil] if warna is not None else None
        if cara == "tsne":
            from sklearn.manifold import TSNE
            titik = TSNE(n_components=2, perplexity=max(5, min(30, (len(z) - 1) // 3)), init="pca", random_state=BENIH).fit_transform(z)
        else:
            from sklearn.manifold import MDS
            titik = MDS(n_components=2, n_init=1, max_iter=200, random_state=BENIH, normalized_stress="auto").fit_transform(z)
        keluar["catatan"] = f"Dihitung dari {len(z)} baris contoh (acak, tetap) supaya cepat. Jarak antar titik, bukan sumbunya, yang bermakna."
    if warna is None:
        warna = np.zeros(len(titik), dtype=int)
    ambil = np.random.default_rng(BENIH).choice(len(titik), min(len(titik), 800), replace=False)
    keluar["sebar"] = [[_bulat(titik[i, 0]), _bulat(titik[i, 1]), int(warna[i] if len(warna) == len(titik) else 0)] for i in ambil]
    keluar["warna_target"] = target if y is not None else ""
    return keluar


def _distribusi(keluar: dict, df: pd.DataFrame, fitur: list[str]) -> dict:
    """Histogram tiap kolom angka (sampai 8) dan frekuensi kolom kategori (sampai 4): padanan 'Distributions' di Orange."""
    angka = [f for f in fitur if pd.api.types.is_numeric_dtype(df[f]) and df[f].notna().sum() >= 5][:8]
    kategori = [f for f in fitur if f not in angka and 1 < df[f].nunique() <= 40][:4]
    if not angka and not kategori:
        raise Salah("Pilih minimal satu kolom angka atau kolom kategori yang nilainya tidak terlalu banyak.")
    hasil = []
    for f in angka:
        v = df[f].dropna().astype(float).to_numpy()
        jumlah, batas = np.histogram(v, bins=min(20, max(5, int(np.sqrt(len(v))))))
        hasil.append({"kolom": f, "jenis": "angka", "batas": [_bulat(b) for b in batas], "jumlah": [int(c) for c in jumlah],
                      "rata": _bulat(v.mean()), "median": _bulat(np.median(v)), "simpangan": _bulat(v.std()),
                      "kosong": int(df[f].isna().sum())})
    for f in kategori:
        hitung = df[f].astype(str).value_counts().head(12)
        hasil.append({"kolom": f, "jenis": "kategori", "batas": [str(k) for k in hitung.index], "jumlah": [int(c) for c in hitung.to_numpy()],
                      "kosong": int(df[f].isna().sum())})
    keluar["histogram"] = hasil
    miring = [h["kolom"] for h in hasil if h["jenis"] == "angka" and h["rata"] and abs(h["rata"] - h["median"]) > 0.5 * (h["simpangan"] or 1)]
    if miring:
        keluar["peringatan"].append(f"Rata-rata jauh dari median pada {', '.join(miring[:4])}: sebarannya miring atau ada pencilan.")
    return keluar


def _topik(keluar: dict, df: pd.DataFrame, fitur: list[str], k: int) -> dict:
    """Kata paling sering dan tema tersembunyi (LDA) dari kolom teks, mis. uraian atau keterangan."""
    from sklearn.decomposition import LatentDirichletAllocation
    from sklearn.feature_extraction.text import CountVectorizer

    teks = [f for f in fitur if not pd.api.types.is_numeric_dtype(df[f])]
    teks = sorted(teks, key=lambda f: -float(df[f].dropna().astype(str).str.len().mean() or 0))[:1]
    if not teks or float(df[teks[0]].dropna().astype(str).str.len().mean() or 0) < 8:
        raise Salah("Butuh kolom teks yang berisi kalimat atau frasa (mis. uraian, keterangan) di antara kolom yang dipilih.")
    dok = df[teks[0]].dropna().astype(str)
    dok = dok[dok.str.strip() != ""]
    if len(dok) < 30:
        raise Salah("Butuh minimal 30 baris teks yang terisi.")
    dok = dok.head(20_000)
    cv = CountVectorizer(max_features=2000, min_df=2, max_df=0.9, stop_words=sorted(KATA_HENTI), lowercase=True,
                         token_pattern=r"(?u)\b[^\W\d_]{3,}\b")
    try:
        x = cv.fit_transform(dok)
    except ValueError:
        raise Salah("Teks terlalu sedikit variasinya untuk dicari temanya.") from None
    kata = np.array(cv.get_feature_names_out())
    if len(kata) < 10:
        raise Salah("Teks terlalu sedikit variasinya untuk dicari temanya.")
    total = np.asarray(x.sum(axis=0)).ravel()
    urut = np.argsort(-total)[:15]
    lda = LatentDirichletAllocation(n_components=k, max_iter=12, learning_method="batch", random_state=BENIH).fit(x)
    dominan = lda.transform(x).argmax(axis=1)
    baris = [(f"Tema {i + 1}", ", ".join(kata[np.argsort(-lda.components_[i])[:8]]), int((dominan == i).sum())) for i in range(k)]
    keluar["tabel"] = tabel(pd.DataFrame(baris, columns=["tema", "kata utama", "jumlah baris"]))
    keluar["batang"] = [{"kolom": str(kata[i]), "persen": round(100 * float(total[i]) / float(total[urut[0]]), 1)} for i in urut]
    keluar["catatan"] = f"Kolom teks: {teks[0]} ({len(dok)} baris). Tema dicari tanpa label oleh model LDA; namai sendiri setelah membaca kata utamanya."
    return keluar


def _violin(keluar: dict, df: pd.DataFrame, fitur: list[str], y: pd.Series | None, target: str) -> dict:
    """Bentuk sebaran tiap kolom angka (sampai 4), dipisah menurut kategori target bila ada: padanan 'Violin Plot'."""
    angka = [f for f in fitur if pd.api.types.is_numeric_dtype(df[f]) and df[f].nunique() > 5][:4]
    if not angka:
        raise Salah("Violin butuh minimal satu kolom angka yang nilainya beragam.")
    kelompok = [("semua", pd.Series(True, index=df.index))]
    if y is not None and not pd.api.types.is_numeric_dtype(y) and 2 <= y.nunique() <= 6:
        kelompok = [(str(k), y.astype(str) == str(k)) for k in y.astype(str).value_counts().index]
    hasil = []
    for f in angka:
        v = df[f].dropna().astype(float)
        lo, hi = float(v.quantile(0.01)), float(v.quantile(0.99))
        batas = np.linspace(lo, hi if hi > lo else lo + 1, 25)
        butir = []
        for nama, mask in kelompok:
            x = df.loc[mask, f].dropna().astype(float).clip(lo, batas[-1]).to_numpy()
            if len(x) < 5:
                continue
            h, _ = np.histogram(x, bins=batas)
            h = np.convolve(h.astype(float), [1, 2, 3, 2, 1], mode="same")
            butir.append({"nama": nama, "kepadatan": [_bulat(a) for a in h / (h.max() or 1)], "median": _bulat(np.median(x)), "n": int(len(x))})
        hasil.append({"kolom": f, "batas": [_bulat(b) for b in batas], "kelompok": butir})
    keluar["violin"] = hasil
    keluar["warna_target"] = target if len(kelompok) > 1 else ""
    return keluar


def _mosaik(keluar: dict, df: pd.DataFrame, fitur: list[str]) -> dict:
    """Tabel silang dua kolom kategori: jumlah teramati vs diharapkan, sisaan baku, uji khi-kuadrat."""
    from scipy.stats import chi2_contingency

    kat = [f for f in fitur if (not pd.api.types.is_numeric_dtype(df[f]) or df[f].nunique() <= 12) and 2 <= df[f].nunique() <= 60][:2]
    if len(kat) < 2:
        raise Salah("Mosaik butuh dua kolom kategori (teks atau angka dengan sedikit nilai berbeda).")
    a, b = kat
    ta = df[a].astype(str).where(df[a].astype(str).isin(df[a].astype(str).value_counts().head(8).index), "lainnya")
    tb = df[b].astype(str).where(df[b].astype(str).isin(df[b].astype(str).value_counts().head(8).index), "lainnya")
    tabel_silang = pd.crosstab(ta, tb)
    chi2, p, dk, harap = chi2_contingency(tabel_silang.to_numpy())
    sisa = (tabel_silang.to_numpy() - harap) / np.sqrt(np.where(harap > 0, harap, 1))
    keluar["silang"] = {"baris_nama": a, "kolom_nama": b, "baris": [str(x) for x in tabel_silang.index], "kolom": [str(x) for x in tabel_silang.columns],
                        "amati": tabel_silang.to_numpy().tolist(), "harap": [[_bulat(v) for v in r] for r in harap],
                        "sisa": [[_bulat(v) for v in r] for r in sisa], "chi2": _bulat(chi2), "p": float(f"{p:.4g}"), "dk": int(dk)}
    keluar["catatan"] = ("Kedua kolom saling berkaitan (p < 0,05)." if p < 0.05 else "Tidak ada bukti kaitan kedua kolom (p ≥ 0,05).") + \
        " Sel merah = lebih banyak dari dugaan, biru = lebih sedikit."
    return keluar


def _dendrogram(keluar: dict, df: pd.DataFrame, fitur: list[str], bersih: dict) -> dict:
    """Pohon pengelompokan bertingkat atas sampai 40 baris (padanan 'Hierarchical Clustering')."""
    from scipy.cluster.hierarchy import dendrogram, linkage

    ambil = np.random.default_rng(BENIH).choice(len(df), min(len(df), 40), replace=False)
    sub = df.iloc[np.sort(ambil)]
    z = _penyiap(sub[fitur], bersih, True).fit_transform(sub[fitur])
    if z.shape[1] < 1 or len(z) < 5:
        raise Salah("Dendrogram butuh minimal 5 baris dan satu kolom.")
    nama_kol = next((f for f in fitur if not pd.api.types.is_numeric_dtype(df[f])), None)
    label = [str(v)[:14] for v in (sub[nama_kol] if nama_kol else sub.index)]
    d = dendrogram(linkage(z, "ward"), no_plot=True, labels=label)
    keluar["dendro"] = {"x": [[_bulat(v) for v in r] for r in d["icoord"]], "y": [[_bulat(v) for v in r] for r in d["dcoord"]], "label": d["ivl"]}
    keluar["catatan"] = f"Dihitung dari {len(sub)} baris contoh (acak, tetap), jarak Ward. Cabang pendek = baris yang mirip."
    return keluar


def _nomogram(keluar: dict, df: pd.DataFrame, fitur: list[str], target: str, bersih: dict, kolom: dict) -> dict:
    """Pengaruh tiap fitur pada model logistik biner dalam skala poin 0-100 (versi sederhana dari 'Nomogram')."""
    from sklearn.linear_model import LogisticRegression

    if target not in df.columns:
        raise Salah("Pilih kolom target (dua kategori) di kotak 'Pilih kolom'.")
    data = df.dropna(subset=[target])
    y = data[target].astype(str)
    if y.nunique() != 2:
        raise Salah(f"Nomogram butuh target dengan tepat dua kategori (sekarang {y.nunique()}).")
    siap = _penyiap(data[fitur], bersih, True)
    z = siap.fit_transform(data[fitur])
    nama = [str(x).split("__", 1)[-1] for x in siap.get_feature_names_out()]
    m = LogisticRegression(max_iter=500).fit(z, y)
    positif = str(m.classes_[1])
    rentang: dict[str, list[float]] = {f: [] for f in fitur}
    for j, kz in enumerate(nama):
        asal = max((f for f in fitur if kz == f or kz.startswith(f + "_")), key=len, default=None)
        if asal:
            lo, hi = (float(np.clip(z[:, j].min(), -3, 3)), float(np.clip(z[:, j].max(), -3, 3)))
            rentang[asal] += [m.coef_[0][j] * lo, m.coef_[0][j] * hi]
    span = {f: (max(v) - min(v) if v else 0.0) for f, v in rentang.items()}
    puncak = max(span.values()) or 1.0
    urut = sorted(span.items(), key=lambda t: -t[1])
    keluar["tabel"] = tabel(pd.DataFrame([(i + 1, f, round(100 * s / puncak, 1)) for i, (f, s) in enumerate(urut)],
                                         columns=["peringkat", "kolom", f"poin pengaruh pada '{positif}' (0-100)"]))
    keluar["batang"] = [{"kolom": f, "persen": round(100 * s / puncak, 1)} for f, s in urut[:15]]
    keluar["catatan"] = f"Model logistik untuk peluang '{positif}'. Poin besar = nilai kolom itu paling menggeser peluang."
    return keluar


def _sentimen(keluar: dict, df: pd.DataFrame, fitur: list[str]) -> dict:
    """Nada teks lewat kamus kata positif/negatif sederhana (Indonesia + Inggris): kasar, bukan pemahaman bahasa."""
    import re

    teks = [f for f in fitur if not pd.api.types.is_numeric_dtype(df[f])]
    teks = sorted(teks, key=lambda f: -float(df[f].dropna().astype(str).str.len().mean() or 0))[:1]
    if not teks:
        raise Salah("Butuh kolom teks (uraian, keluhan, komentar) di antara kolom yang dipilih.")
    dok = df[teks[0]].dropna().astype(str)
    if len(dok) < 20:
        raise Salah("Butuh minimal 20 baris teks yang terisi.")
    skor = []
    for t in dok:
        kata = re.findall(r"[^\W\d_]+", t.lower())
        skor.append(sum(k in KATA_POSITIF for k in kata) - sum(k in KATA_NEGATIF for k in kata))
    s = pd.Series(skor, index=dok.index)
    nada = np.where(s > 0, "positif", np.where(s < 0, "negatif", "netral"))
    hitung = pd.Series(nada).value_counts()
    keluar["tabel"] = tabel(pd.DataFrame([(k, int(hitung.get(k, 0)), round(100 * hitung.get(k, 0) / len(dok), 1)) for k in ("positif", "netral", "negatif")],
                                         columns=["nada", "jumlah baris", "%"]))
    contoh = pd.DataFrame({"teks": dok.str.slice(0, 90), "skor": s}).sort_values("skor")
    keluar["batang"] = [{"kolom": k, "persen": round(100 * hitung.get(k, 0) / len(dok), 1)} for k in ("positif", "netral", "negatif")]
    keluar["catatan"] = f"Kolom teks: {teks[0]}. Penilaian dari kamus kata, tidak memahami sindiran atau negasi; pakai sebagai gambaran kasar. Paling negatif: " + \
        " | ".join(contoh["teks"].head(2)) + ". Paling positif: " + " | ".join(contoh["teks"].tail(2)) + "."
    return keluar


def _selisih(v: np.ndarray, d: int) -> np.ndarray:
    for _ in range(d):
        v = np.diff(v)
    return v


def _polinom(koef: np.ndarray, musim_koef: np.ndarray, m: int, tanda: float) -> np.ndarray:
    """Polinom lag penuh [1, c1, c2, ...] = (1 + tanda*Σ koef B^i)(1 + tanda*Σ musim B^(m j)); tanda -1 untuk AR, +1 untuk MA."""
    a = np.r_[1.0, tanda * koef] if len(koef) else np.array([1.0])
    if len(musim_koef) and m:
        b = np.zeros(len(musim_koef) * m + 1)
        b[0] = 1.0
        for j, v in enumerate(musim_koef, 1):
            b[j * m] = tanda * v
        a = np.convolve(a, b)
    return a


def _pecah(par: np.ndarray, orde: tuple[int, int, int, int], konstan: bool):
    p, q, bp, bq = orde
    phi, theta = par[:p], par[p:p + q]
    musim_ar, musim_ma = par[p + q:p + q + bp], par[p + q + bp:p + q + bp + bq]
    c = float(par[p + q + bp + bq]) if konstan else 0.0
    return phi, theta, musim_ar, musim_ma, c


def _sisa_css(par: np.ndarray, w: np.ndarray, orde: tuple[int, int, int, int], m: int, konstan: bool) -> np.ndarray:
    """Galat satu langkah SARMA (jumlah kuadrat bersyarat, galat awal nol) lewat penyaring linear."""
    from scipy.signal import lfilter

    phi, theta, sar, sma, c = _pecah(par, orde, konstan)
    ar, ma = _polinom(phi, sar, m, -1.0), _polinom(theta, sma, m, 1.0)
    return lfilter(ar, ma, w - c)[max(len(ar), len(ma)) - 1:]


def _sah(par: np.ndarray, orde: tuple[int, int, int, int], m: int) -> bool:
    """Stasioner dan terbalikkan: semua akar polinom AR dan MA (lag penuh) di luar lingkaran satuan."""
    phi, theta, sar, sma, _ = _pecah(par, orde, False)
    for poli in (_polinom(phi, sar, m, -1.0), _polinom(theta, sma, m, 1.0)):
        if len(poli) > 1:
            akar = np.roots(poli[::-1])
            if len(akar) and np.abs(akar).min() <= 1.001:
                return False
    return True


def _cocok_arima(w: np.ndarray, orde: tuple[int, int, int, int], m: int, konstan: bool):
    from scipy.optimize import minimize

    n_par = sum(orde) + (1 if konstan else 0)
    x0 = np.zeros(n_par)
    if konstan:
        x0[-1] = float(w.mean())
    if sum(orde) == 0:
        return x0, float(((w - (x0[-1] if konstan else 0.0)) ** 2).sum())
    f = lambda a: float((_sisa_css(a, w, orde, m, konstan) ** 2).sum()) if _sah(a, orde, m) else 1e18  # noqa: E731
    r = minimize(f, x0, method="Nelder-Mead", options={"maxiter": 300 * n_par, "xatol": 1e-4, "fatol": 1e-6})
    return None if r.fun >= 1e17 else (r.x, float(r.fun))


def _pilih_d(v: np.ndarray) -> int:
    """Banyaknya selisih: tambah selisih selama deret masih punya tren kuat atau autokorelasi lag-1 > 0,9."""
    d, cur = 0, v
    while d < 2 and len(cur) > 20:
        r1 = float(np.corrcoef(cur[:-1], cur[1:])[0, 1]) if cur.std() > 0 else 0.0
        tren = abs(float(np.corrcoef(np.arange(len(cur)), cur)[0, 1])) if cur.std() > 0 else 0.0
        if r1 > 0.9 or tren > 0.6:
            cur, d = np.diff(cur), d + 1
        else:
            break
    return d


def _pilih_musim(v: np.ndarray) -> int:
    """Periode musiman bila autokorelasi (tren linear dibuang) punya puncak jelas pada periode itu; 0 bila tidak ada."""
    x = v - np.polyval(np.polyfit(np.arange(len(v)), v, 1), np.arange(len(v)))
    if x.std() == 0:
        return 0
    terbaik, nilai = 0, 0.4
    for m in (4, 7, 12, 24, 52):
        if len(x) < 3 * m:
            continue
        ac = lambda k: float(np.corrcoef(x[:-k], x[k:])[0, 1])   # noqa: E731
        r = ac(m)
        if r > nilai and r > ac(m - 1) + 0.03 and r > ac(m + 1) + 0.03:
            terbaik, nilai = m, r
    return terbaik


def _deret(keluar: dict, df: pd.DataFrame, fitur: list[str]) -> dict:
    """SARIMA(p,d,q)(P,D,Q)m: selisih musiman D dan biasa d dipilih otomatis; orde AR/MA biasa (<=2) dan musiman (<=1)
    dipilih dengan AIC; parameter diduga dengan jumlah kuadrat bersyarat (scipy). Ramalan 12 titik, pita 95% dari bobot psi,
    uji Ljung-Box pada sisa. Tanpa periode musiman terdeteksi, modelnya ARIMA(p,d,q) biasa (p,q sampai 3)."""
    from scipy.stats import chi2

    angka = [f for f in fitur if pd.api.types.is_numeric_dtype(df[f])]
    if not angka:
        raise Salah("Deret waktu butuh kolom angka (nilai tiap periode, berurutan menurut baris).")
    f = angka[0]
    v = df[f].dropna().astype(float).to_numpy()
    if len(v) < 30:
        raise Salah("Butuh minimal 30 titik berurutan.")
    m = _pilih_musim(v)
    dasar = v[m:] - v[:-m] if m else v
    d = _pilih_d(dasar)
    w = _selisih(dasar, d)
    konstan = d <= 1
    maks_pq, kisi_musim = (2, [(a, b) for a in (0, 1) for b in (0, 1)]) if m else (3, [(0, 0)])
    terbaik = None
    for p in range(maks_pq + 1):
        for q in range(maks_pq + 1):
            for bp, bq in kisi_musim:
                orde = (p, q, bp, bq)
                r = _cocok_arima(w, orde, m, konstan)
                if r is None:
                    continue
                par, rss = r
                n = len(w) - max(p + bp * m, q + bq * m)
                if n < 15:
                    continue
                aic = n * np.log((rss / n) or 1e-12) + 2 * (sum(orde) + (1 if konstan else 0) + 1)
                if terbaik is None or aic < terbaik[0]:
                    terbaik = (aic, orde, par, rss, n)
    if terbaik is None:
        raise Salah("Model ARIMA tidak ditemukan untuk deret ini.")
    aic, orde, par, rss, n = terbaik
    p, q, bp, bq = orde
    phi, theta, sar, sma, c = _pecah(par, orde, konstan)
    ar_lag = _polinom(phi, sar, m, -1.0)
    ma_lag = _polinom(theta, sma, m, 1.0)
    phi_f, theta_f = -ar_lag[1:], ma_lag[1:]
    sigma = float(np.sqrt(rss / n))
    z = w - c                                                # c = rata-rata (atau drift) yang diduga: model pada simpangan darinya
    e_list = list(np.zeros(len(z)))
    for t in range(len(z)):                                  # galat historis penuh (suku MA saat meramal)
        ar = sum(phi_f[i] * z[t - 1 - i] for i in range(len(phi_f)) if t - 1 - i >= 0)
        ma = sum(theta_f[j] * e_list[t - 1 - j] for j in range(len(theta_f)) if t - 1 - j >= 0)
        e_list[t] = z[t] - ar - ma
    sisa = np.array(e_list[max(len(ar_lag), len(ma_lag)) - 1:])
    w_list, ramal_w = list(z), []
    for _ in range(12):
        nxt = sum(phi_f[i] * w_list[-1 - i] for i in range(len(phi_f)) if len(w_list) > i) \
            + sum(theta_f[j] * e_list[-1 - j] for j in range(len(theta_f)) if len(e_list) > j)
        w_list.append(nxt)
        e_list.append(0.0)
        ramal_w.append(nxt + c)
    hasil = np.array(ramal_w)
    for tingkat in range(d, 0, -1):
        hasil = _selisih(dasar, tingkat - 1)[-1] + np.cumsum(hasil)
    if m:
        riwayat_v = list(v)
        for x in hasil:
            riwayat_v.append(float(x) + riwayat_v[-m])
        hasil = np.array(riwayat_v[len(v):])
    ar_penuh = ar_lag
    for _ in range(d):
        ar_penuh = np.convolve(ar_penuh, [1.0, -1.0])
    if m:
        ar_penuh = np.convolve(ar_penuh, np.r_[1.0, np.zeros(m - 1), -1.0])
    psi = [1.0]
    for j in range(1, 12):
        suku = (theta_f[j - 1] if j <= len(theta_f) else 0.0) - sum(ar_penuh[i] * psi[j - i] for i in range(1, min(j, len(ar_penuh) - 1) + 1))
        psi.append(suku)
    lebar = [1.96 * sigma * float(np.sqrt(sum(x * x for x in psi[:h + 1]))) for h in range(12)]
    lag = min(12, max(4, len(sisa) // 5))
    ac = [float(np.corrcoef(sisa[:-k], sisa[k:])[0, 1]) if sisa.std() > 0 else 0.0 for k in range(1, lag + 1)]
    q_lb = len(sisa) * (len(sisa) + 2) * sum(a * a / (len(sisa) - k - 1) for k, a in enumerate(ac))
    p_lb = float(1 - chi2.cdf(q_lb, max(1, lag - sum(orde))))
    keluar["deret"] = {"kolom": f, "aktual": [_bulat(a) for a in v[-80:]], "ramalan": [_bulat(a) for a in hasil],
                       "bawah": [_bulat(a - b) for a, b in zip(hasil, lebar)], "atas": [_bulat(a + b) for a, b in zip(hasil, lebar)],
                       "p": p, "d": d, "q": q, "P": bp, "Q": bq, "D": 1 if m else 0, "musim": m, "aic": _bulat(aic),
                       "ljung_box_p": round(p_lb, 3)}
    keluar["tabel"] = tabel(pd.DataFrame([("AR (p)", p), ("Selisih (d)", d), ("MA (q)", q), ("AR musiman (P)", bp), ("Selisih musiman (D)", 1 if m else 0),
                                          ("MA musiman (Q)", bq), ("Periode musiman", m or "tidak ada"), ("AIC", _bulat(aic)),
                                          ("Simpangan galat", _bulat(sigma)), ("Ljung-Box p (sisa)", round(p_lb, 3))],
                                         columns=["ukuran", "nilai"]))
    nama_model = f"ARIMA({p},{d},{q})" + (f"({bp},1,{bq}){m}" if m else "")
    keluar["catatan"] = (f"Kolom {f}: model {nama_model} pilihan AIC, baris dianggap berurutan menurut waktu. Pita = perkiraan 95%. "
                         + ("Sisa model tampak acak (Ljung-Box p ≥ 0,05)." if p_lb >= 0.05 else
                            "Sisa model masih berpola (Ljung-Box p < 0,05): ramalan kurang dapat diandalkan."))
    return keluar


def _peringkat(keluar: dict, df: pd.DataFrame, fitur: list[str], target: str, bersih: dict, kolom: dict) -> dict:
    """Peringkat fitur lewat informasi bersama (mutual information): menangkap hubungan tak linear."""
    from sklearn.feature_selection import mutual_info_classif, mutual_info_regression

    if target not in df.columns:
        raise Salah("Peringkat fitur butuh target: pilih kolom target di kotak 'Pilih kolom'.")
    data = df.dropna(subset=[target])
    if len(data) < 30:
        raise Salah("Butuh minimal 30 baris yang targetnya terisi.")
    tugas = _tugas(data[target], kolom.get("tugas"))
    siap = _penyiap(data[fitur], bersih, True)
    z = siap.fit_transform(data[fitur])
    nama = [str(x) for x in siap.get_feature_names_out()]
    ukur = data[target].astype(str) if tugas == "klasifikasi" else data[target].astype(float)
    if len(z) > 20_000:
        ambil = np.random.default_rng(BENIH).choice(len(z), 20_000, replace=False)
        z, ukur = z[ambil], ukur.iloc[ambil]
    skor = (mutual_info_classif if tugas == "klasifikasi" else mutual_info_regression)(z, ukur, random_state=BENIH)
    total: dict[str, float] = {f: 0.0 for f in fitur}
    for kolom_z, v in zip(nama, skor):
        sisa = kolom_z.split("__", 1)[-1]
        asal = max((f for f in fitur if sisa == f or sisa.startswith(f + "_")), key=len, default=None)
        if asal:
            total[asal] = max(total[asal], float(v))          # kolom teks: nilai terbaik di antara kategorinya
    puncak = max(total.values()) or 1.0
    urut = sorted(total.items(), key=lambda t: -t[1])
    keluar["tabel"] = tabel(pd.DataFrame([(i + 1, f, round(v, 4), round(100 * v / puncak, 1)) for i, (f, v) in enumerate(urut)],
                                         columns=["peringkat", "kolom", "informasi bersama", "% dari terbaik"]))
    keluar["batang"] = [{"kolom": f, "persen": round(100 * v / puncak, 1)} for f, v in urut[:15]]
    keluar["tugas"] = tugas
    keluar["target"] = target
    if urut and urut[0][1] > 0 and urut[0][1] > 4 * (urut[1][1] if len(urut) > 1 else 0) and tugas == "klasifikasi":
        keluar["peringatan"].append(f"{urut[0][0]} jauh di atas yang lain: periksa apakah kolom ini sebenarnya berisi jawabannya.")
    return keluar


def _asosiasi(keluar: dict, df: pd.DataFrame, fitur: list[str], atur: dict) -> dict:
    """Aturan 'jika A dan B maka C' (Apriori sampai 3 butir): dukungan, keyakinan, lift."""
    dukung = _angka(atur.get("dukungan"), 5, 1, 50) / 100
    yakin = _angka(atur.get("keyakinan"), 60, 10, 100) / 100
    butir: dict[str, np.ndarray] = {}
    for f in fitur:
        s = df[f]
        if pd.api.types.is_numeric_dtype(s) and s.nunique() > 12:
            s = pd.qcut(s.rank(method="first"), 4, labels=["rendah", "sedang-rendah", "sedang-tinggi", "tinggi"]).astype(object)
        elif s.nunique() > 40:
            continue
        s = s.astype(object).where(s.notna(), None)
        for nilai in s.dropna().unique():
            butir[f"{f} = {nilai}"] = (s == nilai).to_numpy()
    n = len(df)
    sering = {k: v for k, v in butir.items() if v.mean() >= dukung}
    sering = dict(sorted(sering.items(), key=lambda t: -t[1].mean())[:60])
    nama = list(sering)
    if len(nama) < 2:
        raise Salah("Tidak ada butir yang cukup sering muncul. Turunkan batas dukungan atau pilih kolom kategori.")
    x = np.stack([sering[k] for k in nama]).astype(np.float32)
    pasangan = (x @ x.T) / n
    set_sering: dict[tuple, float] = {(i,): float(x[i].mean()) for i in range(len(nama))}
    for a in range(len(nama)):
        for b in range(a + 1, len(nama)):
            if nama[a].split(" = ", 1)[0] != nama[b].split(" = ", 1)[0] and pasangan[a, b] >= dukung:
                set_sering[(a, b)] = float(pasangan[a, b])
    tiga = 0
    for (a, b) in [k for k in set_sering if len(k) == 2]:
        for c in range(b + 1, len(nama)):
            if tiga >= 3000:
                break
            if (a, c) in set_sering and (b, c) in set_sering:
                tiga += 1
                dukungan = float((x[a] * x[b] * x[c]).mean())
                if dukungan >= dukung:
                    set_sering[(a, b, c)] = dukungan
    aturan = []
    for isi, d in set_sering.items():
        if len(isi) < 2:
            continue
        for k in isi:                                                  # akibat = satu butir
            sebab = tuple(i for i in isi if i != k)
            dasar = set_sering.get(sebab)
            if not dasar:
                continue
            kunci = d / dasar
            if kunci >= yakin:
                aturan.append((" DAN ".join(nama[i] for i in sebab), nama[k], d, kunci, kunci / set_sering[(k,)]))
    if not aturan:
        raise Salah("Tidak ada aturan yang memenuhi batas. Turunkan batas keyakinan atau dukungan.")
    aturan.sort(key=lambda t: (-t[4], -t[3]))
    keluar["tabel"] = tabel(pd.DataFrame([(a, b, round(100 * d, 1), round(100 * k, 1), round(g, 2)) for a, b, d, k, g in aturan[:30]],
                                         columns=["jika", "maka", "dukungan %", "keyakinan %", "lift"]))
    keluar["jumlah_aturan"] = len(aturan)
    keluar["catatan"] = "Lift di atas 1 berarti kedua hal muncul bersama lebih sering daripada kebetulan."
    return keluar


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

    hasil["jelajah"] = []
    for n in node.values():
        if n["jenis"] == "jelajah":
            r = _rantai(n["id"], node, induk)
            if "data" not in r:
                raise Salah("Kotak 'Jelajahi data' belum tersambung ke Data.")
            hasil["jelajah"].append(_jelajah(n, r, df))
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
    elif not hasil["tanpa_target"] and not hasil["jelajah"]:
        hasil["hanya_data"] = True
    return hasil
