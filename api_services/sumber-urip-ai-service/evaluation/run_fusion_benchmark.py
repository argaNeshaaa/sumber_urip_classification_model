"""Paired fusion ablation with identical revised validator and catalog."""
import csv
import json
import sys
import time
from collections import defaultdict
from pathlib import Path
SERVICE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(SERVICE/'runtime'))
from chat_service import ChatService
from run_retrieval_benchmark import load_cases, summarize, REPO

def main():
    bot=ChatService(SERVICE/'runtime',hybrid=True)
    r=bot.r
    if not r.dense:
        raise RuntimeError('Dense engine unavailable')
    from hybrid_retriever import compatible_ids, lexical_candidates, hybrid_candidates
    from product_matching import tokens,product_normalize,STOP,GENERIC
    cases=load_cases(REPO/'data/processed/notebook04/retrieval_predictions.csv')
    if any(c['expected'] not in r.by_id for c in cases):
        raise ValueError('Expected ID absent from catalog')
    r.search('Federal Oil',method='dense')
    rows=[]; groups=defaultdict(list); checks=[]
    for i,c in enumerate(cases,1):
        q=c['text']; pid=c['expected']
        e=r.resolver.extract(q); pq=r.resolver.matcher.query(q,e)
        allowed=compatible_ids(r,pq)
        def primary():
            terms=set(tokens(product_normalize(pq,r.normalize)))-STOP-GENERIC
            hits=r.search(' '.join(sorted(terms)),k=5,method='lexical',candidate_ids=allowed,min_score=.25) if allowed and terms else []
            return [d for d in hits if d['score']>=max(.25,hits[0]['score']*.75)] if hits else []
        methods={'primary_lexical':primary,
                 'revised_lexical':lambda:lexical_candidates(r,pq,allowed=allowed),
                 'revised_hybrid':lambda:hybrid_candidates(r,pq)}
        lists={}
        for method,fn in methods.items():
            start=time.perf_counter_ns()
            hits=fn()
            elapsed=(time.perf_counter_ns()-start)/1e6
            if r.dense_search_failed:
                raise RuntimeError('Dense degraded during benchmark')
            ids=[d['product_id'] for d in hits]; lists[method]=ids
            row=dict(case=i,split=c['split'],method=method,text=q,expected=pid,
                rank=ids.index(pid)+1 if pid in ids else 0,top5='|'.join(ids),
                dense_added=sum(d['method']=='dense' for d in hits),latency_ms=elapsed)
            rows.append(row);groups[(c['split'],method)].append(row)
            if len(ids)!=len(set(ids)) or len(ids)>5 or not set(ids)<=allowed:
                raise AssertionError('Invalid candidate list')
        a,b,h=(lists[m] for m in methods)
        if b[:len(a)]!=a or h[:len(b)]!=b:
            raise AssertionError('Lexical prefix not preserved')
        checks.append(dict(case=i,split=c['split'],expected=pid,
            target_eligible=pid in allowed,primary_hit=pid in a,
            revised_lexical_hit=pid in b,hybrid_hit=pid in h,
            secondary_recovered=pid in b and pid not in a,
            dense_recovered=pid in h and pid not in b,prefix_preserved=True))
        if i%100==0: print(f'{i}/{len(cases)}',flush=True)
    summary=[]
    for (split,method),items in sorted(groups.items()):
        # Timing excludes shared eligibility for lexical views but not hybrid;
        # report ranking quality here, use API benchmark for fair latency.
        m=summarize(items)
        m.pop('latency_p50_ms');m.pop('latency_p95_ms')
        summary.append(dict(split=split,method=method,**m))
    out=Path(__file__).parent
    for name,data in [('fusion_benchmark_predictions.csv',rows),('fusion_benchmark_metrics.csv',summary),('fusion_benchmark_checks.csv',checks)]:
        with (out/name).open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
    print(json.dumps(summary,indent=2))
    for split in ('official','grouped'):
        subset=[x for x in checks if x['split']==split]
        print(json.dumps(dict(split=split,n=len(subset),
             secondary_recovered=sum(x['secondary_recovered'] for x in subset),
             dense_recovered=sum(x['dense_recovered'] for x in subset),
             prefix_preserved=sum(x['prefix_preserved'] for x in subset),
             target_ineligible=sum(not x['target_eligible'] for x in subset))))
if __name__=='__main__': main()
