import math
import time
"""用一个「按剧本回答」的假模型测试伊芙的大脑：不联网、不花钱。"""
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from eve import billing, tools
from eve.agent import Agent, split_face
from eve.config import Settings
from eve.server import create_app
from eve.store import Store


def text(t):
    return {'type': 'text', 'text': t}


def use(name, inp, i='t1'):
    return {'type': 'tool_use', 'id': i, 'name': name, 'input': inp}


class FakeLLM:
    """每次调用按顺序吐出一个预先写好的回答，并记下收到的请求。"""

    def __init__(self, *turns):
        self.turns = list(turns)
        self.calls = []

    def create(self, system, messages, tools):
        self.calls.append({'system': system, 'messages': [dict(m) for m in messages], 'tools': [t['name'] for t in tools]})
        content = self.turns.pop(0)
        stop = 'tool_use' if any(b['type'] == 'tool_use' for b in content) else 'end_turn'
        return SimpleNamespace(content=content, stop_reason=stop,
                               usage=SimpleNamespace(input_tokens=1000, output_tokens=200, cache_creation_input_tokens=0, cache_read_input_tokens=0))


@pytest.fixture
def env(tmp_path):
    settings = Settings(db_path=str(tmp_path / 't.db'))
    store = Store(settings.db_path)
    uid = store.create_user('小林', settings, user_id='u1')
    store.add_ledger(uid, 'topup', 1000, '测试')
    return settings, store, uid


def test_payment_waits_for_biometric_confirmation(env):
    settings, store, uid = env
    llm = FakeLLM([use('request_payment', {'merchant': '湖边酒店', 'item': '明晚大床湖景 1 晚', 'amount_yuan': 468})],
                  [text('[calm] 湖边酒店明晚大床湖景，468 元，按一下底座指纹就订。')])
    out = Agent(store, settings, llm).handle(uid, '帮我订明晚湖边那家')
    assert out['face'] == 'confirm'                      # 有事等确认：固定的确认表情
    assert len(out['new_pending']) == 1 and '468.00' in out['new_pending'][0]['summary']
    assert not any('已付款' in a['text'] for a in store.actions(uid))   # 还没付
    pid = out['new_pending'][0]['id']
    with pytest.raises(tools.ToolError):
        tools.confirm(store, uid, pid, 'voice')          # 付款不能口头确认
    tools.confirm(store, uid, pid, 'fingerprint')
    assert store.pending(uid) == []
    assert any('已付款' in a['text'] for a in store.actions(uid))
    with pytest.raises(tools.ToolError):
        tools.confirm(store, uid, pid, 'fingerprint')    # 不能确认两次


def test_message_can_be_confirmed_by_voice(env):
    settings, store, uid = env
    llm = FakeLLM([use('send_message', {'to': '王总', 'channel': '微信', 'text': '周四下午可以'})], [text('[calm] 发给王总：周四下午可以。确认吗？')])
    out = Agent(store, settings, llm).handle(uid, '回王总周四下午可以')
    tools.confirm(store, uid, out['new_pending'][0]['id'], 'voice')
    assert any('已交给手机发送' in a['text'] for a in store.actions(uid))   # 微信由主人的手机发出


def test_wechat_read_and_reply_without_touching_phone(env):
    settings, store, uid = env
    # 手机（或挂坠经蓝牙）把收到的微信通知转给大脑
    store.add_inbox(uid, '微信', '妈妈', '周末回家吃饭吗？')
    llm = FakeLLM([use('messages_unread', {})], [text('[calm] 妈妈问你周末回不回家吃饭。')],
                  [use('send_message', {'to': '妈妈', 'channel': '微信', 'text': '回，周六中午到'})], [text('[calm] 回妈妈：回，周六中午到。确认吗？')])
    agent = Agent(store, settings, llm)
    agent.handle(uid, '有什么新消息')
    assert store.inbox(uid) == []                                    # 看过的标成已读
    out = agent.handle(uid, '回她：回，周六中午到')
    pid = out['new_pending'][0]['id']
    assert store.take_phone_tasks(uid) == []                         # 没确认之前，手机拿不到
    tools.confirm(store, uid, pid, 'voice')                          # 主人说「确认」
    tasks = store.take_phone_tasks(uid)
    assert len(tasks) == 1 and tasks[0]['payload']['text'] == '回，周六中午到' and tasks[0]['status'] == 'sending'
    assert store.take_phone_tasks(uid) == []                         # 不会被取两次
    tools.phone_result(store, uid, tasks[0]['id'], True, 'siri')
    assert any('微信已发出：给妈妈' in a['text'] for a in store.actions(uid))
    with pytest.raises(tools.ToolError):
        tools.phone_result(store, uid, tasks[0]['id'], True)         # 不能回报两次


def test_failed_wechat_is_reported_back(env):
    settings, store, uid = env
    pid = store.add_pending(uid, 'message', '微信给王总：好的', {'to': '王总', 'channel': '微信', 'text': '好的'})
    tools.confirm(store, uid, pid, 'voice')
    t = store.take_phone_tasks(uid)[0]
    tools.phone_result(store, uid, t['id'], False, error='手机锁着，Siri 发不了')
    llm = FakeLLM([text('[calm] 刚才给王总的微信没发出去，手机锁着。已经在手机上准备好了，点一下就能发。')])
    Agent(store, settings, llm).handle(uid, '在吗')
    assert '手机锁着' in llm.calls[0]['system'][1]['text']             # 下次说话时主动告诉主人


def test_family_cannot_pay_and_guest_can_only_play_music(env):
    settings, store, uid = env
    llm = FakeLLM([use('request_payment', {'merchant': 'x', 'item': 'y', 'amount_yuan': 1})], [text('[calm] 这个要主人来。')])
    out = Agent(store, settings, llm).handle(uid, '帮我买个东西', role=tools.FAMILY, speaker='小雨')
    assert 'request_payment' not in llm.calls[0]['tools']
    assert store.pending(uid) == [] and out['reply'] == '这个要主人来。'
    tool_result = llm.calls[1]['messages'][-1]['content'][0]
    assert tool_result['is_error']                      # 就算模型硬调用，代码也会拒绝
    llm2 = FakeLLM([text('[happy] 你好呀')])
    Agent(store, settings, llm2).handle(uid, '你好', role=tools.GUEST)
    assert sorted(llm2.calls[0]['tools']) == ['music_control', 'music_play']     # 客人只能聊天、点歌
    assert '【说话人：访客】' in llm2.calls[0]['messages'][-1]['content'][-1]['text']


def test_home_control_and_undo(env):
    settings, store, uid = env
    llm = FakeLLM([use('home_control', {'device_id': 'living_light', 'action': 'set', 'value': 30})], [text('[happy] 调好了。')])
    out = Agent(store, settings, llm).handle(uid, '客厅灯调暗一点')
    assert out['face'] == 'happy'
    light = next(d for d in store.devices(uid) if d['id'] == 'living_light')
    assert light['state'] == {'on': True, 'brightness': 30}
    act = store.actions(uid)[0]
    tools.undo(store, uid, act)
    light = next(d for d in store.devices(uid) if d['id'] == 'living_light')
    assert light['state'] == {'on': False, 'brightness': 80}


def test_bad_tool_input_returns_error_to_model(env):
    settings, store, uid = env
    llm = FakeLLM([use('home_control', {'device_id': 'living_ac', 'action': 'set', 'value': 50})], [text('[puzzled] 空调最高 30 度。')])
    Agent(store, settings, llm).handle(uid, '空调开到 50 度')
    err = llm.calls[1]['messages'][-1]['content'][0]
    assert err['is_error'] and '16–30' in err['content']


def test_memory_in_prompt_and_forget(env):
    settings, store, uid = env
    llm = FakeLLM([use('remember', {'category': '人', 'text': '妈妈对花粉过敏'})], [text('[calm] 记住了。')])
    agent = Agent(store, settings, llm)
    agent.handle(uid, '记一下我妈对花粉过敏')
    mem = store.memories(uid)[0]
    llm.turns.append([text('[calm] 好的')])
    agent.handle(uid, '你好')
    assert '妈妈对花粉过敏' in llm.calls[-1]['system'][1]['text']
    llm.turns += [[use('forget', {'memory_id': mem['id']})], [text('[calm] 忘掉了。')]]
    agent.handle(uid, '忘掉我妈过敏这件事')
    assert store.memories(uid) == []


def test_session_is_append_only_and_keeps_thinking_blocks(env):
    settings, store, uid = env
    thinking = {'type': 'thinking', 'thinking': '', 'signature': 'sig'}
    llm = FakeLLM([thinking, text('[calm] 第一句')], [text('[calm] 第二句')])
    agent = Agent(store, settings, llm)
    agent.handle(uid, '一')
    agent.handle(uid, '二')
    first, second = llm.calls[0]['messages'], llm.calls[1]['messages']
    assert second[:len(first)] == first                  # 只追加，不改旧的
    assert second[1]['content'][0] == thinking           # 思考块原样传回


def test_billing_charges_and_monthly_cap(env):
    settings, store, uid = env
    before = store.user(uid)['balance_fen']
    llm = FakeLLM([text('[calm] 好')])
    out = Agent(store, settings, llm).handle(uid, '你好')
    # 1000 输入 + 200 输出 token：(0.004 + 0.004) 美元 × 7.2 × 1.2 ≈ 6.9 分 → 7 分
    assert out['cost_fen'] == 7 and store.user(uid)['balance_fen'] == before - 7
    store.update_user(uid, monthly_cap_fen=7)
    out = Agent(store, settings, FakeLLM()).handle(uid, '再来')
    assert '上限' in out['reply'] and out['cost_fen'] == 0


def test_auto_topup_when_low(env):
    settings, store, uid = env
    store.add_ledger(uid, 'usage', -995, '用掉')        # 余额剩 5 分，低于 10 元
    billing.ensure_can_spend(store, uid)
    assert store.user(uid)['balance_fen'] == 5 + settings.default_auto_topup_amount_fen
    store.update_user(uid, auto_topup=0)
    store.add_ledger(uid, 'usage', -store.user(uid)['balance_fen'], '用光')
    with pytest.raises(billing.OutOfBalance):
        billing.ensure_can_spend(store, uid)


def test_split_face():
    assert split_face('[joy] 太好了') == ('joy', '太好了')
    assert split_face('没有标签') == ('calm', '没有标签')
    assert split_face('[evil] 不认识') == ('calm', '[evil] 不认识')


def test_http_api_and_xiaozhi_compat(tmp_path, monkeypatch):
    monkeypatch.setenv('EVE_TOKEN', 'secret')
    settings = Settings(db_path=str(tmp_path / 'h.db'))
    llm = FakeLLM([use('request_payment', {'merchant': '影院', 'item': '今晚两张票', 'amount_yuan': 90})], [text('[calm] 两张票 90 元，确认吗？')],
                  [text('[happy] 晚上好')])
    c = TestClient(create_app(settings, llm=llm))
    assert c.post('/v1/users', json={'name': '小林'}).status_code == 401
    h = {'Authorization': 'Bearer secret'}
    uid = c.post('/v1/users', json={'name': '小林'}, headers=h).json()['id']
    c.post(f'/v1/users/{uid}/topup', json={'amount_fen': 500}, headers=h)
    out = c.post(f'/v1/users/{uid}/chat', json={'text': '买两张今晚的电影票'}, headers=h).json()
    pid = out['new_pending'][0]['id']
    r = c.post(f'/v1/users/{uid}/pending/{pid}/confirm', json={'method': 'voice'}, headers=h)
    assert r.status_code == 400
    assert c.post(f'/v1/users/{uid}/pending/{pid}/confirm', json={'method': 'face_id'}, headers=h).json()['ok']
    for target in ('sphere', 'pendant'):                    # 球和挂坠都已经在定时取命令了
        c.get(f'/v1/users/{uid}/device_cmds?target={target}', headers=h)
    r = c.post('/v1/chat/completions', json={'user': uid, 'messages': [{'role': 'user', 'content': '晚上好'}]}, headers=h).json()
    assert r['choices'][0]['message']['content'] == '🙂晚上好' and r['eve']['face'] == 'happy'
    # 手机转来微信通知；手机来取要发的消息、回报结果
    assert c.post(f'/v1/users/{uid}/inbox', json={'app': '微信', 'sender': '妈妈', 'text': '吃了吗'}, headers=h).status_code == 200
    assert c.get(f'/v1/users/{uid}/phone_tasks', headers=h).json() == []
    assert c.post(f'/v1/users/{uid}/phone_tasks/nope/result', json={'ok': True}, headers=h).status_code == 400


