"""Lab ML (/ml/): model siap pakai (Python + numpy) dan skrip Python/R di wadah terisolasi.

    model.py     regresi linear, regresi logistik, k-NN, pohon keputusan, k-means
    pelari.py    antrean skrip ke wadah "ml" (server/ml/pelari.py): tanpa jaringan, tanpa rahasia
    tampilan.py  halaman & API
"""


def daftarkan(app) -> None:
    from sps_ml import tampilan
    app.register_blueprint(tampilan.bp)
