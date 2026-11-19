"""日历：接主人自己的日历（CalDAV：iCloud、QQ 邮箱日历、Fastmail、Nextcloud…都支持），伊芙查、加日程用它。

主人在 App 里填：日历服务器地址（iCloud 是 https://caldav.icloud.com）、账号、「App 专用密码」（不是登录密码；
iCloud 在 appleid.apple.com 里生成）。没接的用户日程存在大脑自己这里（store.events）。
"""
import re
import uuid
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

import httpx

from . import netguard

TRANSPORT = None          # 测试时换成假的日历服务器
NS = {'d': 'DAV:', 'c': 'urn:ietf:params:xml:ns:caldav'}


class CalError(Exception):
    pass


class CalDAV:
    def __init__(self, url, username, password, calendar=None):
        self.url, self.calendar = url.rstrip('/') + '/', calendar
        self.http = httpx.Client(timeout=15, transport=TRANSPORT, auth=(username, password), follow_redirects=True,
                                 event_hooks={'request': [netguard.httpx_hook]})   # 跳转以后的地址也查

    def _req(self, method, url, body=None, depth=None, ctype='application/xml; charset=utf-8'):
        h = {'Content-Type': ctype}
        if depth is not None:
            h['Depth'] = str(depth)
        try:
            r = self.http.request(method, url, content=body, headers=h)
        except netguard.Blocked as e:
            raise CalError(str(e))
        except httpx.HTTPError:
            raise CalError('连不上日历服务器：看看地址对不对')
        if r.status_code == 401:
            raise CalError('日历的账号或密码不对（iCloud 要用 App 专用密码，不是登录密码）')
        if r.status_code >= 400:
            raise CalError(f'日历服务器没办成（{r.status_code}）')
        return r

    def _propfind(self, url, prop, depth=0):
        body = f'<d:propfind xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav"><d:prop>{prop}</d:prop></d:propfind>'
        return ET.fromstring(self._req('PROPFIND', url, body, depth).content)

    def find_calendar(self):
        """找到主人的日历：账号 → 日历主目录 → 第一个能放事件的日历（或者名字对上的那个）"""
        if self.calendar:
            return self.calendar
        tree = self._propfind(self.url, '<d:current-user-principal/>')
        href = tree.find('.//d:current-user-principal/d:href', NS)
        principal = urljoin(self.url, href.text) if href is not None else self.url
        tree = self._propfind(principal, '<c:calendar-home-set/>')
        href = tree.find('.//c:calendar-home-set/d:href', NS)
        home = urljoin(self.url, href.text) if href is not None else principal
        tree = self._propfind(home, '<d:resourcetype/><d:displayname/><c:supported-calendar-component-set/>', depth=1)
        for resp in tree.findall('d:response', NS):
            if resp.find('.//d:resourcetype/c:calendar', NS) is None:
                continue
            comps = [c.get('name') for c in resp.findall('.//c:supported-calendar-component-set/c:comp', NS)]
            if comps and 'VEVENT' not in comps:
                continue
            self.calendar = urljoin(self.url, resp.find('d:href', NS).text)
            return self.calendar
        raise CalError('这个账号下没找到能放日程的日历')

    def events(self, day, tz):
        """某一天的日程：[{id, title, start, end}]，时间是 tz 里的「YYYY-MM-DDTHH:MM」"""
        z = ZoneInfo(tz)
        d0 = datetime.combine(date.fromisoformat(day), datetime.min.time(), z)
        span = f'{_utc(d0)}" end="{_utc(d0 + timedelta(days=1))}'
        body = ('<c:calendar-query xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav"><d:prop><d:getetag/><c:calendar-data/></d:prop>'
                f'<c:filter><c:comp-filter name="VCALENDAR"><c:comp-filter name="VEVENT"><c:time-range start="{span}"/>'
                '</c:comp-filter></c:comp-filter></c:filter></c:calendar-query>')
        tree = ET.fromstring(self._req('REPORT', self.find_calendar(), body, depth=1).content)
        out = []
        for resp in tree.findall('d:response', NS):
            data = resp.find('.//c:calendar-data', NS)
            if data is None or not data.text:
                continue
            for ev in parse_events(data.text, z):
                out.append({'id': resp.find('d:href', NS).text, **ev})
        return sorted(out, key=lambda e: e['start'])

    def add(self, title, start, end, tz):
        """加一个日程，返回它的地址（撤销时删它）"""
        z = ZoneInfo(tz)
        uid = uuid.uuid4().hex
        s, e = (datetime.fromisoformat(x).replace(tzinfo=z) for x in (start, end))
        ics = ('BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//iF Eve//CN\r\nBEGIN:VEVENT\r\n'
               f'UID:{uid}\r\nDTSTAMP:{_utc(datetime.now(timezone.utc))}\r\nDTSTART:{_utc(s)}\r\nDTEND:{_utc(e)}\r\n'
               f'SUMMARY:{_escape(title)}\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n')
        href = self.find_calendar() + f'{uid}.ics'
        self._req('PUT', href, ics.encode(), ctype='text/calendar; charset=utf-8')
        return href

    def delete(self, href):
        self._req('DELETE', urljoin(self.url, href))


def _utc(dt):
    return dt.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')


def _escape(s):
    return s.replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,').replace('\r', '').replace('\n', '\\n')


def _when(value, params, z):
    """ICS 里的时间 → tz 里的 datetime（支持 UTC「Z」、带 TZID 的、整天的）"""
    if 'VALUE=DATE' in params or re.fullmatch(r'\d{8}', value):
        return datetime.strptime(value, '%Y%m%d').replace(tzinfo=z)
    if value.endswith('Z'):
        return datetime.strptime(value, '%Y%m%dT%H%M%SZ').replace(tzinfo=timezone.utc).astimezone(z)
    m = re.search(r'TZID=([^;:]+)', params)
    src = ZoneInfo(m.group(1)) if m else z
    try:
        return datetime.strptime(value, '%Y%m%dT%H%M%S').replace(tzinfo=src).astimezone(z)
    except Exception:
        return datetime.strptime(value[:15], '%Y%m%dT%H%M%S').replace(tzinfo=z)


def parse_events(ics, z):
    lines = re.sub(r'\r?\n[ \t]', '', ics).splitlines()       # 折行接回去
    out, cur = [], None
    for line in lines:
        if line == 'BEGIN:VEVENT':
            cur = {}
        elif line == 'END:VEVENT' and cur is not None:
            if 'start' in cur:
                cur.setdefault('end', cur['start'])
                out.append({'title': cur.get('title', '（没写标题）'), 'location': cur.get('location', ''),
                            'start': cur['start'].strftime('%Y-%m-%dT%H:%M'), 'end': cur['end'].strftime('%Y-%m-%dT%H:%M')})
            cur = None
        elif cur is not None and ':' in line:
            head, value = line.split(':', 1)
            name, _, params = head.partition(';')
            if name == 'SUMMARY':
                cur['title'] = value.replace('\\,', ',').replace('\\;', ';').replace('\\n', ' ')
            elif name == 'LOCATION':
                cur['location'] = value.replace('\\,', ',').replace('\\;', ';').replace('\\n', ' ')
            elif name in ('DTSTART', 'DTEND'):
                try:
                    cur['start' if name == 'DTSTART' else 'end'] = _when(value, params, z)
                except Exception:
                    pass
    return out
