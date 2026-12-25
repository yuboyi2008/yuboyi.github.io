"""Public catalog guard. No online translator or mutable model data."""
from pathlib import Path
import json,re,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'.github'))
import catalog_sync as sync
protected=re.compile(r'31 Degree Technology|31°|31度|UV|CO₂|CMYK\+W|One Pass|31duuv\.com|(?<![A-Za-z0-9])(?:[A-Z][A-Z0-9/-]*\d+[A-Z\d-]*|6090|2513|1613|2030|8025D?|3025|360C|320|150)(?![A-Za-z0-9])')
def check():
    guide=Path('guide.js').read_text('utf8')
    catalog=json.loads(sync.BLOCK.search(guide)[1])
    locales={p.stem:json.loads(p.read_bytes(),object_pairs_hook=sync.unique) for p in Path('i18n').glob('*.json')}
    assert set(locales)==set('en es fr de ar zh ru pl fa ur pt it nl tr th ms ja ko vi'.split())
    base=locales['en']
    terms=json.loads(Path('.github/market.json').read_bytes())['terms']
    for code,d in locales.items():
        assert d.keys()==base.keys() and len(d['dealer.options'])==6 and d['spec.request'].strip(),code
        for k,v in base.items():
            if not isinstance(v,str): continue
            for word in protected.findall(v):
                assert word in d[k],(code,k,word)
        for k,v in d['specTerms'].items():
            assert k in terms and v.strip() and '<' not in v,(code,k)
            assert sorted(protected.findall(terms[k]))==sorted(protected.findall(v)),(code,k)
            assert re.findall(r'\d+',terms[k])==re.findall(r'\d+',v),(code,k)
        assert all(d[f'faq.{letter}{i}'].strip() for i in range(1,9) for letter in 'qa')
    report=sync.missing_specs(guide)
    assert report==json.loads(Path('qa/missing-specs-report.json').read_bytes())
    assert len({m['id'] for m in report['items']})==report['count']
    print('PASS',len(locales),'locales,',len(catalog['terms']),'terms,',sum(len(d['specTerms']) for d in locales.values()),'localized overrides,',report['count'],'missing of',report['total'])
if __name__=='__main__':check()
