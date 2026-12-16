"""Live dense confirmation acceptance. Local operator chooses an approved ID.
Discovery prints catalog-derived queries and dense IDs ONLY to local terminal.
Never paste discovery output into chat or commit it. Summary is redacted.
Gemini mode uses isolated in-process ASGI, requires separate explicit approval.
"""
import os,sys,json,re
from pathlib import Path
from datetime import datetime,timezone
from urllib.parse import urlsplit
import httpx
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'runtime'/'retriever'),str(ROOT/'runtime'/'retriever'/'resolver')]
from app.provider import BackendAPIProvider
from catalog_service import build_documents

def main():
    mode=os.environ.get('LIVE_E2E_MODE','discover')
    if mode not in ('discover','deterministic','gemini'):
        raise SystemExit('Invalid mode')
    if os.environ.get('FS_ACCEPTANCE_APPROVED')!='true' or os.environ.get('HF_HUB_OFFLINE')!='1':
        raise SystemExit('Approved catalog access and offline embeddings required')
    fs=os.environ['FS_API_BASE_URL']; u=urlsplit(fs)
    if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment:
        raise SystemExit('Approved HTTPS FS URL required')
    key=os.environ['AI_SERVICE_KEY']; fskey=os.environ['FS_API_KEY']
    if len(key)<32 or not fskey or key==fskey: raise SystemExit('Separate valid keys required')
    seed=os.environ['TEST_PRODUCT_ID']; bid=os.environ['TEST_BRANCH_ID']; ct=os.environ['TEST_CUSTOMER_TYPE']
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,10}',seed) or bid not in {'BR01','BR02','BR03'} or ct not in {'umum','rekanan','keluarga','pemerintah'}:
        raise SystemExit('Invalid approved context')
    if mode=='gemini' and (os.environ.get('FS_GEMINI_APPROVED')!='true' or not os.environ.get('GEMINI_API_KEY')):
        raise SystemExit('Separate owner/team approval and Gemini key required')
    if mode!='discover':
        selected=os.environ.get('TEST_DENSE_PRODUCT_ID','')
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,10}',selected) or os.environ.get('FS_DENSE_FACT_APPROVED')!='true':
            raise SystemExit('Explicit approval of selected dense product facts required')
        query=input('Original approved discovery query (local only): ').strip()
        if not query or len(query)>500: raise SystemExit('Invalid query')
    scope={'branch_id':bid,'allowed_branch_ids':[bid],'customer_type':ct,'allowed_customer_types':[ct]}
    headers={'X-API-Key':key}
    def healthy(h,llm=False):
        return h.get('status')=='ok' and h.get('data_mode')=='backend' and h.get('llm_enabled') is llm and h.get('effective_retrieval_mode')=='hybrid' and h.get('dense_available') is True and not h.get('retrieval_degraded') and not h.get('catalog_refresh_failed')
    def post(client,endpoint,q,**extra):
        body={**scope,'message':q,**extra}
        if endpoint=='/retrieve': body['intent']='tanya_harga'
        res=client.post(endpoint,json=body,headers=headers)
        return res.status_code,res.json()
    def suggestion(result):
        code,d=result; t=d.get('retrieval_trace') or {}
        ids=[x['product_id'] for x in d.get('candidates',[])]
        lc=t.get('lexical_count'); dc=t.get('dense_added')
        ok=(code==200 and d.get('data_mode')=='backend' and d.get('intent')=='tanya_harga' and d.get('status')=='needs_clarification' and d.get('generation')=='deterministic' and not d.get('facts') and not d.get('sources') and t.get('dense_available') is True and t.get('dense_search_failed') is False and type(lc) is int and type(dc) is int and lc>=0 and dc>0 and lc+dc==len(ids) and len(ids)==len(set(ids)) and len(ids)<=5)
        return ids[lc:] if ok else []
    provider=BackendAPIProvider(fs,fskey)
    try:
        docs=build_documents(provider.catalog())
        active={d['product_id']:d for d in docs}
        if seed not in active: raise SystemExit('Approved seed unavailable')
        if mode=='discover':
            from retrieval_service import Retriever
            from dense_retriever import DenseEncoder
            from hybrid_retriever import lexical_candidates,hybrid_candidates
            from candidate_validation import compatible_ids,NOISE
            from product_matching import tokens,STOP,GENERIC,product_normalize
            path=ROOT/'runtime'/'retriever'
            config=json.loads((path/'config.json').read_text())
            r=Retriever(path,catalog=docs,dense_encoder=DenseEncoder(config['embedding_model']),hybrid=True)
            d=active[seed]; brand=r.normalize(d['brand'] or ''); name=r.normalize(d['canonical_name'])
            anchors=[w for w in tokens(name) if w.isalpha() and w not in STOP|GENERIC]
            stems=[x for x in [brand,' '.join(anchors[:2]),' '.join(anchors[:1])] if x]
            words=list(dict.fromkeys(w for w in tokens(product_normalize(name,r.normalize)) if w not in STOP|NOISE))
            bases=stems+[' '.join(words[:i]) for i in range(2,min(len(words),8)+1)]+[' '.join(words[i:]) for i in range(1,min(len(words),8))]+[' '.join(x for j,x in enumerate(words) if j!=i) for i in range(min(len(words),8))]
            queries=['harga '+s+suffix for s in stems for suffix in (' motor',' untuk motor',' mobil',' kendaraan',' sekarang',' barang',' produk','')]
            for base in dict.fromkeys(bases):
                if not base: continue
                queries.extend('harga '+base+suffix for suffix in (' motor',' untuk motor',' barang',' sekarang',''))
                parts=base.split()
                for i,w in enumerate(parts):
                    if w.isalpha() and len(w)>=5:
                        queries.append('harga '+' '.join(parts[:i]+[w[:2]+w[3:]]+parts[i+1:])+' motor')
            found=0
            with httpx.Client(base_url='http://127.0.0.1:8004',timeout=45,trust_env=False,follow_redirects=False) as client:
                if not healthy(client.get('/health').raise_for_status().json()): raise RuntimeError('Expected healthy staging without Gemini')
                for q in list(dict.fromkeys(queries))[:160]:
                    e=r.resolver.extract(q)
                    if e['product']['candidate_ids'] or e['product']['status']=='resolved': continue
                    cleaned=r.resolver.matcher.query(q,e)
                    allowed=compatible_ids(r,cleaned); lex=lexical_candidates(r,cleaned)
                    if not allowed or len(lex)>=5 or not (allowed-{x['product_id'] for x in lex}): continue
                    dense=[x['product_id'] for x in hybrid_candidates(r,cleaned) if x['method']=='dense']
                    if not dense: continue
                    a=post(client,'/chat',q); b=post(client,'/retrieve',q)
                    if suggestion(a)!=dense or suggestion(b)!=dense: continue
                    found+=1
                    print('LOCAL ONLY — query:',q)
                    for pid in dense: print('  dense candidate:',pid,active[pid]['canonical_name'])
                    if found>=5: break
            print('Discovery opportunities:',found,'; no confirmation or intentional fact requests')
            return 0 if found else 2
        out=ROOT/'evaluation'/'fs_generation_local'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        out.mkdir(parents=True,exist_ok=False)
        checks=[]
        def check(name,ok):
            checks.append({'case':name,'passed':bool(ok)})
            print(name,'PASS' if ok else 'FAIL',flush=True)
            if not ok: raise RuntimeError('Acceptance check failed')
        def run(client):
            llm=mode=='gemini'
            check('initial_health',healthy(client.get('/health').raise_for_status().json(),llm))
            check('approved_dense_product_active',selected in active)
            a=post(client,'/chat',query); b=post(client,'/retrieve',query)
            da=suggestion(a); db=suggestion(b)
            check('dense_suggestion_no_facts',selected in da and da==db and a[1].get('candidates')==b[1].get('candidates'))
            # Confirmation is an explicit operator action, never automatic runtime selection.
            before=provider.price(selected)
            b=post(client,'/retrieve',query,confirmed_product_id=selected)
            def valid(result,generation,reference,intent,pid,source):
                code,d=result; f=d.get('facts') or {}
                return code==200 and d.get('data_mode')=='backend' and d.get('intent')==intent and d.get('status')=='ready' and d.get('generation')==generation and f.get('product_id')==pid and f.get('canonical_name')==active[pid]['canonical_name'] and d.get('sources')==[source] and all(f.get(k)==v for k,v in reference.items())
            check('confirmed_dense_reference',valid(b,'deterministic',before,'tanya_harga',selected,'backend_price_api'))
            a=post(client,'/chat',query,confirmed_product_id=selected)
            after=provider.price(selected)
            f=b[1]['facts']; price='Rp'+format(f['selling_price'],',').replace(',','.')
            name=f['canonical_name']
            answers=[f'Harga daftar {name} adalah {price}.',f'{name} memiliki harga daftar {price}.']
            check('confirmed_dense_chat',before==after and valid(a,'llm_validated' if llm else 'deterministic',before,'tanya_harga',selected,'backend_price_api') and a[1].get('facts')==f and a[1].get('answer') in answers)
            # Explicit exact-ID controls use the pre-approved seed and approved branch/customer.
            for intent,q,fetch,source in [
                ('cek_stok','stok '+seed+' di '+bid,lambda:provider.stock(seed,bid,[bid]),'backend_stock_api'),
                ('tanya_diskon','diskon '+seed+' untuk '+ct,lambda:provider.discount(seed,ct),'backend_discount_api')]:
                ref=fetch()
                payload={**scope,'message':q}
                res=client.post('/retrieve',json={**payload,'intent':intent},headers=headers)
                b=(res.status_code,res.json())
                check(intent+'_reference',valid(b,'deterministic',ref,intent,seed,source))
                res=client.post('/chat',json=payload,headers=headers); a=(res.status_code,res.json())
                f=b[1]['facts']; name=f['canonical_name']
                if intent=='cek_stok':
                    branch=f.get('branch_name') or {'BR01':'Padang Kerta','BR02':'Jalan Nenas','BR03':'Paye'}[bid]
                    qty=f['stock_qty']; date=f['as_of_date']
                    answers=[f'Stok {name} di {branch}: {qty} unit (snapshot {date}).',f'Pada snapshot {date}, stok {name} di {branch} adalah {qty} unit.']
                elif f['mode']=='inactive': answers=[f'Aturan diskon {name} sedang tidak aktif.']
                else:
                    rupiah=lambda n:'Rp'+format(n,',').replace(',','.')
                    answers=[f'Diskon {name} untuk {f["customer_type"]}: default {f["default_discount_pct"]:g}% (estimasi {rupiah(f["estimated_price_after_default_discount"])}), maksimum {f["maximum_discount_pct"]:g}% (estimasi {rupiah(f["estimated_price_after_max_discount"])}). Diskon maksimum bukan hak otomatis.']
                check(intent+'_chat',ref==fetch() and valid(a,'llm_validated' if llm else 'deterministic',ref,intent,seed,source) and a[1].get('facts')==f and a[1].get('answer') in answers)
            for label,q,pid,status in [('unknown','harga xyzxyzqqq',None,'needs_clarification'),('invalid_confirmation','harga xyzxyzqqq',selected,'needs_clarification'),('oos','harga tiket pesawat',None,'rejected')]:
                extra={'confirmed_product_id':pid} if pid else {}
                code,d=post(client,'/chat',q,**extra)
                check(label,code==200 and d.get('data_mode')=='backend' and d.get('status')==status and d.get('generation')=='deterministic' and not d.get('facts') and not d.get('sources') and not d.get('candidates'))
            check('final_health',healthy(client.get('/health').raise_for_status().json(),llm))
        try:
            if mode=='gemini':
                from app.main import create_app
                from fastapi.testclient import TestClient
                cfg={'AI_SERVICE_KEY':key,'FS_API_BASE_URL':fs,'FS_API_KEY':fskey,'DATA_MODE':'backend','RETRIEVAL_MODE':'hybrid','GEMINI_API_KEY':os.environ['GEMINI_API_KEY'],'GEMINI_MODEL':os.environ.get('GEMINI_MODEL','gemini-3.5-flash-lite')}
                with TestClient(create_app(cfg)) as client: run(client)
            else:
                with httpx.Client(base_url='http://127.0.0.1:8004',timeout=45,trust_env=False,follow_redirects=False) as client: run(client)
        except Exception as exc:
            print('Execution stopped:',type(exc).__name__,file=sys.stderr)
        required=13
        summary=dict(mode=mode,required=required,executed=len(checks),passed=sum(x['passed'] for x in checks),accepted=len(checks)==required and all(x['passed'] for x in checks),checks=checks,limitations='Explicit operator confirmation; opportunity-selected probe, no independent relevance labels. Gemini mode uses separate in-process ASGI, not website or production. No raw queries, IDs, facts, answers, URLs or credentials saved. No formal sign-off implied.')
        (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
        print(json.dumps(summary,indent=2)); print('Local redacted evidence:',out)
        return 0 if summary['accepted'] else 1
    finally: provider.close()
if __name__=='__main__': sys.exit(main())
