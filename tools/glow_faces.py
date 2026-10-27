"""第二版表情：只有眼睛、没有嘴，靠眼睛的形状、角度、开合表达情绪。

和 pixel_faces.py 的区别：
- 形状用连续的几何（椭圆、月牙、眼皮切线）描述，再按每颗像素被覆盖的比例算亮度（0–1），
  边缘的灯珠只亮一部分，配合扩散膜就是柔和的光边，而不是一格一格的锯齿。
- 网格和成品一致：球面正面约 32 颗宽，5 mm 一颗，球心在 (15.5, 15.5)。

坐标：x 向右、y 向下，单位是「颗」。左眼 / 右眼的中心见 LX、RX、EY。
"""
import math

GRID = 32
LX, RX, EY = 9.3, 21.7, 11.8     # 两只眼睛的中心
SS = 4                            # 每颗像素 4×4 采样算覆盖率

BLUSH_COLOR = '#FF9E80'


# ---------- 形状 ----------

def oval(cx, cy, rx, ry, rot=0.0):
    a = math.radians(rot)
    ca, sa = math.cos(a), math.sin(a)

    def inside(x, y):
        dx, dy = x - cx, y - cy
        u, v = dx * ca + dy * sa, -dx * sa + dy * ca
        return (u / rx) ** 2 + (v / ry) ** 2 <= 1
    return inside


def minus(a, b):
    return lambda x, y: a(x, y) and not b(x, y)


def union(*fs):
    return lambda x, y: any(f(x, y) for f in fs)


def below(cx, cy, slope):
    """只保留直线以下的部分（眼皮）：直线经过 (cx, cy)，斜率 slope（y 向下为正）。"""
    return lambda x, y: y >= cy + slope * (x - cx)


def above(cx, cy, slope):
    return lambda x, y: y <= cy + slope * (x - cx)


def both(a, b):
    return lambda x, y: a(x, y) and b(x, y)


# ---------- 一只眼睛的各种样子（以左眼为准，右眼镜像） ----------

def eye(kind, cx, cy, s=1.0, mirror=False):
    m = -1 if mirror else 1
    rx, ry = 4.2 * s, 3.4 * s      # 一只眼睛约 8.5×7 颗（4.2×3.4 cm）
    if kind == 'calm':          # 略向外下斜的椭圆
        return oval(cx, cy, rx, ry, -8 * m)
    if kind == 'wide':          # 惊讶：睁圆
        return oval(cx, cy - 0.4, 3.9 * s, 4.1 * s)
    if kind == 'happy':         # 月牙：椭圆减去下面一块
        return minus(oval(cx, cy, rx, ry), oval(cx, cy + 2.9 * s, rx * 1.12, ry * 1.05))   # 月牙加粗
    if kind == 'joy':           # 大笑：更弯、更粗的月牙
        return minus(oval(cx, cy - 0.4, rx * 1.05, ry * 1.1), oval(cx, cy + 2.4 * s, rx * 1.08, ry * 0.95))
    if kind == 'closed':        # 闭眼微笑：向下弯的月牙 ∪
        return minus(oval(cx, cy + 0.6, rx, ry * 0.9), oval(cx, cy - 1.4 * s, rx * 1.12, ry * 1.0))
    if kind == 'sleepy':        # 困：压成细长一条，往下垂
        return oval(cx, cy + 1.4, rx * 1.05, 1.0 * s)
    if kind == 'blink':
        return oval(cx, cy + 0.6, rx * 1.1, 0.65)
    if kind == 'sad':           # 难过：内侧眼皮往下压，外侧低
        return both(oval(cx, cy + 0.4, rx, ry * 0.95, 10 * m), below(cx, cy - 0.6, -0.45 * m))
    if kind == 'angry':         # 生气：内侧眼皮压低
        return both(oval(cx, cy, rx, ry), below(cx, cy - 0.3, 0.55 * m))
    if kind == 'squint':        # 眯眼、认真
        return both(oval(cx, cy, rx, ry), below(cx, cy - 0.2, 0))
    if kind == 'focus':         # 专注：上下都收，像一条宽缝
        return both(both(oval(cx, cy, rx * 1.05, ry), below(cx, cy - 1.4, 0)), above(cx, cy + 1.4, 0))
    if kind == 'small':
        return oval(cx, cy + 0.3, rx * 0.72, ry * 0.72)
    if kind == 'big':
        return oval(cx, cy - 0.3, rx * 1.15, ry * 1.2)
    raise ValueError(kind)


