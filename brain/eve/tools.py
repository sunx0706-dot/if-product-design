"""IF 能用的工具：定义（给模型看）+ 执行（真正去做）。

规则写在代码里，不靠模型自觉：
- 付款、发消息只会生成「待确认」，永远不会在这里直接执行；
- 家人只能用基础功能，访客只能聊天；
- 改了东西的操作都记进「她做过的事」，能撤销的附上撤销信息。
"""
import json

from .store import new_id

OWNER, FAMILY, GUEST = 'owner', 'family', 'guest'

TOOLS = [
    {
        'name': 'remember',
        'description': '记住关于主人的一件事（人、习惯、地点、约定）。只在主人明确说出、或明显以后用得上时才记。记之前不需要问。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['category', 'text'], 'properties': {
            'category': {'type': 'string', 'enum': ['人', '习惯', '地点', '约定', '其他']},
            'text': {'type': 'string', 'description': '一句话，比如「妈妈对花粉过敏」'}}},
    },
    {
        'name': 'forget',
        'description': '删掉一条记忆。主人说「忘掉」「别记这个」时用。删了就真的没了。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['memory_id'], 'properties': {
            'memory_id': {'type': 'string'}}},
    },
    {
        'name': 'calendar_list',
        'description': '查某一天的日程。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['date'], 'properties': {
            'date': {'type': 'string', 'description': 'YYYY-MM-DD'}}},
    },
    {
        'name': 'calendar_add',
        'description': '加一个日程。小事，直接办，不用确认。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['title', 'start', 'end'], 'properties': {
            'title': {'type': 'string'},
            'start': {'type': 'string', 'description': 'YYYY-MM-DDTHH:MM'},
            'end': {'type': 'string', 'description': 'YYYY-MM-DDTHH:MM'}}},
    },
    {
        'name': 'note_add',
        'description': '随口记：把主人随口说的待办记下来（比如「提醒我买创可贴」）。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['text'], 'properties': {
            'text': {'type': 'string'},
            'due': {'type': 'string', 'description': '可选，YYYY-MM-DD 或 YYYY-MM-DDTHH:MM'}}},
    },
    {
        'name': 'home_list',
        'description': '列出家里能控制的设备和它们现在的状态。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'properties': {}},
    },
    {
        'name': 'home_control',
        'description': '控制家里的设备：开、关，或设一个数值（灯的亮度 0–100、空调温度 16–30、窗帘开合 0–100）。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['device_id', 'action'], 'properties': {
            'device_id': {'type': 'string'},
            'action': {'type': 'string', 'enum': ['on', 'off', 'set']},
            'value': {'type': 'number'}}},
    },
    {
        'name': 'request_payment',
        'description': ('替主人付款（订酒店、买东西、叫车等）。调用后不会马上付，而是生成一条「等你确认」，'
                        '主人在家按底座指纹、或在外面用手机面容确认后才会付。调用后要向主人复述：商家、内容、金额。'),
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['merchant', 'item', 'amount_yuan'], 'properties': {
            'merchant': {'type': 'string'},
            'item': {'type': 'string', 'description': '买的是什么，带上日期、数量等关键信息'},
            'amount_yuan': {'type': 'number'},
            'note': {'type': 'string', 'description': '可选：退改规则等主人该知道的事'}}},
    },
    {
        'name': 'messages_unread',
        'description': '看主人新收到的微信、短信（手机和挂坠转过来的通知）。主人问「有什么新消息」「谁找我」时用；看完的会标成已读。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'properties': {}},
    },
    {
        'name': 'send_message',
        'description': ('替主人发消息或邮件，也用来回复刚收到的微信。调用后不会马上发，而是生成一条「等你确认」；'
                        '主人说「确认」后，微信和短信由主人的手机发出（不用主人动手），邮件直接发。调用后要把收件人和内容复述一遍。'),
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['to', 'channel', 'text'], 'properties': {
            'to': {'type': 'string'},
            'channel': {'type': 'string', 'enum': ['微信', '短信', '邮件']},
            'text': {'type': 'string'}}},
    },
]

