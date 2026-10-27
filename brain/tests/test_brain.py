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
    assert any('已发出' in a['text'] for a in store.actions(uid))


def test_family_cannot_pay_and_guest_has_no_tools(env):
    settings, store, uid = env
    llm = FakeLLM([use('request_payment', {'merchant': 'x', 'item': 'y', 'amount_yuan': 1})], [text('[calm] 这个要主人来。')])
    out = Agent(store, settings, llm).handle(uid, '帮我买个东西', role=tools.FAMILY, speaker='小雨')
    assert 'request_payment' not in llm.calls[0]['tools']
    assert store.pending(uid) == [] and out['reply'] == '这个要主人来。'
    tool_result = llm.calls[1]['messages'][-1]['content'][0]
    assert tool_result['is_error']                      # 就算模型硬调用，代码也会拒绝
    llm2 = FakeLLM([text('[happy] 你好呀')])
    Agent(store, settings, llm2).handle(uid, '你好', role=tools.GUEST)
    assert llm2.calls[0]['tools'] == []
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
    r = c.post('/v1/chat/completions', json={'user': uid, 'messages': [{'role': 'user', 'content': '晚上好'}]}, headers=h).json()
    assert r['choices'][0]['message']['content'] == '晚上好' and r['eve']['face'] == 'happy'
