"""tests/emas/uji_s01_inkremental.py: ekstrak inkremental tidak boleh melewatkan baris yang bernilai sama.

Jalankan: PYTHONPATH=config python tests/emas/uji_s01_inkremental.py
Kode lama memberi 110 dari 150 baris; harus 150 dari 150. Butuh sqlalchemy 1.4 dan pyyaml (cetak biru hal. 72)."""
import types
import sqlalchemy as sa
from sps_engine import ekstrak as E
mesin = sa.create_engine("sqlite://", poolclass=sa.pool.StaticPool)
class Kolom:
    is_active, expression = True, None
    def __init__(self, nama): self.column_name = nama
class Database:
    def get_dialect(self): return mesin.dialect
def isi(s, awal, akhir, tanggal):
    for i in range(awal, akhir):
        s.execute(sa.text("insert into trx values (:i, :t)"), {"i": i, "t": tanggal})
asal = types.SimpleNamespace(columns=[Kolom("id"), Kolom("tgl")], sql=None, table_name="trx", schema=None, database=Database())
with mesin.connect() as s:
    s.execute(sa.text("create table trx (id int, tgl text)"))
    isi(s, 1, 61, "2026-12-27"); isi(s, 61, 101, "2026-12-28")
    hasil = {b.id: b.tgl for b in s.execute(sa.text(E._query_sumber(asal)))}
    terakhir = max(hasil.values())
    isi(s, 101, 141, "2026-12-28"); isi(s, 141, 151, "2026-12-29")
    for b in s.execute(sa.text(E._query_sumber(asal, "tgl", terakhir))):
        hasil[b.id] = b.tgl
    sumber = s.execute(sa.text("select count(*) from trx")).scalar()
assert len(hasil) == sumber, f"ekstrak {len(hasil)} dari {sumber} baris"
print("LULUS", len(hasil), "dari", sumber)
