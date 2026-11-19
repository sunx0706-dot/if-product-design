"""家里的场景：闹钟、计时器、专注、做饭、睡前、待机样式、天气、回家回顾、早上叫醒。

分工：
  - 闹钟、计时器、专注、睡前渐暗**在球里自己跑**（firmware/sphere/home_clock.c），断网照常响；
    这里只是帮主人设好：整理成一条命令放进设备命令队列，小智服务端的 eve_device 插件交给球（MCP 工具 self.eve.cmd）。
    大脑这边记一份闹钟（主人问「我设了哪些闹钟」时不用问球）。
  - 做饭：步骤由模型自己写（不依赖菜谱网站），这里记住做到第几步，球顶一圈小点显示进度；用量换算是固定的表，不靠模型算。
  - 天气：open-meteo（免费、不用密钥，国内能访问）。早上叫醒、回家回顾时模型会用到；球的待机画面自己去拿天气。
  - 球那边发生的事（闹钟停了、挂坠放回来了、计时器到了、专注换段）会以「【事件：…】」开头的一句话进来，
    人设里写了怎么接（agent.py）。
"""
import json
import time
import urllib.parse
import urllib.request

WEEK = '一二三四五六日'

TOOLS = [
    {
        'name': 'alarm_set',
        'description': ('设闹钟（球里自己响，断网也响）。time 是 24 小时制「07:30」；days 是周几响（1 = 周一 … 7 = 周日），不填 = 只响一次；'
                        'sunrise_min：提前几分钟让球像日出一样慢慢亮起来，默认 15，不要就填 0。改已有的闹钟带上 id。'),
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['time'], 'properties': {
            'time': {'type': 'string'}, 'days': {'type': 'array', 'items': {'type': 'integer'}},
            'label': {'type': 'string'}, 'sunrise_min': {'type': 'integer'}, 'id': {'type': 'integer'}}},
    },
    {
        'name': 'alarm_list',
        'description': '看设了哪些闹钟（有编号）。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'properties': {}},
    },
    {
        'name': 'alarm_delete',
        'description': '删一个闹钟（先用 alarm_list 找编号）。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['id'], 'properties': {'id': {'type': 'integer'}}},
    },
    {
        'name': 'alarm_control',
        'description': '闹钟正在响时：stop 停（主人说「停」「起来了」）、snooze 再睡一会（9 分钟后再响）。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['action'], 'properties': {
            'action': {'type': 'string', 'enum': ['stop', 'snooze']}}},
    },
    {
        'name': 'timer_start',
        'description': '倒计时（做饭、泡茶……），球里自己计时，到了叮三声。seconds 是总秒数；label 写这是什么（「焯水」）。可以同时开好几个。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['seconds'], 'properties': {
            'seconds': {'type': 'integer'}, 'label': {'type': 'string'}}},
    },
    {
        'name': 'timer_cancel',
        'description': '取消计时器：label 填要取消的那个，不填就全部取消。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'properties': {'label': {'type': 'string'}}},
    },
    {
        'name': 'focus',
        'description': ('专注陪伴（番茄钟）：start 开始，默认专注 25 分钟、休息 5 分钟、4 轮；stop 结束。'
                        '专注时伊芙露出认真的样子、碗沿上方一圈光带显示还剩多少；人走开一阵子会疑问地看着；休息时会提醒起来活动。'),
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['action'], 'properties': {
            'action': {'type': 'string', 'enum': ['start', 'stop']}, 'work_min': {'type': 'integer'},
            'break_min': {'type': 'integer'}, 'rounds': {'type': 'integer'}}},
    },
    {
        'name': 'cooking',
        'description': ('做饭助手。start：开始做一道菜，steps 是你自己写好的步骤（每步一句话，要计时的步骤写上 timer_s 秒数），'
                        '然后念第一步；next / prev / repeat：下一步、上一步、再说一遍；stop：做完了。'
                        '返回这一步的内容，照着念；这一步有 timer_s 时问主人要不要开计时器（timer_start）。'),
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['action'], 'properties': {
            'action': {'type': 'string', 'enum': ['start', 'next', 'prev', 'repeat', 'stop']},
            'dish': {'type': 'string'},
            'steps': {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False, 'required': ['text'], 'properties': {
                'text': {'type': 'string'}, 'timer_s': {'type': 'integer'}}}}}},
    },
    {
        'name': 'convert_units',
        'description': '做饭用量换算（克、千克、斤、两、毫升、升、杯、大勺、小勺、盎司、磅）。按体积和重量互换时要写食材（面粉、糖、盐、油、水、牛奶、米、黄油、蜂蜜）。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['amount', 'from_unit', 'to_unit'], 'properties': {
            'amount': {'type': 'number'}, 'from_unit': {'type': 'string'}, 'to_unit': {'type': 'string'}, 'ingredient': {'type': 'string'}}},
    },
    {
        'name': 'bedtime',
        'description': ('睡前模式：球的暖光在 dim_min 分钟里慢慢暗下去（默认 15），可以放白噪音（white 白噪音 / rain 雨声 / waves 海浪 / none），'
                        '暗完就睡着（待机只显示闭着的眼睛，到早上闹钟或有人叫它）。主人要听故事就在回答里讲一个很短、很安静的故事。'
                        '调用前可以顺便问问明早要不要闹钟。'),
        'input_schema': {'type': 'object', 'additionalProperties': False, 'properties': {
            'dim_min': {'type': 'integer'}, 'noise': {'type': 'string', 'enum': ['none', 'white', 'rain', 'waves']}}},
    },
    {
        'name': 'standby_style',
        'description': '待机（没人时）的画面，像换表盘：clock 时钟和天气（默认）、minimal 极简（只有时钟，不画天气）、sky 窗（只有天空和天气，不显示字）、eyes 闭着眼睛暗暗呼吸。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['style'], 'properties': {
            'style': {'type': 'string', 'enum': ['clock', 'minimal', 'sky', 'eyes']}}},
    },
    {
        'name': 'set_city',
        'description': '记住主人住在哪个城市（天气用；球的待机天气也会改成这个城市）。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['city'], 'properties': {'city': {'type': 'string'}}},
    },
    {
        'name': 'weather',
        'description': '查天气：现在的气温和天气，今天最高最低、会不会下雨。city 不填就用主人的城市。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'properties': {'city': {'type': 'string'}}},
    },
    {
        'name': 'home_recap',
        'description': '回家回顾：主人出门这段时间办完了哪些事、还有哪些等主人确认。挂坠放回底座（【事件：回家】）时用。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'properties': {}},
    },
]

