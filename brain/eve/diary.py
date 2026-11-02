"""伊芙的相册 / 日记：每天一页「今天和你做了什么」，在 App 里像相册一样往回翻。

一页里有：她用一句话总结的这一天（按做过的事拼出来，不调模型、不花钱）、做过的事（按时间）、画过的画（能再看、再放一次）。
数据都是已经记下来的：「她做过的事」（actions_log）和画过的画面（pictures），这里只是按天整理。
"""
import datetime
import json
import re
from zoneinfo import ZoneInfo

WEEK = '一二三四五六日'

# 「她做过的事」按开头分类（文字是 tools.py 里 log_action 写的）
KINDS = [
    ('已付款', 'pay'), ('已发出', 'message'), ('已交给手机发送', 'message'), ('微信已发出', 'message'), ('短信已发出', 'message'),
    ('加了日程', 'calendar'), ('随口记', 'note'), ('画给你看', 'picture'),
]


def kind_of(text):
    for prefix, k in KINDS:
        if text.startswith(prefix):
            return k
    if '没发出去' in text:
        return 'failed'
    return 'home' if '：' in text and text.split('：')[0] and not text.startswith('已') else 'other'


def pretty(text, kind):
    """家里设备那条记的是 JSON（「客厅吸顶灯：{"on": true, "brightness": 80}」）、日程记的是 2026-11-02T15:00：翻成人话"""
    if kind == 'calendar':
        m = re.match(r'加了日程：(\d{4})-(\d{2})-(\d{2})T(\d{2}:\d{2})(?::\d{2})?\S*\s*(.*)', text)
        return f'加了日程：{int(m.group(2))}月{int(m.group(3))}日 {m.group(4)} {m.group(5)}' if m else text
    if kind != 'home':
        return text
    name, _, rest = text.partition('：')
    try:
        st = json.loads(rest)
    except ValueError:
        return text
    if not isinstance(st, dict):
        return text
    bits = ['开了' if st.get('on') else '关了'] if 'on' in st else []
    if st.get('on') and 'brightness' in st:
        bits.append(f'亮度 {st["brightness"]}%')
    if st.get('on') and 'temp' in st:
        bits.append(f'{st["temp"]} 度')
    if 'open' in st:
        bits.append(f'开到 {st["open"]}%')
    return f'{name}{"，".join(bits)}' if bits else text


def _note(items, pictures, day='今天'):
    n = {k: sum(1 for it in items if it['kind'] == k) for k in ('pay', 'message', 'calendar', 'note', 'home')}
    parts = []
    if n['pay']:
        parts.append(f'付了 {n["pay"]} 笔款')
    if n['message']:
        parts.append(f'帮你发了 {n["message"]} 条消息')
    if n['calendar']:
        parts.append(f'记了 {n["calendar"]} 个日程')
    if n['home']:
        parts.append(f'帮你开关了 {n["home"]} 次家里的东西')
    if n['note']:
        parts.append(f'记了 {n["note"]} 件小事')
    s = day + '、'.join(parts) if parts else ''
    if pictures:
        names = '、'.join(f'「{p["what"]}」' for p in pictures[:3]) + ('等' if len(pictures) > 3 else '')
        s += ('，还' if s else day) + f'给你画了{names}'
    return (s + '。') if s else ('今天很安静，我在家等你。' if day == '今天' else '这天很安静。')


def days(store, uid, tz='Asia/Shanghai', count=14, today=None):
    """最近 count 天（今天在最前面）；没做什么的日子跳过，今天总有一页"""
    z = ZoneInfo(tz)
    today = today or datetime.datetime.now(z).date()
    start = datetime.datetime.combine(today - datetime.timedelta(days=count - 1), datetime.time(), z).timestamp()
    acts = [a for a in store.actions(uid, 2000) if a['created'] >= start]
    pics = store.pictures(uid, limit=500, since=start)
    by_day = {}
    for a in acts:
        d = datetime.datetime.fromtimestamp(a['created'], z)
        k = kind_of(a['text'])
        if k == 'picture':
            continue                                    # 画放在下面的「画」里
        by_day.setdefault(d.date(), {'items': [], 'pictures': []})['items'].append(
            {'time': d.strftime('%H:%M'), 'text': pretty(a['text'], k), 'kind': k, 'at': a['created']})
    for p in pics:
        d = datetime.datetime.fromtimestamp(p['created'], z)
        by_day.setdefault(d.date(), {'items': [], 'pictures': []})['pictures'].append(
            {'id': p['id'], 'what': p['what'], 'seconds': p['seconds'], 'time': d.strftime('%H:%M'), 'at': p['created']})
    by_day.setdefault(today, {'items': [], 'pictures': []})
    out = []
    for day in sorted(by_day, reverse=True):
        v = by_day[day]
        v['items'].sort(key=lambda x: x['at'])
        v['pictures'].sort(key=lambda x: x['at'])
        title = '今天' if day == today else '昨天' if day == today - datetime.timedelta(days=1) else f'{day.month} 月 {day.day} 日'
        out.append({'date': day.isoformat(), 'title': title, 'weekday': '周' + WEEK[day.weekday()],
                    'note': _note(v['items'], v['pictures'], '今天' if day == today else '这天'), 'items': v['items'], 'pictures': v['pictures']})
    return out
