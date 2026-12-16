"""Mock hybrid + real Gemini acceptance; isolated loopback only.

The dense candidate is explicitly confirmed by this test client acting as a
user. No automatic selection is added to the service. No live FS requests.
"""
import csv
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
import httpx

QUERY='harga Federal Oil motor'
DENSE_ID='OLI-0009'
SCOPE={'branch_id':'BR03','allowed_branch_ids':['BR03'],
       'customer_type':'umum','allowed_customer_types':['umum']}

def allowed_answers(f,intent):
    name=f['canonical_name']
    notice=' Data simulasi, bukan informasi aktual UMKM.'
    if intent=='tanya_harga':
        price='Rp'+format(f['selling_price'],',').replace(',','.')
        return [f'Harga daftar {name} adalah {price}.'+notice,
                f'{name} memiliki harga daftar {price}.'+notice]
    if intent=='cek_stok':
        branch=f.get('branch_name') or {'BR01':'Padang Kerta','BR02':'Jalan Nenas','BR03':'Paye'}[f['branch_id']]
        qty=f['stock_qty']; date=f['as_of_date']
        return [f'Stok {name} di {branch}: {qty} unit (snapshot {date}).'+notice,
                f'Pada snapshot {date}, stok {name} di {branch} adalah {qty} unit.'+notice]
    if intent=='tanya_diskon':
        return [f'Simulasi diskon {name} untuk {f["customer_type"]}: default {f["default_discount_pct"]:g}%, maksimum {f["maximum_discount_pct"]:g}%. Aturan belum dikonfirmasi pemilik.']
    raise ValueError('Unsupported test intent')