# ---------- 表情传到球上 ----------
import json as _json
import pathlib as _pl
import re as _re
import shutil as _sh

from eve import faces as _faces

ROOT = _pl.Path(__file__).resolve().parents[2]
XZ_RANGES = [(0x1F600, 0x1F64F), (0x1F300, 0x1F5FF), (0x1F680, 0x1F6FF), (0x1F900, 0x1F9FF), (0x1FA70, 0x1FAFF),
             (0x2600, 0x26FF), (0x2700, 0x27BF)]          # 小智服务端认作 emoji（念之前会去掉）的范围
XZ_STD = {'😂': 'funny', '😭': 'crying', '😠': 'angry', '😔': 'sad', '😍': 'loving', '😲': 'surprised', '😱': 'shocked',
          '🤔': 'thinking', '😌': 'relaxed', '😴': 'sleepy', '😜': 'silly', '🙄': 'confused', '😶': 'neutral', '🙂': 'happy',
          '😆': 'laughing', '😳': 'embarrassed', '😉': 'winking', '😎': 'cool', '🤤': 'delicious', '😘': 'kissy', '😏': 'confident'}


def test_face_emoji_table():
    ball = {f['name'] for f in _json.loads((ROOT / 'firmware/face/face_data.json').read_text())['faces']}
    assert set(_faces.FACES) <= ball                               # 每个表情球上都有
    emojis = list(_faces.EMOJI.values())
    assert len(set(emojis)) == len(emojis)                         # 一个 emoji 只对应一个表情
    for e in emojis:
        assert len(e) == 1 and any(a <= ord(e) <= b for a, b in XZ_RANGES)   # 单个字符，小智会把它从念的话里去掉
    # 用了小智标准 emoji 的，没打补丁时经过球里的对照表也要回到同一个表情
    src = (ROOT / 'firmware/sphere/sphere_logic.c').read_text()
    table = dict(_re.findall(r'\{"(\w+)", "(\w+)"\}', src))
    for name, e in _faces.EMOJI.items():
        if e in XZ_STD:
            assert table[XZ_STD[e]] == name, (name, e)


def test_patch_xiaozhi_server(tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location('pe', ROOT / 'brain/xiaozhi-server/patch_emotions.py')
    pe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pe)
    d = tmp_path / 'xz' / 'main' / 'xiaozhi-server' / 'core' / 'utils'
    d.mkdir(parents=True)
    std = ''.join(f'    "{e}": "{n}",\n' for e, n in XZ_STD.items())
    (d / 'textUtils.py').write_text(f'import json\n\nEMOJI_MAP = {{\n{std}}}\nEMOJI_RANGES = []\n', encoding='utf-8')
    pe.patch(tmp_path / 'xz')
    pe.patch(tmp_path / 'xz')                                      # 重复运行只留一份
    s = (d / 'textUtils.py').read_text(encoding='utf-8')
    assert s.count('EMOJI_MAP.update') == 1
    ns = {}
    exec(s, ns)
    assert ns['EMOJI_MAP']['❓'] == 'question' and ns['EMOJI_MAP']['🤩'] == 'starry' and ns['EMOJI_MAP']['🙂'] == 'happy'


# ---------- 在微信里跟伊芙说话（官方 ClawBot / iLink 接口，用假的微信服务器测） ----------
from eve.wechat_bridge import Bridge


class FakeWeixin:
    def __init__(self):
        self.inbound, self.sent, self.calls = [], [], []

    def __call__(self, method, url, body, headers):
        path = url.split('ilinkai.weixin.qq.com/')[-1].split('?')[0]
        self.calls.append((path, headers))
        if path == 'ilink/bot/get_bot_qrcode':
            return {'qrcode': 'q1', 'qrcode_img_content': 'https://weixin.qq.com/x/q1'}
        if path == 'ilink/bot/get_qrcode_status':
            return {'status': 'confirmed', 'bot_token': 'tok', 'baseurl': 'https://ilinkai.weixin.qq.com'}
        if path == 'ilink/bot/getupdates':
            msgs, self.inbound = self.inbound, []
            return {'ret': 0, 'msgs': msgs, 'get_updates_buf': f'c{len(self.calls)}'}
        if path == 'ilink/bot/sendmessage':
            self.sent.append(body['msg'])
            return {'ret': 0}
        raise AssertionError(path)

    def say(self, text, voice=False):
        item = {'type': 3, 'voice_item': {'text': text}} if voice else {'type': 1, 'text_item': {'text': text}}
        self.inbound.append({'from_user_id': 'me@im.wechat', 'to_user_id': 'eve@im.bot', 'message_type': 1,
                             'context_token': f'ctx{len(self.inbound)}', 'item_list': [item]})


def test_talk_to_eve_inside_wechat(env):
    settings, store, uid = env
    wx = FakeWeixin()
    llm = FakeLLM([text('[happy] 晚上好！')],
                  [use('send_message', {'to': '王总', 'channel': '微信', 'text': '周四下午可以'})], [text('[calm] 发给王总：周四下午可以。确认吗？')],
                  [use('request_payment', {'merchant': '影院', 'item': '两张票', 'amount_yuan': 90})], [text('[calm] 两张票 90 元。')])
    bridge = Bridge(store, Agent(store, settings, llm), http=wx)
    bridge.login(uid, poll_s=0)                                         # 主人扫码
    assert store.wechat_link(uid)['bot_token'] == 'tok'
    wx.say('晚上好')
    assert bridge.poll_once(uid) == 1
    assert wx.sent[-1]['item_list'][0]['text_item']['text'] == '晚上好！' and wx.sent[-1]['context_token'] == 'ctx0'
    assert store.wechat_link(uid)['cursor']                              # 游标存下来了，不会重复收
    assert all(h.get('Authorization') == 'Bearer tok' for p, h in wx.calls if p.endswith('getupdates'))
    wx.say('回王总周四下午可以', voice=True)                             # 发语音也行（用微信的转文字）
    bridge.poll_once(uid)
    wx.say('确认')                                                      # 在微信里回「确认」
    bridge.poll_once(uid)
    assert '交给你的手机发出去' in wx.sent[-1]['item_list'][0]['text_item']['text']
    assert len(store.take_phone_tasks(uid)) == 1
    wx.say('帮我买两张电影票')
    bridge.poll_once(uid)
    wx.say('确认')                                                      # 付款不能在微信里确认
    bridge.poll_once(uid)
    assert '指纹' in wx.sent[-1]['item_list'][0]['text_item']['text'] and len(store.pending(uid)) == 1
    assert bridge.notify(uid, '给王总的微信没发出去')                   # 伊芙主动告诉主人
    assert wx.sent[-1]['to_user_id'] == 'me@im.wechat'


# ---------- 放歌 + 专辑封面 ----------
from eve import music as _music


@pytest.fixture
def library(tmp_path):
    """一个本地曲库：两张专辑，一张有封面（左红右蓝），一首没封面"""
    from PIL import Image
    lib = tmp_path / 'music'
    (lib / '叶惠美').mkdir(parents=True)
    (lib / '叶惠美' / '周杰伦 - 晴天.mp3').write_bytes(b'ID3fake')
    im = Image.new('RGB', (300, 200), (0, 0, 255))
    im.paste((255, 0, 0), (0, 0, 150, 200))
    im.save(lib / '叶惠美' / 'cover.jpg')
    (lib / '小雨 - 夜曲.mp3').write_bytes(b'ID3fake')
    _music.SOURCES[:] = [_music.LocalSource(lib)]
    yield lib
    _music.SOURCES.clear()


def test_cover_texture_center_crop():
    from PIL import Image
    import io
    im = Image.new('RGB', (300, 200), (0, 0, 255))
    im.paste((255, 0, 0), (0, 0, 150, 200))
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    tex = _music.cover_texture(buf.getvalue())
    n = _music.COVER_N
    assert len(tex) == n * n * 3
    left, right = tex[(12 * n + 2) * 3:(12 * n + 2) * 3 + 3], tex[(12 * n + n - 3) * 3:(12 * n + n - 3) * 3 + 3]
    assert left[0] > 200 and left[2] < 40 and right[2] > 200 and right[0] < 40     # 取中间正方形：左红右蓝
    assert _music.cover_texture(b'not an image') is None
    ph = _music.placeholder_texture('夜曲')
    assert len(ph) == n * n * 3 and ph == _music.placeholder_texture('夜曲')       # 没封面：按歌名固定生成


def test_music_play_with_cover_and_controls(env, library):
    settings, store, uid = env
    llm = FakeLLM([use('music_play', {'query': '晴天'})], [text('[happy] 好，放《晴天》。')])
    out = Agent(store, settings, llm).handle(uid, '放一首晴天')
    assert out['reply'] == '好，放《晴天》。'
    cmds = store.take_device_cmds(uid)
    assert len(cmds) == 1 and cmds[0]['action'] == 'play'
    assert cmds[0]['track']['title'] == '晴天' and cmds[0]['track']['artist'] == '周杰伦' and cmds[0]['track']['album'] == '叶惠美'
    assert cmds[0]['url'].startswith('file://')
    import base64
    tex = base64.b64decode(cmds[0]['cover'])
    assert len(tex) == 24 * 24 * 3 and tex[0] > 200 and tex[-1] > 200                 # 封面左红右蓝传过去了
    assert store.take_device_cmds(uid) == []                                            # 取走就没了
    assert '晴天' in tools.execute(store, uid, tools.OWNER, 'music_control', {'action': 'now'})
    assert tools.execute(store, uid, tools.OWNER, 'music_control', {'action': 'pause'}) == '暂停了'
    assert store.music(uid)['status'] == 'paused' and store.take_device_cmds(uid)[0]['action'] == 'pause'
    assert '夜曲' in tools.execute(store, uid, tools.OWNER, 'music_control', {'action': 'next'})
    nxt = store.take_device_cmds(uid)[0]
    assert nxt['action'] == 'play' and len(base64.b64decode(nxt['cover'])) == 24 * 24 * 3   # 没封面也有一张生成的
    tools.execute(store, uid, tools.OWNER, 'music_control', {'action': 'stop'})
    with pytest.raises(tools.ToolError):
        tools.execute(store, uid, tools.OWNER, 'music_control', {'action': 'pause'})
    with pytest.raises(tools.ToolError):
        tools.execute(store, uid, tools.GUEST, 'music_play', {'query': '没有这首歌zzz'})


