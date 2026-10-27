"""生成手机 App 设计两页（第二版）：
P11-AppDaily「设置一次」：靠近开始、登录（全球）、付款（全球）、让她能办事
P11b-AppManage「然后，忘了这个 App」：状态首页、锁屏（小组件 + 实时活动）、设置、查找挂坠

用法：python3 tools/build_app.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_dc import main as build_dc  # noqa: E402
from build_faces import SHELL, header, page  # noqa: E402
from glow_faces import defs as glow_defs  # noqa: E402
from mini_faces import svg_paths  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
# iOS 深色模式系统色；CYAN 是伊芙的品牌强调色（iOS 系统青）。确认琥珀、静音红保持安全色不变。
CYAN, GREEN, AMBER, PINK, RED, LILAC = '#64D2FF', '#30D158', '#FFC233', '#FF3D8B', '#FF4D4D', '#BF5AF2'
BLUE, ORANGE, INDIGO, GRAY = '#0A84FF', '#FF9F0A', '#5E5CE6', '#636366'
TEXT, SUB, MUTED = '#FFFFFF', 'rgba(235,235,245,.6)', 'rgba(235,235,245,.32)'
LINE = 'rgba(255,255,255,.12)'
CARD, CARD2 = 'rgba(255,255,255,.09)', 'rgba(255,255,255,.15)'
# 液态玻璃：半透明 + 背景模糊 + 顶边高光，透出后面跟着伊芙状态变色的环境光
GLASS = ('background: rgba(255,255,255,.09); backdrop-filter: blur(24px) saturate(180%); -webkit-backdrop-filter: blur(24px) saturate(180%); '
         'border: 1px solid rgba(255,255,255,.16); box-shadow: inset 0 1px 0 rgba(255,255,255,.28), 0 8px 24px rgba(0,0,0,.18)')
# 环境光：平时暖色；有事等你偏琥珀；夜里偏深蓝
AMBIENT = {'warm': ('#6C5A48', '#2A2420'), 'amber': ('#8A5A18', '#2E2010'), 'night': ('#2E3A66', '#141A2E')}


def ambient(state='warm'):
    a, b = AMBIENT[state]
    return f'radial-gradient(ellipse 80% 50% at 50% 28%, {a}, {b} 55%, #0E0E10 100%)'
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
        'card': '<rect x="3.5" y="6" width="17" height="12" rx="2.5"/><path d="M3.5 10h17M7 14.5h3"/>',
        'calendar': '<rect x="4" y="5.5" width="16" height="14.5" rx="2.5"/><path d="M4 10h16M8.5 3.5v4M15.5 3.5v4"/>',
        'mail': '<rect x="3.5" y="6" width="17" height="12.5" rx="2.5"/><path d="M4 7l8 6 8-6"/>',
        'bell': '<path d="M6.5 16.5V11a5.5 5.5 0 0 1 11 0v5.5l1.5 1.5H5zM10 20.5h4"/>',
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


def phone(title, body, *, back=False, tabs=True, active=0, big_title=True, right='', back_label='', bg=None, light=False, glow=True):
    tab_html = ''
    if tabs:
        items = [('eve', '伊芙'), ('task', '任务'), ('memory', '记忆'), ('me', '我的')]
        tab_html = ('<div style="position: absolute; left: 0; right: 0; bottom: 0; height: 64px; padding: 6px 0 20px; box-sizing: border-box; '
                    'background: rgba(22,22,24,.82); backdrop-filter: saturate(180%) blur(20px); border-top: .5px solid rgba(84,84,88,.6); display: flex">'
                    + ''.join(f'<div style="flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: flex-start; gap: 2px; font-size: 9.5px; font-weight: 500; color: {CYAN if i == active else "#8E8E93"}">'
                              f'{ic(n, CYAN if i == active else "#8E8E93", 22, 1.8)}{t}</div>' for i, (n, t) in enumerate(items)) + '</div>')
    ink = '#000' if light else '#fff'
    bg = bg or ambient()
    halo = ('<img src="../assets/hero/front.png" alt="" style="position: absolute; z-index: -1; left: -70px; top: 30px; width: 420px; filter: blur(50px) saturate(1.4); opacity: .45">'
            if glow and not light else '')
    indicator = f'<div style="position: absolute; left: 50%; bottom: 7px; width: 96px; height: 4px; margin-left: -48px; border-radius: 2px; background: {ink}"></div>'
    status = STATUS.replace('#fff', ink).replace('rgba(255,255,255,.4)', 'rgba(0,0,0,.35)' if light else 'rgba(255,255,255,.4)')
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
<div style="position: relative; width: 100%; height: 100%; border-radius: 40px; overflow: hidden; isolation: isolate; background: {bg}; {FONT}; color: {"#1D1D1F" if light else TEXT}">
<div style="position: relative; z-index: 2; height: 40px; display: flex; justify-content: space-between; align-items: center; padding: 2px 24px 0 30px; font-size: 13px; font-weight: 600"><span>9:41</span>{status}</div>
<div style="position: absolute; z-index: 3; left: 50%; top: 9px; width: 80px; height: 23px; margin-left: -40px; border-radius: 12px; background: #000; box-shadow: 0 0 0 .5px #111"></div>
{halo}{nav}{big}
<div style="padding: 10px 12px 72px; display: flex; flex-direction: column; gap: 10px">{body}</div>
{tab_html}{indicator}
</div></div></div>'''


def glass(inner, pad='12px 14px', extra='', radius=20):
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
    style = (f'{GLASS}; color: #fff;' if ghost else
             f'background: {color}; color: #000; box-shadow: inset 0 1px 0 rgba(255,255,255,.45), 0 6px 18px {color}55;')
    return f'<div style="flex: 1; display: flex; align-items: center; justify-content: center; gap: 6px; font-size: 13.5px; font-weight: 600; padding: 12px 0; border-radius: 24px; box-sizing: border-box; {style}">{icon}{t}</div>'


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


# ---------- P11：设置一次（拿到手的几分钟，只做手机才能做的事） ----------

def onboard(step, title, desc, body, cta, foot='', cta_btn=True):
    dots = ''.join(f'<span style="width: {16 if i == step else 6}px; height: 6px; border-radius: 3px; background: {"#fff" if i == step else "rgba(255,255,255,.28)"}"></span>' for i in range(4))
    f = f'<div style="text-align: center; font-size: 11px; color: {SUB}; margin-top: 10px">{foot}</div>' if foot else ''
    return phone('', f'''<div style="display: flex; justify-content: center; gap: 5px; margin-top: 2px">{dots}</div>
<div style="text-align: center; margin-top: 6px"><div style="font-size: 22px; font-weight: 700; letter-spacing: -.01em">{title}</div>
<div style="font-size: 12.5px; line-height: 1.55; color: {SUB}; margin-top: 6px; padding: 0 8px">{desc}</div></div>
{body}
<div style="position: absolute; left: 20px; right: 20px; bottom: 26px">{button(cta, BLUE).replace('color: #000', 'color: #fff') if cta_btn else ''}{f}</div>''',
                 tabs=False, big_title=False)


def start():
    vis = f'''<div style="position: relative; height: 200px; display: flex; align-items: center; justify-content: center">
<div style="position: absolute; width: 190px; height: 190px; border-radius: 50%; border: 1px solid rgba(100,210,255,.10)"></div>
<div style="position: absolute; width: 145px; height: 145px; border-radius: 50%; border: 1px solid rgba(100,210,255,.18)"></div>
<img src="../assets/hero/front.png" alt="伊芙" style="width: 118px; position: relative"></div>'''
    found = glass(row('伊芙 · 挂坠', ic('check', GREEN, 18, 2.4), sub='已找到，一起配对', icon=pendant_icon('calm', 26, CYAN))
                  + row('Lin 的家 5G', '换 ›', sub='沿用手机的网络，免输密码', icon=sq('wifi', BLUE), last=True), pad='2px 14px')
    return onboard(0, '靠近，就开始', '手机靠近伊芙，配对和联网一步完成。', vis + found, '连接')


APPLE = ('<svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true"><path fill="currentColor" d="M16.4 12.6c0-2.4 2-3.5 2-3.6-1.1-1.6-2.8-1.8-3.4-1.8-1.4-.1-2.8.9-3.5.9s-1.9-.9-3.1-.8C6.8 7.3 5.3 8.2 4.5 9.7c-1.7 2.9-.4 7.2 1.2 9.5.8 1.1 1.7 2.4 2.9 2.3 1.2 0 1.6-.7 3-.7s1.8.7 3 .7c1.3 0 2.1-1.1 2.8-2.3.9-1.3 1.3-2.6 1.3-2.6s-2.4-1-2.3-4zM14.2 5.6c.6-.8 1.1-1.9 1-3-1 0-2.1.7-2.8 1.4-.6.7-1.1 1.8-1 2.9 1 .1 2.1-.6 2.8-1.3z"></path></svg>')


def auth_btn(label, bg, fg, logo='', border=''):
    bg = GLASS if bg == CARD2 else f'background: {bg}'
    return (f'<div style="display: flex; align-items: center; justify-content: center; gap: 8px; padding: 10px 0; border-radius: 22px; {bg}; color: {fg}; '
            f'font-size: 13px; font-weight: 600; {border}">{logo}{label}</div>')


def login():
    icon = f'<div style="display: flex; justify-content: center; margin: 6px 0 4px"><img src="../assets/app-icon/icon_120.png" alt="伊芙图标" style="width: 62px; height: 62px; border-radius: 14px"></div>'
    g = '<span style="font-family: Arial, sans-serif; font-weight: 700; font-size: 15px; background: conic-gradient(#EA4335 0 25%, #FBBC05 0 45%, #34A853 0 70%, #4285F4 0); -webkit-background-clip: text; background-clip: text; color: transparent">G</span>'
    wx = f'<span style="display: inline-flex; width: 16px; height: 16px; border-radius: 4px; background: #fff; color: #07C160; font-size: 10px; align-items: center; justify-content: center; font-weight: 800">微</span>'
    btns = (auth_btn('通过 Apple 继续', '#fff', '#000', APPLE) + auth_btn('通过 Google 继续', CARD2, '#fff', g)
            + auth_btn('通过微信继续', '#07C160', '#fff', wx)
            + f'<div style="display: flex; gap: 8px">{auth_btn("手机号", CARD2, "#fff").replace("display: flex", "flex: 1; display: flex")}{auth_btn("邮箱", CARD2, "#fff").replace("display: flex", "flex: 1; display: flex")}</div>')
    more = f'<div style="text-align: center; font-size: 10.5px; color: {SUB}">更多：Facebook · LINE · Kakao · X</div>'
    region = glass(row('地区', '中国大陆 ›', sub='常用的排在前面', icon=sq('pin', GREEN), last=True), pad='2px 14px')
    return onboard(1, '登录伊芙', '全球通用一个账号。换手机、换地区，伊芙都还是她。',
                   icon + f'<div style="display: flex; flex-direction: column; gap: 7px">{btns}</div>' + more + region, '', '继续即表示同意《用户协议》和《隐私政策》', cta_btn=False)


def payment():
    methods = [('Apple Pay', '#fff', True), ('Google Pay', '#fff', False), ('银行卡', 'Visa · Master · 银联', False),
               ('PayPal', '#fff', False), ('支付宝', '#fff', False), ('微信支付', '#fff', False)]
    tiles = ''.join(f'''<div style="padding: 10px 6px; border-radius: 16px; {GLASS}; text-align: center; {"border-color: " + BLUE + "; box-shadow: inset 0 0 0 1px " + BLUE if sel else ""}">
<div style="font-size: 12px; font-weight: 600">{n}</div>{small(sub if sub != "#fff" else "", MUTED, 9)}</div>''' for n, sub, sel in methods)
    grid = f'<div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 7px">{tiles}</div>'
    local = f'<div style="text-align: center; font-size: 10.5px; color: {SUB}">还支持 iDEAL、PayPay、UPI、Pix 等</div>'
    rules = glass(row('自动充值', toggle(True), sub='余额低于 10 时自动充 30', icon=sq('spark', GREEN))
                  + row('每月最多花', '80 ›', sub='到了就停下来问你', icon=sq('lock', GRAY), last=True), pad='2px 14px')
    return onboard(2, '选一种付款方式', '用来充值，也用来替你下单。按你所在地区的货币结算。', grid + local + rules, '继续', '大额付款永远要你确认')


def connect():
    home_card = glass(f'''<div style="display: flex; align-items: center; gap: 11px">{sq('home', ORANGE)}
<div style="flex: 1"><div style="font-size: 13px">智能家居</div>{small('找到 5 个设备', SUB, 10.5)}</div>{toggle(True)}</div>''', pad='11px 14px')
    svc = [('calendar', '日历', '排日程、提醒', True, '#FF453A'), ('mail', '邮箱', '读信、替你回信', True, BLUE),
           ('pin', '出行', '订酒店、打车、买票', True, GREEN), ('bag', '外卖', '点餐、叫跑腿', False, ORANGE)]
    rows = ''.join(row(n, toggle(on), sub=d, icon=sq(k, c), last=(i == len(svc) - 1)) for i, (k, n, d, on, c) in enumerate(svc))
    return onboard(3, '让她能替你办事', '连上的越多，她能做的越多。每一个都能随时断开。',
                   home_card + section('你的账号') + glass(rows, pad='2px 14px'), '去找伊芙', '声纹、叫醒、说话习惯，伊芙会当面跟你聊')


# ---------- P11b：之后，很少打开 ----------

def capsule_bar(active=0):
    items = ('伊芙', '充值', '设置')
    tabs = ''.join(f'<span style="padding: 8px 18px; border-radius: 20px; font-size: 12.5px; {"background: rgba(255,255,255,.22); font-weight: 600" if i == active else "color: rgba(255,255,255,.75)"}">{t}</span>'
                   for i, t in enumerate(items))
    return f'<div style="position: absolute; left: 50%; bottom: 22px; transform: translateX(-50%); display: flex; gap: 4px; padding: 5px; border-radius: 26px; white-space: nowrap; {GLASS}">{tabs}</div>'


def stat_cards(pendant_val='64%', pendant_sub='在你身上', pendant_color=None):
    cards = [('余额', '¥41.60', '自动充值已开', None), ('挂坠', pendant_val, pendant_sub, pendant_color)]
    return '<div style="display: flex; gap: 8px">' + ''.join(
        f'<div style="flex: 1; border-radius: 22px; padding: 12px 14px; {GLASS}"><div style="font-size: 10.5px; color: rgba(255,255,255,.7)">{k}</div>'
        f'<div style="{NUM}; font-size: 20px; {"color: " + c if c else ""}">{v}</div><div style="font-size: 10px; color: rgba(255,255,255,.6)">{d}</div></div>'
        for k, v, d, c in cards) + '</div>'


def home():
    hero = f'''<div style="display: flex; justify-content: center; margin-top: -4px"><img src="../assets/hero/front.png" alt="伊芙" style="width: 150px; filter: drop-shadow(0 20px 30px rgba(0,0,0,.5))"></div>
<div style="text-align: center"><div style="font-size: 22px; font-weight: 700">一切正常</div><div style="font-size: 11.5px; color: rgba(255,255,255,.7); margin-top: 2px">伊芙在客厅 · 没有需要你做的事</div></div>'''
    links = glass(row('智能家居', '5 个 ›', right_color='rgba(255,255,255,.6)') + row('她做过的事', '›', right_color='rgba(255,255,255,.6)', last=True), pad='2px 14px', radius=22)
    return phone('', hero + stat_cards() + links + capsule_bar(0), tabs=False, big_title=False)


def home_alert():
    banner = glass(f'''<div style="display: flex; gap: 10px; align-items: center">
<span style="width: 34px; height: 34px; border-radius: 17px; background: {AMBER}; display: flex; align-items: center; justify-content: center; flex: 0 0 34px">{ic('pin', '#000', 18, 2)}</span>
<div style="flex: 1"><div style="font-size: 13px; font-weight: 600">挂坠没跟上你</div><div style="font-size: 10.5px; color: rgba(255,255,255,.7)">最后在公司楼下咖啡店 · 18:42</div></div>
<span style="padding: 6px 12px; border-radius: 16px; background: {AMBER}; color: #000; font-size: 11.5px; font-weight: 600">找一下</span></div>''', pad='10px 12px', radius=24, extra=f'border-color: {AMBER}66')
    hero = f'''<div style="display: flex; justify-content: center"><img src="../assets/hero/front.png" alt="伊芙" style="width: 124px; filter: drop-shadow(0 20px 30px rgba(0,0,0,.5))"></div>
<div style="text-align: center"><div style="font-size: 20px; font-weight: 700">有一件事</div><div style="font-size: 11.5px; color: rgba(255,255,255,.7); margin-top: 2px">伊芙在家，挂坠离开你的手机了</div></div>'''
    return phone('', banner + hero + stat_cards('—', '已断开', AMBER) + capsule_bar(0), tabs=False, big_title=False, bg=ambient('amber'))


def lock_screen():
    wall = 'radial-gradient(ellipse 90% 60% at 50% 20%, #2B3442, #0B0D12 70%)'
    widget = lambda inner: f'<div style="flex: 1; height: 46px; border-radius: 14px; background: rgba(255,255,255,.12); backdrop-filter: blur(20px); display: flex; align-items: center; gap: 8px; padding: 0 10px">{inner}</div>'
    clock = f'''<div style="text-align: center; margin-top: 4px"><div style="font-size: 13px; font-weight: 600; color: rgba(255,255,255,.75)">10月27日 星期二</div>
<div style="{NUM}; font-size: 68px; font-weight: 700; line-height: 1; margin-top: 2px; color: rgba(255,255,255,.92)">9:41</div></div>
<div style="display: flex; gap: 8px; margin-top: 6px">{widget(pendant_icon('calm', 26) + '<div><div style="font-size: 10px; color: rgba(255,255,255,.7)">挂坠</div><div style="font-size: 13px; font-weight: 600">64%</div></div>')}
{widget('<div><div style="font-size: 10px; color: rgba(255,255,255,.7)">伊芙余额</div><div style="font-size: 13px; font-weight: 600">¥41.60</div></div>')}</div>'''
    live = f'''<div style="margin-top: 70px; border-radius: 20px; background: rgba(20,22,26,.78); backdrop-filter: blur(20px); padding: 12px 13px">
<div style="display: flex; align-items: center; gap: 8px"><img src="../assets/app-icon/icon_60.png" alt="伊芙图标" style="width: 22px; height: 22px; border-radius: 5px">
<div style="flex: 1; font-size: 12px; font-weight: 600">正在订酒店</div>{pill('等你确认', AMBER)}</div>
<div style="display: flex; gap: 3px; margin: 10px 0 8px">{''.join(f'<span style="flex: 1; height: 4px; border-radius: 2px; background: {GREEN if i < 3 else AMBER if i == 3 else "#3A3A3C"}"></span>' for i in range(5))}</div>
<div style="font-size: 12.5px; line-height: 1.45">湖边那家 · 明晚大床湖景 · <b>¥468</b></div>
<div style="display: flex; gap: 8px; margin-top: 10px">
<div style="flex: 1; text-align: center; padding: 9px 0; border-radius: 12px; background: rgba(255,255,255,.12); font-size: 12.5px">不用了</div>
<div style="flex: 1; display: flex; align-items: center; justify-content: center; gap: 6px; padding: 9px 0; border-radius: 12px; background: {AMBER}; color: #000; font-size: 12.5px; font-weight: 600">{ic('faceid', '#000', 15, 2)}确认</div></div></div>'''
    return phone('', clock + live, tabs=False, big_title=False, bg=wall, glow=False)


def settings():
    g1 = glass(row('Wi-Fi', 'Lin 的家 5G ›', icon=sq('wifi', BLUE)) + row('智能家居', '5 个 ›', icon=sq('home', ORANGE))
               + row('查找挂坠', '›', icon=sq('pin', GREEN), last=True), pad='2px 14px')
    g2 = glass(row('已连接的账号', '4 个 ›', icon=sq('link', BLUE)) + row('余额与充值', '¥41.60 ›', icon=sq('card', GREEN))
               + row('家人', '2 人 ›', icon=sq('people', ORANGE), last=True), pad='2px 14px')
    g3 = glass(row('付款与额度', '≤ 100 元 ›', icon=sq('fp', AMBER)) + row('隐私', '›', icon=sq('lock', INDIGO))
               + row('她做过的事', '›', icon=sq('task', GRAY), last=True), pad='2px 14px')
    return phone('设置', g1 + g2 + g3, back=True, tabs=False, back_label='伊芙')


def find_pendant():
    roads = ''.join(f'<path d="{d}" stroke="#2A2D33" stroke-width="{w}" fill="none" stroke-linecap="round"></path>' for d, w in
                    (('M-10 70 L300 40', 10), ('M60 -10 L110 320', 8), ('M-10 190 L300 230', 6), ('M190 -10 L230 320', 6), ('M-10 280 L300 260', 4)))
    mp = f'''<div style="position: relative; height: 270px; border-radius: 16px; overflow: hidden; background: #15171B">
<svg viewBox="0 0 280 300" width="100%" height="100%" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
{roads}
<circle cx="150" cy="135" r="34" fill="rgba(100,210,255,.12)"></circle><circle cx="150" cy="135" r="34" fill="none" stroke="rgba(100,210,255,.35)"></circle></svg>
<div style="position: absolute; left: 50%; top: 45%; transform: translate(-50%, -50%); padding: 3px; border-radius: 50%; background: #fff; box-shadow: 0 4px 14px rgba(0,0,0,.5)">{pendant_icon(None, 34)}</div></div>'''
    info = glass(f'''<div style="font-size: 14px; font-weight: 600">挂坠</div>{small('最后出现在 · 公司楼下咖啡店 · 18:42', SUB, 11)}{small('那时离你的手机 2 米，之后断开了', MUTED, 10.5)}
<div style="display: flex; gap: 8px; margin-top: 10px">{button('播放声音', ghost=True)}{button('导航过去', BLUE).replace('color: #000', 'color: #fff')}</div>''', pad='12px 14px')
    rule = glass(row('离开手机时提醒我', toggle(True), icon=sq('bell', RED), last=True), pad='2px 14px')
    return phone('查找挂坠', mp + info + rule, back=True, tabs=False, back_label='设置', big_title=False)


NOTES_DAILY = [
    ('1 · 靠近，就开始', '配对和联网合成一步：自动带上手机当前的 Wi-Fi，不用输密码；挂坠一起配好。'),
    ('2 · 登录', 'Apple、Google、微信、手机号、邮箱，以及各地常用账号；按地区把常用的排在前面。全球一个账号。'),
    ('3 · 付款', 'Apple Pay、Google Pay、银行卡、PayPal、支付宝、微信支付及各地本地方式；按当地货币结算。默认开自动充值和月上限。'),
    ('4 · 让她能办事', '接管智能家居，授权日历、邮箱、出行、外卖。系统权限等用到时再问；声纹等个人设置由伊芙当面聊。'),
]
NOTES_MANAGE = [
    ('首页 · 平时', '只有一句「一切正常」。背景是暖色环境光，玻璃透出它；底部一条悬浮的玻璃按钮。'),
    ('首页 · 有事', '有事时环境光变琥珀，最上面浮出一条提示，点一下直接处理。'),
    ('锁屏', '小组件看余额和电量；任务进度用实时活动，付款在锁屏上面容确认。'),
    ('设置', '设备、账号、规则三组。每一项也能直接跟伊芙说着改。'),
    ('查找挂坠', '看最后在哪、让它响一声；离开手机时主动提醒。'),
]


def build_page(num, title, desc, screens, notes, html_title, name):
    z = 1 if len(screens) <= 4 else .88
    cols = ''.join(f'''<div style="display: flex; flex-direction: column; align-items: center; gap: 16px"><div style="zoom: {z}">{s}</div>
<div style="width: {290 * z:.0f}px"><div style="font-size: 15px; font-weight: 500; color: #F5F5F7">{t}</div><div style="font-size: 12.5px; font-weight: 300; line-height: 1.65; color: {SUB}; margin-top: 4px">{d}</div></div></div>'''
                   for s, (t, d) in zip(screens, notes))
    body = (SHELL.format(gap=10).replace('background: #0B0E14', 'background: radial-gradient(ellipse 70% 55% at 50% 45%, #15161A, #000 72%)')
            + f'<svg aria-hidden="true" width="0" height="0" style="position: absolute"><defs>{glow_defs()}\n{EXTRA_DEFS}</defs></svg>\n'
            + header(num, title, desc, 600)
            + f'<div style="display: flex; justify-content: space-between; margin-top: 6px">{cols}</div>\n</div>\n')
    (ROOT / 'static-html' / f'{name}.html').write_text(page(html_title, body), encoding='utf-8')
    build_dc([name])


if __name__ == '__main__':
    build_page('11 · 手机 App', '设置一次。', 'App 只做手机才能做的事：联网、登录、付款、授权。剩下的，伊芙当面跟你聊。',
               [start(), login(), payment(), connect()], NOTES_DAILY, 'App · 设置一次', 'P11-AppDaily')
    build_page('11b · 手机 App', '然后，忘了这个 App。', '日常都跟伊芙说。要你点头的事出现在锁屏上，App 只剩改设置和找挂坠。',
               [home(), home_alert(), lock_screen(), settings(), find_pendant()], NOTES_MANAGE, 'App · 很少打开', 'P11b-AppManage')
