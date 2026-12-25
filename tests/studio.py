"""No outbound sales calls. Measure navigation and decode all 74 product views."""
from pathlib import Path
import json,subprocess,statistics
from playwright.sync_api import sync_playwright,expect
out=Path('qa/release');out.mkdir(exist_ok=True,parents=True)
rows=json.loads(Path('catalog-public.json').read_bytes())['machines']
server=subprocess.Popen(['node','tests/server.mjs'],stdout=subprocess.PIPE,text=True)
origin=server.stdout.readline().strip()
try:
 with sync_playwright() as pw:
  browser=pw.chromium.launch(channel='msedge')
  times=[]
  for w,h in [(390,844),(768,1024),(1440,960)]:
   ctx=browser.new_context(viewport=dict(width=w,height=h),is_mobile=w==390,has_touch=w==390,reduced_motion='reduce')
   p=ctx.new_page()
   errors=[]
   p.on('pageerror',lambda e:errors.append(str(e)))
   p.on('response',lambda r:errors.append(r.url) if r.status>=400 else None)
   p.route('**/*',lambda r:r.continue_() if r.request.url.startswith(origin+'/') else r.abort())
   l=p.locator
   p.goto(origin+'/')
   times.append(dict(width=w,slug='home',**p.evaluate('''()=>{const t=performance.getEntriesByType('navigation')[0];return {ttfb:t.responseStart,load:t.loadEventEnd}}''')))
   for m in rows:
    slug=m['id']
    r=p.goto(origin+'/products/'+slug+'.html')
    assert r.status==200
    stats=p.evaluate('''async()=>{
     await Promise.all([...document.images].map(i=>{i.loading='eager';return i.decode()}))
     const t=performance.getEntriesByType('navigation')[0]
     return {ttfb:t.responseStart,load:t.loadEventEnd,decoded:performance.now(),overflow:document.documentElement.scrollWidth-innerWidth}
    }''')
    assert stats['overflow']<=1 and not errors,(w,slug,stats,errors)
    times.append(dict(width=w,slug=slug,**stats))
    if l('.strip').count():
     p.screenshot(path=out/f'{slug}-{w}.png',full_page=True)
     for btn in l('.strip button').all():
      btn.click()
      l('.zoom').click()
      l('dialog img').evaluate('i=>i.decode()')
      assert l('dialog img').get_attribute('src').endswith(btn.get_attribute('data-full'))
      p.keyboard.press('Escape')
     expect(l('dialog')).to_be_hidden()
   for lang in ['zh','ar','es','en']:
    p.goto(origin+'/products/x21-a4-uv-printer.html?lang='+lang)
    expect(l('#langSel')).to_have_value(lang)
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    assert l('html').get_attribute('dir')==('rtl' if lang=='ar' else 'ltr')
    assert p.evaluate("new URL(document.querySelector('#chat').href).searchParams.get('text').includes('x21-a4-uv-printer.html')")
    p.screenshot(path=out/f'gallery-{w}-{lang}.png')
   for i,slug in enumerate(['x21m-a4-uv-printer','z5x-uv-optical-deep-engraving-laser-marker'],1):
    p.goto(origin+'/products/'+slug+'.html')
    l('[data-key="cart.add"]').click()
    expect(l('.cart-item')).to_have_count(i)
   p.reload()
   expect(l('#cartCount')).to_have_text('2')
   assert not errors,errors
   ctx.close()
   group=[r for r in times if r['width']==w]
   print(w,len(group),'local ms median / p95 / max',[(k,*[round(x) for x in (statistics.median(v),sorted(v)[int(.95*len(v))],max(v))]) for k in ['ttfb','load','decoded'] for v in [[r[k] for r in group if k in r]]],flush=True)
  (out/'speed.json').write_text(json.dumps(times,indent=2))
  browser.close()
finally:server.terminate();server.wait()
