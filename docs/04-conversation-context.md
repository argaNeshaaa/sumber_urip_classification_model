# Tahap 04 — conversation context

- History maksimal 8 pesan diteruskan oleh API. Intent dan guardrails tetap memakai pesan terbaru.
- Tambah sinyal stoknya/diskonnya/potongannya/sisanya.
- Untuk follow-up tanpa entitas produk eksplisit dan dengan penanda referensi, telusuri history user dari terbaru. Ambiguitas atau pergantian topik menghentikan pencarian. Tidak memakai pesan assistant sebagai sumber fakta ataupun konfirmasi produk. Produk harus tetap terdaftar dalam snapshot aktif.
- Tidak mewariskan cabang, kategori pelanggan atau harga/stok/diskon dari history; scope terkini tetap berlaku. Confidence/routing gate lama tetap aktif; follow-up berconfidence rendah dapat meminta klarifikasi.
- Belum diuji runtime. Uji khusus contoh FS dan pertanyaan ambigu sebelum release.
