"""智能家居：接主人家里的 Home Assistant（米家、HomeKit、Matter 的设备都能经它控制）。

主人在 App 里填 Home Assistant 的地址和「长期访问令牌」（HA 里：个人资料 → 安全 → 长期访问令牌），存在大脑里（加密）。
地址要从外网能访问：用 Home Assistant Cloud（Nabu Casa）给的远程地址，或者自己的内网穿透；家里内网地址大脑够不着。
没接的用户还是用演示设备（store.devices）。

只管这几类：灯（light）、空调 / 温控（climate）、窗帘（cover）、开关插座（switch）、风扇（fan）。
"""
import httpx

from . import netguard

TRANSPORT = None          # 测试时换成假的 Home Assistant
KINDS = {'light': 'light', 'climate': 'ac', 'cover': 'curtain', 'switch': 'switch', 'fan': 'fan'}


class HAError(Exception):
    pass


class HomeAssistant:
    def __init__(self, url, token):
        self.url = url.rstrip('/')
        self.http = httpx.Client(timeout=10, transport=TRANSPORT, headers={'Authorization': f'Bearer {token}'},
                                 event_hooks={'request': [netguard.httpx_hook]})

    def _req(self, method, path, **kw):
        try:
            r = self.http.request(method, self.url + path, **kw)
        except netguard.Blocked as e:
            raise HAError(str(e))
        except httpx.HTTPError:
            raise HAError('连不上家里的 Home Assistant：看看它开着没有、远程地址对不对')
        if r.status_code == 401:
            raise HAError('Home Assistant 的令牌不对或者过期了：在 App 里重新填一个')
        if r.status_code >= 400:
            raise HAError(f'Home Assistant 没办成（{r.status_code}）')
        return r.json() if r.content else None

    def check(self):
        return self._req('GET', '/api/')

    def devices(self):
        out = []
        for s in self._req('GET', '/api/states'):
            domain = s['entity_id'].split('.', 1)[0]
            if domain not in KINDS or s['state'] == 'unavailable':
                continue
            a = s.get('attributes') or {}
            state = {'on': s['state'] not in ('off', 'closed')}
            if domain == 'light' and a.get('brightness') is not None:
                state['brightness'] = round(a['brightness'] / 255 * 100)
            if domain == 'climate':
                state['temp'] = a.get('temperature')
                state['mode'] = s['state']
            if domain == 'cover':
                state = {'open': a.get('current_position', 100 if s['state'] == 'open' else 0)}
            if domain == 'fan' and a.get('percentage') is not None:
                state['speed'] = a['percentage']
            out.append({'id': s['entity_id'], 'name': a.get('friendly_name', s['entity_id']), 'room': '', 'kind': KINDS[domain], 'state': state})
        return out

    def control(self, entity_id, action, value=None):
        domain = entity_id.split('.', 1)[0]
        if domain not in KINDS:
            raise HAError('这个设备伊芙管不了')
        data = {'entity_id': entity_id}
        if domain == 'cover':
            if action == 'set':
                service, data['position'] = 'set_cover_position', int(value)
            else:
                service = 'open_cover' if action == 'on' else 'close_cover'
        elif action in ('on', 'off'):
            service = 'turn_on' if action == 'on' else 'turn_off'
        elif domain == 'light':
            service, data['brightness_pct'] = 'turn_on', int(value)
        elif domain == 'climate':
            service, data['temperature'] = 'set_temperature', value
        elif domain == 'fan':
            service, data['percentage'] = 'set_percentage', int(value)
        else:
            raise HAError('这个设备只能开和关')
        self._req('POST', f'/api/services/{domain}/{service}', json=data)
