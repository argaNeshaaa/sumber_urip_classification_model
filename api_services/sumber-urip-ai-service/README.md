# Sumber Urip AI Service — v0.7.0 Staging

Standalone FastAPI hasil ekspor Notebook 01–07 dan konsolidasi runtime dari feature/improved-product-resolution. Runtime lexical tidak memerlukan GPU, Colab, Google Drive atau FAISS. Gunakan artefak Joblib terpercaya. Mode default mock; bukan data operasional aktual.

## Quick start

Dari direktori service, gunakan Python 3.13 atau Docker Compose:

```bash
cp .env.example .env
chmod 600 .env
python3 -c 'import secrets; print(secrets.token_urlsafe(32))'
```

Isi AI_SERVICE_KEY minimal 32 karakter dengan key acak tersebut. Atur DATA_MODE=mock, AI_PORT sesuai port yang tersedia, dan ENABLE_DOCS=true hanya untuk pengujian lokal. GEMINI_API_KEY opsional; tanpa key, jawaban deterministik. Jangan commit .env atau membagikan key.

```bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
curl --fail http://127.0.0.1:8000/health
```

Contoh memakai port default 8000. Compose bind loopback saja. Gunakan reverse proxy HTTPS/publish port yang disetujui untuk akses FS. Jangan membuka Uvicorn langsung ke internet atau menimpa service yang sudah berjalan.

### Tanpa Docker

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Set environment variable secara privat (Uvicorn tidak otomatis membaca .env). Jalankan:

```bash
DATA_MODE=mock GEMINI_API_KEY='' python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Pastikan AI_SERVICE_KEY tersedia di shell dan port belum dipakai. Untuk instance demo terpisah, gunakan port kosong dan key demo terpisah.

## API dan pengujian

Endpoint: GET /health; POST /chat, /predict-intent, /extract-entities, /retrieve. Seluruh POST memerlukan X-API-Key. Swagger /docs dan /openapi.json tersedia jika ENABLE_DOCS=true. /health bukan probe backend FS atau Gemini.

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H "X-API-Key: $AI_SERVICE_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"message":"stok OLI-0001 di paye","allowed_branch_ids":["BR03"]}'
```

Gunakan key dari shell terpercaya; Docker env_file tidak mengisi shell. Periksa status, facts, candidates, data_mode dan answer, bukan hanya HTTP 200.

```bash
python -m compileall -q app runtime tests experiments verify_fs.py
python -m unittest discover -s tests -v
```

Test suite berisi 64 test methods pada tests/test_api.py setelah penambahan regresi guardrails, menggunakan mock dan backend simulasi tanpa key Gemini. Runner evaluation/run_guardrails.py mencatat hasil aktual 22 kasus OOS dan satu kasus security pada instance staging. Pada 16 Desember 2026, tim melaporkan 64/64 test methods lulus dalam 1,104 detik pada VPS (mock dan backend simulasi, bukan FS live). Evaluasi staging mock menghasilkan 22/22 OOS dan 1/1 security terpilih; bukti [CSV aktual](evaluation/guardrails_oos_results.csv). Angka 29/29 adalah hasil historis Notebook 07. Jangan redeploy sebelum regresi lulus.

## Product resolution dan konteks

Mock dan backend mendukung exact alias/ID, partial token, urutan token berbeda, normalisasi liter/ml dan fuzzy suggestions. Produk ambigu memerlukan pilihan eksplisit. Kirim ulang pesan asli dengan confirmed_product_id yang dipilih, atau gunakan history untuk jawaban volume seperti "yang 1 liter". History maksimal 8 pesan; FastAPI stateless. Produk mock dan FS memiliki ID berbeda; jangan mencampurkannya. Lihat [docs/07–11](../../docs/).

## Mode backend dan discount rules

Set DATA_MODE=backend, FS_API_BASE_URL=https://HOST/api/v1/internal/ai/ dan FS_API_KEY terpisah dari AI_SERVICE_KEY. Katalog aktif diambil saat startup dan refresh lazy (CATALOG_REFRESH_INTERVAL_SECONDS default 300). Tidak ada fallback CSV jika FS gagal.

- /price, /stock, /discount: fakta produk spesifik.
- /discount-rules: aturan umum tipe pelanggan dan batas kategori tanpa product ID.
- /catalog: sinkronisasi katalog.

