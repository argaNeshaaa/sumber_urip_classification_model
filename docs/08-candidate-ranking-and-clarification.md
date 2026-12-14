# Tahap 08 — ranking kandidat dan klarifikasi

Prioritaskan himpunan kandidat partial/token sebelum TF-IDF. Fuzzy satu token tetap membutuhkan konfirmasi. Lexical fallback menggunakan token produk (bukan kata pertanyaan), minimum similarity .25 dan minimum 75% dari skor terbaik, maksimal 5. Threshold awal ini heuristik, belum dikalibrasi dengan data kasir. Semua kandidat partial dipertahankan agar varian tidak tersembunyi. Jawaban klarifikasi menyebut nama kandidat, tanpa harga sampai ID terkonfirmasi. Mock mode lama dipertahankan. Tidak mengubah schema response atau provider FS.

Belum diuji runtime.
