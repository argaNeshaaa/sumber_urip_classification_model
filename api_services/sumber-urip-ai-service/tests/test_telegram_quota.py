import os
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments"))
from telegram_quota import TrialQuota
import telegram_demo

class TrialQuotaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "quota.sqlite3"
        self.quota = TrialQuota(self.path)

    def test_five_and_restart(self):
        for i in range(5):
            self.assertEqual(self.quota.reserve(1,i), (True,4-i))
        self.assertEqual(TrialQuota(self.path).reserve(1,6),(False,0))
        self.assertEqual(self.quota.remaining(2),5)

    def test_duplicate(self):
        self.assertEqual(self.quota.reserve(1,10),(True,4))
        self.assertEqual(self.quota.reserve(1,10),(False,-2))
        self.assertEqual(self.quota.remaining(1),4)

    def test_concurrent_reservations(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(lambda i:self.quota.reserve(1,i),range(20)))
        self.assertEqual(sum(ok for ok,_ in results),5)

    def test_global_limit(self):
        for uid in range(1,21):
            for i in range(5):
                self.assertTrue(self.quota.reserve(uid,i)[0])
        self.assertEqual(self.quota.reserve(21,0),(False,-1))
        self.assertEqual(self.quota.remaining(21),5)

    def test_adapter_trial_and_allowlist(self):
        self.run_adapter("mock", expected=11)

    def test_backend_denies_unknown(self):
        self.run_adapter("backend", expected=6)

    def run_adapter(self, mode, expected):
        sent, requests = [], []
        updates=[]
        def add(uid, text, chat_type="private"):
            updates.append({"update_id":len(updates)+100,"message":{"from":{"id":uid},"chat":{"id":uid,"type":chat_type},"text":text}})
        add(2,"/start")
        add(2,"/help")
        for _ in range(5): add(2,"harga oli")
        add(2,"/reset")
        add(2,"harga oli")
        add(3,"harga oli","group")
        for _ in range(6): add(1,"harga oli")
        class Response:
            def __init__(self,data): self.data=data
            def raise_for_status(self): pass
            def json(self): return self.data
        class Client:
            def __init__(self,base_url,**kw):
                self.telegram="telegram.org" in base_url
                self.polled=False
            def __enter__(self): return self
            def __exit__(self,*args): pass
            def get(self,*args,**kw): return Response({"data_mode":mode})
            def post(self,path,**kw):
                if self.telegram:
                    if path=="getUpdates":
                        if self.polled: raise KeyboardInterrupt
                        self.polled=True
                        return Response({"ok":True,"result":updates})
                    sent.append(kw["json"])
                    return Response({"ok":True,"result":{}})
                requests.append(kw["json"])
                return Response({"data_mode":mode,"answer":"Demo answer","status":"ready"})
        env={"TELEGRAM_BOT_TOKEN":"test","TELEGRAM_ALLOWED_USER_IDS":"1","AI_SERVICE_KEY":"test","TELEGRAM_DATA_MODE":mode,"TELEGRAM_LIVE_APPROVED":"true","TELEGRAM_QUOTA_DB":str(self.path)}
        with patch.dict(os.environ,env,clear=True), patch.object(telegram_demo.httpx,"Client",Client):
            with self.assertRaises(KeyboardInterrupt): telegram_demo.main()
        self.assertEqual(len(requests),expected)
        self.assertFalse(any(x["chat_id"]==3 for x in sent))
        if mode=="mock":
            self.assertEqual(self.quota.remaining(2),0)
            self.assertTrue(any("seluruh 5 pesan gratis" in x["text"] for x in sent))
            self.assertTrue(any("0/5" in x["text"] for x in sent))
        else:
            self.assertFalse(any(x["chat_id"]==2 for x in sent))
            self.assertEqual(self.quota.remaining(2),5)
        self.assertEqual(self.quota.remaining(1),5)

if __name__=="__main__":
    unittest.main()
