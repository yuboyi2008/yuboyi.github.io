"""Refresh static English, machine tables and search metadata from checked-in catalog and i18n."""
import datetime,html,json,re,sys
from pathlib import Path
from lxml import html as dom
BASE='https://31duuv.com/'
path=Path('index.html')
s=path.read_text(encoding='utf8')
en=json.loads(Path('i18n/en.json').read_text(encoding='utf8'))
def write(name,content):
    Path(name).write_bytes(content.encode('utf8'))
def pack(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
def replace_block(text,name,new,style='<!--{}-->'):
    a=style.format(name+'-start')
    b=style.format(name+'-end')
    assert text.count(a)==text.count(b)==1
    return text[:text.index(a)+len(a)]+new+text[text.index(b):]
def tr(m):
    key=m['key']
    return m['open']+en[key]+m['close']
def render(s):
    return re.sub(r'(?P<open><(?P<tag>[\w-]+)\b[^>]*? data-i18n="(?P<key>[^"]+)"[^>]*>).*?(?P<close></(?P=tag)>)',tr,s,flags=re.S)
js=Path('home.js').read_text('utf8')
js=replace_block(js,'en',pack(en),'/*{}*/')
write('home.js',js)
s=render(s)
doc=dom.fromstring(s)
ld=doc.xpath('//head/script[@type="application/ld+json"]')[0].text
org=json.loads(ld)['@graph'][0]
org.update(name='31 Degree Technology',alternateName='31°',description=doc.xpath('//meta[@name="description"]/@content')[0])
org['contactPoint']['availableLanguage']=[p.stem for p in sorted(Path('i18n').glob('*.json'))]
graph=[org,{'@type':'WebSite','url':BASE,'name':'31 Degree Technology','publisher':{'@id':org['@id']}}]
rows=[]
for card in doc.find_class('shop-card'):
    title=card.xpath('.//h3/@data-i18n')[0]
    desc=card.xpath('.//p/@data-i18n')[0]
    url=BASE+'#'+card.get('id')
    graph.append({'@type':'Product','@id':url,'url':url,'name':en[title],
      'image':BASE+card.xpath('.//img/@src')[0],'description':en[desc],'manufacturer':{'@id':org['@id']},
      'brand':{'@type':'Brand','name':'31°'},'category':en['n.'+card.get('data-line')]})
    rows.append(f'<tr><th scope="row"><a href="#{card.get("id")}" data-i18n="{title}"></a></th><td data-i18n="{desc}"></td></tr>')
assert len(rows)==19
for model in doc.find_class('model'):
    code=model.find_class('code')[0].text_content().strip()
    if code.startswith('+'): continue
    key=model.xpath('./p/@data-i18n')[0]
    if key in ('models.sx60','models.st70','models.sx25','models.x21','models.g33'):continue
    if code=='Bottle': code='<span data-i18n="sub.bot.t"></span>'
    if 'model-detail' in model.classes:
        href=html.escape(model.get('href'),quote=True)
        title='<span data-i18n="ref.pouch"></span>' if key=='studio.220' else html.escape(code)
        code=f'<a href="{href}" class="model-jump">{title}</a>'
    rows.append(f'<tr><th scope="row" dir="auto">{code}</th><td data-i18n="{key}"></td></tr>')
for n in [9,23,24,25,26]:
    rows.append(f'<tr><th scope="row" data-i18n="hero.m{n}t"></th><td data-i18n="hero.m{n}c"></td></tr>')
s=replace_block(s,'spec',render('''
      <details id="specs"><summary data-i18n="spec"></summary>
      <table><caption>31°</caption><tbody>
      '''+'\n      '.join(rows)+'''
      </tbody></table></details>
      '''))
graph.append({'@type':'FAQPage','mainEntity':[
    {'@type':'Question','name':en[f'faq.q{i}'],'acceptedAnswer':{'@type':'Answer','text':en[f'faq.a{i}']}}
    for i in range(1,9)]})
s=s.replace(ld,pack({'@context':'https://schema.org','@graph':graph}))
from site_assets import generate
generate(s,graph,en)
