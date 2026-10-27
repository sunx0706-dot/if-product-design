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
    'dog': ('小狗', '#C89B6D', '#E8C9A3', '#8E6440', '#7A5233', 'floppy'),
    'panda': ('熊猫', '#F2EFEA', '#FFFFFF', '#BDB7AE', '#2A2A2E', 'panda'),
    'fox': ('小狐狸', '#D9783A', '#F2A66A', '#9C4A1C', '#FFF3E6', 'fox'),
    'tiger': ('小老虎', '#E79A3C', '#F7C37A', '#A9611D', '#FFF1DC', 'tiger'),
    'koala': ('考拉', '#9AA0A8', '#C9CDD3', '#6A7079', '#EEEAE4', 'koala'),
    'pig': ('小猪', '#F3B9C2', '#FFD9DF', '#C98490', '#E99AA8', 'pig'),
    'chick': ('小鸡', '#F7D35B', '#FFEB9C', '#C79A1C', '#F29A38', 'chick'),
    'penguin': ('企鹅', '#2C3038', '#4A505C', '#14161A', '#F2EFEA', 'penguin'),
}
HOOD = (0.0, 2.0, 47.0)        # 头套：圆心 x, y, 半径
FACE = (0.0, 8.0, 33.0, 28.0)  # 脸的开口：圆心 x, y, 半径 x, y


