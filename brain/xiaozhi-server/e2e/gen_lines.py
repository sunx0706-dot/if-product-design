# 生成测试用的话：两个合成的声音（一个当主人、一个当不认识的人）念录声纹、定闹钟这些句子
import os, pathlib
HERE = str(pathlib.Path(__file__).resolve().parent)
BRAIN = str(pathlib.Path(__file__).resolve().parents[2])
import sherpa_onnx, wave, numpy as np, os, sys
sys.path.insert(0, BRAIN)
from eve.voiceprint import ENROLL_LINES
d = os.environ['EVE_TTS_MODEL_DIR'].rstrip('/') + '/'   # 中文多人合成模型 vits-icefall-zh-aishell3（解压后的文件夹）
tts = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(vits=sherpa_onnx.OfflineTtsVitsModelConfig(
    model=d+'model.onnx', lexicon=d+'lexicon.txt', tokens=d+'tokens.txt'), num_threads=2), rule_fsts=f'{d}phone.fst,{d}date.fst,{d}number.fst'))
lines = {'hello': '你好伊芙，今天过得怎么样', 'enroll': '记住我的声音', 'e0': ENROLL_LINES[0], 'e1': ENROLL_LINES[1], 'e2': ENROLL_LINES[2],
         'alarm': '帮我定一个明天早上七点半的闹钟', 'sad': '我今天有点难过'}
os.makedirs(HERE + '/say', exist_ok=True)
for sid, who in [(10, 'me'), (120, 'other')]:
    for k, t in lines.items():
        a = tts.generate(t, sid=sid, speed=1.0)
        x = np.array(a.samples, dtype=np.float32)
        n = int(len(x) * 16000 / a.sample_rate); x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)
        x = np.concatenate([np.zeros(4800), x, np.zeros(16000)])     # 前后留点静音（VAD 判断说完了）
        with wave.open(f'{HERE}/say/{who}_{k}.wav', 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())
print(sorted(os.listdir(HERE + '/say')))