def test_xiaozhi_gets_tool_call_for_music(tmp_path, monkeypatch, library):
    monkeypatch.setenv('EVE_TOKEN', 'secret')
    settings = Settings(db_path=str(tmp_path / 'm.db'))
    llm = FakeLLM([use('music_play', {'query': '晴天'})], [text('[happy] 好，放《晴天》。')],
                  [use('music_play', {'query': '夜曲'})], [text('[happy] 放《夜曲》。')])
    c = TestClient(create_app(settings, llm=llm))
    h = {'Authorization': 'Bearer secret'}
    uid = c.post('/v1/users', json={'name': '小林'}, headers=h).json()['id']
    c.post(f'/v1/users/{uid}/topup', json={'amount_fen': 500}, headers=h)
    r = c.post('/v1/chat/completions', json={'user': uid, 'messages': [{'role': 'user', 'content': '放晴天'}]}, headers=h).json()
    msg = r['choices'][0]
    assert msg['finish_reason'] == 'tool_calls'
    call = msg['message']['tool_calls'][0]['function']
    args = _json.loads(call['arguments'])
    assert call['name'] == 'eve_device' and args['say'] == '🙂好，放《晴天》。' and args['cmds'][0]['action'] == 'play'
    assert args['user'] == uid and args['cmds'][-1] == {'type': 'link'}            # 设备还没来取过命令：顺便把大脑地址交过去
    # 流式：工具调用放在 delta 里
    body = c.post('/v1/chat/completions', json={'user': uid, 'stream': True, 'messages': [{'role': 'user', 'content': '放夜曲'}]},
                  headers=h).text
    first = _json.loads(body.split('data: ')[1])
    assert first['choices'][0]['delta']['tool_calls'][0]['function']['name'] == 'eve_device'
    assert '"finish_reason": "tool_calls"' in body
    # 放完了：直接要下一首
    r = c.post(f'/v1/users/{uid}/music/next', headers=h).json()
    assert r['cmds'][0]['action'] == 'play'
    assert c.get(f'/v1/users/{uid}/music', headers=h).json()['status'] == 'playing'
    assert c.get(f'/v1/users/{uid}/device_cmds', headers=h).json() == {'cmds': []}
    assert c.get(f'/v1/users/{uid}/device_cmds?target=pendant', headers=h).json() == {'cmds': []}


# ---------- 家里的场景：闹钟、计时器、专注、做饭、睡前、天气、回家回顾 ----------
from eve import home as _home


def test_alarm_timer_focus_become_device_commands(env):
    settings, store, uid = env
    ex = lambda name, inp, role=tools.OWNER: tools.execute(store, uid, role, name, inp)
    out = ex('alarm_set', {'time': '7:30', 'days': [1, 2, 3, 4, 5], 'label': '上班'})
    assert '07:30' in out and '工作日' in out and '提前 15 分钟日出' in out
    cmd = store.take_device_cmds(uid)[0]
    assert cmd == {'id': cmd['id'], 'type': 'alarm_set', 'time': '07:30', 'days': [1, 2, 3, 4, 5], 'label': '上班', 'sunrise_min': 15}
    assert '07:30' in ex('alarm_list', {})
    with pytest.raises(tools.ToolError):
        ex('alarm_set', {'time': '25:00'})
    # 撤销「设闹钟」= 删掉，球也收到删除
    act = store.actions(uid)[0]
    tools.undo(store, uid, act)
    assert store.kv(uid, 'alarms') == []
    assert store.take_device_cmds(uid)[-1]['type'] == 'alarm_delete'
    ex('timer_start', {'seconds': 180, 'label': '焯水'}, tools.FAMILY)         # 家人也能用
    ex('focus', {'action': 'start'})
    ex('bedtime', {'noise': 'rain'})
    ex('standby_style', {'style': 'eyes'})
    types = [c['type'] for c in store.take_device_cmds(uid)]
    assert types == ['timer_start', 'focus_start', 'bedtime', 'standby']
    with pytest.raises(tools.ToolError):
        ex('standby_style', {'style': 'eyes'}, tools.FAMILY)                   # 待机样式只有主人能改


def test_cooking_steps_and_unit_conversion(env):
    settings, store, uid = env
    ex = lambda name, inp: tools.execute(store, uid, tools.OWNER, name, inp)
    steps = [{'text': '番茄切块'}, {'text': '鸡蛋炒到凝固盛出'}, {'text': '番茄炒出汁，倒回鸡蛋', 'timer_s': 120}]
    assert '第 1 步（共 3 步）：番茄切块' in ex('cooking', {'action': 'start', 'dish': '番茄炒蛋', 'steps': steps})
    ex('cooking', {'action': 'next'})
    out = ex('cooking', {'action': 'next'})
    assert '第 3 步' in out and '要不要计时' in out
    with pytest.raises(tools.ToolError):
        ex('cooking', {'action': 'next'})
    assert '第 2 步' in ex('cooking', {'action': 'prev'})
    cmds = store.take_device_cmds(uid)
    assert [c['step'] for c in cmds] == [1, 2, 3, 2] and all(c['total'] == 3 for c in cmds)
    ex('cooking', {'action': 'stop'})
    last = store.take_device_cmds(uid)[0]
    assert last['type'] == 'steps' and last['total'] == 0
    assert ex('convert_units', {'amount': 1, 'from_unit': '斤', 'to_unit': '克'}) == '1 斤 ≈ 500 克'
    assert ex('convert_units', {'amount': 2, 'from_unit': '大勺', 'to_unit': '毫升'}) == '2 大勺 ≈ 30 毫升'
    assert ex('convert_units', {'amount': 1, 'from_unit': '杯', 'to_unit': '克', 'ingredient': '面粉'}) == '1 杯面粉 ≈ 127 克'
    with pytest.raises(tools.ToolError):
        ex('convert_units', {'amount': 1, 'from_unit': '杯', 'to_unit': '克'})


def test_weather_city_and_home_recap(env, monkeypatch):
    settings, store, uid = env
    def fake(url):
        if 'geocoding' in url:
            return {'results': [{'name': '杭州', 'latitude': 30.27, 'longitude': 120.15, 'timezone': 'Asia/Shanghai'}]}
        return {'current': {'temperature_2m': 21.6, 'weather_code': 61},
                'daily': {'temperature_2m_max': [24.2], 'temperature_2m_min': [17.8], 'precipitation_probability_max': [80], 'weather_code': [63]}}
    monkeypatch.setitem(_home.HTTP, 'get', fake)
    ex = lambda name, inp: tools.execute(store, uid, tools.OWNER, name, inp)
    with pytest.raises(tools.ToolError):
        ex('weather', {})                                                     # 还不知道城市
    assert ex('set_city', {'city': '杭州'}) == '记住了，你在杭州'
    loc = store.take_device_cmds(uid)[0]
    assert loc['type'] == 'location' and loc['lat'] == 30.27 and loc['tz'] == 'CST-8'
    assert ex('weather', {}) == '杭州：现在小雨 22°，今天中雨，18–24°，降雨概率 80%'
    monkeypatch.setitem(_home.HTTP, 'get', lambda url: (_ for _ in ()).throw(OSError('断网')))
    with pytest.raises(tools.ToolError):
        ex('weather', {})
    # 回家回顾：出门这段时间办完的事 + 等确认的事；回顾过的下次不再说
    ex('alarm_set', {'time': '08:00'})
    store.add_pending(uid, 'payment', '酒店 · ¥468', {})
    r = _json.loads(ex('home_recap', {}))
    assert any('08:00' in x for x in r['办完的']) and r['等你确认的'] == ['酒店 · ¥468']
    assert _json.loads(ex('home_recap', {}))['办完的'] == '没有'


def test_device_events_reach_the_model_as_instructions(env):
    settings, store, uid = env
    llm = FakeLLM([text('[happy] 早上好！今天小雨，记得带伞。')])
    Agent(store, settings, llm).handle(uid, '【事件：早上叫醒】闹钟刚停')
    assert '【事件：…】' in llm.calls[0]['system'][0]['text'] and 'home_recap' in llm.calls[0]['system'][0]['text']


# ---------- 在外面：导航、地点提醒、紧急求助 ----------
from unittest.mock import ANY

from eve import outdoor as _outdoor


class FakeAMap:
    """一条直直往北走、在第二个路口右转的路线；坐标已经是国内地图坐标"""

    def find(self, text, near=None):
        if text == '没有这个地方':
            raise ValueError('没找到「没有这个地方」')
        return {'地铁站': ('人民广场站', 31.2350, 121.4750), '公司': ('公司', 31.2400, 121.4800)}.get(text, (text, 31.2300, 121.4700))

    def walking(self, origin, dest):
        return [{'action': '', 'text': '向北步行 100 米', 'lat': origin[0], 'lon': origin[1]},
                {'action': '右转', 'text': '右转，步行 200 米', 'lat': 31.2310, 'lon': 121.4700},
                {'action': '左转', 'text': '左转，步行 80 米到达', 'lat': 31.2330, 'lon': 121.4730}]


def test_navigation_cues_go_to_pendant(env, monkeypatch):
    settings, store, uid = env
    monkeypatch.setitem(_outdoor.MAP, 'provider', FakeAMap())
    ex = lambda name, inp: tools.execute(store, uid, tools.OWNER, name, inp)
    with pytest.raises(tools.ToolError):
        ex('navigate', {'destination': '地铁站'})                              # 还没有定位
    _outdoor.on_location(store, uid, 31.2300, 121.4700, 'gcj02')
    assert '人民广场站' in ex('navigate', {'destination': '地铁站'})
    first = store.take_device_cmds(uid, 'pendant')
    assert first[0]['type'] == 'nav' and first[0]['text'] == '向北步行 100 米'
    assert store.take_device_cmds(uid, 'sphere') == []                        # 导航只给挂坠
    assert _outdoor.on_location(store, uid, 31.2305, 121.4700, 'gcj02') == []  # 还没到路口
    assert _outdoor.on_location(store, uid, 31.23095, 121.4700, 'gcj02') == ['right']
    assert store.take_device_cmds(uid, 'pendant')[0] == {'id': ANY, 'type': 'nav', 'dir': 'right', 'text': '右转，步行 200 米'}
    assert _outdoor.on_location(store, uid, 31.2330, 121.4729, 'gcj02') == ['left']
    assert _outdoor.on_location(store, uid, 31.2350, 121.4749, 'gcj02') == ['arrive']
    assert store.kv(uid, 'nav') is None
    # 没接地图：直说做不到
    monkeypatch.setitem(_outdoor.MAP, 'provider', None)
    with pytest.raises(tools.ToolError):
        ex('navigate', {'destination': '地铁站'})


def test_location_reminders_and_sos(env, monkeypatch):
    settings, store, uid = env
    monkeypatch.setitem(_outdoor.MAP, 'provider', FakeAMap())
    ex = lambda name, inp: tools.execute(store, uid, tools.OWNER, name, inp)
    _outdoor.on_location(store, uid, 31.2300, 121.4700, 'gcj02')             # 现在在家
    ex('place_set', {'name': '家', 'address': '某小区'})
    ex('location_reminder', {'place': '公司', 'text': '交报销单', 'when': 'arrive'})
    ex('location_reminder', {'place': '家', 'text': '带钥匙了吗', 'when': 'leave'})
    assert _outdoor.on_location(store, uid, 31.2301, 121.4701, 'gcj02') == []   # 还在家附近
    assert _outdoor.on_location(store, uid, 31.2360, 121.4760, 'gcj02') == ['remind']   # 出门了
    assert _outdoor.on_location(store, uid, 31.2400, 121.4800, 'gcj02') == ['remind']   # 到公司
    texts = [c['text'] for c in store.take_device_cmds(uid, 'pendant')]
    assert texts == ['带钥匙了吗', '交报销单']
    assert _outdoor.on_location(store, uid, 31.2401, 121.4801, 'gcj02') == []    # 提醒过就不再提醒
    # 紧急求助：长按挂坠 10 秒 → 把位置直接交给手机发给所有紧急联系人（设联系人时已经同意过）；误报能取消
    assert '还没有' in ex('emergency_contacts', {'action': 'list'})
    assert '没发出去' in ex('sos', {'action': 'alert'})
    ex('emergency_contacts', {'action': 'add', 'name': '妈妈'})
    ex('emergency_contacts', {'action': 'add', 'name': '小王', 'channel': '短信'})
    assert '妈妈' in ex('sos', {'action': 'alert'})
    tasks = store.take_phone_tasks(uid)
    assert [(t['payload']['to'], t['payload']['channel']) for t in tasks] == [('妈妈', '微信'), ('小王', '短信')]
    assert all('uri.amap.com' in t['payload']['text'] for t in tasks) and store.pending(uid) == []
    ex('sos', {'action': 'cancel'})
    assert all('误报' in t['payload']['text'] for t in store.take_phone_tasks(uid))
    with pytest.raises(tools.ToolError):
        ex('sos', {'action': 'cancel'})
    ex('emergency_contacts', {'action': 'remove', 'name': '小王'})
    assert '小王' not in ex('emergency_contacts', {'action': 'list'})
    # 服务器直接发短信：有手机号的联系人不靠主人的手机；选微信的另外还让手机发一条微信；短信没发成就退回手机发
    from eve import sms as _sms
    sent = []
    monkeypatch.setitem(_sms.CFG, 'send', lambda phone, kind, name, place: (sent.append((phone, kind, name, place)) or (phone != '13900000000', 'ok')))
    with pytest.raises(tools.ToolError):
        ex('emergency_contacts', {'action': 'add', 'name': '爸爸', 'phone': '123'})
    ex('emergency_contacts', {'action': 'add', 'name': '爸爸', 'channel': '短信', 'phone': '138 0000 0000'})
    ex('emergency_contacts', {'action': 'add', 'name': '姐姐', 'channel': '短信', 'phone': '13900000000'})   # 这个号码模拟发失败
    r = ex('sos', {'action': 'alert'})
    assert '爸爸（短信）' in r and '妈妈（手机发微信）' in r and '姐姐（手机发短信）' in r
    assert [(x[0], x[1]) for x in sent] == [('13800000000', 'sos'), ('13900000000', 'sos')] and 'uri.amap.com' in sent[0][3]
    assert sorted(t['payload']['to'] for t in store.take_phone_tasks(uid)) == ['妈妈', '姐姐']
    ex('sos', {'action': 'cancel'})
    assert [x[1] for x in sent[2:]] == ['cancel', 'cancel']
    store.take_phone_tasks(uid)
    monkeypatch.setitem(_sms.CFG, 'send', None)


