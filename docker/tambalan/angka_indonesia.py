"""Angka ringkas chart & dashboard gaya Indonesia: 1,5 rb / jt / M / T (bawaan Superset: 1.5k/M/B/T).

Formatter SMART_NUMBER tertanam di berkas JavaScript Superset dan tidak bisa diatur lewat config, jadi
ditambal saat image dibangun. Gagal (build berhenti) bila polanya tidak ditemukan, mis. setelah naik versi.
"""
import pathlib
import re
import sys

POLA = re.compile(r'return (\w)>=1e3\?(\w)\((\w)\)\.replace\("G","B"\):\1>=1\?(\w)\(\3\):\1>=\.001\?(\w)\(\3\):')


def ganti(m):
    t, besar, e, satuan, kecil = m.groups()
    return (f'return {t}>=1e3?{besar}({e}).replace(".",",").replace(/[kMGT]$/,'
            f'x=>({{k:" rb",M:" jt",G:" M",T:" T"}})[x]):{t}>=1?{satuan}({e}).replace(".",","):'
            f'{t}>=.001?{kecil}({e}).replace(".",","):')


def tambal(folder: str) -> int:
    jumlah = 0
    for berkas in pathlib.Path(folder).glob("*.js"):
        isi = berkas.read_text(encoding="utf-8")
        baru, n = POLA.subn(ganti, isi)
        if n:
            berkas.write_text(baru, encoding="utf-8")
            for padat in (berkas.with_name(berkas.name + ".gz"), berkas.with_name(berkas.name + ".br")):
                padat.unlink(missing_ok=True)          # versi terkompresi lama jangan disajikan
            jumlah += n
    return jumlah


if __name__ == "__main__":
    n = tambal(sys.argv[1])
    if not n:
        sys.exit("angka_indonesia: pola formatter angka tidak ditemukan")
    print(f"angka_indonesia: {n} formatter ditambal")
