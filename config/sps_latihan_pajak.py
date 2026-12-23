"""Contoh kasus PERPAJAKAN (sudut pandang fiskus) untuk latihan analisis. Semua data REKAAN.

Database PostgreSQL tersendiri `pajak_contoh` (terpisah dari metadata ALDx), satu skema `pajak`, +-10,7 juta baris,
dengan kunci asing antar tabel. Koneksi ALDx "Contoh Pajak (PostgreSQL)" memakai akun HANYA-BACA `pajak_baca`
(sandi acak, dibuat ulang tiap dimuat). TIDAK dimuat otomatis oleh installer; jalankan:

    scripts\\data-latihan.ps1 -Pajak

Pola yang SENGAJA ditanam (untuk dicari peserta latihan), lihat docs/42-contoh-kasus-pajak.md:
  - sebagian PKP melaporkan DPP di SPT Masa jauh di bawah faktur yang diterbitkannya;
  - sebagian kecil PKP baru terdaftar menerbitkan faktur besar tanpa pernah menyetor PPN;
  - SPT Tahunan yang terlambat atau tidak dilaporkan.
"""

from __future__ import annotations

import logging
import secrets
import time

import sps_latihan_sumber as LS

log = logging.getLogger(__name__)

NAMA_DB, AKUN_BACA, SKEMA = "pajak_contoh", "pajak_baca", "pajak"
NAMA_KONEKSI = "Contoh Pajak (PostgreSQL)"

TABEL = {  # tabel: penjelasan dataset
    "kpp": "Kantor pelayanan pajak (kd_kpp).",
    "klu": "Klasifikasi lapangan usaha (kd_klu).",
    "jenis_pajak": "Jenis pajak & kode akun (kd_jenis).",
    "wajib_pajak": "Master wajib pajak (id_wp); hubungkan ke kpp lewat kd_kpp dan klu lewat kd_klu.",
    "spt_tahunan": "SPT Tahunan PPh per wajib pajak per tahun pajak.",
    "spt_masa_ppn": "SPT Masa PPN per PKP per bulan (masa).",
    "faktur_pajak": "Faktur pajak: penjual (id_penjual) ke pembeli (id_pembeli).",
    "setoran": "Setoran pajak per wajib pajak (kd_jenis, masa_pajak, tgl_setor).",
    "sp2dk": "Surat permintaan penjelasan atas data/keterangan.",
    "pemeriksaan": "Pemeriksaan pajak dan hasilnya.",
    "ketetapan": "Surat tagihan/ketetapan (STP, SKPKB) dan sisa tunggakan.",
    "rekon_ppn": "Rekonsiliasi per PKP per bulan: DPP menurut faktur vs menurut SPT Masa (selisih).",
    "kepatuhan_wp": "Ringkasan per wajib pajak per tahun: identitas, SPT, faktur, setoran, tindakan.",
}

PEMBUKA = f"""
SET max_parallel_workers_per_gather = 0;
SET synchronous_commit = off;
SELECT setseed(0.2026);
DROP SCHEMA IF EXISTS {SKEMA} CASCADE;
CREATE SCHEMA {SKEMA};
SET search_path = {SKEMA};
"""

