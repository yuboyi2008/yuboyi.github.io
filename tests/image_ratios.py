"""Measure rendered artwork, not just HTML dimensions. No external writes."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json, subprocess, sys
live = '--live' in sys.argv
phase = 'public' if live else 'before' if '--before' in sys.argv else 'fixed'
folder = Path('qa/ratios')
folder.mkdir(parents=True,exist_ok=True)
server = None
if live:
    url = 'https://31duuv.com/'
else:
    server = subprocess.Popen(['node','tests/server.mjs'], stdout=subprocess.PIPE,text=True)
    url = server.stdout.readline().strip()+'/'
def measure(page,width):
    page.goto(url,wait_until='load',timeout=60000)
    page.add_style_tag(content='html{scroll-behavior:auto!important}')
    for section in ['laser','uv','foil']:
        el = page.locator('#'+section+' .hero-img img')
        el.evaluate("async i=>{i.scrollIntoView({block:'center'});await i.decode()}")
        size = el.evaluate("""i=>{
            const r=i.getBoundingClientRect(), target=r.width*i.naturalHeight/i.naturalWidth;
            return {source:i.getAttribute('src'), original:[i.naturalWidth,i.naturalHeight],
                display:[r.width,r.height],error:Math.abs(r.height-target),
                blockHeight:Math.round(i.closest('section').offsetHeight)};
        }""")
        rows.append(dict(width=width,section=section,**size))
        if width in [390,768,1440] and (section=='laser' or width==390 and phase!='before'):
            el.screenshot(path=folder/f'{phase}-{section}-{width}.png',timeout=15000)
    print(width,[(r['section'],r['display'],r['blockHeight']) for r in rows[-3:]],flush=True)
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    if phase!='before':
        bad=page.evaluate("""async()=>{
            const imgs=Array.from(document.images).filter(i=>i.hasAttribute('src'));
            await Promise.all(imgs.map(i=>{i.loading='eager';return i.decode()}));
            return imgs.filter(i=>{
              const css=getComputedStyle(i),r=i.getBoundingClientRect();
              return css.objectFit==='fill' && r.width>0 && Math.abs(r.width*i.naturalHeight/i.naturalWidth-r.height)>1
            }).map(i=>i.getAttribute('src'))
        }""")
        assert not bad,(width,bad)
rows=[]
try:
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge')
        for w in ([390,768,1440] if phase=='before' else [320,390,768,1024,1440,1920]):
            page=browser.new_page(viewport={'width':w,'height':900},is_mobile=w<600,has_touch=w<600,reduced_motion='reduce')
            measure(page,w)
            page.close()
        browser.close()
    (folder/(phase+'.json')).write_text(json.dumps(rows,indent=2))
    if phase!='before':assert all(r['error']<1 for r in rows),rows
finally:
    if server:server.terminate();server.wait()
