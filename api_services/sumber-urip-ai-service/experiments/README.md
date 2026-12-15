# Optional experiments (not production)

Run from AI service directory with its dependencies installed. For dense demo install sentence-transformers and faiss-cpu in a separate compatible Python environment; the encoder requires a model download or cached weights. Set GEMINI_API_KEY and GEMINI_MODEL to enable Gemini; otherwise responses are deterministic. Use synthetic data only.

    python experiments/dense_rag.py "harga oli matic"
    python experiments/dense_rag.py "harga oli matic" --confirm OLI-0001

The confirmation must come from the user's explicit choice. Dense ranking is used for unresolved product suggestions; exact alias resolution and existing guardrails still apply. This is an alternate demo, not a replacement for TF-IDF and not a new benchmark. Record actual run output before marking the dense end-to-end quest complete.

## Telegram mock demo

Create a bot using BotFather and configure TELEGRAM_BOT_TOKEN, TELEGRAM_ALLOWED_USER_IDS (comma-separated numeric IDs), TELEGRAM_BRANCH_ID, AI_BASE_URL and AI_SERVICE_KEY privately. Start a mock-mode AI service and run python experiments/telegram_demo.py. Only allowlisted private users are accepted; never use production credentials. Test /start, price, stock, discount and invalid input. No live Telegram run has been verified.

## Sentiment model

Prepare an approved anonymized CSV with text,label (positive or negative). Run python experiments/train_sentiment.py feedback.csv. The pipeline deduplicates, uses a stratified holdout, and saves model and metrics. Review template leakage separately; no real feedback dataset, trained model or measured scores are claimed. Do not expose untrusted Joblib files or customer text.

## Local generation

Install Ollama separately and download a suitably licensed small instruction model (for example Qwen2.5 0.5B); set OLLAMA_MODEL to its installed tag. Run python experiments/local_llm.py with Ollama listening on loopback. The chatbot validates the answer against allowed_answers and falls back on failure. This is a local experiment, not an FS-accessible deployment. Benchmark actual latency and memory before integrating into FastAPI. Do not expose Ollama directly to the internet.
