"""生成手机 App 设计两页（第二版）：
P11-AppDaily「和她在一起」：首页对话、任务详情与确认、回家复盘、记忆
P11b-AppManage「让她成为你的」：设备与待机图片、形象商店、隐私与权限、额度与用量

用法：python3 tools/build_app.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from avatar_skins import SKINS, avatar_defs, plush_avatar  # noqa: E402
from build_dc import main as build_dc  # noqa: E402
from build_faces import SHELL, header, page  # noqa: E402
from glow_faces import defs as glow_defs  # noqa: E402
from mini_faces import svg_paths  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
# iOS 深色模式系统色；CYAN 是伊芙的品牌强调色（iOS 系统青）。确认琥珀、静音红保持安全色不变。
CYAN, GREEN, AMBER, PINK, RED, LILAC = '#64D2FF', '#30D158', '#FFC233', '#FF3D8B', '#FF4D4D', '#BF5AF2'
BLUE, ORANGE, INDIGO, GRAY = '#0A84FF', '#FF9F0A', '#5E5CE6', '#636366'
TEXT, SUB, MUTED = '#FFFFFF', 'rgba(235,235,245,.6)', 'rgba(235,235,245,.32)'
LINE = 'rgba(84,84,88,.55)'
CARD, CARD2 = '#1C1C1E', '#2C2C2E'
GLASS = f'background: {CARD}'
FONT = "font-family: -apple-system, 'SF Pro Text', 'PingFang SC', 'Noto Sans SC', system-ui, sans-serif; -webkit-font-smoothing: antialiased"
NUM = "font-family: -apple-system, 'SF Pro Rounded', 'SF Pro Display', 'Noto Sans SC', system-ui, sans-serif; font-variant-numeric: tabular-nums; font-weight: 600; letter-spacing: -.01em"

EXTRA_DEFS = """<radialGradient id="apw" cx="40%" cy="32%" r="80%"><stop offset="0" stop-color="#FBF8F3"></stop><stop offset=".7" stop-color="#E6E0D6"></stop><stop offset="1" stop-color="#BDB6AB"></stop></radialGradient>
<radialGradient id="apd" cx="38%" cy="30%" r="75%"><stop offset="0" stop-color="#2E3440"></stop><stop offset=".5" stop-color="#0C0E13"></stop><stop offset="1" stop-color="#020304"></stop></radialGradient>
<filter id="afg" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2"></feGaussianBlur></filter>
<linearGradient id="ti" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#8A8C90"></stop><stop offset=".25" stop-color="#3A3B3F"></stop><stop offset=".6" stop-color="#202124"></stop><stop offset="1" stop-color="#6B6D72"></stop></linearGradient>
"""


# ---------- 图标（SF Symbols 风格，线性 1.7 描边） ----------

def ic(name, color=SUB, size=18, sw=1.7):
    p = {
        'eve': '<circle cx="12" cy="12" r="8.5"/><path d="M8.7 11.3h.01M15.3 11.3h.01" stroke-width="3.2" stroke-linecap="round"/>',
        'task': '<rect x="4.5" y="4" width="15" height="16.5" rx="3.5"/><path d="M8.5 9.5l1.6 1.6 3.4-3.4M8.5 15.5h7"/>',
        'memory': '<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/>',
        'me': '<circle cx="12" cy="8.5" r="3.5"/><path d="M5 19.5c1.3-3.3 4-5 7-5s5.7 1.7 7 5"/>',
        'mic': '<rect x="9" y="3.5" width="6" height="11" rx="3"/><path d="M6 11.5a6 6 0 0 0 12 0M12 17.5v3"/>',
        'back': '<path d="M15 4.5L7.5 12l7.5 7.5"/>',
        'fp': '<path d="M7 17c.8-1.4 1.2-3 1.2-5a3.8 3.8 0 0 1 7.6 0c0 1.8-.2 3.4-.7 4.8M12 12c0 2.6-.6 5-1.8 7M9.6 6.4A6 6 0 0 1 18 12c0 1.5-.1 2.8-.4 4M5.8 15A12 12 0 0 0 6 12a6 6 0 0 1 1.3-3.7"/>',
        'undo': '<path d="M9 7.5L5 11.5l4 4M5.5 11.5H14a4.5 4.5 0 0 1 0 9h-2"/>',
        'lock': '<rect x="5" y="10.5" width="14" height="10" rx="2.5"/><path d="M8.5 10.5V8a3.5 3.5 0 0 1 7 0v2.5"/>',
        'cam': '<rect x="3.5" y="7" width="17" height="12" rx="3"/><circle cx="12" cy="13" r="3.2"/><path d="M9 7l1.2-2h3.6L15 7"/>',
        'people': '<circle cx="9" cy="9" r="3"/><path d="M3.5 19c.9-2.8 3-4.3 5.5-4.3s4.6 1.5 5.5 4.3"/><circle cx="16.5" cy="8" r="2.4"/><path d="M15.5 13.2c2.4 0 4.2 1.3 5 3.8"/>',
        'link': '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
        'chev': '<path d="M9.5 6l6 6-6 6"/>',
        'spark': '<path d="M12 3.5l1.8 5 5 1.8-5 1.8-1.8 5-1.8-5-5-1.8 5-1.8z"/>',
        'bag': '<path d="M5.5 8.5h13l-1 11.5h-11zM9 8.5V7a3 3 0 0 1 6 0v1.5"/>',
        'pin': '<path d="M12 21s-6.5-6-6.5-11a6.5 6.5 0 0 1 13 0c0 5-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.3"/>',
        'quote': '<path d="M5 18.5V12a5 5 0 0 1 5-5M14 18.5V12a5 5 0 0 1 5-5"/>',
    }[name]
    return (f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" fill="none" stroke="{color}" stroke-width="{sw}" '
            f'stroke-linecap="round" stroke-linejoin="round" style="flex: 0 0 {size}px">{p}</svg>')


SQ = {CYAN: '#32ADE6', GREEN: GREEN, AMBER: AMBER, LILAC: '#AF52DE', SUB: GRAY, MUTED: GRAY}


def sq(name, color=GRAY):
    """iOS 设置里的彩色圆角方块图标：底色 + 白色符号（琥珀底用黑色符号）。"""
    bg = SQ.get(color, color)
    fg = '#000' if bg == AMBER else '#fff'
    return (f'<div style="width: 26px; height: 26px; border-radius: 7px; background: {bg}; display: flex; align-items: center; justify-content: center; flex: 0 0 26px">'
            f'{ic(name, fg, 16, 2)}</div>')


# ---------- 小部件 ----------

STATUS = ('<svg viewBox="0 0 66 12" width="66" height="12" aria-hidden="true">'
          '<rect x="0" y="8" width="3" height="4" rx=".8" fill="#fff"></rect><rect x="4.5" y="6" width="3" height="6" rx=".8" fill="#fff"></rect>'
          '<rect x="9" y="3.5" width="3" height="8.5" rx=".8" fill="#fff"></rect><rect x="13.5" y="1" width="3" height="11" rx=".8" fill="#fff"></rect>'
          '<path d="M22 4.6a8.6 8.6 0 0 1 11.6 0M24.2 7a5.4 5.4 0 0 1 7.2 0" stroke="#fff" stroke-width="1.6" fill="none" stroke-linecap="round"></path><circle cx="27.8" cy="10" r="1.4" fill="#fff"></circle>'
          '<rect x="39.5" y="1" width="23" height="11" rx="3.4" fill="none" stroke="rgba(255,255,255,.4)" stroke-width="1"></rect>'
          '<rect x="41.3" y="2.8" width="16" height="7.4" rx="2" fill="#fff"></rect><path d="M64 4.6v3.8" stroke="rgba(255,255,255,.4)" stroke-width="1.4" stroke-linecap="round"></path></svg>')


def phone(title, body, *, back=False, tabs=True, active=0, big_title=True, right='', back_label=''):
    tab_html = ''
    if tabs:
        items = [('eve', '伊芙'), ('task', '任务'), ('memory', '记忆'), ('me', '我的')]
        tab_html = ('<div style="position: absolute; left: 0; right: 0; bottom: 0; height: 64px; padding: 6px 0 20px; box-sizing: border-box; '
                    'background: rgba(22,22,24,.82); backdrop-filter: saturate(180%) blur(20px); border-top: .5px solid rgba(84,84,88,.6); display: flex">'
                    + ''.join(f'<div style="flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: flex-start; gap: 2px; font-size: 9.5px; font-weight: 500; color: {CYAN if i == active else "#8E8E93"}">'
                              f'{ic(n, CYAN if i == active else "#8E8E93", 22, 1.8)}{t}</div>' for i, (n, t) in enumerate(items)) + '</div>')
    indicator = '<div style="position: absolute; left: 50%; bottom: 7px; width: 96px; height: 4px; margin-left: -48px; border-radius: 2px; background: #fff"></div>'
    nav = ''
    if back:
        nav = (f'<div style="height: 30px; padding: 0 10px; display: flex; align-items: center; justify-content: space-between">'
               f'<div style="display: flex; align-items: center; color: {CYAN}; font-size: 13.5px">{ic("back", CYAN, 20, 2.2)}{back_label}</div>'
               f'<div style="font-size: 13.5px; font-weight: 600">{"" if big_title else title}</div><div style="min-width: 50px; display: flex; justify-content: flex-end">{right}</div></div>')
    big = (f'<div style="padding: {"0" if back else "8px"} 16px 0; display: flex; align-items: flex-end; justify-content: space-between">'
           f'<div style="font-size: 27px; font-weight: 700; letter-spacing: -.01em">{title}</div>{"" if back else right}</div>') if big_title and title else ''
    return f'''<div style="position: relative; width: 290px; height: 600px; border-radius: 50px; padding: 3px; box-sizing: border-box; background: linear-gradient(135deg, #9A9CA0, #3A3B3F 22%, #1C1D20 55%, #2C2D30 80%, #7C7E83); box-shadow: 0 50px 90px -20px rgba(0,0,0,.9), 0 0 0 .5px rgba(255,255,255,.12)">
<span style="position: absolute; left: -2px; top: 112px; width: 3px; height: 26px; border-radius: 2px 0 0 2px; background: #3A3B3F"></span>
<span style="position: absolute; left: -2px; top: 158px; width: 3px; height: 46px; border-radius: 2px 0 0 2px; background: #3A3B3F"></span>
<span style="position: absolute; left: -2px; top: 212px; width: 3px; height: 46px; border-radius: 2px 0 0 2px; background: #3A3B3F"></span>
<span style="position: absolute; right: -2px; top: 170px; width: 3px; height: 70px; border-radius: 0 2px 2px 0; background: #3A3B3F"></span>
<div style="width: 100%; height: 100%; border-radius: 47px; background: #000; padding: 7px; box-sizing: border-box">
<div style="position: relative; width: 100%; height: 100%; border-radius: 40px; overflow: hidden; background: #000; {FONT}; color: {TEXT}">
<div style="height: 40px; display: flex; justify-content: space-between; align-items: center; padding: 2px 24px 0 30px; font-size: 13px; font-weight: 600"><span>9:41</span>{STATUS}</div>
<div style="position: absolute; left: 50%; top: 9px; width: 80px; height: 23px; margin-left: -40px; border-radius: 12px; background: #000; box-shadow: 0 0 0 .5px #111"></div>
{nav}{big}
<div style="padding: 10px 12px 72px; display: flex; flex-direction: column; gap: 10px">{body}</div>
{tab_html}{indicator}
</div></div></div>'''


def glass(inner, pad='12px 14px', extra='', radius=13):
    return f'<div style="{GLASS}; border-radius: {radius}px; padding: {pad}; {extra}">{inner}</div>'


def small(t, color=MUTED, size=11, weight=400):
    return f'<div style="font-size: {size}px; color: {color}; font-weight: {weight}">{t}</div>'


def section(t):
    return f'<div style="font-size: 10.5px; color: #8E8E93; padding: 4px 14px 0; margin-bottom: -4px">{t}</div>'


def row(left, right='', sub='', icon=None, right_color=SUB, last=False):
    s = f'<div style="font-size: 10.5px; color: {SUB}; margin-top: 1px">{sub}</div>' if sub else ''
    border = '' if last else f'box-shadow: inset 0 -.5px 0 {LINE};'
    return (f'<div style="display: flex; gap: 11px; align-items: center; padding: 0">{icon or ""}'
            f'<div style="flex: 1; min-width: 0; display: flex; align-items: center; gap: 8px; padding: 9px 0; min-height: 26px; {border}">'
            f'<div style="flex: 1; min-width: 0"><div style="font-size: 13px">{left}</div>{s}</div>'
            f'<div style="font-size: 12px; color: {right_color}; white-space: nowrap; display: flex; align-items: center; gap: 3px">{right}</div></div></div>')


def toggle(on=True):
    bg, x = (GREEN, 15) if on else ('rgba(120,120,128,.32)', 2)
    return (f'<span style="display: inline-block; width: 38px; height: 23px; border-radius: 12px; background: {bg}; position: relative">'
            f'<span style="position: absolute; top: 2px; left: {x + (2 if on else 0)}px; width: 19px; height: 19px; border-radius: 10px; background: #fff; box-shadow: 0 2px 5px rgba(0,0,0,.25)"></span></span>')


def pill(t, color=CYAN, solid=False):
    style = f'background: {color}; color: #000; font-weight: 600;' if solid else f'background: {color}26; color: {color};'
    return f'<span style="display: inline-block; font-size: 10px; font-weight: 500; padding: 2px 8px; border-radius: 10px; {style}">{t}</span>'


def button(t, color=CYAN, ghost=False, icon=''):
    style = f'background: {CARD2}; color: {CYAN};' if ghost else f'background: {color}; color: #000;'
    return f'<div style="flex: 1; display: flex; align-items: center; justify-content: center; gap: 6px; font-size: 13.5px; font-weight: 600; padding: 11px 0; border-radius: 12px; {style}">{icon}{t}</div>'


def pendant_icon(face=None, size=34, ring=None):
    eyes = svg_paths(face, 0, 0, 26, 'afg') if face else ''
    r = f'<circle r="28" fill="none" stroke="{ring}" stroke-width="2.4"></circle>' if ring else ''
    return (f'<svg viewBox="-40 -40 80 80" width="{size}" height="{size}" role="img" aria-label="挂坠">'
            f'<circle r="36" fill="url(#apw)"></circle>{r}<circle r="26" fill="url(#apd)"></circle>{eyes}</svg>')


def bubble(text, me=False):
    if me:
        return (f'<div style="align-self: flex-end; max-width: 78%; background: {BLUE}; color: #fff; font-size: 13px; line-height: 1.45; '
                f'padding: 7px 12px; border-radius: 18px 18px 5px 18px">{text}</div>')
    return (f'<div style="align-self: flex-start; max-width: 88%; background: {CARD2}; font-size: 13px; line-height: 1.45; '
            f'padding: 7px 12px; border-radius: 18px 18px 18px 5px">{text}</div>')


# ---------- P11：和她在一起 ----------

def home():
    hero = f'''<div style="display: flex; flex-direction: column; align-items: center; gap: 2px; margin-top: -4px">
<div style="position: relative">{plush_avatar('bear', 'happy', 92, 'home')}
<span style="position: absolute; right: 6px; bottom: 12px; width: 12px; height: 12px; border-radius: 6px; background: {GREEN}; box-shadow: 0 0 0 3px #000"></span></div>
<div style="font-size: 15px; font-weight: 600">早上好，小林</div>
{small('伊芙在客厅 · 挂坠在你身上 64%', SUB)}</div>'''
    brief = glass(f'''<div style="display: flex; justify-content: space-between; align-items: center">{small('今天', SUB, 11, 500)}{small('3 件事')}</div>
<div style="display: flex; gap: 6px; margin-top: 6px">
<div style="flex: 1; padding: 6px 8px; border-radius: 11px; background: rgba(100,210,255,.14)"><div style="{NUM}; font-size: 14px">10:00</div>{small('周会', MUTED, 10)}</div>
<div style="flex: 1; padding: 6px 8px; border-radius: 11px; background: #2C2C2E"><div style="{NUM}; font-size: 14px">22°</div>{small('带伞', MUTED, 10)}</div>
<div style="flex: 1; padding: 6px 8px; border-radius: 11px; background: #2C2C2E"><div style="{NUM}; font-size: 14px">周五</div>{small('发报价', MUTED, 10)}</div></div>''', pad='10px 12px')
    chat = (bubble('帮我订明晚湖边那家酒店', me=True)
            + bubble('468 那间有湖景，还能免费取消。')
            + glass(f'''<div style="display: flex; align-items: center; justify-content: space-between">{small('等你确认 · 付款', AMBER, 11, 600)}{small('¥468', TEXT, 14, 600)}</div>
<div style="font-size: 12px; margin-top: 4px">湖边那家 · 大床湖景 · 明晚 1 晚</div>
<div style="display: flex; gap: 8px; margin-top: 8px">{button('再想想', ghost=True)}{button('指纹确认', AMBER, icon=ic('fp', '#000', 15))}</div>''',
                    pad='11px 12px', extra=f'box-shadow: inset 0 0 0 1px {AMBER}66'))
    ask = (f'<div style="display: flex; gap: 8px; align-items: center; background: #2C2C2E; border-radius: 22px; padding: 6px 6px 6px 14px; font-size: 12px; color: {MUTED}">'
           f'<span style="flex: 1">和伊芙说点什么…</span><span style="width: 30px; height: 30px; border-radius: 15px; background: {CYAN}; display: flex; align-items: center; justify-content: center">{ic("mic", "#000", 16)}</span></div>')
    return phone('', hero + brief + chat + ask, big_title=False)


def task_detail():
    steps = [('done', '听懂了你的要求', '明晚 · 湖边那家 · 1 晚', '09:12'),
             ('done', '查了 3 个平台的价格', '最低 468（含早），比门市便宜 52', '09:13'),
             ('done', '先报价给你', '两个房型，你选了大床湖景', '09:14'),
             ('wait', '等你确认付款', '超出你设的单笔 300 元，需要指纹', '现在'),
             ('todo', '下单并保存到日历', '订好后可免费取消到明天 12:00', '')]
    col = {'done': GREEN, 'wait': AMBER, 'todo': '#3A4252'}
    tl = ''
    for i, (st, t, d, when) in enumerate(steps):
        line = '' if i == len(steps) - 1 else f'<div style="position: absolute; left: 6px; top: 16px; bottom: -6px; width: 1.5px; background: {GREEN if st == "done" else "#2A3140"}"></div>'
        dot = (f'<div style="position: absolute; left: 0; top: 3px; width: 13px; height: 13px; border-radius: 7px; '
               + (f'background: {col[st]}' if st != 'todo' else 'border: 1.5px solid #3A4252; box-sizing: border-box') + '"></div>')
        tl += (f'<div style="position: relative; padding: 0 0 12px 24px">{line}{dot}<div style="display: flex; justify-content: space-between">'
               f'<div style="font-size: 12.5px; color: {TEXT if st != "todo" else MUTED}">{t}</div>{small(when)}</div>{small(d, MUTED, 10.5)}</div>')
    head = f'''<div style="display: flex; gap: 12px; align-items: center">
<div style="width: 46px; height: 46px; border-radius: 14px; background: linear-gradient(135deg, #2B4A5A, #172531); display: flex; align-items: center; justify-content: center; font-size: 22px">🏨</div>
<div><div style="font-size: 15px; font-weight: 600">湖边那家 · 大床湖景</div>{small('明晚入住 · 1 晚 · 含早')}</div></div>'''
    money = glass(f'''<div style="display: flex; justify-content: space-between; align-items: baseline">{small('合计', SUB, 12)}<span style="{NUM}; font-size: 24px; font-weight: 500">¥468</span></div>
<div style="display: flex; gap: 6px; margin-top: 8px; flex-wrap: wrap">{pill('可免费取消到明天 12:00', GREEN)}{pill('超出单笔 300', AMBER)}</div>''')
    fp = f'''<div style="display: flex; flex-direction: column; align-items: center; gap: 8px; margin-top: 2px">
<div style="width: 50px; height: 50px; border-radius: 25px; border: 1.5px solid {AMBER}; display: flex; align-items: center; justify-content: center; box-shadow: 0 0 24px {AMBER}33">{ic('fp', AMBER, 30)}</div>
{small('按底座上的指纹，或用手机', SUB, 10.5)}</div>'''
    return phone('任务详情', head + glass(tl, pad='14px 14px 4px') + money + fp, back=True, tabs=False, big_title=False, back_label='伊芙')


def recap():
    head = f'''<div style="display: flex; gap: 12px; align-items: center">
<div style="position: relative">{pendant_icon('charging', 50)}</div>
<div><div style="font-size: 16px; font-weight: 600">欢迎回家</div>{small('挂坠已放回底座 · 同步了今天的事', SUB)}</div></div>'''
    stats = f'''<div style="display: flex; gap: 8px">
<div style="flex: 1; {GLASS}; border-radius: 16px; padding: 12px"><div style="{NUM}; font-size: 26px; color: {GREEN}">3</div>{small('已办完')}</div>
<div style="flex: 1; {GLASS}; border-radius: 16px; padding: 12px; box-shadow: inset 0 0 0 1px {AMBER}66"><div style="{NUM}; font-size: 26px; color: {AMBER}">1</div>{small('等你确认')}</div>
<div style="flex: 1; {GLASS}; border-radius: 16px; padding: 12px"><div style="{NUM}; font-size: 26px">2</div>{small('新随口记')}</div></div>'''
    done = glass(small('外出这段时间', SUB, 11, 500)
                 + row('回复王总：周四下午可以', ic('undo', MUTED, 14), sub='08:47 · 你说「确认」后发出', icon=sq('task', GREEN))
                 + row('把 10 点的会提前到 9:45', ic('undo', MUTED, 14), sub='对方已同意', icon=sq('task', GREEN))
                 + row('「周五发报价」', '已加待办', sub='随口记 · 12:40', icon=sq('mic', SUB), last=True), pad='12px 14px 4px')
    hint = glass(f'<div style="display: flex; gap: 10px; align-items: center">{plush_avatar("bear", "calm", 40, "rc")}<div style="font-size: 12px; line-height: 1.5; color: {SUB}">伊芙在客厅等你，会把没确认的事再说一遍。</div></div>', pad='10px 12px')
    return phone('回家复盘', head + stats + done + hint, tabs=False, big_title=False, back=True, back_label='伊芙')


def memory():
    cats = ''.join(f'<span style="font-size: 11px; padding: 5px 11px; border-radius: 14px; {"background: #636366; color: #fff; font-weight: 600" if i == 0 else "background: #2C2C2E; color: " + SUB}">{t}</span>'
                   for i, t in enumerate(('全部', '人', '习惯', '地点', '约定')))
    MEMC = {'people': BLUE, 'spark': ORANGE, 'link': GREEN, 'lock': INDIGO}
    items = [('people', '妈妈', '周日晚上视频；花粉过敏', '3 天前'),
             ('people', '王总', '周四下午通常有空', '上周'),
             ('spark', '你的习惯', '7:00 起床；咖啡不加糖', '常用'),
             ('link', '常去的地方', '公司、健身房、湖边酒店', '昨天'),
             ('lock', '你说过的', '「100 元内的小事直接办」', '规则')]
    rows = ''.join(row(t, ic('chev', MUTED, 14), sub=f'{d} · {w}', icon=sq(i, MEMC[i]), last=(k == len(items) - 1)) for k, (i, t, d, w) in enumerate(items))
    body = (small('伊芙记得的关于你的事。每一条都能改、能删，删了就真的忘了。', SUB, 11.5)
            + f'<div style="display: flex; gap: 6px; flex-wrap: wrap">{cats}</div>'
            + glass(rows, pad='4px 14px')
            + f'<div style="display: flex; gap: 6px; align-items: center; justify-content: center">{ic("lock", GREEN, 13)}{small("只存在你的隔离环境里，不用于训练", MUTED, 10.5)}</div>')
    return phone('记忆', body, active=2)


# ---------- P11b：让她成为你的 ----------

def device():
    live = f'''<div style="position: relative; height: 150px; border-radius: 22px; overflow: hidden; background: radial-gradient(ellipse 70% 80% at 50% 40%, #2A3039, #0E1116 75%)">
<img src="../assets/hero/front.png" alt="伊芙实时画面" style="position: absolute; left: 50%; top: 10px; width: 124px; margin-left: -62px">
<div style="position: absolute; left: 12px; top: 12px">{pill('● 实时', GREEN)}</div>
<div style="position: absolute; right: 12px; top: 12px">{small('客厅', SUB)}</div></div>'''
    idle_imgs = ''
    pics = {'时钟': ['..###..', '.#...#.', '#..#..#', '#..##.#', '#.....#', '.#...#.', '..###..'],
            '月亮': ['..###..', '.##....', '##.....', '##.....', '##.....', '.##....', '..###..'],
            '爱心': ['.......', '.##.##.', '#######', '#######', '.#####.', '..###..', '...#...'],
            '天气': ['...#...', '.#.#.#.', '..###..', '###.###', '..###..', '.#.#.#.', '...#...']}
    for i, (n, g) in enumerate(pics.items()):
        cells = ''.join(f'<rect x="{c * 5}" y="{r * 5}" width="4" height="4" rx="1" fill="{CYAN if ch == "#" else "#1D232D"}"></rect>' for r, line in enumerate(g) for c, ch in enumerate(line))
        idle_imgs += (f'<div style="display: flex; flex-direction: column; align-items: center; gap: 4px"><div style="padding: 8px; border-radius: 14px; background: #0B0E13; '
                      f'{"box-shadow: 0 0 0 1.5px " + CYAN if i == 0 else "background: #1C1C1E"}"><svg viewBox="0 0 35 35" width="36" height="36">{cells}</svg></div>{small(n, SUB if i else TEXT, 10)}</div>')
    idle = glass(f'''<div style="display: flex; justify-content: space-between; align-items: center">{small('待机图片', TEXT, 12.5)}{small('自己画 ›', CYAN)}</div>
<div style="display: flex; justify-content: space-between; margin-top: 10px">{idle_imgs}</div>
{small('不设图片时，只亮一点呼吸光', MUTED, 10.5)}''')
    persona = ''.join(f'<div style="flex: 1; text-align: center; font-size: 11.5px; padding: 7px 0; border-radius: 11px; {"background: #636366; color: #fff; font-weight: 600" if i == 1 else "color: " + SUB}">{n}</div>'
                      for i, n in enumerate(('安静', '自然', '活泼')))
    sets = glass(f'<div style="font-size: 12.5px; margin-bottom: 8px">性格</div><div style="display: flex; gap: 4px; padding: 3px; border-radius: 14px; background: rgba(0,0,0,.3)">{persona}</div>'
, pad='12px 14px')
    return phone('设备', live + idle + sets, active=3)


def store():
    feat = glass(f'''<div style="display: flex; align-items: center; gap: 10px">
<div style="flex: 1"><div style="font-size: 10px; letter-spacing: .2em; color: {AMBER}">冬日限定</div><div style="font-size: 15px; font-weight: 600; margin-top: 4px; white-space: nowrap">焦糖小熊</div>
{small('头套 · 底座套 · 挂坠圈', SUB, 10.5)}<div style="margin-top: 8px">{pill('¥129', AMBER, True)}</div></div>
{plush_avatar('bear', 'happy', 84, 'st')}</div>''', pad='14px', extra='background: linear-gradient(135deg, rgba(180,115,63,.35), rgba(255,255,255,.03))')
    grid = ''.join(f'''<div style="{GLASS}; border-radius: 16px; padding: 8px 4px 8px; display: flex; flex-direction: column; align-items: center; gap: 2px">
{plush_avatar(k, ('calm', 'happy', 'joy')[i % 3], 70, 's' + k)}<div style="font-size: 11px">{SKINS[k][0]}</div>{small('已拥有' if i < 2 else '¥12', GREEN if i < 2 else MUTED, 10)}</div>'''
                   for i, k in enumerate(('bunny', 'panda', 'fox', 'frog', 'cat', 'chick')))
    tabs = ''.join(f'<span style="font-size: 12px; {"color: #F5F5F7; font-weight: 600; border-bottom: 2px solid " + CYAN if i == 0 else "color: " + MUTED}; padding-bottom: 4px">{t}</span>'
                   for i, t in enumerate(('头套', '底座套', '挂坠圈')))
    body = feat + f'<div style="display: flex; gap: 18px; padding: 0 4px">{tabs}</div>' + f'<div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px">{grid}</div>'
    return phone('形象', body, back=True, tabs=False, right=ic('bag', CYAN, 20), back_label='我的')


def privacy():
    mute = glass(f'''<div style="display: flex; gap: 12px; align-items: center">
<div style="width: 40px; height: 40px; border-radius: 12px; background: rgba(255,77,77,.12); display: flex; align-items: center; justify-content: center">{ic('mic', RED, 20)}</div>
<div style="flex: 1"><div style="font-size: 13px; font-weight: 500">硬件静音</div>{small('拨底座背面的开关：麦克风断电。App 关不掉，也打不开。', SUB, 10.5)}</div></div>''')
    data = glass(row('摄像头画面', '只在设备里', sub='不上传、不保存', icon=sq('cam', GREEN), right_color=GREEN)
                 + row('原始录音', '24 小时后删除', icon=sq('mic', SUB))
                 + row('用于训练模型', toggle(False), icon=sq('lock', SUB), last=True), pad='4px 14px')
    rules = glass(small('谁能让伊芙做事', SUB, 11, 500)
                  + row('你 · 主人', '全部', sub='声纹只存在设备里', icon=sq('me', CYAN))
                  + row('家人 · 2 人', '查询、自己的日程', icon=sq('people', SUB))
                  + row('小事直接办', '≤ 100 元', sub='付款、发信永远要你确认', icon=sq('fp', AMBER), last=True), pad='12px 14px 4px')
    return phone('隐私与权限', mute + data + rules, back=True, tabs=False, back_label='我的')


def usage():
    bars = [18, 26, 14, 32, 41, 22, 12]
    days = '一二三四五六日'
    chart = ''.join(f'<div style="flex: 1; display: flex; flex-direction: column; align-items: center; gap: 5px"><div style="width: 16px; height: {h * 1.7:.0f}px; border-radius: 6px; '
                    f'background: {"linear-gradient(180deg, " + CYAN + ", #2A6F86)" if i == 4 else "#2C2C2E"}"></div><span style="font-size: 9.5px; color: {MUTED}">{days[i]}</span></div>'
                    for i, h in enumerate(bars))
    ring_pct = 48
    ring = (f'<svg viewBox="0 0 80 80" width="84" height="84"><circle cx="40" cy="40" r="33" fill="none" stroke="#2C2C2E" stroke-width="7"></circle>'
            f'<circle cx="40" cy="40" r="33" fill="none" stroke="{CYAN}" stroke-width="7" stroke-linecap="round" stroke-dasharray="{2 * 3.1416 * 33 * ring_pct / 100:.0f} 300" transform="rotate(-90 40 40)"></circle>'
            f'<text x="40" y="45" text-anchor="middle" font-size="16" fill="#F5F5F7" font-weight="600" font-family="-apple-system, Noto Sans SC, sans-serif">{ring_pct}%</text></svg>')
    top = glass(f'''<div style="display: flex; align-items: center; gap: 14px">{ring}<div>{small('本月 AI 用量', SUB)}<div style="{NUM}; font-size: 24px; margin-top: 2px">¥38.40</div>
{small('月度上限 ¥80')}</div></div>
<div style="display: flex; align-items: flex-end; gap: 4px; height: 84px; margin-top: 12px">{chart}</div>''')
    detail = glass(row('聊天和问答', '¥12.10', icon=sq('eve', SUB)) + row('查信息、比价', '¥17.60', sub='订酒店那次 ¥2.30', icon=sq('task', SUB))
                   + row('听和说（语音）', '¥8.70', icon=sq('mic', SUB), last=True), pad='4px 14px')
    plan = glass(f'<div style="display: flex; justify-content: space-between; align-items: center"><div><div style="font-size: 12.5px">计费方式</div>{small("按实际用量，透明可查（方案待定）", MUTED, 10.5)}</div>{ic("chev", MUTED, 14)}</div>', pad='11px 14px')
    return phone('额度与用量', top + detail + plan, back=True, tabs=False, back_label='我的')


NOTES_DAILY = [
    ('首页 · 和她说话', '打开先看到她（带你选的头套，表情和实体同步），今天要紧的三件事，然后就是对话；要你确认的事是对话里的一张卡片，按指纹就办。'),
    ('任务详情', '她每一步做了什么都摆出来：查了哪些平台、为什么要你确认、能不能撤销。确认只认指纹。'),
    ('回家复盘', '挂坠放回底座时自动弹出：办完几件、等你确认几件、新的随口记。发出去的消息能撤回。'),
    ('记忆', '她记住了你什么一目了然：人、习惯、地点、你说过的话。每条都能改、能删，删了就真的忘了。'),
]
NOTES_MANAGE = [
    ('设备', '实时看到客厅里的伊芙；选待机图片或自己画；性格只调表情和话量。'),
    ('形象', '头套、底座套、挂坠圈成套售卖，季节限定持续上新；买了实体底座套，送配套的 App 头套。'),
    ('隐私与权限', '硬件静音 App 关不掉；摄像头只在本地；谁能让伊芙做事、做到什么程度，一页说清楚。'),
    ('额度与用量', '本月花了多少、花在哪、离上限还有多远。计费方式待定，但一定透明可查。'),
]


def build_page(num, title, desc, screens, notes, html_title, name):
    cols = ''.join(f'''<div style="display: flex; flex-direction: column; align-items: center; gap: 16px">{s}
<div style="width: 290px"><div style="font-size: 15px; font-weight: 500; color: #F5F5F7">{t}</div><div style="font-size: 12.5px; font-weight: 300; line-height: 1.65; color: {SUB}; margin-top: 4px">{d}</div></div></div>'''
                   for s, (t, d) in zip(screens, notes))
    body = (SHELL.format(gap=10).replace('background: #0B0E14', 'background: radial-gradient(ellipse 70% 55% at 50% 45%, #15161A, #000 72%)')
            + f'<svg aria-hidden="true" width="0" height="0" style="position: absolute"><defs>{glow_defs()}\n{EXTRA_DEFS}{avatar_defs()}</defs></svg>\n'
            + header(num, title, desc, 600)
            + f'<div style="display: flex; justify-content: space-between; margin-top: 6px">{cols}</div>\n</div>\n')
    (ROOT / 'static-html' / f'{name}.html').write_text(page(html_title, body), encoding='utf-8')
    build_dc([name])


if __name__ == '__main__':
    build_page('11 · 手机 App', '和她在一起。', '打开 App 先看到她，然后是对话。任务、复盘、记忆，都围着你和她展开。',
               [home(), task_detail(), recap(), memory()], NOTES_DAILY, 'App · 和她在一起', 'P11-AppDaily')
    build_page('11b · 手机 App', '让她成为你的。', '她在家的样子、穿什么、能做什么、花了多少，都由你定。',
               [device(), store(), privacy(), usage()], NOTES_MANAGE, 'App · 让她成为你的', 'P11b-AppManage')
