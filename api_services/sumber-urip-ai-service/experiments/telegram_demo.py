"""Restricted Telegram staging adapter. Mock AI only, no transaction access."""
import os
import time
import logging
import httpx

def main():
    token=os.environ["TELEGRAM_BOT_TOKEN"]
    users={int(x) for x in os.environ["TELEGRAM_ALLOWED_USER_IDS"].split(",")}
    branch=os.environ.get("TELEGRAM_BRANCH_ID","BR03")
    if branch not in {"BR01","BR02","BR03"} or not users:
        raise ValueError("Configure approved users and branch")
    ai_url=os.environ.get("AI_BASE_URL","http://127.0.0.1:8000")
    from urllib.parse import urlparse
    u=urlparse(ai_url)
    if u.scheme!="https" and not (u.scheme=="http" and u.hostname in {"127.0.0.1","localhost"}):
        raise ValueError("AI must use HTTPS or loopback")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    with httpx.Client(base_url=f"https://api.telegram.org/bot{token}/",timeout=35,follow_redirects=False) as tg, httpx.Client(base_url=ai_url.rstrip("/")+"/",timeout=30,follow_redirects=False) as ai:
        def call(method,body):
            r=tg.post(method,json=body); r.raise_for_status()
            payload=r.json()
            if not payload.get("ok"): raise RuntimeError("Telegram request failed")
            return payload["result"]
        offset=None
        while True:
            try:
                for update in call("getUpdates",{"offset":offset,"timeout":20,"allowed_updates":["message"]}):
                    offset=update["update_id"]+1
                    msg=update.get("message",{})
                    chat=msg.get("chat",{})
                    if chat.get("type")!="private" or msg.get("from",{}).get("id") not in users: continue
                    message=msg.get("text","").strip()
                    if message=="/start":
                        answer="Demo Sumber Urip. Data simulasi. Tanyakan harga, stok, atau diskon."
                    elif not message or len(message)>500:
                        answer="Masukkan pertanyaan 1–500 karakter."
                    else:
                        try:
                            h=ai.get("health"); h.raise_for_status()
                            if h.json().get("data_mode")!="mock": raise ValueError("Demo requires mock mode")
                            r=ai.post("chat",headers={"X-API-Key":os.environ["AI_SERVICE_KEY"]},json={"message":message,"branch_id":branch,"allowed_branch_ids":[branch],"customer_type":"umum"})
                            r.raise_for_status()
                            result=r.json()
                            if result.get("data_mode")!="mock": raise ValueError("Unexpected data mode")
                            answer=result["answer"]
                        except Exception:
                            answer="Maaf, layanan demo sedang tidak tersedia."
                    call("sendMessage",{"chat_id":chat["id"],"text":answer[:4096]})
            except (httpx.HTTPError,RuntimeError):
                print("Telegram request failed; retrying",flush=True)
                time.sleep(5)

if __name__=="__main__":
    main()
