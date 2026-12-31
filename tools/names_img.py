"""「这个日语叫什么？」的照片：按 names/queries.json（{id: {q: 搜索词, w: 日语词, wp?: 维基百科条目名, file?: 指定的 File: 名}}）
在 Wikimedia Commons 找一张自由授权的照片（有 wp 就先用那个条目的首图：动物、植物这些词，条目首图最有代表性；
wp 写英语版条目名，别的语言写「ja:条目名」；首图不能用再按 q 搜），缩成 720px 宽的 webp 存到 names/img/<id>.webp，
出处和授权写进 names/img/credits.json。已经下载过、搜索词和指定文件都没变的跳过。
names-img.yml 调用：python3 tools/names_img.py"""
import io
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

UA = 'NihongoDojo/1.0 (https://koshokai.github.io/nihonggo-dojo/; photo credits shown on site)'   # 和文章照片 fetch_photos.py 一样：带网站地址的标识不容易被 Wikimedia 限流
ROOT = Path(__file__).resolve().parent.parent
Q = json.loads((ROOT / 'names' / 'queries.json').read_text(encoding='utf-8'))
OUT = ROOT / 'names' / 'img'
OUT.mkdir(parents=True, exist_ok=True)
CF = OUT / 'credits.json'
cred = json.loads(CF.read_text(encoding='utf-8')) if CF.exists() else {}
# 看过之后觉得不对、删掉的照片（File: 标题）：以后不再选它们
RJ = ROOT / 'names' / 'reject.json'
REJECT = set(json.loads(RJ.read_text(encoding='utf-8'))) if RJ.exists() else set()
OK_LIC = re.compile(r'^(CC0|CC BY(-SA)? [1-4]\.[05]|CC BY(-SA)? [1-4]\.[05] \w+|Public domain|PD.*)$', re.I)
WHY = []   # 最近一次 info() 里没通过的照片和原因（没找到照片时打印出来，方便换条目或搜索词）


_last, _gap = {}, {}
# Actions 里限定时间（NAMES_IMG_MINUTES），到点停下来，让后面的步骤把已经下载的提交掉（被限流时一次下不完，下次接着下）
BUDGET = bool(os.environ.get('NAMES_IMG_MINUTES'))
STOP = time.time() + float(os.environ.get('NAMES_IMG_MINUTES') or 0) * 60