def test_sms_providers():
    """阿里云短信的签名算法（官方文档的例子）、Twilio 的请求、手机号检查"""
    import json as J
    from types import SimpleNamespace
    from eve import sms
    assert sms.valid_phone('138-0000-0000') == '13800000000' and sms.valid_phone('+14155550100') == '+14155550100' and not sms.valid_phone('12345')
    s = SimpleNamespace(aliyun_ak_id='testId', aliyun_ak_secret='testSecret', aliyun_sms_sign='伊芙', aliyun_sms_tpl_sos='SMS_1', aliyun_sms_tpl_cancel='SMS_2',
                        twilio_sid='AC1', twilio_token='tok', twilio_from='+15550001111', sms_provider='aliyun')
    a = sms.Aliyun(s)
    # 签名：按阿里云「RPC 签名」规则自己再算一遍，和程序算的对上
    import base64, hashlib, hmac, urllib.parse
    q = a.signed_query({'PhoneNumbers': '13800000000'})
    parts = dict(urllib.parse.parse_qsl(q, keep_blank_values=True))
    sig = parts.pop('Signature')
    enc = lambda v: urllib.parse.quote(str(v), safe='~')
    canon = '&'.join(f'{enc(k)}={enc(parts[k])}' for k in sorted(parts))
    want = base64.b64encode(hmac.new(b'testSecret&', ('GET&%2F&' + enc(canon)).encode(), hashlib.sha1).digest()).decode()
    assert sig == want and parts['Action'] == 'SendSms' and parts['AccessKeyId'] == 'testId'
    seen = []
    a.http = lambda req: (seen.append(req.full_url) or J.dumps({'Code': 'OK'}).encode())
    assert a.send('13800000000', 'sos', '小林', 'https://uri.amap.com/x') == (True, '')
    assert 'TemplateCode=SMS_1' in seen[0] and 'PhoneNumbers=13800000000' in seen[0]
    t = sms.Twilio(s, http=lambda req: (seen.append((req.full_url, req.data)) or J.dumps({'status': 'queued'}).encode()))
    assert t.send('+14155550100', 'sos', 'Lin', '')[0]
    assert '/Accounts/AC1/Messages.json' in seen[-1][0] and b'To=%2B14155550100' in seen[-1][1]
    sms.configure(s, http=lambda req: J.dumps({'Code': 'OK'}).encode())
    assert sms.available() and sms.send('13800000000', 'cancel', '小林') == (True, '')
    sms.configure(SimpleNamespace(**{**vars(s), 'sms_provider': ''}))
    assert not sms.available() and sms.send('13800000000', 'sos', 'x') == (False, '没配短信服务')


def test_gcj02_and_read_aloud_fast_path(tmp_path, monkeypatch):
    lat, lon = _outdoor.wgs84_to_gcj02(31.2304, 121.4737)                     # 上海：偏几百米
    assert 200 < _outdoor.distance_m((31.2304, 121.4737), (lat, lon)) < 800
    assert _outdoor.wgs84_to_gcj02(48.8566, 2.3522) == (48.8566, 2.3522)      # 国外不换
    monkeypatch.setenv('EVE_TOKEN', 'secret')
    settings = Settings(db_path=str(tmp_path / 'r.db'))
    llm = FakeLLM()
    c = TestClient(create_app(settings, llm=llm))
    h = {'Authorization': 'Bearer secret'}
    uid = c.post('/v1/users', json={'name': '小林'}, headers=h).json()['id']
    for target in ('sphere', 'pendant'):
        c.get(f'/v1/users/{uid}/device_cmds?target={target}', headers=h)
    r = c.post('/v1/chat/completions', json={'user': uid, 'messages': [{'role': 'user', 'content': '【念出来】前方 20 米右转'}]}, headers=h).json()
    assert r['choices'][0]['message']['content'].endswith('前方 20 米右转') and llm.calls == []   # 不经过模型
    assert c.post(f'/v1/users/{uid}/location', json={'lat': 31.23, 'lon': 121.47}, headers=h).json() == {'fired': []}


def test_messages_privacy_outside_and_wechat_notice(env, tmp_path):
    settings, store, uid = env
    ex = lambda name, inp: tools.execute(store, uid, tools.OWNER, name, inp)
    store.add_inbox(uid, '微信', '妈妈', '晚上回来吃饭吗')
    store.add_inbox(uid, '微信', '妈妈', '炖了汤')
    store.set_kv(uid, 'pendant_state', {'docked': False, 'earphone': False})      # 在外面、没戴耳机
    out = ex('messages_unread', {})
    assert '微信·妈妈": 2' in out and '炖了汤' not in out and len(store.inbox(uid)) == 2   # 只说谁发的，不标已读
    assert '炖了汤' in ex('messages_read_aloud', {}) and store.inbox(uid) == []
    store.add_inbox(uid, '短信', '快递', '取件码 1234')
    store.set_kv(uid, 'pendant_state', {'docked': False, 'earphone': True})       # 戴着耳机：直接念
    assert '取件码 1234' in ex('messages_unread', {})
    # 挂坠忘带了：在微信里告诉主人（经 ClawBot 那条对话）
    with pytest.raises(tools.ToolError):
        ex('notify_owner', {'text': '挂坠没带哦'})                                   # 还没绑微信
    store.link_wechat(uid, 'tok', 'https://wx.example')
    store.update_wechat(uid, peer='me@im.wechat', context_token='ctx')
    ex('notify_owner', {'text': '挂坠没带哦'})
    sent = []
    from eve.wechat_bridge import Bridge
    b = Bridge(store, agent=None, http=lambda m, url, body=None, headers=None, timeout=40: sent.append(body) or {})
    assert b.flush_notices(uid) == 1
    assert sent[0]['msg']['item_list'][0]['text_item']['text'] == '挂坠没带哦'
    assert b.flush_notices(uid) == 0


def test_device_keys(tmp_path, monkeypatch):
    monkeypatch.setenv('EVE_TOKEN', 'secret')
    c = TestClient(create_app(Settings(db_path=str(tmp_path / 'k.db')), llm=FakeLLM()))
    h = {'Authorization': 'Bearer secret'}
    uid = c.post('/v1/users', json={'name': '小林'}, headers=h).json()['id']
    other = c.post('/v1/users', json={'name': '小王'}, headers=h).json()['id']
    key = c.post(f'/v1/users/{uid}/device_keys', json={'device': 'aa:bb'}, headers=h).json()['key']
    k = {'Authorization': f'Bearer {key}'}
    assert c.get(f'/v1/users/{uid}/device_cmds?target=pendant', headers=k).status_code == 200      # 设备钥匙能取命令
    assert c.post(f'/v1/users/{uid}/pendant_state', json={'docked': True}, headers=k).status_code == 200
    assert c.get(f'/v1/users/{other}/device_cmds', headers=k).status_code == 401                  # 别人的不行
    assert c.get(f'/v1/users/{uid}/memories', headers=k).status_code == 401                       # 记忆这些不行
    assert c.post(f'/v1/users/{uid}/device_keys', json={'device': 'x'}, headers=k).status_code == 401
    assert [d['device'] for d in c.get(f'/v1/users/{uid}/device_keys', headers=h).json()] == ['aa:bb']
    new = c.post(f'/v1/users/{uid}/device_keys', json={'device': 'aa:bb'}, headers=h).json()['key']
    assert c.get(f'/v1/users/{uid}/device_cmds', headers=k).status_code == 401                    # 换了新钥匙，旧的作废
    assert c.delete(f'/v1/users/{uid}/device_keys/aa:bb', headers=h).json() == {'ok': True}       # 挂坠丢了：作废
    assert c.get(f'/v1/users/{uid}/device_cmds', headers={'Authorization': f'Bearer {new}'}).status_code == 401


def test_app_pairing(tmp_path, monkeypatch):
    monkeypatch.setenv('EVE_TOKEN', 'secret')
    store = Store(str(tmp_path / 'p.db'))
    c = TestClient(create_app(Settings(db_path=str(tmp_path / 'p.db')), llm=FakeLLM(), store=store))
    h = {'Authorization': 'Bearer secret'}
    uid = c.post('/v1/users', json={'name': '小林'}, headers=h).json()['id']
    other = c.post('/v1/users', json={'name': '小王'}, headers=h).json()['id']
    with pytest.raises(tools.ToolError):                                         # 家人、客人拿不到配对码
        tools.execute(store, uid, tools.FAMILY, 'pair_phone', {})
    said = tools.execute(store, uid, tools.OWNER, 'pair_phone', {})                   # 主人对伊芙说「绑定手机」
    code = ''.join(ch for ch in said.split('，')[0] if ch.isdigit())
    assert len(code) == 6
    assert c.post('/v1/pair', json={'code': '000000' if code != '000000' else '111111'}).status_code == 400
    got = c.post('/v1/pair', json={'code': code, 'name': 'iPhone'}).json()
    assert got['user_id'] == uid and got['token'].startswith('at_')
    assert c.post('/v1/pair', json={'code': code}).status_code == 400             # 码只能用一次
    a = {'Authorization': f'Bearer {got["token"]}'}
    assert c.get(f'/v1/users/{uid}/memories', headers=a).status_code == 200      # App 能看自己的
    assert c.get(f'/v1/users/{other}/memories', headers=a).status_code == 401    # 别人的不行
    assert c.post('/v1/users', json={'name': 'x'}, headers=a).status_code == 401  # 建用户只认总密码
    tid = c.get(f'/v1/users/{uid}/app_tokens', headers=a).json()[0]['id']
    assert c.delete(f'/v1/users/{uid}/app_tokens/{tid}', headers=h).json() == {'ok': True}   # 手机丢了：退出登录
    assert c.get(f'/v1/users/{uid}/memories', headers=a).status_code == 401


def test_pair_code_guessing_locked(tmp_path):
    c = TestClient(create_app(Settings(db_path=str(tmp_path / 'g.db')), llm=FakeLLM()))
    for _ in range(20):
        assert c.post('/v1/pair', json={'code': '123456'}).status_code == 400
    assert c.post('/v1/pair', json={'code': '123456'}).status_code == 429


