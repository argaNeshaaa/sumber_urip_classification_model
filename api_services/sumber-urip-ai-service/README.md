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

[Telegram adapter](experiments/README.md#telegram-adapter) berjalan terpisah melalui long polling dan memanggil /chat. Default mock; backend membutuhkan persetujuan eksplisit dan scope admin yang sah. Pilihan kandidat bernomor dan history per pengguna tersedia. Mode mock menyediakan lima pesan trial persisten per non-allowlisted User ID, dengan cap global 100 per hari UTC; backend tetap allowlist-only. Demo reviewer: [@kiosSumberUrip_bot](https://t.me/kiosSumberUrip_bot). Operator mengonfirmasi bot berfungsi setelah update VPS 16 Desember 2026; hasil suite 70 tests dan detail acceptance kuota per kasus belum disampaikan. Dense RAG dan Ollama adalah eksperimen opsional, bukan runtime utama.

## Deployment dan acceptance

Lihat [DEPLOY_VPS.md](DEPLOY_VPS.md) untuk staging dan [FS_ACCEPTANCE.md](FS_ACCEPTANCE.md) untuk prosedur verifikasi live. Pada 16 Desember 2026 operator melaporkan Docker port 8001 berhasil direcreate, healthy, backend dengan Gemini aktif; bot mock terpisah port 8003 dilaporkan berfungsi. Regression Point 1–2 lulus 64/64 pada selective release. Hybrid RAG tetap pada branch eksperimen, tidak masuk main. Health tidak membuktikan full website acceptance atau formal FS sign-off. Jalankan verify_fs.py dengan kredensial staging yang disetujui, uji melalui website, dan catat hasil redacted serta sign-off.

Guardrails bukan audit keamanan lengkap. Terapkan rate limiting pada proxy/Express; jangan membuka API diagnostik kepada publik. Tidak ada transaksi write, klaim SLA, atau klaim release production. Rangkuman evaluasi dan reviewer quest terdapat pada [README utama](../../README.md).

Untuk Uvicorn native dengan `--env-file .env`, instal `python-dotenv` pada virtual environment (`python -m pip install python-dotenv`). Docker Compose memasok environment melalui env_file dan tidak memerlukan opsi Uvicorn tersebut.