NAMES = {t['name'] for t in TOOLS}
FAMILY_OK = {'alarm_set', 'alarm_list', 'alarm_delete', 'alarm_control', 'timer_start', 'timer_cancel', 'focus', 'cooking',
             'convert_units', 'bedtime', 'weather'}

# ---------- 用量换算（固定的表，不靠模型算） ----------
MASS_G = {'克': 1, 'g': 1, '千克': 1000, '公斤': 1000, 'kg': 1000, '斤': 500, '两': 50, '盎司': 28.35, 'oz': 28.35, '磅': 453.6, 'lb': 453.6}
VOL_ML = {'毫升': 1, 'ml': 1, '升': 1000, 'l': 1000, '杯': 240, 'cup': 240, '大勺': 15, '汤匙': 15, 'tbsp': 15,
          '小勺': 5, '茶匙': 5, 'tsp': 5}
DENSITY = {'面粉': 0.53, '糖': 0.85, '白糖': 0.85, '盐': 1.2, '油': 0.92, '食用油': 0.92, '水': 1.0, '牛奶': 1.03, '米': 0.85,
           '大米': 0.85, '黄油': 0.96, '蜂蜜': 1.42}


def convert(amount, frm, to, ingredient=None):
    f, t = frm.strip().lower(), to.strip().lower()
    if f in MASS_G and t in MASS_G:
        return amount * MASS_G[f] / MASS_G[t]
    if f in VOL_ML and t in VOL_ML:
        return amount * VOL_ML[f] / VOL_ML[t]
    d = DENSITY.get((ingredient or '').strip())
    if d is None:
        raise ValueError('重量和体积互换要知道是什么食材（面粉、糖、盐、油、水、牛奶、米、黄油、蜂蜜）')
    if f in VOL_ML and t in MASS_G:
        return amount * VOL_ML[f] * d / MASS_G[t]
    if f in MASS_G and t in VOL_ML:
        return amount * MASS_G[f] / d / VOL_ML[t]
    raise ValueError(f'不认识的单位：{frm} 或 {to}')


