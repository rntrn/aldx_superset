"""Sel CSV yang aman dibuka di Excel/LibreOffice.

Teks berawalan = + - @ (atau tab/CR) dibaca aplikasi lembar kerja sebagai RUMUS, sehingga isi data bisa menjalankan
rumus di komputer pengunduh. Sel seperti itu diberi tanda petik di depan. Angka (mis. -5 atau +3,2) dibiarkan.
"""

from __future__ import annotations

import re

_AWAL = ("=", "+", "-", "@", "\t", "\r")
_ANGKA = re.compile(r"^[+-]?\d[\d.,]*(e[+-]?\d+)?%?$", re.I)


def aman(v):
    if isinstance(v, str) and v.startswith(_AWAL) and not _ANGKA.match(v):
        return "'" + v
    return v


def aman_df(df):
    """Salinan DataFrame dengan nama kolom dan isi teks yang aman; kolom angka tidak disentuh."""
    hasil = df.copy()
    for i in range(hasil.shape[1]):
        k = hasil.iloc[:, i]
        if k.dtype.kind not in "biufmM":
            hasil.isetitem(i, k.astype(object).map(aman))
    hasil.columns = [aman(str(c)) for c in hasil.columns]
    return hasil
