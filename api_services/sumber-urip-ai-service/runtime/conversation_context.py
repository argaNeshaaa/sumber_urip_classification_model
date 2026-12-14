"""Conservative product reference resolution; history is never a source of business facts."""
import re

REFERENCE=re.compile(r'\b(?:stoknya|harganya|diskonnya|barangnya|produknya|yang itu|yang tadi|produk itu|produk tadi|barang itu|barang tadi|tersebut|kalau|kalo|bagaimana dengan)\b',re.I)

def resolve_history_product(message, history, resolver):
    current=resolver.extract(message)['product']
    if current['status']!='not_found' or not REFERENCE.search(message):
        return None
    # Only previous user turns are trusted as references; assistant content
    # may be a list of candidates or a stale/generated answer.
    for item in reversed(history or []):
        if item.get('role')!='user':
            continue
        previous=resolver.extract(item.get('content',''))['product']
        if previous['status']=='ambiguous':
            return None
        if previous['status']=='resolved':
            return previous['id']
        # Do not leap over an unrelated or unresolved user question.
        if not REFERENCE.search(item.get('content','')):
            return None
    return None

def resolve_variant_followup(message,history,resolver):
    """Return original question and selected ID for explicit volume-only replies."""
    matcher=getattr(resolver,'matcher',None)
    if matcher is None or not history:
        return None
    from product_matching import FOLLOWUP
    if not FOLLOWUP.fullmatch(resolver.normalize(message)):
        return None
    # Only immediately preceding user question; do not reuse assistant facts.
    previous=next((h.get('content','') for h in reversed(history) if h.get('role')=='user'),None)
    if not previous:
        return None
    entity=resolver.extract(previous)['product']
    if entity['status']!='ambiguous':
        return None
    pid=matcher.select_volume(message,entity['candidate_ids'])
    return (previous,pid) if pid else None