def avatar_defs():
    return '''<radialGradient id="avscreen" cx="40%" cy="30%" r="80%"><stop offset="0" stop-color="#232833"></stop><stop offset=".6" stop-color="#090B10"></stop><stop offset="1" stop-color="#020304"></stop></radialGradient>
<filter id="aveg" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="2"></feGaussianBlur></filter>
<filter id="avsoft" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="5"></feGaussianBlur></filter>
<filter id="avsoft2" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="1.6"></feGaussianBlur></filter>
<filter id="avhalo" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="1.8"></feGaussianBlur></filter>
<filter id="avnap" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="2.6" numOctaves="2" seed="5"></feTurbulence><feGaussianBlur stdDeviation=".35"></feGaussianBlur><feColorMatrix type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 .55 -.22"></feColorMatrix><feComposite in2="SourceGraphic" operator="in"></feComposite></filter>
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


def _bumps(samples, colors, rng, r=4.2, push=1.2):
    """沿轮廓一圈圆润的小绒团（不是尖刺），轻微大小不一，像短绒布的软边。"""
    main, light, dark = colors
    out = []
    for x, y, a in samples:
        rr = r * rng.uniform(0.8, 1.15)
        cx, cy = x + math.cos(a) * push, y + math.sin(a) * push
        out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{rr:.1f}" fill="{_shade(main, light, dark, x, y)}"></circle>')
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
    elif kind == 'floppy':
        for s in (-1, 1):
            cx, cy, rot = s * 51, 12, -s * 10
            shapes.append(f'<ellipse cx="{cx}" cy="{cy}" rx="12" ry="25" transform="rotate({rot} {cx} {cy})" fill="{inner}"></ellipse>')
            samples += [p for p in _ellipse(cx, cy, 12, 25, rot, 60) if _outside_hood(p)]
    elif kind in ('panda', 'koala'):
        r, ir, d = (14, 0, 35) if kind == 'panda' else (19, 11, 42)
        for s in (-1, 1):
            cx, cy = s * d, -30 if kind == 'koala' else -35
            fill = inner if kind == 'panda' else _shade(main, light, dark, cx, cy)
            shapes.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}"></circle>'
                          + (f'<circle cx="{cx}" cy="{cy + 1}" r="{ir}" fill="{inner}"></circle>' if ir else ''))
            samples += [p for p in _circle(cx, cy, r, 44) if _outside_hood(p)]
    elif kind == 'fox':
        for s in (-1, 1):
            col = _shade(main, light, dark, s * 34, -42)
            shapes.append(f'<path d="M{s * 12} -38L{s * 40} -72L{s * 47} -18Z" fill="{col}" stroke="{col}" stroke-width="5" stroke-linejoin="round"></path>'
                          f'<path d="M{s * 21} -38L{s * 38} -60L{s * 42} -28Z" fill="{inner}" stroke="{inner}" stroke-width="2" stroke-linejoin="round"></path>')
    elif kind == 'tiger':
        for s in (-1, 1):
            cx, cy = s * 36, -36
            shapes.append(f'<circle cx="{cx}" cy="{cy}" r="11" fill="{_shade(main, light, dark, cx, cy)}"></circle><circle cx="{cx}" cy="{cy + 1}" r="5.5" fill="{inner}"></circle>')
            samples += [p for p in _circle(cx, cy, 11, 36) if _outside_hood(p)]
    elif kind == 'pig':
        for s in (-1, 1):
            col = _shade(main, light, dark, s * 30, -40)
            shapes.append(f'<path d="M{s * 18} -40Q{s * 30} -62 {s * 44} -50Q{s * 42} -36 {s * 36} -28Z" fill="{col}"></path>'
                          f'<path d="M{s * 24} -40Q{s * 32} -54 {s * 39} -48Q{s * 38} -40 {s * 34} -34Z" fill="{inner}"></path>')
    elif kind == 'chick':
        for a, ln in ((-0.45, 13), (0, 17), (0.45, 13)):
            x0, y0 = 0, -42
            tx, ty = x0 + math.sin(a) * ln, y0 - math.cos(a) * ln
            shapes.append(f'<path d="M{x0 - 3} {y0}Q{tx - 2} {ty + 4} {tx:.1f} {ty:.1f}Q{tx + 2} {ty + 4} {x0 + 3} {y0}Z" fill="{_shade(main, light, dark, tx, ty)}"></path>')
    return ''.join(shapes), samples


def _marks(kind, colors, inner, uid):
    """头套表面的花纹（熊猫眼圈、老虎条纹、狐狸白脸颊、企鹅白脸、小鸡小嘴）。"""
    main, light, dark = colors
    if kind == 'panda':
        return ''.join(f'<ellipse cx="{s * 33}" cy="-6" rx="9" ry="13" transform="rotate({s * 25} {s * 33} -6)" fill="{inner}" opacity=".9"></ellipse>' for s in (-1, 1))
    if kind == 'tiger':
        st = ''.join(f'<path d="M{x} -44q{2 if x > 0 else -2} 7 0 13" stroke="{dark}" stroke-width="3.5" stroke-linecap="round" fill="none" opacity=".75"></path>' for x in (-8, 0, 8))
        st += ''.join(f'<path d="M{s * 46} {y}q{-s * 7} 1 {-s * 11} 4" stroke="{dark}" stroke-width="3" stroke-linecap="round" fill="none" opacity=".7"></path>' for s in (-1, 1) for y in (6, 16))
        return f'<g clip-path="url(#hc{uid})">{st}</g>'
    if kind == 'fox':
        return f'<g clip-path="url(#hc{uid})">' + ''.join(f'<ellipse cx="{s * 26}" cy="38" rx="16" ry="11" fill="{inner}" opacity=".9" filter="url(#avsoft2)"></ellipse>' for s in (-1, 1)) + '</g>'
    if kind == 'penguin':
        return f'<ellipse cx="0" cy="12" rx="43" ry="39" fill="{inner}" filter="url(#avsoft2)"></ellipse>'
    if kind == 'chick':
        return f'<path d="M-6 38L6 38L0 46Z" fill="{inner}" stroke="{inner}" stroke-width="2" stroke-linejoin="round"></path>'
    return ''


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
    defs, layers = _hood_layers(skin, uid)
    fx, fy, frx, fry = FACE
    return f'''<svg viewBox="-76 -90 152 152" width="{size}" height="{size}" role="img" aria-label="伊芙形象：{SKINS[skin][0]}皮套" style="flex: 0 0 {size}px">
