"""Run from repository root. Uses only loopback and intercepts outbound WhatsApp navigation."""
from pathlib import Path
import json,subprocess,urllib.parse,os,re,sys
from playwright.sync_api import sync_playwright, expect
from lxml import etree,html
out=Path('qa')
out.mkdir(exist_ok=True)
def read(p):return Path(p).read_text(encoding='utf8')
langs={p.stem:json.loads(read(p)) for p in Path('i18n').glob('*.json')}
en=langs['en']
assert len(langs)==19 and all(d.keys()==en.keys() for d in langs.values())
for l,d in langs.items():
 assert '31 Degree Technology' in d['hero.over'] and '31°' in d['why.h2'],l
 assert 'W/N' not in str(d) and 'T/T' in d['faq.a8'] and 'UV' in d['models.sx25'],l
 assert d['hero.m7c']==d['models.sx25'] and d['n.why']!=d['why.h2'],l
 for key,v in en.items():
  if not isinstance(v,str):continue
  for model in re.findall(r'31DU-X21M?|SX60|6090|ST70|G33|X21M?|SX25|2513|2030|1613|8025D|FNL-630',v):
   assert model in d[key],(l,key,model)
doc=html.fromstring(read('index.html'))
assert len(doc.xpath('//*[@id="why"]'))==len(doc.find_class('why-grid'))==1
assert len(doc.xpath('//div[@class="shop-price" and @data-i18n="shop.refTag"]'))==19
assert len(doc.xpath('//a[@href="https://wa.me/8617320659068"]'))>=2
assert not re.search(r'W/N|W%2FN|\$3,000|CART_PRICE|3-year warranty included|Reference price',read('index.html')+read('home.js'),re.I)
graph=json.loads(doc.xpath('//head/script[@type="application/ld+json"]')[0].text)['@graph']
assert len([a for a in graph if a['@type']=='Product'])==19
assert graph[0]['@type']=='Organization' and graph[-1]['@type']=='FAQPage'
assert len(graph[-1]['mainEntity'])==8
for entry,detail in zip(graph[-1]['mainEntity'],doc.xpath('//section[@id="faq"]/details'),strict=True):
 assert [entry['name'],entry['acceptedAnswer']['text']]==[d.text_content() for d in detail]
for name in ('og:title','og:url','og:type','og:image','og:description','twitter:card','twitter:image','twitter:title','twitter:description'):
 assert doc.xpath(f'//head/meta[@property="{name}" or @name="{name}"]/@content')
locations=etree.parse('sitemap.xml').xpath('//*[local-name()="loc"]/text()')
assert doc.xpath('//head/link[@rel="canonical"]/@href')==locations[:1]==['https://31duuv.com/']
assert set(locations[1:])=={'https://31duuv.com/'+p.as_posix() for p in Path('products').glob('*.html')}
for bot in ['Googlebot','GPTBot','OAI-SearchBot','PerplexityBot','ClaudeBot','Google-Extended']:
 assert 'User-agent: '+bot+'\nAllow: /' in read('robots.txt')