def capsule(x0, y0, x1, y1, w):
    """两点之间的一条圆头粗线。"""
    def inside(x, y):
        dx, dy = x1 - x0, y1 - y0
        t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy or 1)))
        return math.hypot(x - x0 - t * dx, y - y0 - t * dy) <= w / 2
    return inside


def pair(kind_l, kind_r=None, dx=0.0, dy=0.0, dy_l=0.0, dy_r=0.0, s_l=1.0, s_r=1.0):
    kind_r = kind_r or kind_l
    return union(eye(kind_l, LX + dx, EY + dy + dy_l, s_l), eye(kind_r, RX + dx, EY + dy + dy_r, s_r, mirror=True))


BLUSH = union(oval(LX - 1.2, EY + 5.2, 1.9, 0.8), oval(RX + 1.2, EY + 5.2, 1.9, 0.8))

# 嘴：平时没有，只在说话或强烈情绪时短暂出现
MX, MY = (LX + RX) / 2, 15.6


def talk(h):                     # 说话：随声音一张一合的小嘴
    return oval(MX, MY, 1.6, h)


LAUGH = both(oval(MX, MY - 0.8, 2.4, 2.0), below(MX, MY - 0.8, 0))       # 大笑：张开的半圆
SMALL_O = minus(oval(MX, MY, 1.4, 1.5), oval(MX, MY, 0.55, 0.6))           # 惊讶：小圆嘴

# 情绪色：同一个家族的柔和发光色，避开琥珀黄、粉红、正红（留给安全状态）
C = {
    'anxious': '#9AD9FF', 'bored': '#9CA3AF', 'content': '#86EFAC',
    'confirm': '#FFC233', 'error': '#FF3D8B', 'mute': '#FF4D4D',
    'calm': '#7FE8FF', 'happy': '#FFB38A', 'joy': '#C6F68D', 'shy': '#FFC4A8', 'curious': '#6FD0FF',
    'puzzled': '#C9A7FF', 'surprised': '#E6FBFF', 'sad': '#8FA2FF', 'angry': '#FF9A5C', 'focus': '#B5F2FF',
    'sleepy': '#7E86E8', 'blink': '#7FE8FF', 'look': '#7FE8FF', 'talk': '#7FE8FF',
}

# 情绪：名字 → (主形状, 颜色, 额外形状[(形状, 颜色, 亮度)])
FACES = {
    'calm': (pair('calm'), C['calm'], []),
    'happy': (pair('happy'), C['happy'], []),
    'joy': (pair('joy', dy=-0.3), C['joy'], []),
    'curious': (pair('small', 'big', dy_l=0.4, dy_r=-0.6), C['curious'], []),
    'puzzled': (pair('squint', 'calm', dy_r=-0.5), C['puzzled'], []),
    'surprised': (pair('wide'), C['surprised'], []),
    'sad': (pair('sad', dy=0.6), C['sad'], []),
    'angry': (pair('angry'), C['angry'], []),
    'sleepy': (pair('sleepy'), C['sleepy'], []),
    'blink': (pair('blink'), C['blink'], []),
    'focus': (pair('focus'), C['focus'], []),
    'shy': (pair('happy', dy=0.4, dx=1.0), C['shy'], [(BLUSH, BLUSH_COLOR, 0.55)]),
    'look_left': (pair('calm', dx=-2.5), C['look'], []),
    'look_up': (pair('calm', dy=-1.8, dx=1.0), C['look'], []),
    'anxious': (union(pair('small', dy=-0.4), oval(RX + 4.6, EY - 4.2, 0.7, 1.1)), C['anxious'], []),
    'bored': (pair('squint', dx=-2.2, dy=0.4), C['bored'], []),
    'content': (pair('closed'), C['content'], [(BLUSH, BLUSH_COLOR, 0.5)]),
    'look_up_left': (pair('calm', dx=-2.2, dy=-1.8), C['look'], []),
    'shy_away': (pair('small', dx=2.6, dy=1.0), C['shy'], [(BLUSH, BLUSH_COLOR, 0.6)]),
    # 安全状态：样子和颜色固定，不参与随机变化
    'confirm': (union(capsule(LX, EY - 2.2, LX, EY + 2.2, 1.8), capsule(RX, EY - 2.2, RX, EY + 2.2, 1.8)), C['confirm'], []),
    'error': (union(capsule(LX - 2.2, EY - 2.2, LX + 2.2, EY + 2.2, 1.4), capsule(LX - 2.2, EY + 2.2, LX + 2.2, EY - 2.2, 1.4),
                    capsule(RX - 2.2, EY - 2.2, RX + 2.2, EY + 2.2, 1.4), capsule(RX - 2.2, EY + 2.2, RX + 2.2, EY - 2.2, 1.4)), C['error'], []),
    'mute': (union(capsule(LX - 3, EY + 1, LX + 3, EY + 1, 1.3), capsule(RX - 3, EY + 1, RX + 3, EY + 1, 1.3)), C['mute'], []),
    # 有嘴的时候
    'talk_a': (union(pair('calm', dy=-2.2), talk(0.5)), C['talk'], []),
    'talk_b': (union(pair('calm', dy=-2.2), talk(0.9)), C['talk'], []),
    'talk_c': (union(pair('calm', dy=-2.2), talk(1.3)), C['talk'], []),
    'laugh': (union(pair('joy', dy=-2.6), LAUGH), C['joy'], []),
    'wow': (union(pair('wide', dy=-2.4), SMALL_O), C['surprised'], []),
}


