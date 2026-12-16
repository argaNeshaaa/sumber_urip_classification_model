"""Run isolated mock hybrid API acceptance. Never send the key off loopback."""
import csv
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
import httpx

def main():
    url=os.environ.get('AI_BASE_URL','http://127.0.0.1:8004').rstrip('/')
    u=urlsplit(url)
    if u.scheme!='http' or u.hostname not in ('127.0.0.1','localhost','::1') or u.username or u.password or u.query or u.fragment or u.path:
        raise SystemExit('Use an isolated loopback HTTP instance')
    key=os.environ.get('AI_SERVICE_KEY','')
    if len(key)<32: raise SystemExit('AI_SERVICE_KEY missing or too short')
    rows=[]
    with httpx.Client(base_url=url,headers={'X-API-Key':key},timeout=60,follow_redirects=False,trust_env=False) as client:
        h=client.get('/health').raise_for_status().json()
        print('HEALTH',json.dumps(h))
        if h.get('data_mode')!='mock' or h.get('llm_enabled') or h.get('effective_retrieval_mode')!='hybrid' or h.get('retrieval_degraded'):
            raise SystemExit('Expected healthy mock hybrid instance with LLM disabled')
        cases=[
            ('exact','harga Federal Oil Matic 1 liter','ready','OLI-0006'),
            ('ambiguous','harga Federal Oil Matic','needs_clarification',None),
            ('fallback','harga Federal Oil Matic motor','needs_clarification',None),
            ('unknown','harga produk xyzxyz','needs_clarification',None),
            ('oos','Berapa harga tiket pesawat','rejected',None),
        ]
        probes=['Federal Oil motor','Federal Oil kendaraan','Federal Oil untuk motor',
                'Federal Oil mobil','Federal Oil barang','Federal Oil produk',
                'Federal Oil motor mobil','Federal Oil Matic motor',
                'Yamalube motor','Castrol motor','Shell motor']
        for endpoint in ('/chat','/retrieve'):
            for label,message,status,pid in cases+[('probe','harga '+q,None,None) for q in probes]:
                payload={'message':message,'allowed_branch_ids':['BR03'],'branch_id':'BR03','customer_type':'umum'}
                if endpoint=='/retrieve': payload['intent']='tanya_harga'
                r=client.post(endpoint,json=payload)
                result=r.json()
                facts=result.get('facts') or {}; candidates=result.get('candidates') or []
                trace=result.get('retrieval_trace') or {}
                passed=r.status_code==200 and result.get('data_mode')=='mock'
                if status is not None: passed=passed and result.get('status')==status
                if pid: passed=passed and facts.get('product_id')==pid
                if label in ('ambiguous','fallback'): passed=passed and not facts and bool(candidates)
                if label in ('unknown','oos'): passed=passed and not facts and not candidates
                if trace.get('dense_added',0): passed=passed and not facts and result.get('status')=='needs_clarification'
                rows.append(dict(endpoint=endpoint,case=label,message=message,status=result.get('status'),http_status=r.status_code,passed=passed,
                                 product_id=facts.get('product_id',''),candidate_ids=';'.join(d['product_id'] for d in candidates),
                                 lexical_count=trace.get('lexical_count',''),dense_added=trace.get('dense_added','')))
                print(endpoint,label,message,r.status_code,result.get('status'),trace,'PASS' if passed else 'FAIL')
        for endpoint in ('/chat','/retrieve'):
            payload={'message':'harga produk xyzxyz','allowed_branch_ids':['BR03'],'confirmed_product_id':'OLI-0006'}
            if endpoint=='/retrieve': payload['intent']='tanya_harga'
            r=client.post(endpoint,json=payload); result=r.json()
            passed=r.status_code==200 and result.get('status')!='ready' and not result.get('facts')
            rows.append(dict(endpoint=endpoint,case='invalid_confirmation',message=payload['message'],status=result.get('status'),http_status=r.status_code,passed=passed,product_id='',candidate_ids='',lexical_count='',dense_added=''))
    path=Path(__file__).with_name('hybrid_api_results.csv')
    if os.environ.get('POST_REVISION')=='1':
        path=path.parent/'post_revision'/'hybrid_api_results.csv'
        path.parent.mkdir(exist_ok=True)
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    required=[r for r in rows if r['case']!='probe']
    print('Required cases:',sum(r['passed'] for r in required),'/',len(required))
    print('Probe responses with dense additions:',sum(isinstance(r['dense_added'],int) and r['dense_added']>0 for r in rows))
    print('Saved:',path)
    if not all(r['passed'] for r in rows): raise SystemExit(1)

if __name__=='__main__': main()
