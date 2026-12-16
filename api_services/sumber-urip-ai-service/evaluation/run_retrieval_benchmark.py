"""Paired retrieval benchmark on historical Notebook 04 labels; no live facts or LLM."""
import csv
import hashlib
import json
import sys
import time
from collections import defaultdict
from pathlib import Path
from statistics import mean
import numpy as np

SERVICE=Path(__file__).resolve().parents[1]
REPO=SERVICE.parents[1]
sys.path.insert(0,str(SERVICE/'runtime'))
from chat_service import ChatService

def load_cases(path):
    # Use lexical rows only: dense rows repeat the same ground truth.
    with path.open(encoding='utf-8-sig',newline='') as f:
        rows=[r for r in csv.DictReader(f) if r['method']=='lexical']
    if not rows or any(not r['expected'] or not r['text'] for r in rows):
        raise ValueError('Invalid evaluation labels')
    return rows

def summarize(rows):
    ranks=[r['rank'] for r in rows]
    return dict(n=len(rows),recall_at_1=mean(0<r<=1 for r in ranks),
        recall_at_3=mean(0<r<=3 for r in ranks),recall_at_5=mean(0<r<=5 for r in ranks),
        mrr_at_5=mean(1/r if r else 0 for r in ranks),
        empty_rate=mean(not r['top5'] for r in rows),
        dense_added_rate=mean(r['dense_added']>0 for r in rows),
        latency_p50_ms=float(np.percentile([r['latency_ms'] for r in rows],50)),
        latency_p95_ms=float(np.percentile([r['latency_ms'] for r in rows],95)))

def main():
    source=REPO/'data/processed/notebook04/retrieval_predictions.csv'
    cases=load_cases(source)
    start=time.perf_counter()
    bot=ChatService(SERVICE/'runtime',hybrid=True)
    r=bot.r
    if not r.dense: raise RuntimeError('Dense engine unavailable')
    from hybrid_retriever import hybrid_candidates, compatible_ids
    from product_matching import tokens, STOP, GENERIC, product_normalize
    startup=time.perf_counter()-start
    if any(c['expected'] not in r.by_id for c in cases):
        raise ValueError('Ground truth ID absent from current catalog')
    # Warm-up outside timing; same catalog and full input per case.
    r.search('Federal Oil',method='dense')
    results=[]
    groups=defaultdict(list)
    for i,c in enumerate(cases,1):
        q=c['text']; expected=c['expected']
        e=r.resolver.extract(q)
        product_query=r.resolver.matcher.query(q,e)
        def lexical_filtered():
            allowed=compatible_ids(r,product_query)
            if not allowed: return []
            terms=set(tokens(product_normalize(product_query,r.normalize)))-STOP-GENERIC
            hits=r.search(' '.join(sorted(terms)),k=5,method='lexical',candidate_ids=allowed,min_score=.25)
            return [d for d in hits if d['score']>=max(.25,hits[0]['score']*.75)] if hits else []
        methods={
            'lexical_raw':lambda:r.search(q,k=5,method='lexical'),
            'dense_raw':lambda:r.search(q,k=5,method='dense'),
            'lexical_filtered':lexical_filtered,
            'hybrid_filtered':lambda:hybrid_candidates(r,product_query)
        }
        for method,fn in methods.items():
            t=time.perf_counter(); hits=fn(); elapsed=(time.perf_counter()-t)*1000
            if r.dense_search_failed: raise RuntimeError('Dense search degraded during benchmark')
            ids=[d['product_id'] for d in hits]
            row=dict(case=i,split=c['split'],method=method,text=q,expected=expected,
                     rank=ids.index(expected)+1 if expected in ids else 0,top5='|'.join(ids),
                     dense_added=sum(d['method']=='dense' for d in hits) if method=='hybrid_filtered' else 0,
                     latency_ms=round(elapsed,4))
            results.append(row); groups[(c['split'],method)].append(row)
        if i%100==0: print(f'{i}/{len(cases)} queries',flush=True)
    metrics=[dict(split=s,method=m,**summarize(rows)) for (s,m),rows in sorted(groups.items())]
    out=Path(__file__).parent
    for name,rows in [('retrieval_benchmark_predictions.csv',results),('retrieval_benchmark_metrics.csv',metrics)]:
        with (out/name).open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    metadata=dict(source=str(source.relative_to(REPO)),source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                  catalog_sha256=hashlib.sha256((SERVICE/'runtime/retriever/documents.json').read_bytes()).hexdigest(),
                  queries=len(cases),documents=len(r.docs),startup_seconds=startup,
                  note='Historical synthetic single-ID labels; not independent held-out validation. MRR truncated at 5. Timings exclude entity preprocessing shared by filtered methods.')
    (out/'retrieval_benchmark_metadata.json').write_text(json.dumps(metadata,indent=2))
    print(json.dumps(metrics,indent=2))
if __name__=='__main__': main()