def test_app_status_and_inbox(tmp_path, monkeypatch):
    monkeypatch.setenv('EVE_TOKEN', 'secret')
    store = Store(str(tmp_path / 's.db'))
    c = TestClient(create_app(Settings(db_path=str(tmp_path / 's.db')), llm=FakeLLM(), store=store))
    h = {'Authorization': 'Bearer secret'}
    uid = c.post('/v1/users', json={'name': '小林'}, headers=h).json()['id']
    code = ''.join(ch for ch in tools.execute(store, uid, tools.OWNER, 'pair_phone', {}).split('，')[0] if ch.isdigit())
    a = {'Authorization': f'Bearer {c.post("/v1/pair", json={"code": code}).json()["token"]}'}
    key = c.post(f'/v1/users/{uid}/device_keys', json={'device': 'p1'}, headers=h).json()['key']
    k = {'Authorization': f'Bearer {key}'}
    c.get(f'/v1/users/{uid}/device_cmds?target=pendant', headers=k)
    c.post(f'/v1/users/{uid}/pendant_state', json={'docked': False, 'earphone': True, 'battery': 64}, headers=k)
    store.add_pending(uid, 'payment', '订酒店 ¥468', {'amount_fen': 46800})
    st = c.get(f'/v1/users/{uid}/status', headers=a).json()
    assert st['pendant'] == {'online': True, 'docked': False, 'earphone': True, 'battery': 64}
    assert st['sphere']['online'] is False
    assert st['pending'][0]['amount_fen'] == 46800
    assert st['live'] == {'timers': [], 'nav': None, 'music': None, 'face': 'calm'}
    # 正在进行的事（给手机灵动岛、锁屏小组件）：计时器、她此刻的表情
    tools.execute(store, uid, tools.OWNER, 'timer_start', {'seconds': 600, 'label': '煮面'})
    store.set_kv(uid, 'face', {'name': 'happy', 'at': __import__('time').time()})
    live = c.get(f'/v1/users/{uid}/status', headers=a).json()['live']
    assert [t['label'] for t in live['timers']] == ['煮面'] and live['face'] == 'happy'
    tools.execute(store, uid, tools.OWNER, 'timer_cancel', {})
    assert c.get(f'/v1/users/{uid}/status', headers=a).json()['live']['timers'] == []
    # 安卓 App 转通知：App 钥匙可以，挂坠的设备钥匙也可以
    assert c.post(f'/v1/users/{uid}/inbox', json={'app': '微信', 'sender': '妈妈', 'text': '吃了吗'}, headers=a).status_code == 200
    assert c.post(f'/v1/users/{uid}/inbox', json={'app': '微信', 'sender': '妈妈', 'text': '吃了吗'}, headers=k).status_code == 200
    assert c.post(f'/v1/users/{uid}/inbox', json={'app': '微信', 'sender': 'x', 'text': 'y'}).status_code == 401


def _wav(who, sec=2.0):
    """测试用录音：第一个样本记着「是谁」（假的声纹模型按它给特征）"""
    import io
    import struct
    import wave
    n = int(16000 * sec)
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(struct.pack('<h', who * 100) + b'\0\0' * (n - 1))
    return buf.getvalue()


def fake_embedder(data):
    from eve.voiceprint import read_wav
    sr, x = read_wav(data)
    who = round(float(x[0]) * 32768 / 100)
    return [1.0 if i == who else 0.05 for i in range(8)], len(x) / sr


def test_voiceprint_enroll_and_roles(tmp_path, monkeypatch):
    monkeypatch.setenv('EVE_TOKEN', 'secret')
    monkeypatch.setenv('EVE_DATA_KEY', 'test-data-key')
    store = Store(str(tmp_path / 'v.db'))
    llm = FakeLLM([use('voiceprint_enroll', {'name': '小林', 'role': 'owner'})], [text('[calm] 好，请念：今天天气不错，我们出去走走吧。')],
                  [text('[happy] 你好')], [text('[happy] 你好')], [text('[calm] 好的')])
    c = TestClient(create_app(Settings(db_path=str(tmp_path / 'v.db')), llm=llm, store=store, voice_embedder=fake_embedder))
    h = {'Authorization': 'Bearer secret'}
    uid = c.post('/v1/users', json={'name': '小林'}, headers=h).json()['id']
    store.add_ledger(uid, 'topup', 1000, '测试')
    vk = c.post(f'/v1/users/{uid}/voice_key', headers=h).json()
    assert vk['url'].endswith(f'/voiceprint/health?key={vk["key"]}')
    assert c.get(f'/voiceprint/health?key={vk["key"]}').json() == {'status': 'healthy'}
    assert c.get('/voiceprint/health?key=nope').status_code == 401
    v = {'Authorization': f'Bearer {vk["key"]}'}

    def say(who, words, sec=2.0):          # 小智服务端：先认人，再把文字交给大脑
        r = c.post('/voiceprint/identify', headers=v, files={'file': ('a.wav', _wav(who, sec), 'audio/wav')}, data={'speaker_ids': 'owner,family'})
        assert r.status_code == 200
        out = c.post('/v1/chat/completions', headers=h, json={'user': uid, 'messages': [{'role': 'user', 'content': words}]}).json()
        return r.json(), out['choices'][0]['message']['content']

    # 还没录过声纹：谁说话都是主人
    say(1, '记住我的声音')
    assert '【说话人：主人】' in llm.calls[0]['messages'][-1]['content'][0]['text']
    assert 'voiceprint_enroll' in llm.calls[0]['tools']
    # 跟着念三句：伊芙只提示下一句，不经过模型；太短的不算
    _, r1 = say(1, '今天天气不错，我们出去走走吧。')
    assert '下一句' in r1
    _, r2 = say(1, '嗯', sec=0.3)
    assert '太短' in r2
    _, r3 = say(1, '伊芙，帮我看看明天有什么安排。')
    _, r4 = say(1, '提醒我晚上八点给家里打个电话。')
    assert '录好了' in r4 and len(llm.calls) == 2
    vps = c.get(f'/v1/users/{uid}/voiceprints', headers=h).json()
    assert [(x['name'], x['role']) for x in vps] == [('小林', 'owner')]
    assert store._q('SELECT embedding FROM voiceprints')[0]['embedding'].startswith('enc:')     # 加密存的
    # 录好以后：主人认得出来，不认识的人当访客（不能付款、发消息）
    who, _ = say(1, '你好')
    assert who['speaker_id'] == 'owner'
    assert '【说话人：主人·小林】' in llm.calls[2]['messages'][-1]['content'][0]['text']
    who, _ = say(5, '你好')
    assert who['speaker_id'] == ''
    last = llm.calls[3]
    assert '【说话人：访客】' in last['messages'][-1]['content'][0]['text']
    assert 'request_payment' not in last['tools'] and 'send_message' not in last['tools']
    # 好久没认人（比如 App、微信进来的不经过这里）：当访客，不当主人
    st = store.kv(uid, 'last_speaker')
    store.set_kv(uid, 'last_speaker', {**st, 'role': 'owner', 'at': st['at'] - 120})
    c.post('/v1/chat/completions', headers=h, json={'user': uid, 'messages': [{'role': 'user', 'content': '帮我付款'}]})
    assert '【说话人：访客】' in llm.calls[4]['messages'][-1]['content'][0]['text']
    # 删掉声纹：又回到「没录过 = 主人」
    assert c.delete(f'/v1/users/{uid}/voiceprints/{vps[0]["id"]}', headers=h).json() == {'ok': True}
    assert c.get(f'/v1/users/{uid}/voiceprints', headers=h).json() == []


def test_voiceprint_family_and_json_text(tmp_path):
    from eve import voiceprint
    store = Store(str(tmp_path / 'f.db'))
    uid = store.create_user('小林', Settings())
    vp = voiceprint.Voiceprints(store, fake_embedder, 0.65)
    voiceprint.start_enroll(store, uid, '妈妈', 'family', 'owner')
    for _ in range(3):
        assert vp.identify(uid, _wav(3))['speaker_id'] == 'owner'      # 录的时候身份沿用发起的主人
    assert vp.enroll_reply(uid).endswith('以后我就认得妈妈的声音了。')
    assert vp.identify(uid, _wav(3)) == {'speaker_id': 'family', 'score': 1.0}
    assert vp.current(uid) == ('family', '妈妈')
    with pytest.raises(tools.ToolError):
        tools.execute(store, uid, tools.FAMILY, 'voiceprint_enroll', {'name': '我', 'role': 'owner'})   # 家人不能给自己录成主人
    assert voiceprint.strip_speaker_json('{"speaker": "主人", "content": "开灯"}') == '开灯'
    assert voiceprint.strip_speaker_json('{不是 json}') == '{不是 json}'


def test_backup_token_expiry_and_rate_limit(tmp_path, monkeypatch):
    import os
    from eve.server import RateLimiter
    store = Store(str(tmp_path / 'b.db'))
    uid = store.create_user('小林', Settings())
    store.add_memory(uid, '人', '妈妈对花粉过敏')
    for _ in range(3):
        path = store.backup(str(tmp_path / 'bk'), keep=2)
    assert len(os.listdir(tmp_path / 'bk')) <= 2
    assert Store(path).memories(uid)[0]['text'] == '妈妈对花粉过敏'           # 备份能直接打开
    code = store.new_pair_code(uid)
    _, token = store.redeem_pair_code(code, 'iPhone')
    assert store.app_token_user(token) == uid
    store._q('UPDATE app_tokens SET last_used=?', (time.time() - 91 * 86400,))   # 91 天没用
    assert store.app_token_user(token) is None and store.app_tokens(uid) == []
    lim = RateLimiter(3)
    assert [lim.allow('k', 100.0 + i) for i in range(4)] == [True, True, True, False]
    assert lim.allow('k', 161.0) and lim.allow('别的钥匙', 101.0)
    monkeypatch.setenv('EVE_RATE_PER_MIN', '2')
    c = TestClient(create_app(Settings(db_path=str(tmp_path / 'r.db')), llm=FakeLLM()))
    assert [c.post('/v1/pair', json={'code': '1'}).status_code for _ in range(3)] == [400, 400, 429]


def test_device_cmds_long_poll(tmp_path):
    import threading
    store = Store(str(tmp_path / 'l.db'))
    c = TestClient(create_app(Settings(db_path=str(tmp_path / 'l.db')), llm=FakeLLM(), store=store))
    uid = store.create_user('小林', Settings())
    t0 = time.time()
    assert c.get(f'/v1/users/{uid}/device_cmds?target=sphere&wait=1').json() == {'cmds': []}     # 没事：等满再回
    assert time.time() - t0 >= 0.9
    threading.Timer(0.6, lambda: store.add_device_cmd(uid, {'type': 'alarm_set', 'at': '07:00'}, 'sphere')).start()
    t0 = time.time()
    r = c.get(f'/v1/users/{uid}/device_cmds?target=sphere&wait=10').json()                     # 有事：马上回
    assert r['cmds'][0]['type'] == 'alarm_set' and time.time() - t0 < 2.5


def test_compat_user_in_path(tmp_path, monkeypatch):
    # 小智服务端的大模型请求不带用户编号：编号放在地址里 /v1/u/<编号>/chat/completions
    monkeypatch.setenv('EVE_TOKEN', 'secret')
    store = Store(str(tmp_path / 'p.db'))
    c = TestClient(create_app(Settings(db_path=str(tmp_path / 'p.db')), llm=FakeLLM([text('[happy] 你好')]), store=store))
    uid = store.create_user('小林', Settings())
    store.add_ledger(uid, 'topup', 1000, '测试')
    r = c.post(f'/v1/u/{uid}/chat/completions', headers={'Authorization': 'Bearer secret'},
               json={'model': 'eve', 'messages': [{'role': 'user', 'content': '你好'}]})
    msg = r.json()['choices'][0]['message']
    said = msg['content'] or _json.loads(msg["tool_calls"][0]["function"]["arguments"])['say']   # 新用户：先交设备地址（走插件）
    assert r.status_code == 200 and '你好' in said
    assert c.post(f'/v1/u/{uid}/chat/completions', json={'messages': []}).status_code == 401


