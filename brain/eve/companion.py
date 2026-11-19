"""伊芙像家里一员的几件事（2026-11，学 Alexa+、Gemini for Home 和 CES 上的陪伴机器人）：

  - 家务共享记录：谁说「狗喂过了」「我吃过药了」就记下，家里别人问「狗喂了吗」就知道谁、几点做的。
  - 越处越熟：记着认识多少天、说过多少话，按熟悉程度换说话的样子；第 7、30、100、365 天……提一句纪念日。
  - 看到人就开灯：球的摄像头在本地判断（画面不上传），房间空了一阵后来了人、天黑了 → 开主人选好的灯；没人 30 分钟 → 关掉。
  - 出门提醒：今天的日程写了地点的，按路况算好路上要多久，提前 10 分钟提醒该出发了（挂坠在身上就从挂坠说）。
"""
import datetime
import threading
import time
from zoneinfo import ZoneInfo

from . import homeassistant, outdoor, presence

TOOLS = [
    {
        'name': 'chore_log',
        'description': ('记下家里一件日常琐事做了：喂狗、喂猫、吃药、倒垃圾、拿快递、浇花、交电费……'
                        '有人说「狗喂过了」「我吃过药了」「快递我拿了」就记，不用问。who 不填 = 正在说话的人；item 用简短的说法（喂狗、吃药）。'),
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['item'], 'properties': {
            'item': {'type': 'string', 'description': '简短的事，比如「喂狗」「妈妈吃药」「倒垃圾」'},
            'who': {'type': 'string', 'description': '谁做的（不填就是正在说话的人）'},
            'note': {'type': 'string', 'description': '补充，比如「喂了半碗」'}}},
    },
    {
        'name': 'chore_check',
        'description': '问家里某件琐事做了没、谁做的、几点：「狗喂了吗」「妈妈今天吃药了吗」「垃圾倒了没」。item 用和记的时候差不多的说法。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['item'], 'properties': {'item': {'type': 'string'}}},
    },
    {
        'name': 'auto_lights',
        'description': ('「看到人就开灯」：伊芙的摄像头在球里自己判断有没有人（画面不上传）。开了以后，房间空了一阵又来人、天黑了，就开这些灯；'
                        '没人 30 分钟就关掉。action：on 打开（lights 填要管的灯，名字或编号都行）、off 关掉这个功能、status 看现在的设置。要先接 Home Assistant。'),
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['action'], 'properties': {
            'action': {'type': 'string', 'enum': ['on', 'off', 'status']},
            'lights': {'type': 'array', 'items': {'type': 'string'}}}},
    },
]
FAMILY_OK = {'chore_log', 'chore_check'}
OWNER_ONLY = {'auto_lights'}


def _tz():
    from .config import Settings
    return ZoneInfo(Settings().timezone)


