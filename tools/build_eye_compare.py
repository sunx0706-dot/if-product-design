"""生成眼睛大小对比页 static-html/X1-EyeSize.html（工作页，不在投资人稿里）。

用法：python3 tools/build_eye_compare.py
"""
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_faces import SHELL, header, page  # noqa: E402
from pixel_faces import defs  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
GRID = 32
CYAN, PEACH, LILAC = '#7FE8FF', '#FFA77A', '#F0ABFC'

# 方案：眼宽、眼高、两眼间距、瞳孔边长（单位：颗，5 mm 一颗）
OPTIONS = [
    {'w': 5, 'h': 7, 'gap': 2, 'pupil': 2, 'title': '5 颗宽', 'tag': '现在'},
    {'w': 6, 'h': 8, 'gap': 4, 'pupil': 2, 'title': '6 颗宽', 'tag': '选定'},
    {'w': 7, 'h': 9, 'gap': 4, 'pupil': 3, 'title': '7 颗宽', 'tag': ''},
    {'w': 9, 'h': 11, 'gap': 4, 'pupil': 3, 'title': '9 颗宽', 'tag': ''},
]
MOUTH_GAP = 2  # 眼睛下沿到嘴的行距；嘴固定在第 16 行左右，不被碗沿挡住


def eye_cols(o):
    start = GRID // 2 - (2 * o['w'] + o['gap']) // 2
    return [start, start + o['w'] + o['gap']]


def blob(c0, r0, w, h):
    """圆角矩形眼睛（超椭圆）。"""
    cx, cy = c0 + (w - 1) / 2, r0 + (h - 1) / 2
    return {(c, r) for c in range(c0, c0 + w) for r in range(r0, r0 + h)
            if abs((c - cx) / (w / 2)) ** 2.6 + abs((r - cy) / (h / 2)) ** 2.6 <= 1.0}


