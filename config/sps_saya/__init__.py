"""Halaman "Milik Saya", tombol Bagikan, dan login cepat (passkey).

    halaman.py   /saya/ : dashboard, chart, dataset, story milik sendiri & yang dibagikan
    bagikan.py   siapa boleh membuka dashboard / story
    passkey.py   masuk dengan Windows Hello / sidik jari (WebAuthn), tanpa menyimpan foto atau sidik jari
"""


def daftarkan(app) -> None:
    from sps_saya import bagikan, halaman, passkey
    app.register_blueprint(halaman.bp)
    app.register_blueprint(bagikan.bp)
    app.register_blueprint(passkey.bp)
