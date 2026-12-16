"""Conservative hybrid routing tests; deterministic search fixtures, no model downloads."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock
import importlib.util
import numpy as np

ROOT=Path(__file__).resolve().parents[1]/'runtime'
sys.path.insert(0,str(ROOT/'retriever'))
sys.path.insert(0,str(ROOT/'retriever'/'resolver'))
sys.path.insert(0,str(ROOT))
from hybrid_retriever import compatible_ids, hybrid_candidates, dense_product_query
from entity_resolver import normalize

def doc(pid,name,brand='Federal Oil'):
    return dict(product_id=pid,canonical_name=name,brand=brand,category='Oli',subcategory='',size_spec='')

class Fixture:
    normalize=staticmethod(normalize)
    dense=True
    def __init__(self):
        self.docs=[doc('A','Federal Oil Matic 1 L'),doc('B','Federal Oil Matic 1 L Plus'),
                   doc('C','Federal Oil Gardan 120 ml'),doc('D','Federal Oil Matic 0.8 L')]
        self.calls=[]
    def search(self,query,k,method,candidate_ids,min_score):
        self.calls.append(method)
        scores={'lexical':{'A':.8,'B':.3},'dense':{'C':.99,'D':.95,'B':.9,'A':.7}}[method]
        return [{**d,'score':scores[d['product_id']],'method':method}
                for d in sorted(self.docs,key=lambda d:-scores.get(d['product_id'],0))
                if d['product_id'] in candidate_ids and scores.get(d['product_id'],0)>=min_score][:k]

class HybridTests(unittest.TestCase):
    def test_dense_query_preserves_type_volume_and_order(self):
        self.assertEqual(dense_product_query('harga Federal Oil Matic motor 1 liter',normalize),'federal oil matic 1000ml')
        self.assertEqual(dense_product_query('harga Federal Oil mobil',normalize),'federal oil mobil')
        self.assertEqual(dense_product_query('harga Federal Oil motor mobil',normalize),'federal oil motor mobil')
    def test_dense_preprocessing_does_not_relax_eligibility(self):
        r=Fixture()
        search=r.search
        def capture(query,**kwargs):
            if kwargs['method']=='dense':
                self.assertEqual(query,'federal oil matic 1000ml')
                self.assertEqual(kwargs['candidate_ids'],{'A','B'})
            return search(query,**kwargs)
        r.search=capture
        self.assertEqual([d['product_id'] for d in hybrid_candidates(r,'harga Federal Oil Matic motor 1 liter')],['A','B'])
    def test_volume_and_type_constraints(self):
        self.assertEqual(compatible_ids(Fixture(),'Federal Oil Matic 1000 ml'),{'A','B'})
    def test_unknown_and_generic_no_candidates(self):
        for query in ('xyzxyz','oli matic','Federal Oil Matic 2 L','Federal Oil dan Yamalube'):
            with self.subTest(query=query):
                r=Fixture()
                self.assertEqual(hybrid_candidates(r,query),[])
                self.assertEqual(r.calls,[])
    def test_lexical_priority_dense_addition_and_dedup(self):
        r=Fixture()
        result=hybrid_candidates(r,'Federal Oil Matic 1 liter')
        self.assertEqual([(d['product_id'],d['method']) for d in result],[('A','lexical'),('B','dense')])
        self.assertEqual(r.calls,['lexical','dense'])
    def test_dense_failure_preserves_lexical(self):
        r=Fixture()
        search=r.search
        def fail(*args,**kwargs):
            if kwargs['method']=='dense':
                raise RuntimeError('test')
            return search(*args,**kwargs)
        r.search=fail
        with self.assertLogs('uvicorn.error',level='WARNING'):
            self.assertEqual([d['product_id'] for d in hybrid_candidates(r,'Federal Oil Matic 1 L')],['A'])
    def test_typo_with_identity_anchor(self):
        self.assertEqual(compatible_ids(Fixture(),'Fedral Oil Matic 1 L'),{'A','B'})

@unittest.skipUnless(importlib.util.find_spec('faiss'),'Optional faiss-cpu not installed')
class HybridChatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from chat_service import ChatService
        class Encoder:
            threads=2
            def encode(self,texts):
                return np.tile(np.array([[1.,0.]],dtype=np.float32),(len(texts),1))
        cls.bot=ChatService(ROOT,dense_encoder=Encoder(),hybrid=True)
    def test_exact_resolution_bypasses_dense(self):
        from unittest.mock import patch
        with patch.object(self.bot.r.dense_engine,'scores',side_effect=AssertionError('dense must not run')):
            r=self.bot.chat('harga OLI-0006')
        self.assertEqual(r['facts']['product_id'],'OLI-0006')
    def test_unknown_never_fetches_facts(self):
        from unittest.mock import patch
        with patch.object(self.bot.provider,'price',side_effect=AssertionError('no fact lookup')):
            r=self.bot.chat('harga produk xyzxyz')
        self.assertFalse(r['facts'])
        self.assertFalse(r['candidates'])
    def test_arbitrary_confirmation_rejected(self):
        r=self.bot.chat('harga produk xyzxyz',confirmed_product_id='OLI-0006')
        self.assertNotEqual(r['status'],'ready')
        self.assertFalse(r['facts'])
    def test_ambiguous_variants_preserved(self):
        r=self.bot.chat('harga Federal Oil Matic')
        self.assertEqual(r['status'],'needs_clarification')
        self.assertEqual({d['product_id'] for d in r['candidates']},{'OLI-0005','OLI-0006'})
    def test_guardrails_precede_dense(self):
        from unittest.mock import patch
        with patch.object(self.bot.r.dense_engine,'scores',side_effect=AssertionError('dense must not run')):
            r=self.bot.chat('Berapa harga tiket pesawat')
        self.assertEqual(r['status'],'rejected')