def arch(c0, r0, w):
    """弯弯的笑眼：上半个椭圆的轮廓。"""
    a, b = (w - 1) / 2, max(2, w // 2 - 0.5)
    cx, base = c0 + a, r0 + b
    cells = set()
    for c in range(c0, c0 + w):
        dx = (c - cx) / a
        y = base - b * math.sqrt(max(0, 1 - dx * dx))
        for r in range(int(r0), int(base) + 1):
            if abs(r - y) <= 0.75:
                cells.add((c, r))
    return cells


def smile(width, row, cx2=GRID):
    """嘴：底部一排，两端各上翘一颗。width 为偶数时以球心对称。"""
    c0 = (cx2 - width) // 2
    cells = {(c, row) for c in range(c0 + 1, c0 + width - 1)}
    return cells | {(c0, row - 1), (c0 + width - 1, row - 1)}


def face(o, kind):
    w, h = o['w'], o['h']
    r0 = 15 - h  # 眼睛下沿固定在第 14 行，大眼睛往上长
    mouth_row = r0 + h + MOUTH_GAP
    cells = set()
    holes = set()
    if kind == 'happy':
        for c0 in eye_cols(o):
            cells |= arch(c0, r0 + h // 3, w)
        cells |= smile(w + 1 if (w + 1) % 2 == 0 else w + 2, mouth_row)
        return cells
    for c0 in eye_cols(o):
        cells |= blob(c0, r0, w, h)
        p = o['pupil']
        if kind == 'roll':      # 眼珠打转：瞳孔挪到左上角
            pc, pr = c0 + 1, r0 + 1
        elif kind == 'glance':  # 瞟一眼：瞳孔挪到右侧
            pc, pr = c0 + w - 1 - p, r0 + (h - p) // 2
        else:
            continue
        holes |= {(c, r) for c in range(pc, pc + p) for r in range(pr, pr + p)}
    cells -= holes
    if kind == 'calm':
        cells |= smile(w - 1 if (w - 1) % 2 == 0 else w, mouth_row)
    elif kind == 'roll':
        cells |= {(c, mouth_row) for c in (GRID // 2 - 3, GRID // 2 - 1, GRID // 2 + 1)}
    elif kind == 'glance':
        cells |= {(c, mouth_row) for c in range(GRID // 2 - 1, GRID // 2 + 2)}
    return cells


def rects(cells, pitch, size, rx):
    return ''.join(f'M{(c - GRID / 2 + .5) * pitch - size / 2:.2f} {(r - GRID / 2 + .5) * pitch - size / 2:.2f}'
                   f'h{size}v{size}h-{size}z' for c, r in sorted(cells))


def small(o, kind, color, label):
    d = rects(face(o, kind), 2.5, 2.1, .4)
    return (f'<div style="display: flex; flex-direction: column; align-items: center; gap: 4px; font-size: 13px; color: #B7C1D1">'
            f'<svg role="img" aria-label="{label}" viewBox="-48 -48 96 96" width="68" height="68" style="color: {color}">'
            f'<use href="#b"></use><path d="{d}" fill="currentColor" filter="url(#pg)" opacity=".6"></path>'
            f'<path d="{d}" fill="currentColor"></path></svg><div>{label}</div></div>')


def big(o):
    d = rects(face(o, 'calm'), 10, 8, 1.5)
    return f'''<svg role="img" aria-label="{o['title']}的眼睛放在真实尺寸的球上" viewBox="-200 -175 400 360" width="290" height="261">
<use href="#base"></use>
<g clip-path="url(#above)">
<circle r="160" fill="url(#shell)"></circle>
<circle r="160" fill="url(#dots)"></circle>
<path d="{d}" fill="{CYAN}" filter="url(#glowB)" opacity=".7"></path>
<path d="{d}" fill="{CYAN}"></path>
<ellipse cx="-66" cy="-100" rx="62" ry="26" transform="rotate(-30 -66 -100)" fill="#fff" opacity=".10"></ellipse>
<circle r="160" fill="url(#rimShade)"></circle>
<circle r="159" fill="none" stroke="#4A5262" stroke-opacity=".7" stroke-width="1.5"></circle>
</g>
<path d="M-158 40A158 23 0 0 0 158 40" fill="none" stroke="#000" stroke-width="3"></path>
<path d="M-190 40A190 28 0 0 0 190 40" fill="none" stroke="{CYAN}" stroke-opacity=".85" stroke-width="2.5"></path>
</svg>'''


def stats(o):
    face_w = 2 * o['w'] + o['gap']
    half_cm = face_w * 0.5 / 2
    angle = math.degrees(math.asin(half_cm / 8))
    travel = (o['w'] - o['pupil']) // 2
    rows = [('一只眼睛', f"{o['w'] * 0.5:g} × {o['h'] * 0.5:g} cm"),
            ('整张脸宽', f'{face_w} 颗 · {face_w * 0.5:g} cm'),
            ('脸的边缘', f'偏离正面约 {angle:.0f}°'),
            ('瞳孔', f"{o['pupil']}×{o['pupil']} 颗，左右各能挪 {travel} 颗")]
    return '\n'.join(f'<div style="display: flex; justify-content: space-between; padding: 7px 0; border-top: 1px solid #1E2636">'
                     f'<span style="color: #8E9AAF">{k}</span><span style="font-family: \'JetBrains Mono\', \'Noto Sans SC\', monospace">{v}</span></div>'
                     for k, v in rows)


BALL_DEFS = '''<radialGradient id="shell" cx="36%" cy="26%" r="78%"><stop offset="0" stop-color="#2C323E"></stop><stop offset=".55" stop-color="#101319"></stop><stop offset="1" stop-color="#030406"></stop></radialGradient>
<radialGradient id="rimShade" cx="50%" cy="50%" r="50%"><stop offset=".8" stop-color="#000" stop-opacity="0"></stop><stop offset="1" stop-color="#000" stop-opacity=".5"></stop></radialGradient>
<pattern id="dots" x="-160" y="-160" width="10" height="10" patternUnits="userSpaceOnUse"><circle cx="5" cy="5" r="2.4" fill="#9FDCFF" opacity=".08"></circle></pattern>
<linearGradient id="bowl" x1="0" x2="1"><stop offset="0" stop-color="#1A1F29"></stop><stop offset=".32" stop-color="#454E5F"></stop><stop offset=".6" stop-color="#2A303C"></stop><stop offset="1" stop-color="#11141A"></stop></linearGradient>
<linearGradient id="rimTop" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#525B6C"></stop><stop offset="1" stop-color="#303745"></stop></linearGradient>
<filter id="glowB" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="7"></feGaussianBlur></filter>
<clipPath id="above"><path d="M-300 -300H300V40H158A158 23 0 0 1 -158 40H-300Z"></path></clipPath>
<g id="base">
<path d="M-190 40C-190 100-172 156-140 164H140C172 156 190 100 190 40Z" fill="url(#bowl)"></path>
<ellipse cx="0" cy="40" rx="190" ry="28" fill="url(#rimTop)"></ellipse>
<ellipse cx="0" cy="40" rx="158" ry="23" fill="#020304"></ellipse>
</g>
'''


def build():
    cols = []
    for o in OPTIONS:
        hl = o['tag'] == '选定'
        tag = (f'<span style="font-size: 13px; padding: 2px 8px; border-radius: 6px; margin-left: 8px; '
               f'background: {"#12303A; color: #7FE8FF" if hl else "#1A2130; color: #8E9AAF"}">{o["tag"]}</span>') if o['tag'] else ''
        smalls = '\n'.join([small(o, 'calm', CYAN, '平静'), small(o, 'happy', PEACH, '开心'),
                            small(o, 'roll', LILAC, '眼珠打转'), small(o, 'glance', CYAN, '瞟一眼')])
        cols.append(f'''<div style="flex: 1 1 0; display: flex; flex-direction: column; align-items: center; gap: 6px; padding: 16px 16px 18px; border-radius: 16px; background: #10141C;{" outline: 1px solid #2F5C68;" if hl else ""}">
<div style="align-self: flex-start; font-size: 20px; font-weight: 500">{o['title']}{tag}</div>
{big(o)}
<div style="display: flex; justify-content: space-between; width: 100%">
{smalls}
</div>
<div style="width: 100%; font-size: 13px; margin-top: 6px">
{stats(o)}
</div>
</div>''')
    body = (SHELL.format(gap=20)
            + f'<svg aria-hidden="true" width="0" height="0" style="position: absolute">\n<defs>\n{defs()}\n{BALL_DEFS}</defs>\n</svg>\n'
            + header('工作页 · 眼睛大小', '眼睛该多大',
                     '同一颗 16 cm 的球、同样 5 mm 的像素间距，只改眼睛大小。大图是真实比例，小图是同一方案下的几个表情。最终要在原型上从 1–2 米外实际看过再定。', 560)
            + '<div style="display: flex; gap: 18px; flex: 1; min-height: 0">\n' + '\n'.join(cols) + '\n</div>\n</div>\n')
    (ROOT / 'static-html' / 'X1-EyeSize.html').write_text(page('眼睛大小对比', body), encoding='utf-8')
    print('built X1-EyeSize')


if __name__ == '__main__':
    build()
