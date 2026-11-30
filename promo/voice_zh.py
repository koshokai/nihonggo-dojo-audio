# 宣传动画的中文配音（MeloTTS，读法和网站其他中文录音一样）：python3 promo/voice_zh.py <台词.json> <输出目录>（需要 nihonggo-dojo-dev 的 tools 在 src/tools）
import json, sys, tempfile, shutil
from pathlib import Path
sys.path.insert(0, 'src/tools')
import gen_audio_melo as M
from melo.api import TTS
lines, out = sys.argv[1], Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
model = TTS(language='ZH', device='cpu'); spk = model.hps.data.spk2id['ZH']
state = M.zh_patch()
with tempfile.TemporaryDirectory() as tmp:
    wav = Path(tmp) / 'x.wav'
    for key, zh, *_ in json.load(open(lines, encoding='utf-8')):
        if M.synth_zh(model, spk, zh, wav, state, {}):
            shutil.copy(wav, out / f'{key}.wav'); print(key, 'ok', flush=True)
        else:
            print(key, 'FAILED', flush=True)
