# 找宣传视频能用的照片（在 GitHub 上跑，promo-bg.yml 手动运行时填 q）：Wikimedia Commons 搜索，只列 CC0 / 公有领域 / CC BY、宽 1600 以上的，
# 每个关键词出一张带编号的缩略图拼图 out/<n>.jpg 和清单 out/list.json（构建产物，不提交）
import io, json, os, re, sys, time, urllib.parse, urllib.request
from PIL import Image, ImageDraw
UA = 'NihongoDojo/1.0 (https://koshokai.github.io/nihonggo-dojo/; photo credits shown in the video)'
def get(u):
    for k in range(5):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=60).read()
        except Exception as e:
            print('retry', k, str(e)[:60], flush=True); time.sleep(8 * (k + 1))
os.makedirs('out', exist_ok=True); res = {}
strip = lambda s: re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', s or '')).strip()
for n, q in enumerate(x.strip() for x in sys.argv[1].split('|')):
    # cat:分类名 → 直接列分类里的图（搜索服务过载时用）
    G = {'generator': 'categorymembers', 'gcmtitle': 'Category:' + q[4:], 'gcmtype': 'file', 'gcmlimit': 200} if q.startswith('cat:') else {'generator': 'search', 'gsrnamespace': 6, 'gsrsearch': q + ' filetype:bitmap', 'gsrlimit': 50}
    if q.startswith('sub:'):   # sub:分类名 → 只列子分类的名字
        r = get('https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode({'action': 'query', 'format': 'json', 'list': 'categorymembers', 'cmtitle': 'Category:' + q[4:], 'cmtype': 'subcat', 'cmlimit': 300}))
        print('子分类', q[4:], [m['title'][9:] for m in json.loads(r or '{}').get('query', {}).get('categorymembers', [])]); continue
    for _ in range(4):   # 搜索服务过载时等一等再试
      r = get('https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode({'action': 'query', 'format': 'json', **G, 'prop': 'imageinfo', 'iiprop': 'url|size|extmetadata', 'iiurlwidth': 330, 'iiextmetadatafilter': 'LicenseShortName|Artist'}))
      if b'too-busy' not in (r or b''): break
      time.sleep(12)
    J = json.loads(r) if r else {}; P = J.get('query', {}).get('pages', {})
    if not P: print('空的返回：', (r or b'')[:300])
    L = []
    for p in sorted(P.values(), key=lambda p: p.get('index', 0)):
        if 'imageinfo' not in p or not re.search(r'\.(jpe?g|png)$', p['title'], re.I): continue
        i = p['imageinfo'][0]; m = i.get('extmetadata') or {}; lic = m.get('LicenseShortName', {}).get('value', '')
        if re.match(r'^(CC0|Public domain|CC BY [\d.]+)$', lic) and i['width'] >= 1600: L.append({'title': p['title'], 'author': strip(m.get('Artist', {}).get('value')), 'license': lic, 'page': i['descriptionurl'], 'w': i['width'], 'h': i['height'], 'th': i['thumburl']})
    print('全部', len(P), '合格', len(L), sorted({(p['imageinfo'][0].get('extmetadata') or {}).get('LicenseShortName', {}).get('value', '?') for p in P.values() if 'imageinfo' in p}))
    L = L[:30]; sh = Image.new('RGB', (5 * 330, max(1, (len(L) + 4) // 5) * 250), 'white'); d = ImageDraw.Draw(sh)
    for k, x in enumerate(L):
        b = get(x.pop('th'))
        if b:
            im = Image.open(io.BytesIO(b)).convert('RGB'); im.thumbnail((324, 244)); sh.paste(im, (k % 5 * 330, k // 5 * 250)); d.rectangle((k % 5 * 330, k // 5 * 250, k % 5 * 330 + 40, k // 5 * 250 + 24), fill='black'); d.text((k % 5 * 330 + 8, k // 5 * 250 + 6), str(k), fill='yellow')
        time.sleep(.2)
    sh.save(f'out/{n}.jpg'); res[q] = L; print('##', n, q, len(L))
    for k, x in enumerate(L): print('  ', k, x['title'], x['license'], f"{x['w']}x{x['h']}")
    json.dump(res, open('out/list.json', 'w'), ensure_ascii=False); time.sleep(1)
