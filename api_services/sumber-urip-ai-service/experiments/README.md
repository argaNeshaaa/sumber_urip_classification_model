# Optional experiments (not production)

Run from AI service directory with its dependencies installed. For dense demo install sentence-transformers and faiss-cpu in a separate compatible Python environment; the encoder requires a model download or cached weights. Set GEMINI_API_KEY and GEMINI_MODEL to enable Gemini; otherwise responses are deterministic. Use synthetic data only.

    python experiments/dense_rag.py "harga oli matic"
    python experiments/dense_rag.py "harga oli matic" --confirm OLI-0001

The confirmation must come from the user's explicit choice. Dense ranking is used for unresolved product suggestions; exact alias resolution and existing guardrails still apply. This is an alternate demo, not a replacement for TF-IDF and not a new benchmark. Record actual run output before marking the dense end-to-end quest complete.

## Telegram mock demo

Create a bot using BotFather and configure TELEGRAM_BOT_TOKEN, TELEGRAM_ALLOWED_USER_IDS (comma-separated numeric IDs), TELEGRAM_BRANCH_ID, AI_BASE_URL and AI_SERVICE_KEY privately. Start a mock-mode AI service and run python experiments/telegram_demo.py. Only allowlisted private users are accepted; never use production credentials. Test /start, price, stock, discount and invalid input. No live Telegram run has been verified.

## Sentiment model

**Status: trained and evaluated — offline baseline v1.** The committed [feedback.csv](../feedback.csv) contains 2,000 synthetic Indonesian customer-service reviews (975 positive, 1,025 negative; 245 group IDs). These are not actual customer reviews. Word TF-IDF (unigrams and bigrams) and Logistic Regression with balanced class weighting were trained using a stratified random 75:25 split (seed 42). 

| Metric | Test result |
|---|---:|
| Accuracy | 81.80% |
| Macro precision | 81.81% |
| Macro recall | 81.82% |
| Macro F1 | 81.80% |

The test set comprises 500 reviews; 409 were classified correctly. See [metrics.json](../sentiment_artifacts/metrics.json) for the classification report and confusion matrix, and [sentiment.joblib](../sentiment_artifacts/sentiment.joblib) for the exported model.

From the AI service directory, with runtime requirements installed, reproduce training without overwriting the committed baseline:

```bash
python experiments/train_sentiment.py feedback.csv --output sentiment_reproduction
```

The script normalizes text, checks conflicting labels, deduplicates and saves model and metrics. Group IDs are not yet used for splitting, and independent label validation and semantic leakage checks remain pending. Results are synthetic-data baseline measurements, not evidence of real customer performance. FastAPI serving and FS dashboard integration are not implemented. For additional training and inference instructions see [main README](../../../README.md). Only load trusted Joblib artifacts; do not expose personal customer data.

## Local generation

Install Ollama separately and download a suitably licensed small instruction model (for example Qwen2.5 0.5B); set OLLAMA_MODEL to its installed tag. Run python experiments/local_llm.py with Ollama listening on loopback. The chatbot validates the answer against allowed_answers and falls back on failure. This is a local experiment, not an FS-accessible deployment. Benchmark actual latency and memory before integrating into FastAPI. Do not expose Ollama directly to the internet.