def _fmt(x):
    return f'{x:.0f}' if abs(x) >= 10 else f'{x:.1f}'.rstrip('0').rstrip('.')


# ---------- 天气（open-meteo） ----------
WMO = {0: '晴', 1: '基本晴', 2: '多云', 3: '阴', 45: '雾', 48: '雾', 51: '毛毛雨', 53: '毛毛雨', 55: '毛毛雨', 61: '小雨', 63: '中雨',
       65: '大雨', 66: '冻雨', 67: '冻雨', 71: '小雪', 73: '中雪', 75: '大雪', 77: '雪', 80: '阵雨', 81: '阵雨', 82: '大阵雨',
       85: '阵雪', 86: '阵雪', 95: '雷雨', 96: '雷雨伴冰雹', 99: '雷雨伴冰雹'}


def _http_json(url):
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.loads(r.read().decode())


HTTP = {'get': _http_json}               # 测试时换成假的


def geocode(city):
    q = urllib.parse.urlencode({'name': city, 'count': 1, 'language': 'zh'})
    r = HTTP['get'](f'https://geocoding-api.open-meteo.com/v1/search?{q}')
    hit = (r.get('results') or [None])[0]
    if not hit:
        raise ValueError(f'没找到「{city}」这个地方')
    return {'city': hit.get('name', city), 'lat': hit['latitude'], 'lon': hit['longitude'], 'tz': hit.get('timezone', 'Asia/Shanghai')}


def forecast(lat, lon):
    q = urllib.parse.urlencode({'latitude': lat, 'longitude': lon, 'timezone': 'auto', 'forecast_days': 1,
                                'current': 'temperature_2m,weather_code',
                                'daily': 'temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code'})
    r = HTTP['get'](f'https://api.open-meteo.com/v1/forecast?{q}')
    cur, day = r['current'], r['daily']
    return {'now': WMO.get(cur['weather_code'], '多云'), 'temp': round(cur['temperature_2m']),
            'max': round(day['temperature_2m_max'][0]), 'min': round(day['temperature_2m_min'][0]),
            'rain_pct': day.get('precipitation_probability_max', [None])[0], 'day': WMO.get(day['weather_code'][0], '多云')}


# 时区名 → 球上用的 POSIX 写法（只列常见的；其他按北京时间）
POSIX_TZ = {'Asia/Shanghai': 'CST-8', 'Asia/Hong_Kong': 'HKT-8', 'Asia/Taipei': 'CST-8', 'Asia/Tokyo': 'JST-9',
            'Asia/Seoul': 'KST-9', 'Asia/Singapore': 'SGT-8', 'Europe/London': 'GMT0BST,M3.5.0/1,M10.5.0',
            'America/New_York': 'EST5EDT,M3.2.0,M11.1.0', 'America/Los_Angeles': 'PST8PDT,M3.2.0,M11.1.0'}


# ---------- 执行 ----------