def get(url, tries=12):
    # Wikimedia 请求太快会返回 429：同一个主机的请求之间至少隔 3 秒，429 时按 Retry-After 等（没有就指数退避），
    # 并把这个主机的间隔加长；不带 Accept 的请求更容易被当成机器人限流
    host = urllib.parse.urlparse(url).netloc
    base = 3.0
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': '*/*'})
    for i in range(tries):
        if BUDGET and time.time() > STOP:
            return None
        wait = _last.get(host, 0) + _gap.get(host, base) - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[host] = time.time()
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            _gap[host] = max(base, _gap.get(host, base) * 0.95)
            return data
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                print(f'  {e}')
                return None
            if e.code == 429:
                _gap[host] = min(_gap.get(host, base) * 1.5, 20)
            ra = e.headers.get('Retry-After', '')
            w = (int(ra) if ra.isdigit() else min(5 * 2 ** i, 120)) + 1 + i
            print(f'  {e.code} {host}，{w} 秒后再试', flush=True)
            time.sleep(w)
        except Exception as e:
            print(f'  {e}，{5 * (i + 1)} 秒后再试')
            time.sleep(5 * (i + 1))
    return None


def api(params):
    d = get('https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode({**params, 'format': 'json', 'formatversion': 2}))
    r = json.loads(d) if d else {}
    if r.get('error'):   # 限流时有的接口不返回 429，而是 200 + error（看起来像「没有结果」）
        print('  接口错误：', r['error'].get('code'))
    return r


def info(titles):
    d = api({'action': 'query', 'titles': '|'.join(titles), 'prop': 'imageinfo', 'iiprop': 'url|extmetadata|size|mime', 'iiurlwidth': 960})   # 用标准尺寸 960（有缓存），下载后再缩成 720；非标准尺寸要现场生成，容易被 429
    out = {}
    WHY[:] = [] if d else ['请求失败']
    for p in d.get('query', {}).get('pages', []):
        ii = (p.get('imageinfo') or [None])[0]
        if not ii or ii.get('mime') not in ('image/jpeg', 'image/png', 'image/webp'):
            WHY.append(f"{p.get('title')}: {ii.get('mime') if ii else '没有这个文件'}")
            continue
        m = ii.get('extmetadata', {})
        lic = m.get('LicenseShortName', {}).get('value', '')
        by = re.sub(r'<[^>]+>', '', m.get('Artist', {}).get('value', '')).strip() or 'Wikimedia Commons'
        if not OK_LIC.match(lic) or ii.get('width', 0) < 500:
            WHY.append(f"{p.get('title')}: {lic or '没有授权信息'} {ii.get('width', 0)}px")
            continue
        # 缩略图地址现在是 thumb.wikimedia.org，换成 upload.wikimedia.org（同样的路径），去掉 ?utm_… 参数
        thumb = re.sub(r'^https://thumb\.wikimedia\.org/', 'https://upload.wikimedia.org/', ii['thumburl'].split('?')[0])
        out[p['title']] = {'thumb': thumb, 'url': ii['descriptionurl'], 'lic': lic, 'by': by[:80], 'w': ii['width'], 'h': ii['height']}
    return out


def search(q):
    d = api({'action': 'query', 'list': 'search', 'srsearch': q + ' filetype:bitmap', 'srnamespace': 6, 'srlimit': 12})
    return [r['title'] for r in d.get('query', {}).get('search', [])]


def lead_image(wp):
    lang, title = wp.split(':', 1) if re.match(r'^[a-z]{2,3}:', wp) else ('en', wp)
    d = get(f'https://{lang}.wikipedia.org/w/api.php?' + urllib.parse.urlencode({'action': 'query', 'prop': 'pageimages', 'piprop': 'name', 'redirects': 1, 'titles': title, 'format': 'json', 'formatversion': 2}))
    pages = (json.loads(d) if d else {}).get('query', {}).get('pages', [])
    name = pages[0].get('pageimage') if pages else None
    return 'File:' + name.replace('_', ' ') if name else None


changed = 0
for id_, o in Q.items():
    if BUDGET and time.time() > STOP:
        print('到时间了，先停下（剩下的下次再下）')
        break
    if o.get('skip'):   # 不配照片（例如是人物的词）：删掉已有的
        if cred.pop(id_, None) or (OUT / f'{id_}.webp').exists():
            (OUT / f'{id_}.webp').unlink(missing_ok=True)
            CF.write_text(json.dumps(cred, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
            changed += 1
        continue
    key = o.get('file') or ('wp:' + o['wp'] if o.get('wp') else o['q'])
    if (OUT / f'{id_}.webp').exists() and cred.get(id_, {}).get('key') == key and cred[id_].get('file') not in REJECT:
        continue
    print(id_, key)
    # 别的词已经用了的照片不再选（例如两个过年的词搜到同一张）
    taken = {v.get('file') for k, v in cred.items() if k != id_}
    cands, ok = [], {}
    if o.get('file'):
        cands = [o['file'] if o['file'].startswith('File:') else 'File:' + o['file']]
    elif o.get('wp'):
        t = lead_image(o['wp'])
        cands = [t] if t and t not in taken and t not in REJECT else []
    ok = info(cands[:12]) if cands else {}
    if not ok and not o.get('file'):
        cands = [t for t in (search(o['q']) or search(o['w'])) if t not in taken and t not in REJECT]
        ok = info(cands[:12]) if cands else {}
    # 搜索结果的顺序里第一张能用的（横图优先）
    pick = next((t for t in cands if t in ok and ok[t]['w'] >= ok[t]['h']), None) or next((t for t in cands if t in ok), None)
    if not pick:
        print('  没找到能用的照片', f'（候选 {len(cands)} 张）', '；'.join(WHY[:4]))
        if id_ in cred and cred[id_].get('key') != key:   # 换了搜索词却没找到：旧照片不对，删掉
            del cred[id_]; (OUT / f'{id_}.webp').unlink(missing_ok=True)
            CF.write_text(json.dumps(cred, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        continue
    data = get(ok[pick]['thumb'])
    if not data:
        continue
    p = Image.open(io.BytesIO(data)).convert('RGB')
    if p.width > 720:
        p = p.resize((720, round(p.height * 720 / p.width)), Image.LANCZOS)
    p.save(OUT / f'{id_}.webp', 'WEBP', quality=72, method=6)
    cred[id_] = {'key': key, 'file': pick, 'by': ok[pick]['by'], 'lic': ok[pick]['lic'], 'url': ok[pick]['url'],
                 'alt': [t for t in cands if t in ok and t != pick][:5]}
    print(f'  {pick} {ok[pick]["lic"]} {p.width}×{p.height}')
    changed += 1
    CF.write_text(json.dumps(cred, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    time.sleep(1)
print(f'新下载 {changed} 张，共 {len(cred)} 张')
