"""Dense engine tests use real FAISS and a deterministic fake encoder (no downloads)."""
import importlib.util
import sys
import unittest
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1] / 'runtime' / 'retriever'
sys.path.insert(0, str(ROOT))
from dense_retriever import DenseIndex
from retrieval_service import Retriever

class Encoder:
    threads = 2
    def encode(self, texts):
        return np.array([[1., 0.] if 'alpha' in t else [0., 1.] for t in texts], dtype=np.float32)

def doc(pid, name):
    return dict(product_id=pid, canonical_name=name, category='Oli', brand='Test',
                subcategory='', size_spec='')

@unittest.skipUnless(importlib.util.find_spec('faiss'), 'Optional faiss-cpu not installed')
class DenseTests(unittest.TestCase):
    def test_scores_follow_document_order(self):
        engine = DenseIndex([doc('B','beta'),doc('A','alpha')], str.lower, Encoder())
        np.testing.assert_allclose(engine.scores(['ALPHA','beta']), [[0,1],[1,0]])
        self.assertEqual(engine.ids, ('B','A'))

    def test_empty_snapshot(self):
        engine = DenseIndex([], str.lower, Encoder())
        self.assertEqual(engine.scores(['alpha']).shape, (1,0))

    def test_duplicate_ids(self):
        with self.assertRaises(ValueError):
            DenseIndex([doc('A','alpha'),doc('A','beta')], str.lower, Encoder())

    def test_invalid_vectors(self):
        class Broken:
            def encode(self, texts):
                return np.full((len(texts),2), np.nan)
        with self.assertRaises(ValueError):
            DenseIndex([doc('A','alpha')], str.lower, Broken())

    def test_zero_vectors(self):
        class Broken:
            def encode(self, texts):
                return np.zeros((len(texts),2))
        with self.assertRaises(ValueError):
            DenseIndex([doc('A','alpha')], str.lower, Broken())

    def test_retriever_mock_and_backend_snapshot(self):
        encoder = Encoder()
        mock = Retriever(ROOT, dense_encoder=encoder)
        self.assertEqual(len(mock.dense_engine.ids),446)
        self.assertEqual(mock.dense_engine.ids,tuple(d['product_id'] for d in mock.docs))
        self.assertEqual(mock.search('OLI-0001',k=1)[0]['method'],'lexical')
        live = Retriever(ROOT,catalog=[doc('OLI-9001','alpha'),doc('OLI-9002','beta')],dense_encoder=encoder)
        self.assertEqual(live.search('alpha',k=1,method='dense')[0]['product_id'],'OLI-9001')
        self.assertEqual(live.search('alpha',k=1,method='dense',candidate_ids=['OLI-9002'])[0]['product_id'],'OLI-9002')
        self.assertIs(live.dense_engine.encoder,mock.dense_engine.encoder)

    def test_query_dimension_mismatch(self):
        class Changing:
            def encode(self, texts):
                return np.ones((len(texts),3 if texts == ['query'] else 2))
        engine = DenseIndex([doc('A','alpha')],str.lower,Changing())
        with self.assertRaises(ValueError):
            engine.scores(['query'])

class LexicalDefaultTests(unittest.TestCase):
    def test_dense_disabled_by_default(self):
        r=Retriever(ROOT)
        self.assertFalse(r.dense)
        with self.assertRaises(ValueError):
            r.search('alpha',method='dense')
