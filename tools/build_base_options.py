"""生成底座方案对比页 static-html/X2-BaseOptions.html（工作页）。

用法：python3 tools/build_base_options.py
坐标：球心为原点，20 px = 1 cm；z 为离桌面高度（cm），球心在 z = 8.2。
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_faces import SHELL, header, page  # noqa: E402
from pixel_faces import render_path  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
CZ = 8.2
CYAN = '#7FE8FF'


def P(r, z):
    return f'{r * 20:.1f} {(CZ - z) * 20:.1f}'


def body_path(top_r, top_z, c1, c2, bottom):
    """左右对称的底座外形：从右上角经三次曲线到右下，再镜像回来。"""
    (r1, z1), (r2, z2), (rb, zb) = c1, c2, bottom
    return (f'M{P(-top_r, top_z)}C{P(-r1, z1)} {P(-r2, z2)} {P(-rb, zb)}'
            f'H{rb * 20:.1f}C{P(r2, z2)} {P(r1, z1)} {P(top_r, top_z)}Z')


OPTIONS = [
    {
        'title': '现在', 'tag': '',
        'top_r': 9.5, 'c1': (9.5, 3.2), 'c2': (8.6, 0.4), 'bottom': (7.0, 0.0), 'foot': None,
        'ring': None, 'notes': ['底座 19 cm，比球（16）还宽', '往上张开，像碗', '底部平贴桌面'],
    },
    {
        'title': 'A · 收窄，和球连成一体', 'tag': '',
        'top_r': 8.3, 'c1': (8.75, 4.3), 'c2': (7.7, 1.1), 'bottom': (6.0, 0.0), 'foot': None,
        'ring': None, 'notes': ['口径 16.6 cm，和球一样宽', '外壁顺着球的弧线往下收', '球成了最宽的主角'],
    },
    {
        'title': 'B · A + 悬浮底脚', 'tag': '推荐',
        'top_r': 8.3, 'c1': (8.75, 4.3), 'c2': (7.7, 1.6), 'bottom': (6.0, 0.7), 'foot': (5.0, 0.7),
        'ring': None, 'notes': ['底部内缩一圈 7 mm 的阴影缝', '看着像浮在桌面上，变轻', '出声孔藏进缝里，待机光从缝里洒到桌面'],
    },
    {
        'title': 'C · B + 金属顶环', 'tag': '',
        'top_r': 8.3, 'c1': (8.75, 4.3), 'c2': (7.7, 1.6), 'bottom': (6.0, 0.7), 'foot': (5.0, 0.7),
        'ring': 0.9, 'notes': ['碗口一圈 9 mm 金属环，下面换材质', '环把球“托”住，多一个精致的层次', '麦克风孔和状态光都在环上'],
    },
]


def render(o):
    calm = render_path('calm')
    top_r = o['top_r']
    opening = 7.9
    base = body_path(top_r, 6.2, o['c1'], o['c2'], o['bottom'])
    parts = []
    # 阴影
    parts.append(f'<ellipse cx="0" cy="{(CZ + 0.15) * 20:.0f}" rx="{top_r * 21:.0f}" ry="14" fill="#000" opacity=".7" filter="url(#soft)"></ellipse>')
    if o['foot']:
        fr, fz = o['foot']
        parts.append(f'<ellipse cx="0" cy="{CZ * 20:.0f}" rx="{fr * 26:.0f}" ry="16" fill="{CYAN}" opacity=".22" filter="url(#soft)"></ellipse>')
        parts.append(f'<rect x="{-fr * 20:.1f}" y="{(CZ - fz) * 20:.1f}" width="{fr * 40:.1f}" height="{fz * 20:.1f}" rx="4" fill="#15181F"></rect>')
    parts.append(f'<path d="{base}" fill="url(#bowl)"></path>')
    # 顶面（透视椭圆）
    ry = top_r * 20 * 0.147
    parts.append(f'<ellipse cx="0" cy="{(CZ - 6.2) * 20:.1f}" rx="{top_r * 20:.1f}" ry="{ry:.1f}" fill="url(#rimTop)"></ellipse>')
    if o['ring']:
        h = o['ring']
        ring = body_path(top_r, 6.2, (top_r + 0.12, 6.2 - h * 0.5), (top_r + 0.1, 6.2 - h * 0.9), (top_r + 0.05, 6.2 - h))
        parts.append(f'<path d="{ring}" fill="url(#metal)"></path>')
        parts.append(f'<path d="M{P(-top_r - 0.05, 6.2 - h)}Q0 {(CZ - 6.2 + h) * 20 + ry * 1.9:.1f} {P(top_r + 0.05, 6.2 - h)}" fill="none" stroke="#0B0E14" stroke-opacity=".5" stroke-width="2"></path>')
    parts.append(f'<ellipse cx="0" cy="{(CZ - 6.2) * 20:.1f}" rx="{opening * 20:.1f}" ry="{opening * 20 * 0.147:.1f}" fill="#020304"></ellipse>')
    # 球
    clip_y = (CZ - 6.2) * 20
    parts.append(f'<clipPath id="ab{id(o)}"><path d="M-300 -300H300V{clip_y:.1f}H{opening * 20:.1f}A{opening * 20:.1f} {opening * 20 * 0.147:.1f} 0 0 1 {-opening * 20:.1f} {clip_y:.1f}H-300Z"></path></clipPath>')
    parts.append(f'<g clip-path="url(#ab{id(o)})"><circle r="160" fill="url(#shell)"></circle><circle r="160" fill="url(#dots)"></circle>'
                 f'<path d="{calm}" fill="{CYAN}" filter="url(#glowB)" opacity=".7"></path><path d="{calm}" fill="{CYAN}"></path>'
                 '<ellipse cx="-66" cy="-100" rx="62" ry="26" transform="rotate(-30 -66 -100)" fill="#fff" opacity=".07"></ellipse>'
                 '<circle r="160" fill="url(#rimShade)"></circle></g>')
    parts.append(f'<path d="M{P(-top_r, 6.2)}A{top_r * 20:.1f} {ry:.1f} 0 0 0 {top_r * 20:.1f} {clip_y:.1f}" fill="none" stroke="{CYAN}" stroke-opacity=".8" stroke-width="2.5"></path>')
    # 虚线：现在的底座轮廓，方便对比
    if o['title'] != '现在':
        cur = body_path(9.5, 6.2, (9.5, 3.2), (8.6, 0.4), (7.0, 0.0))
        parts.append(f'<path d="{cur}" fill="none" stroke="#FFFFFF" stroke-opacity=".45" stroke-width="1.5" stroke-dasharray="5 5"></path>')
    # 挂坠槽（正面）
    pz = 3.1 + (0.35 if o['foot'] else 0)
    parts.append(f'<circle cx="0" cy="{(CZ - pz) * 20:.1f}" r="46" fill="#161A22"></circle>'
                 f'<circle cx="0" cy="{(CZ - pz) * 20:.1f}" r="31" fill="none" stroke="#34D399" stroke-width="4" opacity=".9"></circle>')
    if not o['foot']:
        y = (CZ - 0.9) * 20
        parts.append(f'<path d="M{-top_r * 15:.0f} {y - 6:.0f}Q{-top_r * 9:.0f} {y:.0f} -60 {y + 2:.0f}M60 {y + 2:.0f}Q{top_r * 9:.0f} {y:.0f} {top_r * 15:.0f} {y - 6:.0f}" '
                     'fill="none" stroke="#7A8396" stroke-width="3" stroke-dasharray="0.5 8" stroke-linecap="round"></path>')
    return (f'<svg role="img" aria-label="底座方案：{o["title"]}" viewBox="-215 -180 430 360" width="310" height="260" style="max-width: 100%; height: auto">'
            + ''.join(parts) + '</svg>')


DEFS = '''<radialGradient id="shell" cx="36%" cy="26%" r="78%"><stop offset="0" stop-color="#2C323E"></stop><stop offset=".55" stop-color="#101319"></stop><stop offset="1" stop-color="#030406"></stop></radialGradient>
<radialGradient id="rimShade" cx="50%" cy="50%" r="50%"><stop offset=".8" stop-color="#000" stop-opacity="0"></stop><stop offset="1" stop-color="#000" stop-opacity=".5"></stop></radialGradient>
<pattern id="dots" x="-160" y="-160" width="10" height="10" patternUnits="userSpaceOnUse"><circle cx="5" cy="5" r="2.4" fill="#9FDCFF" opacity=".08"></circle></pattern>
<linearGradient id="bowl" x1="0" x2="1"><stop offset="0" stop-color="#1A1F29"></stop><stop offset=".32" stop-color="#454E5F"></stop><stop offset=".6" stop-color="#2A303C"></stop><stop offset="1" stop-color="#11141A"></stop></linearGradient>
<linearGradient id="metal" x1="0" x2="1"><stop offset="0" stop-color="#4A505A"></stop><stop offset=".3" stop-color="#C9CED6"></stop><stop offset=".55" stop-color="#7C838F"></stop><stop offset="1" stop-color="#3A3F48"></stop></linearGradient>
<linearGradient id="rimTop" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#525B6C"></stop><stop offset="1" stop-color="#303745"></stop></linearGradient>
<filter id="glowB" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="7"></feGaussianBlur></filter>
<filter id="soft" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="12"></feGaussianBlur></filter>
'''


def build():
    cols = []
    for o in OPTIONS:
        hl = o['tag'] == '推荐'
        tag = (f'<span style="font-size: 13px; padding: 2px 8px; border-radius: 6px; margin-left: 8px; background: #12303A; color: #7FE8FF">{o["tag"]}</span>'
               if o['tag'] else '')
        notes = ''.join(f'<li>{n}</li>' for n in o['notes'])
        cols.append(f'''<div style="flex: 1 1 0; display: flex; flex-direction: column; gap: 10px; padding: 18px 18px 20px; border-radius: 16px; background: #10141C;{" outline: 1px solid #2F5C68;" if hl else ""}">
<div style="font-size: 18px; font-weight: 500">{o['title']}{tag}</div>
<div style="display: flex; justify-content: center">{render(o)}</div>
<ul style="margin: 0; padding-left: 18px; font-size: 14px; line-height: 1.8; color: #B7C1D1">{notes}</ul>
</div>''')
    body = (SHELL.format(gap=22)
            + f'<svg aria-hidden="true" width="0" height="0" style="position: absolute"><defs>{DEFS}</defs></svg>\n'
            + header('工作页 · 底座造型', '底座缺的是什么',
                     '同一颗球、同样 6.2 cm 高，只换底座的造型，按真实比例绘制。白色虚线是现在的底座轮廓。', 520)
            + '<div style="display: flex; gap: 18px; flex: 1; min-height: 0">\n' + '\n'.join(cols) + '\n</div>\n'
            + '<div style="font-size: 14px; color: #8E9AAF">收窄后底座内部变小：扬声器改成朝下发声、从底脚缝出声，电源放到底座正中电机下方或做成外置适配器，需要在 3D 模型里验证。</div>\n'
            + '</div>\n')
    (ROOT / 'static-html' / 'X2-BaseOptions.html').write_text(page('底座造型对比', body), encoding='utf-8')
    print('built X2-BaseOptions')


if __name__ == '__main__':
    build()
