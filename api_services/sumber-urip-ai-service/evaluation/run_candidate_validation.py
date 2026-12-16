"""Paired candidate eligibility audit, independent of FAISS and ranking.

Legacy filter frozen from the pre-revision hybrid retriever (4163a6e).
The current filter is imported from the production module.
"""
import csv
import json
import sys
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path
SERVICE=Path(__file__).resolve().parents[1]
REPO=SERVICE.parents[1]
sys.path.insert(0,str(SERVICE/'runtime'))
from chat_service import ChatService

def legacy_compatible_ids(r,query):
    from product_matching import tokens,product_normalize,STOP,GENERIC,CONJUNCTION
    types={'matic','gardan','sport','bebek','diesel','synthetic','sintetik','tubeless','tube','dot'}
    q=product_normalize(query,r.normalize)
    ts=set(tokens(q))-STOP
    if not ts or CONJUNCTION.search(q): return set()
    nums={t for t in ts if any(c.isdigit() for c in t)}
    words=ts-nums; anchors=words-GENERIC-types
    if not anchors: return set()
    valid=set()
    for d in r.docs:
        attrs=set(tokens(product_normalize(' '.join(str(d.get(k) or '') for k in
            ('product_id','canonical_name','brand','category','subcategory','size_spec')),r.normalize)))
        if 'oil' in attrs: attrs.add('oli')
        if not nums<=attrs or not (words&types)<=attrs or not (words&{'oli','minyak','ban','aki','filter','busi','jasa','servis'})<=attrs:
            continue
        identity=set(tokens(product_normalize(d['canonical_name'],r.normalize)))|set(tokens(product_normalize(d.get('brand') or '',r.normalize)))
        missing=anchors-identity
        if not missing: valid.add(d['product_id'])
        elif len(missing)==1 and anchors&identity:
            word=next(iter(missing))
            if len(word)>=4 and any(len(t)>=4 and not any(c.isdigit() for c in t) and SequenceMatcher(None,word,t,autojunk=False).ratio()>=.80 for t in identity):
                valid.add(d['product_id'])
    return valid

def main():
    bot=ChatService(SERVICE/'runtime')
    r=bot.r
    from candidate_validation import compatible_ids
    source=REPO/'data/processed/notebook04/retrieval_predictions.csv'
    with source.open(encoding='utf-8-sig',newline='') as f:
        cases=[c for c in csv.DictReader(f) if c['method']=='lexical']
    if not cases or any(c['expected'] not in r.by_id for c in cases):
        raise ValueError('Missing evaluation labels or catalog identity')
    rows=[]; groups=defaultdict(list)
    for i,c in enumerate(cases,1):
        q=c['text']; pid=c['expected']; e=r.resolver.extract(q)
        pq=r.resolver.matcher.query(q,e)
        old=legacy_compatible_ids(r,pq); new=compatible_ids(r,pq)
        row=dict(split=c['split'],query=q,product_query=pq,expected=pid,
            resolver_status=e['product']['status'],legacy_count=len(old),revised_count=len(new),
            legacy_target_eligible=pid in old,revised_target_eligible=pid in new,
            eligibility_gained=pid in new and pid not in old,eligibility_lost=pid in old and pid not in new)
        rows.append(row);groups[(c['split'],'all')].append(row)
        if not e['product']['candidate_ids']:
            groups[(c['split'],'no_resolver_candidates')].append(row)
        if i%100==0: print(f'{i}/{len(cases)}',flush=True)
    summary=[]
    for (split,subset),items in sorted(groups.items()):
        n=len(items)
        summary.append(dict(split=split,subset=subset,n=n,
            legacy_target_eligible=sum(x['legacy_target_eligible'] for x in items),
            revised_target_eligible=sum(x['revised_target_eligible'] for x in items),
            gained=sum(x['eligibility_gained'] for x in items),
            lost=sum(x['eligibility_lost'] for x in items),
            legacy_empty=sum(x['legacy_count']==0 for x in items),
            revised_empty=sum(x['revised_count']==0 for x in items)))
    for name,data in [('candidate_validation_predictions.csv',rows),('candidate_validation_metrics.csv',summary)]:
        with (Path(__file__).parent/name).open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
    print(json.dumps(summary,indent=2))
if __name__=='__main__': main()
