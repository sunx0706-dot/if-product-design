"""App 里的伊芙形象：脸（黑色屏幕 + 发光眼睛）不变，外面可以套一层毛绒玩偶头套。只在 App 里，实体头上不带东西。

毛绒质感的做法：轮廓边缘一圈簇状短绒毛（不是噪点），表面顺着方向的细绒丝，
左上光源的柔和明暗，脸周围一圈往里卷的布边和阴影。全部是确定性的随机，每次生成一样。

用法：from avatar_skins import avatar_defs, plush_avatar
"""
import math
import random

from glow_faces import C, render_layers

# 皮套：名字 → (显示名, 主色, 亮部, 暗部, 耳朵内侧, 耳朵样式)
SKINS = {
    'none': ('原样', None, None, None, None, None),
    'bear': ('小熊', '#9C6B47', '#C9996F', '#6B4429', '#EBC9A6', 'round'),
    'cat': ('小猫', '#8E939D', '#C6CAD2', '#5E636D', '#F2C3CC', 'cat'),
    'bunny': ('兔兔', '#E9E3D9', '#FFFFFF', '#B8B0A3', '#F4C2CD', 'bunny'),
    'frog': ('青蛙', '#6EA559', '#A3D184', '#45773A', '#CDEBB4', 'frog'),
    'sheep': ('小羊', '#E6DECE', '#FFFDF7', '#B5AA94', '#D8C6A8', 'sheep'),
}
HOOD = (0.0, 2.0, 47.0)        # 头套：圆心 x, y, 半径
FACE = (0.0, 8.0, 33.0, 28.0)  # 脸的开口：圆心 x, y, 半径 x, y


def avatar_defs():
    return '''<radialGradient id="avscreen" cx="40%" cy="30%" r="80%"><stop offset="0" stop-color="#232833"></stop><stop offset=".6" stop-color="#090B10"></stop><stop offset="1" stop-color="#020304"></stop></radialGradient>
<filter id="aveg" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="2"></feGaussianBlur></filter>
<filter id="avsoft" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="5"></feGaussianBlur></filter>
<filter id="avsoft2" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="1.6"></feGaussianBlur></filter>
'''


def _hex(c):
    c = c.lstrip('#')
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _mix(a, b, t):
    ra, rb = _hex(a), _hex(b)
    return '#%02X%02X%02X' % tuple(round(x + (y - x) * t) for x, y in zip(ra, rb))


def _shade(main, light, dark, x, y):
    """左上亮、右下暗。"""
    k = max(-1.0, min(1.0, (-x * 0.6 - y * 0.8) / 50))
    return _mix(main, light, k * 0.8) if k > 0 else _mix(main, dark, -k * 0.7)


# ---------- 轮廓采样：返回 [(x, y, 外法线角度)] ----------

def _circle(cx, cy, r, n):
    return [(cx + r * math.cos(a), cy + r * math.sin(a), a) for a in (2 * math.pi * i / n for i in range(n))]


def _ellipse(cx, cy, rx, ry, rot, n):
    out = []
    ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    for i in range(n):
        t = 2 * math.pi * i / n
        x, y = rx * math.cos(t), ry * math.sin(t)
        nx, ny = math.cos(t) / rx, math.sin(t) / ry
        out.append((cx + x * ca - y * sa, cy + x * sa + y * ca, math.atan2(nx * sa + ny * ca, nx * ca - ny * sa)))
    return out


def _tufts(samples, colors, rng, length=4.2, width=3.2):
    """沿轮廓一圈簇状短绒毛：每簇是一个朝外的小水滴。"""
    main, light, dark = colors
    out = []
    for x, y, a in samples:
        a += rng.uniform(-0.35, 0.35)
        ln = length * rng.uniform(0.6, 1.25)
        w = width * rng.uniform(0.7, 1.1)
        bx, by = x - math.cos(a) * 2.2, y - math.sin(a) * 2.2
        tx, ty = x + math.cos(a) * ln, y + math.sin(a) * ln
        px, py = -math.sin(a) * w / 2, math.cos(a) * w / 2
        col = _shade(main, light, dark, x, y)
        out.append(f'<path d="M{bx + px:.1f} {by + py:.1f}Q{tx + px * .4:.1f} {ty + py * .4:.1f} {tx:.1f} {ty:.1f}'
                   f'Q{tx - px * .4:.1f} {ty - py * .4:.1f} {bx - px:.1f} {by - py:.1f}Z" fill="{col}"></path>')
    return ''.join(out)


