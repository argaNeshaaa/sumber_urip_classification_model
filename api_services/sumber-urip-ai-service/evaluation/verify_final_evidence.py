"""Validate and inventory explicit mock audit evidence; never reads secrets."""
import csv
import hashlib
import json
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parent
FILES={
'retrieval_benchmark_metadata.json':None,
'retrieval_benchmark_metrics.csv':8,
'retrieval_benchmark_predictions.csv':3796,
'product_resolution_before_alias_fix_metrics.csv':4,
'product_resolution_before_alias_fix_errors.csv':457,
'candidate_validation_metrics.csv':4,
'candidate_validation_predictions.csv':949,
'fusion_benchmark_metrics.csv':6,
'fusion_benchmark_predictions.csv':2847,
'fusion_benchmark_checks.csv':949,
'retrieval_negative_before_validation.csv':48,
'retrieval_negative_before_fusion.csv':48,
'retrieval_negative_results.csv':48,
'api_latency_lexical_metrics.csv':3,
'api_latency_lexical_predictions.csv':180,
'guardrails_benchmark_results.csv':23,
'resource_recheck/api_latency_hybrid_metrics.csv':3,
'resource_recheck/api_latency_hybrid_predictions.csv':180,
'post_revision/product_resolution_metrics.csv':4,
'post_revision/product_resolution_predictions.csv':1898,
'post_revision/product_resolution_errors.csv':136,
'post_revision/product_resolution_metadata.json':None,
'post_revision/new_query_diagnostics.csv':36,
'post_revision/api_latency_lexical_metrics.csv':3,
'post_revision/api_latency_lexical_predictions.csv':180,
'post_revision/api_latency_lexical_clock.json':None,
'post_revision/api_latency_hybrid_metrics.csv':3,
'post_revision/api_latency_hybrid_predictions.csv':180,
'post_revision/api_latency_hybrid_clock.json':None,
'post_revision/hybrid_api_results.csv':34,
'post_revision/guardrails_oos_results.csv':23,
'post_revision/uvicorn_lexical_resources.txt':None,
'post_revision/uvicorn_hybrid_proc_resources.txt':None,
}
def main():
    manifest=[]; errors=[]; data={}
    for name,expected in FILES.items():
        path=ROOT/name
        if not path.is_file() or path.stat().st_size==0:
            errors.append(f'Missing or empty: {name}');continue
        raw=path.read_bytes()
        item=dict(path=name,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
        if path.suffix=='.csv':
            with path.open(encoding='utf-8-sig',newline='') as f:
                rows=list(csv.DictReader(f))
            data[name]=rows
            item['rows']=len(rows)
            if len(rows)!=expected:
                errors.append(f'{name}: expected {expected} rows, got {len(rows)}')
        elif path.suffix=='.json':
            data[name]=json.loads(raw)
        manifest.append(item)
    if not errors:
        def check(ok,label):
            if not ok: errors.append(label)
        r=data['post_revision/product_resolution_predictions.csv']
        counts=Counter((x['split'],x['mode'],x['outcome']) for x in r)
        expected={('official','lexical'):(226,0,364,5,3),('official','hybrid'):(226,0,287,3,82),('grouped','lexical'):(107,0,242,1,1),('grouped','hybrid'):(107,0,203,1,40)}
        outcomes=('correct_resolved','wrong_resolved','target_in_top5','wrong_candidates','empty')
        for key,values in expected.items():
            check(tuple(counts[(*key,o)] for o in outcomes)==values,f'Resolution mismatch: {key}')
        for row in data['post_revision/product_resolution_metrics.csv']:
            key=(row['split'],row['mode'])
            check(tuple(int(row[o]) for o in outcomes)==expected.get(key),f'Metrics mismatch: {key}')
        n=data['post_revision/new_query_diagnostics.csv']
        for mode,group,want in [('lexical','positive',12),('hybrid','positive',12),('lexical','negative',1),('hybrid','negative',6)]:
            subset=[x for x in n if x['mode']==mode and x['group']==group]
            check(sum(x['passed']=='True' for x in subset)==want,f'Diagnostic mismatch: {mode}/{group}')
        v=data['candidate_validation_predictions.csv']
        check(sum(x['eligibility_gained']=='True' for x in v)==540,'Eligibility gains mismatch')
        check(sum(x['eligibility_lost']=='True' for x in v)==0,'Eligibility losses mismatch')
        f=data['fusion_benchmark_checks.csv']
        check(all(x['prefix_preserved']=='True' for x in f),'Prefix violation')
        check(not any(x['dense_recovered']=='True' or x['secondary_recovered']=='True' for x in f),'Recovery result mismatch')
        for mode,bad in [('lexical',25),('hybrid',48)]:
            rows=data[f'post_revision/api_latency_{mode}_predictions.csv']
            check(all(x['passed']=='True' for x in rows),f'API failure: {mode}')
            check(sum(float(x['latency_ms'])<=0 for x in rows)==bad,f'Clock sample count mismatch: {mode}')
        for name in ('post_revision/hybrid_api_results.csv','post_revision/guardrails_oos_results.csv'):
            check(all(x['passed']=='True' for x in data[name]),f'Acceptance failure: {name}')
        check('1038668' in (ROOT/'post_revision/uvicorn_hybrid_proc_resources.txt').read_text(),'Hybrid peak RSS not found')
    if errors:
        for e in errors: print('FAIL',e)
        raise SystemExit(1)
    output=ROOT/'evidence_manifest.json'
    output.write_text(json.dumps(dict(status='local consistency verified; not independent validation',files=manifest),indent=2)+'\n',encoding='utf-8')
    print(f'PASS: {len(manifest)} evidence files; saved {output}')
if __name__=='__main__': main()
