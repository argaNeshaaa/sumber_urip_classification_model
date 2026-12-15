"""Conservative catalog-only product matching. Fuzzy results require confirmation."""
import re
from decimal import Decimal
from difflib import SequenceMatcher

VOLUME=re.compile(r'(?<![\w.])(\d+(?:[.,]\d+)?)\s*(mililiter|milliliter|ml|liter|ltr|l)\b',re.I)
STOP=set('berapa harga harganya hrg biaya tarif stok stoknya stock sisa sisanya tersedia ketersediaan ready habis diskon diskonnya potongan promo untuk pelanggan tipe kategori umum rekanan keluarga pemerintah di cabang apakah ada masih yang ukuran volume kapasitas produk barang dong ya kak pak bu tolong cek mau ingin tahu kalau kalo dari ini itu tersebut tadi per unit satu pcs'.split())
GENERIC=set('oli minyak ban aki filter busi jasa servis motor mobil matic sport bebek'.split())
FOLLOWUP=re.compile(r'^(?:yang\s+)?(?:ukuran\s+)?\d+(?:[.,]\d+)?\s*(?:mililiter|milliliter|ml|liter|ltr|l)[?.! ]*$',re.I)
CONJUNCTION=re.compile(r'\b(?:dan|atau|versus|vs|bandingkan)\b',re.I)

def product_normalize(text, normalize):
    def convert(m):
        n=Decimal(m.group(1).replace(',','.'))
        if m.group(2).lower() not in ('ml','mililiter','milliliter'):
            n*=1000
        return format(n.normalize(),'f')+'ml'
    return VOLUME.sub(convert,normalize(text))

def tokens(text):
    return re.findall(r'[a-z0-9]+(?:[./-][a-z0-9]+)*',text)

def result(ids, method, resolved=False):
    ids=sorted(set(ids))
    return {'status':'resolved' if resolved and len(ids)==1 else 'ambiguous' if len(ids)>1 else 'not_found',
            'id':ids[0] if resolved and len(ids)==1 else None,'candidate_ids':ids,'matches':[],'method':method}

class ProductMatcher:
    def __init__(self, docs, normalize):
        self.normalize=normalize
        self.rows=[]
        for d in docs:
            name=product_normalize(d['canonical_name'],normalize)
            brand=product_normalize(d.get('brand') or '',normalize)
            size=product_normalize(d.get('size_spec') or '',normalize)
            nt=set(tokens(name))
            self.rows.append((d['product_id'],name,nt,set(tokens(brand)),set(tokens(size))))
    def query(self,text,entities):
        # Remove branch/customer spans before tokenizing, not arbitrary substrings.
        q=self.normalize(text)
        spans=[(m['start'],m['end']) for key in ('branch','customer_type') for m in entities[key]['matches']]
        for start,end in sorted(set(spans),reverse=True):
            q=q[:start]+' '*(end-start)+q[end:]
        return product_normalize(q,self.normalize)
    def match(self,text,entities):
        q=self.query(text,entities)
        ts=set(tokens(q))-STOP
        if not ts or CONJUNCTION.search(q):
            return result([], 'none')
        # Explicit numeric specifications may never be silently dropped.
        nums={t for t in ts if any(c.isdigit() for c in t)}
        words=ts-nums
        if not words or not (words-GENERIC):
            return result([], 'none')
        exact=[]; partial=[]; fuzzy=[]
        for pid,name,nt,bt,st in self.rows:
            attrs=nt|st
            qt=ts-({'oli'} if 'oil' in nt else set())
            qw=words-({'oli'} if 'oil' in nt else set())
            if not nums<=attrs:
                continue
            if qt==nt:
                exact.append(pid)
            elif qt<=attrs and qw<=nt:
                partial.append(pid)
            elif len(qw)>=2:
                # Brand abbreviations and minor typo suggestions; no automatic fuzzy selection.
                missing=qw-nt
                if len(missing)==1 and len(qw&nt)>=1:
                    word=next(iter(missing))
                    if len(word)>=4 and any(len(t)>=4 and SequenceMatcher(None,word,t,autojunk=False).ratio()>=.80 for t in nt if not any(c.isdigit() for c in t)):
                        fuzzy.append(pid)
        if exact:
            # Preserve ambiguity with other variants when no distinguishing numeric spec.
            return result(exact+partial,'normalized',resolved=True)
        if partial:
            return result(partial,'partial_token',resolved=len(words)>=2)
        if fuzzy:
            return result(fuzzy,'fuzzy_suggestion')
        return result([], 'none')
    def select_volume(self,text,candidate_ids):
        if not FOLLOWUP.fullmatch(self.normalize(text)):
            return None
        volume=VOLUME.search(product_normalize(text,self.normalize))
        if volume is None: return None
        target=volume.group(1)+'ml'
        ids=[pid for pid,name,nt,bt,st in self.rows if pid in candidate_ids and target in nt|st]
        return ids[0] if len(ids)==1 else None
