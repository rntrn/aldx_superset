// Contoh alur siap jalan untuk kanvas ML. Tanpa `data`: memakai dataset yang sedang dipilih di kanvas.
// jenis: "tebak" (model + evaluasi + prediksi), "klaster", "anomali".
(function () {
  "use strict";
  const POKOK = ["linear", "pohon", "hutan", "boosting"];
  const PENJUALAN = ["bulan", "unit", "transaksi", "pengunjung", "promo"];
  const WP = ["jenis_wp", "skala", "pkp", "kanwil", "sektor", "peredaran_usaha"];
  const REKON = ["jumlah_faktur", "dpp_faktur", "dpp_spt", "selisih_dpp"];
  const UANG = ["peredaran_usaha", "pph_terutang", "selisih_dpp", "total_setoran"];
  const tebak = (grup, nama, model, lain) => ({grup, nama, jenis: "tebak", model, ...lain});
  const klaster = (grup, nama, cara, lain) => ({grup, nama, jenis: "klaster", cara, ...lain});
  const anomali = (grup, nama, cara, lain) => ({grup, nama, jenis: "anomali", cara, ...lain});
  const jelajah = (grup, nama, cara, lain) => ({grup, nama, jenis: "jelajah", cara, ...lain});

  const A = "Menebak (dataset pilihan Anda)", B = "Mengelompokkan (dataset pilihan Anda)",
        C = "Mencari yang tidak lazim (dataset pilihan Anda)", F = "Menjelajahi data (dataset pilihan Anda)", D = "Data latihan pajak (fiktif)", E = "Data latihan penjualan";

  window.ML_CONTOH = [
    tebak(A, "Bandingkan 4 model utama", POKOK),
    tebak(A, "Bandingkan semua model kategori", ["linear", "pohon", "hutan", "ekstra", "boosting", "adaboost", "knn", "bayes", "lda", "sgd", "saraf", "svm"], {tugas: "klasifikasi"}),
    tebak(A, "Bandingkan semua model angka", ["linear", "lasso", "elastis", "huber", "pohon", "hutan", "ekstra", "boosting", "adaboost", "knn", "sgd", "saraf", "svm"], {tugas: "regresi"}),
    tebak(A, "Cepat: satu random forest", ["hutan"]),
    tebak(A, "Setel otomatis: pohon dan tetangga terdekat", ["pohon", "knn"], {atur: {setel: true}}),
    jelajah(F, "Proyeksi PCA: lihat bentuk data", "pca"),
    jelajah(F, "Peta t-SNE: kelompok tersembunyi", "tsne"),
    jelajah(F, "Peta MDS: jarak antar baris", "mds"),
    jelajah(F, "Matriks korelasi antar kolom angka", "korelasi"),
    jelajah(F, "Distribusi tiap kolom (histogram)", "distribusi"),
    jelajah(F, "Topik dari kolom teks (uraian)", "topik"),
    jelajah(F, "Violin: bentuk sebaran tiap kolom", "violin"),
    jelajah(F, "Mosaik: kaitan dua kolom kategori", "mosaik"),
    jelajah(F, "Dendrogram: pohon kemiripan baris", "dendrogram"),
    jelajah(F, "Sentimen dari kolom teks", "sentimen"),
    jelajah(F, "Ramalan deret waktu ARIMA", "deret"),
    tebak(A, "Teliti penuh: bagi acak 10x dan leave-one-out", ["pohon", "hutan"], {lipat: 3, ulang: 10, loo: true}),
    tebak(A, "Mudah dijelaskan: pohon pendek", ["pohon"], {atur: {kedalaman: 3}}),
    tebak(A, "Keluarga pohon", ["pohon", "hutan", "ekstra", "boosting", "adaboost"]),
    tebak(A, "Model linear", ["linear", "sgd"]),
    tebak(A, "Mirip-miripan: tetangga dan SVM", ["knn", "svm"]),
    tebak(A, "Jaringan saraf melawan boosting", ["saraf", "boosting"]),
    tebak(A, "Teliti: validasi silang 5 lipat", POKOK, {lipat: 5}),
    tebak(A, "Ujian berat: 40% data untuk uji", POKOK, {uji: 40}),
    tebak(A, "Data banyak kosong: isi rata-rata", POKOK, {isi: "mean"}),

    klaster(B, "k-means 3 kelompok", "kmeans", {k: 3}),
    klaster(B, "k-means 4 kelompok", "kmeans", {k: 4}),
    klaster(B, "k-means 6 kelompok", "kmeans", {k: 6}),
    klaster(B, "Campuran Gauss", "gmm", {k: 4}),
    klaster(B, "Hierarki bertingkat", "hirarki", {k: 4}),
    klaster(B, "BIRCH untuk data besar", "birch", {k: 4}),
    klaster(B, "DBSCAN: jumlah kelompok otomatis", "dbscan"),

    anomali(C, "Isolation Forest, 1% teraneh", "isolasi", {persen: 1}),
    anomali(C, "Isolation Forest, 5% teraneh", "isolasi", {persen: 5}),
    anomali(C, "Kepadatan lokal (LOF)", "lof", {persen: 2}),
    anomali(C, "SVM satu kelas", "svm", {persen: 2}),
    anomali(C, "Selubung elips", "elips", {persen: 2}),

    anomali(D, "Lapor PPN tidak wajar", "isolasi", {data: "rekon_ppn", fitur: REKON}),
    tebak(D, "Pelajaran: jawaban bocor", ["pohon", "hutan"], {data: "rekon_ppn", target: "hasil_rekon", fitur: REKON}),
    tebak(D, "Calon kurang lapor (tanpa bocoran)", POKOK, {data: "rekon_ppn", target: "hasil_rekon", fitur: ["jumlah_faktur", "dpp_faktur", "kd_kpp"]}),
    tebak(D, "Siapa yang tidak lapor SPT?", POKOK, {data: "kepatuhan_wp", target: "status_spt", fitur: WP}),
    tebak(D, "Tebak PPh terutang", ["linear", "huber", "hutan", "boosting"], {data: "kepatuhan_wp", target: "pph_terutang", tugas: "regresi", fitur: ["peredaran_usaha", "skala", "jenis_wp", "sektor"]}),
    klaster(D, "Profil wajib pajak", "kmeans", {data: "kepatuhan_wp", k: 4, fitur: UANG}),
    anomali(D, "Faktur pajak tidak lazim", "isolasi", {data: "faktur_pajak", fitur: ["tgl_faktur", "dpp", "ppn"]}),
    anomali(D, "Tunggakan tidak lazim", "lof", {data: "ketetapan", fitur: ["pokok", "sanksi", "sisa_tunggakan"]}),
    tebak(D, "Hasil pemeriksaan", POKOK, {data: "pemeriksaan", target: "hasil", fitur: ["jenis", "tahun_pajak", "nilai_ketetapan"]}),
    klaster(D, "Kelompok potensi SP2DK", "gmm", {data: "sp2dk", k: 3, fitur: ["tahun_pajak", "nilai_potensi", "dasar"]}),

    tebak(E, "Tebak penjualan", ["linear", "lasso", "hutan", "boosting"], {data: "latihan_penjualan_harian", target: "penjualan", tugas: "regresi", fitur: PENJUALAN}),
    jelajah(D, "Pengaruh fitur (nomogram): siapa yang tidak lapor SPT", "nomogram", {data: "kepatuhan_wp", target: "status_spt", tugas: "klasifikasi", fitur: WP}),
    jelajah(E, "Peringkat penentu penjualan", "peringkat", {data: "latihan_penjualan_harian", target: "penjualan", tugas: "regresi", fitur: PENJUALAN}),
    jelajah(D, "Aturan asosiasi: jenis, skala, sektor, status SPT", "asosiasi", {data: "kepatuhan_wp", fitur: ["jenis_wp", "skala", "sektor", "status_spt"]}),
    klaster(E, "Segmen penjualan", "kmeans", {data: "latihan_penjualan", k: 4, fitur: ["jumlah_transaksi", "total"]}),
    anomali(E, "Penjualan harian tidak lazim", "isolasi", {data: "latihan_penjualan_harian", fitur: ["unit", "transaksi", "penjualan"]}),
  ];
})();
