# Telegram adapter & optional experiments

Jalankan dari direktori AI service dengan dependencies runtime terinstal. Fitur di sini tidak menggantikan runtime utama dan belum dinyatakan siap production.

## Telegram adapter

**Demo reviewer:** [@kiosSumberUrip_bot](https://t.me/kiosSumberUrip_bot). Pada 16 Desember 2026 operator mengonfirmasi bot berfungsi setelah pembaruan VPS. Akun non-allowlist mendapat lima pesan valid total pada mode mock; data bukan fakta bisnis aktual. Hasil suite lengkap 70 tests dan detail acceptance per kasus belum disampaikan.

1. Buat bot melalui [BotFather](https://t.me/BotFather) dengan /newbot. Simpan token secara privat.
2. Identifikasi User ID numerik dari update Telegram setelah pengguna mengirim /start (gunakan getUpdates sebelum polling adapter dimulai; jangan tampilkan token).
3. Jalankan AI service mock terpisah bila website menggunakan backend. Pastikan /health menunjukkan data_mode yang diinginkan.
4. Konfigurasikan environment variable pada shell terpercaya:

```bash
read -rsp "Telegram Bot Token: " TELEGRAM_BOT_TOKEN; echo
export TELEGRAM_BOT_TOKEN
read -rsp "AI Service Key: " AI_SERVICE_KEY; echo
export AI_SERVICE_KEY
export TELEGRAM_ALLOWED_USER_IDS="123456789"
export TELEGRAM_BRANCH_ID="BR03"
export AI_BASE_URL="http://127.0.0.1:8003"
export TELEGRAM_DATA_MODE="mock"
python -u experiments/telegram_demo.py
```

Ganti ID dengan akun yang diizinkan dan port dengan instance mock yang benar. Key harus sama dengan instance tersebut. Jangan commit credential, membuka secret di browser, atau menggunakan token yang sama pada beberapa polling process. Long polling tidak memerlukan webhook; hentikan webhook lama jika ada dan memang tidak lagi digunakan.

Pesan grup diabaikan. Private chat di luar allowlist memperoleh lima pesan trial total hanya pada mode mock; mode backend tetap mengabaikan akun non-allowlist. Kuota persisten SQLite (`TELEGRAM_QUOTA_DB`, default `~/.local/state/sumber-urip/telegram-quota.sqlite3`); jangan hapus database atau commit file tersebut. Batas global 100 pesan trial per hari UTC. /start, /help, /reset, input invalid gratis; /reset tidak mengembalikan kuota. Pertanyaan valid (termasuk OOS dan konfirmasi kandidat) dihitung sebelum dispatch. Kegagalan health preflight tidak mengurangi kuota, kegagalan sesudah reservasi tetap dihitung. Untuk menambah pengguna, hentikan adapter, ubah daftar ID dipisah koma, lalu jalankan ulang. Tidak perlu restart AI service.

Kandidat maksimal 5 produk ditampilkan bernomor; balas nomor dalam 5 menit untuk mengonfirmasi pertanyaan asli. History terisolasi per User ID, maksimal 8 pesan, tersimpan di memori; /start, /reset dan restart menghapusnya. 

Untuk menjalankan Uvicorn native dengan `--env-file .env`, instal `python-dotenv` pada virtual environment (`python -m pip install python-dotenv`); Docker Compose menggunakan env_file tanpa opsi Uvicorn tersebut. Pada VPS, website port 8001 terpisah dari mock Telegram port 8003. Pertahankan satu polling process dan SQLite yang sama saat restart.

### Backend staging (opt-in)

Hanya setelah operator menyetujui semua akun, cabang dan kategori pelanggan:

- TELEGRAM_DATA_MODE=backend
- TELEGRAM_LIVE_APPROVED=true
- AI_BASE_URL mengarah ke AI service backend yang telah diverifikasi (misalnya loopback port 8001).
- TELEGRAM_BRANCH_ID menentukan cabang yang boleh diakses.
- TELEGRAM_ALLOWED_CUSTOMER_TYPES berisi kategori yang diizinkan, dipisah koma.
- TELEGRAM_CUSTOMER_TYPE menentukan konteks default (umum) dan harus termasuk scope.

Seluruh akun satu instance berbagi scope; belum ada RBAC individual. Gunakan instance/bot terpisah untuk scope berbeda atau implementasikan pemetaan identitas server. Adapter memeriksa mode health dan response; tidak fallback ke mock. Backend live belum diuji. Jangan buka bot publik dengan data operasional.

### Acceptance

Jalankan `python -m unittest discover -s tests -v`. Uji lima pesan dari akun baru di luar allowlist, pesan keenam ditolak, reset/restart tidak mengembalikan kuota, akun allowlisted tetap bisa mengirim lebih dari lima, dan non-allowlist tidak dapat mengakses backend. Jangan klaim live sebelum pengujian aktual. Username bot dan URL publik diverifikasi dengan getMe sebelum dipublikasikan.

Uji /start, harga produk, nama parsial, pilihan nomor, follow-up volume, stok, aturan diskon, diskon spesifik, input sensitif, akses cabang terlarang, akun tidak terdaftar dan /reset. Catat hasil serta screenshot tanpa secret/data sensitif. Jalankan secara persisten hanya setelah pengujian berhasil.

## Dense RAG (MiniLM + FAISS)

Install sentence-transformers dan faiss-cpu dalam environment terpisah yang kompatibel. Encoder membutuhkan model download atau cache. Gunakan data mock.

```bash
python experiments/dense_rag.py "harga oli matic"
python experiments/dense_rag.py "harga oli matic" --confirm OLI-0001
```

Konfirmasi harus berasal dari pilihan pengguna. Dense ranking hanya alternatif retrieval kandidat, bukan otomatis memilih produk atau benchmark baru. Hasil Recall@5 historis terdapat pada Notebook 04 dan README utama. Eksperimen hybrid runtime pada [branch audit](https://github.com/argaNeshaaa/sumber_urip_classification_model/tree/feature/audit-completion) lulus live API E2E 13/13 dalam isolated ASGI, tetapi tidak diadopsi ke main karena benchmark coverage dan resource. Lihat [final acceptance](https://github.com/argaNeshaaa/sumber_urip_classification_model/blob/feature/audit-completion/api_services/sumber-urip-ai-service/evaluation/FINAL_ACCEPTANCE.md).

## Local generation (Ollama)

Install Ollama terpisah dan unduh model instruksi kecil dengan lisensi yang sesuai (contoh Qwen2.5 0.5B). Set OLLAMA_MODEL ke tag yang terinstal. Jalankan:

```bash
python experiments/local_llm.py
```

Ollama harus listening pada loopback. Adapter memakai allowed_answers dan fallback jika respons tidak valid. Ini eksperimen lokal; bukan fallback otomatis Gemini atau model yang dilatih tim. Inference dan deployment belum diverifikasi. Ukur latency, kualitas jawaban dan resource sebelum integrasi runtime; jangan expose Ollama ke internet.