def test_errors_logged_and_daily_report(tmp_path, monkeypatch):
    monkeypatch.setenv('EVE_TOKEN', 'secret')

    class BrokenLLM:
        def create(self, *a):
            raise RuntimeError('模型服务连不上')
    store = Store(str(tmp_path / 'e.db'))
    c = TestClient(create_app(Settings(db_path=str(tmp_path / 'e.db')), llm=BrokenLLM(), store=store), raise_server_exceptions=False)
    h = {'Authorization': 'Bearer secret'}
    uid = c.post('/v1/users', json={'name': '小林'}, headers=h).json()['id']
    store.add_ledger(uid, 'topup', 1000, '测试')
    store.add_ledger(uid, 'usage', -12, '对话')
    r = c.post(f'/v1/users/{uid}/chat', json={'text': '你好'}, headers=h)
    assert r.status_code == 500 and r.json()['detail'] == '大脑出错了，已经记下来'
    rep = c.get('/v1/admin/report', headers=h).json()
    assert rep['server_errors'] == 1 and rep['errors'] == 1 and rep['requests'] >= 1
    assert '模型服务连不上' in rep['recent_errors'][0]['message'] and rep['recent_errors'][0]['user_id'] == uid
    assert rep['charged_fen'] == 12 and rep['active_users'] == 1
    assert c.get('/v1/admin/report').status_code == 401


def test_cost_cache_pricing():
    s = Settings()
    read = SimpleNamespace(input_tokens=0, output_tokens=0, cache_read_input_tokens=1_000_000, cache_creation_input_tokens=0)
    assert billing.cost_fen(s, read) == math.ceil(0.20 * 7.2 * 1.2 * 100)            # 缓存读按 $0.20 / 百万（Opus 5.5）
    split = SimpleNamespace(input_tokens=0, output_tokens=0, cache_read_input_tokens=0, cache_creation_input_tokens=2_000_000,
                            cache_creation=SimpleNamespace(ephemeral_1h_input_tokens=1_000_000, ephemeral_5m_input_tokens=1_000_000))
    assert billing.cost_fen(s, split) == math.ceil((4.0 * 2 + 4.0 * 1.25) * 7.2 * 1.2 * 100)   # 1 小时写 ×2、5 分钟写 ×1.25


def test_qwen_for_china_claude_for_intl(tmp_path, monkeypatch):
    import httpx
    from eve.qwen import QwenLLM
    monkeypatch.setenv('DASHSCOPE_API_KEY', 'sk-test')
    sent = []

    def bailian(request):                 # 假的百炼：第一次要调工具，拿到结果后回一句话
        body = _json.loads(request.content)
        sent.append(body)
        assert request.headers['authorization'] == 'Bearer sk-test' and body['model'] == 'qwen3-max'
        if not any(m['role'] == 'tool' for m in body['messages']):
            msg = {'role': 'assistant', 'content': None, 'tool_calls': [{'id': 'call_1', 'type': 'function', 'function': {
                'name': 'note_add', 'arguments': '{"text": "买创可贴"}'}}]}
            return httpx.Response(200, json={'choices': [{'message': msg, 'finish_reason': 'tool_calls'}],
                                             'usage': {'prompt_tokens': 6000, 'completion_tokens': 30, 'prompt_tokens_details': {'cached_tokens': 5000}}})
        return httpx.Response(200, json={'choices': [{'message': {'role': 'assistant', 'content': '[happy] 记下了。'}, 'finish_reason': 'stop'}],
                                         'usage': {'prompt_tokens': 6100, 'completion_tokens': 20}})

    settings = Settings(db_path=str(tmp_path / 'q.db'))
    store = Store(settings.db_path)
    claude = FakeLLM([text('[happy] Hi there.')])
    qwen = QwenLLM(settings, client=httpx.Client(transport=httpx.MockTransport(bailian)))
    agent = Agent(store, settings, claude, qwen)
    cn = store.create_user('小林', settings, region='cn')
    intl = store.create_user('Lin', settings, region='intl')
    assert store.user(cn)['monthly_cap_fen'] == 8000 and store.user(intl)['monthly_cap_fen'] == 20000
    for u in (cn, intl):
        store.add_ledger(u, 'topup', 1000, '测试')

    out = agent.handle(cn, '提醒我买创可贴')
    assert out['reply'] == '记下了。' and out['face'] == 'happy' and len(claude.calls) == 0
    assert any('买创可贴' in n['text'] for n in store.notes(cn))                       # 工具真的执行了
    first, second = sent
    assert first['messages'][0]['role'] == 'system' and '伊芙' in first['messages'][0]['content']
    assert any(t['function']['name'] == 'note_add' for t in first['tools'])
    tool_msg = next(m for m in second['messages'] if m['role'] == 'tool')               # 工具结果紧跟在调用后面
    i = second['messages'].index(tool_msg)
    assert second['messages'][i - 1]['tool_calls'][0]['id'] == 'call_1' == tool_msg['tool_call_id']
    # 千问按人民币算：1000 新输入 + 5000 缓存（2.5 元的 20%）+ 30 输出；第二次 6100 输入 + 20 输出；× 1.2
    c1 = math.ceil((1000 * 2.5 + 5000 * 0.5 + 30 * 10) / 1e6 * 1.2 * 100)
    c2 = math.ceil((6100 * 2.5 + 20 * 10) / 1e6 * 1.2 * 100)
    assert out['cost_fen'] == c1 + c2

    assert agent.handle(intl, 'hello')['reply'] == 'Hi there.' and len(claude.calls) == 1   # 海外用 Claude


def test_qwen_content_filter_is_refusal():
    import httpx
    from eve.qwen import QwenLLM, from_openai
    r = from_openai({'choices': [{'message': {'content': ''}, 'finish_reason': 'content_filter'}], 'usage': {}})
    assert r.stop_reason == 'refusal'
    blocked = httpx.MockTransport(lambda req: httpx.Response(400, json={'code': 'data_inspection_failed', 'message': 'x'}))
    resp = QwenLLM(Settings(), client=httpx.Client(transport=blocked)).create('人设', [{'role': 'user', 'content': [{'type': 'text', 'text': 'x'}]}], [])
    assert resp.stop_reason == 'refusal' and resp.usage.provider == 'qwen'


def test_home_assistant(tmp_path, monkeypatch):
    monkeypatch.setenv('EVE_ALLOW_PRIVATE_INTEGRATIONS', '1')     # 假服务器的域名查不到：这里不查地址（另有测试专门查）
    import httpx
    from eve import homeassistant
    monkeypatch.setenv('EVE_TOKEN', 'secret')
    monkeypatch.setenv('EVE_DATA_KEY', 'k')
    states = {'light.living': {'state': 'off', 'attributes': {'friendly_name': '客厅灯'}},
              'climate.bedroom': {'state': 'cool', 'attributes': {'friendly_name': '卧室空调', 'temperature': 26}},
              'sensor.temp': {'state': '23', 'attributes': {}}}
    calls = []

    def ha(req):                                        # 假的 Home Assistant
        if req.headers['authorization'] != 'Bearer good':
            return httpx.Response(401)
        if req.url.path == '/api/':
            return httpx.Response(200, json={'message': 'API running.'})
        if req.url.path == '/api/states':
            return httpx.Response(200, json=[{'entity_id': k, **v} for k, v in states.items()])
        domain, service = req.url.path.split('/')[-2:]
        data = _json.loads(req.content)
        calls.append((domain, service, data))
        e = states[data['entity_id']]
        if service == 'turn_on':
            e['state'] = 'on'
            if 'brightness_pct' in data:
                e['attributes']['brightness'] = round(data['brightness_pct'] * 2.55)
        elif service == 'turn_off':
            e['state'] = 'off'
        elif service == 'set_temperature':
            e['attributes']['temperature'] = data['temperature']
        return httpx.Response(200, json=[])
    monkeypatch.setattr(homeassistant, 'TRANSPORT', httpx.MockTransport(ha))
    store = Store(str(tmp_path / 'h.db'))
    c = TestClient(create_app(Settings(db_path=str(tmp_path / 'h.db')), llm=FakeLLM(), store=store))
    h = {'Authorization': 'Bearer secret'}
    uid = c.post('/v1/users', json={'name': '小林'}, headers=h).json()['id']
    r = c.put(f'/v1/users/{uid}/integrations/home_assistant', json={'url': 'https://ha.example.com', 'token': 'bad'}, headers=h)
    assert r.status_code == 400 and '令牌不对' in r.json()['detail']
    assert c.put(f'/v1/users/{uid}/integrations/home_assistant', json={'url': 'https://ha.example.com', 'token': 'good'}, headers=h).json()['ok']
    assert c.get(f'/v1/users/{uid}/integrations', headers=h).json()[0]['kind'] == 'home_assistant'
    assert store._q('SELECT config FROM integrations')[0]['config'].startswith('enc:')          # 令牌加密存

    devs = _json.loads(tools.execute(store, uid, tools.OWNER, 'home_list', {}))
    assert [d['id'] for d in devs] == ['light.living', 'climate.bedroom']                        # 传感器这类不管
    assert '客厅灯' in tools.execute(store, uid, tools.OWNER, 'home_control', {'device_id': 'light.living', 'action': 'set', 'value': 40})
    assert calls[-1] == ('light', 'turn_on', {'entity_id': 'light.living', 'brightness_pct': 40})
    tools.execute(store, uid, tools.FAMILY, 'home_control', {'device_id': 'climate.bedroom', 'action': 'set', 'value': 24})   # 家人也能调
    assert calls[-1] == ('climate', 'set_temperature', {'entity_id': 'climate.bedroom', 'temperature': 24})
    light_act = next(a for a in store.actions(uid) if '客厅灯' in a['text'])
    tools.undo(store, uid, light_act)                                                            # 撤销：灯关回去
    assert calls[-1] == ('light', 'turn_off', {'entity_id': 'light.living'})
    with pytest.raises(tools.ToolError):
        tools.execute(store, uid, tools.OWNER, 'home_control', {'device_id': 'light.nope', 'action': 'on'})
    assert c.delete(f'/v1/users/{uid}/integrations/home_assistant', headers=h).json()['ok']
    assert 'living_light' in tools.execute(store, uid, tools.OWNER, 'home_list', {})             # 断开后回到演示设备