# 每种身份能用哪些工具
ALLOWED = {
    OWNER: {t['name'] for t in TOOLS},
    FAMILY: {'calendar_list', 'calendar_add', 'note_add', 'home_list', 'home_control'},   # 私人消息只有主人能听
    GUEST: set(),
}


def tools_for(role):
    return [t for t in TOOLS if t['name'] in ALLOWED[role]]


class ToolError(Exception):
    pass


def _need(inp, *keys):
    for k in keys:
        if k not in inp or inp[k] in (None, ''):
            raise ToolError(f'缺少参数 {k}')


def execute(store, uid, role, name, inp):
    """执行一个工具，返回给模型看的结果（字符串）。出错时抛 ToolError。"""
    if name not in ALLOWED[role]:
        raise ToolError('这个身份不能用这个功能。请告诉对方需要主人来办。')
    inp = inp or {}

    if name == 'remember':
        _need(inp, 'category', 'text')
        mid = store.add_memory(uid, inp['category'], inp['text'])
        return f'已记住（编号 {mid}）'
    if name == 'forget':
        _need(inp, 'memory_id')
        if not store.delete_memory(uid, inp['memory_id']):
            raise ToolError('没有这条记忆')
        return '已删除'

    if name == 'calendar_list':
        _need(inp, 'date')
        evs = store.events(uid, inp['date'])
        return json.dumps([{k: e[k] for k in ('id', 'title', 'start', 'end')} for e in evs], ensure_ascii=False) if evs else '这天没有日程'
    if name == 'calendar_add':
        _need(inp, 'title', 'start', 'end')
        eid = store.add_event(uid, inp['title'], inp['start'], inp['end'])
        store.log_action(uid, f'加了日程：{inp["start"]} {inp["title"]}', undo={'type': 'delete_event', 'id': eid})
        return f'已加入日程（编号 {eid}）'
    if name == 'note_add':
        _need(inp, 'text')
        nid = store.add_note(uid, inp['text'], inp.get('due'))
        store.log_action(uid, f'随口记：{inp["text"]}')
        return f'已记下（编号 {nid}）'

    if name == 'home_list':
        return json.dumps([{k: d[k] for k in ('id', 'name', 'room', 'kind', 'state')} for d in store.devices(uid)], ensure_ascii=False)
    if name == 'home_control':
        _need(inp, 'device_id', 'action')
        dev = next((d for d in store.devices(uid) if d['id'] == inp['device_id']), None)
        if not dev:
            raise ToolError('没有这个设备，先用 home_list 看看有哪些')
        before = dict(dev['state'])
        state = dict(before)
        key = {'light': 'brightness', 'ac': 'temp', 'curtain': 'open'}[dev['kind']]
        if inp['action'] in ('on', 'off'):
            if dev['kind'] == 'curtain':
                state['open'] = 100 if inp['action'] == 'on' else 0
            else:
                state['on'] = inp['action'] == 'on'
        else:
            if 'value' not in inp:
                raise ToolError('set 需要 value')
            lo, hi = {'brightness': (0, 100), 'temp': (16, 30), 'open': (0, 100)}[key]
            v = inp['value']
            if not lo <= v <= hi:
                raise ToolError(f'{key} 要在 {lo}–{hi} 之间')
            state[key] = v
            if dev['kind'] != 'curtain':
                state['on'] = True
        store.set_device_state(uid, dev['id'], state)
        store.log_action(uid, f'{dev["name"]}：{json.dumps(state, ensure_ascii=False)}', undo={'type': 'device_state', 'id': dev['id'], 'state': before})
        return f'{dev["name"]} 现在是 {json.dumps(state, ensure_ascii=False)}'

    if name == 'request_payment':
        _need(inp, 'merchant', 'item', 'amount_yuan')
        amount = float(inp['amount_yuan'])
        if amount <= 0:
            raise ToolError('金额要大于 0')
        summary = f'{inp["merchant"]} · {inp["item"]} · ¥{amount:.2f}'
        pid = store.add_pending(uid, 'payment', summary, {**inp, 'amount_fen': round(amount * 100)})
        return (f'已生成待确认（编号 {pid}），还没有付款。请向主人复述：{summary}'
                + (f'；{inp["note"]}' if inp.get('note') else '') + '。告诉主人：在家按底座指纹，或在手机锁屏上用面容确认。')
    if name == 'messages_unread':
        msgs = store.inbox(uid)
        if not msgs:
            return '没有新消息'
        store.mark_inbox_read(uid, [m['id'] for m in msgs])
        return json.dumps([{'来自': m['sender'], 'App': m['app'], '内容': m['text']} for m in msgs], ensure_ascii=False)

    if name == 'send_message':
        _need(inp, 'to', 'channel', 'text')
        summary = f'{inp["channel"]}给{inp["to"]}：{inp["text"]}'
        pid = store.add_pending(uid, 'message', summary, inp)
        return f'已生成待确认（编号 {pid}），还没有发出。请向主人复述收件人和内容，主人说「确认」才发。'

    raise ToolError(f'不认识的工具 {name}')


