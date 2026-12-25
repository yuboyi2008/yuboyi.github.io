"""Apply the optional signed admin delta only after v1 CMS validation."""
from pathlib import Path
import hashlib,hmac,json,os,re,sys
import public_assets
from catalog_sync import BLOCK,PRODUCT,missing_specs,require,unique
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tests'))
from catalog_locales import protected

def payload(raw,signature,key,request):
    require(re.fullmatch('[0-9a-f-]{36}',request) and len(key)>=32,'Missing trusted sender')
    expected=hmac.new(key.encode(),(request+'.'+raw).encode(),hashlib.sha256).hexdigest()
    require(hmac.compare_digest(expected,signature),'Invalid catalog signature')
    p=json.loads(raw,object_pairs_hook=unique)
    require(set(p) in ({'base','changes'},{'base','changes','assets'}) and isinstance(p.get('assets',[]),list) and isinstance(p['changes'],list) and len(raw.encode())<=48000,'Invalid catalog fields')
    seen=set()
    for change in p['changes']:
        require(set(change)=={'id','before','after'} and change['id'] not in seen,'Unknown field or duplicate change')
        seen.add(change['id'])
        for v in [change['before'],change['after']]:
            require(re.fullmatch(r"[a-zA-Z0-9 +./&()'°₂,_-]{2,150}",v) and
                    not re.search(r'(?i)\b(?:RMB|CNY|USD|price|retail|dealer|wholesale|discount|wechat|whatsapp|tel|phone|email|cost)\b|[0-9]{7,}|https?[:/]',v),'Unsafe public title')
        require(sorted(protected.findall(change['before']))==sorted(protected.findall(change['after'])) and
                re.findall('[0-9]+',change['before'])==re.findall('[0-9]+',change['after']),'Model identity changed')
    for c in p.get('assets',[]):
        require(set(c)=={'id','before','after'},'Unknown asset fields')
        public_assets.validate(c['before'])
        public_assets.validate(c['after'])
    return p

def merge(old,guide,market,p):
    now=json.loads(BLOCK.search(guide)[1])
    source={PRODUCT.fullmatch(m['path'])[2]:m for m in now['machines']}
    require(p['base']==old['catalogSha256'],'Live catalog has changed')
    previous={m['id']:m for m in old['machines']}
    for c in p['changes']:
        k=c['id']
        require(k in previous and k in source and previous[k]['en']==source[k]['en']==c['before'],'Source mismatch')
        require(all(previous[k][f]==source[k][f] for f in ['zh','key','path','facts','digest']),'CMS conflict; refresh and review')
        market['machines'].setdefault(k,{})['en']=c['after']
        source[k]['en']=c['after']
    data=json.dumps(now,ensure_ascii=False,indent=1).replace('<',r'\u003c').replace('*/',r'*\u002f')
    return BLOCK.sub(lambda _: '/*catalog*/'+data+'/*end-catalog*/',guide)

def summary(old,new):
    a,b=({r['id']:r for r in m['machines']} for m in [old,new])
    common=a.keys()&b.keys()
    counts=[len(b.keys()-a.keys()),sum(old.get('assets',{}).get(k)!=new.get('assets',{}).get(k) or any(a[k][f]!=b[k][f] for f in ['en','zh','path','facts']) for k in common),
            sum(a[k]['digest']!=b[k]['digest'] for k in common),len(a.keys()-b.keys())]
    return '-'.join(map(str,counts))+'-'+new['catalogSha256']

if __name__=='__main__':
    old=json.loads(Path('catalog-public.json').read_bytes())
    if '--summary' in sys.argv:
        baseline=json.loads(Path('qa/before.json').read_bytes())
        print(summary(baseline,old))
    else:
        req=os.getenv('REQUEST_ID','')
        raw=os.getenv('PUBLIC_DELTA','')
        if req or raw:
            p=payload(raw,os.environ['DELTA_SIGNATURE'],os.environ['CATALOG_SIGNING_KEY'],req)
            if p['changes'] or p.get('assets'):
                f=Path('.github/market.json')
                market=json.loads(f.read_bytes(),object_pairs_hook=unique)
                g=Path('guide.js')
                guide=merge(old,g.read_text('utf8'),market,p)
                links=public_assets.apply(old,guide,p)
                if p.get('assets'):
                    public_assets.PATH.write_bytes((json.dumps(links,sort_keys=True,ensure_ascii=False,indent=2)+'\n').encode())
                if p['changes']:f.write_bytes((json.dumps(market,ensure_ascii=False,indent=2)+'\n').encode())
                g.write_bytes(guide.encode())
                Path('qa/missing-specs-report.json').write_bytes(json.dumps(missing_specs(guide),ensure_ascii=False,indent=2).encode())
        Path('qa/before.json').write_bytes(Path('catalog-public.json').read_bytes())
