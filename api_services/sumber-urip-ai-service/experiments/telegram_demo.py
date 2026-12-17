"""Read-only Telegram adapter: persistent mock trial, allowlisted backend."""
import os
import time
import logging
import re
from pathlib import Path
from telegram_quota import TrialQuota
from collections import deque
from contextlib import ExitStack
from urllib.parse import urlparse
import httpx

CUSTOMERS={'umum','rekanan','keluarga','pemerintah'}

def format_answer(result):
    answer=result['answer']
    candidates=result.get('candidates',[])[:5]
    if result.get('needs_clarification') and candidates:
        answer+='\n\nPilihan produk:'
        for i, candidate in enumerate(candidates,1):
            answer+=f"\n{i}. {candidate['canonical_name']} ({candidate['product_id']})"
        answer+='\nBalas nomor pilihan atau sebutkan nama produk lebih lengkap.'
    return answer[:4096]

def validated_url(url):
    u=urlparse(url)
    if not u.hostname or u.username or u.password or u.query or u.fragment or (u.scheme!='https' and not (u.scheme=='http' and u.hostname in {'127.0.0.1','localhost'})):
        raise ValueError('AI must use HTTPS or loopback')
    return url.rstrip('/')+'/'


def route_mode(mode, uid, users, live_users):
    """Identity is taken from Telegram, never from message content."""
    if mode=='dual':
        return 'backend' if uid in live_users else 'mock'
    if mode=='backend' and uid not in users:
        return None
    return mode


