"""扩展词典（dict-more/）的中文释义：开源大模型 Qwen2.5-Instruct（Apache 2.0）看日语原词、读音、英文释义，写简短的中文释义。
用法：python3 tools/llm_dict_zh.py <dict-more 目录> <分片> <分片数> <输出.json> [--model Qwen/Qwen2.5-1.5B-Instruct] [--sample N]
输出 {"写法|读音": "中文释义"}。网页上标「机器翻译，仅供参考」。"""
import argparse, glob, hashlib, json, re, time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument('dir'); ap.add_argument('shard', type=int); ap.add_argument('n', type=int); ap.add_argument('out')
ap.add_argument('--model', default='Qwen/Qwen2.5-1.5B-Instruct'); ap.add_argument('--common', default=''); ap.add_argument('--sample', type=int, default=0); ap.add_argument('--batch', type=int, default=16)
a = ap.parse_args()

rows, seen = [], set()
# --common dict.json：常用词典里还没有中文释义的词条（第 5 项为空）
src = [a.common] if a.common else sorted(glob.glob(f'{a.dir}/*.json'))
for f in src:
    for ks, rs, ss, *more in json.load(open(f, encoding='utf-8')):
        if a.common and more[1:2] and more[1]:
            continue
        key = (ks[0] if ks else rs[0]) + '|' + rs[0]
        if key in seen:
            continue
        seen.add(key)
        if int(hashlib.md5(key.encode()).hexdigest(), 16) % a.n == a.shard:
            rows.append((key, ks, rs, ss))
if a.sample:
    import random
    random.seed(7); rows = random.sample(rows, a.sample)
out_p = Path(a.out)
res = json.loads(out_p.read_text(encoding='utf-8')) if out_p.exists() else {}
rows = [r for r in rows if r[0] not in res]
print(len(rows), 'to do', flush=True)

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
torch.set_num_threads(4)
tok = AutoTokenizer.from_pretrained(a.model); tok.padding_side = 'left'
model = AutoModelForCausalLM.from_pretrained(a.model, torch_dtype=torch.float32).eval()
SYS = '你是日汉词典编辑。根据日语词条和英文释义，写出简洁准确的简体中文释义：只写释义本身，2–12 个字为宜，多个意思用「；」隔开，最多三个。不要解释，不要拼音，不要重复日语原词，不要英文。年号、人名、地名、外来食物等专有名词：写中文通用名称；没有通用译名时直接用原词的汉字或音译，并在括号里注明类别，例如「平治（日本年号）」。'
def prompt(ks, rs, ss):
    en = ' / '.join('; '.join(s[:3]) for s in ss[:2])
    w = ks[0] if ks else rs[0]
    msgs = [{'role': 'system', 'content': SYS}, {'role': 'user', 'content': f'日语：{w}（{rs[0]}）\n英文释义：{en}\n中文释义：'}]
    return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
def clean(t):
    t = t.strip().split('\n')[0].strip('「」"\' 。.')
    t = re.sub(r'^(中文释义|释义)[:：]\s*', '', t)
    t = re.sub(r'\s*[;；,，、]\s*', '；', t)
    parts = [p for p in dict.fromkeys(x.strip() for x in t.split('；')) if p and not re.search(r'[A-Za-z]{3,}|[ぁ-ゟァ-ヿ]', p)]
    return '；'.join(parts[:3])
t0 = time.time()
for i in range(0, len(rows), a.batch):
    b = rows[i:i + a.batch]
    enc = tok([prompt(ks, rs, ss) for _, ks, rs, ss in b], return_tensors='pt', padding=True)
    with torch.no_grad():
        g = model.generate(**enc, max_new_tokens=32, do_sample=False, pad_token_id=tok.eos_token_id)
    outs = tok.batch_decode(g[:, enc['input_ids'].shape[1]:], skip_special_tokens=True)
    for (key, *_), o in zip(b, outs):
        z = clean(o)
        if z:
            res[key] = z
    if (i // a.batch) % 20 == 0:
        out_p.write_text(json.dumps(res, ensure_ascii=False), encoding='utf-8')
        print(f'{i + len(b)}/{len(rows)}  {(i + len(b)) / (time.time() - t0):.2f}/s', flush=True)
out_p.write_text(json.dumps(res, ensure_ascii=False), encoding='utf-8')
print('done', len(res), f'{time.time() - t0:.0f}s')
