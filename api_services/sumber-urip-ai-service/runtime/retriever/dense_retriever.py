"""Optional CPU dense engine. Scores are suggestions, never product authorization."""
import threading
import numpy as np

FIELDS = ('product_id', 'canonical_name', 'category', 'brand', 'subcategory', 'size_spec')

class DenseEncoder:
    """Own one model; share this instance across catalog snapshots."""
    def __init__(self, model_name, threads=2, batch_size=16):
        if threads < 1 or batch_size < 1:
            raise ValueError('Invalid dense resource settings')
        import torch
        import faiss
        from sentence_transformers import SentenceTransformer
        torch.set_num_threads(threads)
        faiss.omp_set_num_threads(threads)
        self.model = SentenceTransformer(model_name, device='cpu', trust_remote_code=False)
        self.batch_size = batch_size
        self.threads = threads
        self.lock = threading.Lock()

    def encode(self, texts):
        with self.lock:
            return self.model.encode(texts, batch_size=self.batch_size,
                                     normalize_embeddings=True, show_progress_bar=False)

class DenseIndex:
    """Immutable document-order snapshot; never reuse an index across different IDs."""
    def __init__(self, docs, normalize, encoder):
        import faiss
        self.ids = tuple(d['product_id'] for d in docs)
        if len(set(self.ids)) != len(self.ids):
            raise ValueError('Duplicate product IDs')
        self.encoder = encoder
        self.normalize = normalize
        self.index = None
        if self.ids:
            texts = [normalize(d.get('text') or ' '.join(str(d.get(k) or '') for k in FIELDS)) for d in docs]
            vectors = self._vectors(texts)
            self.index = faiss.IndexFlatIP(vectors.shape[1])
            self.index.add(vectors)
            if self.index.ntotal != len(self.ids):
                raise RuntimeError('Dense index document mismatch')

    def _vectors(self, texts):
        v = np.ascontiguousarray(self.encoder.encode(texts), dtype=np.float32)
        if v.ndim != 2 or v.shape[0] != len(texts) or not v.shape[1] or not np.isfinite(v).all():
            raise ValueError('Invalid embedding matrix')
        norms = np.linalg.norm(v, axis=1)
        if not np.isfinite(norms).all() or np.any(norms <= 0):
            raise ValueError('Invalid embedding norms')
        return np.ascontiguousarray(v / norms[:, None], dtype=np.float32)

    def scores(self, queries):
        import faiss
        if not queries or not self.ids:
            return np.empty((len(queries), len(self.ids)), dtype=np.float32)
        vectors = self._vectors([self.normalize(q) for q in queries])
        if vectors.shape[1] != self.index.d:
            raise ValueError('Query embedding dimension mismatch')
        # OpenMP settings are thread-local; apply on the calling worker.
        faiss.omp_set_num_threads(getattr(self.encoder, 'threads', 2))
        scores, ids = self.index.search(vectors, len(self.ids))
        expected = np.arange(len(self.ids))
        if not np.all(np.sort(ids, axis=1) == expected) or not np.isfinite(scores).all():
            raise RuntimeError('Invalid FAISS result mapping')
        result = np.empty_like(scores)
        np.put_along_axis(result, ids, scores, axis=1)
        return result
