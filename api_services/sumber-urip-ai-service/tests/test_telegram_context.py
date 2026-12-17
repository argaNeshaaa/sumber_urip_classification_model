import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'experiments'))
from telegram_context import ConversationContext
from telegram_quota import TrialQuota
import telegram_demo


def state(uid=1, mode='mock', branch='BR03'):
    return uid, mode, branch, ('umum',), 'umum'


def clarify(*ids):
    return {'status':'needs_clarification','needs_clarification':True,
            'candidates':[{'product_id':i,'canonical_name':i} for i in ids]}


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.now = 100
        self.ctx = ConversationContext(clock=lambda: self.now)
        self.a = state()
        self.ctx.activate(self.a)

    def seed(self, key, product='MOCK-1'):
        self.ctx.activate(key)
        self.ctx.remember(key,'harga oli',None,clarify(product),'choose')

    def test_user_isolation(self):
        self.seed(self.a)
        b = state(2)
        self.ctx.activate(b)
        self.assertEqual(self.ctx.history(b), [])
        self.assertIsNotNone(self.ctx.select(b,'1')[2])
        self.assertEqual(self.ctx.select(self.a,'1'), ('harga oli','MOCK-1',None))

    def test_data_source_change_invalidates(self):
        self.seed(self.a)
        b = state(1,'backend')
        self.ctx.activate(b)
        self.assertEqual(self.ctx.history(b), [])
        self.assertIsNotNone(self.ctx.select(b,'1')[2])
        self.ctx.activate(self.a)
        self.assertEqual(self.ctx.history(self.a), [])
        self.assertIsNotNone(self.ctx.select(self.a,'1')[2])

    def test_scope_change_invalidates(self):
        self.seed(self.a)
        b = state(1,'mock','BR02')
        self.ctx.activate(b)
        self.assertEqual(self.ctx.history(b), [])
        self.assertIsNotNone(self.ctx.select(b,'1')[2])
        self.assertEqual(self.ctx.history(self.a), [])

    def test_expiry_boundary(self):
        self.seed(self.a)
        self.now = 399
        self.assertEqual(self.ctx.select(self.a,'1')[1], 'MOCK-1')
        self.seed(self.a)
        self.now = 699
        self.assertIsNotNone(self.ctx.select(self.a,'1')[2])

    def test_invalid_and_single_use(self):
        self.seed(self.a)
        for n in ('0','2','6','01'):
            self.assertIsNotNone(self.ctx.select(self.a,n)[2])
        self.assertEqual(self.ctx.select(self.a,'1')[1], 'MOCK-1')
        self.assertIsNotNone(self.ctx.select(self.a,'1')[2])

    def test_new_question_invalidates_candidate(self):
        self.seed(self.a)
        self.assertEqual(self.ctx.select(self.a,'stok oli'),('stok oli',None,None))
        self.assertIsNotNone(self.ctx.select(self.a,'1')[2])

    def test_history_bound_and_copy(self):
        for i in range(6):
            self.ctx.remember(self.a,str(i),None,{'status':'ready'},'answer')
        h=self.ctx.history(self.a)
        self.assertEqual(len(h),8)
        self.assertEqual(h[0]['content'],'2')
        h[0]['content']='changed'
        self.assertEqual(self.ctx.history(self.a)[0]['content'],'2')

    def test_confirmed_id_and_rejected_response(self):
        self.seed(self.a)
        original,confirmed,error=self.ctx.select(self.a,'1')
        self.ctx.remember(self.a,original,confirmed,{'status':'ready'},'answer')
        self.assertEqual(self.ctx.history(self.a)[-2]['content'],'MOCK-1')
        before=self.ctx.history(self.a)
        self.ctx.remember(self.a,'invalid',None,{'status':'rejected'},'rejected')
        self.assertEqual(self.ctx.history(self.a),before)

    def test_reset_restart_preserve_quota(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'quota.sqlite3'
            self.seed(self.a)
            TrialQuota(path).reserve(1,1)
            self.ctx.clear(self.a)
            self.assertEqual(self.ctx.history(self.a),[])
            self.assertIsNotNone(self.ctx.select(self.a,'1')[2])
            restarted=ConversationContext()
            self.assertEqual(restarted.history(self.a),[])
            self.assertEqual(TrialQuota(path).remaining(1),4)

    def test_trial_context_eviction(self):
        self.ctx.TRIAL_CONTEXT_LIMIT=2
        for uid in (2,3,4):
            key=state(uid)
            self.ctx.activate(key,trial=True)
            self.ctx.remember(key,'harga',None,clarify('P'),'choose')
        self.assertEqual(len(self.ctx.trial_states),2)
        self.assertEqual(self.ctx.history(state(2)),[])
        self.assertIsNotNone(self.ctx.select(state(2),'1')[2])
        self.assertIn(self.a,self.ctx.histories)

    def test_interleaved_adapter(self):
        with tempfile.TemporaryDirectory() as tmp:
            env={'TELEGRAM_BOT_TOKEN':'test','TELEGRAM_ALLOWED_USER_IDS':'1,2',
                 'TELEGRAM_LIVE_ALLOWED_USER_IDS':'1','TELEGRAM_LIVE_APPROVED':'true',
                 'TELEGRAM_DATA_MODE':'dual','TELEGRAM_LIVE_BRANCH_ID':'BR03',
                 'TELEGRAM_LIVE_ALLOWED_CUSTOMER_TYPES':'umum','TELEGRAM_LIVE_CUSTOMER_TYPE':'umum',
                 'TELEGRAM_MOCK_AI_BASE_URL':'http://127.0.0.1:8003',
                 'TELEGRAM_LIVE_AI_BASE_URL':'http://127.0.0.1:8001',
                 'TELEGRAM_MOCK_AI_SERVICE_KEY':'mock-key','TELEGRAM_LIVE_AI_SERVICE_KEY':'live-key',
                 'TELEGRAM_QUOTA_DB':str(Path(tmp)/'quota.sqlite3')}
            messages=[(1,'harga live'),(2,'harga mock'),(1,'1'),(2,'1'),
                      (3,'1'),(3,'harga public'),(3,'/reset'),(3,'1')]
            updates=[{'update_id':i,'message':{'from':{'id':uid},'chat':{'id':uid,'type':'private'},'text':msg}}
                     for i,(uid,msg) in enumerate(messages,1)]
            requests=[]; sent=[]
            class Response:
                def __init__(self,data): self.data=data
                def raise_for_status(self): pass
                def json(self): return self.data
            class Client:
                def __init__(self,base_url,**kw):
                    self.tg='telegram.org' in base_url
                    self.mode='backend' if ':8001/' in base_url else 'mock'
                    self.polled=False
                def __enter__(self): return self
                def __exit__(self,*args): pass
                def get(self,*args,**kw): return Response({'data_mode':self.mode})
                def post(self,path,**kw):
                    if self.tg:
                        if path=='getUpdates':
                            if self.polled: raise KeyboardInterrupt
                            self.polled=True
                            return Response({'ok':True,'result':updates})
                        sent.append(kw['json'])
                        return Response({'ok':True,'result':{}})
                    payload=kw['json']
                    requests.append((self.mode,payload))
                    if 'confirmed_product_id' in payload:
                        result={'status':'ready','answer':'confirmed '+payload['confirmed_product_id']}
                    else:
                        result=clarify('LIVE-1' if self.mode=='backend' else 'MOCK-1')
                        result['answer']='choose'
                    result['data_mode']=self.mode
                    return Response(result)
            with patch.dict(os.environ,env,clear=True),patch.object(telegram_demo.httpx,'Client',Client):
                with self.assertRaises(KeyboardInterrupt): telegram_demo.main()
            self.assertEqual([(m,p['message'],p.get('confirmed_product_id')) for m,p in requests],
                [('backend','harga live',None),('mock','harga mock',None),
                 ('backend','harga live','LIVE-1'),('mock','harga mock','MOCK-1'),
                 ('mock','harga public',None)])
            self.assertEqual(requests[1][1]['history'],[])
            self.assertEqual(requests[4][1]['history'],[])
            self.assertNotIn('MOCK-1',str(requests[2][1]['history']))
            self.assertNotIn('LIVE-1',str(requests[3][1]['history']))
            self.assertEqual(TrialQuota(env['TELEGRAM_QUOTA_DB']).remaining(3),2)
            self.assertTrue(any('kedaluwarsa' in x['text'] for x in sent if x['chat_id']==3))
            self.assertFalse(any('LIVE-1' in x['text'] for x in sent if x['chat_id']!=1))


if __name__=='__main__':
    unittest.main()
