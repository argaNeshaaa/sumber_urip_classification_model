"""Deterministic fusion regression tests, no model downloads."""
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/'runtime'
sys.path[:0]=[str(ROOT),str(ROOT/'retriever'),str(ROOT/'retriever'/'resolver')]
from hybrid_retriever import hybrid_candidates, lexical_candidates, _validated_lexical_view
from entity_resolver import normalize

class Fixture:
    normalize=staticmethod(normalize)
    dense=True
    dense_search_failed=False
    def __init__(self):
        self.docs=[dict(product_id=p,canonical_name=n,brand='Federal Oil',category='Oli')
            for p,n in [('A','Federal Oil Matic 1 L'),('B','Federal Oil Matic 1 L Plus'),
                        ('C','Federal Oil Matic 1 L Pro'),('D','Federal Oil Gardan 120 ml')]]
        self.calls=[]
    def search(self,query,k,method,candidate_ids,min_score):
        self.calls.append((method,query,k))
        if method=='dense':
            scores={'A':.99,'B':.98,'C':.95,'D':1.0}
        elif 'sekarang' in query:
            scores={'A':.8,'B':.3,'C':.1,'D':.99}
        else:
            scores={'A':.7,'B':.85,'C':.2,'D':.99}
        return [{**d,'method':method,'score':scores[d['product_id']]}
                for d in sorted(self.docs,key=lambda d:(-scores.get(d['product_id'],0),d['product_id']))
                if d['product_id'] in candidate_ids and scores[d['product_id']]>=min_score][:k]

Q='harga Federal Oil Matic 1 liter sekarang'
def ids(rows): return [r['product_id'] for r in rows]

class FusionTests(unittest.TestCase):
    def test_secondary_view_preserves_primary_order(self):
        r=Fixture()
        self.assertEqual(ids(lexical_candidates(r,Q)),['A','B'])
        self.assertEqual([c[0] for c in r.calls],['lexical','lexical'])
    def test_dense_appends_only_after_all_lexical(self):
        r=Fixture()
        result=hybrid_candidates(r,Q)
        self.assertEqual(ids(result),['A','B','C'])
        self.assertEqual([x['method'] for x in result],['lexical','lexical','dense'])
        self.assertEqual(r.calls[-1][2],10)
    def test_full_lexical_list_bypasses_dense(self):
        r=Fixture()
        self.assertEqual(ids(hybrid_candidates(r,Q,k=2)),['A','B'])
        self.assertFalse(any(c[0]=='dense' for c in r.calls))
    def test_incompatible_top_score_does_not_set_cutoff(self):
        r=Fixture()
        self.assertEqual(ids(_validated_lexical_view(r,'sekarang',{'A','B'},5)),['A'])
    def test_truncated_pool_backfills_eligible_ids(self):
        r=Fixture()
        r.docs=[dict(product_id=str(i),canonical_name='other',brand='',category='Oli') for i in range(25)]
        def search(query,k,method,candidate_ids,min_score):
            r.calls.append((method,query,k))
            return [{**d,'method':method,'score':.9} for d in r.docs
                    if d['product_id'] in candidate_ids][:k]
        r.search=search
        self.assertEqual(ids(_validated_lexical_view(r,'q',{'24'},5)),['24'])
        self.assertEqual(len(r.calls),2)
    def test_dense_error_returns_identical_lexical_results(self):
        r=Fixture()
        expected=lexical_candidates(r,Q)
        original=r.search
        def search(query,**kw):
            if kw['method']=='dense': raise RuntimeError('fixture')
            return original(query,**kw)
        r.search=search
        self.assertEqual(hybrid_candidates(r,Q),expected)
        self.assertTrue(r.dense_search_failed)
    def test_unknown_and_wrong_spec_never_search(self):
        for q in ('harga Federal Oil xyzxyz','harga Federal Oil Matic 2 L','harga produk'):
            with self.subTest(query=q):
                r=Fixture()
                self.assertEqual(hybrid_candidates(r,q),[])
                self.assertEqual(r.calls,[])
    def test_zero_k(self):
        r=Fixture()
        self.assertEqual(hybrid_candidates(r,Q,k=0),[])
        self.assertEqual(r.calls,[])