def main():
    token=os.environ['TELEGRAM_BOT_TOKEN']
    users={int(x) for x in os.environ['TELEGRAM_ALLOWED_USER_IDS'].split(',') if x.strip()}
    branch=os.environ.get('TELEGRAM_BRANCH_ID','BR03')
    mode=os.environ.get('TELEGRAM_DATA_MODE','mock')
    customers={x.strip() for x in os.environ.get('TELEGRAM_ALLOWED_CUSTOMER_TYPES','umum').split(',') if x.strip()}
    customer=os.environ.get('TELEGRAM_CUSTOMER_TYPE','umum')
    if branch not in {'BR01','BR02','BR03'} or not users or any(x<=0 for x in users):
        raise ValueError('Configure approved users and branch')
    if mode not in {'mock','backend','dual'} or not customers<=CUSTOMERS or customer not in customers:
        raise ValueError('Configure approved mode and customer scope')
    # Dual mode requires a distinct, explicitly approved live allowlist.
    live_users=set()
    if mode in {'backend','dual'} and os.environ.get('TELEGRAM_LIVE_APPROVED')!='true':
        raise ValueError('Live Telegram access requires operator approval')
    if mode=='dual':
        live_users={int(x) for x in os.environ.get('TELEGRAM_LIVE_ALLOWED_USER_IDS','').split(',') if x.strip()}
        if not live_users or not live_users<=users:
            raise ValueError('Live IDs must be a nonempty subset of approved users')
        endpoints={
            'mock': (validated_url(os.environ['TELEGRAM_MOCK_AI_BASE_URL']), os.environ['TELEGRAM_MOCK_AI_SERVICE_KEY']),
            'backend': (validated_url(os.environ['TELEGRAM_LIVE_AI_BASE_URL']), os.environ['TELEGRAM_LIVE_AI_SERVICE_KEY']),
        }
        # Require distinct loopback ports for dual deployment, not merely different URL strings.
        ports=[]
        for url,key in endpoints.values():
            u=urlparse(url)
            if u.scheme!='http' or u.hostname!='127.0.0.1' or not u.port or u.path!='/':
                raise ValueError('Dual AI endpoints must use explicit IPv4 loopback ports')
            if not key.strip():
                raise ValueError('AI service key required')
            ports.append(u.port)
        if len(set(ports))!=2:
            raise ValueError('Mock and backend endpoints must be separate')
    else:
        endpoints={mode:(validated_url(os.environ.get('AI_BASE_URL','http://127.0.0.1:8000')),os.environ['AI_SERVICE_KEY'])}
    logging.getLogger('httpx').setLevel(logging.WARNING)
    quota=TrialQuota(Path(os.environ.get('TELEGRAM_QUOTA_DB', str(Path.home()/'.local/state/sumber-urip/telegram-quota.sqlite3')))) if mode in {'mock','dual'} else None
    histories={}
    pending={}
    with ExitStack() as stack:
        tg=stack.enter_context(httpx.Client(base_url=f'https://api.telegram.org/bot{token}/',timeout=35,follow_redirects=False,trust_env=False))
        clients={name:stack.enter_context(httpx.Client(base_url=url,timeout=35,follow_redirects=False,trust_env=False)) for name,(url,key) in endpoints.items()}
        def call(method,body):
            r=tg.post(method,json=body); r.raise_for_status()
            payload=r.json()
            if not payload.get('ok'): raise RuntimeError('Telegram request failed')
            return payload['result']
        def check_mode(selected_mode):
            h=clients[selected_mode].get('health'); h.raise_for_status()
            if h.json().get('data_mode')!=selected_mode: raise ValueError('Unexpected data mode')
        try:
            for selected_mode in endpoints:
                check_mode(selected_mode)
        except Exception:
            raise SystemExit('AI service unavailable or data mode mismatch') from None
        print(f'Telegram adapter running ({mode}, {branch})',flush=True)
        offset=None
        while True:
            try:
                for update in call('getUpdates',{'offset':offset,'timeout':20,'allowed_updates':['message']}):
                    offset=update['update_id']+1
                    msg=update.get('message',{})
                    chat=msg.get('chat',{})
                    uid=msg.get('from',{}).get('id')
                    if chat.get('type')!='private' or not isinstance(uid,int) or uid<=0: continue
                    if chat.get('id')!=uid: continue
                    selected_mode=route_mode(mode,uid,users,live_users)
                    if selected_mode is None: continue
                    ai=clients[selected_mode]
                    key=endpoints[selected_mode][1]
                    state=(uid,selected_mode)
                    trial=uid not in users
                    message=msg.get('text','').strip()
                    if message in ('/start','/reset','/help'):
                        if message!='/help':
                            histories.pop(state,None); pending.pop(state,None)
                        answer=('Demo Sumber Urip. Data simulasi.' if selected_mode=='mock' else 'Asisten internal Sumber Urip. Data backend.')+' Tanyakan harga, stok, atau diskon.'
                    elif not message or len(message)>500:
                        answer='Masukkan pertanyaan 1–500 karakter.'
                    elif message.startswith('/'):
                        answer='Gunakan /start, /help, atau /reset.'
                    else:
                        if trial:
                            try:
                                # Do not consume quota when the pre-dispatch health check fails.
                                if quota.remaining(uid)>0:
                                    check_mode(selected_mode)
                                permitted,remaining=quota.reserve(uid,update['update_id'])
                            except Exception:
                                call('sendMessage',{'chat_id':chat['id'],'text':'Maaf, layanan AI sedang tidak tersedia.'}); continue
                            if not permitted:
                                histories.pop(state,None); pending.pop(state,None)
                                if remaining==0:
                                    call('sendMessage',{'chat_id':chat['id'],'text':'Anda telah menggunakan seluruh 5 pesan gratis untuk pengguna di luar allowlist. Silakan hubungi administrator.'})
                                elif remaining==-1:
                                    call('sendMessage',{'chat_id':chat['id'],'text':'Kuota demo harian sedang habis. Silakan coba besok.'})
                                continue
                        # Bound volatile trial histories independently of the persistent quota.
                        if trial and state not in histories and len(histories)>=len(users)+200:
                            oldest=next((x for x in histories if x[0] not in users),None)
                            if oldest is not None:
                                histories.pop(oldest,None); pending.pop(oldest,None)
                        histories.setdefault(state,deque(maxlen=8))
                        original=message
                        confirmed=None
                        selection=pending.pop(state,None)
                        if selection and time.monotonic()-selection[2]<=300 and re.fullmatch(r'[1-5]',message):
                            index=int(message)-1
                            if index<len(selection[1]):
                                original=selection[0]
                                confirmed=selection[1][index]['product_id']
                        try:
                            if not trial: check_mode(selected_mode)
                            payload={'message':original,'branch_id':branch,'allowed_branch_ids':[branch],
                                     'customer_type':customer,'history':list(histories[state]),
                                     'allowed_customer_types':sorted(customers)}
                            if confirmed: payload['confirmed_product_id']=confirmed
                            r=ai.post('chat',headers={'X-API-Key':key},json=payload)
                            r.raise_for_status()
                            result=r.json()
                            if result.get('data_mode')!=selected_mode: raise ValueError('Unexpected data mode')
                            answer=format_answer(result)
                            if result.get('needs_clarification') and result.get('candidates'):
                                pending[state]=(original,result['candidates'][:5],time.monotonic())
                            if result.get('status') in ('ready','needs_clarification'):
                                # Preserve explicit chosen product for later references.
                                history_text=original
                                if confirmed and result.get('status')=='ready':
                                    history_text=confirmed
                                histories[state].append({'role':'user','content':history_text})
                                histories[state].append({'role':'assistant','content':answer})
                        except Exception:
                            answer='Maaf, layanan AI sedang tidak tersedia.'
                        if trial:
                            answer=answer[:4000]+f'\n\nSisa kesempatan gratis: {remaining}/5'
                            if remaining==0:
                                histories.pop(state,None); pending.pop(state,None)
                    if trial and message in ('/start','/reset','/help'):
                        try:
                            answer+=f' Sisa kesempatan gratis: {quota.remaining(uid)}/5. /reset tidak mengembalikan kuota.'
                        except Exception:
                            answer='Maaf, layanan AI sedang tidak tersedia.'
                    call('sendMessage',{'chat_id':chat['id'],'text':answer})
            except (httpx.HTTPError,RuntimeError):
                print('Telegram request failed; retrying',flush=True)
                time.sleep(5)

if __name__=='__main__':
    main()