# Tiap langkah = (keterangan, SQL). Jumlah baris dikendalikan angka di generate_series.
LANGKAH = [
    ("referensi", """
CREATE TABLE kpp AS
  SELECT lpad((900 + g)::text, 3, '0') AS kd_kpp,
         'KPP Contoh ' || (ARRAY['Jakarta','Bandung','Semarang','Surabaya','Medan','Makassar','Balikpapan','Denpasar'])[1 + (g-1) % 8]
           || ' ' || (1 + (g-1) / 8) AS nm_kpp,
         (ARRAY['Kanwil Jakarta','Kanwil Jawa Barat','Kanwil Jawa Tengah','Kanwil Jawa Timur','Kanwil Sumatera Utara',
                'Kanwil Sulawesi Selatan','Kanwil Kalimantan Timur','Kanwil Bali'])[1 + (g-1) % 8] AS kanwil,
         (ARRAY['DKI Jakarta','Jawa Barat','Jawa Tengah','Jawa Timur','Sumatera Utara','Sulawesi Selatan',
                'Kalimantan Timur','Bali'])[1 + (g-1) % 8] AS provinsi
  FROM generate_series(1, 40) g;
CREATE TABLE klu (kd_klu text, uraian text, sektor text, rasio_laba numeric);
INSERT INTO klu VALUES
 ('01111','Pertanian jagung','Pertanian',0.12),('05100','Pertambangan batu bara','Pertambangan',0.22),
 ('10710','Industri roti dan kue','Industri',0.10),('14111','Industri pakaian jadi','Industri',0.09),
 ('20231','Industri kosmetik','Industri',0.15),('41011','Konstruksi gedung','Konstruksi',0.08),
 ('45101','Perdagangan mobil','Perdagangan',0.05),('46100','Perdagangan besar komisi','Perdagangan',0.04),
 ('47111','Ritel swalayan','Perdagangan',0.05),('49431','Angkutan barang','Transportasi',0.09),
 ('55110','Hotel bintang','Akomodasi',0.14),('56101','Restoran','Akomodasi',0.11),
 ('61100','Telekomunikasi kabel','Informasi',0.18),('62019','Pemrograman komputer','Informasi',0.20),
 ('68111','Real estat','Properti',0.17),('69100','Jasa hukum','Jasa profesional',0.30),
 ('70209','Konsultasi manajemen','Jasa profesional',0.25),('82990','Jasa penunjang usaha','Jasa',0.13),
 ('85499','Pendidikan lainnya','Pendidikan',0.16),('86105','Klinik','Kesehatan',0.18);
CREATE TABLE jenis_pajak (kd_jenis text, nm_jenis text, kd_akun text);
INSERT INTO jenis_pajak VALUES ('PPN','PPN Dalam Negeri','411211'),('PPH21','PPh Pasal 21','411121'),
 ('PPH23','PPh Pasal 23','411124'),('PPH25B','PPh Pasal 25 Badan','411126'),('PPH25OP','PPh Pasal 25 Orang Pribadi','411125'),
 ('PPHF','PPh Final','411128');
"""),
    ("wajib pajak (200 ribu)", """
CREATE TABLE wajib_pajak AS
  WITH a AS (
    SELECT g AS id_wp, random() AS r1, random() AS r2, random() AS r3, random() AS r4 FROM generate_series(1, 200000) g)
  SELECT id_wp, '99' || lpad(id_wp::text, 14, '0') AS npwp,
         CASE WHEN id_wp % 5 = 0 OR id_wp % 7 = 0 THEN
                (ARRAY['PT','PT','CV'])[1 + id_wp % 3] || ' ' ||
                (ARRAY['Cahaya','Sumber','Mitra','Karya','Bumi','Sinar','Tirta','Graha','Surya','Anugerah'])[1 + floor(r1*10)::int] || ' ' ||
                (ARRAY['Nusantara','Sejahtera','Abadi','Makmur','Lestari','Perkasa','Mandiri','Sentosa'])[1 + floor(r2*8)::int] ||
                ' (Dummy ' || id_wp || ')'
              ELSE 'WP Orang Pribadi Dummy ' || id_wp END AS nama,
         CASE WHEN id_wp % 5 = 0 OR id_wp % 7 = 0 THEN 'Badan' ELSE 'Orang Pribadi' END AS jenis_wp,
         lpad((901 + floor(r1*40))::int::text, 3, '0') AS kd_kpp,
         (ARRAY['01111','05100','10710','14111','20231','41011','45101','46100','47111','49431','55110','56101','61100',
                '62019','68111','69100','70209','82990','85499','86105'])[1 + floor(r2*20)::int] AS kd_klu,
         CASE WHEN r3 < 0.62 THEN 'Mikro' WHEN r3 < 0.88 THEN 'Kecil' WHEN r3 < 0.98 THEN 'Menengah' ELSE 'Besar' END AS skala,
         (id_wp % 5 = 0) AS pkp,
         CASE WHEN id_wp % 1000 = 5 THEN date '2025-01-01' + floor(r4*120)::int
              ELSE date '2008-01-01' + floor(r4*5000)::int END AS tgl_daftar,
         CASE WHEN id_wp % 5 <> 0 AND r4 < 0.06 THEN 'Non-Efektif' ELSE 'Aktif' END AS status
  FROM a;
"""),
    ("faktur pajak (3 juta)", """
CREATE TABLE faktur_pajak AS
  WITH a AS (
    SELECT g AS id_faktur, floor(power(random(), 1.6) * 40000)::int + 1 AS urut_jual,
           floor(random() * 200000)::int + 1 AS id_pembeli, floor(random() * 1461)::int AS hari,
           random() AS r1, random() AS r2
    FROM generate_series(1, 2970000) g),
  b AS (
    SELECT id_faktur, urut_jual * 5 + CASE WHEN (urut_jual * 5) % 1000 = 5 THEN 5 ELSE 0 END AS id_penjual,
           id_pembeli, date '2022-01-01' + hari AS tgl_faktur, r1, r2 FROM a
    UNION ALL
    -- penerbit bermasalah: PKP baru (id_wp % 1000 = 5), faktur besar sejak 2025
    SELECT 2970000 + g, (floor(random() * 200)::int) * 1000 + 5, floor(random() * 200000)::int + 1,
           date '2025-05-01' + floor(random() * 240)::int, 0.999, random()
    FROM generate_series(1, 30000) g),
  c AS (
    SELECT b.*, (CASE w.skala WHEN 'Mikro' THEN 2 WHEN 'Kecil' THEN 12 WHEN 'Menengah' THEN 60 ELSE 300 END
                 * 1000000 * (0.1 + power(b.r2, 2) * 3) * CASE WHEN b.r1 = 0.999 THEN 8 ELSE 1 END)::bigint AS dpp
    FROM b JOIN wajib_pajak w ON w.id_wp = b.id_penjual)
  SELECT id_faktur, '010.' || lpad((id_faktur % 1000)::text, 3, '0') || '-' || lpad(id_faktur::text, 9, '0') AS nomor,
         tgl_faktur, id_penjual, id_pembeli, dpp, (dpp * CASE WHEN tgl_faktur < date '2022-04-01' THEN 0.10 ELSE 0.11 END)::bigint AS ppn,
         CASE WHEN r1 < 0.015 THEN 'Dibatalkan' WHEN r1 < 0.04 THEN 'Diganti' ELSE 'Normal' END AS status
  FROM c;
"""),
    ("SPT Masa PPN", """
CREATE TEMP TABLE keluar AS
  SELECT id_penjual AS id_wp, date_trunc('month', tgl_faktur)::date AS masa, sum(dpp)::bigint AS dpp,
         sum(ppn)::bigint AS ppn, count(*)::int AS n
  FROM faktur_pajak WHERE status <> 'Dibatalkan' GROUP BY 1, 2;
CREATE TEMP TABLE masuk AS
  SELECT id_pembeli AS id_wp, date_trunc('month', tgl_faktur)::date AS masa, sum(ppn)::bigint AS ppn
  FROM faktur_pajak WHERE status <> 'Dibatalkan' GROUP BY 1, 2;
CREATE TABLE spt_masa_ppn AS
  WITH a AS (
    SELECT k.id_wp, k.masa, k.dpp AS dpp_asli, k.ppn AS ppn_asli, coalesce(m.ppn, 0) AS ppn_masukan,
           -- PKP ke-19 dari tiap 485 id: melaporkan hanya 35-65% dari fakturnya
           CASE WHEN k.id_wp % 485 = 95 THEN 0.35 + random() * 0.30 ELSE 1 END AS porsi, random() AS r
    FROM keluar k LEFT JOIN masuk m ON m.id_wp = k.id_wp AND m.masa = k.masa
    WHERE random() > 0.02)                              -- 2% masa tidak dilaporkan sama sekali
  SELECT row_number() OVER (ORDER BY masa, id_wp)::int AS id_spt_masa, id_wp, masa,
         (dpp_asli * porsi)::bigint AS dpp_keluaran, (ppn_asli * porsi)::bigint AS ppn_keluaran,
         least(ppn_masukan, (ppn_asli * porsi * 0.9)::bigint) AS ppn_masukan,
         (ppn_asli * porsi)::bigint - least(ppn_masukan, (ppn_asli * porsi * 0.9)::bigint) AS kurang_bayar,
         (masa + interval '1 month')::date + CASE WHEN r < 0.90 THEN floor(r * 30)::int ELSE 30 + floor((r - 0.9) * 600)::int END AS tgl_lapor
  FROM a;
"""),
    ("SPT Tahunan", """
CREATE TABLE spt_tahunan AS
  WITH faktur AS (
    SELECT id_wp, extract(year FROM masa)::int AS tahun, sum(dpp_keluaran)::bigint AS dpp FROM spt_masa_ppn GROUP BY 1, 2),
  a AS (
    SELECT w.id_wp, t.tahun, w.jenis_wp, k.rasio_laba, f.dpp, random() AS r1, random() AS r2, random() AS r3,
           CASE w.skala WHEN 'Mikro' THEN 3e8 WHEN 'Kecil' THEN 2e9 WHEN 'Menengah' THEN 1.5e10 ELSE 2e11 END AS dasar
    FROM wajib_pajak w JOIN klu k USING (kd_klu) CROSS JOIN generate_series(2022, 2025) t(tahun)
    LEFT JOIN faktur f ON f.id_wp = w.id_wp AND f.tahun = t.tahun
    WHERE w.status = 'Aktif' AND extract(year FROM w.tgl_daftar) <= t.tahun),
  b AS (
    SELECT *, coalesce(dpp, (dasar * (0.3 + r1 * 1.4))::bigint) AS omzet,
           make_date(tahun + 1, CASE WHEN jenis_wp = 'Badan' THEN 4 ELSE 3 END, CASE WHEN jenis_wp = 'Badan' THEN 30 ELSE 31 END) AS batas
    FROM a WHERE r2 > 0.12),                             -- 12% tidak lapor
  c AS (
    SELECT *, (omzet * rasio_laba * (0.4 + r1))::bigint AS laba FROM b)
  SELECT row_number() OVER (ORDER BY tahun, id_wp)::int AS id_spt, id_wp, tahun AS tahun_pajak,
         CASE WHEN jenis_wp = 'Badan' THEN '1771' ELSE '1770' END AS formulir,
         batas AS tgl_jatuh_tempo,
         CASE WHEN r3 < 0.82 THEN batas - floor(r3 * 100)::int ELSE batas + 1 + floor((r3 - 0.82) * 900)::int END AS tgl_lapor,
         CASE WHEN r3 < 0.82 THEN 'Tepat waktu' ELSE 'Terlambat' END AS ketepatan,
         omzet AS peredaran_usaha, laba AS laba_neto,
         (laba * 0.22)::bigint AS pph_terutang, (laba * 0.22 * r1 * 0.9)::bigint AS kredit_pajak,
         (laba * 0.22)::bigint - (laba * 0.22 * r1 * 0.9)::bigint AS kurang_bayar
  FROM c;
"""),
    ("setoran (+-2,5 juta)", """
CREATE TABLE setoran AS
  WITH ppn AS (
    SELECT id_wp, 'PPN'::text AS kd_jenis, masa AS masa_pajak, tgl_lapor - 1 AS tgl_setor, kurang_bayar AS jumlah
    FROM spt_masa_ppn WHERE kurang_bayar > 0 AND id_wp % 1000 <> 5),     -- penerbit bermasalah tidak menyetor
  lain AS (
    SELECT floor(random() * 200000)::int + 1 AS id_wp, random() AS r1, random() AS r2,
           (date '2022-01-01' + floor(random() * 48)::int * interval '1 month')::date AS masa_pajak
    FROM generate_series(1, 1800000) g),
  semua AS (
    SELECT * FROM ppn
    UNION ALL
    SELECT l.id_wp, CASE WHEN l.r1 < 0.40 THEN 'PPH21' WHEN l.r1 < 0.55 THEN 'PPH23' WHEN l.r1 < 0.75 THEN 'PPHF'
                         WHEN w.jenis_wp = 'Badan' THEN 'PPH25B' ELSE 'PPH25OP' END,
           l.masa_pajak, (l.masa_pajak + interval '1 month')::date + floor(l.r2 * 25)::int,
           (CASE w.skala WHEN 'Mikro' THEN 3e5 WHEN 'Kecil' THEN 4e6 WHEN 'Menengah' THEN 4e7 ELSE 6e8 END * (0.2 + l.r2 * 2))::bigint
    FROM lain l JOIN wajib_pajak w ON w.id_wp = l.id_wp WHERE w.id_wp % 1000 <> 5)
  SELECT row_number() OVER ()::int AS id_setoran, upper(substr(md5(row_number() OVER ()::text), 1, 16)) AS ntpn,
         id_wp, kd_jenis, masa_pajak, tgl_setor, jumlah,
         (ARRAY['Bank Persepsi','Internet Banking','ATM','Kantor Pos','Marketplace'])[1 + floor(random() * 5)::int] AS kanal
  FROM semua;
"""),
    ("SP2DK, pemeriksaan, ketetapan", """
CREATE TABLE sp2dk AS
  SELECT g AS id_sp2dk, floor(random() * 200000)::int + 1 AS id_wp, 2022 + floor(random() * 3)::int AS tahun_pajak,
         date '2023-02-01' + floor(random() * 1000)::int AS tgl_terbit,
         (ARRAY['Selisih faktur dan SPT','Data pihak ketiga','Belum lapor SPT','Rasio laba tidak wajar'])[1 + floor(random() * 4)::int] AS dasar,
         (power(random(), 3) * 2e9)::bigint AS nilai_potensi,
         (ARRAY['Selesai','Selesai','Menunggu jawaban','Dibahas','Usul pemeriksaan'])[1 + floor(random() * 5)::int] AS status
  FROM generate_series(1, 40000) g;
CREATE TABLE pemeriksaan AS
  WITH a AS (
    SELECT g AS id_pemeriksaan, floor(random() * 200000)::int + 1 AS id_wp, 2022 + floor(random() * 3)::int AS tahun_pajak,
           date '2023-05-01' + floor(random() * 850)::int AS tgl_sp2, random() AS r1, random() AS r2
    FROM generate_series(1, 15000) g)
  SELECT id_pemeriksaan, id_wp, tahun_pajak,
         (ARRAY['Rutin','Khusus','Restitusi'])[1 + floor(r1 * 3)::int] AS jenis, tgl_sp2,
         CASE WHEN r2 < 0.8 THEN tgl_sp2 + 30 + floor(r1 * 240)::int END AS tgl_selesai,
         CASE WHEN r2 >= 0.8 THEN 'Berjalan' WHEN r2 < 0.5 THEN 'SKPKB' WHEN r2 < 0.65 THEN 'SKPN' ELSE 'SKPLB' END AS hasil,
         CASE WHEN r2 < 0.5 THEN (power(r1, 3) * 3e9)::bigint ELSE 0 END AS nilai_ketetapan
  FROM a;
CREATE TABLE ketetapan AS
  WITH a AS (
    SELECT g AS id_ketetapan, floor(random() * 200000)::int + 1 AS id_wp, random() AS r1, random() AS r2,
           date '2022-03-01' + floor(random() * 1350)::int AS tgl_terbit
    FROM generate_series(1, 90000) g),
  b AS (
    SELECT *, (power(r1, 4) * 8e8 + 100000)::bigint AS pokok FROM a)
  SELECT id_ketetapan, id_wp, CASE WHEN r2 < 0.75 THEN 'STP' ELSE 'SKPKB' END AS jenis, tgl_terbit,
         tgl_terbit + 30 AS tgl_jatuh_tempo, pokok, (pokok * 0.02 * (1 + floor(r1 * 12)))::bigint AS sanksi,
         CASE WHEN r2 * r1 < 0.45 THEN 0 ELSE (pokok * r2)::bigint END AS sisa_tunggakan,
         CASE WHEN r2 * r1 < 0.45 THEN 'Lunas' WHEN r1 < 0.8 THEN 'Belum lunas' ELSE 'Penagihan aktif' END AS status
  FROM b;
"""),
    ("tabel rekonsiliasi & ringkasan", """
CREATE TABLE rekon_ppn AS
  SELECT k.id_wp, w.nama, w.kd_kpp, k.masa, k.n AS jumlah_faktur, k.dpp AS dpp_faktur,
         coalesce(s.dpp_keluaran, 0) AS dpp_spt, k.dpp - coalesce(s.dpp_keluaran, 0) AS selisih_dpp,
         CASE WHEN s.id_wp IS NULL THEN 'Tidak lapor' WHEN k.dpp - s.dpp_keluaran > k.dpp * 0.05 THEN 'Kurang lapor'
              ELSE 'Sesuai' END AS hasil_rekon
  FROM keluar k JOIN wajib_pajak w USING (id_wp) LEFT JOIN spt_masa_ppn s ON s.id_wp = k.id_wp AND s.masa = k.masa;
CREATE TABLE kepatuhan_wp AS
  WITH s AS (SELECT id_wp, extract(year FROM tgl_setor)::int AS tahun, sum(jumlah)::bigint AS setor FROM setoran GROUP BY 1, 2),
  f AS (SELECT id_wp, extract(year FROM masa)::int AS tahun, sum(dpp_faktur)::bigint AS dpp, sum(selisih_dpp)::bigint AS selisih
        FROM rekon_ppn GROUP BY 1, 2)
  SELECT w.id_wp, t.tahun, w.nama, w.jenis_wp, w.skala, w.pkp, w.kd_kpp, p.kanwil, p.provinsi, k.sektor,
         CASE WHEN x.id_spt IS NULL THEN 'Tidak lapor' ELSE x.ketepatan END AS status_spt,
         coalesce(x.peredaran_usaha, 0) AS peredaran_usaha, coalesce(x.pph_terutang, 0) AS pph_terutang,
         coalesce(f.dpp, 0) AS dpp_faktur, coalesce(f.selisih, 0) AS selisih_dpp, coalesce(s.setor, 0) AS total_setoran,
         make_date(t.tahun, 12, 31) AS akhir_tahun
  FROM wajib_pajak w JOIN kpp p USING (kd_kpp) JOIN klu k USING (kd_klu) CROSS JOIN generate_series(2022, 2025) t(tahun)
  LEFT JOIN spt_tahunan x ON x.id_wp = w.id_wp AND x.tahun_pajak = t.tahun
  LEFT JOIN s ON s.id_wp = w.id_wp AND s.tahun = t.tahun
  LEFT JOIN f ON f.id_wp = w.id_wp AND f.tahun = t.tahun
  WHERE w.status = 'Aktif' AND extract(year FROM w.tgl_daftar) <= t.tahun;
"""),
    ("kunci & indeks", """
ALTER TABLE kpp ADD PRIMARY KEY (kd_kpp);
ALTER TABLE klu ADD PRIMARY KEY (kd_klu);
ALTER TABLE jenis_pajak ADD PRIMARY KEY (kd_jenis);
ALTER TABLE wajib_pajak ADD PRIMARY KEY (id_wp), ADD UNIQUE (npwp),
  ADD FOREIGN KEY (kd_kpp) REFERENCES kpp, ADD FOREIGN KEY (kd_klu) REFERENCES klu;
ALTER TABLE faktur_pajak ADD PRIMARY KEY (id_faktur),
  ADD FOREIGN KEY (id_penjual) REFERENCES wajib_pajak, ADD FOREIGN KEY (id_pembeli) REFERENCES wajib_pajak;
ALTER TABLE spt_masa_ppn ADD PRIMARY KEY (id_spt_masa), ADD FOREIGN KEY (id_wp) REFERENCES wajib_pajak;
ALTER TABLE spt_tahunan ADD PRIMARY KEY (id_spt), ADD FOREIGN KEY (id_wp) REFERENCES wajib_pajak;
ALTER TABLE setoran ADD PRIMARY KEY (id_setoran), ADD FOREIGN KEY (id_wp) REFERENCES wajib_pajak,
  ADD FOREIGN KEY (kd_jenis) REFERENCES jenis_pajak;
ALTER TABLE sp2dk ADD PRIMARY KEY (id_sp2dk), ADD FOREIGN KEY (id_wp) REFERENCES wajib_pajak;
ALTER TABLE pemeriksaan ADD PRIMARY KEY (id_pemeriksaan), ADD FOREIGN KEY (id_wp) REFERENCES wajib_pajak;
ALTER TABLE ketetapan ADD PRIMARY KEY (id_ketetapan), ADD FOREIGN KEY (id_wp) REFERENCES wajib_pajak;
ALTER TABLE rekon_ppn ADD PRIMARY KEY (id_wp, masa), ADD FOREIGN KEY (id_wp) REFERENCES wajib_pajak;
ALTER TABLE kepatuhan_wp ADD PRIMARY KEY (id_wp, tahun), ADD FOREIGN KEY (id_wp) REFERENCES wajib_pajak;
CREATE INDEX ON faktur_pajak (id_penjual, tgl_faktur);
CREATE INDEX ON faktur_pajak (id_pembeli);
CREATE INDEX ON faktur_pajak (tgl_faktur);
CREATE INDEX ON setoran (id_wp, tgl_setor);
CREATE INDEX ON spt_masa_ppn (id_wp, masa);
CREATE INDEX ON spt_tahunan (id_wp, tahun_pajak);
ANALYZE;
"""),
]


