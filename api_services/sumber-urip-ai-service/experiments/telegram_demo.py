"""Read-only Telegram adapter: persistent mock trial, allowlisted backend."""
import os
import time
import logging
import re
from pathlib import Path
from telegram_quota import TrialQuota
from telegram_context import ConversationContext
from contextlib import ExitStack
from urllib.parse import urlparse
import httpx

CUSTOMERS={'umum','rekanan','keluarga','pemerintah'}
BRANCHES={'BR01','BR02','BR03'}

def parse_ids(raw):
    parts=[x.strip() for x in raw.split(',')]
    if not parts or any(not re.fullmatch(r'[1-9][0-9]{0,15}',x) for x in parts):
        raise ValueError('Configure positive numeric Telegram IDs')
    ids={int(x) for x in parts}
    if any(x>=2**52 for x in ids):
        raise ValueError('Telegram ID outside supported range')
    return ids


def validate_scope(branch, customers, customer):
    if branch not in BRANCHES or not customers or not customers<=CUSTOMERS or customer not in customers:
        raise ValueError('Configure approved branch and customer scope')
    return branch, customers, customer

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
        return 'backend' if uid in users and uid in live_users else 'mock'
    if mode=='backend' and uid not in users:
        return None
    return mode


def main():
    token=os.environ['TELEGRAM_BOT_TOKEN']
    users=parse_ids(os.environ['TELEGRAM_ALLOWED_USER_IDS'])
    branch=os.environ.get('TELEGRAM_BRANCH_ID','BR03')
    mode=os.environ.get('TELEGRAM_DATA_MODE','mock')
    customers={x.strip() for x in os.environ.get('TELEGRAM_ALLOWED_CUSTOMER_TYPES','umum').split(',') if x.strip()}
    customer=os.environ.get('TELEGRAM_CUSTOMER_TYPE','umum')
    if mode not in {'mock','backend','dual'}:
        raise ValueError('Configure approved mode')
    base_scope=validate_scope(branch,customers,customer)
    scopes={'mock':base_scope,'backend':base_scope}
    # Dual mode requires a distinct, explicitly approved live allowlist.
    live_users=set()
    if mode in {'backend','dual'} and os.environ.get('TELEGRAM_LIVE_APPROVED')!='true':
        raise ValueError('Live Telegram access requires operator approval')
    if mode=='dual':
        live_users=parse_ids(os.environ.get('TELEGRAM_LIVE_ALLOWED_USER_IDS',''))
        if not live_users or not live_users<=users:
            raise ValueError('Live IDs must be a nonempty subset of approved users')
        # No implicit inheritance of the demo scope into live access.
        live_branch=os.environ.get('TELEGRAM_LIVE_BRANCH_ID','')
        live_customers={x.strip() for x in os.environ.get('TELEGRAM_LIVE_ALLOWED_CUSTOMER_TYPES','').split(',') if x.strip()}
        live_customer=os.environ.get('TELEGRAM_LIVE_CUSTOMER_TYPE','')
        scopes['backend']=validate_scope(live_branch,live_customers,live_customer)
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
        if endpoints['mock'][1]==endpoints['backend'][1]:
            raise ValueError('Dual endpoints require distinct AI service keys')
    else:
        endpoints={mode:(validated_url(os.environ.get('AI_BASE_URL','http://127.0.0.1:8000')),os.environ['AI_SERVICE_KEY'])}
    logging.getLogger('httpx').setLevel(logging.WARNING)
    logging.getLogger('httpcore').setLevel(logging.WARNING)
    secrets_to_protect=tuple(x for x in (token, *(key for _,key in endpoints.values())) if len(x)>=8)
    # Do not expose credentials even if an upstream unexpectedly echoes them.
    def check_answer(answer):
        if not isinstance(answer,str) or not answer.strip() or any(secret in answer for secret in secrets_to_protect):
            raise ValueError('Unsafe upstream response')
    quota=TrialQuota(Path(os.environ.get('TELEGRAM_QUOTA_DB', str(Path.home()/'.local/state/sumber-urip/telegram-quota.sqlite3')))) if mode in {'mock','dual'} else None
    context=ConversationContext()
    with ExitStack() as stack:
        tg=stack.enter_context(httpx.Client(base_url=f'https://api.telegram.org/bot{token}/',timeout=35,follow_redirects=False,trust_env=False))
        clients={name:stack.enter_context(httpx.Client(base_url=url,timeout=35,follow_redirects=False,trust_env=False)) for name,(url,key) in endpoints.items()}
        def call(method,body):
            r=tg.post(method,json=body); r.raise_for_status()
            try:
                payload=r.json()
                if not isinstance(payload,dict) or payload.get('ok') is not True or 'result' not in payload:
                    raise ValueError('Invalid Telegram response')
                result=payload['result']
                if method=='getUpdates' and not isinstance(result,list):
                    raise ValueError('Invalid Telegram updates')
                return result
            except (ValueError,TypeError):
                raise RuntimeError('Telegram request failed') from None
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
                    if not isinstance(update,dict) or type(update.get('update_id')) is not int or update['update_id']<0: continue
                    offset=update['update_id']+1
                    msg=update.get('message')
                    if not isinstance(msg,dict): continue
                    chat=msg.get('chat')
                    sender=msg.get('from')
                    if not isinstance(chat,dict) or not isinstance(sender,dict): continue
                    uid=sender.get('id')
                    if chat.get('type')!='private' or type(uid) is not int or not 0<uid<2**52: continue
                    if type(chat.get('id')) is not int or chat['id']!=uid: continue
                    selected_mode=route_mode(mode,uid,users,live_users)
                    if selected_mode is None: continue
                    ai=clients[selected_mode]
                    key=endpoints[selected_mode][1]
                    selected_branch,selected_customers,selected_customer=scopes[selected_mode]
                    state=(uid,selected_mode,selected_branch,tuple(sorted(selected_customers)),selected_customer)
                    trial=uid not in users
                    raw_message=msg.get('text')
                    if raw_message is not None and not isinstance(raw_message,str): continue
                    message=(raw_message or '').strip()
                    if message=='/id':
                        answer=f'Telegram User ID Anda: {uid}. '
                        answer+=('Akses backend disetujui untuk akun ini.' if selected_mode=='backend' else 'Mode demo. Hubungi administrator untuk meminta izin akses aktual.')
                        if trial:
                            try:
                                answer+=f' Sisa kesempatan gratis: {quota.remaining(uid)}/5.'
                            except Exception:
                                answer+=' Status kuota tidak tersedia.'
                    elif message in ('/start','/reset','/help'):
                        if message!='/help':
                            context.clear(state)
                        answer=('Demo Sumber Urip. Data simulasi.' if selected_mode=='mock' else 'Asisten internal Sumber Urip. Data backend.')+' Tanyakan harga, stok, atau diskon. Gunakan /id untuk melihat ID Anda.'
                    elif not message or len(message)>500:
                        answer='Masukkan pertanyaan 1–500 karakter.'
                    elif message.startswith('/'):
                        answer='Gunakan /start, /help, /reset, atau /id.'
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
                                context.clear(state)
                                if remaining==0:
                                    call('sendMessage',{'chat_id':chat['id'],'text':'Anda telah menggunakan seluruh 5 pesan gratis untuk pengguna di luar allowlist. Silakan hubungi administrator.'})
                                elif remaining==-1:
                                    call('sendMessage',{'chat_id':chat['id'],'text':'Kuota demo harian sedang habis. Silakan coba besok.'})
                                continue
                        context.activate(state, trial)
                        original,confirmed,selection_error=context.select(state,message)
                        if selection_error:
                            answer=selection_error
                            if trial:
                                answer+=f'\n\nSisa kesempatan gratis: {remaining}/5'
                                if remaining==0: context.clear(state)
                            call('sendMessage',{'chat_id':chat['id'],'text':answer})
                            continue
                        try:
                            if not trial: check_mode(selected_mode)
                            payload={'message':original,'branch_id':selected_branch,'allowed_branch_ids':[selected_branch],
                                     'customer_type':selected_customer,'history':context.history(state),
                                     'allowed_customer_types':sorted(selected_customers)}
                            if confirmed: payload['confirmed_product_id']=confirmed
                            r=ai.post('chat',headers={'X-API-Key':key},json=payload)
                            r.raise_for_status()
                            result=r.json()
                            if result.get('data_mode')!=selected_mode: raise ValueError('Unexpected data mode')
                            answer=format_answer(result)
                            check_answer(answer)
                            # Validate the untruncated fields too, including candidate IDs kept in RAM.
                            check_answer(result['answer'])
                            for candidate in result.get('candidates',[])[:5]:
                                check_answer(candidate['product_id'])
                                check_answer(candidate['canonical_name'])
                            context.remember(state,original,confirmed,result,answer)
                        except Exception:
                            context.clear(state)
                            answer='Maaf, layanan AI sedang tidak tersedia.'
                        if trial:
                            answer=answer[:4000]+f'\n\nSisa kesempatan gratis: {remaining}/5'
                            if remaining==0:
                                context.clear(state)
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