def test_caldav_calendar(tmp_path, monkeypatch):
    monkeypatch.setenv('EVE_ALLOW_PRIVATE_INTEGRATIONS', '1')     # 假服务器的域名查不到：这里不查地址（另有测试专门查）
    import httpx
    from eve import calendar_sync, integrations
    monkeypatch.setenv('EVE_TZ', 'Asia/Shanghai')
    stored = {'/cal/home/work/e1.ics': ('BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nUID:e1\r\nSUMMARY:牙医\\, 复查\r\n'
                                        'DTSTART:20261102T070000Z\r\nDTEND:20261102T080000Z\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n'),
              '/cal/home/work/e2.ics': ('BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nUID:e2\r\nSUMMARY:和妈妈吃饭\r\n'
                                        'DTSTART;TZID=Asia/Shanghai:20261102T183000\r\nDTEND;TZID=Asia/Shanghai:20261102T200000\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n')}
    ms = 'xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav"'

    def server(req):                                  # 假的 iCloud：账号 → 日历主目录 → 日历
        if req.headers.get('authorization') != 'Basic ' + __import__('base64').b64encode(b'lin@icloud.com:app-pass').decode():
            return httpx.Response(401)
        p = req.url.path
        if req.method == 'PROPFIND' and p == '/':
            return httpx.Response(207, text=f'<d:multistatus {ms}><d:response><d:href>/</d:href><d:propstat><d:prop><d:current-user-principal><d:href>/123/principal/</d:href></d:current-user-principal></d:prop></d:propstat></d:response></d:multistatus>')
        if req.method == 'PROPFIND' and p == '/123/principal/':
            return httpx.Response(207, text=f'<d:multistatus {ms}><d:response><d:href>{p}</d:href><d:propstat><d:prop><c:calendar-home-set><d:href>/cal/home/</d:href></c:calendar-home-set></d:prop></d:propstat></d:response></d:multistatus>')
        if req.method == 'PROPFIND' and p == '/cal/home/':
            return httpx.Response(207, text=(f'<d:multistatus {ms}>'
                '<d:response><d:href>/cal/home/</d:href><d:propstat><d:prop><d:resourcetype><d:collection/></d:resourcetype></d:prop></d:propstat></d:response>'
                '<d:response><d:href>/cal/home/todo/</d:href><d:propstat><d:prop><d:resourcetype><d:collection/><c:calendar/></d:resourcetype><c:supported-calendar-component-set><c:comp name="VTODO"/></c:supported-calendar-component-set></d:prop></d:propstat></d:response>'
                '<d:response><d:href>/cal/home/work/</d:href><d:propstat><d:prop><d:resourcetype><d:collection/><c:calendar/></d:resourcetype><c:supported-calendar-component-set><c:comp name="VEVENT"/></c:supported-calendar-component-set></d:prop></d:propstat></d:response>'
                '</d:multistatus>'))
        if req.method == 'REPORT':
            assert 'start="20261101T160000Z" end="20261102T160000Z"' in req.content.decode()   # 北京时间这一整天
            rs = ''.join(f'<d:response><d:href>{h}</d:href><d:propstat><d:prop><c:calendar-data>{body}</c:calendar-data></d:prop></d:propstat></d:response>' for h, body in stored.items())
            return httpx.Response(207, text=f'<d:multistatus {ms}>{rs}</d:multistatus>')
        if req.method == 'PUT':
            stored[p] = req.content.decode()
            return httpx.Response(201)
        if req.method == 'DELETE':
            stored.pop(p)
            return httpx.Response(204)
        return httpx.Response(405)
    monkeypatch.setattr(calendar_sync, 'TRANSPORT', httpx.MockTransport(server))
    store = Store(str(tmp_path / 'c.db'))
    uid = store.create_user('小林', Settings())
    with pytest.raises(integrations.IntegrationError, match='App 专用密码'):
        integrations.check('caldav', {'url': 'https://caldav.icloud.com', 'username': 'lin@icloud.com', 'password': 'login-pass'})
    cfg = integrations.check('caldav', {'url': 'https://caldav.icloud.com', 'username': 'lin@icloud.com', 'password': 'app-pass'})
    assert cfg['calendar'] == 'https://caldav.icloud.com/cal/home/work/'          # 跳过只放待办的那个
    store.set_integration(uid, 'caldav', cfg)
    evs = _json.loads(tools.execute(store, uid, tools.OWNER, 'calendar_list', {'date': '2026-11-02'}))
    assert evs == [{'title': '牙医, 复查', 'start': '2026-11-02T15:00', 'end': '2026-11-02T16:00'},       # UTC 7 点 = 北京 15 点
                   {'title': '和妈妈吃饭', 'start': '2026-11-02T18:30', 'end': '2026-11-02T20:00'}]
    assert '日历' in tools.execute(store, uid, tools.OWNER, 'calendar_add', {'title': '交报销单', 'start': '2026-11-03T10:00', 'end': '2026-11-03T10:30'})
    new = [k for k in stored if k.startswith('/cal/home/work/') and k not in ('/cal/home/work/e1.ics', '/cal/home/work/e2.ics')]
    assert len(new) == 1 and 'SUMMARY:交报销单' in stored[new[0]] and 'DTSTART:20261103T020000Z' in stored[new[0]]
    tools.undo(store, uid, next(a for a in store.actions(uid) if '交报销单' in a['text']))       # 撤销：从日历里删掉
    assert new[0] not in stored


def test_imap_mail(tmp_path, monkeypatch):
    monkeypatch.setenv('EVE_ALLOW_PRIVATE_INTEGRATIONS', '1')     # 假服务器的域名查不到：这里不查地址（另有测试专门查）
    from eve import mail
    raw1 = ('From: =?utf-8?b?5byg5oC7?= <zhang@corp.com>\r\nSubject: =?utf-8?b?5ZGo5Zub5byA5Lya?=\r\nDate: Fri, 30 Oct 2026 09:00:00 +0800\r\n'
            'Content-Type: text/plain; charset=utf-8\r\n\r\n周四下午三点在 3 楼会议室开会，带上方案。').encode()

    class FakeIMAP:
        def __init__(self, host, port):
            assert host == 'imap.qq.com' and port == 993
            self.readonly = None
        def login(self, u, p):
            if p != 'auth-code':
                raise mail.imaplib.IMAP4.error('LOGIN failed: authentication error')
        def select(self, box, readonly=False):
            self.readonly = readonly
        def search(self, charset, crit):
            assert crit == 'UNSEEN'
            return 'OK', [b'7']
        def fetch(self, mid, what):
            assert 'PEEK' in what and self.readonly                  # 只读，不标已读
            return 'OK', [(b'7 (BODY[] {100}', raw1)]
        def logout(self):
            pass
    monkeypatch.setattr(mail, 'IMAP', FakeIMAP)
    store = Store(str(tmp_path / 'm.db'))
    uid = store.create_user('小林', Settings())
    with pytest.raises(tools.ToolError, match='还没接邮箱'):
        tools.execute(store, uid, tools.OWNER, 'email_unread', {})
    from eve import integrations
    with pytest.raises(integrations.IntegrationError, match='授权码'):
        integrations.check('imap', {'host': 'imap.qq.com', 'username': 'lin@qq.com', 'password': 'login-pass'})
    store.set_integration(uid, 'imap', integrations.check('imap', {'host': 'imap.qq.com', 'username': 'lin@qq.com', 'password': 'auth-code'}))
    lst = _json.loads(tools.execute(store, uid, tools.OWNER, 'email_unread', {}))
    assert lst == [{'id': '7', 'from': '张总', 'subject': '周四开会', 'date': 'Fri, 30 Oct 2026 09:00:00 +0800'}]
    assert '3 楼会议室' in _json.loads(tools.execute(store, uid, tools.OWNER, 'email_read', {'id': '7'}))['text']
    with pytest.raises(tools.ToolError):
        tools.execute(store, uid, tools.FAMILY, 'email_unread', {})                         # 家人看不了主人的邮件


def test_integrations_block_internal_addresses(tmp_path, monkeypatch):
    # 主人填的地址不能是服务器内网（防 SSRF）：本机、内网、云服务器元数据地址都不让连
    from eve import integrations, netguard
    monkeypatch.delenv('EVE_ALLOW_PRIVATE_INTEGRATIONS', raising=False)
    for url in ('http://127.0.0.1:8100', 'https://10.0.0.5', 'http://169.254.169.254/latest/meta-data', 'https://[::1]'):
        with pytest.raises(netguard.Blocked):
            netguard.check_url(url)
        with pytest.raises(integrations.IntegrationError, match='内网'):
            integrations.check('home_assistant', {'url': url, 'token': 't'})
    with pytest.raises(integrations.IntegrationError, match='内网'):
        integrations.check('imap', {'host': '192.168.1.2', 'username': 'a', 'password': 'b'})
    with pytest.raises(netguard.Blocked):
        netguard.check_url('file:///etc/passwd')


def test_family_cannot_touch_owners_real_calendar(tmp_path):
    store = Store(str(tmp_path / 'f.db'))
    uid = store.create_user('小林', Settings())
    store.set_integration(uid, 'caldav', {'url': 'https://caldav.icloud.com', 'username': 'a', 'password': 'b', 'calendar': 'https://caldav.icloud.com/c/'})
    for name, inp in (('calendar_list', {'date': '2026-11-02'}), ('calendar_add', {'title': 'x', 'start': '2026-11-02T10:00', 'end': '2026-11-02T11:00'})):
        with pytest.raises(tools.ToolError, match='只有主人'):
            tools.execute(store, uid, tools.FAMILY, name, inp)


def test_diary(tmp_path, monkeypatch):
    """相册 / 日记：按天整理做过的事"""
    monkeypatch.setenv('EVE_TOKEN', 'secret')
    store = Store(str(tmp_path / 'd.db'))
    c = TestClient(create_app(Settings(db_path=str(tmp_path / 'd.db')), llm=FakeLLM(), store=store))
    h = {'Authorization': 'Bearer secret'}
    uid = c.post('/v1/users', json={'name': '小林'}, headers=h).json()['id']
    tools.execute(store, uid, tools.OWNER, 'home_control', {'device_id': 'living_light', 'action': 'set', 'value': 60})
    tools.execute(store, uid, tools.OWNER, 'note_add', {'text': '买牛奶'})
    store.take_device_cmds(uid)
    from eve import diary
    days = c.get(f'/v1/users/{uid}/diary', headers=h).json()
    today = days[0]
    assert today['title'] == '今天' and len(days) == 1
    assert '开关了 1 次' in today['note'] and '记了 1 件小事' in today['note']
    assert any(it['text'] == '客厅吸顶灯开了，亮度 60%' for it in today['items'])          # 设备那条翻成人话
    assert diary.pretty('加了日程：2026-11-02T15:00 牙医', 'calendar') == '加了日程：11月2日 15:00 牙医'
    other = c.post('/v1/users', json={'name': '别人'}, headers=h).json()['id']
    # 空的一天
    from eve import diary
    assert diary.days(store, other)[0]['note'] == '今天很安静，我在家等你。'


def test_cover_order(library, env):
    """封面：先专辑封面，没有就用单曲封面"""
    from PIL import Image
    settings, store, uid = env
    # 夜曲不在专辑文件夹里：用它自己的同名图片（单曲封面）
    Image.new('RGB', (64, 64), (0, 255, 0)).save(library / '小雨 - 夜曲.png')
    src = _music.SOURCES[0]
    night = next(t for t in src._tracks() if t.title == '夜曲')
    tex = _music.cover_texture(src.cover(night))
    assert tex[1] > 200 and tex[0] < 40                                                  # 绿的：单曲封面
    # 晴天：专辑文件夹里同时有专辑封面和单曲封面，用专辑的
    Image.new('RGB', (64, 64), (0, 255, 0)).save(library / '叶惠美' / '周杰伦 - 晴天.png')
    sunny = next(t for t in src._tracks() if t.title == '晴天')
    tex = _music.cover_texture(src.cover(sunny))
    assert tex[0] > 200 and tex[1] < 60                                                  # 左边是红的：专辑封面
    # Subsonic：先拿专辑封面，拿不到再用歌自己的封面
    calls = []

    def http(url):
        calls.append(url)
        if 'getAlbum.view' in url:
            return _json.dumps({"subsonic-response": {"status": "ok", "album": {'coverArt': 'al-9'}}}).encode()
        if 'getCoverArt.view' in url:
            return b'\x89PNGfake' if 'id=al-9' in url else b'{"subsonic-response":{"status":"failed"}}'
        raise RuntimeError(url)
    ss = _music.SubsonicSource('http://nd', 'u', 'p', http=http)
    t = _music.Track('subsonic:5', '晴天', '周杰伦', '叶惠美', 200, 'a9', 'mf-5')
    assert ss.cover(t) == b'\x89PNGfake' and any('getAlbum.view' in c for c in calls)


