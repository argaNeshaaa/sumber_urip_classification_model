"""Optional dense retrieval demonstration; no change to deployed runtime."""
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"runtime"))
sys.path.insert(0,str(ROOT/"runtime"/"retriever"))
from retrieval_service import Retriever, MockProvider
from chat_service import ChatService, GeminiClient
import os

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("message")
    parser.add_argument("--branch",choices=["BR01","BR02","BR03"],default="BR03")
    parser.add_argument("--customer",choices=["umum","rekanan","keluarga","pemerintah"],default="umum")
    parser.add_argument("--confirm",help="Explicit product ID selected by user")
    args=parser.parse_args()
    import faiss
    import numpy as np
    from sentence_transformers import SentenceTransformer
    root=ROOT/"runtime"
    key=os.environ.get("GEMINI_API_KEY")
    llm=GeminiClient(key,os.environ["GEMINI_MODEL"],timeout=12) if key else None
    bot=ChatService(root,llm=llm)
    r=bot.r
    r.encoder=SentenceTransformer(r.config["embedding_model"],device="cpu")
    texts=[r.normalize(d.get("text") or " ".join(str(d.get(k) or "") for k in ("product_id","canonical_name","category","brand"))) for d in r.docs]
    vectors=np.ascontiguousarray(r.encoder.encode(texts,normalize_embeddings=True,show_progress_bar=False),dtype=np.float32)
    r.index=faiss.IndexFlatIP(vectors.shape[1])
    r.index.add(vectors)
    r.dense=True
    original_search=r.search
    # Only candidate ranking changes; exact aliases and explicit confirmation remain authoritative.
    def dense_search(query,k=5,method=None,**kwargs):
        return original_search(query,k=k,method=method or "dense",**kwargs)
    r.search=dense_search
    candidates=original_search(args.message,k=5,method="dense")
    result=bot.chat(args.message,branch_id=args.branch,customer_type=args.customer,confirmed_product_id=args.confirm,allowed_branch_ids=[args.branch])
    print(json.dumps({"dense_candidates":[{"product_id":d["product_id"],"canonical_name":d["canonical_name"],"score":d["score"]} for d in candidates],"chat":result},ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