def coverage(shape):
    """每颗像素被形状覆盖的比例 → {(c, r): 0–1}。"""
    out = {}
    for c in range(GRID):
        for r in range(GRID):
            hit = 0
            for i in range(SS):
                for j in range(SS):
                    if shape(c - 0.5 + (i + 0.5) / SS, r - 0.5 + (j + 0.5) / SS):
                        hit += 1
            if hit:
                out[(c, r)] = hit / (SS * SS)
    return out


# ---------- SVG（缩略图：球半径 40，一颗 2.5） ----------

def _rects(cells, pitch, size, levels=6):
    """按亮度分档输出，每档一条路径，减少元素数量。"""
    groups = {}
    for (c, r), v in cells.items():
        lv = max(1, round(v * levels))
        groups.setdefault(lv, []).append((c, r))
    out = []
    for lv, pts in sorted(groups.items()):
        d = ''.join(f'M{(c - GRID / 2 + .5) * pitch - size / 2:.2f} {(r - GRID / 2 + .5) * pitch - size / 2:.2f}'
                    f'h{size}v{size}h-{size}z' for c, r in pts)
        out.append((lv / levels, d))
    return out


def face_svg(name, size, label, color=None, pitch=2.5, cell=2.1, radius=40, extra=''):
    shape, face_color, extras = FACES[name]
    color = color or face_color
    parts = []
    for op, d in _rects(coverage(shape), pitch, cell):
        parts.append(f'<path d="{d}" fill="{color}" opacity="{op:.2f}" filter="url(#gg)"></path>'
                     f'<path d="{d}" fill="{color}" opacity="{op:.2f}"></path>')
    for ex_shape, ex_color, ex_op in extras:
        for op, d in _rects(coverage(ex_shape), pitch, cell):
            parts.append(f'<path d="{d}" fill="{ex_color}" opacity="{op * ex_op:.2f}"></path>')
    vb = radius + 8
    return (f'<svg role="img" aria-label="{label}" viewBox="{-vb} {-vb} {2 * vb} {2 * vb}" width="{size}" height="{size}" style="color: {color}">'
            f'<use href="#gb"></use>{"".join(parts)}<use href="#gbase"></use>{extra}</svg>')


def defs():
    return ('<pattern id="gpx" x="-40" y="-40" width="2.5" height="2.5" patternUnits="userSpaceOnUse">'
            '<circle cx="1.25" cy="1.25" r=".55" fill="#9FDCFF" opacity=".10"></circle></pattern>\n'
            '<filter id="gg" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="2.2"></feGaussianBlur></filter>\n'
            '<g id="gb"><circle r="40" fill="#07090D"></circle><circle r="40" fill="url(#gpx)"></circle>'
            '<circle r="40" fill="none" stroke="#2A3345" stroke-width="1.5"></circle></g>\n'
            # 球面第 19.5 行以下被底座挡住（碗口在球心以下 2 cm）
            '<g id="gbase"><path d="M-39.0 8.75A40 40 0 0 0 39.0 8.75Z" fill="#E9E4DB"></path>'
            '<path d="M-41 8.75H41" stroke="#7FE8FF" stroke-opacity=".7" stroke-width="1.2"></path></g>')


def render_layers(name, pitch=10, size=8):
    """大图用：返回 [(亮度, 路径)]，球半径 160 时 pitch=10。"""
    shape = FACES[name][0]
    return _rects(coverage(shape), pitch, size)


def lit_cells(name):
    """Blender 用：[(列, 行, 亮度 0–1, 颜色)]，含脸红等附加形状。"""
    shape, color, extras = FACES[name]
    out = [(c, r, v, color) for (c, r), v in coverage(shape).items()]
    for ex_shape, ex_color, ex_op in extras:
        out += [(c, r, v * ex_op, ex_color) for (c, r), v in coverage(ex_shape).items()]
    return out