<defs>{defs}<clipPath id="cl{uid}"><ellipse cx="{fx}" cy="{fy}" rx="{frx}" ry="{fry}"></ellipse></clipPath></defs>
<ellipse cx="0" cy="56" rx="40" ry="6" fill="#000" opacity=".45" filter="url(#avsoft)"></ellipse>
{layers}
<ellipse cx="{fx}" cy="{fy}" rx="{frx}" ry="{fry}" fill="url(#avscreen)"></ellipse>
<g clip-path="url(#cl{uid})">{_eyes(face, 2.6, fy)}
<ellipse cx="{fx}" cy="{fy}" rx="{frx}" ry="{fry}" fill="none" stroke="#000" stroke-width="6" opacity=".55" filter="url(#avsoft2)"></ellipse></g>
<ellipse cx="-14" cy="-6" rx="10" ry="3.5" transform="rotate(-30 -14 -6)" fill="#fff" opacity=".14"></ellipse>
</svg>'''


def _hood_layers(skin, uid):
    """头套本身（耳朵、毛绒轮廓、明暗、绒面、脸口卷边），不含屏幕和眼睛。坐标：头套圆心 (0, 2)、半径 47。"""
    _, main, light, dark, inner, ears = SKINS[skin]
    rng = random.Random(skin)
    colors = (main, light, dark)
    hx, hy, hr = HOOD
    fx, fy, frx, fry = FACE
    ear_svg, ear_samples = _ears(ears, colors, inner)
    grad = (f'<radialGradient id="hg{uid}" gradientUnits="userSpaceOnUse" cx="-16" cy="-22" r="78">'
            f'<stop offset="0" stop-color="{light}"></stop><stop offset=".55" stop-color="{main}"></stop><stop offset="1" stop-color="{dark}"></stop></radialGradient>'
            f'<clipPath id="hc{uid}"><circle cx="{hx}" cy="{hy}" r="{hr + 1}"></circle></clipPath>')
    silhouette = (ear_svg + f'<circle cx="{hx}" cy="{hy}" r="{hr}" fill="url(#hg{uid})"></circle>'
                  + _bumps(_circle(hx, hy, hr - 1, 64), colors, rng) + _bumps(ear_samples[::2], colors, rng, r=3.4, push=0.8))
    if ears == 'floppy':          # 小狗的耳朵垂在头套外面，要画在头套之上
        silhouette = silhouette.replace(ear_svg, '') + ear_svg + _bumps(ear_samples[::2], (inner, _mix(inner, light, .3), _mix(inner, dark, .3)), rng, r=3.2, push=0.6)
    rim_rx, rim_ry = frx + 2.5, fry + 2.5
    layers = f'''<g filter="url(#avhalo)" opacity=".85">{silhouette}</g>
{silhouette}
<g clip-path="url(#hc{uid})">
<ellipse cx="14" cy="30" rx="40" ry="26" fill="{dark}" opacity=".32" filter="url(#avsoft)"></ellipse>
<ellipse cx="-20" cy="-26" rx="22" ry="12" transform="rotate(-25 -20 -26)" fill="{light}" opacity=".5" filter="url(#avsoft)"></ellipse>
</g>
<g filter="url(#avnap)" opacity=".5"><circle cx="{hx}" cy="{hy}" r="{hr + 3}" fill="#000"></circle></g>
{_marks(ears, colors, inner, uid)}
<ellipse cx="{fx}" cy="{fy + 1.5}" rx="{rim_rx + 1.5}" ry="{rim_ry + 1.5}" fill="{dark}" opacity=".55" filter="url(#avsoft2)"></ellipse>
<ellipse cx="{fx}" cy="{fy}" rx="{rim_rx}" ry="{rim_ry}" fill="none" stroke="{_mix(main, light, .25)}" stroke-width="4.5"></ellipse>'''
    return grad, layers


def plush_hood(skin, uid, scale, dx=0.0, dy=0.0):
    """把头套套在别的图上（比如封面上的整台伊芙）：脸口挖空，露出下面的球。返回 (defs, 图形)。"""
    defs, layers = _hood_layers(skin, uid)
    fx, fy, frx, fry = FACE
    mask = (f'<mask id="hm{uid}" maskUnits="userSpaceOnUse" x="-120" y="-140" width="240" height="240">'
            f'<rect x="-120" y="-140" width="240" height="240" fill="#fff"></rect>'
            f'<ellipse cx="{fx}" cy="{fy}" rx="{frx}" ry="{fry}" fill="#000"></ellipse></mask>')
    return defs + mask, f'<g transform="translate({dx} {dy}) scale({scale})"><g mask="url(#hm{uid})">{layers}</g></g>'