def buat_database() -> tuple[dict, str]:
    """(Ulang) buat database pajak & akun hanya-baca. Kembalikan (alamat, sandi akun baca)."""
    m = LS._metadb()
    if m is None:
        raise RuntimeError("metadata bukan PostgreSQL bawaan")
    sandi = secrets.token_urlsafe(24)
    with LS._sambung(m, "postgres") as c, c.cursor() as k:
        k.execute("SELECT 1 FROM pg_database WHERE datname = %s", (NAMA_DB,))
        if not k.fetchone():
            k.execute(f"CREATE DATABASE {NAMA_DB}")
        k.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (AKUN_BACA,))
        perintah = "ALTER" if k.fetchone() else "CREATE"
        k.execute(f"{perintah} ROLE {AKUN_BACA} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD %s", (sandi,))
    with LS._sambung(m, NAMA_DB) as c, c.cursor() as k:
        k.execute(PEMBUKA)
        for nama, sql in LANGKAH:
            mulai = time.time()
            k.execute(sql)
            print(f"    {nama}: {time.time() - mulai:.0f} dtk", flush=True)
        k.execute(f"GRANT USAGE ON SCHEMA {SKEMA} TO {AKUN_BACA}; GRANT SELECT ON ALL TABLES IN SCHEMA {SKEMA} TO {AKUN_BACA};"
                  f"ALTER ROLE {AKUN_BACA} IN DATABASE {NAMA_DB} SET search_path = {SKEMA};")
    return m, sandi


