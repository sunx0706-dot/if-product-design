"""伊芙能用的工具：定义（给模型看）+ 执行（真正去做）。

规则写在代码里，不靠模型自觉：
- 付款、发消息只会生成「待确认」，永远不会在这里直接执行；
- 家人只能用基础功能，访客只能聊天和点歌；
- 改了东西的操作都记进「她做过的事」，能撤销的附上撤销信息。
"""
import json

from . import calendar_sync, home, homeassistant, mail, music, outdoor, pixels, voiceprint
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
        'name': 'email_unread',
        'description': '看主人邮箱里没读的邮件（谁发的、标题）。主人问「有新邮件吗」时用。只看不动：不会标成已读。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'properties': {}},
    },
    {
        'name': 'email_read',
        'description': '读一封邮件的内容（email_unread 给的编号）。念的时候挑重点、说短一点；有让主人做的事，问要不要记下来。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['id'], 'properties': {'id': {'type': 'string'}}},
    },
    {
        'name': 'messages_unread',
        'description': '看主人新收到的微信、短信（手机和挂坠转过来的通知）。主人问「有什么新消息」「谁找我」时用；看完的会标成已读。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'properties': {}},
    },
    {
        'name': 'messages_read_aloud',
        'description': '主人在外面没戴耳机时，messages_unread 只给了谁发来的；主人说「念吧」后用这个拿到内容念出来。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'properties': {}},
    },
    {
        'name': 'notify_owner',
        'description': '在微信里（主人自己和伊芙的对话）告诉主人一件事，比如主人出门了、挂坠忘带了。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['text'], 'properties': {'text': {'type': 'string'}}},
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
    {
        'name': 'music_play',
        'description': ('放歌。query 是歌名、歌手、专辑或风格（「周杰伦」「晴天」「轻松一点的」）；随便放就留空。'
                        '找到后球上会显示这首歌的专辑封面。调用后用一句很短的话告诉对方放的是什么。'),
        'input_schema': {'type': 'object', 'additionalProperties': False, 'properties': {
            'query': {'type': 'string'}}},
    },
    {
        'name': 'music_control',
        'description': '控制正在放的歌：pause 暂停、resume 继续、next 下一首、stop 不放了、now 现在放的是什么。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['action'], 'properties': {
            'action': {'type': 'string', 'enum': ['pause', 'resume', 'next', 'stop', 'now']}}},
    },
    {
        'name': 'voiceprint_enroll',
        'description': ('录声纹：主人说「记住我的声音」或「记住我妈妈的声音」时用。'
                        '调用前先用一句话说清楚用途（认出是谁在说话，付款发消息这些只听主人的）、声纹只存特征不存录音、随时能删，'
                        '对方同意了再调用。小孩不录（首版按不认识的人处理）。'
                        '调用后请要录的那个人跟着念三句话（第一句在返回结果里，念给对方听；后面每句我会自己提示）。家人录成 family，只能用基础功能。'),
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['name', 'role'], 'properties': {
            'name': {'type': 'string', 'description': '怎么称呼这个人，比如「我」就填主人的称呼，「妈妈」'},
            'role': {'type': 'string', 'enum': ['owner', 'family']}}},
    },
    {
        'name': 'voiceprint_forget',
        'description': '删掉一个人的声纹（「别记妈妈的声音了」）。删了以后这个人说话就当不认识的人。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['name'], 'properties': {
            'name': {'type': 'string'}}},
    },
    {
        'name': 'show_picture',
        'description': ('画给你看：在球的正面（32×32 颗灯）或挂坠的小点阵（17×17）上显示一个会动的小像素画面。'
                        '对方说「给我一个 3 分钟的沙漏」「画个下雨」「来点烟花」「陪我做个呼吸练习」「画只小鱼」时用。'
                        '常见的直接选 preset：' + '；'.join(f'{k} {v}' for k, v in pixels.PRESETS.items()) + '。'
                        '沙漏、倒计时按 seconds 真实走完（到点会叮一声），断网也照样走。'
                        '没有现成的就用 items 自己拼（最多 20 个）：坐标、大小都是 0–1 的比例，左上角是 (0,0)；格子很少，形状要大、简单，'
                        '颜色 2–4 种、写成 #RRGGBB，背景默认黑色（球壳是熏黑的，黑 = 不亮）。后面的元素盖在前面的上面。'
                        '调用后用一句很短的话说画了什么，不要描述细节。'),
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['what'], 'properties': {
            'what': {'type': 'string', 'description': '一句话说画的是什么（记进「她做过的事」）'},
            'preset': {'type': 'string', 'enum': list(pixels.PRESETS)},
            'seconds': {'type': 'integer', 'description': '显示多久（秒，5–3600）；沙漏、倒计时就是计时长度。默认：计时 180、其他 30'},
            'color': {'type': 'string', 'description': '主色 #RRGGBB（可选，换掉现成画面的主色）'},
            'background': {'type': 'string', 'description': '背景色 #RRGGBB（可选）'},
            'device': {'type': 'string', 'enum': ['auto', 'sphere', 'pendant'], 'description': 'auto = 正在跟你说话的那个'},
            'items': {'type': 'array', 'maxItems': 20, 'items': {'type': 'object', 'required': ['kind'], 'properties': {
                'kind': {'type': 'string', 'enum': list(pixels.KINDS),
                         'description': ('rect 方块(x,y,w,h)；circle 实心圆(x,y,r)；ring 圆圈(x,y,r)；line 线(x,y,x2,y2)；'
                                         'triangle 三角(points)；fill 随整段时间填满或漏空的方块(x,y,w,h,direction,from,to)；'
                                         'particles 粒子(particle,count,x,y,w,h 是范围)；countdown 剩余时间数字(x,y 左上角)；'
                                         'text 几个字(text：数字、英文大写、: - ! ? . +，最多 8 个，球上一个字 6×10 格、挂坠 3×5 格)')},
                'color': {'type': 'string'},
                'x': {'type': 'number'}, 'y': {'type': 'number'}, 'w': {'type': 'number'}, 'h': {'type': 'number'},
                'r': {'type': 'number'}, 'x2': {'type': 'number'}, 'y2': {'type': 'number'},
                'points': {'type': 'array', 'items': {'type': 'array', 'items': {'type': 'number'}}},
                'direction': {'type': 'string', 'enum': list(pixels.FILL_DIR)},
                'from': {'type': 'number'}, 'to': {'type': 'number'},
                'particle': {'type': 'string', 'enum': pixels.PARTICLES},
                'count': {'type': 'integer'},
                'text': {'type': 'string'},
                'anim': {'type': 'string', 'enum': pixels.ANIMS,
                         'description': 'blink 闪；pulse 呼吸；bounce 来回移动 dx,dy；slide 一直往 dx,dy 方向移；spin 转圈（线绕起点、三角绕中心）；fade_in 慢慢出现'},
                'period_s': {'type': 'number', 'description': '动画一圈多少秒'},
                'dx': {'type': 'number'}, 'dy': {'type': 'number'}}}},
        }},
    },
    {
        'name': 'pair_phone',
        'description': ('主人要在手机上装伊芙 App、或者换了新手机要登录时用（「绑定手机」「App 怎么登录」）。'
                        '拿到一个 6 位配对码，5 分钟内有效、只能用一次。把数字一个一个念给主人，请主人在 App 里输入。'),
        'input_schema': {'type': 'object', 'additionalProperties': False, 'properties': {}},
    },
]