def _strands(inside, colors, rng, n, cx, cy):
    """表面细绒丝：顺着从中心往外的方向，浅色和深色各一部分，很淡。"""
    main, light, dark = colors
    out = []
    for _ in range(n):
        for _try in range(200):
            x, y = rng.uniform(-50, 50), rng.uniform(-88, 52)
            if inside(x, y):
                break
        else:
            continue
        a = math.atan2(y - cy, x - cx) + rng.uniform(-0.6, 0.6)
        ln = rng.uniform(1.6, 3.2)
        col = light if rng.random() < 0.55 else dark
        out.append(f'<path d="M{x:.1f} {y:.1f}l{math.cos(a) * ln:.1f} {math.sin(a) * ln:.1f}" stroke="{col}" stroke-opacity="{rng.uniform(.18, .38):.2f}" stroke-width=".9" stroke-linecap="round"></path>')
    return ''.join(out)


def _outside_hood(p):
    return math.hypot(p[0] - HOOD[0], p[1] - HOOD[1]) > HOOD[2] - 1


def _ears(kind, colors, inner):
    """返回 (耳朵图形, 耳朵轮廓采样, 判断点在耳朵里的函数列表)。"""
    main, light, dark = colors
    shapes, samples, tests = [], [], []
    if kind == 'round':
        for s in (-1, 1):
            cx, cy = s * 35, -35
            shapes.append(f'<circle cx="{cx}" cy="{cy}" r="14" fill="{_shade(main, light, dark, cx, cy)}"></circle>'
                          f'<circle cx="{cx}" cy="{cy + 1}" r="7.5" fill="{inner}"></circle>')
            samples += [p for p in _circle(cx, cy, 14, 40) if _outside_hood(p)]
    elif kind == 'cat':
        for s in (-1, 1):
            col = _shade(main, light, dark, s * 34, -42)
            shapes.append(f'<path d="M{s * 16} -36L{s * 42} -64L{s * 45} -20Z" fill="{col}" stroke="{col}" stroke-width="5" stroke-linejoin="round"></path>'
                          f'<path d="M{s * 23} -36L{s * 39} -54L{s * 41} -28Z" fill="{inner}" stroke="{inner}" stroke-width="2" stroke-linejoin="round"></path>')
    elif kind == 'bunny':
        for s in (-1, 1):
            cx, cy, rot = s * 17, -60, s * 12
            shapes.append(f'<ellipse cx="{cx}" cy="{cy}" rx="10" ry="27" transform="rotate({rot} {cx} {cy})" fill="{_shade(main, light, dark, cx, cy)}"></ellipse>'
                          f'<ellipse cx="{cx}" cy="{cy + 2}" rx="5" ry="19" transform="rotate({rot} {cx} {cy + 2})" fill="{inner}"></ellipse>')
            samples += [p for p in _ellipse(cx, cy, 10, 27, rot, 60) if _outside_hood(p)]
    elif kind == 'frog':
        for s in (-1, 1):
            cx, cy = s * 23, -40
            shapes.append(f'<circle cx="{cx}" cy="{cy}" r="15" fill="{_shade(main, light, dark, cx, cy)}"></circle>'
                          f'<circle cx="{cx - 2}" cy="{cy - 3}" r="6" fill="{light}" opacity=".7"></circle>')
            samples += [p for p in _circle(cx, cy, 15, 44) if _outside_hood(p)]
    elif kind == 'sheep':
        for s in (-1, 1):
            cx, cy, rot = s * 51, -2, s * 22
            shapes.append(f'<ellipse cx="{cx}" cy="{cy}" rx="15" ry="7" transform="rotate({rot} {cx} {cy})" fill="{inner}"></ellipse>')
        for x, y in ((-30, -38), (-13, -46), (6, -48), (24, -42), (37, -29), (-41, -23)):
            shapes.append(f'<circle cx="{x}" cy="{y}" r="11.5" fill="{_shade(main, light, dark, x, y - 8)}"></circle>'
                          f'<path d="M{x - 5} {y + 1}a5 5 0 1 1 6 4" fill="none" stroke="{dark}" stroke-opacity=".25" stroke-width="1.2"></path>')
            samples += [p for p in _circle(x, y, 11.5, 30) if _outside_hood(p)]
    return ''.join(shapes), samples


def _eyes(face, pitch, cy):
    col = C.get(face, C['calm'])
    layers = render_layers(face, pitch=pitch, size=pitch * 0.84)
    dy = cy + (15.5 - 11.8) * pitch
    body = ''.join(f'<path d="{d}" fill="{col}" opacity="{op:.2f}"></path>' for op, d in layers)
    return f'<g transform="translate(0 {dy:.1f})"><g filter="url(#aveg)" opacity=".8">{body}</g>{body}</g>'