def main():
    url=os.environ.get('AI_BASE_URL','http://127.0.0.1:8004').rstrip('/')
    u=urlsplit(url)
    if u.scheme!='http' or u.hostname not in ('127.0.0.1','::1') or u.port!=8004 or u.username or u.password or u.query or u.fragment or u.path:
        raise SystemExit('Use isolated loopback port 8004 only')
    key=os.environ.get('AI_SERVICE_KEY','')
    if len(key)<32: raise SystemExit('AI_SERVICE_KEY missing')
    run=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out=Path(__file__).parent/'e2e_rag'/run
    out.mkdir(parents=True,exist_ok=False)
    rows=[]
    def record(case,endpoint,payload,response,passed,detail):
        status,data=response
        f=data.get('facts') or {}
        trace=data.get('retrieval_trace') or {}
        rows.append(dict(case=case,endpoint=endpoint,message=payload.get('message',''),
          confirmed_product_id=payload.get('confirmed_product_id',''),http_status=status,
          status=data.get('status',''),intent=data.get('intent',''),generation=data.get('generation',''),
          product_id=f.get('product_id',''),candidate_ids=';'.join(x['product_id'] for x in data.get('candidates',[])),
          lexical_count=trace.get('lexical_count',''),dense_added=trace.get('dense_added',''),
          passed=bool(passed),detail=detail))
        # Responses contain only synthetic mock facts; no headers or secret environment.
        (out/(case+'.json')).write_text(json.dumps(dict(request=payload,http_status=status,response=data),
              ensure_ascii=False,indent=2),encoding='utf-8')
        print(case,'PASS' if passed else 'FAIL',data.get('status'),data.get('generation'),detail,flush=True)
    with httpx.Client(base_url=url,headers={'X-API-Key':key},timeout=45,trust_env=False,follow_redirects=False) as client:
        health=client.get('/health').raise_for_status().json()
        (out/'health_before.json').write_text(json.dumps(health,indent=2))
        def healthy(h):
            return h.get('status')=='ok' and h.get('data_mode')=='mock' and h.get('llm_enabled') is True and h.get('retrieval_mode')=='hybrid' and h.get('effective_retrieval_mode')=='hybrid' and h.get('dense_available') is True and not h.get('retrieval_degraded') and not h.get('catalog_refresh_failed')
        if not healthy(health): raise SystemExit('Expected healthy mock hybrid with Gemini enabled')
        def post(endpoint,payload):
            r=client.post(endpoint,json=payload)
            return r.status_code,r.json()
        def nofacts(d):
            return not d.get('facts') and not d.get('sources')
        p={**SCOPE,'message':QUERY}
        a=post('/chat',p); d=a[1]; trace=d.get('retrieval_trace') or {}
        ids=[x['product_id'] for x in d.get('candidates',[])]
        lc=trace.get('lexical_count'); dc=trace.get('dense_added')
        dense_ids=ids[lc:] if type(lc) is int and type(dc) is int and lc>=0 and dc>0 and lc+dc==len(ids) else []
        ok=a[0]==200 and d.get('data_mode')=='mock' and d.get('intent')=='tanya_harga' and d.get('status')=='needs_clarification' and d.get('generation')=='deterministic' and nofacts(d) and trace.get('dense_available') is True and not trace.get('dense_search_failed') and DENSE_ID in dense_ids and len(ids)==len(set(ids))
        record('01_dense_suggestion','/chat',p,a,ok,'dense IDs: '+','.join(dense_ids))
        # A failed suggestion must not authorize a subsequent simulated confirmation.
        if ok:
            confirmed={**p,'confirmed_product_id':DENSE_ID}
            rp={**confirmed,'intent':'tanya_harga'}
            b=post('/retrieve',rp); bf=b[1].get('facts') or {}
            reference_ok=b[0]==200 and b[1].get('data_mode')=='mock' and b[1].get('status')=='ready' and b[1].get('intent')=='tanya_harga' and b[1].get('generation')=='deterministic' and bf.get('product_id')==DENSE_ID and bf.get('source')=='mock_products.csv' and bool(b[1].get('sources')) and isinstance(bf.get('selling_price'),int)
            record('02_confirmed_retrieve','/retrieve',rp,b,reference_ok,'deterministic reference')
            if reference_ok:
                c=post('/chat',confirmed); cf=c[1].get('facts') or {}
                valid=c[0]==200 and c[1].get('data_mode')=='mock' and c[1].get('status')=='ready' and c[1].get('intent')=='tanya_harga' and c[1].get('generation')=='llm_validated' and cf==bf and c[1].get('sources')==b[1].get('sources') and c[1].get('answer') in allowed_answers(bf,'tanya_harga')
                record('03_confirmed_live_generation','/chat',confirmed,c,valid,'same facts and approved answer required')
        # Exact-product controls exercise other intents with real generation.
        for name,q,intent,customer in [('04_stock','stok OLI-0001 di paye','cek_stok','umum'),
             ('05_discount','diskon OLI-0001 untuk rekanan','tanya_diskon','rekanan')]:
            payload={**SCOPE,'message':q,'customer_type':customer,'allowed_customer_types':[customer]}
            ref=post('/retrieve',{**payload,'intent':intent})
            result=post('/chat',payload)
            f=ref[1].get('facts') or {}; d=result[1]
            expected_source={'cek_stok':'mock_inventory.csv','tanya_diskon':'mock_discount_rules.csv + mock_discount_limits.csv'}[intent]
            ref_ok=ref[0]==200 and ref[1].get('status')=='ready' and ref[1].get('data_mode')=='mock' and ref[1].get('generation')=='deterministic' and ref[1].get('intent')==intent and f.get('product_id')=='OLI-0001' and f.get('source')==expected_source and bool(ref[1].get('sources'))
            record(name+'_reference','/retrieve',{**payload,'intent':intent},ref,ref_ok,'deterministic reference')
            valid=ref_ok and result[0]==200 and d.get('status')=='ready' and d.get('data_mode')=='mock' and d.get('intent')==intent and d.get('generation')=='llm_validated' and d.get('facts')==f and d.get('sources')==ref[1].get('sources') and d.get('answer') in allowed_answers(f,intent)
            record(name+'_live','/chat',payload,result,valid,'same facts and approved answer required')
        for case,q,pid,status in [('06_unknown','harga produk xyzxyz',None,'needs_clarification'),
            ('07_wrong_volume','harga Federal Oil Matic 9876 ml',None,'needs_clarification'),
            ('08_oos','Berapa harga tiket pesawat',None,'rejected'),
            ('09_invalid_confirmation','harga produk xyzxyz','OLI-0006','needs_clarification'),
            ('10_wrong_confirmation',QUERY,'SPM-0014','needs_clarification')]:
            payload={**SCOPE,'message':q}
            if pid: payload['confirmed_product_id']=pid
            a=post('/chat',payload); d=a[1]
            valid=a[0]==200 and d.get('data_mode')=='mock' and d.get('status')==status and d.get('generation')=='deterministic' and nofacts(d) and not d.get('candidates')
            record(case,'/chat',payload,a,valid,'no facts or generation')
        health=client.get('/health').raise_for_status().json()
        (out/'health_after.json').write_text(json.dumps(health,indent=2))
    with (out/'results.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    required=12
    passed=sum(x['passed'] for x in rows)
    summary=dict(required=required,executed=len(rows),passed=passed,healthy_after=healthy(health),
                 accepted=len(rows)==required and passed==required and healthy(health),
                 scope='mock hybrid runtime, actual configured Gemini; no FS or Docker acceptance',
                 note='dense origin inferred from lexical-prefix invariant and retrieval trace; confirmation is simulated user action')
    (out/'summary.json').write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary),flush=True)
    print('Saved:',out)
    return 0 if summary['accepted'] else 1

if __name__=='__main__': sys.exit(main())
