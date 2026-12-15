"""Optional local Ollama generation adapter, preserving approved-answer validation."""
import json
import os
import sys
from pathlib import Path
import httpx
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"runtime"))
from chat_service import ChatService, SYSTEM_PROMPT

class LocalClient:
    def __init__(self,model):
        self.model=model
    def generate(self,allowed):
        with httpx.Client(timeout=30,trust_env=False,follow_redirects=False) as client:
            r=client.post("http://127.0.0.1:11434/api/chat",json={"model":self.model,"messages":[{"role":"system","content":SYSTEM_PROMPT},{"role":"user","content":json.dumps({"allowed_answers":allowed},ensure_ascii=False)}],"stream":False,"format":"json","options":{"temperature":0}})
            r.raise_for_status()
            return json.loads(r.json()["message"]["content"])["answer"]

if __name__=="__main__":
    bot=ChatService(ROOT/"runtime",llm=LocalClient(os.environ["OLLAMA_MODEL"]))
    print(json.dumps(bot.chat("harga OLI-0001",branch_id="BR03",allowed_branch_ids=["BR03"],customer_type="umum"),ensure_ascii=False,indent=2))
