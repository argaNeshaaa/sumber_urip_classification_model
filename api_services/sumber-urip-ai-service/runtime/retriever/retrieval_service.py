from pathlib import Path
import json, sys, re
import pandas as pd
import numpy as np
import joblib
from scipy.sparse import load_npz

class Retriever:
    def __init__(self, path, catalog=None):
        self.path=Path(path)
        self.config=json.loads((self.path/'config.json').read_text())
        sys.path.insert(0,str(self.path/'resolver'))
        from entity_resolver import EntityResolver, normalize
        self.normalize=normalize
        self.resolver=EntityResolver(self.path/'resolver',catalog=catalog)
        if catalog is not None:
            from catalog_service import build_lexical
            self.docs=catalog
            self.by_id={d['product_id']:d for d in self.docs}
            self.vectorizer,self.lex=build_lexical(self.docs,self.normalize)
            self.dense=False
            return
        self.docs=json.loads((self.path/'documents.json').read_text())
        self.by_id={d['product_id']:d for d in self.docs}
        self.vectorizer=joblib.load(self.path/'tfidf.joblib')
        self.lex=load_npz(self.path/'lexical.npz')
        self.dense=self.config['dense_enabled']
        if self.dense:
            import faiss
            from sentence_transformers import SentenceTransformer
            self.encoder=SentenceTransformer(self.config['embedding_model'],device='cpu')
            self.index=faiss.read_index(str(self.path/'products.faiss'))
            assert self.index.ntotal==len(self.docs)
    def scores(self, queries, method):
        q=[self.normalize(t) for t in queries]
        if method=='lexical': return (self.vectorizer.transform(q)@self.lex.T).toarray()
        if method!='dense' or not self.dense: raise ValueError('Dense index unavailable')
        v=np.ascontiguousarray(self.encoder.encode(q,batch_size=32,normalize_embeddings=True,show_progress_bar=False),dtype=np.float32)
        scores,ids=self.index.search(v,len(self.docs))
        result=np.empty_like(scores)
        np.put_along_axis(result,ids,scores,axis=1)
        return result
    def search(self, query, k=5, method=None, category=None, brand=None, candidate_ids=None,min_score=None):
        if not self.docs: return []
        method=method or 'lexical'
        scores=self.scores([query],method)[0]
        allowed=set(candidate_ids) if candidate_ids is not None else None
        ids=[i for i,d in enumerate(self.docs) if (allowed is None or d['product_id'] in allowed) and (category is None or d['category']==category) and (brand is None or d['brand']==brand)]
        if min_score is not None: ids=[i for i in ids if float(scores[i])>=min_score]
        ids=sorted(ids,key=lambda i:(-float(scores[i]),self.docs[i]['product_id']))[:max(0,k)]
        return [{**self.docs[i],'score':float(scores[i]),'method':method} for i in ids]

class MockProvider:
    # Demo only. Ganti dengan provider API FS yang berotorisasi, tanpa fallback CSV.
    mode='mock'
    def __init__(self,path):
        p=Path(path)
        self.products=pd.read_csv(p/'mock_products.csv').set_index('product_id')
        self.inventory=pd.read_csv(p/'mock_inventory.csv').set_index(['product_id','branch_id'])
        self.rules=pd.read_csv(p/'mock_discount_rules.csv').set_index('customer_type')
        self.limits=pd.read_csv(p/'mock_discount_limits.csv').set_index('category')
    def price(self,pid):
        r=self.products.loc[pid]
        return {'selling_price':int(r.selling_price),'currency':'IDR','source':'mock_products.csv','data_source':str(r.data_source)}
    def stock(self,pid,bid,allowed_branch_ids=None):
        if self.products.loc[pid].category=='Jasa servis': return {'status':'not_applicable','source':'mock_inventory.csv'}
        if (pid,bid) not in self.inventory.index: return {'status':'unavailable','source':'mock_inventory.csv'}
        r=self.inventory.loc[(pid,bid)]
        return {'status':'available_data','stock_qty':int(r.stock_qty),'as_of_date':str(r.as_of_date),'source':'mock_inventory.csv'}
    def discount(self,pid,customer):
        p=self.products.loc[pid]; r=self.rules.loc[customer]; lim=self.limits.loc[p.category]
        cap=float(p.discount_percentage)
        if not float(lim.batas_standar_min_pct)<=cap<=float(lim.batas_standar_maks_pct):
            return {'status':'rule_conflict','source':'mock_discount_limits.csv'}
        return {'status':'simulation_only','mode':str(r.mode_diskon),'product_cap_pct':cap,'default_pct_of_cap':float(r.default_pct_dari_batas),'maximum_pct_of_cap':float(r.maks_pct_dari_batas),'default_discount_pct':cap*float(r.default_pct_dari_batas)/100,'maximum_discount_pct':cap*float(r.maks_pct_dari_batas)/100,'rule_status':str(r.status_aturan),'source':'mock_discount_rules.csv + mock_discount_limits.csv'}

