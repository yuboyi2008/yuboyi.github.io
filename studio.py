"""Build a responsive gallery without changing the reviewed CMS facts or cart keys."""
from pathlib import Path
from PIL import Image
from html import escape
import json,re,hashlib
PINS=json.loads(Path('.github/studio.json').read_bytes())
def gallery(m,slug,thumb):
    pin=PINS.get(slug)
    shots=[]
    if pin:
        if (pin['digest'],pin['zh'])!=(m['digest'],m['zh']):raise ValueError('Recheck gallery for '+slug)
        for code in pin['photos']:
            if not re.fullmatch('[0-9a-f]{20}',code):raise ValueError(slug)
            path='assets/studio-'+code
            if hashlib.sha256(Path(path+'.webp').read_bytes()).hexdigest()[:20]!=code:raise ValueError(slug)
            shots.append((path+'-sm.webp',path+'.webp'))
    hd=thumb[:-5]+'-hd.webp'
    original=(thumb,hd if Path(hd).exists() else thumb)
    if not pin or not pin.get('sameView'):
        if pin and pin.get('reference'):shots.insert(0,original)
        else:shots.append(original)
    if not shots:raise ValueError('No machine view: '+slug)
    packing=pin.get('packing') if pin else None
    if packing and packing not in pin['photos']:raise ValueError(slug)
    buttons=[]
    for index,(small,large) in enumerate(shots,1):
        with Image.open(small) as im:
            w,h=im.size
        with Image.open(large) as im:
            width,height=im.size
            im.verify()
        crate=bool(packing and large=='assets/studio-'+packing+'.webp')
        if crate and index==1:raise ValueError(slug)
        label=('Wooden shipping crates · packing example' if crate else escape(m['en']))+' · '+str(index)+' / '+str(len(shots))
        mark=' data-packing' if crate else ''
        if index==1:
            first=large
            srcset=f' srcset="/{small} {w}w, /{large} {width}w" sizes="(max-width:760px) 90vw, 540px"' if width>w else ''
            hero=f'<img id="view" width="{width}" height="{height}" src="/{large}"{srcset} alt="{label}" fetchpriority="high">'
        buttons.append(f'<button type="button" data-full="/{large}"{mark} aria-pressed="{str(index==1).lower()}"><img width="{w}" height="{h}" loading="lazy" src="/{small}" alt="{label}"></button>')
    strip='<div class="strip">'+''.join(buttons)+'</div>' if len(shots)>1 else ''
    if packing:strip+='<figcaption hidden data-key="ref.crate">Crating example</figcaption>'
    block=f'<figure><a class="zoom" href="/{first}" target="_blank" rel="noopener">{hero}<span aria-hidden="true">＋</span></a>{strip}</figure>'
    return block,first,bool(pin)

def reference(slug,en):
    # The CMS stays authoritative. Older configuration notes never clear a missing-spec request.
    ref=PINS.get(slug,{}).get('reference')
    if not ref:return ''
    rows=[]
    for k,value in ref.items():
        if k not in {'feed','foil','area','height','port','width','length','maxThickness','rip','format'}:
            raise ValueError(slug)
        if not re.fullmatch(r'(?:[0-9,]+(?:(?:–| × )[0-9]+)? mm|USB(?: 2\.0)?|RIP|TIFF · JPEG · PDF)',value):
            raise ValueError('Invalid reference value for '+slug)
        rows.append(f'<tr><th scope="row" data-key="ref.{k}">{escape(en["ref."+k])}</th><td dir="ltr">{escape(value)}</td></tr>')
    return '<table class="ref-config"><caption data-key="ref.title">'+escape(en['ref.title'])+'</caption><tbody>'+''.join(rows)+'</tbody></table>'
