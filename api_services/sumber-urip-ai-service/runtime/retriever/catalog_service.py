"""Full catalog snapshot cache; no static fallback in backend mode."""
import threading
import time
import hashlib
import json
from sklearn.feature_extraction.text import TfidfVectorizer

def build_documents(payload):
    docs=[]
    for p in payload['products']:
        if not p['is_active']:
            continue
        docs.append({'product_id':p['product_id'],'canonical_name':p['product_name'],
                     'category':p['category_name'],'brand':p['brand'] or '',
                     'subcategory':p['subcategory'] or '', 'size_spec':p['size_spec'] or ''})
    return sorted(docs,key=lambda d:d['product_id'])

def build_lexical(docs, normalize):
    vectorizer=TfidfVectorizer(analyzer='char_wb',ngram_range=(2,5))
    texts=[normalize(' '.join(str(d[k]) for k in ('product_id','canonical_name','category','brand','subcategory','size_spec'))) for d in docs]
    matrix=vectorizer.fit_transform(texts or ['empty catalog'])
    return vectorizer,matrix

class CatalogCache:
    """Refresh on demand; serialize rebuilds and never serve expired snapshots on failure."""
    def __init__(self,provider,factory,interval=300):
        if interval<=0:
            raise ValueError('catalog refresh interval must be positive')
        self.provider=provider
        self.factory=factory
        self.interval=interval
        self.lock=threading.Lock()
        self.snapshot=None
        self.expires=0
        self.fingerprint=None
        self.refresh_failed=False
    def get(self):
        with self.lock:
            if self.snapshot is None or time.monotonic()>=self.expires:
                try:
                    docs=build_documents(self.provider.catalog())
                    if len({d['product_id'] for d in docs}) != len(docs):
                        raise ValueError('Duplicate catalog product IDs')
                    fingerprint=hashlib.sha256(json.dumps(docs,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
                    # Retry degraded dense snapshots on the next successful refresh.
                    if self.snapshot is None or fingerprint!=self.fingerprint or getattr(self.snapshot,'dense_degraded',False):
                        snapshot=self.factory(docs)
                        self.snapshot=snapshot
                        self.fingerprint=fingerprint
                    self.expires=time.monotonic()+self.interval
                    self.refresh_failed=False
                except Exception:
                    self.refresh_failed=True
                    raise
            return self.snapshot
