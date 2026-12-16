"""Candidate validation tests: pure catalog evidence, no model downloads."""
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/'runtime'
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'retriever'))
sys.path.insert(0,str(ROOT/'retriever'/'resolver'))
from chat_service import ChatService
from candidate_validation import compatible_ids, normalized_tokens
from entity_resolver import normalize

class CandidateValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bot=ChatService(ROOT)
        cls.r=cls.bot.r
    def allowed(self,q):
        e=self.r.resolver.extract(q)
        return compatible_ids(self.r,self.r.resolver.matcher.query(q,e))
    def test_conversational_noise_does_not_hide_tire_identity(self):
        for q,pid in [
            ('tolong cek ban irc 300-17 nr 25 bisa dikasih harga instansi pemerintah?','BNM-0071'),
            ('harga irc nr 65 300-18 tubetype sekarang','BNM-0084'),
            ('coba info stok rx-01 r 90/80-17 ada?','BNM-0163'),
            ('permisi, cabang jln nenas masih nyetok 120/70-14 sct-007 ga?','BNM-0141')]:
            with self.subTest(query=q):
                self.assertIn(pid,self.allowed(q))
    def test_battery_unit_spacing(self):
        self.assertEqual(normalized_tokens('12 v 45 ah',normalize),['12v','45ah'])
        self.assertIn('AKI-0007',self.allowed('mau tanya stok aki GS Astra mobil 12 V 45 Ah di sumber urip 3 berapa'))
    def test_word_boundary_repairs_and_typo_evidence(self):
        for q,pid in [
            ('harga filter udaram obil','SPC-0007'),
            ('harga roller set federa lparts','SPM-0014'),
            ('harga karet fotostep motor federal parts','SPM-0037'),
            ('harga roller set aftermarekt','SPM-0016')]:
            with self.subTest(query=q):
                self.assertIn(pid,self.allowed(q))
    def test_volume_and_type_conflicts(self):
        self.assertIn('OLI-0006',self.allowed('coba info Federal Oil Matic 1000 ml'))
        self.assertNotIn('OLI-0005',self.allowed('coba info Federal Oil Matic 1000 ml'))
        self.assertNotIn('OLI-0008',self.allowed('coba info Federal Oil Matic 1000 ml'))
        self.assertFalse(self.allowed('harga Federal Oil Matic 2 liter'))
    def test_wrong_tire_and_battery_specs(self):
        self.assertNotIn('BNM-0084',self.allowed('harga IRC NR 65 300-17 tubetype'))
        self.assertNotIn('BNM-0084',self.allowed('harga IRC NR 65 300-18 tubeless'))
        self.assertNotIn('AKI-0007',self.allowed('harga GS Astra mobil 12 V 46 Ah'))
    def test_unknown_residual_identity_and_generic(self):
        for q in ('harga Federal Oil xyzxyz','harga Zyxbrand Xyztype','harga ABC-9999',
                  'harga oli matic','harga aki','harga produk','harga Federal Oil dan Yamalube'):
            with self.subTest(query=q):
                self.assertFalse(self.allowed(q))
    def test_pelumas_category_synonym_keeps_identity(self):
        self.assertIn('OLI-0006',self.allowed('harga Federal Oil pelumas'))
        self.assertFalse(self.allowed('harga pelumas'))
    def test_validation_does_not_authorize_facts(self):
        from unittest.mock import patch
        from retrieval_service import ContextBuilder
        # Force hybrid candidate path with lexical-only degraded engine:
        # no FAISS/model required, same eligibility and confirmation policy.
        from retrieval_service import Retriever
        r=Retriever(ROOT/'retriever',hybrid=True,allow_dense_unavailable=True)
        b=ContextBuilder(r,self.bot.provider)
        q='harga Federal Oil Matic motor'
        with patch.object(self.bot.provider,'price') as price:
            result=b.build(q,'tanya_harga',branch_id='BR03',customer_type='umum')
            self.assertEqual(result['status'],'needs_clarification')
            self.assertFalse(result['facts'])
            price.assert_not_called()