assert '31 Degree Technology' in read('llms.txt')
print('GEO',len(graph),'entities',len(doc.xpath('//table//tr')),'spec rows',flush=True)
def verify(pw,url):
 b=pw.chromium.launch(channel=os.getenv('TEST_BROWSER','msedge'),headless=True)
 api=pw.request.new_context(base_url=url)
 def mode(m):assert api.get('/__mode/'+m).ok
 valid={'name':'Local QA','email':'test@example.invalid','quantity':1,'intentType':'Quote'}
 for m,change,code in [('off',{},503),('ok',{'website':'bot'},400),('ok',{'name':''},422),('ok',{'items':[None]},422),('dual',{},200),('bothfail',{},502),('token',{},403),('token',{'turnstileToken':'good'},200),('noeta',{},200)]:
  mode(m)
  r=api.post('/api/quote',data=valid|change,headers={'Origin':url})
  assert r.status==code,(m,r.status)
  if m=='noeta':assert r.json()['replyHours']==None
 assert api.post('/api/quote',data=valid,headers={'Origin':'https://example.invalid'}).status==403
 assert api.fetch('/api/quote',method='OPTIONS',headers={'Origin':url}).status==204
 for key in ['robots.txt','sitemap.xml','llms.txt']:
  assert api.get('/'+key).body()==Path(key).read_bytes()
 report=[]
 for w,h in [(1440,960),(768,1024),(390,844)]:
  ctx=b.new_context(viewport={'width':w,'height':h},reduced_motion='reduce',is_mobile=w==390,has_touch=w==390)
  p=ctx.new_page()
  p.set_default_timeout(9000)
  errors=[];posted=[];external=[]
  p.on('pageerror',lambda e:errors.append(str(e)))
  p.on('request',lambda r:posted.append(r.post_data_json) if r.url.endswith('/api/quote') else None)
  p.on('response',lambda r:errors.append([r.url,r.status]) if r.status>=400 and not '/api/' in r.url else None)
  p.add_init_script("window.QUOTE_MODE='worker';window.QUOTE_TIMEOUT_MS=400")
  def handler(route):
   if route.request.url.startswith(url+'/'):return route.continue_()
   external.append(route.request.url)
   route.fulfill(status=200,body='Local navigation check',content_type='text/plain')
  ctx.route('**/*',handler)
  p.goto(url,wait_until='networkidle')
  loc=p.locator
  p.add_style_tag(content='html{scroll-behavior:auto!important}*{transition:none!important}')
  perf=p.evaluate('''()=>[...performance.getEntriesByType("navigation"),...performance.getEntriesByType("resource")].map(r=>[r.name.split("/").pop(),r.encodedBodySize])''')
  print(w,'first screen',sum(x[1] for x in perf),len(perf),errors,flush=True)
  assert not errors
  assert loc('form input[name=website][hidden][tabindex="-1"][autocomplete=off]').count()==2
  assert loc('.verify').count()==2 and loc('.proof').count()==19
  assert loc('#langSel option').count()==19
  checks=[]
  for l,d in langs.items():
   loc('#langSel').select_option(l)
   p.wait_for_function('l=>document.documentElement.lang.split("-")[0]===l',arg=l)
   check=p.evaluate('''()=>{let root=document.documentElement;return [root.dir,root.scrollWidth-innerWidth,
     [...document.querySelectorAll(".nav-cta,.nav-links>a,.nav-item>a,.float-actions button,.shop-add,.proof")].filter(e=>e.offsetWidth&&(e.scrollWidth>e.clientWidth+2||e.getBoundingClientRect().right>innerWidth+1||e.getBoundingClientRect().left< -1)).map(e=>e.innerText).slice(0,3)]}''')
   assert check[0]==('rtl' if l in ['ar','fa','ur'] else 'ltr')
   assert loc('h1').inner_text().replace('\n','')==d['hero.h1'].replace('<br>','')
   assert loc('.hero .over').bounding_box()['y']>=48
   assert loc('#faq details').count()==8
   assert loc('#faq summary').first.text_content()==d['faq.q1']
   assert loc('.why-grid>div').count()==4 and loc('.trust li').count()==4
   assert loc('img[src]').evaluate_all('imgs=>imgs.every(i=>i.alt.trim()&&(!i.complete||i.naturalWidth>0))')
   if any(check[1:]):print('layout',w,l,check,flush=True)
   checks.append([l,*check])
   if l in ('en','zh','es','ar'):p.screenshot(path=out/f'{w}-{l}.png')
  loc('#langSel').select_option('en')
  p.wait_for_function('document.documentElement.lang==="en"')
  images=p.evaluate('''async()=>{const imgs=[...document.images].filter(i=>i.hasAttribute("src"));await Promise.all(imgs.map(i=>{i.loading="eager";return i.decode()}));return [imgs.length,new Set(imgs.map(i=>i.src)).size,imgs.filter(i=>!i.alt||!i.naturalWidth).length]}''')
  print('images',images,flush=True)
  assert images[2]==0 and images[1]>=96
  assert p.evaluate("""()=>[...document.querySelectorAll('.shop-card .proof, #heroCarousel [data-proof]')].every(b=>{
    b.click();
    const match=document.querySelector('#quoteDialog').open &&
      document.querySelector('#proofModel').innerText===T.en[b.dataset.proof] &&
      document.querySelector('#fType').value===(b.dataset.line||b.closest('article').dataset.line);
    document.querySelector('#quoteClose').click();return match
  })""")
  old=loc('#carCount').inner_text();loc('#carNext').click();assert old!=loc('#carCount').inner_text()
  loc('#tabLaser').click();loc('#panelLaser .show-tile').first.click();expect(loc('#lightbox')).to_be_visible()
  loc('#lbNext').click();loc('#lbClose').click()
  def send(which,state):
   form=loc(which)
   form.locator('[type=submit]').click()
   expect(form.locator('.receipt')).to_be_visible()
   expect(form.locator('.receipt')).to_have_attribute('data-state',state)
   expect(form).not_to_have_attribute('aria-busy','true')
   if state=='sent':
    v=form.locator('.receipt').inner_text()
    assert 'RFQ-' in v and '18' in v and 'RFQ-' in api.get('/__sent').json()[-1],v
    assert re.search('RFQ-[A-F0-9-]+',v)[0] in api.get('/__sent').json()[-1]
   else:
    a=form.locator('.receipt a')
    with ctx.expect_page() as event:a.click()
    popup=event.value;popup.wait_for_load_state()
    assert popup.url.startswith('https://wa.me/8613585759870?text=')
    msg=urllib.parse.parse_qs(urllib.parse.urlsplit(popup.url).query)['text'][0]
    popup.close()
    assert 'Local QA' in msg and 'A&B + 字' in msg
    for item in posted[-1]['items']:assert item['model']+' × '+str(item['qty']) in msg
  mode('ok')
  loc('.nav-cta').click()
  loc('#fName').fill('Local QA');loc('#fEmail').fill('test@example.invalid');loc('#fDesign').fill('A&B + 字')
  loc('#fQty').fill('3');loc('#fType').select_option('uv')
  mode('off')
  send('#quoteForm','fallback')
  mode('ok')
  send('#quoteForm','sent')
  assert posted[-1]['intentType']=='Quote' and posted[-1]['quantity']=='3'
  assert set('name email whatsapp country material quantity message lang pageUrl intentType items website'.split())<=posted[-1].keys()
  p.screenshot(path=out/f'{w}-quote.png')
  loc('#quoteClose').click()
  loc('[data-proof="shop.x21mt"]').click()
  assert loc('#fType').input_value()=='uv'
  send('#quoteForm','sent')
  assert posted[-1]['intentType']=='Free Sample' and '31DU-X21M' in posted[-1]['items'][0]['model']
  for m in ['html','empty','timeout']:
   loc('#fDesign').fill('A&B + 字 '+m);mode(m);send('#quoteForm','fallback')
  loc('#quoteClose').click()
  loc('[data-add="shop.x21mt"]').click();loc('#cartClose').click()
  loc('[data-add="shop.wn2t"]').click()
  loc('#cartItems [aria-label="Increase quantity"]').first.click()
  loc('#coName').fill('Local QA');loc('#coWhats').fill('+1 202 555 0123')
  loc('#coMessage').fill('A&B + 字');loc('#coMaterial').fill('Acrylic')
  mode('fail');send('#coForm','fallback')
  p.screenshot(path=out/f'{w}-fallback.png')
  assert posted[-1]['intentType']=='Cart' and [i['qty'] for i in posted[-1]['items']]==[2,1]
  mode('ok');send('#coForm','sent')
  assert 'Acrylic' in api.get('/__sent').json()[-1]
  assert len(external)==5 and all(s.startswith('https://wa.me/') for s in external),external
  assert not errors,errors
  report.append(dict(width=w,firstBytes=sum(x[1] for x in perf),resources=perf,locales=checks,images=images,submissions=len(posted),whatsapp=len(external)))
  (out/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
  print('PASS',w,flush=True);ctx.close()
 b.close()
 assert not any(overflow or buttons for row in report for _,_,overflow,buttons in row['locales'])
if __name__=='__main__':
 proc=subprocess.Popen(['node','tests/server.mjs'],stdout=subprocess.PIPE,text=True)
 try:
  url=proc.stdout.readline().strip()
  with sync_playwright() as pw:verify(pw,url)
 finally:proc.terminate();proc.wait()
