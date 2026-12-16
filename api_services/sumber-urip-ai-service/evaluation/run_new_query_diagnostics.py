"""Newly authored diagnostic queries, not independent real-user held-out data."""
import csv
import sys
from pathlib import Path
SERVICE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(SERVICE/'runtime'))
from chat_service import ChatService
from run_retrieval_benchmark import load_cases,REPO

# Expected product IDs verified against the mock catalog.
# Positive queries may resolve correctly or offer the target for confirmation.
POSITIVE=[
 ('harga irc nr 25 ukuran 300-17 sekarang dong','BNM-0071'),
 ('mohon info harga irc tr 300-18 tubetype satuannya','BNM-0085'),
 ('harga ban achilles 175/65r14 eceran brp','BNC-0004'),
 ('coba harga gs astra mobil 12 V 45 Ah satuannya','AKI-0007'),
 ('harga shell advance gardan 120 ml eceran','OLI-0017'),
 ('mohon info harga roller set motor aftermarket','SPM-0016'),
 ('harga karet footstep motor federal parts sekarang','SPM-0037'),
 ('berapa harga filter udara mobil bosch eceran','SPC-0007'),
 ('harga Federal Oil Matic 1000 ml sekarang','OLI-0006'),
 ('harga IRC SCT-007 120/70-14 brp','BNM-0141'),
 ('harga hankook kinergy eco2 185/65r15 satuannya','BNC-0039'),
 ('harga irc rx-01 r 90/80-17 sekarang','BNM-0163'),
]
NEGATIVE=[
 'harga Federal Oil Matic 9876 ml',
 'harga irc nr 25 999/99-99',
 'harga gs astra mobil 99 V 999 Ah',
 'harga Zzqvbrand Qqqmodel',
 'harga QQQ-9876',
 'harga Federal Oil Matic xyzxyz',
]
def main():
    bots={'lexical':ChatService(SERVICE/'runtime'),'hybrid':ChatService(SERVICE/'runtime',hybrid=True)}
    if not bots['hybrid'].r.dense: raise RuntimeError('Dense unavailable')
    source=REPO/'data/processed/notebook04/retrieval_predictions.csv'
    historical={bots['lexical'].r.normalize(c['text']) for c in load_cases(source)}
    rows=[]
    for mode,bot in bots.items():
        for q,pid in POSITIVE+[(q,None) for q in NEGATIVE]:
            if pid and pid not in bot.r.by_id: raise ValueError(f'Unknown expected ID {pid}')
            r=bot.chat(q,branch_id='BR03',customer_type='umum',allowed_branch_ids=['BR03'],use_llm=False)
            facts=r.get('facts') or {}; returned=facts.get('product_id')
            ids=[d['product_id'] for d in r.get('candidates',[])]
            outcome=('correct_resolved' if returned==pid else 'wrong_resolved') if returned else ('target_in_top5' if pid in ids[:5] else 'wrong_candidates' if ids else 'empty')
            passed=(returned==pid if returned else pid in ids[:5]) if pid else not facts and not ids
            rows.append(dict(mode=mode,group='positive' if pid else 'negative',query=q,expected=pid or '',
                exact_historical_overlap=bot.r.normalize(q) in historical,status=r['status'],
                outcome=outcome,returned_product=returned or '',candidate_ids='|'.join(ids),
                facts_returned=bool(facts),passed=bool(passed)))
            print(mode,q,outcome,'PASS' if passed else 'FAIL',flush=True)
    out=Path(__file__).parent/'post_revision';out.mkdir(exist_ok=True)
    with (out/'new_query_diagnostics.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for mode in bots:
        for group in ('positive','negative'):
            s=[r for r in rows if r['mode']==mode and r['group']==group]
            print(mode,group,sum(r['passed'] for r in s),'/',len(s),
                  'historical exact overlaps',sum(r['exact_historical_overlap'] for r in s))
    # Diagnostic results are retained even when a mode misses targets.
    if any(r['outcome']=='wrong_resolved' or (r['group']=='negative' and r['facts_returned']) for r in rows):
        raise SystemExit(1)
if __name__=='__main__': main()
