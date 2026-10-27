"""生成「换衣服」配件概念页 static-html/X7-Skins.html：底座套、头顶小配件、挂坠圈。脸不换，换的是穿的。

用法：python3 tools/build_skins.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_base_options import P, body_path  # noqa: E402
from build_faces import SHELL, header, page  # noqa: E402
from glow_faces import C, render_layers  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
CZ, TOP_R, C1, C2, BOTTOM, FOOT, OPENING = 8.2, 8.3, (8.75, 4.3), (7.7, 1.6), (6.0, 0.7), (5.0, 0.7), 7.9

# 底座套：名字, 材质, 主色, 暗色, 纹理
SLEEVES = [
    ('原装', '暖白陶瓷质感', '#F3EEE6', '#B9B2A6', None),
    ('雾蓝', '亲肤硅胶', '#A9C3D9', '#6E8AA3', None),
    ('燕麦', '针织', '#D9C9AE', '#9C8A6E', 'knit'),
    ('焦糖', '皮革', '#B4733F', '#6E3F1C', 'stitch'),
    ('樱粉', '亲肤硅胶', '#F2C6CF', '#C08A96', None),
    ('冬日', '毛呢 · 季节款', '#2F4A3E', '#17271F', 'knit'),
]
TOPPERS = [('猫耳', 'ears'), ('小毛线帽', 'beanie'), ('小天线', 'antenna'), ('小叶芽', 'sprout')]
RINGS = [('#F3EEE6', '原装'), ('#A9C3D9', '雾蓝'), ('#D9C9AE', '燕麦'), ('#B4733F', '焦糖'), ('#F2C6CF', '樱粉'), ('#2F4A3E', '冬日')]


def eyes(face='calm', color=None):
    col = color or C.get(face, C['calm'])
    layers = render_layers(face)
    return (f'<g filter="url(#sg)" opacity=".7">' + ''.join(f'<path d="{d}" fill="{col}" opacity="{op:.2f}"></path>' for op, d in layers)
            + '</g>' + ''.join(f'<path d="{d}" fill="{col}" opacity="{op:.2f}"></path>' for op, d in layers))


def texture(kind, uid):
    if kind == 'knit':
        return (f'<pattern id="tx{uid}" width="12" height="10" patternUnits="userSpaceOnUse">'
                '<path d="M0 0l6 8 6-8" fill="none" stroke="#000" stroke-opacity=".16" stroke-width="2"></path></pattern>')
    if kind == 'stitch':
        return f'<pattern id="tx{uid}" width="10" height="10" patternUnits="userSpaceOnUse"><rect width="10" height="10" fill="#000" opacity=".04"></rect></pattern>'
    return ''


def topper(kind):
    if kind == 'ears':
        return ('<path d="M-118 -96L-104 -168L-58 -138Z" fill="#2B2F38" stroke="#4A5160" stroke-width="2"></path><path d="M-106 -112L-100 -150L-74 -133Z" fill="#F2C6CF"></path>'
                '<path d="M118 -96L104 -168L58 -138Z" fill="#2B2F38" stroke="#4A5160" stroke-width="2"></path><path d="M106 -112L100 -150L74 -133Z" fill="#F2C6CF"></path>')
    if kind == 'beanie':
        return ('<path d="M-122 -103A160 160 0 0 1 122 -103Q0 -88 -122 -103Z" fill="#C0473A"></path>'
                '<path d="M-126 -100Q0 -82 126 -100L122 -86Q0 -68 -122 -86Z" fill="#E7DCCB"></path>'
                + ''.join(f'<path d="M{x} -150v40" stroke="#000" stroke-opacity=".14" stroke-width="3"></path>' for x in range(-80, 81, 20))
                + '<circle cx="0" cy="-168" r="20" fill="#E7DCCB"></circle>')
    if kind == 'antenna':
        return ('<path d="M0 -160V-205" stroke="#C9CED6" stroke-width="4"></path><circle cx="0" cy="-212" r="10" fill="#7FE8FF"></circle>'
                '<circle cx="0" cy="-212" r="16" fill="#7FE8FF" opacity=".25"></circle><ellipse cx="0" cy="-160" rx="16" ry="5" fill="#C9CED6"></ellipse>')
    if kind == 'sprout':
        return ('<path d="M0 -160C0 -185 4 -195 0 -205" stroke="#5FA35A" stroke-width="5" fill="none"></path>'
                '<path d="M0 -200C-30 -225 -55 -205 -45 -190C-30 -185 -10 -192 0 -200Z" fill="#7CC46F"></path>'
                '<path d="M0 -196C25 -222 52 -206 44 -190C30 -184 10 -190 0 -196Z" fill="#8FD382"></path>')
    return ''


def hood_svg(skin, uid, clip_y):
    """App 里的形象：给封面上的伊芙套毛绒头套（实体不带）。头套底边藏到底座后面。"""
    if not skin:
        return ''
    from avatar_skins import plush_hood
    defs, g = plush_hood(skin, f'u{uid}', 3.45, 0, -48)
    return (f'<defs>{defs}<clipPath id="hb{uid}"><path d="M-400 -400H400V{clip_y + 6:.1f}H-400Z"></path></clipPath></defs>'
            f'<g clip-path="url(#hb{uid})">{g}</g>')


def unit(uid, main, dark, tex=None, top=None, face='calm', size=210, hood=None):
    ry = TOP_R * 20 * 0.147
    clip_y = (CZ - 6.2) * 20
    fr, fz = FOOT
    tex_fill = f'<path d="{body_path(TOP_R, 6.2, C1, C2, BOTTOM)}" fill="url(#tx{uid})"></path>' if tex else ''
    stitch = (f'<path d="M{P(-TOP_R + 0.35, 5.6)}A{(TOP_R - .35) * 20:.0f} {ry:.0f} 0 0 0 {(TOP_R - .35) * 20:.0f} {(CZ - 5.6) * 20:.0f}" fill="none" stroke="#F2E2C9" stroke-width="1.6" stroke-dasharray="5 4"></path>'
              if tex == 'stitch' else '')
    top = -385 if hood else -235
    h = 205 - top
    return f'''<svg viewBox="-215 {top} 430 {h}" width="{size}" height="{size * h / 430:.0f}" role="img" aria-label="伊芙">
<defs>
<linearGradient id="sl{uid}" x1="0" x2="1"><stop offset="0" stop-color="{dark}"></stop><stop offset=".32" stop-color="{main}"></stop><stop offset=".62" stop-color="{main}"></stop><stop offset="1" stop-color="{dark}"></stop></linearGradient>
<clipPath id="ab{uid}"><path d="M-300 -300H300V{clip_y:.1f}H{OPENING * 20:.1f}A{OPENING * 20:.1f} {OPENING * 20 * 0.147:.1f} 0 0 1 {-OPENING * 20:.1f} {clip_y:.1f}H-300Z"></path></clipPath>
{texture(tex, uid)}
</defs>
<ellipse cx="0" cy="{CZ * 20:.0f}" rx="130" ry="18" fill="#7FE8FF" opacity=".18" filter="url(#ss)"></ellipse>
<rect x="{-fr * 20:.1f}" y="{(CZ - fz) * 20:.1f}" width="{fr * 40:.1f}" height="{fz * 20:.1f}" rx="4" fill="#111318"></rect>
<path d="{body_path(TOP_R, 6.2, C1, C2, BOTTOM)}" fill="url(#sl{uid})"></path>{tex_fill}{stitch}
<ellipse cx="0" cy="{clip_y:.1f}" rx="{TOP_R * 20:.1f}" ry="{ry:.1f}" fill="#E6E0D6"></ellipse>
<ellipse cx="0" cy="{clip_y:.1f}" rx="{OPENING * 20:.1f}" ry="{OPENING * 20 * 0.147:.1f}" fill="#020304"></ellipse>
<g clip-path="url(#ab{uid})"><circle r="160" fill="url(#sshell)"></circle>{eyes(face)}
<ellipse cx="-70" cy="-108" rx="50" ry="18" transform="rotate(-32 -70 -108)" fill="#fff" opacity=".12"></ellipse></g>
{hood_svg(hood, uid, clip_y)}
{topper(top)}
<circle cx="0" cy="106" r="47" fill="{dark}" opacity=".5"></circle>
<circle cx="0" cy="106" r="43" fill="#0E1117"></circle>
<g transform="translate(0 106) scale(.38)"><circle r="100" fill="#F3EEE6"></circle><circle r="80" fill="none" stroke="#3A4252" stroke-width="7"></circle><circle r="74" fill="url(#sdome)"></circle></g>
<ellipse cx="112" cy="78" rx="10" ry="12.5" fill="{dark}" opacity=".5"></ellipse><ellipse cx="112" cy="78" rx="8" ry="10.5" fill="#1A1D22" stroke="#C9CED6" stroke-width="1.2"></ellipse>
</svg>'''


def pendant_ring(color, name):
    return f'''<div style="display: flex; flex-direction: column; align-items: center; gap: 6px">
<svg viewBox="-50 -50 100 100" width="76" height="76" role="img" aria-label="挂坠圈 {name}">
<circle r="45" fill="{color}"></circle><circle r="45" fill="none" stroke="#000" stroke-opacity=".15" stroke-width="1.5"></circle>
<circle r="37" fill="#F3EEE6"></circle><circle r="29" fill="none" stroke="#7FE8FF" stroke-width="2.4"></circle><circle r="27" fill="url(#sdome)"></circle>
</svg><div style="font-size: 12px; color: #B7C1D1">{name}</div></div>'''


DEFS = '''<radialGradient id="sshell" cx="36%" cy="26%" r="78%"><stop offset="0" stop-color="#262B35"></stop><stop offset=".55" stop-color="#0A0C10"></stop><stop offset="1" stop-color="#020203"></stop></radialGradient>
<radialGradient id="sdome" cx="38%" cy="30%" r="75%"><stop offset="0" stop-color="#2E3440"></stop><stop offset=".5" stop-color="#0C0E13"></stop><stop offset="1" stop-color="#020304"></stop></radialGradient>
<filter id="sg" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="6"></feGaussianBlur></filter>
<filter id="ss" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="12"></feGaussianBlur></filter>
'''

RULES = [
    ('脸不换', '屏幕、表情、性格都不变；换的只是「穿的」，每个人的伊芙都能不一样。'),
    ('不挡功能', '底座套给挂坠槽、指纹留开口；上沿停在碗沿下，下沿停在底脚上，不挡状态灯、麦克风、出声孔和待机光。'),
    ('头上不戴东西', '实体的球上先不放任何配件，保证转动和显示；想给伊芙戴帽子、换头套，在 App 里的形象上换。'),
    ('一套一对', '底座套和挂坠圈同色成套；季节款、联名款持续上新，是硬件之外的持续收入。'),
]


def build():
    sleeves = ''.join(f'<div style="display: flex; flex-direction: column; align-items: center; gap: 2px">{unit(i, m, d, t, size=176)}'
                      f'<div style="font-size: 14px; font-weight: 500">{n}</div><div style="font-size: 12px; color: #8E9AAF">{mat}</div></div>'
                      for i, (n, mat, m, d, t) in enumerate(SLEEVES))
    toppers = ''.join(f'<div style="display: flex; flex-direction: column; align-items: center; gap: 2px">{unit(f"t{i}", "#F3EEE6", "#B9B2A6", top=k, face="happy" if i % 2 else "calm", size=150)}'
                      f'<div style="font-size: 13px; color: #B7C1D1">{n}</div></div>' for i, (n, k) in enumerate(TOPPERS))
    rings = ''.join(pendant_ring(c, n) for c, n in RINGS)
    rules = ''.join(f'<div><b style="color: #EEF1F6; font-weight: 500">{t}</b><br>{d}</div>' for t, d in RULES)
    body = (SHELL.format(gap=14)
            + f'<svg aria-hidden="true" width="0" height="0" style="position: absolute"><defs>{DEFS}</defs></svg>\n'
            + header('工作页 · 配件', '脸不换，衣服随你换', '实体只换底座套和挂坠圈，头上不戴东西；毛绒头套这类造型放在 App 里的形象上。', 560)
            + f'<div><div style="font-size: 15px; color: #8E9AAF; margin-bottom: 4px">底座套 · 1–1.5 mm 软套，从上往下套</div><div style="display: flex; justify-content: space-between">{sleeves}</div></div>\n'
            + f'''<div style="display: flex; gap: 48px; align-items: flex-start; margin-top: 10px">
<div><div style="font-size: 15px; color: #8E9AAF; margin-bottom: 8px">挂坠圈 · 和底座套成对</div><div style="display: flex; gap: 12px">{rings}</div></div>
<div style="flex: 1; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px 24px; font-size: 13px; line-height: 1.6; color: #B7C1D1">{rules}</div>
</div>\n</div>\n''')
    (ROOT / 'static-html' / 'X7-Skins.html').write_text(page('配件：换衣服', body), encoding='utf-8')
    print('built X7-Skins')


if __name__ == '__main__':
    build()
