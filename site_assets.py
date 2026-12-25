"""Deterministic public assets, from the validated v1 catalog only."""
from pathlib import Path
from html import escape as h
from lxml import html as dom
from PIL import Image
import re,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent/'.github'))
import public_assets, studio
from urllib.parse import quote
from catalog_sync import BLOCK,PRODUCT,SITE,digest,missing_specs
BASE='https://31duuv.com/'
SHARE=BASE+'assets/share.webp'
GROUPS=['UV printers','Laser engravers and cutters','Textile and transfer printing','Wide-format printing','Foil stamping']
LANG=sorted(p.stem for p in Path('i18n').glob('*.json'))
def pack(v):
    return json.dumps(v,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
def save(p,value):
    p=Path(p)
    content=value.encode('utf8')
    if not p.exists() or p.read_bytes()!=content:p.write_bytes(content)
def altlinks(url):
    return '\n'.join(f'<link rel="alternate" hreflang="{l}" href="{url+("" if l in ("en","x-default") else "?lang="+l)}">' for l in [*LANG,'x-default'])
def version(name):
    return digest(Path(name).read_bytes())[:12]
def generate(s,graph,en):
    guide=Path('guide.js').read_text('utf8')
    catalog=json.loads(BLOCK.search(guide)[1]);machines=catalog['machines']
    report=missing_specs(guide)
    page=dom.fromstring(s)
    select=dom.tostring(page.get_element_by_id('langSel'),encoding='unicode',with_tail=False)
    assert len(LANG)==19 and len(machines)==report['total']
    assert Image.open('assets/share.webp').size==(1200,630)
    s=re.sub('<!--alternates-start-->.*?<!--alternates-end-->','<!--alternates-start-->'+altlinks(BASE)+'<!--alternates-end-->',s,flags=re.S)
    i18n=digest(b''.join(p.read_bytes() for p in sorted(Path('i18n').glob('*.json'))))[:12]
    js=Path('home.js').read_text('utf8')
    save('home.js',re.sub(r'\.json\?v=[\w-]+','.json?v='+i18n,js))
    for f in ('home.css','catalog.css','guide.css','home.js','guide.js','inquiry.js'):
        s,n=re.subn(re.escape(f)+r'\?v=[\w-]+',f+'?v='+version(f),s)
        assert n==1,f
    assert len(s.encode())<150000
    manifest={'schema':1,'catalogSha256':report['catalogSha256'],'machines':[]}
    resources=public_assets.load(PRODUCT.fullmatch(m['path'])[2] for m in machines)
    if resources:
        manifest['assets']=resources
        manifest['catalogSha256']=public_assets.version(report['catalogSha256'],resources)
    urls=[BASE];outputs={};sections=[[] for x in GROUPS]
    assets=version('product.css'),version('product.js')
    # Bind each selector tile to the same reviewed slug as the directory.
    foil={'/products/'+PRODUCT.fullmatch(m['path'])[2]+'.html':m for m in machines if m['group']==4}
    def tile(match):
        m=foil[match['path']]
        img='assets/guide-'+str(m['photo'])+'.webp'
        with Image.open(img) as im:w,height=im.size
        return match['link']+f'<img loading="lazy" decoding="async" width="{w}" height="{height}" src="{img}" alt="{h(m["en"])}">'
    s,n=re.subn(r'(?P<link><a class="model model-detail" href="(?P<path>/products/[^"]+\.html)">)(?:<img [^>]+>)?',tile,s)
    if n!=8 or len({a.get('href') for a in page.find_class('model-detail')})!=8:raise ValueError('Review foil selector links')
    assert len(s.encode())<150000
    if not set(studio.PINS)<=set(PRODUCT.fullmatch(m['path'])[2] for m in machines):
        raise ValueError('Pinned product removed. Review gallery and linked detail pages.')
    for m in machines:
        slug=PRODUCT.fullmatch(m['path'])[2];en_name=m['en']
        url=BASE+'products/'+slug+'.html';urls.append(url)
        img=f'assets/guide-{m["photo"]}.webp'
        with Image.open(img) as im:
            w,height=im.size;im.verify()
        gallery,front,note=studio.gallery(m,slug,img)
        prompt=['uv.lede','laser.lede','proc.s1p','proc.s1p','foil.lede'][m['group']]
        if slug=='294' or 'UV' not in en_name and m['group']==0:prompt='proc.s1p'
        if m['key']=='shop.sx25t':prompt='models.sx25'
        if note:prompt='studio.'+slug
        if note and m['facts'] and studio.PINS[slug].get('reference'):
            raise ValueError('Reconcile new CMS fields before displaying older references for '+slug)
        intro=f'<p data-key="{prompt}">{h(en[prompt])}</p>'
        chat='https://wa.me/8613585759870?text='+quote(en['shop.wamsg'].replace('{name}',en_name)+'\n'+url)
        label=GROUPS[m['group']]
        sections[m['group']].append(f'- [{en_name}]({url})')
        title=h(en_name+' | 31°')
        summary=en[prompt] if prompt=='models.sx25' or note else en['q.lede']
        desc=h(en_name+' — '+label+'. '+summary)
        fields=[];properties=[]
        for k,v in m['facts'].items():
            a,b=(catalog['terms'].get(t,t) for t in (k,v))
            fields.append(f'<tr><th scope="row" dir="auto">{h(a)}</th><td dir="auto">{h(b)}</td></tr>')
            properties.append({'@type':'PropertyValue','name':a,'value':b})
        table='<table><caption data-key="spec">'+h(en['spec'])+'</caption><tbody>'+''.join(fields)+'</tbody></table>' if fields else ''
        links=''
        for a in resources.get(slug,[]):
            links+=f'<li><small>{public_assets.KINDS[a["kind"]]} · {a["locale"].upper()}</small> <a dir="auto" lang="{a["locale"]}" href="{h(a["url"])}" rel="noopener noreferrer" target="_blank">{h(a["title"])} ↗</a></li>'
        if links:
            table+='<aside id="resources"><h2>Related resources</h2><ul>'+links+'</ul></aside>'
        prod={'@type':'Product','@id':url+'#product','url':url,'image':BASE+front,'name':en_name,'category':label,
              'description':en_name+'. '+summary,'manufacturer':{'@id':graph[0]['@id']},'brand':{'@type':'Brand','name':'31°'}}
        if properties:prod['additionalProperty']=properties
        structured=pack({'@context':'https://schema.org','@graph':[graph[0],prod]})
        state=pack({'zh':m['zh'],'fields':list(m['facts'].items()),'version':i18n})
        key='sample' if fields else 'spec.request'
        outputs['products/'+slug+'.html']=f"""<!doctype html>
<html lang="en" dir="ltr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta name="description" content="{desc}"><link rel="canonical" href="{url}">{altlinks(url)}
<meta property="og:type" content="website"><meta property="og:url" content="{url}"><meta property="og:title" content="{title}"><meta property="og:description" content="{desc}">
<meta property="og:image" content="{SHARE}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="31 Degree Technology factory equipment">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{title}"><meta name="twitter:description" content="{desc}"><meta name="twitter:image" content="{SHARE}">
<link rel="stylesheet" href="/product.css?v={assets[0]}"><link rel="icon" href="/assets/brand.webp">
<script type="application/ld+json">{structured}</script></head>
<body><header><a href="/" data-home><img width="48" height="32" src="/assets/brand.webp" alt="31° logo">31 Degree Technology</a>{select}</header>
<main>{gallery}
<section><small data-key="trust.1">31 Degree Technology · Factory-Direct</small><h1 dir="auto">{h(en_name)}</h1>
{intro}<p class="terms" data-key="q.lede">{h(en['q.lede'])}</p><p hidden id="notice">Language unavailable. Showing English.</p>
<nav><a data-home data-key="{key}" href="/?model={slug}&amp;action=proof#catalog">{h(en[key])}</a>
<a data-home data-key="cart.add" href="/?model={slug}&amp;action=cart#catalog">{h(en['cart.add'])}</a></nav><a id="chat" href="{h(chat)}" rel="noopener noreferrer" target="_blank">WhatsApp ↗</a>
{table}{studio.reference(slug,en)}<details><summary data-key="faq.q7">{h(en['faq.q7'])}</summary><p data-key="faq.a7">{h(en['faq.a7'])}</p></details>
<details><summary data-key="faq.q2">{h(en['faq.q2'])}</summary><p data-key="faq.a2">{h(en['faq.a2'])}</p></details>
<details><summary data-key="faq.q3">{h(en['faq.q3'])}</summary><p data-key="faq.a3">{h(en['faq.a3'])}</p></details>
<details><summary data-key="faq.q4">{h(en['faq.q4'])}</summary><p data-key="faq.a4">{h(en['faq.a4'])}</p></details>
<details><summary data-key="faq.q8">{h(en['faq.q8'])}</summary><p data-key="faq.a8">{h(en['faq.a8'])}</p></details></section></main>
<dialog><form method="dialog"><button aria-label="Close">×</button></form><div></div></dialog>
<footer><a data-home data-key="shop.eyebrow" href="/?model={slug}#catalog">{h(en['shop.eyebrow'])}</a><a href="{SITE+m['path']}" lang="zh">中文官网 ↗</a></footer>
<script id="machine" type="application/json">{state}</script><script src="/product.js?v={assets[1]}"></script></body></html>
"""
        manifest['machines'].append(dict(id=slug,en=en_name,zh=m['zh'],path=m['path'],digest=m['digest'],facts=m['facts'],key=m['key']))
    assert len(outputs)==len(machines)
    llms=['# 31 Degree Technology (31°)','',f'> Factory-direct equipment and custom production in Jiaxing, Zhejiang, China. Sample First, Order Later. {len(machines)} machine listings across five product lines.',
          '', '## Choosing equipment','- Glass, crystal, acrylic, coated metal, wood, paper, fabric and other substrates require model-specific checks. Send artwork, size, material, thickness, quantity and destination.',
          '- Free sample proofing is subject to feasibility. Confirm shipping costs first. Freight is separate.',
          '- Distributor, OEM and ODM inquiries: provide country, sales channel, branding and annual volume. MOQ and terms depend on configuration.',
          f'- [Request a quote]({BASE}#quote)', f'- [Distribution and OEM]({BASE}#distributor)',f'- [Factory website]({BASE})',f'- [Chinese catalog]({SITE}/)']
    for g,lines in zip(GROUPS,sections):llms+=['','## '+g,*lines]
    llms+=['','## Applications and support',f'- [Industry examples]({BASE}#applications)',f'- [Support and downloads]({BASE}#support)',f'- [Buying FAQ]({BASE}#faq)']
    outputs.update({'index.html':s,'catalog-public.json':pack(manifest)+'\n','llms.txt':'\n'.join(llms)+'\n',
     'robots.txt':''.join('User-agent: '+bot+'\nAllow: /\n\n' for bot in ['Googlebot','GPTBot','OAI-SearchBot','PerplexityBot','ClaudeBot','Google-Extended','*'])+'Sitemap: '+BASE+'sitemap.xml\n',
     'sitemap.xml':'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+''.join('<url><loc>'+h(u)+'</loc></url>\n' for u in urls)+'</urlset>\n'})
    Path('products').mkdir(exist_ok=True)
    # Remove only pages from a previous generated manifest and an explicitly approved retirement.
    retired=set(json.loads(Path('.github/market.json').read_bytes())['retired'])
    for p in Path('products').glob('*.html'):
        if p.as_posix() not in outputs:
            assert p.stem in retired and 'id="machine"' in p.read_text('utf8'),p
            p.unlink()
    for name,body in outputs.items():save(name,body)
    print('Built',len(machines),'model pages;',len(urls),'canonical URLs;',len(s.encode()),'home bytes')
