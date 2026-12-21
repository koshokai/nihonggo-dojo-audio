# 宣传视频的环境音和音效（Wikimedia Commons，只要 CC0 / 公有领域 / CC BY）：
#  1) promo/sfx-queries.json 里的关键词 → 搜索结果写进 promo/sfx-cand.json（标题、许可、作者、时长），供挑选
#  2) promo/sfx.json 里挑好的（id、title、author、license、page）→ 下载转成 promo/sfx/<id>.mp3（单声道，最长 90 秒）
import json, os, re, subprocess, time, urllib.parse, urllib.request
UA = 'NihongoDojo/1.0 (https://koshokai.github.io/nihonggo-dojo/; sound credits shown in the video)'
OK = re.compile(r'^(CC0|Public domain|CC BY [\d.]+)$')
def get(url):
    for k in range(6):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': '*/*'}), timeout=120).read()
        except Exception as e:
            print('retry', k, e)
            if k == 5: raise
            time.sleep(10 * (k + 1))
api = lambda **p: json.loads(get('https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode({**p, 'format': 'json'})))
strip = lambda s: re.sub(r'\s+', ' ', re.sub('<[^>]+>', '', s or '')).strip()
if os.path.exists('promo/sfx-queries.json'):
    out, seen = [], set()
    for q in json.load(open('promo/sfx-queries.json', encoding='utf-8')):
        if q.startswith('Category:'):  # 分类：取里面的文件，再往下一层子分类
            pages, cats = [], [q]
            sub = api(action='query', list='categorymembers', cmtitle=q, cmtype='subcat', cmlimit=30).get('query', {}).get('categorymembers', [])
            cats += [c['title'] for c in sub][:12]
            for c in cats:
                r = api(action='query', generator='categorymembers', gcmtitle=c, gcmtype='file', gcmlimit=40, prop='imageinfo', iiprop='extmetadata|size|mediatype')
                pages += [dict(p, q=c) for p in (r.get('query', {}).get('pages', {}) or {}).values()]; time.sleep(1)
        else:
            r = api(action='query', generator='search', gsrsearch=q + ' filetype:audio', gsrnamespace=6, gsrlimit=25, prop='imageinfo', iiprop='extmetadata|size|mediatype')
            pages = list((r.get('query', {}).get('pages', {}) or {}).values())
        for p in pages:
            if p['title'].lower().rsplit('.', 1)[-1] not in ('ogg', 'oga', 'wav', 'mp3', 'flac', 'opus', 'webm'): continue
            i = p['imageinfo'][0]; m = i.get('extmetadata', {}); lic = m.get('LicenseShortName', {}).get('value', '')
            if p['title'] in seen or not OK.match(lic): continue
            seen.add(p['title'])
            out.append({'q': p.get('q', q), 'title': p['title'], 'license': lic, 'author': strip(m.get('Artist', {}).get('value'))[:80],
                        'dur': round(i.get('duration') or 0, 1), 'desc': strip(m.get('ImageDescription', {}).get('value'))[:160],
                        'page': 'https://commons.wikimedia.org/wiki/' + urllib.parse.quote(p['title'].replace(' ', '_'))})
        time.sleep(1.5)
    json.dump(out, open('promo/sfx-cand.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('candidates', len(out))
os.makedirs('promo/sfx', exist_ok=True)
for s in json.load(open('promo/sfx.json', encoding='utf-8')) if os.path.exists('promo/sfx.json') else []:
    dst = f"promo/sfx/{s['id']}.mp3"
    if os.path.exists(dst): continue
    if not OK.match(s['license']): print('skip license', s['id']); continue
    d = api(action='query', prop='imageinfo', iiprop='url', titles=s['title'])
    url = list(d['query']['pages'].values())[0]['imageinfo'][0]['url']
    raw = 'promo/sfx/_raw'; open(raw, 'wb').write(get(url))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', raw, '-t', '90', '-ac', '1', '-ar', '44100', '-b:a', '128k', dst], check=True)
    os.remove(raw); print(s['id'], os.path.getsize(dst) // 1024, 'KB'); time.sleep(2)
