# Sumber Urip AI Service — Notebook 6

Standalone FastAPI, runtime lexical Notebook 5. Tidak perlu Colab, Google Drive, FAISS, atau GPU setelah ekspor. Hanya muat artefak joblib terpercaya dari tim. Mode default mock, bukan data operasional nyata.

## Local / VPS
1. `cp .env.example .env` lalu edit dengan key acak (minimal 32 karakter; `python3 -c 'import secrets; print(secrets.token_urlsafe(32))'`). Jangan commit .env; `chmod 600 .env`.
2. Isi GEMINI_API_KEY jika ingin LLM, gunakan ID yang sudah diuji di Notebook 5. Tanpa key jawaban deterministik.
3. `docker compose up -d --build` ; `docker compose ps` ; `docker compose logs -f`.
4. `curl http://127.0.0.1:8000/health`.
5. Uji chat menggunakan key dari environment shell, jangan tempel key di dokumentasi:
   `curl -X POST http://127.0.0.1:8000/chat -H "X-API-Key: $AI_SERVICE_KEY" -H 'Content-Type: application/json' -d '{"message":"stok OLI-0001 di paye","allowed_branch_ids":["BR03"]}'`
   Pastikan AI_SERVICE_KEY sudah tersedia di shell untuk curl; Docker env_file tidak mengisi shell.

Compose bind localhost saja. Gunakan reverse proxy HTTPS yang sesuai VPS sebelum FS dapat mengakses; jangan membuka port Uvicorn langsung ke publik. Port dapat diubah melalui AI_PORT. Jangan menimpa layanan yang sudah berjalan. Notebook 7 akan menangani domain, TLS, firewall, resource dan integration testing. Docker build belum diverifikasi di VPS.

## Tanpa Docker (Python 3.13)
Buat venv, install `pip install -r requirements.txt`, set environment variables pada shell, lalu `uvicorn app.main:app --host 127.0.0.1 --port 8000`. `.env` tidak otomatis dibaca jika menjalankan Uvicorn langsung tanpa konfigurasi env file. `python -m unittest discover -s tests -v` menjalankan integration tests (tanpa key Gemini, FS simulasi).

## Mode backend
Aktifkan hanya pada staging setelah konfigurasi dan validasi kontrak di API_CONTRACT.md. DATA_MODE=backend membutuhkan HTTPS FS_API_BASE_URL dan FS_API_KEY. Tidak ada fallback CSV bila backend gagal. Gunakan FS_API_BASE_URL=https://HOST/api/v1/internal/ai/. Katalog aktif diambil saat startup dan refresh lazy setelah CATALOG_REFRESH_INTERVAL_SECONDS (default 300); tidak ada fallback katalog lokal. Otorisasi user berasal dari Express yang dipercaya, bukan browser. Jangan membuka API diagnostik untuk pengguna umum. Tambahkan rate limiting di proxy/Express.

## Batasan
Klarifikasi stateless; kirim ulang pesan asli + confirmed_product_id yang divalidasi FS. History maksimal 8 pesan mendukung referensi produk konservatif. Regex guardrails dan hybrid routing masih baseline; evaluasi independen, load testing, live Gemini melalui API, Docker build dan deployment belum dilakukan di Notebook 6. `/health` bukan probe koneksi eksternal. Versi library model dipertahankan dari Notebook 5; uji install pada image Python 3.13 sebelum deployment. Tidak ada SLM lokal atau transaksi write.


## Notebook 7 release candidate
Live Gemini melalui TestClient berhasil pada Notebook 6 (satu skenario). Deployment VPS dan FS aktual belum diverifikasi. Lihat DEPLOY_VPS.md untuk staging.

## Product resolution — feature candidate
Mock and backend modes now support normalized volume (liter/ml), partial and reordered token matching, and conservative fuzzy suggestions. Multiple variants require confirmation; use original message + confirmed_product_id or an explicit volume-only reply with history. Product matching itself does not change the API schema or source of facts. See root docs/07–11. Mock preserves existing aliases and uses its own catalog IDs; IDs can differ from FS. Discount policy routing and optional server customer scope are retained. Run full regression suite before deployment.

Telegram adapter: see experiments/README.md for candidate confirmation, bounded history and explicitly approved backend mode. Run the full tests before deployment.
