"""Round trip a signed, isolated asset delta through the actual release scripts."""
import json, shutil, sys, os, tempfile, subprocess, hmac, hashlib, uuid
from pathlib import Path
from lxml import html
sys.path.insert(0,'.github')
import public_assets as assets

base=Path.cwd()
original=json.loads(Path('catalog-public.json').read_bytes())
slug=next(m['id'] for m in original['machines'] if m['facts'])
items=[dict(ref=str(uuid.uuid4()),kind=k,title='Test '+v,url='https://www.31du.com/fixture-'+k,locale='en') for k,v in assets.KINDS.items()]
before=original.get('assets',{}).get(slug,[])
delta=dict(base=original['catalogSha256'],changes=[],assets=[dict(id=slug,before=before,after=before+items)])
if len(sys.argv)>1:
    delta=json.loads(Path(sys.argv[1]).read_bytes())
    slug=delta['assets'][0]['id']
for invalid in [dict(items[0],price=1),dict(items[0],url='https://www.31du.com.invalid/download'),dict(items[0],title='RMB 500'),dict(items[0],url='https://ai.31du.com/api/commerce'),dict(items[0],url='https://31duuv.com/download?token=bad')]:
    try:assets.validate([invalid])
    except ValueError:continue
    raise AssertionError('Untrusted data permitted')
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    for d in ['.github','i18n','assets','tests','workers']:
        shutil.copytree(d,root/d,ignore=shutil.ignore_patterns('__pycache__'))
    for p in base.iterdir():
        if p.is_file() and p.suffix in ['.json','.py','.css','.js','.html','.mjs']:shutil.copyfile(p,root/p.name)
    (root/'qa').mkdir()
    def apply(d):
        raw=json.dumps(d,ensure_ascii=False)
        rid=str(uuid.uuid4());key='test-only-signing-key-for-release-contract'
        sig=hmac.new(key.encode(),(rid+'.'+raw).encode(),hashlib.sha256).hexdigest()
        env=dict(os.environ,REQUEST_ID=rid,PUBLIC_DELTA=raw,DELTA_SIGNATURE=sig,CATALOG_SIGNING_KEY=key)
        subprocess.run([sys.executable,'.github/review.py'],cwd=root,env=env,check=True)
        for f in ['build.py','tests/site_gate.py','tests/catalog_locales.py']:
            subprocess.run([sys.executable,f],cwd=root,check=True)
        assert subprocess.check_output([sys.executable,'.github/review.py','--summary'],cwd=root).startswith(b'0-1-0-0-')
        return json.loads((root/'catalog-public.json').read_bytes())
    new=apply(delta)
    assert new['catalogSha256']!=original['catalogSha256']
    page=root/'products'/(slug+'.html')
    assert html.fromstring(page.read_bytes()).xpath('//aside//a/@href')==[r['url'] for r in delta['assets'][0]['after']]
    if len(sys.argv)>1:
        from playwright.sync_api import sync_playwright
        server=subprocess.Popen(['node','tests/server.mjs'],cwd=root,stdout=subprocess.PIPE,text=True)
        try:
            origin=server.stdout.readline().strip()
            with sync_playwright() as pw:
                browser=pw.chromium.launch(channel='msedge',headless=True)
                for w in [1440,390]:
                    tab=browser.new_page(viewport={'width':w,'height':920})
                    tab.route('**/*',lambda r:r.continue_() if r.request.url.startswith(origin+'/') else r.abort())
                    tab.goto(origin+'/products/'+slug+'.html')
                    tab.locator('#resources').scroll_into_view_if_needed()
                    assert tab.locator('#resources a').is_visible()
                    assert tab.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                    tab.screenshot(path='qa/stage4/asset-'+str(w)+'.png')
                browser.close()
        finally:server.terminate();server.wait()
    entry=delta['assets'][0]
    undo=dict(base=new['catalogSha256'],changes=[],assets=[dict(id=slug,before=entry['after'],after=entry['before'])])
    assert apply(undo)==original
    print('PASS signed public resources, HTML check, changed count 1, reviewed removal restores prior digest',slug)
