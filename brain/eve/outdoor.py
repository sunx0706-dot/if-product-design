"""在外面（挂坠）：步行导航、到了 / 离开某个地方提醒、紧急求助。

位置从哪来：手机 App 每隔一会儿把定位发过来（POST /v1/users/{id}/location），这里看要不要提醒：
  - 导航：走到下一个路口附近，就给挂坠一条提示（挂坠念出来、灯圈亮那一边；不震，震动导航首版不做）；
  - 地点提醒：「到公司提醒我交报销单」「离开家提醒我带钥匙」；
  - 紧急求助（2026-11，替换原来的夜归陪伴）：主人在挂坠上按住圆顶 10 秒（firmware/pendant 的 pd_press），挂坠告诉大脑
    【事件：紧急求助】，大脑马上把主人最后的位置发给事先设好的紧急联系人（设联系人时主人已经同意，这时不用再确认）；
    报警后 30 秒里按两下 = 误报，大脑告诉联系人没事了。紧急联系人平时就设好（说「紧急联系人设成妈妈」，或在手机 App 里设）。
给挂坠的命令放进设备命令队列（target = pendant），挂坠导航时每几秒来取一次。

地图：高德 Web 服务（EVE_AMAP_KEY）。国内地图要用「火星坐标」（GCJ-02），手机给的是 GPS 坐标（WGS-84），这里先换算。
"""
import json
import math
import time
import urllib.parse
import urllib.request

from . import sms

TOOLS = [
    {
        'name': 'navigate',
        'description': ('步行导航：destination 是要去的地方（「最近的地铁站」「国金中心」）。用主人手机现在的位置算路线；'
                        '一路上到了路口，挂坠会把这一段念出来、灯圈亮那一边。action = stop 结束导航。'),
        'input_schema': {'type': 'object', 'additionalProperties': False, 'properties': {
            'destination': {'type': 'string'}, 'action': {'type': 'string', 'enum': ['start', 'stop']}}},
    },
    {
        'name': 'place_set',
        'description': '记住一个常去的地方（家、公司、学校……），地点提醒用。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['name', 'address'], 'properties': {
            'name': {'type': 'string'}, 'address': {'type': 'string'}}},
    },
    {
        'name': 'location_reminder',
        'description': '到了 / 离开某个地方时提醒（挂坠震一下、念出来）。place 用 place_set 记过的名字，或者一个地址；when = arrive / leave。',
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['place', 'text', 'when'], 'properties': {
            'place': {'type': 'string'}, 'text': {'type': 'string'}, 'when': {'type': 'string', 'enum': ['arrive', 'leave']}}},
    },
    {
        'name': 'emergency_contacts',
        'description': ('紧急联系人（挂坠长按 10 秒报警时，把位置发给这些人）。add：加一个（name 是微信 / 通讯录里的名字，'
                        'channel 微信或短信；加之前跟主人说清楚：报警时会直接把位置发给 ta，不再确认）；remove：去掉一个；list：看现在有谁。'),
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['action'], 'properties': {
            'action': {'type': 'string', 'enum': ['add', 'remove', 'list']}, 'name': {'type': 'string'},
            'channel': {'type': 'string', 'enum': ['微信', '短信']},
            'phone': {'type': 'string', 'description': 'ta 的手机号（有就填：报警时服务器直接发短信，主人的手机不在身边也发得出去）'}}},
    },
    {
        'name': 'sos',
        'description': ('紧急求助。alert：挂坠报「紧急求助」时马上调用，把主人最后的位置发给所有紧急联系人（不用再确认）；'
                        'cancel：主人按两下取消 / 说「误报、没事了」时调用，告诉联系人没事了。'),
        'input_schema': {'type': 'object', 'additionalProperties': False, 'required': ['action'], 'properties': {
            'action': {'type': 'string', 'enum': ['alert', 'cancel']}}},
    },
]
NAMES = {t['name'] for t in TOOLS}

STEP_NEAR_M = 25          # 离下一个路口这么近就提示
ARRIVE_M = 30
PLACE_R_M = 150           # 地点提醒的范围


# ---------- 坐标 ----------

