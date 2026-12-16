"""Baseline-preserving lexical-first fusion; suggestions never authorize facts."""
import logging
from product_matching import tokens, product_normalize, STOP, GENERIC
from candidate_validation import compatible_ids, TYPES, NOISE, normalized_tokens

LOG=logging.getLogger('uvicorn.error')
LEXICAL_POOL=20
DENSE_POOL=10
LEXICAL_MIN=.25
LEXICAL_RELATIVE=.75

def dense_product_query(query, normalize):
    """Preserve order and specifications; remove motor only without mobil."""
    words=[t for t in tokens(product_normalize(query,normalize)) if t not in STOP]
    if 'mobil' not in words:
        words=[t for t in words if t!='motor']
    return ' '.join(words)

def _validated_lexical_view(retriever, query, allowed, k):
    """Generate a broad lexical pool, validate, and backfill eligible hits.

    The relative cutoff is computed on the best eligible hit, never an
    incompatible high-scoring document. If the pool is truncated and does
    not contain enough eligible hits, search the eligible IDs directly.
    """
    if not query or not allowed or k<=0:
        return []
    universe={d['product_id'] for d in retriever.docs}
    pool_size=max(LEXICAL_POOL,k)
    pool=retriever.search(query,k=pool_size,method='lexical',
                          candidate_ids=universe,min_score=LEXICAL_MIN)
    hits=[d for d in pool if d['product_id'] in allowed]
    if len(pool)==pool_size and len(hits)<k:
        hits=retriever.search(query,k=k,method='lexical',
                              candidate_ids=allowed,min_score=LEXICAL_MIN)
    if not hits:
        return []
    cutoff=max(LEXICAL_MIN,hits[0]['score']*LEXICAL_RELATIVE)
    return [d for d in hits if d['score']>=cutoff][:k]

def lexical_candidates(retriever,query,k=5,allowed=None):
    """Keep the validated legacy lexical ranking; fill only vacant slots.

    The first query view reproduces the previous lexical preprocessing.
    The second view uses the revised noise/unit normalization. Its scores
    are used only within that view; no cross-view score comparison.
    """
    if k<=0:
        return []
    if allowed is None:
        allowed=compatible_ids(retriever,query)
    if not allowed:
        return []
    legacy=' '.join(sorted(set(tokens(product_normalize(query,retriever.normalize)))-STOP-GENERIC))
    cleaned=' '.join(sorted(set(normalized_tokens(query,retriever.normalize))-NOISE-GENERIC))
    primary=_validated_lexical_view(retriever,legacy,allowed,k)
    if len(primary)>=k or not cleaned or cleaned==legacy:
        return primary
    secondary=_validated_lexical_view(retriever,cleaned,allowed,k)
    seen={d['product_id'] for d in primary}
    return (primary+[d for d in secondary if d['product_id'] not in seen])[:k]

def hybrid_candidates(retriever,query,k=5,dense_min_score=.50):
    """Preserve every validated lexical candidate, append dense-only hits.

    Eligibility is a hard gate for both query views and dense retrieval.
    Thresholds are provisional, not calibrated confidence. Dense failure
    returns exactly the same lexical list; no unvalidated fallback.
    """
    if k<=0:
        return []
    allowed=compatible_ids(retriever,query)
    if not allowed:
        return []
    lexical=lexical_candidates(retriever,query,k=k,allowed=allowed)
    if not retriever.dense or len(lexical)>=k:
        return lexical
    try:
        dense=retriever.search(dense_product_query(query,retriever.normalize),
                               k=max(DENSE_POOL,k),method='dense',
                               candidate_ids=allowed,min_score=dense_min_score)
        retriever.dense_search_failed=False
    except Exception as exc:
        retriever.dense_search_failed=True
        LOG.warning('dense_search_degraded type=%s',type(exc).__name__)
        return lexical
    seen={d['product_id'] for d in lexical}
    result=list(lexical)
    for d in dense:
        pid=d['product_id']
        if pid not in allowed or pid in seen:
            continue
        result.append(d)
        seen.add(pid)
        if len(result)>=k:
            break
    LOG.info('hybrid_candidates lexical=%d dense_added=%d',len(lexical),len(result)-len(lexical))
    return result
