# Optional experiments (not production)

Run from AI service directory with its dependencies installed. For dense demo install sentence-transformers and faiss-cpu in a separate compatible Python environment; the encoder requires a model download or cached weights. Set GEMINI_API_KEY and GEMINI_MODEL to enable Gemini; otherwise responses are deterministic. Use synthetic data only.

    python experiments/dense_rag.py "harga oli matic"
    python experiments/dense_rag.py "harga oli matic" --confirm OLI-0001

The confirmation must come from the user's explicit choice. Dense ranking is used for unresolved product suggestions; exact alias resolution and existing guardrails still apply. This is an alternate demo, not a replacement for TF-IDF and not a new benchmark. Record actual run output before marking the dense end-to-end quest complete.
