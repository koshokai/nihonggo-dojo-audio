# 宣传视频的背景照片：按 promo/bg-photos.json（站内已在用的照片，作者和许可都在里面）从 Wikimedia Commons 取 2560 宽的版本 → promo/bg/<id>.jpg
import json, os, time, urllib.parse, urllib.request
UA = 'NihongoDojo/1.0 (https://koshokai.github.io/nihonggo-dojo/; photo credits shown in the video)'
def get(url):
    for k in range(6):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': '*/*'}), timeout=120).read()
        except Exception as e:
            print('retry', k, e)
            if k == 5: raise
            time.sleep(10 * (k + 1))
os.makedirs('promo/bg', exist_ok=True)
for p in json.load(open('promo/bg-photos.json', encoding='utf-8')):
    dst = f"promo/bg/{p['id']}.jpg"
    if os.path.exists(dst) and os.path.getsize(dst) > 10000: continue
    d = json.loads(get('https://commons.wikimedia.org/w/api.php?action=query&format=json&prop=imageinfo&iiprop=url|size&iiurlwidth=2560&titles=' + urllib.parse.quote(p['title'])))
    i = list(d['query']['pages'].values())[0]['imageinfo'][0]
    data = get(i['thumburl'])
    open(dst, 'wb').write(data)
    print(p['id'], i['width'], i['height'], len(data) // 1024, 'KB')
    time.sleep(2)
