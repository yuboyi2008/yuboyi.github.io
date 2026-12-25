"""Run from repo root. Intercept all external navigation, including WhatsApp."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
import json,sys,subprocess
from urllib.parse import urlparse,parse_qs
live='--live' in sys.argv
out=Path('qa/du-doc')/('public' if live else 'local')
out.mkdir(parents=True,exist_ok=True)
server=None
if live:origin='https://31duuv.com'
else:
    server=subprocess.Popen(['node','tests/server.mjs'],stdout=subprocess.PIPE,text=True)
    origin=server.stdout.readline().strip()
pins=json.loads(Path('.github/studio.json').read_bytes())
refs={key:v for key,v in pins.items() if v.get('reference')}
def check(browser,width,lang):
    d=json.loads(Path('i18n',lang+'.json').read_bytes())
    ctx=browser.new_context(viewport={'width':width,'height':930},reduced_motion='reduce',service_workers='block')
    blocked=[]
    def route(r):
        if r.request.method=='GET' and r.request.url.startswith(origin+'/'):return r.continue_()
        # The public CDN inserts its metrics loader. Keep it offline, like all external traffic.
        url=urlparse(r.request.url)
        if (live and r.request.method=='GET' and r.request.resource_type=='script'
                and url.scheme=='https' and url.netloc=='static.cloudflareinsights.com'
                and url.path.startswith('/beacon.min.js/')):
            return r.abort()
        blocked.append((r.request.method,url.netloc,url.path))
        r.abort()
    ctx.route('**/*',route)
    p=ctx.new_page()
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.set_default_timeout(20000)
    loc=p.locator
    query='' if lang=='en' else '?lang='+lang
    def ready():
        p.wait_for_function('l=>document.documentElement.lang.split("-")[0]===l',arg=lang)
        p.add_style_tag(content='html{scroll-behavior:auto!important}')
    p.goto(origin+'/'+query+'#foil',wait_until='domcontentloaded',timeout=45000)
    ready()
    cards=loc('a.model-detail')
    assert cards.count()==loc('.model-jump').count()==8
    for sel in ('.model-detail','.model-jump'):
        assert all(urlparse(h).query==query[1:] for h in loc(sel).evaluate_all('els=>els.map(e=>e.href)'))
    loc('.model-detail').first.evaluate("el=>{el.scrollIntoView();scrollBy(0,-105)}")
    p.wait_for_timeout(300)
    p.screenshot(path=out/f'foil-{width}-{lang}.png')
    for slug,v in refs.items():
        if slug=='219':
            p.goto(origin+'/'+query+'#foil',wait_until='domcontentloaded')
            ready()
            loc('.model-detail[href*="/219.html"]').click()
        else:p.goto(origin+'/products/'+slug+'.html'+query,wait_until='domcontentloaded',timeout=45000)
        ready()
        assert p.url==origin+'/products/'+slug+'.html'+query
        assert loc('#notice').is_hidden() and loc('.ref-config caption').text_content()==d['ref.title']
        assert loc('.ref-config td').all_text_contents()==list(v['reference'].values())
        assert loc('.ref-config th').all_text_contents()==[d['ref.'+k] for k in v['reference']]
        assert loc('section>p').first.text_content()==d['studio.'+slug]
        assert loc('[data-key="spec.request"]').count()==1
        assert parse_qs(urlparse(loc('nav a').first.get_attribute('href')).query)['model']==[slug]
        assert slug+'.html' in parse_qs(urlparse(loc('#chat').get_attribute('href')).query)['text'][0]
        p.evaluate("async()=>Promise.all([...document.images].map(i=>{i.loading='eager';return i.decode()}))")
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(slug,width,p.evaluate("[...document.querySelectorAll('*')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).map(e=>[e.tagName,e.className,e.offsetWidth]).slice(0,8)"))
        if slug in ['217','219','218','221','294','sx60-conveyor-uv-printer','75']:
            p.screenshot(path=out/f'{slug}-{width}-{lang}.png',full_page=True)
        buttons=loc('.strip button')
        for b in buttons.all():
            b.click()
            assert loc('#view').get_attribute('src').endswith(b.get_attribute('data-full'))
            assert loc('figcaption').is_visible()==(b.get_attribute('data-packing') is not None)
            loc('.zoom').click()
            loc('dialog img').evaluate('i=>i.decode()')
            assert loc('dialog img').get_attribute('src').endswith(b.get_attribute('data-full'))
            p.keyboard.press('Escape')
        assert not errors and not blocked,(errors,blocked)
    loc('nav a').first.click()
    ready()
    expect(loc('#quoteDialog')).to_be_visible()
    assert '2030' in loc('#proofModel').inner_text()
    assert not errors and not blocked,(errors,blocked)
    print('PASS',width,lang,len(refs),'references, 8 links, galleries and proof',flush=True)
    ctx.close()
try:
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge')
        for w,l in [(1440,'en'),(390,'zh'),(768,'es'),(390,'ar')]:check(browser,w,l)
        browser.close()
finally:
    if server:server.terminate()
