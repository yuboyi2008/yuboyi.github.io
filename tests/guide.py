"""Check the shared quote and catalog on the public or local site without sending a message."""
from pathlib import Path
import json,subprocess,sys,urllib.parse,re
from playwright.sync_api import sync_playwright,expect
live='--live' in sys.argv
catalog=json.loads(re.search(r'/\*catalog\*/(.*?)/\*end-catalog\*/',Path('guide.js').read_text('utf8'),re.S)[1])
machines=catalog['machines']
total=len(machines)
case_count=len(catalog['cases'])
folder=Path('qa')/('guide-public' if live else 'guide-local')
folder.mkdir(parents=True,exist_ok=True)
server=None
if live:url='https://31duuv.com'
else:
 server=subprocess.Popen(['node','tests/server.mjs'],stdout=subprocess.PIPE,text=True)
 url=server.stdout.readline().strip()
def run(pw):
 b=pw.chromium.launch(channel='msedge',headless=True)
 result=[]
 for width,height in [(1440,960),(768,1024),(390,844)]:
  ctx=b.new_context(viewport={'width':width,'height':height},reduced_motion='reduce',is_mobile=width==390,has_touch=width==390,service_workers='block')
  errors=[];messages=[]
  if not live:ctx.add_init_script("window.QUOTE_MODE='whatsapp'")
  def guard(route):
   r=route.request
   if r.method!='GET':
    if '/api/quote' in r.url:errors.append('Unexpected Worker request')
    return route.abort()
   if r.url.startswith('https://wa.me/8613585759870?text='):
    messages.append(urllib.parse.parse_qs(urllib.parse.urlsplit(r.url).query)['text'][0])
    return route.fulfill(status=200,body='Intercepted',content_type='text/plain')
   if r.url.startswith(url+'/'):return route.continue_()
   route.abort()
  ctx.route('**/*',guard)
  p=ctx.new_page()
  p.on('pageerror',lambda e:errors.append(str(e)))
  p.on('response',lambda r:errors.append([r.status,r.url.split('?')[0]]) if r.status>=400 else None)
  p.set_default_timeout(25000)
  p.goto(url+'/#catalog',wait_until='domcontentloaded',timeout=45000)
  p.add_style_tag(content='html{scroll-behavior:auto!important}*{transition:none!important}')
  loc=p.locator
  def click(s):loc(s).click()
  def snap(tag):
   loc('#directory').evaluate("n=>n.scrollIntoView()")
   if tag.startswith('specs'):
    assert decode()==1
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
   p.screenshot(path=folder/f'{width}-{tag}.png')
  def lang(l):
   loc('#langSel').select_option(l)
   p.wait_for_function("l=>document.documentElement.lang.split('-')[0]===l",arg=l)
  def decode():
   return p.evaluate('''async()=>{const imgs=[...document.querySelectorAll(".guide-photo img")];await Promise.all(imgs.map(i=>{i.loading="eager";return i.decode()}));return imgs.filter(i=>i.naturalWidth>0&&i.alt).length}''')
  def submit(form):
   with ctx.expect_page() as event:click(form+' [type="submit"]')
   tab=event.value;tab.wait_for_load_state();tab.close()
  expect(loc('#guideCount')).to_have_text(str(total))
  assert decode()==6
  snap('catalog')
  for i in range(5):
   count=sum(m['group']==i for m in machines)
   loc('#guideGroup').select_option(str(i))
   assert loc('#guideCount').inner_text()==str(count)
  loc('#guideGroup').select_option('')
  loc('#guideSearch').fill('nothing9999')
  click('.guide-clear')
  if width==1440:
   p.evaluate('''n=>{let b=document.querySelector('#guideMore');for(let i=0;i<n&&!b.hidden;i++)b.click()}''',total)
   assert decode()==total
   assert len(set(loc('.guide-photo').evaluate_all('(a)=>a.map(el=>el.href)')))==total
   assert loc('.guide-spec').count()==sum(bool(m['facts']) for m in machines)
   assert loc('.guide-spec [lang="zh"]').count()==0
   assert p.evaluate("""()=>[...document.querySelectorAll('.guide-proof')].every(b=>{
     b.click();const match=document.querySelector('#quoteDialog').open && document.querySelector('#proofModel').textContent.trim() &&
        document.querySelector('#fType').value===b.dataset.line;
     document.querySelector('#quoteClose').click();return match
   })""")
  loc('#guideSearch').fill('X21M')
  click('.guide-spec summary')
  expect(loc('.guide-spec table')).to_contain_text('A4 desktop color UV inkjet printer')
  snap('specs')
  lang('zh')
  click('.guide-spec summary')
  expect(loc('.guide-spec table')).to_contain_text('A4桌面级UV彩色喷墨打印机')
  snap('specs-zh')
  lang('en')
  loc('#guideSearch').fill('Z5X')
  expect(loc('.guide-machine')).to_have_count(1)
  click('.guide-proof')
  assert loc('#proofMaterial').is_visible() and not loc('#fMaterial').is_visible()
  loc('#proofMaterial').fill('K9 Glass')
  loc('#fQty').fill('4')
  submit('#quoteForm')
  assert all(x in messages[-1] for x in ('Z5X','× 4','K9 Glass','www.31du.com/?list_13/','#catalog'))
  click('#quoteClose')
  click('.guide-cart')
  expect(loc('#cartTotal')).to_have_text('Price on request')
  click('#cartClose')
  loc('#guideSearch').fill('X21M')
  click('.guide-cart');click('#cartClose')
  click('[data-add="shop.x21mt"]')
  expect(loc('.cart-item')).to_have_count(2)
  expect(loc('#cartCount')).to_have_text('3')
  expect(loc('#cartTotal')).to_have_text('Price on request')
  submit('#coForm')
  assert all(s in messages[-1] for s in ('31DU-X21M','× 2','Z5X','× 1'))
  loc('.cart-body').evaluate('n=>n.scrollTop=0')
  assert loc('.cart-item img').evaluate_all('''async imgs=>{
    await Promise.all(imgs.map(img=>img.decode()));
    return imgs.length===2 && imgs.every(img=>img.naturalWidth>0)
  }''')
  p.screenshot(path=folder/f'{width}-mixed.png')
  click('#cartClose')
  click('#guideTabs button:nth-child(2)')
  expect(loc('.guide-cases a')).to_have_count(case_count)
  loc('#guideSearch').fill('crystal')
  assert loc('.guide-cases a').count()>=2
  lang('zh')
  loc('#guideSearch').fill('内雕')
  expect(loc('.guide-cases a')).to_have_count(1)
  assert 'list_85' in loc('.guide-cases a').get_attribute('href')
  click('#guideTabs button:nth-child(3)')
  snap('support-zh')
  for path in ('/ai-after-sales/','/downloads/','/editor-v2/relief.html','/merchant-pc/','/?proofing/','/?about_24/','/supplies-coatings/'):
   assert loc('#guidePanel a[href$="'+path+'"]').count()
  lang('en');snap('support')
  click('#guideTabs button:nth-child(4)')
  for path in ('/?certificates/','/?about_22/','/?list_15/','/?about_8/'):
   assert loc('#guidePanel a[href$="'+path+'"]').count()
  langs=loc('#langSel option').evaluate_all('(all)=>all.map(o=>o.value)')
  for l in langs:
   lang(l)
   if l=='ar':snap('ar')
   assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,l)
   assert not p.evaluate("""()=>[...document.querySelectorAll('.nav-links>a,.nav-item>a,.nav-cta,#guideTabs button,.guide-links a')].some(n=>n.offsetWidth&&(n.getBoundingClientRect().right>innerWidth+1||n.getBoundingClientRect().left< -1||n.scrollWidth>n.clientWidth+2))"""),(width,l,'overflow')
  lang('en')
  click('.nav-links [href="#catalog"]')
  expect(loc('#guideCount')).to_have_text(str(total))
  for i,slug in enumerate(['applications','support','company'],2):
   p.goto(url+'/#'+slug,wait_until='domcontentloaded',timeout=45000)
   expect(loc(f'#guideTabs button:nth-child({i})')).to_have_attribute('aria-pressed','true')
   if i==2:
    expect(loc('.guide-cases a')).to_have_count(case_count)
    snap('applications')
  assert not errors,errors
  print('PASS',width,len(langs),len(messages),flush=True)
  result.append({'width':width,'languages':len(langs),'drafts':len(messages),'errors':errors})
  (folder/'report.json').write_text(json.dumps(result,indent=2))
  ctx.close()
 b.close()
try:
 with sync_playwright() as pw:run(pw)
finally:
 if server:server.terminate();server.wait()
