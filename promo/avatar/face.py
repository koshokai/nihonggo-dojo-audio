# 宣传视频的虚拟主持人（AI 生成的虚构人物，不对应任何真人）：SDXL base 1.0（CreativeML Open RAIL++-M，可商用），CPU 上生成几张候选
# 参数：promo/avatar/face.json（prompt、negative、seeds、宽高、步数）→ promo/avatar/face-<seed>.jpg
import json, sys, time, torch
from diffusers import StableDiffusionXLPipeline
cfg = json.load(open(sys.argv[1], encoding='utf-8'))
torch.set_num_threads(4)
pipe = StableDiffusionXLPipeline.from_pretrained('stabilityai/stable-diffusion-xl-base-1.0', torch_dtype=torch.bfloat16, use_safetensors=True)
for s in cfg['seeds']:
    t = time.time()
    img = pipe(cfg['prompt'], negative_prompt=cfg['negative'], width=cfg['w'], height=cfg['h'], num_inference_steps=cfg['steps'], guidance_scale=cfg.get('cfg', 6.0), generator=torch.Generator().manual_seed(s)).images[0]
    img.save(f'promo/avatar/face-{s}.jpg', quality=92)
    print(s, round(time.time() - t), 's', flush=True)
