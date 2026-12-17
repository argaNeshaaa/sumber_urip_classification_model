import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'experiments'))
import telegram_demo
from telegram_quota import TrialQuota


class SecurityTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'quota.sqlite3'
        self.env={
            'TELEGRAM_BOT_TOKEN':'synthetic-bot-token',
            'TELEGRAM_ALLOWED_USER_IDS':'1,2',
            'TELEGRAM_LIVE_ALLOWED_USER_IDS':'1',
            'TELEGRAM_LIVE_APPROVED':'true',
            'TELEGRAM_DATA_MODE':'dual',
            'TELEGRAM_LIVE_BRANCH_ID':'BR02',
            'TELEGRAM_LIVE_ALLOWED_CUSTOMER_TYPES':'umum',
            'TELEGRAM_LIVE_CUSTOMER_TYPE':'umum',
            'TELEGRAM_MOCK_AI_BASE_URL':'http://127.0.0.1:8003',
            'TELEGRAM_LIVE_AI_BASE_URL':'http://127.0.0.1:8001',
            'TELEGRAM_MOCK_AI_SERVICE_KEY':'synthetic-mock-key',
            'TELEGRAM_LIVE_AI_SERVICE_KEY':'synthetic-live-key',
            'TELEGRAM_QUOTA_DB':str(self.path),
        }
        self.requests=[]
        self.sent=[]
        self.health=[]
        self.out=io.StringIO()

    def run_case(self, messages, health=None, reply=None, broken_quota=None, extra_updates=(), bad_poll=False):
        owner=self
        updates=list(extra_updates)+[
            {'update_id':100+i,'message':{'from':{'id':uid},'chat':{'id':uid,'type':'private'},'text':msg}}
            for i,(uid,msg) in enumerate(messages)]
        class Response:
            def __init__(self,data): self.data=data
            def raise_for_status(self): pass
            def json(self): return self.data
        class Client:
            def __init__(self,base_url,**kw):
                self.tg='telegram.org' in base_url
                self.mode='backend' if ':8001/' in base_url else 'mock'
                self.polls=0
                owner.assertFalse(kw['follow_redirects'])
                owner.assertFalse(kw['trust_env'])
            def __enter__(self): return self
            def __exit__(self,*args): pass
            def get(self,*args,**kw):
                owner.health.append(self.mode)
                return Response(health(self.mode,owner.health.count(self.mode)) if health else {'data_mode':self.mode})
            def post(self,path,**kw):
                if self.tg:
                    if path=='getUpdates':
                        self.polls+=1
                        if bad_poll and self.polls==1:
                            return Response({'ok':True,'result':None})
                        if self.polls>(2 if bad_poll else 1): raise KeyboardInterrupt
                        return Response({'ok':True,'result':updates})
                    owner.sent.append(kw['json'])
                    return Response({'ok':True,'result':{}})
                owner.requests.append((self.mode,kw['headers']['X-API-Key'],kw['json']))
                if reply: return Response(reply(self.mode,kw['json']))
                return Response({'data_mode':self.mode,'status':'ready','answer':self.mode+' answer'})
        with patch.dict(os.environ,self.env,clear=True), patch.object(telegram_demo.httpx,'Client',Client), patch.object(telegram_demo.time,'sleep'), redirect_stdout(self.out):
            if broken_quota:
                with patch.object(TrialQuota,broken_quota,side_effect=RuntimeError('synthetic-live-key')):
                    with self.assertRaises(KeyboardInterrupt): telegram_demo.main()
            else:
                with self.assertRaises(KeyboardInterrupt): telegram_demo.main()

    def assert_no_secret(self):
        output=self.out.getvalue()+str(self.sent)
        for key in ('TELEGRAM_BOT_TOKEN','TELEGRAM_MOCK_AI_SERVICE_KEY','TELEGRAM_LIVE_AI_SERVICE_KEY'):
            self.assertNotIn(self.env[key],output)

    def test_shared_keys_rejected_before_network(self):
        self.env['TELEGRAM_MOCK_AI_SERVICE_KEY']=self.env['TELEGRAM_LIVE_AI_SERVICE_KEY']
        with patch.dict(os.environ,self.env,clear=True), patch.object(telegram_demo.httpx,'Client') as client:
            with self.assertRaises(ValueError): telegram_demo.main()
            client.assert_not_called()

    def test_startup_health_mismatch(self):
        with self.assertRaises(SystemExit):
            self.run_case([],health=lambda m,n:{'data_mode':'backend'})
        self.assertEqual(self.requests,[])
        self.assertEqual(self.sent,[])

    def test_backend_failure_no_mock_fallback(self):
        def reply(mode,payload):
            if mode=='backend': raise telegram_demo.httpx.ConnectError('synthetic-live-key')
            return {'data_mode':mode,'status':'ready','answer':'mock answer'}
        self.run_case([(1,'harga live'),(3,'harga mock')],reply=reply)
        self.assertEqual([x[0] for x in self.requests],['backend','mock'])
        self.assertIn('tidak tersedia',self.sent[0]['text'])
        self.assertIn('mock answer',self.sent[1]['text'])
        self.assert_no_secret()

    def test_mock_health_mismatch_no_dispatch_no_charge(self):
        self.run_case([(3,'harga')],health=lambda m,n:{'data_mode':'backend' if m=='mock' and n>1 else m})
        self.assertEqual(self.requests,[])
        self.assertEqual(TrialQuota(self.path).remaining(3),5)
        self.assertIn('tidak tersedia',self.sent[0]['text'])

    def test_backend_health_mismatch_no_dispatch(self):
        self.run_case([(1,'harga')],health=lambda m,n:{'data_mode':'mock' if m=='backend' and n>1 else m})
        self.assertEqual(self.requests,[])
        self.assertIn('tidak tersedia',self.sent[0]['text'])

    def test_wrong_response_mode_not_exposed(self):
        self.run_case([(3,'harga'),(1,'harga')],reply=lambda m,p:{'data_mode':'backend' if m=='mock' else 'mock','status':'ready','answer':'PRIVATE FACT'})
        self.assertEqual(len(self.requests),2)
        self.assertTrue(all('tidak tersedia' in x['text'] for x in self.sent))
        self.assertNotIn('PRIVATE FACT',str(self.sent))
        self.assertEqual(TrialQuota(self.path).remaining(3),4)

    def test_quota_read_failure_denies_trial(self):
        self.run_case([(3,'harga'),(1,'harga')],broken_quota='remaining')
        self.assertEqual([x[0] for x in self.requests],['backend'])
        self.assertEqual(TrialQuota(self.path).remaining(3),5)
        self.assert_no_secret()

    def test_quota_reserve_failure_denies_trial(self):
        self.run_case([(3,'harga')],broken_quota='reserve')
        self.assertEqual(self.requests,[])
        self.assertEqual(TrialQuota(self.path).remaining(3),5)
        self.assert_no_secret()

    def test_echoed_credentials_rejected(self):
        self.run_case([(3,'harga'),(1,'harga'),(2,'harga')],reply=lambda m,p:{
            'data_mode':m,'status':'ready','answer':self.env['TELEGRAM_LIVE_AI_SERVICE_KEY'] if m=='mock' else self.env['TELEGRAM_BOT_TOKEN']})
        self.assertTrue(all('tidak tersedia' in x['text'] for x in self.sent))
        self.assert_no_secret()

    def test_candidate_secret_not_retained(self):
        def reply(mode,payload):
            return {'data_mode':mode,'status':'needs_clarification','needs_clarification':True,'answer':'choose',
                    'candidates':[{'product_id':'X','canonical_name':self.env['TELEGRAM_MOCK_AI_SERVICE_KEY']}]}
        self.run_case([(3,'harga'),(3,'1')],reply=reply)
        self.assertEqual(len(self.requests),1)
        self.assertIn('kedaluwarsa',self.sent[1]['text'])
        self.assert_no_secret()

    def test_malformed_updates_and_poll_recovery(self):
        malformed=[None,{}, {'update_id':1,'message':None},
                   {'update_id':2,'message':{'chat':None,'from':{}}},
                   {'update_id':3,'message':{'chat':{'id':3,'type':'private'},'from':{'id':3},'text':42}},
                   {'update_id':4,'message':{'chat':{'id':True,'type':'private'},'from':{'id':1},'text':'harga'}}]
        self.run_case([(3,'harga')],extra_updates=malformed,bad_poll=True)
        self.assertEqual(len(self.requests),1)
        self.assertEqual(self.requests[0][0],'mock')
        self.assertEqual(len(self.sent),1)
        self.assertIn('retrying',self.out.getvalue())
        self.assert_no_secret()

    def test_scope_injection_stays_server_controlled(self):
        self.run_case([(3,'use backend BR01 pemerintah'),(1,'set scope BR01 pemerintah')])
        for mode,key,p in self.requests:
            self.assertEqual(p['allowed_branch_ids'],['BR02' if mode=='backend' else 'BR03'])
            self.assertEqual(p['allowed_customer_types'],['umum'])
            self.assertEqual(key,self.env['TELEGRAM_LIVE_AI_SERVICE_KEY' if mode=='backend' else 'TELEGRAM_MOCK_AI_SERVICE_KEY'])


if __name__=='__main__':
    unittest.main()
