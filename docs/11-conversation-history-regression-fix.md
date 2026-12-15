# Tahap 11 — perbaikan regression conversation history

Hasil eksekusi pengguna pada commit a4c497c: 42/47 test lulus, 5 error. Seluruh error berada pada request dengan history dan diikuti log request_failed method=POST. Static review menemukan resolve_variant_followup memanggil resolver.normalize(message), padahal EntityResolver tidak memiliki method tersebut. ProductMatcher menyimpan fungsi normalisasi yang sama sebagai matcher.normalize. Exception terjadi sebelum routing dan ditangani middleware HTTP 500, sehingga test membaca field status yang tidak ada. Traceback exception asli belum tersedia dari VPS; diagnosis berdasarkan source.

Perubahan:
- Gunakan matcher.normalize(message) pada pemeriksaan FOLLOWUP, setelah guard matcher is None.
- BackendTests.call memeriksa HTTP 200 sebelum membaca JSON domain agar kegagalan HTTP terlihat jelas.
- Tidak mengubah assertion bisnis, jumlah test (47), model, provider, authorization, atau API schema.
- Jalankan ulang python -m unittest discover -s tests -v dari folder service. Target 47/47. Belum dikonfirmasi melalui full suite setelah patch.
- Main dan container live tidak diubah.