class ContextBuilder:
    def __init__(self,retriever,provider): self.r=retriever; self.p=provider
    def build(self, message, intent, branch_id=None, customer_type=None, confirmed_product_id=None,allowed_branch_ids=None):
        # Intent dan domain gate disediakan Notebook 5; lainnya tidak diteruskan otomatis.
        result={'intent':intent,'data_mode':self.p.mode,'status':'needs_clarification','facts':{},'sources':[]}
        if intent not in {'tanya_harga','tanya_diskon','cek_stok'}:
            return {**result,'status':'requires_domain_check'}
        e=self.r.resolver.extract(message); p=e['product']; b=e['branch']; c=e['customer_type']
        if confirmed_product_id is not None:
            if confirmed_product_id not in self.r.by_id: return {**result,'reason':'invalid_product_id'}
            # Nilai ini harus berasal dari pilihan pengguna tervalidasi, bukan ranking LLM.
            if p['candidate_ids'] and confirmed_product_id not in p['candidate_ids']: return {**result,'reason':'product_conflict'}
            pid=confirmed_product_id
        elif p['status']=='resolved': pid=p['id']
        else:
            if p['candidate_ids']:
                candidates=[self.r.by_id[i] for i in p['candidate_ids']]
            elif self.p.mode=='backend':
                # No arbitrary top-5 for unknown text. Low-confidence lexical matches
                # remain suggestions and cannot authorize a fact lookup.
                query=self.r.resolver.matcher.query(message,e)
                from product_matching import tokens, STOP, GENERIC
                terms=set(tokens(query))-STOP-GENERIC
                candidates=self.r.search(' '.join(sorted(terms)),k=5,min_score=.25) if terms else []
                if candidates:
                    top=candidates[0]['score']
                    candidates=[d for d in candidates if d['score']>=max(.25,top*.75)]
            else:
                candidates=self.r.search(message,k=5)
            return {**result,'reason':'product_'+p['status'],'candidates':[{k:d[k] for k in ('product_id','canonical_name','category','brand')} for d in candidates]}
        if b['status']=='ambiguous' and intent=='cek_stok': return {**result,'reason':'branch_ambiguous'}
        if c['status']=='ambiguous' and intent=='tanya_diskon': return {**result,'reason':'customer_ambiguous'}
        bid=b['id'] or branch_id; ct=c['id'] or customer_type
        if self.p.mode=='backend' and intent=='tanya_diskon':
            if customer_type is None or (c['id'] and c['id']!=customer_type):
                return {**result,'reason':'customer_scope_conflict'}
            ct=customer_type
        if intent=='cek_stok' and bid not in {'BR01','BR02','BR03'}: return {**result,'reason':'branch_required'}
        if intent=='tanya_diskon' and ct not in {'umum','rekanan','keluarga','pemerintah'}: return {**result,'reason':'customer_required'}
        d=self.r.by_id[pid]
        facts={'product_id':pid,'canonical_name':d['canonical_name'],'category':d['category'],'brand':d['brand']}
        if intent=='cek_stok':
            if allowed_branch_ids is not None and bid not in allowed_branch_ids:
                return {**result,'status':'rejected','reason':'branch_scope_conflict'}
            facts.update(branch_id=bid,**self.p.stock(pid,bid,allowed_branch_ids=allowed_branch_ids))
        elif intent=='tanya_diskon': facts.update(customer_type=ct,**self.p.discount(pid,ct))
        else: facts.update(self.p.price(pid))
        if self.p.mode=='backend':
            if self.r.normalize(facts.get('product_name',''))!=self.r.normalize(facts['canonical_name']):
                return {**result,'status':'unavailable','reason':'catalog_identity_changed'}
            facts['canonical_name']=facts['product_name']
            facts['category']=facts.get('category_name',facts['category'])
        status='ready' if facts.get('status') not in {'not_applicable','unavailable','rule_conflict'} else facts['status']
        return {**result,'status':status,'facts':facts,'sources':[facts['source']],'notice':'Data sintetis/snapshot untuk demo; bukan data operasional aktual.' if self.p.mode=='mock' else None}
