from pathlib import Path
from playwright.sync_api import sync_playwright,expect
import subprocess,json
out=Path('qa/stage3');out.mkdir(exist_ok=True)
server=subprocess.Popen(['node','tests/server.mjs'],stdout=subprocess.PIPE,text=True)
url=server.stdout.readline().strip()
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(channel='msedge',headless=True)
  for w,h in [(1440,960),(768,1024),(390,844)]:
   ctx=b.new_context(viewport=dict(width=w,height=h),is_mobile=w==390,has_touch=w==390,reduced_motion='reduce')
   ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith(url+'/') else r.abort())
   p=ctx.new_page()
   errors=[]
   p.on('pageerror',lambda e:errors.append(str(e)))
   p.on('response',lambda r:errors.append([r.status,r.url]) if r.status>=400 else None)
   p.set_default_timeout(10000)
   for lang in ['en','es','ar','zh']:
    l=p.locator
    p.goto(url+'/?lang='+lang,wait_until='networkidle')
    expect(l('html')).to_have_attribute('dir','rtl' if lang=='ar' else 'ltr')
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    p.screenshot(path=out/f'home-{w}-{lang}.png')
    l('#guideSearch').fill('X21M')
    l('.guide-spec summary').click()
    p.wait_for_function("location.search.includes('model=')")
    p.reload(wait_until='networkidle')
    expect(l('.guide-spec[open]')).to_have_count(1)
    l('.guide-machine:has(.guide-spec[open]) .guide-permalink').click()
    p.wait_for_url('**/products/**');p.reload(wait_until='networkidle')
    expect(l('#langSel')).to_have_value(lang)
    expect(l('h1')).to_contain_text('X21M')
    expect(l('table')).to_be_visible()
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1 && document.querySelector("figure img").naturalWidth>0')
    p.screenshot(path=out/f'product-{w}-{lang}.png')
    l('nav a').first.click()
    expect(l('#quoteDialog')).to_be_visible()
    expect(l('#proofModel')).to_contain_text('X21M')
    p.goto(url+'/products/331.html?lang='+lang,wait_until='networkidle')
    assert not l('table').count()
    l('[data-key="cart.add"]').click()
    expect(l('.cart-item')).to_have_count(1)
    expect(l('.cart-item')).to_contain_text('SX60Y')
    assert not errors,errors
    print('PASS',w,lang,'home, reload, product, sample, missing specs, cart',flush=True)
   ctx.close()
  b.close()
finally:server.terminate();server.wait()