TOOLS += home.TOOLS + outdoor.TOOLS

MUSIC_TOOLS = {'music_play', 'music_control'}
FUN_TOOLS = MUSIC_TOOLS | {'show_picture'}      # 谁都能用：点歌、画给你看

# 每种身份能用哪些工具
ALLOWED = {
    OWNER: {t['name'] for t in TOOLS},
    FAMILY: {'calendar_list', 'calendar_add', 'note_add', 'home_list', 'home_control'} | FUN_TOOLS | home.FAMILY_OK,   # 私人消息只有主人能听
    GUEST: set(FUN_TOOLS),                                                                               # 客人也能点歌、看画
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

    if name == 'voiceprint_enroll':
        _need(inp, 'name', 'role')
        if inp['role'] not in voiceprint.ROLE_SLOTS:
            raise ToolError('身份只能是 owner 或 family')
        lines = voiceprint.start_enroll(store, uid, inp['name'], inp['role'], role)
        return (f'开始录{inp["name"]}的声纹。请{inp["name"]}离伊芙近一点，跟着念三句，每句念完停一下。'
                f'先念第一句：{lines[0]}（把这句话原样念给对方听）')
    if name == 'voiceprint_forget':
        _need(inp, 'name')
        if not store.delete_voiceprint(uid, name=inp['name']):
            raise ToolError(f'没有{inp["name"]}的声纹')
        return f'已删掉{inp["name"]}的声纹'

    if name == 'pair_phone':
        code = store.new_pair_code(uid)
        return f'配对码 {" ".join(code)}，5 分钟内有效、只能用一次。念给主人，请主人在手机 App 里输入。'

    if name in ('calendar_list', 'calendar_add') and store.integration(uid, 'caldav'):
        if role != OWNER:            # 接的是主人自己的真日历：家人不能看、不能改（家人只管自己的日程）
            raise ToolError('这是主人自己的日历，只有主人能看和改。')
        return _caldav(store, uid, name, inp)
    if name in ('email_unread', 'email_read'):
        return _email(store, uid, name, inp)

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

    if name in ('home_list', 'home_control') and store.integration(uid, 'home_assistant'):
        return _ha(store, uid, name, inp)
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
        pend = store.kv(uid, 'pendant_state', {})
        if pend and not pend.get('docked') and not pend.get('earphone'):
            # 在外面、没戴耳机：内容会从挂坠的小喇叭念出来，旁边的人也听得见 → 只说谁发来的，不标已读
            who = {}
            for m in msgs:
                who[f'{m["app"]}·{m["sender"]}'] = who.get(f'{m["app"]}·{m["sender"]}', 0) + 1
            return ('主人在外面、没戴耳机，只告诉主人谁发来的、几条，问要不要念内容（戴上耳机再听，或者主人说「念吧」再念）：'
                    + json.dumps(who, ensure_ascii=False))
        store.mark_inbox_read(uid, [m['id'] for m in msgs])
        return json.dumps([{'来自': m['sender'], 'App': m['app'], '内容': m['text']} for m in msgs], ensure_ascii=False)
    if name == 'messages_read_aloud':
        msgs = store.inbox(uid)
        if not msgs:
            return '没有新消息'
        store.mark_inbox_read(uid, [m['id'] for m in msgs])
        return json.dumps([{'来自': m['sender'], 'App': m['app'], '内容': m['text']} for m in msgs], ensure_ascii=False)
    if name == 'notify_owner':
        _need(inp, 'text')
        if not store.wechat_link(uid):
            raise ToolError('主人还没绑定微信里的伊芙，发不了')
        store.add_device_cmd(uid, {'type': 'wechat', 'text': inp['text']}, 'wechat')
        return '已经在微信里告诉主人了'

    if name == 'send_message':
        _need(inp, 'to', 'channel', 'text')
        summary = f'{inp["channel"]}给{inp["to"]}：{inp["text"]}'
        pid = store.add_pending(uid, 'message', summary, inp)
        return f'已生成待确认（编号 {pid}），还没有发出。请向主人复述收件人和内容，主人说「确认」才发。'

    if name in MUSIC_TOOLS:
        return _music(store, uid, name, inp)
    if name == 'show_picture':
        _need(inp, 'what')
        try:
            data, seconds = pixels.build(inp)
        except pixels.PixelError as e:
            raise ToolError(str(e))
        dev = inp.get('device') or 'auto'
        store.add_device_cmd(uid, pixels.device_cmd(data, seconds, inp['what']), 'any' if dev == 'auto' else dev)
        store.log_action(uid, f'画给你看：{inp["what"]}')
        store.add_picture(uid, inp['what'], data.hex(), seconds)
        m, s_ = divmod(seconds, 60)
        return f'画好了，显示 {f"{m} 分 " if m else ""}{f"{s_} 秒" if s_ or not m else ""}' + ('，到点会叮一声' if data[2] & 1 else '')
    if name in home.NAMES:
        return home.execute(store, uid, name, inp, ToolError)
    if name in outdoor.NAMES:
        return outdoor.execute(store, uid, name, inp, ToolError,
                               lambda st, u, payload: st.add_phone_task(u, 'send_message', payload))

    raise ToolError(f'不认识的工具 {name}')


def _tz():
    from .config import Settings
    return Settings().timezone


def _caldav(store, uid, name, inp):
    """主人接了自己的日历（iCloud、QQ 邮箱…）：查、加都在那里，手机上马上能看到"""
    cfg = store.integration(uid, 'caldav')
    cal = calendar_sync.CalDAV(cfg['url'], cfg['username'], cfg['password'], cfg.get('calendar'))
    try:
        if name == 'calendar_list':
            _need(inp, 'date')
            evs = cal.events(inp['date'], _tz())
            return json.dumps([{k: e[k] for k in ('title', 'start', 'end')} for e in evs], ensure_ascii=False) if evs else '这天没有日程'
        _need(inp, 'title', 'start', 'end')
        href = cal.add(inp['title'], inp['start'], inp['end'], _tz())
    except calendar_sync.CalError as e:
        raise ToolError(str(e))
    store.log_action(uid, f'加了日程：{inp["start"]} {inp["title"]}', undo={'type': 'caldav_delete', 'id': href})
    return '已加到主人的日历里'


def _email(store, uid, name, inp):
    cfg = store.integration(uid, 'imap')
    if not cfg:
        raise ToolError('主人还没接邮箱：在手机 App「设置 → 邮箱」里填一下')
    try:
        box = mail.Mailbox(cfg['host'], cfg['username'], cfg['password'], cfg.get('port', 993))
        try:
            if name == 'email_unread':
                msgs = box.unread()
                return json.dumps(msgs, ensure_ascii=False) if msgs else '没有没读的邮件'
            _need(inp, 'id')
            return json.dumps(box.read(inp['id']), ensure_ascii=False)
        finally:
            box.close()
    except mail.MailError as e:
        raise ToolError(str(e))


def _ha_client(store, uid):
    cfg = store.integration(uid, 'home_assistant')
    return homeassistant.HomeAssistant(cfg['url'], cfg['token'])


def _ha(store, uid, name, inp):
    """主人接了自己的 Home Assistant：真的开灯、调空调"""
    ha = _ha_client(store, uid)
    try:
        devices = ha.devices()
        if name == 'home_list':
            return json.dumps(devices, ensure_ascii=False) if devices else 'Home Assistant 里没有伊芙能管的设备（灯、空调、窗帘、开关、风扇）'
        _need(inp, 'device_id', 'action')
        dev = next((d for d in devices if d['id'] == inp['device_id']), None)
        if not dev:
            raise ToolError('没有这个设备，先用 home_list 看看有哪些')
        if inp['action'] == 'set' and 'value' not in inp:
            raise ToolError('set 需要 value')
        ha.control(dev['id'], inp['action'], inp.get('value'))
    except homeassistant.HAError as e:
        raise ToolError(str(e))
    what = {'on': '打开', 'off': '关上'}.get(inp['action'], f'调到 {inp.get("value")}')
    store.log_action(uid, f'{dev["name"]}：{what}', undo={'type': 'ha_state', 'id': dev['id'], 'state': dev['state']})
    return f'{dev["name"]}已经{what}'


def _ha_restore(store, uid, entity_id, state):
    """撤销：把设备调回原来的样子"""
    ha = _ha_client(store, uid)
    try:
        if 'open' in state:
            ha.control(entity_id, 'set', state['open'])
        elif not state.get('on'):
            ha.control(entity_id, 'off')
        else:
            v = state.get('brightness', state.get('temp', state.get('speed')))
            ha.control(entity_id, 'set' if v is not None else 'on', v)
    except homeassistant.HAError as e:
        raise ToolError(str(e))


def _play(store, uid, track, queue):
    """开始放一首：记下来，给设备一条「放这首 + 这张封面」的命令"""
    t = music.Track(**track)
    src = music.source_of(t.id)
    store.set_music(uid, track, queue, 'playing')
    try:
        lyr = music.lyrics_cmd(src.lyrics(t))              # 戴着头盔时显示在脸的窗口下面（firmware/face/globe.c）
    except Exception:
        lyr = None
    store.add_device_cmd(uid, {'type': 'music', 'action': 'play', 'track': track, 'url': src.stream_url(t),
                               'cover': music.b64(music.texture_for(t)), **({'lyrics': lyr} if lyr else {})})
    return t


def _music(store, uid, name, inp):
    now = store.music(uid)
    if name == 'music_play':
        if not music.SOURCES:
            raise ToolError('还没接曲库（设置 EVE_MUSIC_DIR 或 EVE_SUBSONIC_URL）。告诉对方：要先在 App 里接一个曲库才能放歌。')
        found = music.search(inp.get('query', ''), 10)
        if not found:
            raise ToolError('曲库里没找到。问问对方换个歌名，或者说「随便放」。')
        t = _play(store, uid, found[0].to_dict(), [x.to_dict() for x in found[1:]])
        return f'开始放 {t.label()}' + (f'（专辑《{t.album}》）' if t.album else '') + f'，后面还排了 {len(found) - 1} 首'
    action = inp.get('action')
    if action == 'now':
        if not now['track'] or now['status'] == 'stopped':
            return '现在没在放歌'
        return ('暂停中：' if now['status'] == 'paused' else '正在放：') + music.Track(**now['track']).label()
    if not now['track'] or now['status'] == 'stopped':
        raise ToolError('现在没在放歌')
    if action == 'next':
        if not now['queue']:
            more = [x.to_dict() for x in music.search('', 10) if x.id != now['track']['id']]
            if not more:
                raise ToolError('没有下一首了')
            now['queue'] = more
        t = _play(store, uid, now['queue'][0], now['queue'][1:])
        return f'换成 {t.label()}'
    if action in ('pause', 'stop', 'resume'):
        status = {'pause': 'paused', 'stop': 'stopped', 'resume': 'playing'}[action]
        store.set_music(uid, now['track'], now['queue'], status)
        store.add_device_cmd(uid, {'type': 'music', 'action': action, 'track': now['track']})
        return {'pause': '暂停了', 'stop': '不放了', 'resume': '继续放'}[action]
    raise ToolError('不认识的操作')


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
        # 主人不用动手；手机发完回报结果，没发出去时伊芙会告诉主人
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
    elif u['type'] == 'caldav_delete':
        cfg = store.integration(uid, 'caldav')
        try:
            calendar_sync.CalDAV(cfg['url'], cfg['username'], cfg['password'], cfg.get('calendar')).delete(u['id'])
        except calendar_sync.CalError as e:
            raise ToolError(str(e))
    elif u['type'] == 'ha_state':
        _ha_restore(store, uid, u['id'], u['state'])
    elif u['type'] == 'alarm_delete':
        home.execute(store, uid, 'alarm_delete', {'id': u['id']}, ToolError)
    store.log_action(uid, f'撤销了：{action["text"]}')
