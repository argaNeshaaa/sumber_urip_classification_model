"""Hybrid API lifecycle tests; no network, model downloads or real FS calls."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import importlib.util
import numpy as np
import httpx
from fastapi.testclient import TestClient
from app.main import create_app
from test_api import BASE, AUTH, body

ROOT=Path(__file__).resolve().parents[1]/'runtime'
sys.path.insert(0,str(ROOT/'retriever'))
sys.path.insert(0,str(ROOT))
from catalog_service import CatalogCache

class Encoder:
    threads=2
    def encode(self,texts):
        return np.tile(np.array([[1.,0.]],dtype=np.float32),(len(texts),1))

def product(pid,name,active=True):
    return dict(product_id=pid,product_name=name,category_name='Oli',brand='Federal Oil',
                subcategory='',size_spec='',is_active=active)

class CacheTests(unittest.TestCase):
    def setUp(self):
        self.provider=Mock()
        self.provider.catalog.return_value={'products':[product('B','Beta'),product('A','Alpha')]}
        self.factory=Mock(side_effect=lambda docs:tuple(d['product_id'] for d in docs))
        self.cache=CatalogCache(self.provider,self.factory,300)
    def test_unchanged_reordered_snapshot_reused(self):
        first=self.cache.get()
        self.provider.catalog.return_value['products'].reverse()
        self.cache.expires=0
        self.assertIs(self.cache.get(),first)
        self.assertEqual(self.factory.call_count,1)
    def test_changed_and_inactive_snapshot(self):
        self.cache.get()
        self.provider.catalog.return_value={'products':[product('A','Alpha',False),product('C','Gamma')]}
        self.cache.expires=0
        self.assertEqual(self.cache.get(),('C',))
        self.assertEqual(self.factory.call_count,2)
    def test_refresh_error_never_serves_expired_snapshot(self):
        self.cache.get()
        self.cache.expires=0
        self.provider.catalog.side_effect=RuntimeError('FS unavailable')
        with self.assertRaises(RuntimeError):
            self.cache.get()
        self.assertTrue(self.cache.refresh_failed)
    def test_duplicate_catalog_rejected(self):
        self.provider.catalog.return_value={'products':[product('A','Alpha'),product('A','Beta')]}
        with self.assertRaises(ValueError):
            self.cache.get()
        self.factory.assert_not_called()
    def test_degraded_snapshot_retried(self):
        self.cache.factory=Mock(side_effect=[Mock(dense_degraded=True),Mock(dense_degraded=False)])
        self.cache.get()
        self.cache.expires=0
        self.cache.get()
        self.assertEqual(self.cache.factory.call_count,2)

class ApiLifecycleTests(unittest.TestCase):
    def test_lexical_default_health(self):
        with TestClient(create_app(BASE)) as c:
            h=c.get('/health').json()
            self.assertEqual(h['retrieval_mode'],'lexical')
            self.assertFalse(h['dense_available'])
    def test_invalid_mode(self):
        with self.assertRaisesRegex(RuntimeError,'RETRIEVAL_MODE invalid'):
            with TestClient(create_app({**BASE,'RETRIEVAL_MODE':'bad'})):
                pass
    def test_dense_startup_failure_keeps_hybrid_confirmation_rules(self):
        with patch('dense_retriever.DenseEncoder',side_effect=RuntimeError('unavailable')):
            with TestClient(create_app({**BASE,'RETRIEVAL_MODE':'hybrid'})) as c:
                h=c.get('/health').json()
                self.assertEqual(h['effective_retrieval_mode'],'lexical')
                self.assertTrue(h['retrieval_degraded'])
                r=c.post('/chat',json=body('harga produk xyzxyz',confirmed_product_id='OLI-0006'),headers=AUTH).json()
                self.assertFalse(r['facts'])
                self.assertEqual(c.post('/chat',json=body('harga OLI-0006'),headers=AUTH).json()['facts']['product_id'],'OLI-0006')

@unittest.skipUnless(importlib.util.find_spec('faiss'),'Optional faiss-cpu not installed')
class HybridApiTests(unittest.TestCase):
    def test_hybrid_chat_retrieve_and_scope(self):
        with patch('dense_retriever.DenseEncoder',return_value=Encoder()) as factory:
            with TestClient(create_app({**BASE,'RETRIEVAL_MODE':'hybrid'})) as c:
                h=c.get('/health').json()
                self.assertTrue(h['dense_available'])
                self.assertEqual(h['effective_retrieval_mode'],'hybrid')
                for endpoint,extra in [('/chat',{}),('/retrieve',{'intent':'tanya_harga'})]:
                    r=c.post(endpoint,json=body('harga Federal Oil Matic motor',**extra),headers=AUTH).json()
                    self.assertEqual(r['status'],'needs_clarification')
                    self.assertFalse(r['facts'])
                    self.assertTrue(r['candidates'])
                self.assertEqual(c.post('/chat',json=body('stok OLI-0006 di BR01'),headers=AUTH).status_code,403)
                self.assertEqual(c.post('/chat',json=body('harga OLI-0006')).status_code,401)
                factory.assert_called_once()
    def test_backend_refresh_reuses_encoder_and_fails_closed(self):
        cfg={**BASE,'RETRIEVAL_MODE':'hybrid','DATA_MODE':'backend',
             'FS_API_BASE_URL':'https://fs.example/api/v1/internal/ai/','FS_API_KEY':'test'}
        state={'products':[product('OLI-9001','Federal Oil Matic 1 L')],'fail':False}
        def dispatch(req):
            if req.url.path.endswith('/catalog'):
                if state['fail']: return httpx.Response(503)
                return httpx.Response(200,json={'products':state['products'],'total':len(state['products']),'last_updated':'2026-12-16T00:00:00Z'})
            self.fail('Unexpected facts request')
        app=create_app(cfg,httpx.MockTransport(dispatch))
        with patch('dense_retriever.DenseEncoder',return_value=Encoder()) as factory:
            with TestClient(app) as c:
                cache=app.state.bot.cache
                first=cache.snapshot
                cache.expires=0
                self.assertIs(cache.get(),first)
                state['products']=[product('OLI-9002','Federal Oil Matic 0.8 L')]
                cache.expires=0
                second=cache.get()
                self.assertEqual(second.dense_engine.ids,('OLI-9002',))
                self.assertIs(first.dense_engine.encoder,second.dense_engine.encoder)
                factory.assert_called_once()
                state['fail']=True
                cache.expires=0
                self.assertEqual(c.post('/chat',json=body('harga OLI-9002'),headers=AUTH).status_code,503)
                self.assertTrue(c.get('/health').json()['catalog_refresh_failed'])
