# API contract v0.6 — usulan AE → FS

Status: diuji dengan TestClient dan backend simulasi, belum disepakati FS. Semua endpoint POST membutuhkan header `X-API-Key` server-to-server. Jangan letakkan key di React. HTTPS wajib untuk koneksi eksternal. `/health` publik dan hanya menunjukkan kesiapan runtime lokal, bukan ketersediaan Gemini/FS. `/docs` dan `/openapi.json` tersedia jika ENABLE_DOCS=true; matikan pada deployment publik.

## Endpoint
- GET /health
- POST /predict-intent: {"message":"stok OLI-0001 di paye"}
- POST /extract-entities: schema sama (diagnostik, bukan otorisasi).
- POST /chat: endpoint utama.
- POST /retrieve: schema /chat + `intent`, tidak memakai LLM; guardrails dan branch scope tetap berlaku; intent mismatch pada ready menghasilkan 422.

## POST /chat
```json
{"message":"stok OLI-0001 di paye", "branch_id":"BR03", "customer_type":"umum", "allowed_branch_ids":["BR03"]}
```
`message` wajib (1–500 karakter). `allowed_branch_ids` wajib (1–3 cabang BR01/BR02/BR03), **harus dibentuk Express dari izin user terautentikasi, bukan dari body browser**. `branch_id` opsional: cabang aktif, harus termasuk scope. Cabang eksplisit di pesan juga dicek; bila tidak sah, 403. `customer_type` opsional: umum/rekanan/keluarga/pemerintah; FS harus memvalidasi jenis pelanggan dan kebijakan akses. `confirmed_product_id` opsional: pilihan kandidat yang secara eksplisit dikonfirmasi user; FS harus memvalidasi terhadap kandidat percakapan sebelumnya. Tidak ada state percakapan di server. Kirim ulang pesan asli bersama ID terkonfirmasi. Jangan gunakan ranking sebagai konfirmasi. Backend FS tetap bertanggung jawab atas hak akses produk, diskon dan data aktual; service key tidak membuktikan identitas kasir.

Contoh response (mock):
```json
{"success":true,"status":"ready","intent":"cek_stok","data_mode":"mock","generation":"deterministic","answer":"Stok Yamalube Matic 0.8 L di Paye: 24 unit (snapshot 2026-10-31). Data simulasi, bukan informasi aktual UMKM.","needs_clarification":false,"sources":["mock_inventory.csv"],"candidates":[],"facts":{"product_id":"OLI-0001","branch_id":"BR03","stock_qty":24,"as_of_date":"2026-10-31"}}
```
Response aktual dapat menambahkan confidence, model_intent, routing, reason dan fakta katalog. Status 200 tidak berarti semua permintaan berhasil: periksa `status`, `success`, `data_mode` dan `needs_clarification`. Status domain: ready, needs_clarification, rejected, unsupported, unavailable, not_applicable, rule_conflict. HTTP 401 key salah/hilang; 403 cabang tidak diizinkan; 422 schema invalid atau intent mismatch; 500 kegagalan internal. LLM failure menghasilkan generation=fallback tanpa mengganti sumber fakta. Frontend tampilkan pesan dan pilihan kandidat; jangan render jawaban sebagai HTML mentah.

## Kontrak usulan FS → AI (backend provider)
Atur FS_API_BASE_URL=https://host-fs/internal/ai/ dan FS_API_KEY terpisah. GET dengan header X-API-Key. Respons JSON langsung (bukan envelope). Identitas harus cocok dengan query. FS menghitung harga/diskon sesuai business logic dan otorisasi; jangan kirim harga modal atau data pribadi.

| Route relatif | Query | JSON response contoh |
|---|---|---|
| price | product_id | {"product_id":"OLI-0001","selling_price":46500,"currency":"IDR"} |
| stock | product_id, branch_id | {"product_id":"OLI-0001","branch_id":"BR03","stock_qty":0,"as_of_date":"2026-12-05"} |
| discount | product_id, customer_type | {"product_id":"OLI-0001","customer_type":"rekanan","default_discount_pct":5,"maximum_discount_pct":10} |

Harga integer nonnegatif dalam rupiah, stok integer nonnegatif, tanggal ISO YYYY-MM-DD, diskon angka 0–100 dengan default <= maksimum. Validasi aturan bisnis yang lebih ketat dilakukan FS. Jika gagal HTTP, data salah, timeout atau ID tidak cocok, hasil unavailable; tidak fallback ke mock. Endpoint di atas hanya usulan; perlu penyesuaian dengan FS. Backend tidak boleh mengirim harga/diskon yang belum sah. Katalog statis tetap berasal dari DS; sinkronisasi ID katalog FS harus diverifikasi. Untuk mode backend, scope user dipercaya dari Express; FS wajib menerapkan akses yang benar sebelum meneruskan request dan mengamankan internal provider.
