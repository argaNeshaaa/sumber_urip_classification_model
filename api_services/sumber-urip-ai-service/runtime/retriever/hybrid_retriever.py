"""Conservative lexical-first candidate fusion; no automatic product resolution."""
import logging
from product_matching import tokens, product_normalize, STOP, GENERIC

LOG = logging.getLogger('uvicorn.error')
# Compatibility validation is independent of the unchanged fusion policy.
from candidate_validation import compatible_ids, TYPES

def dense_product_query(query, normalize):
    """Remove conversational noise, preserving order and explicit specifications.

    'motor' is treated as a generic context word only when 'mobil' is absent.
    This affects ranking alone, not eligibility or vehicle-fitment claims.
    """
    words = [t for t in tokens(product_normalize(query, normalize)) if t not in STOP]
    if 'mobil' not in words:
        words = [t for t in words if t != 'motor']
    return ' '.join(words)

def hybrid_candidates(retriever, query, k=5, dense_min_score=.50):
    """Preserve lexical order; append validated dense-only candidates up to k.

    Threshold is provisional, not a calibrated confidence. No raw-score fusion.
    Dense errors degrade to lexical, with a log that contains no user query.
    """
    if k <= 0:
        return []
    allowed = compatible_ids(retriever, query)
    if not allowed:
        return []
    terms = set(tokens(product_normalize(query, retriever.normalize))) - STOP - GENERIC
    lexical = retriever.search(' '.join(sorted(terms)), k=k, method='lexical',
                               candidate_ids=allowed, min_score=.25)
    if lexical:
        lexical = [d for d in lexical if d['score'] >= max(.25, lexical[0]['score']*.75)]
    if not retriever.dense or len(lexical) >= k:
        return lexical
    try:
        dense = retriever.search(dense_product_query(query,retriever.normalize), k=k, method='dense', candidate_ids=allowed,
                                 min_score=dense_min_score)
        retriever.dense_search_failed=False
    except Exception as exc:
        retriever.dense_search_failed=True
        LOG.warning('dense_search_degraded type=%s', type(exc).__name__)
        return lexical
    seen = {d['product_id'] for d in lexical}
    result = (lexical + [d for d in dense if d['product_id'] not in seen])[:k]
    LOG.info('hybrid_candidates lexical=%d dense_added=%d', len(lexical), sum(d['method']=='dense' for d in result))
    return result