def execute(store, uid, name, inp, ToolError):
    dev = lambda cmd: store.add_device_cmd(uid, cmd, 'sphere')     # 这些都在球里跑
    if name == 'alarm_set':
        try:
            hh, mm = (int(x) for x in inp['time'].split(':'))
            assert 0 <= hh < 24 and 0 <= mm < 60
        except Exception:
            raise ToolError('time 要写成 24 小时制的「07:30」')
        days = sorted({d for d in inp.get('days') or [] if 1 <= d <= 7})
        alarms = store.kv(uid, 'alarms', [])
        aid = inp.get('id') or max([a['id'] for a in alarms] + [0]) + 1
        a = {'id': aid, 'time': f'{hh:02d}:{mm:02d}', 'days': days, 'label': inp.get('label', ''),
             'sunrise_min': inp.get('sunrise_min', 15), 'enabled': True}
        store.set_kv(uid, 'alarms', [x for x in alarms if x['id'] != aid] + [a])
        dev({'type': 'alarm_set', **{k: a[k] for k in ('id', 'time', 'days', 'label', 'sunrise_min')}})
        when = '只响一次' if not days else '每天' if len(days) == 7 else '工作日' if days == [1, 2, 3, 4, 5] else '每周' + '、'.join(WEEK[d - 1] for d in days)
        store.log_action(uid, f'闹钟 {a["time"]}（{when}）{a["label"]}', undo={'type': 'alarm_delete', 'id': aid})
        return f'闹钟设好了（编号 {aid}）：{a["time"]}，{when}' + (f'，提前 {a["sunrise_min"]} 分钟日出' if a['sunrise_min'] else '')
    if name == 'alarm_list':
        alarms = store.kv(uid, 'alarms', [])
        return json.dumps(alarms, ensure_ascii=False) if alarms else '没有闹钟'
    if name == 'alarm_delete':
        alarms = store.kv(uid, 'alarms', [])
        if not any(a['id'] == inp['id'] for a in alarms):
            raise ToolError('没有这个闹钟，先用 alarm_list 看看')
        store.set_kv(uid, 'alarms', [a for a in alarms if a['id'] != inp['id']])
        dev({'type': 'alarm_delete', 'id': inp['id']})
        return '删掉了'
    if name == 'alarm_control':
        dev({'type': 'alarm_' + inp['action']})
        return '停了' if inp['action'] == 'stop' else '好，9 分钟后再叫'
    if name == 'timer_start':
        s = int(inp['seconds'])
        if not 1 <= s <= 24 * 3600:
            raise ToolError('计时要在 1 秒到 24 小时之间')
        dev({'type': 'timer_start', 'seconds': s, 'label': inp.get('label', '')})
        now = time.time()                                          # 记一份给手机（灵动岛、锁屏倒计时）
        store.set_kv(uid, 'timers', [t for t in store.kv(uid, 'timers', []) if t['ends_at'] > now] +
                     [{'label': inp.get('label', '') or '计时', 'ends_at': now + s}])
        m, sec = divmod(s, 60)
        return f'开始计时 {m} 分 {sec} 秒' if m and sec else f'开始计时 {m} 分钟' if m else f'开始计时 {sec} 秒'
    if name == 'timer_cancel':
        dev({'type': 'timer_cancel', 'label': inp.get('label', '')})
        lab = inp.get('label', '')
        store.set_kv(uid, 'timers', [t for t in store.kv(uid, 'timers', []) if lab and t['label'] != lab])
        return '取消了'
    if name == 'focus':
        if inp['action'] == 'stop':
            dev({'type': 'focus_stop'})
            return '专注结束'
        w, b, r = inp.get('work_min', 25), inp.get('break_min', 5), inp.get('rounds', 4)
        dev({'type': 'focus_start', 'work_min': w, 'break_min': b, 'rounds': r})
        return f'开始专注：{w} 分钟专注、{b} 分钟休息，{r} 轮'
    if name == 'cooking':
        return _cooking(store, uid, inp, dev, ToolError)
    if name == 'convert_units':
        try:
            v = convert(float(inp['amount']), inp['from_unit'], inp['to_unit'], inp.get('ingredient'))
        except ValueError as e:
            raise ToolError(str(e))
        return f'{_fmt(float(inp["amount"]))} {inp["from_unit"]}{inp.get("ingredient", "")} ≈ {_fmt(v)} {inp["to_unit"]}'
    if name == 'bedtime':
        dim, noise = inp.get('dim_min', 15), inp.get('noise', 'none')
        dev({'type': 'bedtime', 'dim_min': dim, 'noise': noise})
        return f'灯会在 {dim} 分钟里慢慢暗下去' + ({'white': '，放白噪音', 'rain': '，放雨声', 'waves': '，放海浪声'}.get(noise, ''))
    if name == 'standby_style':
        dev({'type': 'standby', 'style': inp['style']})
        return '待机显示时钟和天气' if inp['style'] == 'clock' else '待机显示闭着的眼睛'
    if name == 'set_city':
        try:
            g = geocode(inp['city'])
        except ValueError as e:
            raise ToolError(str(e))
        except Exception:
            raise ToolError('现在查不到这个城市（网络不通）')
        store.set_kv(uid, 'city', g)
        dev({'type': 'location', 'lat': g['lat'], 'lon': g['lon'], 'tz': POSIX_TZ.get(g['tz'], 'CST-8')})
        return f'记住了，你在{g["city"]}'
    if name == 'weather':
        try:
            g = geocode(inp['city']) if inp.get('city') else store.kv(uid, 'city', None)
            if not g:
                raise ToolError('还不知道主人在哪个城市，问一下（用 set_city 记住）')
            w = forecast(g['lat'], g['lon'])
        except ToolError:
            raise
        except ValueError as e:
            raise ToolError(str(e))
        except Exception:
            raise ToolError('现在查不到天气（网络不通）')
        rain = f'，降雨概率 {w["rain_pct"]}%' if w['rain_pct'] is not None else ''
        return f'{g["city"]}：现在{w["now"]} {w["temp"]}°，今天{w["day"]}，{w["min"]}–{w["max"]}°{rain}'
    if name == 'home_recap':
        since = store.kv(uid, 'last_recap', time.time() - 12 * 3600)
        done = [a['text'] for a in store.actions(uid) if a['created'] >= since]
        waiting = [p['summary'] for p in store.pending(uid)]
        store.set_kv(uid, 'last_recap', time.time())
        return json.dumps({'办完的': done or '没有', '等你确认的': waiting or '没有'}, ensure_ascii=False)
    raise ToolError(f'不认识的工具 {name}')


def _cooking(store, uid, inp, dev, ToolError):
    st = store.kv(uid, 'cooking', None)
    act = inp['action']
    if act == 'start':
        steps = inp.get('steps') or []
        if not steps:
            raise ToolError('start 要带上 steps（你自己写好的步骤）')
        st = {'dish': inp.get('dish', ''), 'steps': steps, 'i': 0}
    elif not st:
        raise ToolError('现在没在做菜，先 start')
    elif act == 'stop':
        store.set_kv(uid, 'cooking', None)
        dev({'type': 'steps', 'step': 0, 'total': 0})
        return '做完了'
    elif act == 'next':
        if st['i'] + 1 >= len(st['steps']):
            raise ToolError('已经是最后一步了')
        st['i'] += 1
    elif act == 'prev':
        st['i'] = max(0, st['i'] - 1)
    store.set_kv(uid, 'cooking', st)
    step = st['steps'][st['i']]
    dev({'type': 'steps', 'step': st['i'] + 1, 'total': len(st['steps'])})
    out = f'第 {st["i"] + 1} 步（共 {len(st["steps"])} 步）：{step["text"]}'
    if step.get('timer_s'):
        out += f'（这一步要 {step["timer_s"]} 秒，问主人要不要计时）'
    return out