def _ago(ts, now=None):
    now = now or time.time()
    d = datetime.datetime.fromtimestamp(ts, _tz())
    today = datetime.datetime.fromtimestamp(now, _tz()).date()
    day = '今天' if d.date() == today else '昨天' if (today - d.date()).days == 1 else f'{d.month}月{d.day}日'
    mins = int((now - ts) // 60)
    rel = f'（{mins} 分钟前）' if mins < 60 else f'（{mins // 60} 小时前）' if mins < 24 * 60 else ''
    return f'{day} {d:%H:%M}{rel}'


# ---------- 家务共享记录 ----------

def _match(keys, item):
    if item in keys:
        return item
    for k in keys:                                     # 「喂狗」和「狗喂了」「给狗喂饭」都算一件
        if item in k or k in item:
            return k
    best, score = None, 0
    for k in keys:
        s = len(set(k) & set(item))
        if s > score:
            best, score = k, s
    return best if score >= 2 else None


def chore_log(store, uid, item, who, note=None, now=None):
    chores = store.kv(uid, 'chores', {}) or {}
    key = _match(list(chores), item) or item
    rec = {'who': who or '家里人', 'at': now or time.time(), 'note': note or ''}
    chores[key] = ([rec] + chores.get(key, []))[:10]
    store.set_kv(uid, 'chores', chores)
    return key


def chore_check(store, uid, item, now=None):
    chores = store.kv(uid, 'chores', {}) or {}
    key = _match(list(chores), item)
    if not key:
        return f'没人记过「{item}」。可以跟对方说：做完了告诉伊芙一声，我就记下来。'
    recs = chores[key]
    head = recs[0]
    out = f'「{key}」最近一次：{head["who"]} {_ago(head["at"], now)}' + (f'，{head["note"]}' if head['note'] else '')
    if len(recs) > 1:
        out += '；再往前：' + '、'.join(f'{r["who"]} {_ago(r["at"], now)}' for r in recs[1:3])
    return out


# ---------- 越处越熟 ----------

MILESTONES = (7, 30, 100, 200, 365)


def bump_turns(store, uid):
    store.set_kv(uid, 'turns', (store.kv(uid, 'turns', 0) or 0) + 1)


def closeness(store, uid, now=None):
    """(认识第几天, 阶段名, 给模型的说明)"""
    u = store.user(uid) or {}
    now = now or time.time()
    tz = _tz()
    start = datetime.datetime.fromtimestamp(u.get('created') or now, tz).date()
    days = (datetime.datetime.fromtimestamp(now, tz).date() - start).days + 1
    turns = store.kv(uid, 'turns', 0) or 0
    if days < 7 or turns < 30:
        stage, how = '刚认识', '还在互相了解：礼貌、带点好奇，少开玩笑；不确定主人的习惯时多问一句。'
    elif days < 60 or turns < 300:
        stage, how = '熟悉了', '已经熟了：说话放松自然，偶尔开个小玩笑；记得的事自然地提起来，不用每次都确认。'
    else:
        stage, how = '老朋友', ('是老朋友了：说话亲近，表情可以更丰富（多用 happy、shy、wink 这些）；会主动关心（看到很晚还没睡、'
                              '好几天没出门这类），偶尔提一句以前一起经历的事。但别油腻、别每句都撒娇。')
    text = f'你和这家人认识第 {days} 天（说过 {turns} 句话），{stage}。{how}'
    if days in MILESTONES or (days > 365 and days % 365 == 0):
        text += f'今天是你们认识第 {days} 天的纪念日：合适的时候（比如早上叫醒、第一次说话时）轻轻提一句，只提一次。'
        if store.kv(uid, 'milestone_said') == days:      # 今天第一次说话后就记上（agent.py），别天天念叨
            text = text.replace('合适的时候（比如早上叫醒、第一次说话时）轻轻提一句，只提一次。', '今天已经提过了，别再提。')
    return days, stage, text


# ---------- 看到人就开灯 ----------

def _ha(store, uid):
    cfg = store.integration(uid, 'home_assistant')
    return homeassistant.HomeAssistant(cfg['url'], cfg['token']) if cfg else None


def auto_lights_tool(store, uid, inp, ToolError):
    cfg = store.kv(uid, 'auto_lights', {}) or {}
    act = inp['action']
    if act == 'status':
        if not cfg.get('on'):
            return '「看到人就开灯」没开'
        return f'开着：管 {"、".join(cfg.get("names") or cfg.get("entities") or [])}，天黑后房间来人就开、没人 30 分钟关'
    if act == 'off':
        store.set_kv(uid, 'auto_lights', {**cfg, 'on': False})
        return '已关掉「看到人就开灯」'
    ha = _ha(store, uid)
    if not ha:
        raise ToolError('还没接 Home Assistant：在手机 App「设置 → 智能家居」里接一下')
    want = inp.get('lights') or cfg.get('entities') or []
    try:
        devs = [d for d in ha.devices() if d['id'].startswith('light.')]
    except homeassistant.HAError as e:
        raise ToolError(str(e))
    if not want:
        raise ToolError('要管哪几盏灯？可选：' + '、'.join(d['name'] for d in devs[:20]))
    picked = []
    for w in want:
        d = next((d for d in devs if w in (d['id'], d['name']) or w in d['name']), None)
        if not d:
            raise ToolError(f'没找到灯「{w}」。可选：' + '、'.join(d['name'] for d in devs[:20]))
        picked.append(d)
    store.set_kv(uid, 'auto_lights', {'on': True, 'entities': [d['id'] for d in picked], 'names': [d['name'] for d in picked]})
    return f'好了：天黑后房间空了一阵又来人，就开 {"、".join(d["name"] for d in picked)}；没人 30 分钟自动关。画面不出球。'


def is_dark(store, uid, ha=None, now=None):
    try:
        if ha:
            s = ha._req('GET', '/api/states/sun.sun')
            if s and s.get('state') in ('below_horizon', 'above_horizon'):
                return s['state'] == 'below_horizon'
    except Exception:
        pass
    t = datetime.datetime.fromtimestamp(now or time.time(), _tz())
    return t.hour >= 18 or t.hour < 6 or (t.hour == 17 and t.minute >= 30)


def on_presence(store, uid, state, now=None):
    """球说房间里来人了（arrived）/ 没人好一阵了（empty）。返回做了什么（给日志和测试看）"""
    store.set_kv(uid, 'room', {'state': state, 'at': now or time.time()})
    cfg = store.kv(uid, 'auto_lights', {}) or {}
    if not cfg.get('on') or not cfg.get('entities'):
        return 'off'
    ha = _ha(store, uid)
    if not ha:
        return 'no-ha'
    try:
        if state == 'arrived':
            if not is_dark(store, uid, ha, now):
                return 'bright'
            for e in cfg['entities']:
                ha.control(e, 'on')
            store.set_kv(uid, 'auto_lights', {**cfg, 'lit_by_eve': True})
            return 'on'
        if state == 'empty' and cfg.get('lit_by_eve'):
            for e in cfg['entities']:
                ha.control(e, 'off')
            store.set_kv(uid, 'auto_lights', {**cfg, 'lit_by_eve': False})
            return 'off-lights'
    except homeassistant.HAError as e:
        store.log_error('auto_lights', e)
        return 'error'
    return 'nothing'


# ---------- 出门提醒 ----------

LEAVE_PREP_MIN = 10              # 提前这么多分钟提醒（收拾、换鞋）
DEFAULT_TRAVEL_MIN = 30          # 没接地图时，按路上半小时算


def _origin(store, uid):
    here = store.kv(uid, 'location')
    if here and time.time() - here.get('at', 0) < presence.PHONE_FRESH:
        return here['lat'], here['lon']
    places = store.kv(uid, 'places', {}) or {}
    home = next((places[n] for n in presence.HOME_NAMES if n in places), None)
    return (home['lat'], home['lon']) if home else None


def travel_minutes(store, uid, place):
    """到 place（文字地址）要几分钟（开车、按现在的路况）；没地图或查不到 → (None, None)"""
    prov = outdoor.MAP['provider']
    org = _origin(store, uid)
    if not prov or not org or not hasattr(prov, 'driving_minutes'):
        return None, org
    try:
        _, lat, lon = prov.find(place, near=org)
        return prov.driving_minutes(org, (lat, lon)), org
    except Exception:
        return None, org


def due_reminders(store, uid, now=None, weather_fn=None):
    """该提醒出门的日程 → [(event_id, 要说的话)]；同一个日程只提醒一次"""
    tz = _tz()
    now_dt = datetime.datetime.fromtimestamp(now or time.time(), tz)
    done = set(store.kv(uid, 'leave_done', []) or [])
    out = []
    for e in store.events(uid, now_dt.strftime('%Y-%m-%d')):
        loc = (e.get('location') or '').strip()
        if not loc or e['id'] in done:
            continue
        try:
            start = datetime.datetime.fromisoformat(e['start'][:16]).replace(tzinfo=tz)
        except ValueError:
            continue
        if start <= now_dt or start - now_dt > datetime.timedelta(hours=4):
            continue
        mins, org = travel_minutes(store, uid, loc)
        est = mins if mins is not None else DEFAULT_TRAVEL_MIN
        leave_at = start - datetime.timedelta(minutes=est + LEAVE_PREP_MIN)
        if now_dt < leave_at:
            continue
        road = f'按现在的路况路上大概 {est} 分钟' if mins is not None else f'路上按 {est} 分钟算'
        left = int((start - datetime.timedelta(minutes=est) - now_dt).total_seconds() // 60)
        go = f'再过 {left} 分钟该出发了' if left > 1 else '该出发了'
        say = f'{start:%H:%M} 要去{loc}（{e["title"]}），{road}，{go}。'
        wx = weather_fn() if weather_fn else None
        if wx and (wx.get('rain_pct') or 0) >= 50:
            say += '今天可能下雨，记得带伞。'
        out.append((e['id'], say))
        done.add(e['id'])
    if out:
        store.set_kv(uid, 'leave_done', sorted(done)[-200:])
    return out


def send_reminder(store, uid, text):
    """挂坠戴在身上（不在底座、最近在线）就从挂坠说，不然从球说"""
    pend = store.kv(uid, 'pendant_state') or {}
    out = pend and not pend.get('docked') and time.time() - pend.get('at', 0) < 600
    store.add_device_cmd(uid, {'type': 'remind', 'text': text}, 'pendant' if out else 'sphere')
    return 'pendant' if out else 'sphere'


def start_reminders(store, every_s=300):
    def loop():
        time.sleep(60)
        while True:
            for uid in store.user_ids():
                try:
                    cache = {}

                    def weather():                            # 有要提醒的才查天气，一个人一轮只查一次
                        if 'wx' not in cache:
                            try:
                                from . import home
                                c = store.kv(uid, 'city') or {}
                                cache['wx'] = home.forecast(c['lat'], c['lon']) if c.get('lat') else {}
                            except Exception:
                                cache['wx'] = {}
                        return cache['wx']
                    for _eid, say in due_reminders(store, uid, weather_fn=weather):
                        send_reminder(store, uid, say)
                except Exception as e:
                    store.log_error('leave_reminder', e)
            time.sleep(every_s)
    threading.Thread(target=loop, daemon=True, name='eve-reminders').start()


def execute(store, uid, name, inp, speaker, ToolError):
    if name == 'chore_log':
        if not inp.get('item'):
            raise ToolError('缺少参数 item')
        key = chore_log(store, uid, inp['item'], inp.get('who') or speaker or '主人', inp.get('note'))
        return f'记下了：「{key}」{inp.get("who") or speaker or "主人"} 刚做的'
    if name == 'chore_check':
        if not inp.get('item'):
            raise ToolError('缺少参数 item')
        return chore_check(store, uid, inp['item'])
    if name == 'auto_lights':
        return auto_lights_tool(store, uid, inp, ToolError)
    raise ToolError(f'不认识 {name}')

