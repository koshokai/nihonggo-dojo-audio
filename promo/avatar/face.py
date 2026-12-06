# 宣传视频的虚拟主持人（AI 生成的虚构人物，不对应任何真人）：SDXL base 1.0（CreativeML Open RAIL++-M，可商用），CPU 上生成几张候选
# 参数：promo/avatar/face.json（prompt、negative、seeds、宽高、步数）→ promo/avatar/face-<seed>.jpg，每张生成完就提交
import json, sys, time, subprocess, gc, torch
from diffusers import StableDiffusionXLPipeline
cfg = json.load(open(sys.argv[1], encoding='utf-8'))
torch.set_num_threads(4)
pipe = StableDiffusionXLPipeline.from_pretrained('stabilityai/stable-diffusion-xl-base-1.0', torch_dtype=torch.float32, use_safetensors=True, low_cpu_mem_usage=True)
with torch.no_grad():   # 先算好文本向量，再释放两个文本编码器（省 3GB 内存）
    pe, ne, pp, npool = pipe.encode_prompt(cfg['prompt'], negative_prompt=cfg['negative'], device='cpu', do_classifier_free_guidance=True)
pipe.text_encoder = pipe.text_encoder_2 = None; gc.collect()
for s in cfg['seeds']:
    t = time.time()
    img = pipe(prompt_embeds=pe, negative_prompt_embeds=ne, pooled_prompt_embeds=pp, negative_pooled_prompt_embeds=npool, width=cfg['w'], height=cfg['h'], num_inference_steps=cfg['steps'], guidance_scale=cfg.get('cfg', 6.0), generator=torch.Generator().manual_seed(s)).images[0]
    p = f'promo/avatar/face-{s}.jpg'; img.save(p, quality=92)
    print(s, round(time.time() - t), 's', flush=True)
    subprocess.run(f'git add {p} && git commit -qm "promo: avatar candidate {s} (SDXL, fictional person)" && git pull -q --rebase && git push -q', shell=True)
