"""Conservative lexical-first candidate fusion; no automatic product resolution."""
import logging
from difflib import SequenceMatcher
from product_matching import tokens, product_normalize, STOP, GENERIC, CONJUNCTION

LOG = logging.getLogger('uvicorn.error')
# Explicit type tokens must agree. Numeric specs are always checked separately.
TYPES = {'matic','gardan','sport','bebek','diesel','synthetic','sintetik','tubeless','tube','dot'}

def compatible_ids(retriever, query):
    q = product_normalize(query, retriever.normalize)
    ts = set(tokens(q)) - STOP
    if not ts or CONJUNCTION.search(q):
        return set()
    nums = {t for t in ts if any(c.isdigit() for c in t)}
    words = ts - nums
    anchors = words - GENERIC - TYPES
    if not anchors:
        return set()
    valid = set()
    for d in retriever.docs:
        attrs = set(tokens(product_normalize(' '.join(str(d.get(k) or '') for k in
                    ('product_id','canonical_name','brand','category','subcategory','size_spec')), retriever.normalize)))
        # Require explicit category words too (oli/oil are equivalent).
        category_terms = words & {'oli','minyak','ban','aki','filter','busi','jasa','servis'}
        if 'oil' in attrs:
            attrs.add('oli')
        # Require all explicit numeric, category and product-type constraints.
        if not nums <= attrs or not (words & TYPES) <= attrs or not category_terms <= attrs:
            continue
        name = set(tokens(product_normalize(d['canonical_name'], retriever.normalize)))
        brand = set(tokens(product_normalize(d.get('brand') or '', retriever.normalize)))
        identity = name | brand
        # At most one minor misspelling, backed by another exact identity token.
        missing = anchors - identity
        if not missing:
            valid.add(d['product_id'])
        elif len(missing) == 1 and anchors & identity:
            word = next(iter(missing))
            if len(word) >= 4 and any(len(t) >= 4 and not any(c.isdigit() for c in t)
                   and SequenceMatcher(None,word,t,autojunk=False).ratio() >= .80 for t in identity):
                valid.add(d['product_id'])
    return valid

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
