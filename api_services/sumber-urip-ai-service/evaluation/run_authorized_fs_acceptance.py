"""Authorized read-only FS acceptance, loopback AI, no Gemini, redacted evidence."""
import os, sys, json, re
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlsplit
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.provider import BackendAPIProvider

def main():
    if os.environ.get('FS_ACCEPTANCE_APPROVED')!='true':
        raise SystemExit('Explicit FS/team approval required')
    ai=os.environ.get('AI_BASE_URL','http://127.0.0.1:8004').rstrip('/')
    u=urlsplit(ai)
    if u.scheme!='http' or u.hostname!='127.0.0.1' or u.port!=8004 or u.path or u.username or u.password or u.query or u.fragment:
        raise SystemExit('Use isolated loopback port 8004')
    fs=os.environ['FS_API_BASE_URL']; u=urlsplit(fs)
    if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment:
        raise SystemExit('Approved HTTPS FS URL required')
    pid=os.environ['TEST_PRODUCT_ID']; bid=os.environ['TEST_BRANCH_ID']; ct=os.environ['TEST_CUSTOMER_TYPE']
    branches={'BR01','BR02','BR03'}; customers={'umum','rekanan','keluarga','pemerintah'}
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,10}',pid) or bid not in branches or ct not in customers:
        raise SystemExit('Invalid approved test context')
    key=os.environ['AI_SERVICE_KEY']; fskey=os.environ['FS_API_KEY']
    if len(key)<32 or not fskey or key==fskey: raise SystemExit('Separate valid keys required')
    out=Path(__file__).parent/'fs_acceptance_local'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True,exist_ok=False)
    rows=[]
    def record(name,ok):
        rows.append({'case':name,'passed':bool(ok)})
        print(name,'PASS' if ok else 'FAIL',flush=True)
    def healthy(h):
        return h.get('status')=='ok' and h.get('data_mode')=='backend' and h.get('llm_enabled') is False and h.get('effective_retrieval_mode')=='hybrid' and h.get('dense_available') is True and not h.get('retrieval_degraded') and not h.get('catalog_refresh_failed')
    provider=None
    try:
        with httpx.Client(base_url=ai,timeout=45,trust_env=False,follow_redirects=False) as client:
            h=client.get('/health').raise_for_status().json()
            record('initial_health',healthy(h))
            if not healthy(h): raise RuntimeError('Unexpected staging configuration')
            provider=BackendAPIProvider(fs,fskey)
            cat=provider.catalog()
            active={x['product_id']:x for x in cat['products'] if x['is_active']}
            record('approved_active_catalog_product',pid in active)
            if pid not in active: raise RuntimeError('Approved ID absent')
            scope={'branch_id':bid,'allowed_branch_ids':[bid],'customer_type':ct,'allowed_customer_types':[ct]}
            headers={'X-API-Key':key}
            def post(endpoint,payload):
                r=client.post(endpoint,headers=headers,json=payload)
                return r.status_code,r.json()
            for intent,query,fetch in [
              ('tanya_harga',f'harga {pid}',lambda:provider.price(pid)),
              ('cek_stok',f'stok {pid} di {bid}',lambda:provider.stock(pid,bid,[bid])),
              ('tanya_diskon',f'diskon {pid} untuk {ct}',lambda:provider.discount(pid,ct))]:
                before=fetch()
                payload={**scope,'message':query}
                a=post('/retrieve',{**payload,'intent':intent})
                b=post('/chat',payload)
                after=fetch()
                stable=before==after
                record(intent+'_stable_reference',stable)
                source={'tanya_harga':'backend_price_api','cek_stok':'backend_stock_api','tanya_diskon':'backend_discount_api'}[intent]
                def valid(result):
                    code,d=result; f=d.get('facts') or {}
                    return code==200 and d.get('status')=='ready' and d.get('data_mode')=='backend' and d.get('generation')=='deterministic' and d.get('intent')==intent and f.get('product_id')==pid and f.get('canonical_name')==active[pid]['product_name'] and d.get('sources')==[source] and all(f.get(k)==v for k,v in before.items()) and (intent!='cek_stok' or f.get('branch_id')==bid) and (intent!='tanya_diskon' or f.get('customer_type')==ct)
                record(intent+'_facts',stable and valid(a) and valid(b) and a[1].get('facts')==b[1].get('facts'))
            rules=provider.discount_rules()
            expected=[x for x in rules['by_customer_type'] if x['customer_type']==ct]
            a=post('/chat',{**scope,'message':f'aturan diskon {ct}'})
            f=a[1].get('facts') or {}
            record('discount_rules_scope',a[0]==200 and a[1].get('data_mode')=='backend' and a[1].get('status')=='ready' and a[1].get('generation')=='deterministic' and a[1].get('sources')==['backend_discount_rules_api'] and len(expected)==1 and f.get('query_type')=='discount_rules' and f.get('by_customer_type')==expected)
            other=next(x for x in sorted(branches) if x!=bid)
            other_ct=next(x for x in sorted(customers) if x!=ct)
            payload={**scope,'message':f'stok {pid}'}
            record('missing_auth',client.post('/chat',json=payload).status_code==401)
            record('branch_scope',post('/chat',{**payload,'branch_id':other})[0]==403)
            a=post('/chat',{**scope,'message':f'diskon {pid} untuk {other_ct}'})
            record('customer_scope',a[0]==200 and a[1].get('reason')=='customer_scope_conflict' and not a[1].get('facts'))
            for name,q,confirm,status in [('unknown','harga produk xyzxyzqqq',None,'needs_clarification'),('invalid_confirmation','harga produk xyzxyzqqq',pid,'needs_clarification'),('oos','Berapa harga tiket pesawat',None,'rejected')]:
                payload={**scope,'message':q}
                if confirm: payload['confirmed_product_id']=confirm
                a=post('/chat',payload)
                record(name,a[0]==200 and a[1].get('data_mode')=='backend' and a[1].get('status')==status and not a[1].get('facts') and not a[1].get('candidates') and a[1].get('generation')=='deterministic')
            record('final_health',healthy(client.get('/health').raise_for_status().json()))
    except Exception as exc:
        print('Execution stopped:',type(exc).__name__,file=sys.stderr)
        record('execution_completed',False)
    finally:
        if provider: provider.close()
        summary={'scope':'authorized live FS read-only, loopback hybrid AI, Gemini disabled','required':16,'executed':len(rows),'passed':sum(x['passed'] for x in rows),'accepted':len(rows)==16 and all(x['passed'] for x in rows),'checks':rows,'limitations':'No raw business values, IDs, URLs or credentials saved. Exact-ID checks do not prove dense augmentation on live catalog; no website sign-off or live Gemini acceptance.'}
        (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
        print(json.dumps(summary,indent=2))
        print('Local redacted evidence:',out)
    return 0 if summary['accepted'] else 1
if __name__=='__main__': sys.exit(main())
