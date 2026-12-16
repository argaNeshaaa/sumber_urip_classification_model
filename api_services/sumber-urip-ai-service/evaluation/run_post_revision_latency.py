"""Bounded loopback mock API latency benchmark; no production or Gemini traffic."""
import csv
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
import httpx
import numpy as np

CASES=[
 ('exact','harga Federal Oil Matic 1 liter','ready','OLI-0006'),
 ('ambiguous','harga Federal Oil Matic','needs_clarification',None),
 ('fusion','harga Federal Oil motor','needs_clarification',None),
 ('unknown','harga produk xyzxyz','needs_clarification',None),
 ('oos','Berapa harga tiket pesawat','rejected',None),
 ('stock','stok OLI-0001 di paye','ready','OLI-0001'),
]

def main():
    url=os.environ.get('AI_BASE_URL','http://127.0.0.1:8004').rstrip('/')
    u=urlsplit(url)
    if u.scheme!='http' or u.hostname not in ('127.0.0.1','::1') or u.username or u.password or u.query or u.fragment or u.path:
        raise SystemExit('Use isolated loopback HTTP instance')
    key=os.environ.get('AI_SERVICE_KEY','')
    if len(key)<32: raise SystemExit('AI_SERVICE_KEY missing')
    out=Path(__file__).parent/'post_revision'
    out.mkdir(exist_ok=True)
    clock=time.get_clock_info('perf_counter')
    print('CLOCK',json.dumps(dict(implementation=clock.implementation,resolution_seconds=clock.resolution,monotonic=clock.monotonic)),flush=True)
    rows=[]; metrics=[]
    with httpx.Client(base_url=url,headers={'X-API-Key':key},timeout=30,follow_redirects=False,trust_env=False,limits=httpx.Limits(max_connections=4,max_keepalive_connections=4)) as client:
        h=client.get('/health').raise_for_status().json()
        mode=h.get('effective_retrieval_mode')
        if h.get('data_mode')!='mock' or h.get('llm_enabled') or h.get('retrieval_degraded') or mode not in ('lexical','hybrid') or h.get('retrieval_mode')!=mode:
            raise SystemExit('Expected healthy mock instance with LLM disabled')
        def request(case):
            label,q,status,pid=case
            t=time.perf_counter_ns()
            try:
                r=client.post('/chat',json={'message':q,'allowed_branch_ids':['BR03'],'branch_id':'BR03','customer_type':'umum'})
                data=r.json(); facts=data.get('facts') or {}; trace=data.get('retrieval_trace') or {}
                ok=r.status_code==200 and data.get('status')==status and data.get('data_mode')=='mock'
                if pid: ok=ok and facts.get('product_id')==pid
                else: ok=ok and not facts
                if label in ('unknown','oos'): ok=ok and not data.get('candidates')
                if label in ('fusion','ambiguous'): ok=ok and bool(data.get('candidates'))
                ok=ok and not trace.get('dense_search_failed')
                return dict(case=label,http_status=r.status_code,status=data.get('status'),passed=bool(ok),dense_added=trace.get('dense_added',0),latency_ms=(time.perf_counter_ns()-t)/1e6)
            except Exception as exc:
                return dict(case=label,http_status=0,status=type(exc).__name__,passed=False,dense_added=0,latency_ms=(time.perf_counter_ns()-t)/1e6)
        for case in CASES:
            warm=request(case)
            if not warm['passed']: raise SystemExit(f'Warmup failed: {warm}')
        for concurrency in (1,2,4):
            workload=CASES*10
            start=time.perf_counter_ns()
            with ThreadPoolExecutor(max_workers=concurrency) as pool:
                batch=list(pool.map(request,workload))
            duration=(time.perf_counter_ns()-start)/1e9
            for row in batch: rows.append(dict(mode=mode,concurrency=concurrency,**row))
            latency=[r['latency_ms'] for r in batch]
            metrics.append(dict(mode=mode,concurrency=concurrency,n=len(batch),passed=sum(r['passed'] for r in batch),
                error_rate=sum(not r['passed'] for r in batch)/len(batch),requests_per_second=len(batch)/duration,
                p50_ms=float(np.percentile(latency,50)),p95_ms=float(np.percentile(latency,95)),p99_ms=float(np.percentile(latency,99))))
            print(json.dumps(metrics[-1]),flush=True)
        final_health=client.get('/health').raise_for_status().json()
        if final_health.get('retrieval_degraded') or final_health.get('effective_retrieval_mode')!=mode:
            raise SystemExit('Service degraded during benchmark')
    for name,data in [(f'api_latency_{mode}_predictions.csv',rows),(f'api_latency_{mode}_metrics.csv',metrics)]:
        with (out/name).open('w',newline='',encoding='utf-8') as f:
            w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
    zeros=sum(r['latency_ms']<=0 for r in rows)
    print('Nonpositive latency samples:',zeros)
    (out/f'api_latency_{mode}_clock.json').write_text(json.dumps(dict(implementation=clock.implementation,resolution_seconds=clock.resolution,nonpositive_samples=zeros,initial_health=h,final_health=final_health),indent=2))
    if not all(r['passed'] for r in rows): raise SystemExit(1)
if __name__=='__main__': main()
