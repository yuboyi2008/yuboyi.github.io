"""Run after build.py. Protect each machine, technical field and share URL."""
from pathlib import Path
from lxml import html,etree
from PIL import Image
import json,re,sys
sys.path.insert(0,'.github')
import catalog_sync as sync
import public_assets
base='https://31duuv.com/'
directory=Path('guide.js').read_text('utf8')
catalog=json.loads(sync.BLOCK.search(directory)[1])
machines=catalog['machines'];public=json.loads(Path('catalog-public.json').read_bytes())
resources=public_assets.load(m['id'] for m in public['machines'])
assert resources==public.get('assets',{})
assert public['catalogSha256']==public_assets.version(sync.missing_specs(directory)['catalogSha256'],resources)
assert len(public['machines'])==len(machines)
assert Path('index.html').stat().st_size<150000
assert Image.open('assets/share.webp').size==(1200,630)
robots=Path('robots.txt').read_text('utf8')
for b in ('Googlebot','GPTBot','OAI-SearchBot','PerplexityBot','ClaudeBot','Google-Extended'):
    assert 'User-agent: '+b+'\nAllow: /' in robots
llms=Path('llms.txt').read_text('utf8')
urls=etree.parse('sitemap.xml').xpath('//*[local-name()="loc"]/text()')
assert len(urls)==len(set(urls))==len(machines)+1 and urls[0]==base
images=set()
def validate(path,url):
    doc=html.fromstring(Path(path).read_bytes())
    assert doc.xpath('//link[@rel="canonical"]/@href')==[url]
    alts={t.get('hreflang'):t.get('href') for t in doc.xpath('//link[@rel="alternate"]')}
    assert len(alts)==20 and alts['x-default']==url
    for l in Path('i18n').glob('*.json'):
        assert alts[l.stem]==url+('' if l.stem=='en' else '?lang='+l.stem)
    for name in ('og:title','og:url','og:type','og:image','og:description','twitter:card','twitter:image','twitter:title','twitter:description'):
        assert doc.xpath('//head/meta[@property=$n or @name=$n]/@content',n=name)
    assert doc.xpath('//meta[@property="og:url"]/@content')==[url]
    assert doc.xpath('//meta[@property="og:image"]/@content')==[base+'assets/share.webp']
    for i in doc.xpath('//img[@src]'):
        f=i.get('src').lstrip('/')
        assert f.endswith('.webp') and i.get('alt','').strip() and int(i.get('width')) and int(i.get('height')),f
        if not f.endswith('brand.webp'):assert i.get('loading')=='lazy' or i.get('fetchpriority')=='high',f
        images.add(f)
    graph=json.loads(doc.xpath('//script[@type="application/ld+json"]')[0].text)
    assert graph['@context']=='https://schema.org' and graph['@graph'][0]['@type']=='Organization'
    return doc,graph['@graph']
doc,graph=validate('index.html',base)
assert graph[-1]['@type']=='FAQPage' and len(graph[-1]['mainEntity'])==8
for question,detail in zip(graph[-1]['mainEntity'],doc.xpath('//section[@id="faq"]/details'),strict=True):
    assert [question['name'],question['acceptedAnswer']['text']]==[d.text_content() for d in detail]
assert len(list(Path('products').glob('*.html')))==len(machines)
pins=json.loads(Path('.github/studio.json').read_bytes())
links=doc.find_class('model-detail')
assert len(links)==8 and len({a.get('href') for a in links})==8
for link in links:
    m=next(m for m in machines if '/products/'+sync.PRODUCT.fullmatch(m['path'])[2]+'.html'==link.get('href'))
    assert m['group']==4 and link.xpath('./img/@src')==['assets/guide-'+str(m['photo'])+'.webp']
tables=0
for m,record in zip(machines,public['machines'],strict=True):
    slug=sync.PRODUCT.fullmatch(m['path'])[2];f='products/'+slug+'.html'
    assert base+f in urls and base+f in llms
    assert record==dict(id=slug,**{k:m[k] for k in ('path','zh','en','digest','key','facts')})
    doc,graph=validate(f,base+f)
    assert doc.xpath('//aside[@id="resources"]//a/@href')==[a['url'] for a in resources.get(slug,[])]
    if m['key']=='shop.sx25t':
        assert doc.xpath('//p[@data-key="models.sx25"]') and 'Large-format' in graph[1]['description']
    for k in ['faq.a4','faq.a8']:
        assert doc.xpath('//details/p[@data-key=$key]',key=k)
    prod=graph[1]
    assert prod['@type']=='Product' and prod['name']==m['en'] and prod['url']==base+f
    rows=[[c.text_content() for c in row] for row in doc.xpath('//table[not(@class="ref-config")]/tbody/tr')]
    ref=pins.get(slug,{}).get('reference',{})
    assert [(row[0].get('data-key'),row[1].text_content()) for row in doc.xpath('//table[@class="ref-config"]/tbody/tr')]==[('ref.'+k,v) for k,v in ref.items()]
    if ref:assert not rows and doc.xpath('//a[@data-key="spec.request"]') and doc.xpath('//p[@data-key=$k]',k='studio.'+slug)
    assert rows==[[catalog['terms'].get(t,t) for t in pair] for pair in m['facts'].items()],slug
    assert rows==[[v['name'],v['value']] for v in prod.get('additionalProperty',[])],slug
    assert bool(rows)==bool(doc.xpath('//table[not(@class="ref-config")]')) and bool(rows)!=bool(doc.xpath('//a[@data-key="spec.request"]'))
    tables+=bool(rows)
for f in images:
    with Image.open(f) as im:im.load()
print('PASS',len(urls),'canonical pages; 20 alternates each;',tables,'static tables;',len(machines)-tables,'spec CTAs;',len(images),'WebP resources; JSON-LD, sitemap, robots and llms verified')
