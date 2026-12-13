# Tahap 05 — regression tests dan dokumentasi

- Update fixture MockTransport mengikuti FS, termasuk katalog startup, stok nullable, scope header, history dan customer conflict. Tambah test batas history.
- Update API_CONTRACT.md, README.md, smoke_test.py dan snapshot OpenAPI (edit schema secara manual; perlu regenerate dari runtime sebelum release). Version service 0.7.0.
- Smoke test backend membutuhkan OLI-0001 aktif dan membandingkan harga dengan FS secara manual.
- Status: test ditulis, belum dieksekusi. Jalankan dari service: python -m unittest discover -s tests -v. Lalu Docker build, staging mock dan staging backend aktual. Jangan merge sebelum hasil lulus.
- Batasan: tidak ada state server, alias DS produk tidak dipakai pada backend mode, alias cabang lokal belum diselaraskan, full catalog refresh lazy, kebijakan kategori pelanggan konservatif. Model artifact tidak berubah.
