"""生成 App 图标与启动页工作页 static-html/X6-AppIcon.html：大眼睛占满整个脸，缩到图标也认得出。

用法：python3 tools/build_app_icon.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_faces import SHELL, header, page  # noqa: E402
from glow_faces import C, render_layers  # noqa: E402
from avatar_skins import SKINS, avatar_defs, plush_avatar  # noqa: E402
from build_skins import DEFS as UNIT_DEFS, unit  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
DY = 15.5 - 11.8                     # 眼睛中心挪到正中


def face(name, pitch, cell, color=None, glow=True):
    col = color or C.get(name, C['calm'])
    layers = render_layers(name, pitch=pitch, size=cell)
    eyes = ''.join(f'<path d="{d}" fill="{col}" opacity="{op:.2f}"></path>' for op, d in layers)
    g = f'<g filter="url(#ig)" opacity=".85">{eyes}</g>' if glow else ''
    return f'<g transform="translate(0 {DY * pitch:.1f})">{g}{eyes}</g>'


def icon(size, name='calm', radius=0.225):
    """桌面图标：黑底圆角方块里放整台伊芙（球 + 暖白底座，不套头套）。"""
    r = 100 * radius
    k = 118 / 430                          # 球占满宽度，上方留出呼吸空间，底座露上半截、被下沿切掉
    u = unit(f'i{size}{name}', '#F3EEE6', '#B9B2A6', size=118, face=name)
    u = u.replace('<svg ', f'<svg x="{-215 * k:.1f}" y="{9 - 235 * k:.1f}" ', 1)
    return f'''<svg viewBox="-50 -50 100 100" width="{size}" height="{size}" role="img" aria-label="伊芙 App 图标">
<defs><clipPath id="ic{size}{name}"><rect x="-50" y="-50" width="100" height="100" rx="{r}"></rect></clipPath></defs>
<g clip-path="url(#ic{size}{name})">
<rect x="-50" y="-50" width="100" height="100" fill="url(#ibg)"></rect>
<circle cy="9" r="50" fill="url(#ihalo)"></circle>
{u}
</g>
<rect x="-49.6" y="-49.6" width="99.2" height="99.2" rx="{r}" fill="none" stroke="#fff" stroke-opacity=".08" stroke-width=".8"></rect>
</svg>'''


def splash():
    """启动封面：棚拍风格。顶光打在整台伊芙上，桌面上有淡淡的倒影，文字收小。不套头套。"""
    hero = unit('splash', '#F3EEE6', '#B9B2A6', size=230)
    refl = unit('splashr', '#F3EEE6', '#B9B2A6', size=230)
    top = 132
    floor = top + (164 + 235) / 440 * 235          # 底脚落地的位置
    return f'''<div style="width: 300px; height: 620px; border-radius: 42px; background: #05070A; padding: 9px; box-sizing: border-box; box-shadow: 0 0 0 1.5px #2A3345, 0 30px 60px rgba(0,0,0,.5)">
<div style="position: relative; width: 100%; height: 100%; border-radius: 34px; overflow: hidden; background: #000">
<div style="position: absolute; left: 50%; top: -60px; width: 340px; height: 460px; margin-left: -170px; background: radial-gradient(ellipse 48% 55% at 50% 38%, rgba(200,222,245,.16), rgba(200,222,245,0) 72%)"></div>
<div style="position: absolute; left: 50%; top: {floor - 22:.0f}px; width: 260px; height: 44px; margin-left: -130px; border-radius: 50%; background: radial-gradient(ellipse at center, rgba(127,232,255,.30), rgba(127,232,255,0) 70%)"></div>
<div style="position: absolute; left: 26px; top: {floor:.0f}px; transform: scaleY(-1); transform-origin: 50% 0; opacity: .10; -webkit-mask-image: linear-gradient(0deg, transparent 62%, #000); mask-image: linear-gradient(0deg, transparent 62%, #000)">{refl}</div>
<div style="position: absolute; left: 26px; top: {top - (floor - top) * 0 :.0f}px; margin-top: {-(floor - top) + 213:.0f}px">{hero}</div>
<div style="position: absolute; left: 0; right: 0; top: 64px; text-align: center; font-family: 'Noto Sans SC', system-ui, sans-serif">
<div style="font-size: 12px; letter-spacing: .5em; color: #8E9AAF; padding-left: .5em">IF</div></div>
<div style="position: absolute; left: 0; right: 0; bottom: 78px; text-align: center; font-family: 'Noto Sans SC', system-ui, sans-serif">
<div style="font-size: 26px; font-weight: 300; letter-spacing: .32em; padding-left: .32em; color: #F5F5F7">伊芙</div>
<div style="width: 22px; height: 1px; background: #3A4252; margin: 14px auto 12px"></div>
<div style="font-size: 11px; font-weight: 300; color: #8E9AAF; letter-spacing: .3em; padding-left: .3em">一个代理　两个身体</div></div>
</div></div>'''


DEFS = '''<radialGradient id="ibg" cx="50%" cy="38%" r="75%"><stop offset="0" stop-color="#141A24"></stop><stop offset=".6" stop-color="#05070A"></stop><stop offset="1" stop-color="#000"></stop></radialGradient>
<radialGradient id="ihalo" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#7FE8FF" stop-opacity=".22"></stop><stop offset="1" stop-color="#7FE8FF" stop-opacity="0"></stop></radialGradient>
<filter id="ig" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="2.4"></feGaussianBlur></filter>
'''


def build():
    sizes = ''.join(f'<div style="display: flex; flex-direction: column; align-items: center; gap: 8px">{icon(s)}<div style="font-size: 12px; color: #8E9AAF">{s} px</div></div>' for s in (140, 96, 60, 40))
    moods = ''.join(f'<div style="display: flex; flex-direction: column; align-items: center; gap: 8px">{icon(76, n)}<div style="font-size: 12px; color: #8E9AAF">{t}</div></div>'
                    for n, t in (('calm', '平时'), ('happy', '有好消息'), ('confirm', '有事等你确认'), ('sleepy', '夜里')))
    skins = ''.join(f'<div style="display: flex; flex-direction: column; align-items: center; gap: 4px">{plush_avatar(k, "happy" if k in ("bear", "bunny") else "calm", 132, "x" + k)}<div style="font-size: 12px; color: #B7C1D1">{v[0]}</div></div>' for k, v in list(SKINS.items())[:6])
    home = '''<div style="position: relative; width: 300px; height: 210px; border-radius: 28px; overflow: hidden; background: linear-gradient(160deg,#3B4A63,#1C2333 60%,#11151E)">
<div style="position: absolute; inset: 22px; display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px 10px">''' + ''.join(
        (f'<div style="display: flex; flex-direction: column; align-items: center; gap: 4px">{icon(52)}<span style="font-size: 10px; color: #fff">伊芙</span></div>' if i == 5 else
         f'<div style="display: flex; flex-direction: column; align-items: center; gap: 4px"><div style="width: 52px; height: 52px; border-radius: 12px; background: rgba(255,255,255,{.10 + (i % 3) * .05})"></div><span style="font-size: 10px; color: rgba(255,255,255,.6)">App</span></div>')
        for i in range(8)) + '</div></div>'
    body = (SHELL.format(gap=20)
            + f'<svg aria-hidden="true" width="0" height="0" style="position: absolute"><defs>{DEFS}{UNIT_DEFS}{avatar_defs()}</defs></svg>\n'
            + header('工作页 · App 图标', '桌面上也是一整台伊芙', '桌面图标和启动封面都是伊芙本来的样子：图标里球撑满画面、底座露上半截；封面是棚拍风格的整台伊芙。毛绒头套只用在 App 里的头像上。', 600)
            + f'''<div style="display: flex; gap: 48px; flex: 1; min-height: 0; align-items: center">
{splash()}
<div style="flex: 1; display: flex; flex-direction: column; gap: 18px">
<div><div style="font-size: 15px; color: #8E9AAF; margin-bottom: 12px">图标尺寸</div><div style="display: flex; gap: 28px; align-items: flex-end">{sizes}</div></div>
<div style="display: flex; gap: 40px; align-items: flex-start">
<div><div style="font-size: 15px; color: #8E9AAF; margin-bottom: 12px">图标跟着状态变（支持的系统上）</div><div style="display: flex; gap: 22px">{moods}</div></div>
<div><div style="font-size: 15px; color: #8E9AAF; margin-bottom: 12px">放在手机桌面上</div>{home}</div>
</div>
<div><div style="font-size: 15px; color: #8E9AAF; margin-bottom: 10px">App 里的形象皮套 · 脸不变，套一层毛绒玩偶头套（只在 App 里，实体不带）· 共 13 款，见工作页 X8</div><div style="display: flex; gap: 22px">{skins}</div></div>
</div></div>
</div>
''')
    (ROOT / 'static-html' / 'X6-AppIcon.html').write_text(page('App 图标与启动页', body), encoding='utf-8')
    print('built X6-AppIcon')


if __name__ == '__main__':
    build()
