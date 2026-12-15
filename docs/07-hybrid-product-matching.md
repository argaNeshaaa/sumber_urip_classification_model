# Tahap 07 — normalisasi dan hybrid product resolution

Baseline main: aee2b19. Backend catalog tetap satu-satunya sumber identitas. Tambahkan normalisasi liter/ml dengan Decimal, token matching tanpa urutan kata, partial matching, dan saran typo satu token. Kandidat fuzzy tidak otomatis dipilih. Nama parsial unik dapat resolved; varian ganda ambiguous. Exact ID tetap didukung. Mock mode mempertahankan alias DS dan perilaku lama. Tidak ada alias DS yang diimpor ke live catalog tanpa rekonsiliasi.

Batasan: matching token konservatif, belum mendukung semua satuan/typo atau sinonim; threshold fuzzy .80 hanya heuristic kandidat, bukan confidence terkalibrasi. Tahap berikutnya mengatur filtering dan klarifikasi. Belum dieksekusi.
