"""Build a reviewable snapshot from public CMS pages. No credentials or publishing here."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import time
from urllib.parse import urljoin
import warnings

from lxml import html
from PIL import Image, ImageOps
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

SITE = 'https://www.31du.com'
GROUPS = ('12', '13', '14', '40', '39')
PRODUCT = re.compile(r'/\?list_(\d+)/([A-Za-z0-9_-]{1,150})\.html')
GALLERY = 'https://ai.31du.com/downloads/gallery/'
IMAGE = re.compile(r'(?:/static/upload/image/|'+re.escape(GALLERY)+r')[\w./-]+\.(?:jpg|jpeg|png|webp)', re.I)
BLOCK = re.compile(r'/\*catalog\*/(.*?)/\*end-catalog\*/', re.S)
FACTS = set('产品型号 型号 设备类型 适用业务 应用方向 适用材料 应用材料 喷头方案 幅面信息 产品类型 结构形式 打印面积 打印高度 喷头配置 颜色配置 打印精度 打印速度 墨盒容量 整机功率 固化方式 外观版本 扩展方案 可参考材料 打印效果 结构特点 加工方式 功率信息 加工方向 加工幅面 激光功率 激光类型 适用电压'.split())
Image.MAX_IMAGE_PIXELS = 36000000
warnings.simplefilter('error', Image.DecompressionBombWarning)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def read(path):
    # urllib3 retries the request, but cannot resume a streamed response after headers.
    # Discard incomplete bytes and restart a bounded number of times on a broken stream.
    for attempt in range(3):
        try:
            return _read_once(path)
        except (requests.exceptions.ChunkedEncodingError, requests.exceptions.ContentDecodingError):
            if attempt == 2:
                raise
            time.sleep(0.5 * (2 ** attempt))


def _read_once(path):
    require(PRODUCT.fullmatch(path) or re.fullmatch(r'/\?list_\d+/', path)
            or (IMAGE.fullmatch(path) and '..' not in path), 'Unexpected source path')
    with requests.Session() as session:
        session.mount('https://', HTTPAdapter(max_retries=Retry(
            total=2, backoff_factor=0.6, status_forcelist=[429, 502, 503, 504],
            respect_retry_after_header=False)))
        with session.get(path if path.startswith(GALLERY) else SITE + path, timeout=(7, 22), allow_redirects=False, stream=True,
                         headers={'User-Agent': '31duuv.com catalog mirror/1.0'}) as r:
            require(r.status_code == 200, f'{path} HTTP {r.status_code}')
            limit = 16_000_000 if IMAGE.fullmatch(path) else 4_000_000
            buf = bytearray()
            for part in r.iter_content(65536):
                buf.extend(part)
                require(len(buf) <= limit, f'{path} too large')
            return bytes(buf)


def relative(value):
    url = urljoin(SITE + '/', value)
    require(url.startswith(SITE + '/'), 'Non-official URL in product card')
    return url[len(SITE):]


def clean(text):
    return ' '.join(text.split())


def document(data):
    return html.fromstring(data.decode('utf-8-sig'), parser=html.HTMLParser(no_network=True))


def cards(data, group):
    doc = document(data)
    require(not doc.xpath('//a[@rel="next" or contains(@href,"page=") or normalize-space(.)="下一页"][@href!="#" and @href!=""]'),
            f'Category {group} now has pagination, review before publishing')
    rows = []
    for card in doc.xpath('//a[.//img[@class="card-img-tops"]]'):
        path = relative(card.get('href', ''))
        match = PRODUCT.fullmatch(path)
        require(match and match[1] == group, 'Invalid product/category link ' + path)
        zh, en = (clean(card.xpath(f'string(.//p[@class="{cls}"])')) for cls in ('uvprint', 'uvprinter'))
        image = card.xpath('string(.//img[@class="card-img-tops"]/@src)')
        if not image.startswith(GALLERY):
            image = relative(image)
        require(zh and len(zh) <= 150 and IMAGE.fullmatch(image) and '..' not in image,
                'Incomplete card ' + path)
        rows.append(dict(path=path, slug=match[2], group=GROUPS.index(group), zh=zh, hint=en, image=image))
    require(rows, 'Empty category ' + group)
    return rows


def cases(data, market):
    rows = {}
    for a in document(data).xpath('//a[@href]'):
        zh = clean(a.text_content())
        if zh.endswith('行业') and re.fullmatch(r'(?:https://www\.31du\.com)?/\?list_\d+/', a.get('href')):
            path = relative(a.get('href'))
            require(path not in rows or rows[path] == zh, 'Conflicting industry labels ' + path)
            rows[path] = zh
    require(rows, 'No industry categories')
    missing = set(market['cases']) - rows.keys()
    require(not missing, f'Missing industry categories {sorted(missing)}')
    return [[path, zh, market['cases'].get(path, zh)] for path, zh in rows.items()]


def detail(data, row):
    doc = document(data)
    title = clean(doc.xpath('string(//h1[contains(@class,"product-title")])'))
    require(title == row['zh'], 'List/detail mismatch ' + row['path'])
    facts = {}
    for tr in doc.xpath('//table//tr'):
        cells = [clean(x.text_content()) for x in tr.xpath('./th|./td')]
        if len(cells) == 2 and cells[0] in FACTS and 0 < len(cells[1]) <= 250:
            if not re.search(r'https?://|[¥￥$]|元/|微信号|电话', cells[1]):
                facts.setdefault(*cells)
    return facts


def thumbnail(data):
    with Image.open(BytesIO(data), formats=['PNG', 'JPEG', 'WEBP']) as im:
        require(min(im.size) >= 48, 'Invalid product thumbnail')
        im.thumbnail((540, 400), Image.Resampling.LANCZOS)
        buf = BytesIO()
        ImageOps.exif_transpose(im).convert('RGBA').save(buf, 'WEBP', quality=84, method=6)
        return buf.getvalue()


def detail_photo(data):
    with Image.open(BytesIO(data), formats=['PNG','JPEG','WEBP']) as image:
        if image.width <= 540 and image.height <= 400:
            return None
        image = ImageOps.exif_transpose(image)
        image.thumbnail((1600,1600), Image.Resampling.LANCZOS)
        out = BytesIO()
        image.convert('RGBA').save(out,'WEBP',quality=89,method=5)
        return out.getvalue()


def unique(pairs):
    obj = {}
    for k, v in pairs:
        require(k not in obj, 'Duplicate mapping ' + k)
        obj[k] = v
    return obj


def english(row, rule):
    if rule.get('en'):
        return rule['en']
    hint = row['hint'].removeprefix('31Degree ')
    if re.fullmatch(r'[ -~]{4,125}', hint) and re.search(r'\d', hint):
        return hint
    # Retain the exact official name when no reliable English name is available.
    return row['zh']


def plan(root, fetch=read):
    market = json.loads((root/'.github/market.json').read_bytes(), object_pairs_hook=unique)
    require(set(market) == {'machines', 'cases', 'retired', 'terms'}, 'Invalid market file')
    guide = (root/'guide.js').read_text('utf8')
    require(len(BLOCK.findall(guide)) == 1, 'Invalid directory template')
    old = json.loads(BLOCK.search(guide)[1])
    known = {PRODUCT.fullmatch(m['path'])[2]: m for m in old['machines']}
    require(len(known) == len(old['machines']), 'Duplicate previous IDs')
    photos = {m['digest']: m['photo'] for m in known.values() if m.get('digest')}
    rows = [r for g in GROUPS for r in cards(fetch('/?list_' + g + '/'), g)]
    slugs = {r['slug'] for r in rows}
    require(len(rows) == len(slugs), 'Duplicate product ID in source')
    retired = set(market['retired'])
    require(not retired & slugs, 'Retired ID is active in the CMS')
    missing = known.keys() - slugs
    require(missing <= retired, 'Missing products, review IDs: ' + str(sorted(missing - retired)))
    require(not any(not known[k]['key'].startswith('cn.') for k in missing),
            'Shared store product removed. Review store and cart first.')
    groups = cases(fetch('/?list_18/'), market)
    files, report = {}, []
    for k in sorted(missing):
        report.append('Retired ' + k)

    def download(row):
        return detail(fetch(row['path']), row), fetch(row['image'])

    machines = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for row, (facts, raw) in zip(rows, pool.map(download, rows)):
            slug = row['slug']
            prev = known.get(slug, {})
            rule = market['machines'].get(slug, {})
            require(set(rule) <= {'key', 'en'}, 'Unexpected market fields ' + slug)
            key = rule.get('key', 'cn.' + slug)
            require(key == prev.get('key', 'cn.' + slug), 'Cart identity change ' + slug)
            require(not prev.get('facts') or facts, 'Product table disappeared ' + slug)
            sha = digest(raw)
            if sha not in photos:
                photos[sha] = sha[:20]
                files['assets/guide-' + photos[sha] + '.webp'] = thumbnail(raw)
            photo = photos[sha]
            filename = f'assets/guide-{photo}.webp'
            if filename not in files:
                with Image.open(root/filename) as im:
                    im.verify()
            hd = f'assets/guide-{photo}-hd.webp'
            if not (root/hd).exists() and hd not in files:
                large = detail_photo(raw)
                if large:
                    files[hd] = large
            en = english(row, rule)
            require(isinstance(en, str) and 0 < len(en.strip()) <= 150, 'Invalid name ' + slug)
            m = dict(key=key, group=row['group'], en=en, zh=row['zh'], path=row['path'],
                     photo=photo, digest=sha, facts=facts)
            machines.append(m)
            if not prev:
                report.append('NEW ' + slug + ' : check English name and image')
            elif m != prev:
                fields = ', '.join(k for k in m if prev.get(k) != m[k])
                report.append('Changed ' + slug + ' : ' + fields)
                if 'zh' in fields and prev['en'] == en:
                    report.append('Check English model mapping for ' + slug)
    require(len(set(m['key'] for m in machines)) == len(machines), 'Duplicate cart keys')
    if old['cases'] != groups:
        report.append('Industry links changed')
    if [m['key'] for m in machines] != [m['key'] for m in old['machines']]:
        report.append('Product order or inventory changed')
    terms = {}
    for m in machines:
        for pair in m['facts'].items():
            for value in pair:
                if re.search(r'[\u3400-\u9fff]', value):
                    if value not in market['terms']:
                        report.append('Needs English translation, showing original: ' + m['key'])
                    else:
                        terms[value] = market['terms'][value]
    payload = json.dumps(dict(machines=machines, cases=groups, terms=terms), ensure_ascii=False, indent=1)
    payload = payload.replace('<', r'\u003c').replace('*/', r'*\u002f')
    script = BLOCK.sub(lambda _: '/*catalog*/' + payload + '/*end-catalog*/', guide).encode()
    index = (root/'index.html').read_text('utf8')
    for resource, content in [('guide.js', script), ('guide.css', (root/'guide.css').read_bytes())]:
        index, n = re.subn(re.escape(resource) + r'\?v=[\w-]+', resource+'?v='+digest(content)[:12], index)
        require(n == 1, 'Missing or duplicate resource ' + resource)
    files.update({'guide.js':script, 'index.html':index.encode()})
    changed = {k:v for k,v in files.items() if not (root/k).exists() or (root/k).read_bytes() != v}
    report.insert(0, f'{len(rows)} products, {sum(bool(m["facts"]) for m in machines)} with text fields, '
                     f'{len(groups)} industries, {len(changed)} files changed')
    return changed, report


def missing_specs(script):
    data = json.loads(BLOCK.search(script)[1])
    missing = [{'id': PRODUCT.fullmatch(m['path'])[2], 'name': m['zh'], 'url': SITE+m['path']}
               for m in data['machines'] if not m['facts']]
    return {'catalogSha256':digest(BLOCK.search(script)[1].encode()), 'total':len(data['machines']),
            'count':len(missing), 'items':missing}


def apply(root, changes):
    # All validation completes before any changes. Publish assets before the entry point.
    for name, data in changes.items():
        dest = root/name
        temp = dest.with_suffix(dest.suffix + '.part')
        temp.write_bytes(data)
        temp.replace(dest)
    # QA output is intentionally excluded from the public catalog diff and Git staging.
    report = root/'qa/missing-specs-report.json'
    report.parent.mkdir(exist_ok=True)
    content = json.dumps(missing_specs((root/'guide.js').read_text('utf8')),ensure_ascii=False,indent=2).encode()
    if not report.exists() or report.read_bytes()!=content:
        tmp = report.with_suffix('.json.part')
        tmp.write_bytes(content)
        tmp.replace(report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true', help='Write validated candidate files to the working tree')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    changes, report = plan(root)
    print('\n'.join(report))
    if args.apply:
        apply(root, changes)
