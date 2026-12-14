# Tahap 03 — katalog aktual FS

- Backend startup mengambil full /catalog; produk nonaktif dikeluarkan. Tidak ada fallback katalog DS pada backend mode.
- Snapshot baru berisi dokumen, resolver dan TF-IDF char n-gram yang dibangun bersama, dipublikasikan di bawah lock. Refresh lazy saat request setelah TTL (default 300 detik), bukan background worker. Jika refresh gagal, request gagal tertutup; startup gagal jika katalog tidak tersedia.
- Alias backend hanya ID dan nama resmi; alias DS tidak dibawa otomatis karena konflik identitas. Alias cabang/pelanggan masih lokal dan perlu verifikasi FS.
- Nama dari endpoint fakta harus cocok dengan snapshot; bila berubah, data ditolak sampai refresh.
- Full refresh dipilih karena semantics penghapusan incremental belum ditentukan. Model klasifikasi tidak dilatih ulang. Index retrieval backend dibuat ulang.
- Belum diuji runtime; verifikasi live diperlukan.
