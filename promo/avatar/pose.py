# 推广图的虚拟人物（AI 生成的虚构人物）摆不同姿势：SDXL base 1.0 + IP-Adapter plus-face（Apache-2.0）用参考脸保持同一个人
# 参数：promo/avatar/poses.json、姿势名 → promo/avatar/pose-<姿势>-<seed>.jpg，每张生成完就提交
import json, sys, time, subprocess, gc, torch
from PIL import Image
from diffusers import StableDiffusionXLPipeline
from transformers import CLIPVisionModelWithProjection
cfg = json.load(open(sys.argv[1], encoding='utf-8')); name = sys.argv[2]
P = cfg['poses'][name]; P = P if isinstance(P, dict) else {'prompt': P}   # 姿势：一句描述，或 {prompt, seeds}
REF = cfg.get('ref')   # 没有参考脸时不用 IP-Adapter（先定人物长相用）
torch.set_num_threads(4)
kw = {}
if REF:
    enc = CLIPVisionModelWithProjection.from_pretrained('h94/IP-Adapter', subfolder='models/image_encoder', torch_dtype=torch.float32)
    pipe = StableDiffusionXLPipeline.from_pretrained('stabilityai/stable-diffusion-xl-base-1.0', image_encoder=enc, torch_dtype=torch.float32, use_safetensors=True, low_cpu_mem_usage=True)
    pipe.load_ip_adapter('h94/IP-Adapter', subfolder='sdxl_models', weight_name='ip-adapter-plus-face_sdxl_vit-h.safetensors')
    pipe.set_ip_adapter_scale(cfg['ip_scale'])
    kw['ip_adapter_image'] = Image.open('promo/avatar/' + REF).convert('RGB').crop(tuple(cfg['ref_box'])).resize((224, 224))
else:
    pipe = StableDiffusionXLPipeline.from_pretrained('stabilityai/stable-diffusion-xl-base-1.0', torch_dtype=torch.float32, use_safetensors=True, low_cpu_mem_usage=True)
prompt = P['prompt'] + ', ' + cfg['base']   # 姿势放前面（CLIP 只读前 77 个词元，放后面会被截掉）
with torch.no_grad():   # 先算好文本向量，再释放两个文本编码器（省内存）
    pe, ne, pp, npool = pipe.encode_prompt(prompt, negative_prompt=cfg['negative'], device='cpu', do_classifier_free_guidance=True)
pipe.text_encoder = pipe.text_encoder_2 = None; gc.collect()
for s in P.get('seeds', cfg['seeds']):
    t = time.time()
    img = pipe(prompt_embeds=pe, negative_prompt_embeds=ne, pooled_prompt_embeds=pp, negative_pooled_prompt_embeds=npool, **kw, width=cfg['w'], height=cfg['h'], num_inference_steps=cfg['steps'], guidance_scale=cfg['cfg'], generator=torch.Generator().manual_seed(s)).images[0]
    p = f'promo/avatar/pose-{name}-{s}.jpg'; img.save(p, quality=92)
    print(name, s, round(time.time() - t), 's', flush=True)
    subprocess.run(f'git add {p} && git commit -qm "promo: avatar pose {name} {s}" && for i in 1 2 3 4 5; do git pull -q --rebase && git push -q && break; sleep $((RANDOM % 20 + 5)); done', shell=True)