def plush_avatar(skin='bear', face='calm', size=96, uid='a'):
    _, main, light, dark, inner, ears = SKINS[skin]
    if main is None:                      # 原样：只有球的正脸
        return (f'<svg viewBox="-60 -60 120 120" width="{size}" height="{size}" role="img" aria-label="伊芙形象：原样" style="flex: 0 0 {size}px">'
                f'<circle r="46" fill="url(#avscreen)"></circle><circle r="46" fill="none" stroke="#2A3345" stroke-width="2"></circle>'
                f'<clipPath id="cl{uid}"><circle r="44"></circle></clipPath><g clip-path="url(#cl{uid})">{_eyes(face, 3.3, 0)}</g>'
                f'<ellipse cx="-17" cy="-26" rx="14" ry="5" transform="rotate(-32 -17 -26)" fill="#fff" opacity=".15"></ellipse></svg>')
    rng = random.Random(skin)
    colors = (main, light, dark)
    hx, hy, hr = HOOD
    fx, fy, frx, fry = FACE
    ear_svg, ear_samples = _ears(ears, colors, inner)

    def in_hood(x, y):
        in_face = ((x - fx) / (frx + 4)) ** 2 + ((y - fy) / (fry + 4)) ** 2 < 1
        return math.hypot(x - hx, y - hy) < hr - 1.5 and not in_face

    grad = (f'<radialGradient id="hg{uid}" gradientUnits="userSpaceOnUse" cx="-16" cy="-22" r="78">'
            f'<stop offset="0" stop-color="{light}"></stop><stop offset=".55" stop-color="{main}"></stop><stop offset="1" stop-color="{dark}"></stop></radialGradient>')
    hood_tufts = _tufts(_circle(hx, hy, hr, 150), colors, rng)
    ear_tufts = _tufts(ear_samples, colors, rng, length=3.4, width=2.8)
    rim_rx, rim_ry = frx + 2.5, fry + 2.5
    return f'''<svg viewBox="-76 -90 152 152" width="{size}" height="{size}" role="img" aria-label="伊芙形象：{SKINS[skin][0]}皮套" style="flex: 0 0 {size}px">
<defs>{grad}<clipPath id="cl{uid}"><ellipse cx="{fx}" cy="{fy}" rx="{frx}" ry="{fry}"></ellipse></clipPath>
<clipPath id="hc{uid}"><circle cx="{hx}" cy="{hy}" r="{hr + 1}"></circle></clipPath></defs>
<ellipse cx="0" cy="56" rx="40" ry="6" fill="#000" opacity=".45" filter="url(#avsoft)"></ellipse>
{ear_svg}{ear_tufts}
<circle cx="{hx}" cy="{hy}" r="{hr}" fill="url(#hg{uid})"></circle>
{hood_tufts}
<g clip-path="url(#hc{uid})">
<ellipse cx="14" cy="30" rx="40" ry="26" fill="{dark}" opacity=".35" filter="url(#avsoft)"></ellipse>
<ellipse cx="-20" cy="-26" rx="22" ry="12" transform="rotate(-25 -20 -26)" fill="{light}" opacity=".55" filter="url(#avsoft)"></ellipse>
</g>
{_strands(in_hood, colors, rng, 260, hx, hy)}
<ellipse cx="{fx}" cy="{fy + 1.5}" rx="{rim_rx + 1.5}" ry="{rim_ry + 1.5}" fill="{dark}" opacity=".55" filter="url(#avsoft2)"></ellipse>
<ellipse cx="{fx}" cy="{fy}" rx="{rim_rx}" ry="{rim_ry}" fill="none" stroke="{_mix(main, light, .25)}" stroke-width="4.5"></ellipse>
<ellipse cx="{fx}" cy="{fy}" rx="{frx}" ry="{fry}" fill="url(#avscreen)"></ellipse>
<g clip-path="url(#cl{uid})">{_eyes(face, 2.6, fy)}
<ellipse cx="{fx}" cy="{fy}" rx="{frx}" ry="{fry}" fill="none" stroke="#000" stroke-width="6" opacity=".55" filter="url(#avsoft2)"></ellipse></g>
<ellipse cx="-14" cy="-6" rx="10" ry="3.5" transform="rotate(-30 -14 -6)" fill="#fff" opacity=".14"></ellipse>
</svg>'''
