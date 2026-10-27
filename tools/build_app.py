"""生成手机 App 设计两页（第二版）：
P11-AppDaily「设置一次」：配对、连 Wi-Fi、智能家居、基础设置
P11b-AppManage「然后，忘了这个 App」：首页、充值、锁屏确认、设置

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
        'wifi': '<path d="M3.5 9.5a12 12 0 0 1 17 0M6.5 12.7a7.6 7.6 0 0 1 11 0M9.4 15.8a3.4 3.4 0 0 1 5.2 0"/><circle cx="12" cy="19" r="1" fill="currentColor"/>',
        'check': '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
        'home': '<path d="M4 11l8-6.5 8 6.5V20h-5.5v-5h-5v5H4z"/>',
        'gear': '<circle cx="12" cy="12" r="3"/><path d="M12 3.5v2.3M12 18.2v2.3M3.5 12h2.3M18.2 12h2.3M6 6l1.6 1.6M16.4 16.4L18 18M6 18l1.6-1.6M16.4 7.6L18 6"/>',
        'bulb': '<path d="M9 17.5h6M10 20.5h4M12 3.5a5.5 5.5 0 0 0-3.2 10c.7.5 1.2 1.3 1.2 2.2v1.8h4v-1.8c0-.9.5-1.7 1.2-2.2A5.5 5.5 0 0 0 12 3.5z"/>',
        'ac': '<rect x="3.5" y="6" width="17" height="8" rx="2"/><path d="M7 11h10M8 17l-1 2.5M12 17v2.5M16 17l1 2.5"/>',
        'curtain': '<path d="M4 4.5h16M6 4.5c0 6 1 10 4 15M18 4.5c0 6-1 10-4 15"/>',
        'robot': '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="9" r="2"/><path d="M7 15h10"/>',
        'faceid': '<path d="M4 8V6a2 2 0 0 1 2-2h2M16 4h2a2 2 0 0 1 2 2v2M20 16v2a2 2 0 0 1-2 2h-2M8 20H6a2 2 0 0 1-2-2v-2M9 9.5v1M15 9.5v1M12 9.5v3.5h-1M9 15.5c1.8 1.4 4.2 1.4 6 0"/>',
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


def phone(title, body, *, back=False, tabs=True, active=0, big_title=True, right='', back_label='', bg='#000'):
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
<div style="position: relative; width: 100%; height: 100%; border-radius: 40px; overflow: hidden; background: {bg}; {FONT}; color: {TEXT}">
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


# ---------- P11：设置一次（拿到手的十分钟） ----------

def onboard(step, title, desc, body, cta, foot=''):
    dots = ''.join(f'<span style="width: {16 if i == step else 6}px; height: 6px; border-radius: 3px; background: {"#fff" if i == step else "#3A3A3C"}"></span>' for i in range(4))
    f = f'<div style="text-align: center; font-size: 11px; color: {SUB}; margin-top: 10px">{foot}</div>' if foot else ''
    return phone('', f'''<div style="display: flex; justify-content: center; gap: 5px; margin-top: 2px">{dots}</div>
<div style="text-align: center; margin-top: 6px"><div style="font-size: 22px; font-weight: 700; letter-spacing: -.01em">{title}</div>
<div style="font-size: 12.5px; line-height: 1.55; color: {SUB}; margin-top: 6px; padding: 0 10px">{desc}</div></div>
{body}
<div style="position: absolute; left: 20px; right: 20px; bottom: 26px">{button(cta, BLUE).replace('color: #000', 'color: #fff')}{f}</div>''',
                 tabs=False, big_title=False)


def pair():
    vis = f'''<div style="position: relative; height: 230px; display: flex; align-items: center; justify-content: center">
<div style="position: absolute; width: 210px; height: 210px; border-radius: 50%; border: 1px solid rgba(100,210,255,.10)"></div>
<div style="position: absolute; width: 160px; height: 160px; border-radius: 50%; border: 1px solid rgba(100,210,255,.18)"></div>
<img src="../assets/hero/front.png" alt="伊芙" style="width: 130px; position: relative"></div>'''
    found = glass(f'''<div style="display: flex; align-items: center; gap: 12px">{pendant_icon("calm", 34, CYAN)}
<div style="flex: 1"><div style="font-size: 13.5px; font-weight: 600">伊芙</div>{small('IF-3A7C · 挂坠已在底座上', SUB, 10.5)}</div>{ic('check', GREEN, 20, 2.2)}</div>''')
    return onboard(0, '把手机靠近伊芙', '用蓝牙找到她，挂坠会一起配好。', vis + found, '连接')


def wifi():
    nets = [('Lin 的家 5G', True, True), ('Lin 的家', True, False), ('ChinaNet-8A2F', True, False)]
    rows = ''.join(row(n, (ic('lock', SUB, 13) if lock else '') + ic('wifi', '#fff', 16), icon=f'<div style="width: 18px; display: flex">{ic("check", BLUE, 18, 2.4) if sel else ""}</div>', last=(i == len(nets) - 1))
                   for i, (n, lock, sel) in enumerate(nets))
    pw = glass(f'<div style="display: flex; justify-content: space-between; align-items: center"><span style="font-size: 13px">密码</span><span style="font-size: 15px; letter-spacing: .2em; color: {SUB}">••••••••••</span></div>', pad='11px 14px')
    big = f'<div style="display: flex; justify-content: center; margin: 2px 0 0">{ic("wifi", BLUE, 44, 1.6)}</div>'
    return onboard(1, '连上家里的 Wi-Fi', '伊芙自己联网，不依赖手机。',
                   big + glass(rows, pad='2px 14px') + pw, '加入', '密码只交给伊芙，App 不保存')


def smarthome():
    groups = [('客厅', [('bulb', '吸顶灯', '米家'), ('ac', '空调', '米家'), ('curtain', '窗帘', 'Matter')]),
              ('卧室', [('bulb', '床头灯', 'HomeKit'), ('robot', '扫地机', '米家')])]
    html = ''
    for room, devs in groups:
        rows = ''.join(row(n, f'<span style="font-size: 10.5px; color: {MUTED}">{src}</span>' + ic('check', BLUE, 18, 2.4), icon=sq(k, ORANGE if k == 'bulb' else BLUE if k in ('ac', 'curtain') else GREEN), last=(j == len(devs) - 1))
                       for j, (k, n, src) in enumerate(devs))
        html += section(room) + glass(rows, pad='2px 14px')
    return onboard(2, '家里的设备交给她', '自动找到同一网络里的 5 个设备。以后说「关灯」「开空调」就行。',
                   html, '全部交给伊芙', '也可以登录米家、HomeKit 导入更多')


def basics():
    persona = ''.join(f'<div style="flex: 1; text-align: center; font-size: 12px; padding: 6px 0; border-radius: 9px; {"background: #636366; font-weight: 600" if i == 1 else "color: " + SUB}">{n}</div>'
                      for i, n in enumerate(('安静', '自然', '活泼')))
    voice = glass(row('记住你的声音', f'<span style="color: {GREEN}">已完成</span>', sub='只存在伊芙里', icon=sq('mic', GREEN))
                  + row('家人', '之后再加 ›', icon=sq('people', BLUE), last=True), pad='2px 14px')
    rules = glass(row('小事直接办', '≤ 100 元 ›', sub='付款、发信永远先问你', icon=sq('fp', AMBER))
                  + row('早上叫你', '7:00 ›', icon=sq('spark', ORANGE), last=True), pad='2px 14px')
    style = glass(f'<div style="font-size: 13px; margin-bottom: 8px">说话多少</div><div style="display: flex; gap: 3px; padding: 2px; border-radius: 10px; background: #2C2C2E">{persona}</div>')
    return onboard(3, '最后几件小事', '都有默认值，跳过也没关系。以后跟伊芙说就能改。', voice + rules + style, '开始使用')


# ---------- P11b：之后，很少打开 ----------

def home():
    hero = f'''<div style="position: relative; height: 168px; display: flex; flex-direction: column; align-items: center; justify-content: flex-end">
<div style="position: absolute; top: 8px; width: 190px; height: 150px; border-radius: 50%; background: radial-gradient(ellipse, rgba(120,140,170,.18), rgba(0,0,0,0) 70%)"></div>
<img src="../assets/hero/front.png" alt="伊芙" style="width: 116px; position: relative"></div>
<div style="text-align: center"><div style="font-size: 20px; font-weight: 700">伊芙</div>
<div style="display: flex; justify-content: center; gap: 12px; margin-top: 4px; font-size: 11.5px; color: {SUB}"><span><span style="color: {GREEN}">●</span> 在线 · 客厅</span><span>挂坠 64%</span></div></div>'''
    bal = glass(f'''<div style="display: flex; align-items: center; justify-content: space-between">
<div>{small('余额', SUB, 11)}<div style="{NUM}; font-size: 26px; margin-top: 2px">¥41.60</div>{small('按现在的用法，约够 3 周', MUTED, 10.5)}</div>
<div style="padding: 8px 16px; border-radius: 18px; background: {BLUE}; font-size: 13px; font-weight: 600">充值</div></div>''', pad='14px 16px')
    links = glass(row('智能家居', '5 个设备 ›', icon=sq('home', ORANGE)) + row('设置', '›', icon=sq('gear', GRAY))
                  + row('她做过的事', '›', icon=sq('task', INDIGO), last=True), pad='2px 14px')
    tip = f'<div style="text-align: center; font-size: 11px; line-height: 1.6; color: {MUTED}; margin-top: 0">平时不用打开这里，跟伊芙说就行</div>'
    return phone('', hero + bal + links + tip, tabs=False, big_title=False)


def topup():
    packs = [('¥30', '约 2 周'), ('¥68', '约 1 个月'), ('¥128', '约 2 个月')]
    cells = ''.join(f'''<div style="flex: 1; padding: 14px 0; border-radius: 13px; text-align: center; background: {CARD}; {"box-shadow: inset 0 0 0 2px " + BLUE if i == 1 else ""}">
<div style="{NUM}; font-size: 19px">{p}</div>{small(d, SUB, 10.5)}</div>''' for i, (p, d) in enumerate(packs))
    auto = glass(row('余额不足时自动充值', toggle(False), sub='低于 ¥10 时充 ¥30', icon=sq('spark', GREEN))
                 + row('每月上限', '¥80 ›', sub='到了就暂停，先问你', icon=sq('lock', GRAY), last=True), pad='2px 14px')
    use = glass(f'''{small('上个月花在哪', SUB, 11)}<div style="display: flex; height: 8px; border-radius: 4px; overflow: hidden; margin: 10px 0 8px">
<span style="flex: 46; background: {BLUE}"></span><span style="flex: 32; background: {CYAN}"></span><span style="flex: 22; background: #636366"></span></div>
<div style="display: flex; gap: 12px; font-size: 10.5px; color: {SUB}"><span><span style="color: {BLUE}">●</span> 办事 46%</span><span><span style="color: {CYAN}">●</span> 聊天 32%</span><span>● 语音 22%</span></div>''')
    pay = (f'<div style="position: absolute; left: 20px; right: 20px; bottom: 26px; display: flex; align-items: center; justify-content: center; gap: 4px; '
           f'padding: 12px 0; border-radius: 12px; background: #fff; color: #000; font-size: 14px; font-weight: 600">用 Apple Pay 支付 ¥68</div>')
    return phone('充值', f'<div style="display: flex; gap: 8px">{cells}</div>' + auto + use + pay,
                 back=True, tabs=False, back_label='伊芙')


def lock_screen():
    wall = 'radial-gradient(ellipse 90% 60% at 50% 20%, #2B3442, #0B0D12 70%)'
    clock = f'''<div style="text-align: center; margin-top: 4px"><div style="font-size: 13px; font-weight: 600; color: rgba(255,255,255,.75)">10月27日 星期二</div>
<div style="{NUM}; font-size: 72px; font-weight: 700; line-height: 1; margin-top: 2px; color: rgba(255,255,255,.92)">9:41</div></div>'''
    note = f'''<div style="margin-top: 120px; border-radius: 18px; background: rgba(40,44,52,.72); backdrop-filter: blur(20px); padding: 11px 12px">
<div style="display: flex; align-items: center; gap: 8px">
<img src="../assets/app-icon/icon_60.png" alt="伊芙图标" style="width: 22px; height: 22px; border-radius: 5px">
<div style="flex: 1; font-size: 12.5px; font-weight: 600">伊芙</div>{small('现在', SUB, 10.5)}</div>
<div style="font-size: 12.5px; line-height: 1.45; margin-top: 6px">订湖边那家明晚的大床湖景，¥468，确认吗？</div></div>
<div style="display: flex; gap: 8px; margin-top: 8px">
<div style="flex: 1; text-align: center; padding: 10px 0; border-radius: 14px; background: rgba(40,44,52,.72); font-size: 12.5px">不用了</div>
<div style="flex: 1; display: flex; align-items: center; justify-content: center; gap: 6px; padding: 10px 0; border-radius: 14px; background: {AMBER}; color: #000; font-size: 12.5px; font-weight: 600">{ic('faceid', '#000', 15, 2)}确认</div></div>'''
    return phone('', clock + note, tabs=False, big_title=False, bg=wall)


def settings():
    g1 = glass(row('Wi-Fi', 'Lin 的家 5G ›', icon=sq('wifi', BLUE)) + row('智能家居', '5 个 ›', icon=sq('home', ORANGE), last=True), pad='2px 14px')
    g2 = glass(row('声纹与家人', '2 人 ›', icon=sq('people', BLUE)) + row('小事直接办', '≤ 100 元 ›', icon=sq('fp', AMBER))
               + row('隐私', '›', icon=sq('lock', INDIGO), last=True), pad='2px 14px')
    g3 = glass(row('她做过的事', '›', icon=sq('task', INDIGO)) + row('换形象', '小熊 ›', icon=sq('spark', LILAC), last=True), pad='2px 14px')
    note = f'<div style="font-size: 10.5px; line-height: 1.55; color: {MUTED}; padding: 0 14px">这些都可以直接跟伊芙说：「把小事额度改成 200」。</div>'
    return phone('设置', section('设备') + g1 + section('规则') + g2 + g3, back=True, tabs=False, back_label='伊芙')


NOTES_DAILY = [
    ('1 · 配对', '手机靠近，蓝牙找到伊芙；挂坠在底座上，一起配好。'),
    ('2 · 连 Wi-Fi', '伊芙自己联网，不靠手机。挂坠只用蓝牙，省电。'),
    ('3 · 智能家居', '自动发现同一网络里的设备，也能从米家、HomeKit 导入；以后用嘴控制。'),
    ('4 · 基础设置', '声纹、早上叫醒、小事额度、说话多少。都有默认值，可以跳过。'),
]
NOTES_MANAGE = [
    ('首页', '只有三样：她在不在线、余额还剩多少、几个入口。「她做过的事」只是一行入口。'),
    ('充值', '打开 App 最常见的理由。可以设自动充值和每月上限，设好就不用再管。'),
    ('锁屏确认', '在外面要付款时，手机弹一条通知，用面容确认。不用打开 App。'),
    ('设置', '设备、规则、记录和形象，一屏放下。每一项也都能直接跟伊芙说着改。'),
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
    build_page('11 · 手机 App', '设置一次。', '拿到手的十分钟：连上、认识家里的设备、定几条规矩。之后就交给她。',
               [pair(), wifi(), smarthome(), basics()], NOTES_DAILY, 'App · 设置一次', 'P11-AppDaily')
    build_page('11b · 手机 App', '然后，忘了这个 App。', '日常都跟伊芙说。只有充值、改设置、或者在外面确认付款时，才会用到手机。',
               [home(), topup(), lock_screen(), settings()], NOTES_MANAGE, 'App · 很少打开', 'P11b-AppManage')
