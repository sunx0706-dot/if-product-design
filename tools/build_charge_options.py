"""生成挂坠充电方式对比页 static-html/X3-ChargeOptions.html（工作页）。底座按 B 方案（收窄 + 悬浮底脚）。

用法：python3 tools/build_charge_options.py
"""
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_base_options import DEFS, P, body_path  # noqa: E402
from build_faces import SHELL, header, page  # noqa: E402
from pixel_faces import render_path  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
CZ = 8.2
CYAN, GREEN = '#56DEFF', '#34D399'
TOP_R, C1, C2, BOTTOM, FOOT = 8.3, (8.75, 4.3), (7.7, 1.6), (6.0, 0.7), (5.0, 0.7)
OPENING = 7.9


def bezier(t):
    pts = [(TOP_R, 6.2), C1, C2, BOTTOM]
    u = 1 - t
    w = (u ** 3, 3 * u * u * t, 3 * u * t * t, t ** 3)
    return tuple(sum(wi * p[k] for wi, p in zip(w, pts)) for k in range(2))


def outer_r(z):
    pts = sorted((bezier(i / 200) for i in range(201)), key=lambda p: p[1])
    for (r0, z0), (r1, z1) in zip(pts, pts[1:]):
        if z0 <= z <= z1:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0 or 1)
    return pts[-1][0]


def unit(face=True, side=False):
    """B 底座 + 球。side=True 画侧面（不画脸）。"""
    ry = TOP_R * 20 * 0.147
    clip_y = (CZ - 6.2) * 20
    fr, fz = FOOT
    calm = render_path('calm')
    parts = [
        f'<ellipse cx="0" cy="{CZ * 20:.0f}" rx="{fr * 26:.0f}" ry="16" fill="{CYAN}" opacity=".22" filter="url(#soft)"></ellipse>',
        f'<rect x="{-fr * 20:.1f}" y="{(CZ - fz) * 20:.1f}" width="{fr * 40:.1f}" height="{fz * 20:.1f}" rx="4" fill="#15181F"></rect>',
        f'<path d="{body_path(TOP_R, 6.2, C1, C2, BOTTOM)}" fill="url(#bowl)"></path>',
        f'<ellipse cx="0" cy="{clip_y:.1f}" rx="{TOP_R * 20:.1f}" ry="{ry:.1f}" fill="url(#rimTop)"></ellipse>',
        f'<ellipse cx="0" cy="{clip_y:.1f}" rx="{OPENING * 20:.1f}" ry="{OPENING * 20 * 0.147:.1f}" fill="#020304"></ellipse>',
    ]
    cid = f'c{"s" if side else "f"}'
    face_svg = '' if side else (f'<path d="{calm}" fill="{CYAN}" filter="url(#glowB)" opacity=".7"></path><path d="{calm}" fill="{CYAN}"></path>')
    parts.append(f'<clipPath id="{cid}"><path d="M-300 -300H300V{clip_y:.1f}H{OPENING * 20:.1f}A{OPENING * 20:.1f} {OPENING * 20 * 0.147:.1f} 0 0 1 {-OPENING * 20:.1f} {clip_y:.1f}H-300Z"></path></clipPath>')
    parts.append(f'<g clip-path="url(#{cid})"><circle r="160" fill="url(#shell)"></circle><circle r="160" fill="url(#dots)"></circle>{face_svg}'
                 '<ellipse cx="-66" cy="-100" rx="62" ry="26" transform="rotate(-30 -66 -100)" fill="#fff" opacity=".07"></ellipse>'
                 '<circle r="160" fill="url(#rimShade)"></circle></g>')
    parts.append(f'<path d="M{P(-TOP_R, 6.2)}A{TOP_R * 20:.1f} {ry:.1f} 0 0 0 {TOP_R * 20:.1f} {clip_y:.1f}" fill="none" stroke="{CYAN}" stroke-opacity=".8" stroke-width="2.5"></path>')
    return ''.join(parts)


def pendant_face(cx, cy, r=45, rx=None, ry=None):
    rx, ry = rx or r, ry or r
    return (f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="url(#pbody)" stroke="#596173" stroke-width="2"></ellipse>'
            f'<ellipse cx="{cx}" cy="{cy}" rx="{rx * .7:.1f}" ry="{ry * .7:.1f}" fill="none" stroke="{GREEN}" stroke-width="4"></ellipse>')


def label(x, y, text, anchor='middle'):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="15" fill="#B7C1D1" font-family="Noto Sans SC, system-ui, sans-serif">{text}</text>'


def opt_back():
    """侧面：挂坠吸在背面外壁。右边是背面。"""
    z0, z1 = 1.5, 5.6
    zc = (z0 + z1) / 2
    tilt = math.degrees(math.atan((outer_r(z1) - outer_r(z0)) / (z1 - z0)))
    x = outer_r(zc) * 20 + 11
    y = (CZ - zc) * 20
    pend = (f'<g transform="translate({x:.1f} {y:.1f}) rotate({-tilt:.1f})">'
            f'<rect x="-11" y="-45" width="22" height="90" rx="9" fill="url(#pbody)" stroke="#596173" stroke-width="1.5"></rect>'
            f'<rect x="9" y="-31" width="3" height="62" rx="1.5" fill="{GREEN}"></rect>'
            f'<path d="M0 -45C-10 -110 40 -150 90 -130" fill="none" stroke="#5A6272" stroke-width="5" stroke-linecap="round"></path></g>')
    return (unit(side=True) + pend
            + label(-200, -150, '← 正面', 'start') + label(205, 205, '背面', 'end'))


