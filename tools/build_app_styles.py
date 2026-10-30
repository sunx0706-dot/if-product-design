"""App 界面风格参考（工作页 X10-AppStyles）：同一个首页做成四种风格，给用户先选方向。

用法：python3 tools/build_app_styles.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_app import EXTRA_DEFS, NUM, ic, phone, pendant_icon  # noqa: E402
from build_dc import main as build_dc  # noqa: E402
from build_faces import SHELL, header, page  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
IMG = '../assets/hero/front.png'
DOT_FONT = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=DotGothic16&amp;display=swap">'
DOT = "font-family: 'DotGothic16', monospace"
SUB = '#A1A9B6'


# ---------- A · 液态玻璃（iOS 26） ----------

def glass_style():
    g = ('background: rgba(255,255,255,.10); backdrop-filter: blur(24px) saturate(180%); -webkit-backdrop-filter: blur(24px) saturate(180%); '
         'border: 1px solid rgba(255,255,255,.22); box-shadow: inset 0 1px 0 rgba(255,255,255,.35), 0 10px 30px rgba(0,0,0,.25)')
    bg = 'radial-gradient(ellipse 80% 50% at 50% 30%, #6C5A48, #2A2420 55%, #121012 100%)'
    blur = f'<img src="{IMG}" alt="" style="position: absolute; left: -60px; top: 40px; width: 400px; filter: blur(40px) saturate(1.4); opacity: .55">'
    body = f'''{blur}<div style="position: relative; display: flex; flex-direction: column; gap: 10px">
<div style="display: flex; justify-content: center; margin-top: -6px"><img src="{IMG}" alt="IF" style="width: 150px; filter: drop-shadow(0 20px 30px rgba(0,0,0,.5))"></div>
<div style="text-align: center"><div style="font-size: 22px; font-weight: 700">一切正常</div><div style="font-size: 11.5px; color: rgba(255,255,255,.7); margin-top: 2px">IF 在客厅 · 没有需要你做的事</div></div>
<div style="display: flex; gap: 8px; margin-top: 6px">
<div style="flex: 1; border-radius: 22px; padding: 12px 14px; {g}"><div style="font-size: 10.5px; color: rgba(255,255,255,.7)">余额</div><div style="{NUM}; font-size: 20px">¥41.60</div><div style="font-size: 10px; color: rgba(255,255,255,.6)">自动充值已开</div></div>
<div style="flex: 1; border-radius: 22px; padding: 12px 14px; {g}"><div style="font-size: 10.5px; color: rgba(255,255,255,.7)">挂坠</div><div style="{NUM}; font-size: 20px">64%</div><div style="font-size: 10px; color: rgba(255,255,255,.6)">在你身上</div></div></div>
<div style="border-radius: 22px; padding: 4px 14px; {g}">
<div style="display: flex; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid rgba(255,255,255,.12); font-size: 13px"><span>智能家居</span><span style="color: rgba(255,255,255,.6)">5 个 ›</span></div>
<div style="display: flex; justify-content: space-between; padding: 10px 0; font-size: 13px"><span>她做过的事</span><span style="color: rgba(255,255,255,.6)">›</span></div></div></div>
<div style="position: absolute; left: 50%; bottom: 22px; transform: translateX(-50%); display: flex; gap: 6px; padding: 5px; border-radius: 26px; white-space: nowrap; {g}">
<span style="padding: 8px 18px; border-radius: 20px; background: rgba(255,255,255,.22); font-size: 12.5px; font-weight: 600">IF</span>
<span style="padding: 8px 18px; font-size: 12.5px; color: rgba(255,255,255,.75)">充值</span><span style="padding: 8px 18px; font-size: 12.5px; color: rgba(255,255,255,.75)">设置</span></div>'''
    return phone('', body, tabs=False, big_title=False, bg=bg)


# ---------- B · 点阵（Nothing 式，呼应球上的像素眼） ----------

def dot_eyes(size=8, gap=3, color='#56DEFF'):
    eye = [(r, c) for r in range(6) for c in range(6) if not ((r in (0, 5)) and (c in (0, 5)))]
    step = size + gap
    w = 6 * step
    dots = ''
    for ox in (0, w + 28):
        dots += ''.join(f'<circle cx="{ox + c * step + size / 2}" cy="{r * step + size / 2}" r="{size / 2}" fill="{color}"></circle>' for r, c in eye)
    return f'<svg viewBox="0 0 {2 * w + 28} {w}" width="{(2 * w + 28) * .9:.0f}" height="{w * .9:.0f}" aria-hidden="true">{dots}</svg>'


def dot_style():
    card = 'border-radius: 22px; border: 1px solid #2A2A2A; background: #0D0D0D'
    lab = f"font-family: 'JetBrains Mono', monospace; font-size: 9.5px; letter-spacing: .14em; color: #8A8A8A"
    grid = 'background-image: radial-gradient(#1C1C1C 1px, transparent 1.2px); background-size: 10px 10px'
    body = f'''<div style="display: flex; justify-content: space-between; align-items: center; padding: 0 4px"><span style="{DOT}; font-size: 20px">IF</span><span style="{lab}">● ONLINE</span></div>
<div style="{card}; {grid}; height: 168px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 16px">
{dot_eyes()}<div style="{DOT}; font-size: 16px; letter-spacing: .08em">一切正常</div></div>
<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px">
<div style="{card}; padding: 12px 14px"><div style="{lab}">BALANCE</div><div style="{DOT}; font-size: 26px; margin-top: 6px">41.60</div><div style="font-size: 10px; color: #8A8A8A">自动充值 · 开</div></div>
<div style="{card}; padding: 12px 14px"><div style="{lab}">PENDANT</div><div style="{DOT}; font-size: 26px; margin-top: 6px">64%</div>
<div style="display: flex; gap: 3px; margin-top: 4px">{''.join(f'<span style="width: 9px; height: 9px; border-radius: 50%; background: {"#fff" if i < 6 else "#2A2A2A"}"></span>' for i in range(10))}</div></div></div>
<div style="{card}; padding: 4px 14px">
<div style="display: flex; justify-content: space-between; padding: 11px 0; border-bottom: 1px dashed #2A2A2A; font-size: 13px"><span>智能家居</span><span style="{DOT}; color: #8A8A8A">05 →</span></div>
<div style="display: flex; justify-content: space-between; padding: 11px 0; border-bottom: 1px dashed #2A2A2A; font-size: 13px"><span>她做过的事</span><span style="{DOT}; color: #8A8A8A">→</span></div>
<div style="display: flex; justify-content: space-between; padding: 11px 0; font-size: 13px"><span>设置</span><span style="{DOT}; color: #8A8A8A">→</span></div></div>'''
    return phone('', body, tabs=False, big_title=False, bg='#000')


# ---------- C · 产品是主角（Tesla / Oura 式） ----------

def product_style():
    bg = 'linear-gradient(180deg, #1B1F26 0%, #0E1014 58%, #000 100%)'
    btn = lambda name, label, color='#fff': (f'<div style="display: flex; flex-direction: column; align-items: center; gap: 6px"><span style="width: 48px; height: 48px; border-radius: 24px; '
                                             f'background: #1C1C1E; display: flex; align-items: center; justify-content: center">{ic(name, color, 21, 1.8)}</span><span style="font-size: 10.5px; color: {SUB}">{label}</span></div>')
    body = f'''<div style="display: flex; justify-content: space-between; align-items: flex-end; padding: 0 6px"><div><div style="font-size: 26px; font-weight: 700">IF</div>
<div style="font-size: 11.5px; color: {SUB}; margin-top: 2px"><span style="color: #30D158">●</span> 在线 · 客厅 · 一切正常</div></div>{ic('gear', SUB, 22)}</div>
<div style="position: relative; height: 230px; display: flex; justify-content: center; align-items: flex-end">
<div style="position: absolute; bottom: 4px; width: 200px; height: 24px; border-radius: 50%; background: radial-gradient(ellipse, rgba(86,222,255,.28), rgba(0,0,0,0) 70%)"></div>
<img src="{IMG}" alt="IF" style="width: 210px; position: relative"></div>
<div style="display: flex; justify-content: space-around; margin-top: 4px">{btn('card', '充值')}{btn('home', '家居')}{btn('task', '记录')}{btn('pin', '挂坠')}</div>
<div style="margin: 6px -12px 0; border-radius: 22px 22px 0 0; background: #1C1C1E; padding: 8px 18px 0; height: 120px">
<div style="width: 36px; height: 4px; border-radius: 2px; background: #3A3A3C; margin: 0 auto 10px"></div>
<div style="display: flex; justify-content: space-between; font-size: 12.5px; padding: 8px 0; border-bottom: .5px solid #3A3A3C"><span>余额</span><span style="{NUM}">¥41.60 · 自动充值</span></div>
<div style="display: flex; justify-content: space-between; font-size: 12.5px; padding: 8px 0"><span>挂坠</span><span style="{NUM}">64% · 在你身上</span></div></div>'''
    return phone('', body, tabs=False, big_title=False, bg=bg)


# ---------- D · 暖白（和暖白底座同色，消费品牌感） ----------

def warm_style():
    card = 'border-radius: 22px; background: #FFFFFF; box-shadow: 0 1px 2px rgba(60,40,20,.06), 0 8px 24px rgba(60,40,20,.06)'
    teal = '#0E7C86'
    body = f'''<div style="padding: 0 6px; display: flex; justify-content: space-between; align-items: center"><div style="font-size: 13px; color: #8A847A">早上好</div>{ic('gear', '#8A847A', 21)}</div>
<div style="position: relative; height: 200px; border-radius: 26px; background: linear-gradient(180deg, #E4DDD2, #EFEAE2); overflow: hidden; display: flex; justify-content: center; align-items: flex-end">
<img src="{IMG}" alt="IF" style="width: 158px; margin-bottom: -6px; filter: drop-shadow(0 18px 20px rgba(60,40,20,.25))">
<div style="position: absolute; left: 14px; top: 12px; padding: 4px 10px; border-radius: 12px; background: rgba(255,255,255,.75); font-size: 11px; color: {teal}">● 一切正常</div></div>
<div style="display: flex; gap: 8px">
<div style="flex: 1; {card}; padding: 12px 14px"><div style="font-size: 10.5px; color: #8A847A">余额</div><div style="{NUM}; font-size: 20px">¥41.60</div><div style="font-size: 10px; color: {teal}">自动充值已开</div></div>
<div style="flex: 1; {card}; padding: 12px 14px; display: flex; gap: 8px; align-items: center">{pendant_icon('calm', 30)}<div><div style="font-size: 10.5px; color: #8A847A">挂坠</div><div style="{NUM}; font-size: 20px">64%</div></div></div></div>
<div style="{card}; padding: 4px 14px">
<div style="display: flex; justify-content: space-between; padding: 11px 0; border-bottom: 1px solid #F0ECE6; font-size: 13px"><span>智能家居</span><span style="color: #A39C91">5 个 ›</span></div>
<div style="display: flex; justify-content: space-between; padding: 11px 0; font-size: 13px"><span>她做过的事</span><span style="color: #A39C91">›</span></div></div>'''
    return phone('', body, tabs=False, big_title=False, bg='#F5F2ED', light=True)


STYLES = [
    (glass_style, 'A · 液态玻璃', '参考 iOS 26：半透明玻璃卡片，底部悬浮按钮。',
     '最新、最「苹果」，和系统融为一体。', '人人都在用，辨识度一般。'),
    (dot_style, 'B · 点阵', '参考 Nothing：黑白、点阵字体，主图是她的像素眼。',
     '和球上的像素灯是一套语言，辨识度最高。', '偏极客，长辈可能觉得冷。'),
    (product_style, 'C · 产品是主角', '参考 Tesla、Oura：大图 + 圆形快捷键 + 上拉面板。',
     '打开就是「我的 IF」，拥有感最强。', '图要跟着状态变，不然像海报。'),
    (warm_style, 'D · 暖白', '和底座同色的暖白，白卡片、柔和阴影。',
     '最亲切，适合家庭和长辈。', '深色模式要另做一套。'),
]


def build():
    cols = ''.join(f'''<div style="display: flex; flex-direction: column; align-items: center; gap: 14px">{fn()}
<div style="width: 290px"><div style="font-size: 16px; font-weight: 500; color: #F5F5F7">{t}</div>
<div style="font-size: 12px; font-weight: 300; line-height: 1.6; color: {SUB}; margin-top: 3px">{d}</div>
<div style="font-size: 12px; line-height: 1.5; color: #34D399; margin-top: 4px">＋ {good}</div><div style="font-size: 12px; line-height: 1.5; color: #FF8A8A; margin-top: 1px">－ {bad}</div></div></div>'''
                   for fn, t, d, good, bad in STYLES)
    body = (SHELL.format(gap=10).replace('background: #0B0E14', 'background: radial-gradient(ellipse 70% 55% at 50% 45%, #15161A, #000 72%)') + DOT_FONT
            + f'<svg aria-hidden="true" width="0" height="0" style="position: absolute"><defs>{EXTRA_DEFS}</defs></svg>\n'
            + header('参考 · App 界面风格', '同一个首页，四种做法', '功能和内容都一样，只换视觉语言。可以选一个，也可以混：比如 C 的结构配 B 的点阵数字。', 560)
            + f'<div style="display: flex; justify-content: space-between; margin-top: 4px">{cols}</div>\n</div>\n')
    (ROOT / 'static-html' / 'X10-AppStyles.html').write_text(page('App 界面风格', body), encoding='utf-8')
    build_dc(['X10-AppStyles'])


if __name__ == '__main__':
    build()
