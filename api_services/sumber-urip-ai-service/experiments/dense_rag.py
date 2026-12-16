"""Standalone dense candidate demonstration using the runtime engine (not hybrid routing)."""
import argparse
import json
import sys
import os
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"runtime"))
sys.path.insert(0,str(ROOT/"runtime"/"retriever"))
from retrieval_service import Retriever
from dense_retriever import DenseEncoder
from chat_service import ChatService, GeminiClient

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("message")
    parser.add_argument("--branch",choices=["BR01","BR02","BR03"],default="BR03")
    parser.add_argument("--customer",choices=["umum","rekanan","keluarga","pemerintah"],default="umum")
    parser.add_argument("--confirm",help="Explicit product ID selected by user")
    args=parser.parse_args()
    root=ROOT/"runtime"
    config=json.loads((root/"retriever"/"config.json").read_text())
    encoder=DenseEncoder(config["embedding_model"])
    r=Retriever(root/"retriever",dense_encoder=encoder)
    candidates=r.search(args.message,k=5,method="dense")
    key=os.environ.get("GEMINI_API_KEY")
    llm=GeminiClient(key,os.environ["GEMINI_MODEL"],timeout=12) if key else None
    bot=ChatService(root,llm=llm)
    result=bot.chat(args.message,branch_id=args.branch,customer_type=args.customer,confirmed_product_id=args.confirm,allowed_branch_ids=[args.branch])
    print(json.dumps({"dense_candidates":[{k:d[k] for k in ("product_id","canonical_name","score")} for d in candidates],"chat":result,"chat_retrieval":"lexical (independent of dense demonstration)"},ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
