"""Live read-only catalog refresh + isolated fault injection with real MiniLM/FAISS.

No FS writes, no external LLM, no raw catalog or facts saved.
The in-process ASGI instance is separate from the running staging service.
"""
import copy
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
import httpx
from fastapi.testclient import TestClient

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.main import create_app
from app.provider import BackendAPIProvider

def main():
    if os.environ.get('FS_ACCEPTANCE_APPROVED')!='true' or os.environ.get('HF_HUB_OFFLINE')!='1':
        raise SystemExit('Approved read-only catalog access and offline model required')
    fs=os.environ['FS_API_BASE_URL']; u=urlsplit(fs)
    if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment:
        raise SystemExit('Approved HTTPS FS URL required')
    key=os.environ['AI_SERVICE_KEY']; fskey=os.environ['FS_API_KEY']
    if len(key)<32 or not fskey or key==fskey: raise SystemExit('Separate valid keys required')
    pid=os.environ['TEST_PRODUCT_ID']; bid=os.environ['TEST_BRANCH_ID']; ct=os.environ['TEST_CUSTOMER_TYPE']
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,10}',pid) or bid not in {'BR01','BR02','BR03'} or ct not in {'umum','rekanan','keluarga','pemerintah'}:
        raise SystemExit('Invalid approved test context')
    out=ROOT/'evaluation'/'fs_sync_local'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True,exist_ok=False)
    checks=[]; observations={}
    def check(name,ok):
        checks.append(dict(case=name,passed=bool(ok)))
        print(name,'PASS' if ok else 'FAIL',flush=True)
    provider=None
    try:
        provider=BackendAPIProvider(fs,fskey)
        # Actual GET catalog requests only, routed through the approved provider.
        # The ASGI app sees a controlled transport; no actual fact calls permitted.
        state={'mode':'live','calls':0,'blocked_fact_calls':0,'payload':None}
        def dispatch(req):
            if req.method!='GET' or not req.url.path.endswith('/catalog'):
                state['blocked_fact_calls']+=1
                return httpx.Response(503)
            state['calls']+=1
            if state['mode']=='failure': return httpx.Response(503)
            if state['mode']=='live':
                payload=provider.catalog()
            else:
                payload=copy.deepcopy(state['payload'])
            return httpx.Response(200,json=payload)
        cfg={'AI_SERVICE_KEY':key,'FS_API_BASE_URL':fs,'FS_API_KEY':fskey,
             'DATA_MODE':'backend','RETRIEVAL_MODE':'hybrid','GEMINI_API_KEY':'',
             'CATALOG_REFRESH_INTERVAL_SECONDS':'300','ENABLE_DOCS':'false'}
        app=create_app(cfg,httpx.MockTransport(dispatch))
        headers={'X-API-Key':key}
        scope={'branch_id':bid,'allowed_branch_ids':[bid],'customer_type':ct,'allowed_customer_types':[ct]}
        # No socket is bound and no production/staging process is modified.
        with TestClient(app) as client:
            from catalog_service import build_documents
            import catalog_service
            from unittest.mock import patch
            cache=app.state.bot.cache
            first=cache.snapshot
            encoder=app.state.bot.dense_encoder
            def mapping(s):
                engine=s.dense_engine
                ids=tuple(d['product_id'] for d in s.docs)
                return bool(s.dense and not s.dense_degraded and engine is not None and
                    engine.index is not None and engine.ids==ids and len(ids)==len(set(ids)) and
                    engine.index.ntotal==len(ids) and set(s.by_id)==set(ids) and s.lex.shape[0]==len(ids))
            def healthy():
                h=client.get('/health').json()
                return h.get('data_mode')=='backend' and h.get('llm_enabled') is False and h.get('effective_retrieval_mode')=='hybrid' and h.get('dense_available') is True and not h.get('retrieval_degraded') and not h.get('catalog_refresh_failed')
            check('live_startup_mapping',mapping(first) and healthy() and pid in first.by_id and state['calls']==1)
            if not checks[-1]['passed']: raise RuntimeError('Startup mapping invalid')
            # Verify timer boundary deterministically without sleeping or trusting VPS clock precision.
            deadline=cache.expires
            calls=state['calls']
            with patch.object(catalog_service,'time',wraps=catalog_service.time) as clock:
                clock.monotonic.return_value=deadline-1
                cached=cache.get()
                check('before_expiry_no_fetch',cached is first and state['calls']==calls)
                clock.monotonic.return_value=deadline
                refreshed=cache.get()
                check('expiry_triggers_live_fetch',state['calls']==calls+1 and cache.expires==deadline+300 and not cache.refresh_failed)
            check('live_refresh_mapping',mapping(refreshed) and refreshed.dense_engine.encoder is encoder)
            observations['live_refresh_snapshot_reused']=refreshed is first
            # Capture one actual validated catalog response for isolated local mutations.
            baseline=provider.catalog()
            state['mode']='local'
            state['payload']=baseline
            cache.expires=0
            base=cache.get()
            check('captured_live_catalog_mapping',mapping(base) and base.docs==build_documents(baseline) and pid in base.by_id and len(base.docs)>=2)
            if not checks[-1]['passed']: raise RuntimeError('Need approved active product and at least two active products')
            fingerprint=cache.fingerprint
            reordered=copy.deepcopy(baseline)
            reordered['products'].reverse()
            state['payload']=reordered
            cache.expires=0
            check('unchanged_reordered_snapshot_reused',cache.get() is base and cache.fingerprint==fingerprint)
            changed=copy.deepcopy(baseline)
            target=next(p for p in changed['products'] if p['product_id']==pid)
            target['product_name']+=' SyncProbeLocal'
            state['payload']=changed
            cache.expires=0
            rebuilt=cache.get()
            check('metadata_change_rebuild',rebuilt is not base and cache.fingerprint!=fingerprint and mapping(rebuilt) and rebuilt.docs==build_documents(changed) and rebuilt.dense_engine.encoder is encoder and base.docs==build_documents(baseline))
            inactive=copy.deepcopy(changed)
            next(p for p in inactive['products'] if p['product_id']==pid)['is_active']=False
            state['payload']=inactive
            cache.expires=0
            removed=cache.get()
            check('inactive_product_removed',removed is not rebuilt and mapping(removed) and pid not in removed.by_id and pid not in removed.dense_engine.ids and removed.docs==build_documents(inactive) and removed.dense_engine.encoder is encoder)
            # Explicit confirmation of removed product cannot authorize fact lookup.
            response=client.post('/chat',headers=headers,json={**scope,'message':'harga '+pid,'confirmed_product_id':pid})
            d=response.json()
            check('removed_product_confirmation_denied',response.status_code==200 and d.get('data_mode')=='backend' and d.get('status')=='needs_clarification' and not d.get('facts') and not d.get('sources') and state['blocked_fact_calls']==0)
            state['mode']='failure'
            cache.expires=0
            old=cache.snapshot
            for endpoint in ('/chat','/retrieve'):
                body={**scope,'message':'harga '+pid,'confirmed_product_id':pid}
                if endpoint=='/retrieve': body['intent']='tanya_harga'
                response=client.post(endpoint,headers=headers,json=body)
                d=response.json()
                check('refresh_failure_'+endpoint[1:],response.status_code==503 and not d.get('facts') and not d.get('candidates') and cache.snapshot is old and cache.refresh_failed)
            check('refresh_failure_health_flag',client.get('/health').json().get('catalog_refresh_failed') is True)
            state['mode']='live'
            cache.expires=0
            restored=cache.get()
            # Live product may legitimately change; compare to a new direct reference.
            final=build_documents(provider.catalog())
            check('recovery_live_mapping',mapping(restored) and restored.docs==final and restored.dense_engine.encoder is encoder and healthy())
            check('no_operational_fact_requests',state['blocked_fact_calls']==0)
            observations['catalog_transport_calls']=state['calls']
    except Exception as exc:
        print('Execution stopped:',type(exc).__name__,file=sys.stderr)
        check('execution_completed',False)
    finally:
        if provider: provider.close()
        required=14
        accepted=len(checks)==required and all(x['passed'] for x in checks)
        summary=dict(scope='read-only actual FS catalog refresh and isolated in-process ASGI fault injection; real MiniLM/FAISS; Gemini disabled',required=required,executed=len(checks),passed=sum(x['passed'] for x in checks),accepted=accepted,checks=checks,observations=observations,limitations='Expiry boundary controlled locally, not a wall-clock timing benchmark. Metadata mutation, inactive product and HTTP 503 injected only in local transport; no real FS writes or outage. No actual fact requests. Separate ASGI process, not production or existing staging server. No raw catalog, product identifiers, URLs, facts or credentials saved.')
        (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
        print(json.dumps(summary,indent=2),flush=True)
        print('Local redacted evidence:',out)
    return 0 if accepted else 1
if __name__=='__main__': sys.exit(main())