def test_family_memories_names_and_privacy_with_guests(tmp_path):
    """学 HomeView：认出是谁 → 叫名字、记得他自己的事；家里有客人 → 私事只说个大概；声音差一点像主人、主人手机在家 → 算主人"""
    from eve import presence, voiceprint

    def emb(data):                                        # 1 = 主人；2 = 主人感冒了（和主人有点像，差一点到门槛）；3 = 妈妈；5 = 客人
        from eve.voiceprint import read_wav
        sr, x = read_wav(data)
        who = round(float(x[0]) * 32768 / 100)
        v = {1: [1, 0, 0, 0], 2: [0.62, 0.785, 0, 0], 3: [0, 0, 1, 0]}.get(who, [0, 0, 0, 1])
        return v, len(x) / sr

    settings = Settings(db_path=str(tmp_path / 'p.db'))
    store = Store(settings.db_path)
    uid = store.create_user('小林', settings)
    store.add_ledger(uid, 'topup', 1000, '测试')
    vp = voiceprint.Voiceprints(store, emb, 0.65)
    store.add_voiceprint(uid, '小林', 'owner', [1, 0, 0, 0])
    store.add_voiceprint(uid, '妈妈', 'family', [0, 0, 1, 0])

    # 妈妈说自己的喜好：记在妈妈名下；妈妈只看得到自己的，主人看得到全部
    assert vp.identify(uid, _wav(3))['speaker_id'] == 'family'
    out = tools.execute(store, uid, tools.FAMILY, 'remember', {'category': '习惯', 'text': '不吃香菜', 'person': '小林'}, '妈妈')
    assert '记在妈妈名下' in out
    store.add_memory(uid, '约定', '周五交房租')
    from eve.agent import system_prompt
    fam = system_prompt(store, uid, tools.FAMILY, 'Asia/Shanghai', '妈妈')[1]['text']
    assert '关于妈妈你记得的事' in fam and '不吃香菜' in fam and '房租' not in fam
    own = system_prompt(store, uid, tools.OWNER, 'Asia/Shanghai', '小林')[1]['text']
    assert '〔妈妈〕 不吃香菜' in own and '房租' in own
    mid = store.memories(uid, None)[0]['id']
    with pytest.raises(tools.ToolError):
        tools.execute(store, uid, tools.FAMILY, 'forget', {'memory_id': mid}, '妈妈')   # 家人删不了主人的
    tools.execute(store, uid, tools.FAMILY, 'calendar_add', {'title': '游泳', 'start': '2026-11-20T18:00', 'end': '2026-11-20T19:00'}, '妈妈')
    assert store.events(uid, '2026-11-20')[0]['title'] == '妈妈：游泳'
    # 等确认的事：家人只知道有几件，看不到内容和金额
    store.add_pending(uid, 'payment', '湖边酒店 468.00 元', {'amount_fen': 46800})
    fam = system_prompt(store, uid, tools.FAMILY, 'Asia/Shanghai', '妈妈')[1]['text']
    assert '有 1 件' in fam and '468' not in fam

    # 有客人说话 → 此刻家里有客人：消息只说谁发来的、几条，不标已读
    store.add_inbox(uid, '微信', '老王', '明天的会改到下午三点')
    assert vp.identify(uid, _wav(5))['speaker_id'] == ''
    assert presence.guests_around(store, uid)
    assert '有客人' in system_prompt(store, uid, tools.OWNER, 'Asia/Shanghai', '小林')[1]['text']
    out = tools.execute(store, uid, tools.OWNER, 'messages_unread', {})
    assert '家里有客人' in out and '老王' in out and '三点' not in out
    assert len(store.inbox(uid)) == 1                                     # 还没读
    assert '三点' in tools.execute(store, uid, tools.OWNER, 'messages_read_aloud', {})   # 主人说「念吧」
    store.set_kv(uid, 'guest_heard_at', time.time() - 700)               # 客人走了 10 分钟以上
    assert not presence.guests_around(store, uid)

    # 主人感冒了声音有点变：手机不在家 → 不认；手机就在家 → 算主人
    assert vp.identify(uid, _wav(2))['speaker_id'] == ''
    store.set_kv(uid, 'places', {'家': {'lat': 31.2304, 'lon': 121.4737, 'address': '家'}})
    store.set_kv(uid, 'location', {'lat': 31.2500, 'lon': 121.4737, 'at': time.time()})   # 2 公里外
    assert presence.phone_home(store, uid) is False
    assert vp.identify(uid, _wav(2))['speaker_id'] == ''
    store.set_kv(uid, 'location', {'lat': 31.2305, 'lon': 121.4738, 'at': time.time()})   # 在家
    assert presence.phone_home(store, uid) is True
    assert vp.identify(uid, _wav(2))['speaker_id'] == 'owner'
    assert vp.identify(uid, _wav(5))['speaker_id'] == ''                  # 完全不像的还是客人


def test_glance_next_event_minutes(tmp_path):
    """球待机走近时显示「下一个日程还有几分钟」：只给分钟数，不给标题"""
    import datetime
    from zoneinfo import ZoneInfo
    store = Store(str(tmp_path / 'g.db'))
    uid = store.create_user('小林', Settings())
    tz = ZoneInfo(Settings().timezone)
    now = datetime.datetime(2026, 11, 20, 9, 0, tzinfo=tz)
    assert tools.next_event_minutes(store, uid, now) is None
    store.add_event(uid, '早会', '2026-11-20T08:30', '2026-11-20T09:00')        # 已经过了
    store.add_event(uid, '看牙', '2026-11-20T09:40', '2026-11-20T10:30')
    store.add_event(uid, '取快递', '2026-11-20T09:25', '2026-11-20T09:35')
    assert tools.next_event_minutes(store, uid, now) == 25


def test_household_chores_shared(tmp_path):
    """家务共享记录：妈妈说狗喂过了 → 小林问狗喂了吗，知道是妈妈几点喂的；说法不一样也对得上"""
    from eve import companion
    store = Store(str(tmp_path / 'c.db'))
    uid = store.create_user('小林', Settings())
    t0 = time.time() - 3600
    assert companion.chore_log(store, uid, '喂狗', '妈妈', '半碗', now=t0) == '喂狗'
    out = tools.execute(store, uid, tools.OWNER, 'chore_check', {'item': '狗喂了吗'}, '小林')
    assert '妈妈' in out and '半碗' in out and '1 小时前' in out
    assert '记下了' in tools.execute(store, uid, tools.FAMILY, 'chore_log', {'item': '给狗喂饭'}, '爸爸')
    out = companion.chore_check(store, uid, '喂狗')
    assert out.startswith('「喂狗」最近一次：爸爸') and '再往前：妈妈' in out
    assert '没人记过' in companion.chore_check(store, uid, '浇花')
    assert 'chore_log' in [t['name'] for t in tools.tools_for(tools.FAMILY)]
    assert 'chore_log' not in [t['name'] for t in tools.tools_for(tools.GUEST)]


def test_closeness_grows_and_milestone(tmp_path):
    """越处越熟：刚认识 → 熟悉了 → 老朋友；第 100 天提一句纪念日，提过就不再提"""
    from eve import companion
    store = Store(str(tmp_path / 'k.db'))
    uid = store.create_user('小林', Settings())
    created = store.user(uid)['created']
    days, stage, text = companion.closeness(store, uid, now=created + 3600)
    assert days == 1 and stage == '刚认识'
    store.set_kv(uid, 'turns', 120)
    assert companion.closeness(store, uid, now=created + 20 * 86400)[1] == '熟悉了'
    store.set_kv(uid, 'turns', 900)
    days, stage, text = companion.closeness(store, uid, now=created + 99 * 86400 + 3600)
    assert days == 100 and stage == '老朋友' and '纪念日' in text and '轻轻提一句' in text
    store.set_kv(uid, 'milestone_said', 100)
    assert '已经提过了' in companion.closeness(store, uid, now=created + 99 * 86400 + 7200)[2]


class FakeHA:
    def __init__(self, dark=True):
        self.calls, self.dark = [], dark

    def devices(self):
        return [{'id': 'light.living', 'name': '客厅灯', 'kind': 'light', 'state': {'on': False}},
                {'id': 'light.porch', 'name': '玄关灯', 'kind': 'light', 'state': {'on': False}}]

    def control(self, e, action, value=None):
        self.calls.append((e, action))

    def _req(self, method, path, **kw):
        return {'state': 'below_horizon' if self.dark else 'above_horizon'}


def test_auto_lights_on_presence(tmp_path, monkeypatch):
    """看到人就开灯：天黑后房间来人 → 开选好的灯；没人 30 分钟 → 关；白天来人不开；没开这个功能什么都不做"""
    from eve import companion
    store = Store(str(tmp_path / 'l.db'))
    uid = store.create_user('小林', Settings())
    ha = FakeHA()
    monkeypatch.setattr(companion, '_ha', lambda s, u: ha)
    assert companion.on_presence(store, uid, 'arrived') == 'off'
    out = tools.execute(store, uid, tools.OWNER, 'auto_lights', {'action': 'on', 'lights': ['客厅']})
    assert '客厅灯' in out
    assert companion.on_presence(store, uid, 'arrived') == 'on' and ha.calls == [('light.living', 'on')]
    assert companion.on_presence(store, uid, 'empty') == 'off-lights' and ha.calls[-1] == ('light.living', 'off')
    assert companion.on_presence(store, uid, 'empty') == 'nothing'          # 不是伊芙开的灯不去关
    ha.dark = False
    assert companion.on_presence(store, uid, 'arrived') == 'bright'
    with pytest.raises(tools.ToolError):
        tools.execute(store, uid, tools.OWNER, 'auto_lights', {'action': 'on', 'lights': ['厨房']})
    assert 'auto_lights' not in [t['name'] for t in tools.tools_for(tools.FAMILY)]


def test_leave_reminder_with_traffic(tmp_path, monkeypatch):
    """出门提醒：日程有地点 → 按路况算路上时间，提前 10 分钟提醒；只提醒一次；挂坠戴在身上就从挂坠说"""
    import datetime
    from zoneinfo import ZoneInfo
    from eve import companion, outdoor

    class FakeMap:
        def find(self, text, near=None):
            return text, 31.24, 121.50

        def driving_minutes(self, o, d):
            return 35

    monkeypatch.setattr(outdoor, 'MAP', {'provider': FakeMap()})
    store = Store(str(tmp_path / 'r.db'))
    uid = store.create_user('小林', Settings())
    store.set_kv(uid, 'places', {'家': {'lat': 31.23, 'lon': 121.47, 'address': '家'}})
    tz = ZoneInfo(Settings().timezone)
    day = datetime.datetime(2026, 11, 20, tzinfo=tz)
    tools.execute(store, uid, tools.OWNER, 'calendar_add', {'title': '看牙', 'start': '2026-11-20T15:00', 'end': '2026-11-20T16:00', 'location': '仁济医院'})
    tools.execute(store, uid, tools.OWNER, 'calendar_add', {'title': '开会', 'start': '2026-11-20T15:30', 'end': '2026-11-20T16:00'})   # 在家，没地点
    at = lambda h, m: day.replace(hour=h, minute=m).timestamp()
    assert companion.due_reminders(store, uid, now=at(14, 0)) == []             # 还早：14:15 才该提醒
    out = companion.due_reminders(store, uid, now=at(14, 16), weather_fn=lambda: {'rain_pct': 70})
    assert len(out) == 1 and '仁济医院' in out[0][1] and '35 分钟' in out[0][1] and '带伞' in out[0][1]
    assert companion.due_reminders(store, uid, now=at(14, 20)) == []            # 只提醒一次
    assert companion.send_reminder(store, uid, out[0][1]) == 'sphere'
    store.set_kv(uid, 'pendant_state', {'docked': False, 'earphone': False, 'at': time.time()})
    assert companion.send_reminder(store, uid, '测试') == 'pendant'
    c = store.take_device_cmds(uid, 'pendant')[-1]
    assert c['type'] == 'remind' and c['text'] == '测试'
