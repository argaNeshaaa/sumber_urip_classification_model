# API contract v0.7 — FS integration candidate

Basis: ENDPOINT_INTERNAL_AI_UNTUK_AE.md dari tim FS. Respons diskon website pada runtime sebelumnya telah didemonstrasikan oleh tim; acceptance live untuk versi konsolidasi belum dicatat.

## FS → AE
POST /chat dengan X-API-Key (AI_SERVICE_KEY di AE = AI_SERVICE_API_KEY di FS).
```json
{"message":"Kalau di cabang BR02 stoknya berapa?","branch_id":"BR01","allowed_branch_ids":["BR01","BR02"],"customer_type":"umum","history":[{"role":"user","content":"Berapa harga Federal Oil Matic 1 L?"}]}
```
History opsional maksimal 8 pesan kronologis (role user/assistant; batas defensif 8000 karakter per content). Message 1–500 karakter. confirmed_product_id opsional maksimal 10 karakter dan harus divalidasi FS terhadap pilihan pengguna. Branch aktif dan eksplisit harus berada dalam allowed_branch_ids dari sesi server, bukan body browser. customer_type server adalah konteks transaksi default. Field opsional allowed_customer_types (array maksimal 4 kategori kanonik) harus dibentuk oleh FS dari hak akses admin, bukan browser. Tanpa field ini, scope hanya customer_type aktif. Kategori eksplisit dalam message dapat digunakan untuk query read-only jika termasuk scope; jika tidak, customer_scope_conflict. Tidak mengubah kategori transaksi.
POST /retrieve memakai schema yang sama plus intent; tanpa Gemini. /predict-intent dan /extract-entities tetap diagnostik. /health publik hanya kesiapan lokal. Semua POST membutuhkan key.
Response /chat: answer non-kosong, intent, success, status, data_mode, generation, needs_clarification, facts, candidates, sources, reason, routing, confidence, model_intent. FS memetakan tanya_harga→harga, cek_stok→stok, tanya_diskon→diskon, lainnya→out_konten. intent dapat null pada penolakan awal; FS harus menangani. HTTP 200 bukan jaminan ready.

## AE → FS
FS_API_BASE_URL=https://HOST/api/v1/internal/ai/; FS_API_KEY di AE = FS_INTERNAL_API_KEY di FS. Semua GET read-only dengan X-API-Key. Key pasangan ini berbeda dari key FS→AE.
- price: product_id; response product_id, product_name, category_name, selling_price, currency IDR, is_active.
- stock: product_id, branch_id; wajib X-Allowed-Branches (scope sesi, dipisah koma); response product_id, product_name, branch_id, branch_name, is_service, stock_qty, minimum_stock, as_of_date. Jasa memiliki kedua stok null.
- discount: product_id, customer_type; response product_id, product_name, customer_type, mode, default_discount_pct, maximum_discount_pct, selling_price, estimated_price_after_default_discount, estimated_price_after_max_discount, currency.
- catalog: full snapshot products, total, last_updated. Setiap produk: product_id, product_name, category_name, subcategory, brand, size_spec, is_active. Refresh lazy default 300 detik. /products tidak diperlukan.
JSON langsung, tanpa envelope. HTTP errors, schema invalid, ID mismatch dan katalog expired gagal refresh tidak boleh fallback ke mock. Alias cabang DS perlu verifikasi. Jangan kirim key ke frontend. /health bukan probe FS atau Gemini.

### Discount rules (read-only)

FS menyediakan `GET /api/v1/internal/ai/discount-rules` tanpa query parameter, dengan X-API-Key FS. Respons berisi `by_customer_type` (customer_type, mode, default_pct_of_limit, max_pct_of_limit, note, rule_status) dan `limit_by_category` (category, batas_standar_min_pct, batas_standar_maks_pct, sumber_aturan). AE memvalidasi range dan duplikasi serta tidak meneruskan note bebas. Persentase of_limit disampaikan sebagai bagian dari batas, bukan potongan langsung harga jual; diskon efektif produk tetap dari /discount.

Contoh request /chat dari server FS untuk admin yang berwenang melihat semua kategori:

```json
{"message":"Apa perbedaan diskon keluarga dan pemerintah?","branch_id":"BR03","allowed_branch_ids":["BR03"],"customer_type":"pemerintah","allowed_customer_types":["umum","rekanan","keluarga","pemerintah"]}
```

Pertanyaan kebijakan menghasilkan facts.query_type=discount_rules, facts.by_customer_type dan facts.limit_by_category (difilter sesuai pertanyaan dan scope), tanpa product_id. Jawaban kebijakan dirender deterministik. Pertanyaan kategori produk harus menyebut kategori/batas/aturan secara eksplisit; produk tidak dikenal tetap meminta klarifikasi. Tanpa allowed_customer_types, pertanyaan aturan pelanggan hanya dapat melihat customer_type aktif; batas kategori dapat ditanyakan tanpa tipe pelanggan. Backend error menghasilkan unavailable tanpa fallback CSV. Mode mock tetap simulasi. FS tidak boleh mengambil allowed_customer_types dari input browser; perubahan ini tidak memberi otorisasi diskon transaksi.

Product matching mendukung normalisasi volume, partial/reordered tokens, dan fuzzy suggestions yang memerlukan konfirmasi. Untuk varian ambigu, kirim pesan asli + confirmed_product_id tervalidasi, atau follow-up volume eksplisit dengan pertanyaan pengguna sebelumnya dalam history. Scope cabang dan pelanggan saat ini diterapkan kembali ketika pertanyaan sebelumnya diproses. Katalog mock dan backend berbeda; jangan mengasumsikan ID identik. Semantik field of_limit perlu dikonfirmasi bersama FS; diskon efektif produk tetap berasal dari /discount.


### Optional hybrid retrieval (audit subfase 3.4)
AE environment RETRIEVAL_MODE accepts lexical (default) or hybrid (optional CPU dependencies). No FS endpoint/request changes. GET /health adds retrieval_mode, effective_retrieval_mode, dense_available, retrieval_degraded, catalog_refresh_failed. Local liveness only; a failed catalog refresh is not a live probe. POST /chat and /retrieve may include retrieval_trace (null/absent when candidate fusion is not invoked), with strategy, lexical_count, dense_added, dense_available and dense_search_failed. These are diagnostic counts, not confidence or authority. FS clients should ignore unknown response fields. Existing branch/customer authorization and current-catalog confirmation remain required. Dense failures may degrade retrieval to lexical with hybrid validation; backend facts never fall back to mock. Changes to catalog metadata trigger index rebuilding; unchanged snapshots are reused. No API keys or catalog contents in public health.
