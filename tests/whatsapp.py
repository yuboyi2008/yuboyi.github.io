"""Verify drafts on localhost or the public site. Intercept all messaging and POST requests."""
import json,sys,subprocess,urllib.parse
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
live='--live' in sys.argv
folder=Path('qa')/('live-wa' if live else 'local-wa')
folder.mkdir(parents=True,exist_ok=True)
server=None
if live:
 url='https://31duuv.com'
else:
 server=subprocess.Popen(['node','tests/server.mjs'],stdout=subprocess.PIPE,text=True)
 url=server.stdout.readline().strip()
langs={p.stem:json.loads(p.read_bytes()) for p in Path('i18n').glob('*.json')}
def run(pw):
 browser=pw.chromium.launch(channel='msedge',headless=True)
 report=[]
 for width,height in [(1440,960),(768,1024),(390,844)]:
  ctx=browser.new_context(viewport={'width':width,'height':height},reduced_motion='reduce',is_mobile=width==390,has_touch=width==390,service_workers='block')
  bad=[];drafts=[]
  if not live:ctx.add_init_script("window.QUOTE_MODE='whatsapp'")
  def guard(route):
   r=route.request
   if r.method!='GET' or '/api/quote' in r.url:
    bad.append(r.method+' '+r.url.split('?')[0]);route.abort();return
   if r.url.startswith('https://wa.me/8613585759870?text='):
    drafts.append(urllib.parse.parse_qs(urllib.parse.urlsplit(r.url).query)['text'][0])
    route.fulfill(status=200,body='Navigation intercepted by QA',content_type='text/plain');return
   if r.url.startswith(url+'/'):route.continue_()
   else:route.abort()
  ctx.route('**/*',guard)
  p=ctx.new_page()
  p.on('pageerror',lambda e:bad.append(str(e)))
  p.on('response',lambda r:bad.append([r.status,r.url.split('?')[0]]) if r.status>=400 else None)
  p.set_default_timeout(15000)
  r=p.goto(url+'/',wait_until='domcontentloaded',timeout=45000)
  print(width,r.status,p.title(),flush=True)
  assert r.status==200
  loc=p.locator
  assert loc('script[data-quote-mode]').count()==1 and loc('#langSel option').count()==19,bad
  p.add_style_tag(content='html{scroll-behavior:auto!important}*{transition:none!important}')
  for l in (list(langs) if width==1440 else ['es','ar','zh','en']):
   loc('#langSel').select_option(l)
   p.wait_for_function('l=>document.documentElement.lang.split("-")[0]===l',arg=l)
   assert loc('html').get_attribute('dir')==('rtl' if l in ['ar','ur','fa'] else 'ltr')
   assert loc('#placeOrder').text_content()==langs[l]['wa.open']
   assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),l
   if l in ('es','ar','zh','en'):p.screenshot(path=folder/f'{width}-{l}.png')
  loc('#langSel').select_option('en')
  p.wait_for_function('document.documentElement.lang==="en"')
  if width==1440:
   images=p.evaluate('''async()=>{const imgs=[...document.images].filter(i=>i.hasAttribute("src"));
   const done=await Promise.allSettled(imgs.map(i=>{i.loading="eager";return i.decode()}));
   return [imgs.length,new Set(imgs.map(i=>i.src)).size,done.filter(x=>x.status==="rejected").length]}''')
   assert images==[106,104,0],(images,bad)
   print('Image decode',images,flush=True)
  def submit(form,parts):
   box=loc(form)
   assert not box.locator('input[type=tel]').is_visible()
   with ctx.expect_page() as info:box.locator('[type=submit]').click()
   popup=info.value
   popup.wait_for_load_state()
   popup.close()
   expect(box.locator('.receipt')).to_have_attribute('data-state','draft')
   assert all(part in drafts[-1] for part in parts),(parts,drafts[-1])
   assert 'RFQ-' not in box.inner_text()
   assert 'W/N' not in drafts[-1] and '$3,000' not in drafts[-1]
  loc('.nav-cta').click()
  loc('#fType').select_option('uv');loc('#fDesign').fill('A&B + 玻璃');loc('#fQty').fill('3')
  submit('#quoteForm',['Quote','3','A&B + 玻璃','Glass'])
  p.screenshot(path=folder/f'{width}-draft.png')
  loc('#quoteClose').click()
  loc('.shop-card [data-proof="shop.x21mt"]').click()
  submit('#quoteForm',['Free Sample','31DU-X21M','× 3'])
  loc('#quoteClose').click()
  loc('[data-add="shop.x21mt"]').click();loc('#cartClose').click()
  loc('[data-add="shop.wn2t"]').click();loc('#cartItems [aria-label="Increase quantity"]').first.click()
  expect(loc('#cartTotal')).to_have_text('Price on request')
  assert '$' not in loc('#cartDrawer').inner_text()
  loc('#coMaterial').fill('Acrylic');loc('#coMessage').fill('Logo + sample')
  assert not loc('.pay-opts').is_visible()
  submit('#coForm',['Cart','31DU-X21M','× 2','31° Optical Deep Engraver — 2 Series','× 1','Acrylic','Logo + sample'])
  p.screenshot(path=folder/f'{width}-cart.png')
  assert len(drafts)==3 and not bad,bad
  report.append(dict(width=width,locales=19 if width==1440 else 4,drafts=len(drafts),errors=bad,images=images if width==1440 else None))
  (folder/'report.json').write_text(json.dumps(report,indent=2))
  print('PASS',width,flush=True);ctx.close()
 browser.close()
try:
 with sync_playwright() as pw:run(pw)
finally:
 if server:server.terminate();server.wait()