def opt_tray():
    """底盘托盘：挂坠平躺在前面的浅圆窝里。"""
    plate = ('<ellipse cx="0" cy="186" rx="236" ry="58" fill="#0E1118"></ellipse>'
             '<ellipse cx="0" cy="176" rx="236" ry="58" fill="url(#plate)" stroke="#3A4252" stroke-width="1.5"></ellipse>')
    dish = ('<ellipse cx="0" cy="210" rx="56" ry="17" fill="#0B0E14"></ellipse>'
            + pendant_face(0, 206, rx=46, ry=13))
    shifted = f'<g transform="translate(0 -6)">{unit()}</g>'
    return plate + shifted + dish


def opt_puck():
    """独立小充电座 + 靠近自动同步。"""
    puck = ('<g transform="translate(170 150)">'
            '<ellipse cx="0" cy="10" rx="58" ry="17" fill="#15181F"></ellipse>'
            '<ellipse cx="0" cy="0" rx="58" ry="17" fill="url(#rimTop)"></ellipse>'
            + pendant_face(0, -6, rx=46, ry=13) + '</g>')
    arc = (f'<path d="M150 112C150 40 110 -10 70 -40" fill="none" stroke="{CYAN}" stroke-width="2" stroke-dasharray="5 6"></path>'
           + label(176, 70, '靠近即同步', 'start'))
    return f'<g transform="translate(-50 0)">{unit()}</g>' + puck + arc


def opt_usb():
    """挂坠自带 USB-C。"""
    pend = (pendant_face(178, 40, 45)
            + '<rect x="172" y="84" width="12" height="8" rx="2" fill="#8E9AAF"></rect>'
            + '<path d="M178 92C178 150 120 170 60 200" fill="none" stroke="#5A6272" stroke-width="6" stroke-linecap="round"></path>')
    arc = (f'<path d="M140 -10C110 -50 80 -60 50 -60" fill="none" stroke="{CYAN}" stroke-width="2" stroke-dasharray="5 6"></path>'
           + label(150, -40, '靠近即同步', 'start'))
    return f'<g transform="translate(-60 0)">{unit()}</g>' + pend + arc


OPTIONS = [
    ('1 · 吸在底座背面', '推荐', opt_back,
     ['正面保持干净，B 造型完全不受影响', '背面看不到，挂坠凸出也没关系', '「放上底座就交接」的说法保留'],
     ['要伸手到后面放，第一次不一定知道']),
    ('2 · 底盘托盘「大球 + 小月亮」', '', opt_tray,
     ['一大一小两个圆，画面最有故事感', '挂坠平躺，取放最顺手', '交接站的说法保留'],
     ['占桌面更大', '悬浮底脚的效果被底盘削弱']),
    ('3 · 独立小充电座', '', opt_puck,
     ['底座最干净，结构最简单', '充电座放哪里都行'],
     ['多一个配件', '交接靠靠近自动同步，少了仪式感']),
    ('4 · 挂坠自带 USB-C', '', opt_usb,
     ['最简单、成本最低'],
     ['和球体没有物理上的联系', '「两个身体」的画面感最弱']),
]


EXTRA_DEFS = '''<radialGradient id="pbody" cx="38%" cy="30%" r="80%"><stop offset="0" stop-color="#3A4150"></stop><stop offset=".6" stop-color="#1E222B"></stop><stop offset="1" stop-color="#0E1016"></stop></radialGradient>
<linearGradient id="plate" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#2A303C"></stop><stop offset="1" stop-color="#1A1F29"></stop></linearGradient>
'''


def build():
    cols = []
    for title, tag, fn, pros, cons in OPTIONS:
        hl = tag == '推荐'
        tag_html = (f'<span style="font-size: 13px; padding: 2px 8px; border-radius: 6px; margin-left: 8px; background: #12303A; color: #56DEFF">{tag}</span>'
                    if tag else '')
        lis = ''.join(f'<li>{p}</li>' for p in pros) + ''.join(f'<li style="color: #8E9AAF">{c}</li>' for c in cons)
        svg = (f'<svg role="img" aria-label="充电方式：{title}" viewBox="-250 -185 500 430" width="320" height="275" '
               f'style="max-width: 100%; height: auto">{fn()}</svg>')
        cols.append(f'''<div style="flex: 1 1 0; min-width: 0; display: flex; flex-direction: column; gap: 10px; padding: 18px 18px 20px; border-radius: 16px; background: #10141C;{" outline: 1px solid #2F5C68;" if hl else ""}">
<div style="font-size: 18px; font-weight: 500">{title}{tag_html}</div>
<div style="display: flex; justify-content: center">{svg}</div>
<ul style="margin: 0; padding-left: 18px; font-size: 14px; line-height: 1.8; color: #B7C1D1">{lis}</ul>
</div>''')
    body = (SHELL.format(gap=22)
            + f'<svg aria-hidden="true" width="0" height="0" style="position: absolute"><defs>{DEFS}{EXTRA_DEFS}</defs></svg>\n'
            + header('工作页 · 挂坠充电', '挂坠在哪里充电',
                     '底座按 B 方案收窄后，正面挖不下挂坠槽。这里是四种替代的充电方式，底座都按 B 绘制、真实比例。灰字是缺点。', 560)
            + '<div style="display: flex; gap: 18px; flex: 1; min-height: 0">\n' + '\n'.join(cols) + '\n</div>\n</div>\n')
    (ROOT / 'static-html' / 'X3-ChargeOptions.html').write_text(page('挂坠充电方式对比', body), encoding='utf-8')
    print('built X3-ChargeOptions')


if __name__ == '__main__':
    build()
