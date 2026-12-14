# Tahap 06 — perbaikan resolusi kode cabang

Hasil regression test pengguna: 31/32 lulus; test_history gagal KeyError stock_qty. Static review menunjukkan branch_aliases.csv tidak memuat kode BR01/BR02/BR03 sebagai alias dan EntityResolver sebelumnya hanya mengindeks kolom alias. Pesan follow-up eksplisit BR03 tanpa branch_id aktif karenanya dapat berhenti dengan branch_required dan facts kosong. Response gagal aktual belum diperiksa, sehingga diagnosis belum dikonfirmasi lewat eksekusi.

Perbaikan: indeks juga branch_id, dengan normalisasi dan boundary regex yang sama. Tidak mengubah model ML, scope atau history guard. Kode eksplisit yang tidak diizinkan sekarang terdeteksi oleh check_branch (403), bukan diabaikan. Tambah assertion status pada test_history, test kode cabang, penolakan cabang tidak sah dan override cabang aktif yang sah. Jalankan ulang 35 tests. Hasil belum diverifikasi setelah patch.
