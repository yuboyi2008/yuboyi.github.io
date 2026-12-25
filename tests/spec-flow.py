import json,subprocess,re
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
root=Path('qa/stage2');root.mkdir(exist_ok=True)
report=json.loads(Path('qa/missing-specs-report.json').read_bytes())
s=subprocess.Popen(['node','tests/server.mjs'],stdout=subprocess.PIPE,text=True)
try:
 url=s.stdout.readline().strip()
 with sync_playwright() as w:
  b=w.chromium.launch(channel='msedge',headless=True)
  p=b.new_page(viewport={'width':390,'height':844},reduced_motion='reduce')
  p.route('**/*',lambda r:r.continue_() if r.request.url.startswith(url+'/') else r.abort())
  p.set_default_timeout(7000)
  p.goto(url+'/#catalog')
  l=p.locator
  p.add_style_tag(content='html{scroll-behavior:auto!important}*{transition:none!important}')
  p.evaluate("()=>{const more=document.querySelector('#guideMore');for(let i=0;i<18&&!more.hidden;i++)more.click()}")
  expect(l('.guide-spec table')).to_have_count(report['total']-report['count'])
  result=l('[data-spec-request]').evaluate_all("""buttons=>buttons.map(x=>{
    if(x.closest('article').querySelector('table'))throw Error('empty table');
    x.click();const t=document.querySelector('#quoteTitle').textContent;
    document.querySelector('#quoteClose').click();
    return [x.dataset.source,t]})""")
  assert result==[[x['url'],'Request Full Spec Sheet & Sample Proof'] for x in report['items']]
  print('PASS missing CTA mapping and no empty table',len(result))
  l('[data-spec-request]').first.click()
  l('#fName').fill('Local QA');l('#fEmail').fill('qa@example.invalid')
  l('#quoteForm [type=submit]').click()
  expect(l('#quoteForm .receipt')).to_have_attribute('data-state','sent')
  receipt=p.request.get(url+'/__sent').json()[-1]
  assert report['items'][0]['url'] in receipt and 'Request full spec sheet & sample proof' in receipt
  print('PASS spec intent, retained source',report['items'][0]['id'])
  l('#quoteClose').click()
  for f in sorted(Path('i18n').glob('*.json')):
   d=json.loads(f.read_bytes())
   l('#langSel').select_option(f.stem)
   expect(l('#faq summary').first).to_have_text(d['faq.q1'])
   l('#guideSearch').fill('SX60Y')
   expect(l('[data-spec-request]').first).to_have_text(d['spec.request'])
   assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
   assert p.evaluate('document.documentElement.dir')==('rtl' if f.stem in ('ar','fa','ur') else 'ltr')
   if f.stem in ('zh','es','ar','en'):
    l('#directory').evaluate('n=>n.scrollIntoView()')
    p.screenshot(path=root/(f.stem+'.png'))
   l('#guideSearch').fill('X21M')
   l('.guide-spec summary').click()
   for name,val in d['specTerms'].items():
    if name=='设备类型':expect(l('.guide-spec table')).to_contain_text(val)
   print('PASS',f.stem)
  b.close()
finally:s.terminate();s.wait()
