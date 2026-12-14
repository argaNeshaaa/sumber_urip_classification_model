# Tahap 10 — regression dan release candidate

Tambahkan 12 test API dengan fixture beberapa varian Federal Oil, typo, satuan, token order, nama parsial unik, unknown, confirmed ID, dan follow-up varian termasuk cabang di luar scope. Baseline 35 test sebelumnya tetap tersedia; target total 47 test. Fixture ID OLI-0001 dipertahankan untuk kompatibilitas test lama, bukan klaim identitas live. Hasil runtime belum dijalankan; jangan merge/deploy sebelum test lulus.

Jalankan dari api_services/sumber-urip-ai-service: python -m unittest discover -s tests -v. Uji Postman staging dengan katalog nyata: Federal Oil Matic harus hanya menyarankan ukuran relevan, 1L / 1000ml harus mengarah pada 1 L, 800ml pada 0.8 L, typo tetap klarifikasi, pilihan varian harus mengambil fakta FS. Uji stok dan diskon serta scope cabang. Metrik precision/recall dan false resolution perlu dihitung pada challenge set kasir nyata; belum tersedia. Jangan menimpa container live sebelum verifikasi.
