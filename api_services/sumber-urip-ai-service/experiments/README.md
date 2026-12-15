# Optional experiments (not production)

Run from AI service directory with its dependencies installed. For dense demo install sentence-transformers and faiss-cpu in a separate compatible Python environment; the encoder requires a model download or cached weights. Set GEMINI_API_KEY and GEMINI_MODEL to enable Gemini; otherwise responses are deterministic. Use synthetic data only.

    python experiments/dense_rag.py "harga oli matic"
    python experiments/dense_rag.py "harga oli matic" --confirm OLI-0001

The confirmation must come from the user's explicit choice. Dense ranking is used for unresolved product suggestions; exact alias resolution and existing guardrails still apply. This is an alternate demo, not a replacement for TF-IDF and not a new benchmark. Record actual run output before marking the dense end-to-end quest complete.

## Telegram adapter (mock default; live opt-in)

Create a bot using BotFather and configure TELEGRAM_BOT_TOKEN, TELEGRAM_ALLOWED_USER_IDS (comma-separated numeric IDs), TELEGRAM_BRANCH_ID, AI_BASE_URL and AI_SERVICE_KEY privately. Start the intended AI service and run `python -u experiments/telegram_demo.py`. Default TELEGRAM_DATA_MODE=mock. Only allowlisted private users are accepted. Candidate lists show up to five products; reply with a number within five minutes to confirm the original query. History is isolated by user, bounded to eight messages, and cleared by /start or /reset or process restart.

For approved backend staging only, set TELEGRAM_DATA_MODE=backend, TELEGRAM_LIVE_APPROVED=true, AI_BASE_URL=http://127.0.0.1:8001 (verify actual port), TELEGRAM_BRANCH_ID to the approved branch and TELEGRAM_ALLOWED_CUSTOMER_TYPES to the approved comma-separated categories. TELEGRAM_CUSTOMER_TYPE defaults to umum and must be in that scope. Every allowlisted account must be authorized for the same configured branch and customer scope; use separate instances with different bots for different scopes or implement server-side identity mapping. Do not expose credentials or grant arbitrary users access. Adapter checks /health and response mode, no mock fallback. Test /start, prices, ambiguous variants, numeric selection, stock, discount rules, forbidden branches, unauthorized users and /reset. Live backend adapter has not been tested.

## Local generation

Install Ollama separately and download a suitably licensed small instruction model (for example Qwen2.5 0.5B); set OLLAMA_MODEL to its installed tag. Run python experiments/local_llm.py with Ollama listening on loopback. The chatbot validates the answer against allowed_answers and falls back on failure. This is a local experiment, not an FS-accessible deployment. Benchmark actual latency and memory before integrating into FastAPI. Do not expose Ollama directly to the internet.
