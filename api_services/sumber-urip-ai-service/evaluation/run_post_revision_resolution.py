"""Post-revision product resolution: same forced-price protocol as baseline."""
import csv
import hashlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
SERVICE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(SERVICE/'runtime'))
from chat_service import ChatService
from run_retrieval_benchmark import load_cases, REPO

def main():
    source=REPO/'data/processed/notebook04/retrieval_predictions.csv'
    cases=load_cases(source)
    lex=ChatService(SERVICE/'runtime')
    hybrid=ChatService(SERVICE/'runtime',hybrid=True)
    if not hybrid.r.dense:
        raise RuntimeError('Dense unavailable')
    from retrieval_service import ContextBuilder
    from candidate_validation import compatible_ids
    bots={'lexical':lex,'hybrid':hybrid}
    builders={mode:ContextBuilder(bot.r,bot.provider) for mode,bot in bots.items()}
    if any(c['expected'] not in lex.r.by_id for c in cases):
        raise ValueError('Unknown ground truth ID')
    rows=[]; stats=Counter()
    for i,c in enumerate(cases,1):
        q=c['text']; pid=c['expected']; split=c['split']
        for mode,bot in bots.items():
            r=builders[mode].build(q,'tanya_harga',branch_id='BR03',customer_type='umum',allowed_branch_ids=['BR03'])
            if bot.r.dense_search_failed:
                raise RuntimeError('Dense search degraded')
            ids=[d['product_id'] for d in r.get('candidates',[])]
            returned=(r.get('facts') or {}).get('product_id')
            outcome=('correct_resolved' if returned==pid else 'wrong_resolved') if returned else ('target_in_top5' if pid in ids[:5] else 'wrong_candidates' if ids else 'empty')
            stats[split,mode,outcome]+=1
            stats[split,mode,'total']+=1
            e=bot.r.resolver.extract(q)
            pq=bot.r.resolver.matcher.query(q,e)
            eligible=pid in compatible_ids(bot.r,pq) if mode=='hybrid' and outcome not in ('correct_resolved','target_in_top5') else ''
            rows.append(dict(case=i,split=split,mode=mode,query=q,expected=pid,
                outcome=outcome,status=r['status'],returned_product=returned or '',
                candidate_ids='|'.join(ids),resolver_status=e['product']['status'],
                product_query=pq,target_eligible_on_hybrid_miss=eligible,
                dense_added=(r.get('retrieval_trace') or {}).get('dense_added',0)))
        if i%100==0: print(f'{i}/{len(cases)}',flush=True)
    summary=[]
    for split in sorted({c['split'] for c in cases}):
        for mode in bots:
            n=stats[split,mode,'total']
            m=dict(split=split,mode=mode,total=n)
            for key in ('correct_resolved','wrong_resolved','target_in_top5','wrong_candidates','empty'):
                m[key]=stats[split,mode,key]
            m['target_coverage']=(m['correct_resolved']+m['target_in_top5'])/n
            summary.append(m)
            print(json.dumps(m),flush=True)
    out=Path(__file__).parent/'post_revision'
    out.mkdir(exist_ok=True)
    for name,data,fields in [('product_resolution_predictions.csv',rows,list(rows[0])),
        ('product_resolution_errors.csv',[r for r in rows if r['outcome'] not in ('correct_resolved','target_in_top5')],list(rows[0])),
        ('product_resolution_metrics.csv',summary,list(summary[0]))]:
        with (out/name).open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(data)
    metadata=dict(commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=SERVICE,text=True).strip(),
        source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        catalog_sha256=hashlib.sha256((SERVICE/'runtime/retriever/documents.json').read_bytes()).hexdigest(),
        rows=len(cases),protocol='mock ContextBuilder; fixed tanya_harga; BR03; umum; same historical baseline; top-5 candidate coverage; no LLM')
    (out/'product_resolution_metadata.json').write_text(json.dumps(metadata,indent=2))
if __name__=='__main__': main()