# ---------- 确认与撤销（不经过模型，由设备或手机直接调用） ----------

# 付款只认生物识别；发消息口头「确认」也行（声纹已认出是主人）
CONFIRM_METHODS = {'payment': {'fingerprint', 'face_id'}, 'message': {'fingerprint', 'face_id', 'voice', 'wechat'}}   # 发消息可以在微信里回「确认」


def confirm(store, uid, pid, method, payer=None):
    p = store.get_pending(uid, pid)
    if not p or p['status'] != 'waiting':
        raise ToolError('没有这条待确认，或者已经处理过了')
    if method not in CONFIRM_METHODS[p['kind']]:
        raise ToolError('付款只能用指纹或面容确认' if p['kind'] == 'payment' else '确认方式不对')
    if p['kind'] == 'payment':
        # 真实接入时这里调用支付服务商；现在只记录
        result = (payer or (lambda payload: {'ok': True, 'ref': 'demo-' + new_id()}))(p['payload'])
        if not result.get('ok'):
            raise ToolError('付款没有成功：' + result.get('error', '未知原因'))
        store.log_action(uid, f'已付款：{p["summary"]}（{method}确认）')
    elif p['payload'].get('channel') in PHONE_CHANNELS:
        # 微信、短信：交给主人的手机，用系统和微信官方的语音发送通道发出去（iPhone 走 Siri / 快捷指令，安卓走手机自带的语音助手），
        # 主人不用动手；手机发完回报结果，没发出去时 IF 会告诉主人
        tid = store.add_phone_task(uid, 'send_message', p['payload'])
        store.log_action(uid, f'已交给手机发送：{p["summary"]}（{method}确认，任务 {tid}）')
    else:
        store.log_action(uid, f'已发出：{p["summary"]}（{method}确认）')
    store.decide_pending(uid, pid, 'done', method)
    return p


PHONE_CHANNELS = {'微信', '短信'}


def phone_result(store, uid, tid, ok, route=None, error=None):
    """手机报告一件事办得怎么样"""
    t = store.phone_task(uid, tid)
    if not t or t['status'] != 'sending':
        raise ToolError('没有这件正在办的事')
    store.finish_phone_task(uid, tid, ok, route, error)
    p = t['payload']
    if ok:
        store.log_action(uid, f'{p["channel"]}已发出：给{p["to"]}（经 {route or "手机"}）')
    else:
        store.log_action(uid, f'{p["channel"]}没发出去：给{p["to"]}，原因：{error or "未知"}。已在手机上准备好，点一下就能发')
    return t


def cancel(store, uid, pid):
    p = store.get_pending(uid, pid)
    if not p or p['status'] != 'waiting':
        raise ToolError('没有这条待确认，或者已经处理过了')
    store.decide_pending(uid, pid, 'cancelled')
    return p


def undo(store, uid, action):
    u = action.get('undo')
    if not u:
        raise ToolError('这件事不能撤销')
    if u['type'] == 'delete_event':
        store.delete_event(uid, u['id'])
    elif u['type'] == 'device_state':
        store.set_device_state(uid, u['id'], u['state'])
    store.log_action(uid, f'撤销了：{action["text"]}')
