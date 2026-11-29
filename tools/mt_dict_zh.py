"""扩展词典（dict-more/）的中文释义：英文释义用开源翻译模型 opus-mt-en-zh（Helsinki-NLP，CC BY 4.0）机器翻译。
每个词条取前两个义项（每个义项前三个英文释义，用「; 」连起来）逐条翻译。网页上标「机器翻译，仅供参考」。
用法（GitHub Actions，dict-mt.yml）：python3 tools/mt_dict_zh.py <dict-more 目录> <分片> <分片数> <输出.json>   → {英文: 中文}
合并：python3 tools/mt_dict_zh.py merge <mt-zh-*.json…>   → 写回 dict-more/*.json（每行第 5 项 = 中文释义，第 6 项 = 1 表示机器翻译）"""
import glob, hashlib, json, sys
from pathlib import Path

def senses(ss):
    return ['; '.join(s[:3]) for s in ss[:2]]

def collect(d):
    u = set()
    for f in sorted(glob.glob(f'{d}/*.json')):
        for row in json.load(open(f, encoding='utf-8')):
            u.update(senses(row[2]))
    return sorted(u)

def clean_zh(t):
    t = t.strip().rstrip('。.')
    return t.replace(';', '；').replace(',', '，')

def translate(d, shard, n, out):
    from transformers import MarianMTModel, MarianTokenizer
    import torch
    torch.set_num_threads(4)
    todo = [t for t in collect(d) if int(hashlib.md5(t.encode()).hexdigest(), 16) % n == shard]
    name = 'Helsinki-NLP/opus-mt-en-zh'
    tok, model = MarianTokenizer.from_pretrained(name), MarianMTModel.from_pretrained(name).eval()
    res = {}
    B = 48
    for i in range(0, len(todo), B):
        batch = todo[i:i + B]
        enc = tok(batch, return_tensors='pt', padding=True, truncation=True, max_length=96)
        with torch.no_grad():
            gen = model.generate(**enc, num_beams=2, max_new_tokens=64)
        for src, t in zip(batch, tok.batch_decode(gen, skip_special_tokens=True)):
            res[src] = clean_zh(t)
        if i % (B * 40) == 0:
            print(f'{i}/{len(todo)}', flush=True)
    Path(out).write_text(json.dumps(res, ensure_ascii=False), encoding='utf-8')
    print('done', len(res))

def merge(files):
    mt = {}
    for f in files:
        mt.update(json.loads(Path(f).read_text(encoding='utf-8')))
    root = Path(__file__).resolve().parent.parent / 'dict-more'
    have = miss = 0
    for f in sorted(root.glob('*.json')):
        rows = json.loads(f.read_text(encoding='utf-8'))
        for row in rows:
            zh = [mt[s] for s in senses(row[2]) if mt.get(s)]
            row[4:] = (['；'.join(dict.fromkeys(zh)), 1] if zh else [])
            have += bool(zh); miss += not zh
        f.write_text(json.dumps(rows, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print('rows with Chinese', have, 'without', miss)

if __name__ == '__main__':
    if sys.argv[1] == 'merge':
        merge(sys.argv[2:])
    else:
        translate(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
