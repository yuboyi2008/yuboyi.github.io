"""Approved cross-site links only. No internal references, customer fields or pricing."""
import json,re,unicodedata
from pathlib import Path
from catalog_sync import require,unique,digest,PRODUCT,BLOCK
KINDS={'SUPPLY':'Supplies','PART':'Parts','JIG':'Fixtures','DRIVER':'Drivers','SOFTWARE':'Software','MANUAL':'Manuals','RESULT':'Results','VIDEO':'Videos'}
PATH=Path('.github/approved-assets.json')

def validate(items):
    require(isinstance(items,list) and len(items)<=100,'Asset limit')
    refs=set()
    for a in items:
        require(set(a)=={'ref','kind','title','url','locale'} and all(isinstance(v,str) for v in a.values()),'Asset schema')
        require(re.fullmatch('[0-9a-f-]{36}',a['ref']) and a['ref'] not in refs,'Duplicate asset')
        refs.add(a['ref'])
        require(a['kind'] in KINDS and a['locale'] in 'zh en es de fr ar fa ur ja ko ru it ms nl pt pl tr vi th'.split(),'Unknown asset')
        u=a['url']
        require(len(u)<=510 and re.fullmatch(r'https://(?:www\.31du\.com|ai\.31du\.com|31duuv\.com)/(?:[\w./-]+|\?list_\d+/[\w-]+\.html)',u,re.ASCII) and '..' not in u and '/api/' not in u,'Public links only')
        t=a['title']
        require(2<=len(t)<=120 and all(c in ' .+&()°_/-' or unicodedata.category(c)[0] in 'LMN' for c in t)
            and not re.search(r'(?i)\b(rmb|cny|usd|price|retail|whatsapp|dealer|wechat)\b|[0-9]{7,}|元|价|微信|电话',t),'Invalid asset label')

def checked(data,ids):
    require(isinstance(data,dict) and set(data)<=set(ids),'Unknown asset model, reconcile removals')
    for items in data.values():validate(items)
    return data

def load(ids):
    return checked(json.loads(PATH.read_bytes(),object_pairs_hook=unique),ids)

def version(base,links):
    if not links:return base
    return digest((base+'.'+json.dumps(links,sort_keys=True,separators=(',',':'))).encode())

def apply(old,guide,p):
    src={PRODUCT.fullmatch(m['path'])[2]:m for m in json.loads(BLOCK.search(guide)[1])['machines']}
    prev={m['id']:m for m in old['machines']}
    links=load(src)
    require(old.get('assets',{})==links,'Public asset base mismatch')
    seen=set()
    for c in p.get('assets',[]):
        require(set(c)=={'id','before','after'},'Unknown asset fields')
        k=c['id']
        require(k not in seen and k in src and k in prev and c['before']==links.get(k,[]),'Asset conflict')
        require(all(src[k][f]==prev[k][f] for f in ['zh','key','path','facts','digest']),'Changed asset model')
        seen.add(k)
        validate(c['after'])
        if c['after']:links[k]=c['after']
        else:links.pop(k,None)
    return links
