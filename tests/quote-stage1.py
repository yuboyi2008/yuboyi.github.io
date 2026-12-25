"""Actual form clicks through the local HTTP adapter. No live WhatsApp, Worker, or sales traffic."""
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
import subprocess, re
from playwright.sync_api import sync_playwright, expect
out=Path('qa/stage1')
out.mkdir(parents=True,exist_ok=True)
def check(pw,url):
    browser=pw.chromium.launch(channel='msedge',headless=True)
    for width,height in [(390,844),(768,1024),(1440,960)]:
        ctx=browser.new_context(viewport={'width':width,'height':height},reduced_motion='reduce',
            is_mobile=width==390,has_touch=width==390,service_workers='block')
        errors=[]; posted=[]; drafts=[]
        def intercept(route):
            req=route.request
            if req.url.startswith(url+'/'):
                if req.method=='POST':
                    assert req.url==url+'/api/quote?stage1'
                    posted.append(req.post_data_json)
                return route.continue_()
            if req.url.startswith('https://wa.me/8613585759870?text='):
                drafts.append(parse_qs(urlsplit(req.url).query)['text'][0])
                return route.fulfill(status=200,body='Offline draft',content_type='text/plain')
            return route.abort()
        ctx.route('**/*',intercept)
        ctx.add_init_script("window.QUOTE_MODE='worker';window.QUOTE_API_URL='/api/quote?stage1';window.QUOTE_TIMEOUT_MS=650")
        p=ctx.new_page()
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.set_default_timeout(8000)
        p.goto(url+'/#catalog',wait_until='domcontentloaded')
        p.add_style_tag(content='html{scroll-behavior:auto!important}*{transition:none!important}')
        l=p.locator
        def submit(intent,mode='ok',form='#quoteForm'):
            assert ctx.request.get(url+'/__mode/'+mode).ok
            f=l(form); receipt=f.locator('.receipt')
            n=len(posted)
            f.locator('[type=submit]').click()
            expect(receipt).to_have_attribute('data-state','sent' if mode=='ok' else 'fallback')
            assert len(posted)==n+1 and posted[-1]['intentType']==intent
            assert posted[-1]['website']==''
            if mode=='ok':
                ack=receipt.inner_text()
                lead=re.search('RFQ-[A-F0-9]{32}',ack)[0]
                delivery=ctx.request.get(url+'/__sent').json()[-1]
                assert '18' in ack and lead in delivery and intent in delivery
                assert f.locator('[type=submit]').is_disabled()
                print(width,intent,'HTTP receipt and delivery match',lead,flush=True)
                return delivery
            assert receipt.locator('a').is_visible()
            if width==390:p.screenshot(path=out/(intent+'-'+mode+'.png'))
            with ctx.expect_page() as ev:receipt.locator('a').click()
            ev.value.wait_for_load_state()
            ev.value.close()
            print(width,intent,mode,'WhatsApp draft intercepted',flush=True)
            return drafts[-1]
        l('.nav-cta').click()
        l('#fName').fill('Local QA');l('#fEmail').fill('qa@example.invalid')
        l('#fDesign').fill('A&B + 文字')
        assert 'A&B + 文字' in submit('Quote')
        l('#quoteClose').click()
        l('#guideSearch').fill('X21M')
        l('.guide-spec summary').click()
        l('.guide-spec .guide-proof').click()
        l('#proofMaterial').fill('Glass');l('#fQty').fill('2')
        sample=submit('Free Sample')
        assert all(x in sample for x in ['X21M','Glass','× 2','https://www.31du.com/?list_','#catalog'])
        l('#quoteClose').click()
        l('.guide-cart').click();l('#cartClose').click()
        l('#guideSearch').fill('Z5X');l('.guide-cart').click()
        l('#coName').fill('QA Cart');l('#coWhats').fill('+12025550123');l('#coMessage').fill('Samples + A&B')
        for mode in ['fail','ok']:
            text=submit('Cart',mode,'#coForm')
            assert len(posted[-1]['items'])==2 and all(i.get('sourceUrl','').startswith('https://www.31du.com/?list_') for i in posted[-1]['items'])
            assert all(x in text for x in ['X21M','Z5X','Samples + A&B'])
        l('#cartClose').click()
        l('#guideTabs button:nth-child(4)').click()
        l('#guidePanel [href="#distributor"]').click()
        expect(l('#fChannel')).to_be_visible()
        assert l('#fDesign').input_value()==''
        l('#quoteClose').click()
        l('#quote > [data-distributor]').click()
        assert l('#fCountry').evaluate('n=>n.required') and not l('#fQty').is_visible()
        assert not l('#quoteForm').evaluate('n=>n.checkValidity()')
        l('#fChannel').select_option('OEM / ODM');l('#fAnnual').fill('120')
        l('#fCountry').fill('Germany');l('#fDesign').fill('A&B + 型号 X21M')
        if width==390:
            l('#quoteDialog').evaluate('n=>n.scrollTop=0')
            p.screenshot(path=out/'dealer-form.png')
        for mode in ['timeout','ok']:
            text=submit('Distributor',mode)
            for val in ['OEM / ODM','120','Germany','A&B + 型号 X21M','#distributor','qa@example.invalid']:
                assert val in text,val
            assert posted[-1]['annualQuantity']==120 and posted[-1]['items']==[]
        l('#quoteClose').click()
        l('.nav-cta').click()
        assert not l('#fChannel').is_visible() and l('#fQty').is_visible()
        assert not l('#fCountry').evaluate('n=>n.required')
        assert l('#fDesign').input_value()=='A&B + 文字'
        assert l('#quoteDialog').evaluate('n=>n.scrollWidth<=n.clientWidth+1')
        assert not errors and len(drafts)==2 and len(posted)==6,errors
        print('PASS',width,'6 requests, 2 intercepted fallback drafts, no browser errors',flush=True)
        ctx.close()
    browser.close()
if __name__=='__main__':
    server=subprocess.Popen(['node','tests/server.mjs'],stdout=subprocess.PIPE,text=True)
    try:
        url=server.stdout.readline().strip()
        print('Local only',url,flush=True)
        with sync_playwright() as pw:check(pw,url)
    finally:server.terminate();server.wait()
