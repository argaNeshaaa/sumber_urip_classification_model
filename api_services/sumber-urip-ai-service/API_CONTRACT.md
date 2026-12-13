# API contract v0.7 — FS integration candidate

Basis: ENDPOINT_INTERNAL_AI_UNTUK_AE.md dari tim FS. Live integration belum diverifikasi.

## FS → AE
POST /chat dengan X-API-Key (AI_SERVICE_KEY di AE = AI_SERVICE_API_KEY di FS).
```json
{"message":"Kalau di cabang BR02 stoknya berapa?","branch_id":"BR01","allowed_branch_ids":["BR01","BR02"],"customer_type":"umum","history":[{"role":"user","content":"Berapa harga Federal Oil Matic 1 L?"}]}
```
History opsional maksimal 8 pesan kronologis (role user/assistant; batas defensif 8000 karakter per content). Message 1–500 karakter. confirmed_product_id opsional maksimal 10 karakter dan harus divalidasi FS terhadap pilihan pengguna. Branch aktif dan eksplisit harus berada dalam allowed_branch_ids dari sesi server, bukan body browser. customer_type server menjadi otoritatif untuk diskon; konflik teks meminta klarifikasi.
POST /retrieve memakai schema yang sama plus intent; tanpa Gemini. /predict-intent dan /extract-entities tetap diagnostik. /health publik hanya kesiapan lokal. Semua POST membutuhkan key.
Response /chat: answer non-kosong, intent, success, status, data_mode, generation, needs_clarification, facts, candidates, sources, reason, routing, confidence, model_intent. FS memetakan tanya_harga→harga, cek_stok→stok, tanya_diskon→diskon, lainnya→out_konten. intent dapat null pada penolakan awal; FS harus menangani. HTTP 200 bukan jaminan ready.

## AE → FS
FS_API_BASE_URL=https://HOST/api/v1/internal/ai/; FS_API_KEY di AE = FS_INTERNAL_API_KEY di FS. Semua GET read-only dengan X-API-Key. Key pasangan ini berbeda dari key FS→AE.
- price: product_id; response product_id, product_name, category_name, selling_price, currency IDR, is_active.
- stock: product_id, branch_id; wajib X-Allowed-Branches (scope sesi, dipisah koma); response product_id, product_name, branch_id, branch_name, is_service, stock_qty, minimum_stock, as_of_date. Jasa memiliki kedua stok null.
- discount: product_id, customer_type; response product_id, product_name, customer_type, mode, default_discount_pct, maximum_discount_pct, selling_price, estimated_price_after_default_discount, estimated_price_after_max_discount, currency.
- catalog: full snapshot products, total, last_updated. Setiap produk: product_id, product_name, category_name, subcategory, brand, size_spec, is_active. Refresh lazy default 300 detik. /products tidak diperlukan.
JSON langsung, tanpa envelope. HTTP errors, schema invalid, ID mismatch dan katalog expired gagal refresh tidak boleh fallback ke mock. Alias cabang DS perlu verifikasi. Jangan kirim key ke frontend. /health bukan probe FS atau Gemini.
