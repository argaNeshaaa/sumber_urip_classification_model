"""Labeled negative retrieval checks (not a general OOS classifier evaluation)."""
import csv
import json
import sys
from pathlib import Path
SERVICE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(SERVICE/'runtime'))
from chat_service import ChatService

# Explicitly nonexistent identifiers, incompatible variants, or no product identity.
CASES=[
 ('unknown','harga produk xyzxyz'),('unknown','harga ABC-9999'),
 ('unknown','harga QQQ-9999'),('unknown','harga merek zzzqqq'),
 ('unknown','harga Zyxbrand Xyztype'),
 ('wrong_volume','harga Federal Oil Matic 2 liter'),
 ('wrong_volume','harga Federal Oil Matic 9999 ml'),
 ('wrong_volume','harga Yamalube Matic 9 liter'),
 ('wrong_volume','harga Federal Oil Gardan 9 liter'),
 ('generic','harga oli matic'),('generic','harga aki'),('generic','harga produk')
]

def main():
    bot=ChatService(SERVICE/'runtime',hybrid=True)
    r=bot.r
    if not r.dense: raise RuntimeError('Dense engine unavailable')
    from hybrid_retriever import hybrid_candidates
    rows=[]
    for group,q in CASES:
        e=r.resolver.extract(q)
        pq=r.resolver.matcher.query(q,e)
        for method in ('lexical_raw','dense_raw','hybrid_filtered'):
            hits=hybrid_candidates(r,pq) if method=='hybrid_filtered' else r.search(q,k=5,method=method.split('_')[0])
            if r.dense_search_failed: raise RuntimeError('Dense degraded')
            rows.append(dict(group=group,query=q,method=method,candidate_count=len(hits),
                             candidate_ids='|'.join(d['product_id'] for d in hits),nonempty=bool(hits)))
        result=bot.chat(q,branch_id='BR03',customer_type='umum',allowed_branch_ids=['BR03'],use_llm=False)
        rows.append(dict(group=group,query=q,method='hybrid_chat',candidate_count=len(result['candidates']),
                         candidate_ids='|'.join(d['product_id'] for d in result['candidates']),nonempty=bool(result['candidates']),
                         status=result['status'],facts_returned=bool(result['facts'])))
    out=Path(__file__).with_name('retrieval_negative_results.csv')
    with out.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['group','query','method','candidate_count','candidate_ids','nonempty','status','facts_returned']);w.writeheader();w.writerows(rows)
    for method in ('lexical_raw','dense_raw','hybrid_filtered','hybrid_chat'):
        for group in ('unknown','wrong_volume','generic'):
            subset=[r for r in rows if r['method']==method and r['group']==group]
            print(json.dumps(dict(method=method,group=group,n=len(subset),nonempty=sum(r['nonempty'] for r in subset),
                                  facts_returned=sum(r.get('facts_returned',False) for r in subset))))
    # Generic requests may validly offer suggestions; do not label them false positives.
    if any(r.get('facts_returned') or (r['method']=='hybrid_chat' and r['group']!='generic' and r['nonempty']) for r in rows):
        raise SystemExit(1)
if __name__=='__main__': main()
