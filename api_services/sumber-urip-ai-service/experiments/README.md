# Telegram adapter & optional experiments

Jalankan dari direktori AI service dengan dependencies runtime terinstal. Fitur di sini tidak menggantikan runtime utama dan belum dinyatakan siap production.

## Telegram adapter

**Demo reviewer:** [@kiosSumberUrip_bot](https://t.me/kiosSumberUrip_bot). Dual mode deployed 17 December 2026 via PR #5. Public users get five valid trial messages total using synthetic mock data; explicitly approved live accounts use FS backend data. Do not add reviewers to live access without data-owner approval.

### Legacy mock startup

Create a bot via [BotFather](https://t.me/BotFather), keep the token private, and run a separate mock AI service. Configure from a trusted shell:

```bash
read -rsp "Telegram Bot Token: " TELEGRAM_BOT_TOKEN; echo
export TELEGRAM_BOT_TOKEN
read -rsp "Mock AI Service Key: " AI_SERVICE_KEY; echo
export AI_SERVICE_KEY
read -rp "General allowlisted numeric IDs (comma separated): " TELEGRAM_ALLOWED_USER_IDS
export TELEGRAM_ALLOWED_USER_IDS
export TELEGRAM_BRANCH_ID=BR03
export AI_BASE_URL=http://127.0.0.1:8003
export TELEGRAM_DATA_MODE=mock
python -u experiments/telegram_demo.py
```

Send /id to the running bot to see your own numeric ID and access mode; no trial message is charged. Use only one polling process per token. Stop the old adapter before starting another one. Preserve the existing SQLite quota file (default `~/.local/state/sumber-urip/telegram-quota.sqlite3`).

### Dual mode deployment (opt-in live)

Both services must be healthy with distinct keys and distinct IPv4 loopback ports. In the reported VPS setup, 8001 is backend/Gemini enabled and 8003 is mock/Gemini disabled. From the trusted adapter shell with token and general allowlist already configured, set:

```bash
export TELEGRAM_DATA_MODE=dual
export TELEGRAM_MOCK_AI_BASE_URL=http://127.0.0.1:8003
export TELEGRAM_LIVE_AI_BASE_URL=http://127.0.0.1:8001
read -rsp "Mock AI key: " TELEGRAM_MOCK_AI_SERVICE_KEY; echo
export TELEGRAM_MOCK_AI_SERVICE_KEY
read -rsp "Live AI key: " TELEGRAM_LIVE_AI_SERVICE_KEY; echo
export TELEGRAM_LIVE_AI_SERVICE_KEY
read -rp "Approved live numeric IDs (subset of general allowlist): " TELEGRAM_LIVE_ALLOWED_USER_IDS
export TELEGRAM_LIVE_ALLOWED_USER_IDS
# Only after explicit data-owner approval of these accounts and scope:
export TELEGRAM_LIVE_APPROVED=true
export TELEGRAM_BRANCH_ID=BR03
export TELEGRAM_ALLOWED_CUSTOMER_TYPES=umum
export TELEGRAM_CUSTOMER_TYPE=umum
export TELEGRAM_LIVE_BRANCH_ID=BR03
export TELEGRAM_LIVE_ALLOWED_CUSTOMER_TYPES=umum
export TELEGRAM_LIVE_CUSTOMER_TYPE=umum
export TELEGRAM_QUOTA_DB="$HOME/.local/state/sumber-urip/telegram-quota.sqlite3"
python -u experiments/telegram_demo.py
```

BR03/umum is the reported scope, not a universal authorization grant. Validate your actual approved scope and existing quota DB before starting. Startup rejects shared keys, invalid IDs, invalid scopes and missing approval. Users cannot change routing by message. General allowlisted users without live approval remain mock without trial cap. Non-allowlist remains mock with five-message total and 100-message global daily UTC cap. Legacy backend mode remains allowlist-only, requires explicit approval and uses AI_BASE_URL, AI_SERVICE_KEY and legacy scope variables. No backend-to-mock fallback.

### Context, quota and rollback

Private chats only. /id, /start, /help, /reset, empty/overlong input and unknown commands do not consume quota. Valid text, OOS and numeric confirmation attempts (including invalid or expired choices) consume trial quota after reservation. Pre-dispatch health failure does not charge; errors after reservation do. /reset never restores quota. Candidate choices are single-use and expire after 300 seconds; maximum five candidates and eight history messages. Context is volatile and isolated by ID, mode, branch and customer scope. Restart clears history, not quota. Changes to approval require adapter restart; live scope is shared, not per-user RBAC.

To roll back, stop adapter, set TELEGRAM_DATA_MODE=mock, AI_BASE_URL to mock port and AI_SERVICE_KEY to mock key; unset TELEGRAM_LIVE_APPROVED, TELEGRAM_LIVE_ALLOWED_USER_IDS and TELEGRAM_LIVE_AI_SERVICE_KEY. Restart the same script and retain quota DB. No Docker production rebuild required. Never commit tokens, keys, private IDs or quota DB. Do not expose either service directly to public networks. tmux startup does not guarantee auto-start after VPS reboot.

### Acceptance

Run `python -m unittest discover -s tests -v`. On 17 December 2026, post-merge regression 103/103 (39 Telegram including 12 security), cross-auth 4/4, direct FS parity 3/3 and direct API validated generation 3/3, Telegram live functional 3/3, context 5/5, final runtime 10/10 and health 2/2 passed. Public trial PASS reported by operator, no per-case transcript. Website smoke final and formal sign-off not reported/independently verified. Stock snapshot 2026-10-31; no real-time inventory claim. See [redacted acceptance evidence](../evaluation/TELEGRAM_ACCEPTANCE.md). For future deployments repeat actual price/stock/discount parity, product confirmation, follow-ups, /reset, five public messages and sixth denied, unauthorized routing and final runtime/website smoke. Keep private evidence redacted.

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
