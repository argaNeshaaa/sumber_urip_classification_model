"""Candidate eligibility only: never selects a product or fetches facts."""
import re
from difflib import SequenceMatcher
from product_matching import tokens, product_normalize, STOP, GENERIC, CONJUNCTION

# Deliberately narrow: unknown descriptive/brand words are not silently removed.
NOISE = STOP | set(('tanya permisi coba info sekarang brp ga gak nggak tidak kah '
    'satuan satuannya persen khusus bisa dikasih mohon available nyetok kosong '
    'ongkos eceran apakah bagaimana gimana dong kak ka kawan merek merk '
    'potongannya persediaan berapaan dibanderol nominal jual rupiah '
    'langganan instansi buat bagi kasih dapat dikasih').split())
TYPES = {'matic','gardan','sport','bebek','diesel','synthetic','sintetik','tubeless','tubetype','tube','dot'}
CATEGORIES = {'oli','minyak','ban','aki','filter','busi','jasa','servis','pelumas'}
# Only explicit equivalent unit formatting, not approximate numeric matching.
UNIT_SPACES = re.compile(r'(?<=\d)\s+(?=(?:v|ah|w)\b)')

def normalized_tokens(text, normalize):
    return tokens(UNIT_SPACES.sub('',product_normalize(text,normalize)))

def repair_word_boundaries(words, identity_sequences):
    """Repair one alphabetic spacing error only if catalog spelling is exact.

    No numeric token is rewritten. The candidate's name or brand must
    contain the exact joined character sequence in adjacent tokens.
    """
    alternatives={}
    for seq in identity_sequences:
        for i,t in enumerate(seq):
            if t.isalpha() and len(t)>=6:
                alternatives.setdefault(t,set()).add((t,))
            if i+1<len(seq) and t.isalpha() and seq[i+1].isalpha():
                pair=(t,seq[i+1])
                if len(''.join(pair))>=6:
                    alternatives.setdefault(''.join(pair),set()).add(pair)
    for i,t in enumerate(words):
        if not t.isalpha():
            continue
        for width in (2,1):
            chunk=tuple(words[i:i+width])
            if len(chunk)!=width or not all(x.isalpha() for x in chunk):
                continue
            options=alternatives.get(''.join(chunk),set())
            if chunk in options or len(options)!=1:
                continue
            replacement=next(iter(options))
            # Require a boundary change, not a spelling substitution.
            if replacement!=chunk:
                return words[:i]+list(replacement)+words[i+width:]
    return words

def _type_tokens(words):
    # Equivalent spelling, not cross-type substitutions.
    return {'synthetic' if w=='sintetik' else w for w in words}

def candidate_compatible(doc, query_words, normalize):
    name=normalized_tokens(doc['canonical_name'],normalize)
    brand=normalized_tokens(doc.get('brand') or '',normalize)
    identity=set(name)|set(brand)
    attrs=set(normalized_tokens(' '.join(str(doc.get(k) or '') for k in
        ('canonical_name','brand','category','subcategory','size_spec')),normalize))
    attrs=_type_tokens(attrs)
    if 'oil' in attrs:
        attrs.add('oli')
    if 'oli' in attrs:
        attrs.add('pelumas')
    # Explicit IDs can match only this document, not another product's ID.
    attrs.add(normalize(doc['product_id']))
    words=repair_word_boundaries(query_words,[name,brand])
    ts=_type_tokens(set(words))
    nums={t for t in ts if any(c.isdigit() for c in t)}
    words=ts-nums
    if not nums<=attrs or not (words&TYPES)<=attrs or not (words&CATEGORIES)<=attrs:
        return False
    anchors=words-GENERIC-TYPES-CATEGORIES
    # A matching explicit model code plus a second numeric specification
    # is also positive evidence (e.g. SCT-007 + 120/70-14). A lone size,
    # voltage, generic category, or unmatched SKU is not sufficient.
    if not anchors:
        return len(nums)>=2 and any(re.fullmatch(r'[a-z][a-z0-9-]*\d[a-z0-9-]*',t) for t in nums)
    identity=_type_tokens(identity)
    missing=anchors-identity
    if not missing:
        return True
    # One bounded alphabetic typo requires a separate exact identity anchor.
    if len(missing)!=1 or not anchors&identity:
        return False
    word=next(iter(missing))
    return len(word)>=4 and word.isalpha() and any(
        len(t)>=4 and t.isalpha() and
        SequenceMatcher(None,word,t,autojunk=False).ratio()>=.80
        for t in identity)

def compatible_ids(retriever, query):
    q=product_normalize(query,retriever.normalize)
    if CONJUNCTION.search(q):
        return set()
    words=[t for t in normalized_tokens(q,retriever.normalize) if t not in NOISE]
    if not words:
        return set()
    return {d['product_id'] for d in retriever.docs
            if candidate_compatible(d,words,retriever.normalize)}