def distance_m(a, b):
    (la1, lo1), (la2, lo2) = a, b
    p = math.pi / 180
    h = math.sin((la2 - la1) * p / 2) ** 2 + math.cos(la1 * p) * math.cos(la2 * p) * math.sin((lo2 - lo1) * p / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def wgs84_to_gcj02(lat, lon):
    """GPS 坐标 → 国内地图用的坐标（公开的换算公式；国外不换）"""
    if not (0.8293 <= lat <= 55.8271 and 72.004 <= lon <= 137.8347):
        return lat, lon
    a, ee = 6378245.0, 0.00669342162296594323
    x, y = lon - 105.0, lat - 35.0
    dlat = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * math.sqrt(abs(x))
    dlat += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
    dlat += (20.0 * math.sin(y * math.pi) + 40.0 * math.sin(y / 3.0 * math.pi)) * 2.0 / 3.0
    dlat += (160.0 * math.sin(y / 12.0 * math.pi) + 320 * math.sin(y * math.pi / 30.0)) * 2.0 / 3.0
    dlon = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * math.sqrt(abs(x))
    dlon += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
    dlon += (20.0 * math.sin(x * math.pi) + 40.0 * math.sin(x / 3.0 * math.pi)) * 2.0 / 3.0
    dlon += (150.0 * math.sin(x / 12.0 * math.pi) + 300.0 * math.sin(x / 30.0 * math.pi)) * 2.0 / 3.0
    rad = lat / 180.0 * math.pi
    magic = 1 - ee * math.sin(rad) ** 2
    sq = math.sqrt(magic)
    dlat = (dlat * 180.0) / ((a * (1 - ee)) / (magic * sq) * math.pi)
    dlon = (dlon * 180.0) / (a / sq * math.cos(rad) * math.pi)
    return lat + dlat, lon + dlon


# ---------- 高德 ----------

def _http_json(url):
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.loads(r.read().decode())


class AMap:
    def __init__(self, key, http=_http_json):
        self.key, self.http = key, http

    def _get(self, path, **q):
        r = self.http(f'https://restapi.amap.com{path}?' + urllib.parse.urlencode({'key': self.key, **q}))
        if str(r.get('status')) != '1':
            raise ValueError(r.get('info') or '地图出错')
        return r

    def find(self, text, near=None):
        """地名 / 地址 → (名字, 纬度, 经度)；near 给了就找离那儿近的"""
        q = {'keywords': text, 'offset': 1}
        if near:
            q['location'] = f'{near[1]:.6f},{near[0]:.6f}'
            r = self._get('/v3/place/around', **q, radius=5000, sortrule='distance')
        else:
            r = self._get('/v3/place/text', **q)
        pois = r.get('pois') or []
        if not pois:
            raise ValueError(f'没找到「{text}」')
        lon, lat = (float(v) for v in pois[0]['location'].split(','))
        return pois[0].get('name', text), lat, lon

    def walking(self, origin, dest):
        """步行路线 → [{'action': '左转', 'text': '向左前方步行 50 米左转', 'lat', 'lon'}]，每一步记它开始的那个点"""
        r = self._get('/v3/direction/walking', origin=f'{origin[1]:.6f},{origin[0]:.6f}', destination=f'{dest[1]:.6f},{dest[0]:.6f}')
        steps = []
        for s in r['route']['paths'][0]['steps']:
            lon, lat = (float(v) for v in s['polyline'].split(';')[0].split(','))
            steps.append({'action': s.get('action') or '', 'text': s.get('instruction', ''), 'lat': lat, 'lon': lon})
        return steps


    def driving_minutes(self, origin, dest):
        """开车（按现在的路况）要几分钟：出门提醒用"""
        r = self._get('/v3/direction/driving', origin=f'{origin[1]:.6f},{origin[0]:.6f}', destination=f'{dest[1]:.6f},{dest[0]:.6f}', strategy=0)
        return max(1, round(int(r['route']['paths'][0]['duration']) / 60))


MAP = {'provider': None}         # configure() 或测试里设


def configure(settings):
    MAP['provider'] = AMap(settings.amap_key) if settings.amap_key else None


def _dir(action):
    return 'left' if '左' in action else 'right' if '右' in action else 'straight'


# ---------- 执行 ----------

def execute(store, uid, name, inp, ToolError, add_phone_task):
    pend = lambda cmd: store.add_device_cmd(uid, cmd, 'pendant')
    here = store.kv(uid, 'location')
    if name == 'navigate':
        if inp.get('action') == 'stop':
            store.set_kv(uid, 'nav', None)
            pend({'type': 'nav', 'dir': 'none'})
            return '导航结束'
        if not MAP['provider']:
            raise ToolError('还没接地图（设置 EVE_AMAP_KEY）。告诉主人现在还不能导航。')
        if not here:
            raise ToolError('还不知道主人现在在哪（手机 App 没发定位过来）')
        if not inp.get('destination'):
            raise ToolError('要去哪儿？')
        try:
            name_, lat, lon = MAP['provider'].find(inp['destination'], near=(here['lat'], here['lon']))
            steps = MAP['provider'].walking((here['lat'], here['lon']), (lat, lon))
        except ValueError as e:
            raise ToolError(str(e))
        except Exception:
            raise ToolError('现在算不了路线（网络不通）')
        store.set_kv(uid, 'nav', {'dest': name_, 'lat': lat, 'lon': lon, 'steps': steps, 'i': 1})
        pend({'type': 'nav', 'dir': 'straight', 'text': steps[0]['text'] if steps else ''})
        total = sum(1 for _ in steps)
        return f'去{name_}，一共 {total} 段路。第一段：{steps[0]["text"] if steps else "直走"}'
    if name == 'place_set':
        if not MAP['provider']:
            raise ToolError('还没接地图（设置 EVE_AMAP_KEY）')
        try:
            _, lat, lon = MAP['provider'].find(inp['address'])
        except ValueError as e:
            raise ToolError(str(e))
        places = store.kv(uid, 'places', {})
        places[inp['name']] = {'lat': lat, 'lon': lon, 'address': inp['address']}
        store.set_kv(uid, 'places', places)
        return f'记住了：{inp["name"]}在{inp["address"]}'
    if name == 'location_reminder':
        places = store.kv(uid, 'places', {})
        p = places.get(inp['place'])
        if not p:
            if not MAP['provider']:
                raise ToolError(f'不知道「{inp["place"]}」在哪，先用 place_set 记一下')
            try:
                _, lat, lon = MAP['provider'].find(inp['place'])
            except ValueError as e:
                raise ToolError(str(e))
            p = {'lat': lat, 'lon': lon}
        rems = store.kv(uid, 'geo_reminders', [])
        inside = here is not None and distance_m((here['lat'], here['lon']), (p['lat'], p['lon'])) < PLACE_R_M
        rems.append({'place': inp['place'], 'lat': p['lat'], 'lon': p['lon'], 'text': inp['text'], 'when': inp['when'], 'inside': inside})
        store.set_kv(uid, 'geo_reminders', rems)
        return f'好，{"到了" if inp["when"] == "arrive" else "离开"}{inp["place"]}时提醒你：{inp["text"]}'
    if name == 'emergency_contacts':
        cs = store.kv(uid, 'emergency_contacts', [])
        act = inp['action']
        if act == 'list':
            return '紧急联系人：' + '、'.join(f'{c["name"]}（{c["channel"]}{"，有手机号" if c.get("phone") else ""}）' for c in cs) if cs else '还没有紧急联系人'
        if not inp.get('name'):
            raise ToolError('是谁？')
        cs = [c for c in cs if c['name'] != inp['name']]
        if act == 'add':
            item = {'name': inp['name'], 'channel': inp.get('channel') or '微信'}
            if inp.get('phone'):
                if not sms.valid_phone(inp['phone']):
                    raise ToolError('手机号不对：中国大陆 11 位，国外的要带 +')
                item['phone'] = sms.valid_phone(inp['phone'])
            cs.append(item)
        store.set_kv(uid, 'emergency_contacts', cs)
        return f'紧急联系人现在是：{"、".join(c["name"] for c in cs) or "（没有）"}' + ('。长按挂坠 10 秒，我会把你的位置发给他们' if act == 'add' else '')
    if name == 'sos':
        cs = store.kv(uid, 'emergency_contacts', [])
        who = store.user(uid)['name']
        if inp['action'] == 'alert':
            where = f'，最后的位置：https://uri.amap.com/marker?position={here["lon"]:.6f},{here["lat"]:.6f}' if here else '（还没拿到位置）'
            text = f'我是伊芙。{who}刚刚在挂坠上长按报警，可能遇到了危险{where}。请马上联系 ta，必要时报警（110）。'
            place = f'https://uri.amap.com/marker?position={here["lon"]:.6f},{here["lat"]:.6f}' if here else ''
            store.set_kv(uid, 'sos', {'at': time.time(), 'to': [c['name'] for c in cs]})
            sent = _sos_send(store, uid, cs, 'sos', who, place, text, add_phone_task)   # 设联系人时主人已经同意：直接发，不再等确认
            store.log_action(uid, f'紧急求助：{sent or "（没有紧急联系人）"}')
            if not cs:
                return '还没有设紧急联系人，位置没发出去。告诉主人：可以马上打 110；以后说「紧急联系人设成某某」'
            return f'已经把位置发出去了：{sent}'
        last = store.kv(uid, 'sos')
        if not last:
            raise ToolError('刚才没有报警')
        targets = [next((x for x in cs if x['name'] == n), {'name': n, 'channel': '微信'}) for n in last['to']]
        _sos_send(store, uid, targets, 'cancel', who, '', f'我是伊芙。刚才{who}的报警是误报，ta 没事了，别担心。', add_phone_task)
        store.set_kv(uid, 'sos', None)
        store.log_action(uid, '紧急求助取消（误报）：已告诉联系人没事了')
        return '已经告诉他们没事了'
    raise ToolError(f'不认识的工具 {name}')


def _sos_send(store, uid, contacts, kind, who, place, text, add_phone_task):
    """紧急求助发给每个联系人：有手机号又配了短信服务 → 服务器直接发短信（不靠主人的手机）；
    选的是微信、或者服务器短信没发成 → 再交给主人的手机发（微信 / 短信）。返回一句说明发给了谁、怎么发的"""
    done = []
    for c in contacts:
        how = []
        server_ok = False
        if c.get('phone') and sms.available():
            server_ok, detail = sms.send(c['phone'], kind, who, place)
            if server_ok:
                how.append('短信')
            else:
                store.log_error('sos_sms', f'紧急求助短信没发成（{c["name"]}）', detail, uid=uid)
        if c['channel'] == '微信' or not server_ok:
            add_phone_task(store, uid, {'to': c['name'], 'channel': c['channel'], 'text': text})
            how.append(f'手机发{c["channel"]}')
        done.append(f'{c["name"]}（{"、".join(how)}）')
    return '、'.join(done)


def on_location(store, uid, lat, lon, coord='wgs84'):
    """手机发来定位：存起来，看导航、地点提醒要不要提示。返回这次提示了什么（给测试和日志看）"""
    if coord == 'wgs84':
        lat, lon = wgs84_to_gcj02(lat, lon)
    store.set_kv(uid, 'location', {'lat': lat, 'lon': lon, 'at': time.time()})
    pend = lambda cmd: store.add_device_cmd(uid, cmd, 'pendant')
    fired = []
    nav = store.kv(uid, 'nav')
    if nav:
        if distance_m((lat, lon), (nav['lat'], nav['lon'])) < ARRIVE_M:
            pend({'type': 'nav', 'dir': 'arrive', 'text': f'到了，{nav["dest"]}就在附近'})
            store.set_kv(uid, 'nav', None)
            fired.append('arrive')
        elif nav['i'] < len(nav['steps']):
            s = nav['steps'][nav['i']]
            if distance_m((lat, lon), (s['lat'], s['lon'])) < STEP_NEAR_M:
                pend({'type': 'nav', 'dir': _dir(s['action']), 'text': s['text']})
                nav['i'] += 1
                store.set_kv(uid, 'nav', nav)
                fired.append(_dir(s['action']))
    rems = store.kv(uid, 'geo_reminders', [])
    keep = []
    for r in rems:
        inside = distance_m((lat, lon), (r['lat'], r['lon'])) < PLACE_R_M
        if (r['when'] == 'arrive' and inside and not r['inside']) or (r['when'] == 'leave' and not inside and r['inside']):
            pend({'type': 'remind', 'text': r['text']})
            fired.append('remind')
            continue                                   # 提醒过就删掉
        r['inside'] = inside
        keep.append(r)
    store.set_kv(uid, 'geo_reminders', keep)
    return fired
