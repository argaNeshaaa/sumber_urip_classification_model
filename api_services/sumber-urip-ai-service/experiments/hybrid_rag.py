"""Staging demonstration of opt-in hybrid routing; mock facts only."""
import argparse
import json
import logging
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]/'runtime'
sys.path.insert(0,str(ROOT))
from chat_service import ChatService

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('messages',nargs='*')
    args=parser.parse_args()
    logging.basicConfig(level=logging.INFO,format='%(levelname)s %(message)s')
    bot=ChatService(ROOT,hybrid=True)
    from hybrid_retriever import hybrid_candidates
    messages=args.messages or ['harga Federal Oil Matic 1 liter','harga Federal Oil Matic',
        'harga Federal Oil Matic motor','harga Fedral Oil Matic 1 liter',
        'harga produk xyzxyz','Berapa harga tiket pesawat']
    rows=[]
    for message in messages:
        entities=bot.r.resolver.extract(message)
        query=bot.r.resolver.matcher.query(message,entities)
        result=bot.chat(message,branch_id='BR03',customer_type='umum',allowed_branch_ids=['BR03'],use_llm=False)
        rows.append(dict(message=message,product_resolution=entities['product']['status'],chat=result))
    # Explicit candidate probe is a separate diagnostic, not a chat response.
    query='Federal Oil Matic motor'
    probe=hybrid_candidates(bot.r,query)
    print(json.dumps(dict(data_mode='mock',chat_mode='hybrid',results=rows,
        diagnostic_probe=dict(query=query,candidates=[{k:d[k] for k in ('product_id','canonical_name','score','method')} for d in probe])),
        ensure_ascii=False,indent=2))
if __name__=='__main__':
    main()
