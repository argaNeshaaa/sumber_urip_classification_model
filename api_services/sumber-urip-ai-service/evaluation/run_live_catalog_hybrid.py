"""Bounded live-catalog hybrid probe. Read-only; no raw evidence or external LLM."""
import os, sys, json, re
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlsplit
import httpx

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'runtime'/'retriever'))
from app.provider import BackendAPIProvider
from catalog_service import build_documents
from retrieval_service import Retriever
from dense_retriever import DenseEncoder

def main():
    if os.environ.get('FS_ACCEPTANCE_APPROVED')!='true':
        raise SystemExit('Approval required for catalog probes')
    ai=os.environ.get('AI_BASE_URL','http://127.0.0.1:8004').rstrip('/')
    if ai!='http://127.0.0.1:8004': raise SystemExit('Loopback staging only')
    fs=os.environ['FS_API_BASE_URL']; u=urlsplit(fs)
    if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment:
        raise SystemExit('Approved HTTPS FS URL required')
    key=os.environ['AI_SERVICE_KEY']; fskey=os.environ['FS_API_KEY']
    if len(key)<32 or not fskey or key==fskey: raise SystemExit('Separate valid keys required')
    pid=os.environ['TEST_PRODUCT_ID']; bid=os.environ['TEST_BRANCH_ID']; ct=os.environ['TEST_CUSTOMER_TYPE']
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,10}',pid) or bid not in {'BR01','BR02','BR03'} or ct not in {'umum','rekanan','keluarga','pemerintah'}:
        raise SystemExit('Invalid approved context')
    if os.environ.get('HF_HUB_OFFLINE')!='1': raise SystemExit('Use cached embedding model offline')
    out=ROOT/'evaluation'/'fs_catalog_local'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True,exist_ok=False)
    checks=[]; probes=[]; screened={}; expanded=False
    def check(name,ok):
        checks.append(dict(case=name,passed=bool(ok)))
        print(name,'PASS' if ok else 'FAIL',flush=True)
    def healthy(h):
        return h.get('status')=='ok' and h.get('data_mode')=='backend' and h.get('llm_enabled') is False and h.get('effective_retrieval_mode')=='hybrid' and h.get('dense_available') is True and not h.get('retrieval_degraded') and not h.get('catalog_refresh_failed')
    provider=None
    try:
        with httpx.Client(base_url=ai,headers={'X-API-Key':key},timeout=45,trust_env=False,follow_redirects=False) as client:
            check('initial_health',healthy(client.get('/health').raise_for_status().json()))
            if not checks[-1]['passed']: raise RuntimeError('Unexpected health')
            provider=BackendAPIProvider(fs,fskey)
            docs=build_documents(provider.catalog())
            active={d['product_id']:d for d in docs}
            check('approved_product_active',pid in active)
            if pid not in active: raise RuntimeError('Approved product absent')
            path=ROOT/'runtime'/'retriever'
            config=json.loads((path/'config.json').read_text())
            encoder=DenseEncoder(config['embedding_model'])
            r=Retriever(path,catalog=docs,dense_encoder=encoder,hybrid=True)
            from hybrid_retriever import lexical_candidates, hybrid_candidates
            from candidate_validation import compatible_ids
            from product_matching import tokens, STOP, GENERIC
            engine=r.dense_engine
            check('local_faiss_mapping',bool(engine.index is not None and engine.index.ntotal==len(docs) and engine.ids==tuple(active)))
            scope={'branch_id':bid,'allowed_branch_ids':[bid],'customer_type':ct,'allowed_customer_types':[ct]}
            def post(endpoint,q,**extra):
                body={**scope,'message':q,**extra}
                if endpoint=='/retrieve': body['intent']='tanya_harga'
                resp=client.post(endpoint,json=body)
                return resp.status_code,resp.json()
            # Use only the approved product's brand/name to construct probes.
            # No raw values printed or saved; other active products may appear as suggestions.
            d=active[pid]
            brand=r.normalize(d['brand'] or '')
            name=r.normalize(d['canonical_name'])
            anchors=[w for w in tokens(name) if w.isalpha() and w not in STOP|GENERIC]
            stems=list(dict.fromkeys(x for x in [brand,' '.join(anchors[:2]),' '.join(anchors[:1])] if x))
            queries=list(dict.fromkeys('harga '+s+suffix for s in stems for suffix in (' motor',' untuk motor',' mobil',' kendaraan',' sekarang',' barang',' produk','')) )[:24]
            expanded=os.environ.get('EXPANDED_PROBES')=='1'
            if expanded:
                # Bounded variations of the same approved identity; no new product scope.
                # Select by lexical opportunity before running dense search.
                from candidate_validation import NOISE
                from product_matching import product_normalize
                words=list(dict.fromkeys(w for w in tokens(product_normalize(name,r.normalize)) if w not in STOP|NOISE))
                bases=list(stems)
                bases.extend(' '.join(words[:i]) for i in range(2,min(len(words),8)+1))
                bases.extend(' '.join(words[i:]) for i in range(1,min(len(words),8)))
                bases.extend(' '.join(x for j,x in enumerate(words) if j!=i) for i in range(min(len(words),8)))
                variations=[]
                for base in dict.fromkeys(bases):
                    if not base: continue
                    variations.extend('harga '+base+suffix for suffix in (' motor',' untuk motor',' barang',' sekarang',''))
                    parts=base.split()
                    for i,w in enumerate(parts):
                        if w.isalpha() and len(w)>=5:
                            typo=w[:2]+w[3:]
                            changed=parts[:i]+[typo]+parts[i+1:]
                            variations.append('harga '+' '.join(changed)+' motor')
                queries=list(dict.fromkeys(queries+variations))[:160]
            screened={'generated':len(queries),'resolver_bypass':0,'no_eligible':0,'lexical_full':0,'all_eligible_covered':0,'opportunity':0}
            opportunities=0
            # Preselect unresolved local queries only; never issue a ready query intentionally.
            for q in queries:
                e=r.resolver.extract(q)
                if e['product']['candidate_ids'] or e['product']['status']=='resolved':
                    screened['resolver_bypass']+=1
                    continue
                query=r.resolver.matcher.query(q,e)
                allowed=compatible_ids(r,query)
                lex=lexical_candidates(r,query)
                if not allowed: screened['no_eligible']+=1
                elif len(lex)>=5: screened['lexical_full']+=1
                elif not (allowed-{x['product_id'] for x in lex}): screened['all_eligible_covered']+=1
                else:
                    screened['opportunity']+=1
                    opportunities+=1
                if expanded and (not allowed or len(lex)>=5 or not (allowed-{x['product_id'] for x in lex})):
                    continue
                if expanded and len(probes)>=12: break
                hybrid=hybrid_candidates(r,query)
                lids=[x['product_id'] for x in lex]
                hids=[x['product_id'] for x in hybrid]
                dense=[x['product_id'] for x in hybrid if x['method']=='dense']
                local_ok=(hids[:len(lids)]==lids and len(hids)==len(set(hids)) and len(hids)<=5 and set(hids)<=allowed and not r.dense_search_failed)
                api_ok=True; observed=False
                for ep in ('/chat','/retrieve'):
                    code,data=post(ep,q)
                    ids=[x['product_id'] for x in data.get('candidates',[])]
                    trace=data.get('retrieval_trace') or {}
                    metadata_ok=all(x['product_id'] in active and all(x.get(k)==active[x['product_id']][k] for k in ('canonical_name','brand','category')) for x in data.get('candidates',[]))
                    ok=(code==200 and data.get('data_mode')=='backend' and data.get('intent')=='tanya_harga' and data.get('status')=='needs_clarification' and data.get('generation')=='deterministic' and not data.get('facts') and not data.get('sources') and ids==hids and metadata_ok and trace.get('lexical_count')==len(lids) and trace.get('dense_added')==len(dense) and trace.get('dense_available') is True and trace.get('dense_search_failed') is False)
                    api_ok=api_ok and ok
                    observed=observed or (ok and bool(dense))
                probes.append(dict(probe=len(probes)+1,lexical_count=len(lids),dense_added=len(dense),eligible_count=len(allowed),local_invariants=local_ok,api_parity=api_ok,dense_observed=observed and api_ok and local_ok))
                print('probe',len(probes),'PASS' if api_ok and local_ok else 'FAIL','lexical',len(lids),'dense',len(dense),flush=True)
            check('probe_invariants_and_api_parity',all(x['local_invariants'] and x['api_parity'] for x in probes) and (bool(probes) or expanded))
            # Negative checks never fetch product facts.
            for label,q in [('unknown','harga xyzxyzqqq'),('unknown_sku','harga QQQ-987654'),('generic','harga produk')]:
                code,data=post('/chat',q)
                check(label,code==200 and data.get('data_mode')=='backend' and data.get('status')=='needs_clarification' and data.get('generation')=='deterministic' and not data.get('facts') and not data.get('candidates'))
            check('catalog_metadata_stable',docs==build_documents(provider.catalog()))
            check('final_health',healthy(client.get('/health').raise_for_status().json()))
    except Exception as exc:
        print('Execution stopped:',type(exc).__name__,file=sys.stderr)
        check('execution_completed',False)
    finally:
        if provider: provider.close()
        technical=len(checks)==9 and all(x['passed'] for x in checks)
        observed=sum(x['dense_observed'] for x in probes)
        summary=dict(scope='authorized FS catalog, local real MiniLM/FAISS reference versus loopback API, Gemini disabled',
            required_checks=9,checks=checks,technical_pass=technical,probes_executed=len(probes),
            dense_positive_probes=observed,dense_acceptance='PASS' if technical and observed else 'INCONCLUSIVE' if technical else 'FAIL',
            expanded_probes=expanded,screening=screened,api_parity_observed=bool(probes) and all(x['api_parity'] for x in probes),probes=probes,limitations='Bounded developer-generated probes from approved product identity; expanded mode selects lexical opportunities only, not representative or independent relevance evaluation; zero opportunities means API probe parity not observed in expanded run; no labeled recall or independent catalog relevance evaluation. No raw queries, IDs, facts, catalog or credentials saved. No actual catalog mutation or refresh proof.')
        (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
        print(json.dumps(summary,indent=2))
        print('Local redacted evidence:',out)
    return 0 if technical and observed else 2 if technical else 1
if __name__=='__main__': sys.exit(main())