Otorisasi cabang dan pelanggan berasal dari Express server, bukan browser. customer_type adalah konteks default; allowed_customer_types opsional menentukan scope tambahan yang telah diotorisasi. Tanpa field tersebut, scope diskon pelanggan mengikuti kategori aktif. Pertanyaan kebijakan dirender deterministik; diskon efektif produk dari FS. Semantik persentase of_limit perlu dikonfirmasi bersama FS. Lihat [API contract](API_CONTRACT.md).

## Telegram dan eksperimen

[Telegram adapter](experiments/README.md#telegram-adapter) berjalan terpisah melalui long polling dan memanggil /chat. Default mock; backend membutuhkan persetujuan eksplisit dan scope admin yang sah. Pilihan kandidat bernomor dan history per pengguna tersedia. Dense RAG dan Ollama adalah eksperimen opsional, bukan runtime utama.

## Deployment dan acceptance

Lihat [DEPLOY_VPS.md](DEPLOY_VPS.md) untuk staging dan [FS_ACCEPTANCE.md](FS_ACCEPTANCE.md) untuk prosedur verifikasi live. Deployment VPS, respons diskon website, dan Telegram mock dasar telah dilaporkan/didemonstrasikan pada versi sebelumnya; hasil acceptance runtime konsolidasi belum dicatat. Jalankan verify_fs.py dengan kredensial staging yang disetujui, uji melalui website, dan catat hasil redacted serta sign-off.

Guardrails bukan audit keamanan lengkap. Terapkan rate limiting pada proxy/Express; jangan membuka API diagnostik kepada publik. Tidak ada transaksi write, klaim SLA, atau klaim release production. Rangkuman evaluasi dan reviewer quest terdapat pada [README utama](../../README.md).


### Dense engine — audit subfase 3.2

Lexical remains the default. The optional `runtime/retriever/dense_retriever.py` provides a CPU MiniLM encoder (2 threads, batch 16) and normalized FAISS IndexFlatIP snapshot, with duplicate ID, shape, finite values, norms and result mapping validation. `Retriever(..., dense_encoder=encoder)` accepts the same encoder for mock and backend catalog snapshots; `search(query, method="dense")` explicitly requests dense ranking. No hybrid fusion, API configuration, automatic refresh integration or production activation in this subphase. Errors propagate to callers; lexical fallback and health metadata will be addressed in subsequent integration. Dense scores are suggestions, not authorization to fetch facts.

Install optional dependencies in a staging virtual environment only:

```bash
python -m pip install --no-cache-dir torch==2.15.0+cpu --index-url https://download.pytorch.org/whl/cpu
python -m pip install --no-cache-dir -r requirements-dense.txt
python -m pip check
python -m unittest discover -s tests -v
GEMINI_API_KEY='' python experiments/dense_rag.py "harga Federal Oil Matic 1 liter"
```

The standalone demo now uses the reusable engine without monkey patching. Its dense candidate list is independent of the lexical chatbot response; this is not yet end-to-end hybrid RAG. New tests exercise real FAISS with fake deterministic embeddings and skip when FAISS is absent. Actual MiniLM inference is checked separately through the demo. Existing 64 regression tests passed on staging after dependency installation (1.448 s, team-reported); the expanded suite passed 72/72 in 1.124 s on staging (team-reported terminal output; dense subset 8/8 in 0.540 s, no skips).

Subfase 3.1 staging smoke test (team-reported, 16 December 2026): Python 3.13.5, torch 2.15.0+cpu, sentence-transformers 5.7.0, FAISS 1.16.1, 446 x 384 embeddings; model load 4.944 s, catalog encoding 8.396 s, single query encode/search 0.012 s. The correct SKU OLI-0006 ranked second behind OLI-0008 on "Federal Oil Matic 1 liter". This supports conservative candidate validation, not dense-only automatic selection. Peak memory and API latency have not been benchmarked.


Subfase 3.2 acceptance (team-reported VPS terminal output at source commit `72aa1f2`): pip check and compileall completed successfully; real MiniLM/FAISS standalone demo returned OLI-0008 (0.6669369), OLI-0005 (0.5747036), OLI-0006 (0.5715439), LNY-0002 (0.4983501), and OLI-0009 (0.4943398) for "harga Federal Oil Matic 1 liter". Target OLI-0006 ranked third. Independent lexical chatbot correctly resolved OLI-0006, mock selling price IDR 52500, deterministic generation. The timed repeat completed in 14.16 s wall time, 158% CPU, peak RSS 1032008 KiB (about 0.984 GiB), exit 0. These are standalone process measurements including model load/index build, not per-request API latency or concurrent container memory tests. Subfase 3.2 verified; hybrid fusion and API/catalog lifecycle integration remain pending.
