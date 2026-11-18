"""声纹：认出是谁在说话——主人、家人，还是不认识的人。

怎么接：小智服务端（xiaozhi-esp32-server）自带「声纹识别」，每句话转文字的同时把这句的录音
（16 kHz 单声道 wav）发给一个声纹服务认人。这里就是那个声纹服务（接口和它要的 voiceprint-api 一样：
`/voiceprint/health`、`/voiceprint/identify`），所以小智服务端不用改代码，配置里填上地址就行（见 README）。
认出来的人记在大脑里（`last_speaker`），这一句进到大脑时就按这个人的身份办事：
  - 还没录过任何声纹：谁说话都当主人（和以前一样）；
  - 录过以后：认出来是谁就是谁；认不出来就当访客，只能聊天、点歌。

录声纹：主人对伊芙说「记住我的声音」（或「记住我妈妈的声音」），伊芙请那个人跟着念三句话，
每句的录音算一个声纹特征，三句平均后存下。存的是特征（一串数字），不存录音；设了 EVE_DATA_KEY 时加密存。
算特征用 3D-Speaker 的中文声纹模型（sherpa-onnx 跑，CPU 就够）：EVE_VOICEPRINT_MODEL 指向模型文件。
"""
import io
import math
import time
import wave

from . import presence

ENROLL_LINES = ['今天天气不错，我们出去走走吧。', '伊芙，帮我看看明天有什么安排。', '提醒我晚上八点给家里打个电话。']
ENROLL_MIN_SEC = 1.0          # 太短的一句（「嗯」「好」）不算
ENROLL_WINDOW = 180           # 说「记住我的声音」以后 3 分钟内念完
BORDERLINE = 0.06            # 分数差门槛这么一点、而且主人的手机在家：算主人（见 presence.py）
SPEAKER_FRESH = 30            # 认人的结果多久内有效（这一句的录音和这一句的文字几乎同时到）
ROLE_SLOTS = ('owner', 'family')   # 回给小智服务端的 speaker_id：小智配置里写这两个（见 README）


def read_wav(data):
    """wav → (采样率, [-1, 1] 的样本)。小智送来的是 16 位单声道。"""
    import numpy as np
    with wave.open(io.BytesIO(data)) as w:
        sr, ch, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(w.getnframes())
    if width != 2:
        raise ValueError('只支持 16 位 wav')
    x = np.frombuffer(raw, dtype='<i2').astype(np.float32) / 32768.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return sr, x


class SherpaEmbedder:
    """3D-Speaker 声纹模型：一段话 → 一串数字（同一个人的两段话，这串数字很像）。"""

    def __init__(self, model_path):
        import sherpa_onnx
        cfg = sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=model_path, num_threads=1)
        self.ex = sherpa_onnx.SpeakerEmbeddingExtractor(cfg)

    def __call__(self, data):
        sr, x = read_wav(data)
        s = self.ex.create_stream()
        s.accept_waveform(sr, x)
        s.input_finished()
        return list(self.ex.compute(s)), len(x) / sr


def strip_speaker_json(text):
    """小智服务端开了声纹后，有时把一句话包成 {"speaker": "...", "content": "..."}：只要内容（身份以大脑认的为准）"""
    import json
    t = text.strip()
    if t.startswith('{') and t.endswith('}'):
        try:
            d = json.loads(t)
            if isinstance(d, dict) and 'content' in d:
                return str(d['content'])
        except ValueError:
            pass
    return text


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def mean(vs):
    return [sum(c) / len(vs) for c in zip(*vs)]


def start_enroll(store, uid, name, role, by_role):
    """开始录声纹：接下来这个人念的三句话，每句算一段录音（伊芙每句之后提示下一句，见 enroll_reply）"""
    if role not in ROLE_SLOTS:
        raise ValueError('身份只能是主人或家人')
    store.set_kv(uid, 'vp_enroll', {'name': name, 'role': role, 'by': by_role, 'clips': [], 'short': False,
                                    'until': time.time() + ENROLL_WINDOW})
    return ENROLL_LINES


class Voiceprints:
    def __init__(self, store, embedder, threshold):
        self.store, self.embed, self.threshold = store, embedder, threshold

    @property
    def ready(self):
        return self.embed is not None

    def enrolling(self, uid):
        st = self.store.kv(uid, 'vp_enroll')
        return st if st and st['until'] > time.time() else None

    # ---------- 认（小智服务端每句话来一次） ----------
    def identify(self, uid, data):
        emb, sec = self.embed(data)
        st = self.enrolling(uid)
        if st:
            # 在录声纹：这句当成新的一段录音，不认人；身份沿用发起录音的人
            if sec >= ENROLL_MIN_SEC:
                st['clips'].append(emb)
                st['short'] = False
            else:
                st['short'] = True
            if len(st['clips']) >= len(ENROLL_LINES):
                vid = self.store.add_voiceprint(uid, st['name'], st['role'], mean(st['clips']))
                self.store.set_kv(uid, 'vp_enroll', None)
                self.store.set_kv(uid, 'vp_enroll_done', {'name': st['name'], 'id': vid, 'at': time.time()})
            else:
                self.store.set_kv(uid, 'vp_enroll', st)
            self._remember(uid, st['by'], None, 1.0)
            return {'speaker_id': st['by'] if st['by'] in ROLE_SLOTS else '', 'score': 1.0}
        best, who = 0.0, None
        for v in self.store.voiceprints(uid, with_embedding=True):
            sc = cosine(emb, v['embedding'])
            if sc > best:
                best, who = sc, v
        if who and best >= self.threshold:
            self._remember(uid, who['role'], who['name'], best)
            return {'speaker_id': who['role'], 'score': round(best, 3)}
        if who and who['role'] == 'owner' and best >= self.threshold - BORDERLINE and presence.phone_home(self.store, uid):
            self._remember(uid, 'owner', who['name'], best)          # 像主人、差一点点，主人的手机就在家：算主人
            return {'speaker_id': 'owner', 'score': round(best, 3)}
        self._remember(uid, 'guest', None, best)
        presence.guest_heard(self.store, uid)
        return {'speaker_id': '', 'score': round(best, 3)}

    def _remember(self, uid, role, name, score):
        self.store.set_kv(uid, 'last_speaker', {'role': role, 'name': name, 'score': score, 'at': time.time()})

    # ---------- 这一句按谁的身份办 ----------
    def current(self, uid):
        """返回 (身份, 名字)。没录过声纹 → 主人；录过 → 刚认出来的人，认不出来或太久没认 → 访客。"""
        if not self.store.voiceprints(uid):
            return 'owner', None
        last = self.store.kv(uid, 'last_speaker')
        if not last or time.time() - last['at'] > SPEAKER_FRESH:
            return 'guest', None
        return last['role'], last['name']

    def enroll_reply(self, uid):
        """录声纹时，伊芙每句之后说什么（不经过模型：快、准、不花钱）。不在录 → None。"""
        done = self.store.kv(uid, 'vp_enroll_done')
        if done and time.time() - done['at'] < SPEAKER_FRESH:
            self.store.set_kv(uid, 'vp_enroll_done', None)
            return f'[happy] 录好了。以后我就认得{done["name"]}的声音了。'
        st = self.enrolling(uid)
        if not st:
            return None
        n = len(st['clips'])
        line = ENROLL_LINES[n]
        if st['short']:
            return f'[curious] 这句太短了，我没听清。请再念一遍：{line}'
        return f'[calm] 好，第{n}句。下一句：{line}' if n else f'[calm] 请念：{line}'