def daftarkan_aldx(m: dict, sandi: str) -> None:
    """Koneksi Superset + dataset untuk setiap tabel."""
    from superset import db
    from superset.models.core import Database
    d = db.session.query(Database).filter_by(database_name=NAMA_KONEKSI).one_or_none()
    if d is None:
        d = Database(database_name=NAMA_KONEKSI, expose_in_sqllab=True, allow_dml=False)
        db.session.add(d)
    d.set_sqlalchemy_uri(f"postgresql+psycopg2://{AKUN_BACA}:{sandi}@{m['host']}:{m['port']}/{NAMA_DB}")
    db.session.commit()
    for tabel, keterangan in TABEL.items():
        t = LS._dataset(d, tabel, SKEMA, tabel)
        t.description = "DATA FIKTIF (contoh kasus perpajakan). " + keterangan
        for c in t.columns:
            if c.column_name.startswith("tgl_") or c.column_name in ("masa", "masa_pajak", "akhir_tahun"):
                c.is_dttm = True
        utama = next((c.column_name for c in t.columns if c.is_dttm and c.column_name != "tgl_jatuh_tempo"), None)
        t.main_dttm_col = utama
        db.session.commit()


def jumlah_baris(m: dict) -> list[str]:
    hasil = []
    with LS._sambung(m, NAMA_DB) as c, c.cursor() as k:
        total = 0
        for tabel in TABEL:
            k.execute(f"SELECT count(*) FROM {SKEMA}.{tabel}")
            n = k.fetchone()[0]
            total += n
            hasil.append(f"{tabel}: {n:,}".replace(",", "."))
        k.execute("SELECT pg_size_pretty(pg_database_size(current_database()))")
        hasil.append(f"total {total:,} baris".replace(",", ".") + f", ukuran {k.fetchone()[0]}")
    return hasil


def siapkan() -> list[str]:
    m, sandi = buat_database()
    daftarkan_aldx(m, sandi)
    return jumlah_baris(m) + [f"koneksi '{NAMA_KONEKSI}' (hanya-baca) & {len(TABEL)} dataset siap"]


if __name__ == "__main__":
    from superset.app import create_app
    with create_app().app_context():
        for h in siapkan():
            print("OK ", h)
