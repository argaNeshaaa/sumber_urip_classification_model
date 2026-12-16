
from pathlib import Path
import csv, re, unicodedata
from collections import defaultdict
from difflib import SequenceMatcher

def normalize(text):
    if not isinstance(text, str):
        raise TypeError('text must be a string')
    text = unicodedata.normalize('NFKC', text).casefold()
    text = text.translate(str.maketrans({'–':'-','—':'-','−':'-'}))
    text = re.sub(r'\s*([/\-])\s*', r'\1', text)
    return re.sub(r'\s+', ' ', text).strip()

class AliasIndex:
    def __init__(self, pairs):
        self.mapping = defaultdict(set)
        for alias, identifier in pairs:
            a = normalize(alias)
            if a and identifier: self.mapping[a].add(identifier)
        self.patterns = [(a,re.compile(r'(?<!\w)'+re.escape(a)+r'(?!\w)')) for a in sorted(self.mapping,key=lambda x:(-len(x),x))]

    def exact(self, text):
        text = normalize(text)
        hits = []
        for alias, pattern in self.patterns:
            for match in pattern.finditer(text):
                start,end=match.span()
                hits.append((start,end,alias))
        chosen=[]
        for start,end,alias in sorted(hits,key=lambda x:(-(x[1]-x[0]),x[0],x[2])):
            if not any(start<e and end>s for s,e,_ in chosen):
                chosen.append((start,end,alias))
        chosen.sort()
        ids=sorted({i for _,_,a in chosen for i in self.mapping[a]})
        return {'status':'resolved' if len(ids)==1 else 'ambiguous' if ids else 'not_found',
                'id':ids[0] if len(ids)==1 else None,'candidate_ids':ids,
                'matches':[{'alias':a,'start':s,'end':e,'candidate_ids':sorted(self.mapping[a])} for s,e,a in chosen]}

    def suggest(self, phrase, min_score=0.80, limit=5):
        q=normalize(phrase)
        if len(q)<4: return []
        # Jangan menyamakan angka/ukuran berbeda ketika ada angka eksplisit.
        numbers=lambda x: re.findall(r'\d+', x)
        scored={}
        for alias, ids in self.mapping.items():
            if numbers(q) and numbers(q)!=numbers(alias): continue
            score=SequenceMatcher(None,q,alias,autojunk=False).ratio()
            if score < min_score: continue
            for i in ids:
                if i not in scored or score>scored[i]['score']:
                    scored[i]={'id':i,'alias':alias,'score':score}
        return sorted(scored.values(),key=lambda x:(-x['score'],x['id']))[:limit]

def read_csv(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))

class EntityResolver:
    def __init__(self, data_dir, catalog=None):
        path=Path(data_dir)
        if catalog is None:
            products=read_csv(path/'product_alias_dictionary.csv')
        else:
            # Do not reuse DS aliases when product identity has not been reconciled.
            products=[{**d,'alias':d['canonical_name']} for d in catalog]
        branches=read_csv(path/'branch_aliases.csv')
        customers=read_csv(path/'customer_type_aliases.csv')
        self.catalog={r['product_id']:{'product_id':r['product_id'],'canonical_name':r['canonical_name'],'category':r['category'],'brand':r['brand']} for r in products}
        from product_matching import ProductMatcher
        self.matcher=ProductMatcher(catalog if catalog is not None else list(self.catalog.values()),normalize)
        self.product=AliasIndex((r[key],r['product_id']) for r in products for key in ('alias','canonical_name','product_id'))
        self.branch=AliasIndex((r[key],r['branch_id']) for r in branches for key in ('alias','branch_id'))
        self.customer=AliasIndex((r['alias'],r['customer_type']) for r in customers)

    def _weak_alias_conflict(self, text, entities, product):
        """A short alias cannot establish identity amid unexplained product words.

        Preserve specific canonical names, explicit IDs and standalone service
        phrases. This check only removes authority; it never selects another ID.
        """
        from product_matching import tokens, STOP
        noise = STOP | {'tanya','permisi','coba','info','sekarang','brp','ga','gak',
                        'nggak','tidak','kah','berapa','satuan','satuannya','persen',
                        'khusus','bisa','dikasih','mohon','available','nyetok',
                        'kosong','ongkos','eceran'}
        query = self.matcher.query(text, entities)
        remaining = set(tokens(query)) - noise
        for match in product['matches']:
            alias_tokens = set(tokens(match['alias']))
            # Single-word aliases (including generic service sub-items) may
            # resolve only if no other product evidence remains unexplained.
            if len(alias_tokens) == 1 and remaining - alias_tokens:
                return True
        return False

    def extract(self, text):
        p=self.product.exact(text)
        entities={'branch':self.branch.exact(text),'customer_type':self.customer.exact(text)}
        if self.matcher is not None:
            # Explicit IDs remain authoritative. For names, check full normalized
            # query so a shorter exact name cannot hide a conflicting size.
            id_match=any(m['alias']==normalize(pid) for m in p['matches'] for pid in m['candidate_ids'])
            if not id_match and p['status']!='ambiguous':
                improved=self.matcher.match(text,entities)
                if improved['candidate_ids'] or p['status']=='not_found':
                    p=improved
                elif any(c.isdigit() for c in self.matcher.query(text,entities)):
                    p=improved
                elif p['status']=='resolved' and self._weak_alias_conflict(text,entities,p):
                    # Do not preserve a misleading partial alias as the only
                    # confirmation choice; allow candidate retrieval instead.
                    p=improved
        p['candidates']=[self.catalog[i] for i in p['candidate_ids']]
        return {'product':p,**entities}

    def suggest_products(self, phrase, min_score=0.80, limit=5):
        return [{**r, **self.catalog[r['id']]} for r in self.product.suggest(phrase,min_score,limit)]
