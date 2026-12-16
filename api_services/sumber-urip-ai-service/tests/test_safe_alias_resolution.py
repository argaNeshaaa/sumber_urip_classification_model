"""Regression for weak alias authority; no model downloads or live FS."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]/'runtime'
sys.path.insert(0,str(ROOT))
from chat_service import ChatService
from fastapi.testclient import TestClient
from app.main import create_app
from test_api import BASE, AUTH, body

CASES=[
    ('tolong cek kalau keluarga, diskon filter udaram obil berapa?','SPC-0007','SRV-0006'),
    ('diskon karet fotostep motor federal parts berapa persen','SPM-0037','ACC-0008'),
    ('tolong cek available roller set federa lparts?','SPM-0014','SRV-0015'),
    ('tolong cek harga khusus keluarga untuk roller set aftermarekt berapa','SPM-0016','SRV-0015'),
]

class SafeAliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bot=ChatService(ROOT)
    def test_historical_wrong_resolutions_no_longer_authoritative(self):
        for q,expected,wrong in CASES:
            with self.subTest(query=q):
                p=self.bot.r.resolver.extract(q)['product']
                self.assertNotEqual(p['status'],'resolved',p)
                self.assertIsNone(p['id'])
                self.assertNotIn(wrong,p['candidate_ids'])
    def test_context_builder_never_fetches_wrong_facts(self):
        from retrieval_service import ContextBuilder
        builder=ContextBuilder(self.bot.r,self.bot.provider)
        for q,expected,wrong in CASES:
            with self.subTest(query=q), patch.object(self.bot.provider,'price') as price:
                r=builder.build(q,'tanya_harga',branch_id='BR03',customer_type='umum',allowed_branch_ids=['BR03'])
                self.assertEqual(r['status'],'needs_clarification',r)
                self.assertFalse(r['facts'])
                price.assert_not_called()
    def test_explicit_sku_remains_authoritative(self):
        for pid in ('SRV-0006','ACC-0008','SRV-0015','SPM-0014'):
            with self.subTest(pid=pid):
                p=self.bot.r.resolver.extract('harga '+pid)['product']
                self.assertEqual(p['status'],'resolved',p)
                self.assertEqual(p['id'],pid)
    def test_specific_service_alias(self):
        for q,pid in [('biaya servis CVT','SRV-0015'),('biaya setrum','SRV-0005')]:
            with self.subTest(query=q):
                p=self.bot.r.resolver.extract(q)['product']
                self.assertEqual(p['status'],'resolved',p)
                self.assertEqual(p['id'],pid)
    def test_canonical_and_volume_resolution(self):
        for q,pid in [('harga Roller Set Motor Federal Parts','SPM-0014'),
                      ('harga Federal Oil Matic 1000 ml','OLI-0006')]:
            with self.subTest(query=q):
                p=self.bot.r.resolver.extract(q)['product']
                self.assertEqual(p['status'],'resolved',p)
                self.assertEqual(p['id'],pid)
    def test_weak_alias_with_unexplained_words(self):
        for q in ('harga roller merek xyzxyz','harga karet tipe xyzxyz','harga filter tipe xyzxyz'):
            with self.subTest(query=q):
                p=self.bot.r.resolver.extract(q)['product']
                self.assertNotEqual(p['status'],'resolved',p)
                self.assertIsNone(p['id'])
    def test_api_extract_and_retrieve_do_not_auto_resolve(self):
        with TestClient(create_app(BASE)) as client:
            for q,expected,wrong in CASES:
                with self.subTest(query=q):
                    e=client.post('/extract-entities',json={'message':q},headers=AUTH)
                    self.assertEqual(e.status_code,200)
                    self.assertNotEqual(e.json()['product']['status'],'resolved')
                    # /chat uses normal routing, which can request intent clarification.
                    r=client.post('/chat',json=body(q,customer_type='keluarga'),headers=AUTH)
                    self.assertEqual(r.status_code,200)
                    self.assertFalse(r.json()['facts'])
                    r=client.post('/retrieve',json=body(q,intent='tanya_harga',customer_type='keluarga'),headers=AUTH)
                    self.assertEqual(r.status_code,200)
                    self.assertFalse(r.json()['facts'])
