import sys, getpass, json, urllib.request, urllib.error, time
base=sys.argv[1].rstrip('/')
if not (base.startswith('https://') or base.startswith('http://127.0.0.1:')): raise SystemExit('Use HTTPS or local loopback')
key=getpass.getpass('AI service key: ')
def call(path,body=None,auth=True):
    headers={'Content-Type':'application/json'}
    if auth: headers['X-API-Key']=key
    req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers=headers)
    t=time.monotonic()
    try:
        with urllib.request.urlopen(req,timeout=35) as r: return r.status,json.load(r),round((time.monotonic()-t)*1000,1)
    except urllib.error.HTTPError as e: return e.code,{},round((time.monotonic()-t)*1000,1)
status,h,ms=call('/health',auth=False); assert status==200 and h['data_mode'] in ('mock','backend')
print('health',status,h,ms)
body={'message':'harga OLI-0001','allowed_branch_ids':['BR03']}
s,r,ms=call('/chat',body); assert s==200 and r['status']=='ready' and r['data_mode']==h['data_mode']; assert isinstance(r['facts']['selling_price'],int)
if h['data_mode']=='mock': assert r['facts']['selling_price']==46500
print('price',s,r['generation'],ms)
# For backend mode, manually compare facts with FS database; no fixed mock price.
s,_,ms=call('/chat',body,False); assert s==401; print('auth',s,ms)
s,_,ms=call('/chat',{'message':'stok OLI-0001 di padang kerta','allowed_branch_ids':['BR03']}); assert s==403; print('scope',s,ms)
print('Smoke tests passed')
