import os, sys, secrets, logging, time
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Literal, Annotated
from urllib.parse import urlparse
from fastapi import FastAPI, Depends, HTTPException, Header, Request
from fastapi.security import APIKeyHeader
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field, ConfigDict, StringConstraints
from .provider import BackendAPIProvider

ROOT=Path(__file__).resolve().parents[1]
LOG=logging.getLogger('uvicorn.error')
Branch=Literal['BR01','BR02','BR03']
Customer=Literal['umum','rekanan','keluarga','pemerintah']
Intent=Literal['tanya_harga','tanya_diskon','cek_stok','lainnya']
Message=Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=500)]
class TextRequest(BaseModel):
    model_config=ConfigDict(extra='forbid')
    message: Message
class HistoryMessage(BaseModel):
    model_config=ConfigDict(extra='forbid')
    role: Literal['user','assistant']
    content: Annotated[str,StringConstraints(min_length=1,max_length=8000)]

class ChatRequest(TextRequest):
    history: list[HistoryMessage]=Field(default_factory=list,max_length=8)
    branch_id: Branch|None=None
    customer_type: Customer|None=None
    allowed_customer_types: list[Customer]|None=Field(default=None,max_length=4)
    allowed_branch_ids: list[Branch]=Field(min_length=1,max_length=3)
    confirmed_product_id: Annotated[str,StringConstraints(min_length=1,max_length=10,pattern=r'^[A-Za-z0-9_-]+$')]|None=None
class RetrieveRequest(ChatRequest):
    intent: Intent
class ChatResponse(BaseModel):
    success: bool
    intent: Intent|None=None
    confidence: float|None=None
    data_mode: Literal['mock','backend']
    status: str
    answer: str
    generation: str
    needs_clarification: bool
    sources: list[str]=Field(default_factory=list)
    candidates: list[dict]=Field(default_factory=list)
    facts: dict=Field(default_factory=dict)
    reason: str|None=None
    routing: str|None=None
    model_intent: Intent|None=None
    retrieval_trace: dict|None=None

key_header=APIKeyHeader(name='X-API-Key',auto_error=False)
def create_app(settings=None, transport=None):
    cfg=dict(os.environ if settings is None else settings)
    @asynccontextmanager
    async def lifespan(app):
        key=cfg.get('AI_SERVICE_KEY','')
        if len(key)<32: raise RuntimeError('AI_SERVICE_KEY minimal 32 karakter')
        mode=cfg.get('DATA_MODE','mock')
        if mode not in ('mock','backend'): raise RuntimeError('DATA_MODE invalid')
        retrieval_mode=cfg.get('RETRIEVAL_MODE','lexical')
        if retrieval_mode not in ('lexical','hybrid'): raise RuntimeError('RETRIEVAL_MODE invalid')
        sys.path.insert(0,str(ROOT/'runtime'))
        from chat_service import ChatService, GeminiClient
        llm=None
        if cfg.get('GEMINI_API_KEY'):
            llm=GeminiClient(cfg['GEMINI_API_KEY'],cfg.get('GEMINI_MODEL','gemini-3.5-flash-lite'),timeout=12)
        provider=None
        if mode=='backend':
            url=cfg.get('FS_API_BASE_URL',''); fskey=cfg.get('FS_API_KEY','')
            u=urlparse(url)
            if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment or not fskey: raise RuntimeError('Backend requires HTTPS FS_API_BASE_URL and FS_API_KEY')
            provider=BackendAPIProvider(url,fskey,transport)
        try:
            app.state.bot=ChatService(ROOT/'runtime',llm=llm,provider=provider,catalog_interval=int(cfg.get('CATALOG_REFRESH_INTERVAL_SECONDS','300')),hybrid=retrieval_mode=='hybrid')
            app.state.mode=mode; app.state.llm_enabled=bool(llm)
            yield
        finally:
            if provider: provider.close()
    app=FastAPI(title='Sumber Urip AI Service',version='0.7.0',lifespan=lifespan,docs_url='/docs' if cfg.get('ENABLE_DOCS','false').lower()=='true' else None,redoc_url=None,openapi_url='/openapi.json' if cfg.get('ENABLE_DOCS','false').lower()=='true' else None)
    def auth(key: str|None=Depends(key_header)):
        expected=cfg.get('AI_SERVICE_KEY','')
        if not key or not expected or not secrets.compare_digest(key.encode(),expected.encode()): raise HTTPException(401,'Unauthorized')
    @app.exception_handler(RequestValidationError)
    async def invalid(request,exc):
        return JSONResponse(status_code=422,content={'detail':'Invalid request schema'})
    @app.middleware('http')
    async def logs(request: Request, call_next):
        start=time.monotonic()
        try: response=await call_next(request)
        except Exception:
            LOG.error('request_failed method=%s',request.method)
            return JSONResponse(status_code=500,content={'detail':'Internal service error'})
        LOG.info('request method=%s status=%d elapsed_ms=%d',request.method,response.status_code,int((time.monotonic()-start)*1000))
        return response
    def check_branch(req, bot):
        allowed=set(req.allowed_branch_ids)
        # Branch aliases are static, but catalog access may fail during refresh.
        try:
            explicit=bot.r.resolver.extract(req.message)['branch']['candidate_ids']
        except Exception:
            raise HTTPException(503,'Catalog unavailable')
        if (req.branch_id and req.branch_id not in allowed) or not set(explicit)<=allowed: raise HTTPException(403,'Branch access denied')
    @app.get('/health')
    def health():
        return {'status':'ok','data_mode':app.state.mode,'llm_enabled':app.state.llm_enabled,'version':'0.7.0',**app.state.bot.retrieval_status()}
    @app.post('/predict-intent',dependencies=[Depends(auth)])
    def predict(req: TextRequest): return app.state.bot.predict(req.message)
    @app.post('/extract-entities',dependencies=[Depends(auth)])
    def entities(req: TextRequest): return app.state.bot.r.resolver.extract(req.message)
    @app.post('/retrieve',dependencies=[Depends(auth)])
    def retrieve(req: RetrieveRequest):
        # Use same routing and guards as chat; no bypass to direct data provider.
        bot=app.state.bot; check_branch(req,bot)
        result=bot.chat(req.message,req.branch_id,req.customer_type,confirmed_product_id=req.confirmed_product_id,allowed_branch_ids=req.allowed_branch_ids,history=[h.model_dump() for h in req.history],allowed_customer_types=req.allowed_customer_types,use_llm=False)
        if result['intent']!=req.intent and result['status']=='ready': raise HTTPException(422,'Intent mismatch')
        return {k:v for k,v in result.items() if k!='answer'}
    @app.post('/chat',response_model=ChatResponse,dependencies=[Depends(auth)])
    def chat(req: ChatRequest):
        bot=app.state.bot; check_branch(req,bot)
        return bot.chat(req.message,req.branch_id,req.customer_type,confirmed_product_id=req.confirmed_product_id,allowed_branch_ids=req.allowed_branch_ids,history=[h.model_dump() for h in req.history],allowed_customer_types=req.allowed_customer_types)
    return app
app=create_app()
