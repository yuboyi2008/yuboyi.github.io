"""Build a responsive gallery without changing the reviewed CMS facts or cart keys."""
from pathlib import Path
from PIL import Image
from html import escape
import json,re,hashlib
PINS=json.loads(Path('.github/studio.json').read_bytes())
NOTES={
 'x21-a4-uv-printer':(
 'For the 2025 automatic X21, ask for a height-sensing and printhead protection demonstration. Test repeated passes on your artwork to check relief and alignment.',
 '2025 款全自动 X21 可演示自动测高与喷头防撞。建议用自己的图案测试重复叠印，确认浮雕层次与套印效果。'),
 '68':(
 'For the dual-rail 1613, ask about a vacuum bed for sheet work or a cylindrical fixture for round items. Confirm the options with your sample.',
 '1613 双导轨版可咨询板材吸风平台或圆柱治具。两者均需结合工件确认选配。'),
 'optistart-200-fiber-laser-marking-machine':(
 'Check your design against the 90 × 90 mm marking field. This air-cooled configuration uses USB. Confirm the lens and software for your order.',
 '该配置标刻范围为 90 × 90 mm，风冷，USB 接口。请按图案尺寸确认场镜和软件配置。')}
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
    shots.append((thumb,hd if Path(hd).exists() else thumb))
    buttons=[]
    for index,(small,large) in enumerate(shots,1):
        with Image.open(small) as im:
            w,h=im.size
        with Image.open(large) as im:
            width,height=im.size
            im.verify()
        label=escape(m['en'])+' · '+str(index)+' / '+str(len(shots))
        if index==1:
            first=large
            srcset=f' srcset="/{small} {w}w, /{large} {width}w" sizes="(max-width:760px) 90vw, 540px"' if width>w else ''
            hero=f'<img id="view" width="{width}" height="{height}" src="/{large}"{srcset} alt="{label}" fetchpriority="high">'
        buttons.append(f'<button type="button" data-full="/{large}" aria-pressed="{str(index==1).lower()}"><img width="{w}" height="{h}" loading="lazy" src="/{small}" alt="{label}"></button>')
    strip='<div class="strip">'+''.join(buttons)+'</div>' if len(shots)>1 else ''
    block=f'<figure><a class="zoom" href="/{first}" target="_blank" rel="noopener">{hero}<span aria-hidden="true">＋</span></a>{strip}</figure>'
    return block,first,NOTES[slug] if pin else None
