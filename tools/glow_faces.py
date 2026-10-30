"""第二版表情：只有眼睛、没有嘴，靠眼睛的形状、角度、开合表达情绪。

和 pixel_faces.py 的区别：
- 形状用连续的几何（椭圆、月牙、眼皮切线）描述，再按每颗像素被覆盖的比例算亮度（0–1），
  边缘的灯珠只亮一部分，配合扩散膜就是柔和的光边，而不是一格一格的锯齿。
- 网格和成品一致：球面正面约 32 颗宽，5 mm 一颗，球心在 (15.5, 15.5)。

坐标：x 向右、y 向下，单位是「颗」。左眼 / 右眼的中心见 LX、RX、EY。
"""
import math

GRID = 32
LX, RX, EY = 9.0, 22.0, 12.0     # 两只眼睛的中心（中间空 4 列）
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


def squircle(cx, cy, rx, ry, rot=0.0, n=2.4):
    """圆角方块（超椭圆）：效果图里眼睛的样子——上下左右几乎是直边，四个角圆过去。"""
    a = math.radians(rot)
    ca, sa = math.cos(a), math.sin(a)

    def inside(x, y):
        dx, dy = x - cx, y - cy
        u, v = dx * ca + dy * sa, -dx * sa + dy * ca
        return abs(u / rx) ** n + abs(v / ry) ** n <= 1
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


# ---------- 参数化的眼睛（和固件 firmware/face/face_engine.c 是同一套算法） ----------
# 每只眼睛不是一张图，而是一组数：位置、大小、圆角、旋转、上下眼皮、月牙切口、高光小洞、外侧暗灯。
# 换表情时固件把这些数从旧表情慢慢变到新表情，眼睛就会连续地变形、移动——不是两张图之间淡入淡出。
# 「没有眼皮 / 没有切口」也用数表示（放在眼睛外面很远的地方），这样变过来变过去都是连续的。

NONE_TOP, NONE_BOT, NONE_LO, NONE_HI = -6.0, 6.0, 9.0, -9.0     # 上眼皮、下眼皮、下切口、上切口「不起作用」时的位置
EYE_FIELDS = ('cx', 'cy', 'rx', 'ry', 'n', 'rot', 'top_off', 'top_slope', 'bot_off', 'bot_slope',
              'lo_dy', 'lo_rx', 'lo_ry', 'hi_dy', 'hi_rx', 'hi_ry', 'hole_dx', 'hole_dy', 'hole_rx', 'hole_ry', 'glow', 'glow_dx')
MOUTH_FIELDS = ('cx', 'cy', 'rx', 'ry', 'top_off', 'hole_rx', 'hole_ry', 'notch')


class Eye:
    """一只眼睛。坐标单位「格」，相对眼睛中心：眼皮 / 切口 / 高光的位置都相对 (cx, cy)。"""
    def __init__(self, cx, cy, rx=4.5, ry=3.6, n=2.4, rot=0.0, top_off=NONE_TOP, top_slope=0.0, bot_off=NONE_BOT, bot_slope=0.0,
                 lo_dy=NONE_LO, lo_rx=5.0, lo_ry=3.8, hi_dy=NONE_HI, hi_rx=5.0, hi_ry=3.6,
                 hole_dx=0.0, hole_dy=0.0, hole_rx=0.0, hole_ry=0.0, glow=0.0, glow_dx=-5.0):
        for k in EYE_FIELDS:
            setattr(self, k, float(locals()[k]))

    def values(self):
        return [getattr(self, k) for k in EYE_FIELDS]


class Mouth:
    def __init__(self, cx=None, cy=None, rx=0.0, ry=0.0, top_off=-9.0, hole_rx=0.0, hole_ry=0.0, notch=0.0):
        self.cx = MX if cx is None else cx
        self.cy = MY if cy is None else cy
        self.rx, self.ry, self.top_off, self.hole_rx, self.hole_ry, self.notch = rx, ry, top_off, hole_rx, hole_ry, notch

    def values(self):
        return [float(getattr(self, k)) for k in MOUTH_FIELDS]


def eye_inside(e, x, y):
    """(x, y) 在不在这只眼睛里（固件 face_engine.c 里的 eye_inside 一模一样）。"""
    if e.rx < 0.05 or e.ry < 0.05:
        return False
    dx, dy = x - e.cx, y - e.cy
    a = math.radians(e.rot)
    u, v = dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)
    if abs(u / e.rx) ** e.n + abs(v / e.ry) ** e.n > 1:
        return False
    if dy < e.top_off + e.top_slope * dx or dy > e.bot_off + e.bot_slope * dx:
        return False
    if (dx / e.lo_rx) ** 2 + ((dy - e.lo_dy) / e.lo_ry) ** 2 <= 1:
        return False
    if (dx / e.hi_rx) ** 2 + ((dy - e.hi_dy) / e.hi_ry) ** 2 <= 1:
        return False
    if e.hole_rx > 0.05 and ((dx - e.hole_dx) / e.hole_rx) ** 2 + ((dy - e.hole_dy) / e.hole_ry) ** 2 <= 1:
        return False
    return True


def glow_inside(e, x, y):
    """眼睛外侧那一列暗灯：宽 1 格、高 3 格，紧挨着眼睛外边。"""
    gx = e.cx + e.glow_dx
    return e.glow > 0 and e.rx >= 0.05 and gx - 0.5 <= x < gx + 0.5 and e.cy - 1.5 <= y < e.cy + 1.5


def mouth_inside(m, x, y):
    if m.rx < 0.05 or m.ry < 0.05:
        return False
    dx, dy = x - m.cx, y - m.cy
    if (dx / m.rx) ** 2 + (dy / m.ry) ** 2 > 1 or dy < m.top_off:
        return False
    if m.notch > 0.01:            # 嘟嘴：左边正中间往里凹一块，像个「3」
        a, b = (dx + m.rx) / (m.rx * 0.95 * m.notch), dy / (m.ry * 0.3 * m.notch)
        if a * a + b * b <= 1:
            return False
    return not (m.hole_rx > 0.05 and (dx / m.hole_rx) ** 2 + (dy / m.hole_ry) ** 2 <= 1)


SIDE_GLOW = 0.45                  # 外侧那 3 颗的亮度（相对眼睛）


def eye_params(kind, cx, cy, s=1.0, mirror=False):
    """一只眼睛的各种样子（以左眼为准，右眼镜像）。眼睛 9×7 颗的圆角方块（按效果图）。"""
    rx, ry = 4.5 * s, 3.6 * s
    if kind == 'calm':          # 端正的圆角方块，外侧多 3 颗暗灯
        e = Eye(cx, cy, rx, ry, glow=SIDE_GLOW)
    elif kind == 'wide':        # 惊讶：睁大
        e = Eye(cx, cy - 0.4, rx, ry * 1.12)
    elif kind == 'happy':       # 月牙：下面切掉一块
        e = Eye(cx, cy, rx, ry, n=2.0, lo_dy=3.5 * s, lo_rx=rx * 1.1, lo_ry=ry * 1.0)
    elif kind == 'joy':         # 大笑：更弯、更粗的月牙
        e = Eye(cx, cy - 0.4, rx * 1.05, ry * 1.1, n=2.0, lo_dy=3.6 * s, lo_rx=rx * 1.06, lo_ry=ry * 0.95)
    elif kind == 'closed':      # 闭眼微笑：上面切掉一块，剩一道向下弯的 ∪
        e = Eye(cx, cy + 0.6, rx, ry * 0.9, n=2.0, hi_dy=-2.6 * s, hi_rx=rx * 1.08, hi_ry=ry)
    elif kind == 'sleepy':      # 困：压成细长一条，往下垂
        e = Eye(cx, cy + 1.4, rx * 1.05, 1.0 * s, n=2.0)
    elif kind == 'blink':
        e = Eye(cx, cy + 0.6, rx * 1.1, 0.65, n=2.0)
    elif kind == 'sad':         # 难过：内侧眼皮往下压
        e = Eye(cx, cy + 0.4, rx, ry * 0.95, rot=10, top_off=-1.0, top_slope=-0.45)
    elif kind == 'angry':       # 生气：内侧眼皮压低
        e = Eye(cx, cy, rx, ry, top_off=-0.3, top_slope=0.55)
    elif kind == 'squint':      # 眯眼：上眼皮压到一半
        e = Eye(cx, cy, rx, ry, top_off=-0.2)
    elif kind == 'focus':       # 专注：上下都收，像一条宽缝
        e = Eye(cx, cy, rx * 1.05, ry, top_off=-1.4, bot_off=1.4)
    elif kind == 'small':
        e = Eye(cx, cy + 0.3, rx * 0.72, ry * 0.72)
    elif kind == 'big':
        e = Eye(cx, cy - 0.3, rx * 1.15, ry * 1.2)
    elif kind == 'shine':       # 水汪汪的大眼睛：留一个高光小洞
        e = Eye(cx, cy - 0.3, rx * 1.15, ry * 1.2, hole_dx=-1.4 * s, hole_dy=-0.9 * s, hole_rx=0.9 * s, hole_ry=0.8 * s)
    elif kind == 'hidden':      # 换成符号（爱心、星星…）时，眼睛缩成一个点藏起来
        e = Eye(cx, cy, 0.0, 0.0)
    else:
        raise ValueError(kind)
    if mirror:
        e.rot, e.top_slope, e.bot_slope, e.hole_dx, e.glow_dx = -e.rot, -e.top_slope, -e.bot_slope, -e.hole_dx, -e.glow_dx
    return e


def eye(kind, cx, cy, s=1.0, mirror=False):
    """兼容旧代码：返回形状函数。"""
    e = eye_params(kind, cx, cy, s, mirror)
    return lambda x, y: eye_inside(e, x, y)


def capsule(x0, y0, x1, y1, w):
    """两点之间的一条圆头粗线。"""
    def inside(x, y):
        dx, dy = x1 - x0, y1 - y0
        t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy or 1)))
        return math.hypot(x - x0 - t * dx, y - y0 - t * dy) <= w / 2
    return inside


def pair(kind_l, kind_r=None, dx=0.0, dy=0.0, dy_l=0.0, dy_r=0.0, s_l=1.0, s_r=1.0):
    """两只眼睛的参数 (左, 右)。"""
    kind_r = kind_r or kind_l
    return eye_params(kind_l, LX + dx, EY + dy + dy_l, s_l), eye_params(kind_r, RX + dx, EY + dy + dy_r, s_r, mirror=True)



BLUSH = union(oval(LX - 1.2, EY + 5.2, 1.9, 0.8), oval(RX + 1.2, EY + 5.2, 1.9, 0.8))

# 嘴：平时没有，只在说话或强烈情绪时短暂出现
MX, MY = (LX + RX) / 2, 15.6


def talk(h):                     # 说话：随声音一张一合的小嘴
    return Mouth(MX, MY, 1.6, h)


LAUGH = Mouth(MX, MY - 0.8, 2.4, 2.0, top_off=0.0)             # 大笑：张开的半圆
SMALL_O = Mouth(MX, MY, 1.4, 1.5, hole_rx=0.55, hole_ry=0.6)   # 惊讶：小圆嘴
POUT = Mouth(MX, MY + 0.2, 0.9, 0.7)                           # 委屈：小嘴
YAWN = Mouth(MX, MY - 0.2, 1.7, 1.9)                           # 打哈欠：大圆嘴


# 情绪色：同一个家族的柔和发光色，避开琥珀黄、粉红、正红（留给安全状态）
C = {
    'anxious': '#9AD9FF', 'bored': '#9CA3AF', 'content': '#86EFAC',
    'confirm': '#FFC233', 'error': '#FF3D8B', 'mute': '#FF4D4D',
    'calm': '#56DEFF', 'happy': '#FFB38A', 'joy': '#C6F68D', 'shy': '#FFC4A8', 'curious': '#6FD0FF',
    'puzzled': '#C9A7FF', 'surprised': '#E6FBFF', 'sad': '#8FA2FF', 'angry': '#FF9A5C', 'focus': '#B5F2FF',
    'sleepy': '#7E86E8', 'blink': '#56DEFF', 'look': '#56DEFF', 'talk': '#56DEFF',   # 平时的眼睛：浅青（#56DEFF）和青蓝（#2ED3FF）各一半
}

# ---------- 第二批：带符号的表情（爱心、星星、眼泪、汗、问号、zzz…） ----------

def polygon(pts):
    def inside(x, y):
        hit = False
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
                hit = not hit
        return hit
    return inside


def heart(cx, cy, r):
    def inside(x, y):
        u, v = (x - cx) / r, -(y - cy) / r + 0.25
        return (u * u + v * v - 1) ** 3 - u * u * v ** 3 <= 0
    return inside


def star(cx, cy, R, ratio=0.45, rot=-90):
    pts = []
    for i in range(10):
        a = math.radians(rot + i * 36)
        rr = R if i % 2 == 0 else R * ratio
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return polygon(pts)


def spiral(cx, cy, turns=1.25, r_max=4.0, w=0.85, mirror=False):
    segs, pts = 28, []
    for i in range(segs + 1):
        t = i / segs
        a = t * turns * 2 * math.pi * (-1 if mirror else 1)
        r = 0.4 + t * (r_max - 0.4)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return union(*[capsule(x0, y0, x1, y1, w) for (x0, y0), (x1, y1) in zip(pts, pts[1:])])


def drop(cx, cy, s=1.0):
    """水滴：下圆上尖（眼泪、汗）。"""
    return union(oval(cx, cy, 0.95 * s, 1.0 * s), polygon([(cx - 0.8 * s, cy - 0.4 * s), (cx + 0.8 * s, cy - 0.4 * s), (cx, cy - 2.0 * s)]))


def stroke(points, w=1.0):
    return union(*[capsule(x0, y0, x1, y1, w) for (x0, y0), (x1, y1) in zip(points, points[1:])])


# 符号放在右眼右上方、球面能完整看到的位置（列约 23–27、行约 2–8）
SX, SY = RX + 3.2, EY - 7.4
QUESTION = union(stroke([(SX - 1.2, SY + 0.6), (SX - 0.7, SY - 0.4), (SX + 0.5, SY - 0.6), (SX + 1.2, SY + 0.2),
                         (SX + 0.9, SY + 1.2), (SX, SY + 1.8), (SX, SY + 2.8)], 0.9), oval(SX, SY + 4.2, 0.55, 0.55))
EXCLAIM = union(capsule(SX, SY - 0.6, SX, SY + 2.8, 1.0), oval(SX, SY + 4.3, 0.6, 0.6))
DOTS = union(*[oval(MX - 2.4 + 2.4 * i, MY + 0.4, 0.6, 0.6) for i in range(3)])
THINK_DOTS = union(oval(SX - 1.6, SY + 4.0, 0.5, 0.5), oval(SX - 0.2, SY + 2.4, 0.7, 0.7), oval(SX + 1.6, SY + 0.4, 0.95, 0.95))
ZZZ = union(stroke([(SX - 2.4, SY + 3.4), (SX - 0.8, SY + 3.4), (SX - 2.4, SY + 4.9), (SX - 0.8, SY + 4.9)], 0.6),
            stroke([(SX - 0.2, SY - 0.4), (SX + 2.2, SY - 0.4), (SX - 0.2, SY + 1.9), (SX + 2.2, SY + 1.9)], 0.75))
# 有眼泪、有嘴的表情把眼睛抬高（和说话时一样），下面留出位置
UP = -2.2
TEARS = union(drop(LX + 1.6, EY + UP + 5.4, 0.8), drop(RX - 1.6, EY + UP + 5.4, 0.8))
STREAMS = union(capsule(LX + 1.8, EY + UP + 2.6, LX + 1.8, EY + UP + 6.6, 1.1), capsule(RX - 1.8, EY + UP + 2.6, RX - 1.8, EY + UP + 6.6, 1.1))
SWEAT = drop(SX, SY + 2.8, 0.9)
SMIRK = stroke([(MX - 1.2, MY + 0.3), (MX + 0.6, MY + 0.3), (MX + 1.6, MY - 0.5)], 0.8)
KISS_HEART = heart(RX + 3.4, EY + 3.6, 1.4)
def big_question(cx, cy):
    """眼睛那么大的问号：高约 8 格。"""
    return union(stroke([(cx - 2.0, cy - 1.9), (cx - 1.4, cy - 3.3), (cx, cy - 3.8), (cx + 1.5, cy - 3.3), (cx + 2.0, cy - 2.0),
                         (cx + 1.4, cy - 0.8), (cx, cy - 0.1), (cx, cy + 0.8)], 1.5), oval(cx, cy + 3.3, 0.9, 0.9))


def big_exclaim(cx, cy):
    """眼睛那么大的感叹号：上粗下细的一竖（像水滴倒过来）+ 隔开一格的圆点。"""
    return union(polygon([(cx - 1.5, cy - 3.6), (cx + 1.5, cy - 3.6), (cx + 0.6, cy + 1.0), (cx - 0.6, cy + 1.0)]),
                 oval(cx, cy - 3.6, 1.5, 0.9), oval(cx, cy + 3.7, 1.35, 1.35))


def pixels(cells):
    """按格子画（一格一颗灯）：cells 里每个 (列, 行) 整格点亮。"""
    return lambda x, y: (round(x), round(y)) in cells


def pucker(c0, r0):
    """嘟起来的嘴：3 列 × 5 行的「3」，左上角在 (c0, r0)。"""
    return pixels({(c0, r0), (c0 + 1, r0), (c0 + 2, r0 + 1), (c0, r0 + 2), (c0 + 1, r0 + 2), (c0 + 2, r0 + 3),
                   (c0, r0 + 4), (c0 + 1, r0 + 4)})


SUNGLASSES = union(polygon([(LX - 4.6, EY - 2.6), (LX + 4.0, EY - 2.6), (LX + 3.2, EY + 2.4), (LX - 3.6, EY + 2.4)]),
                   polygon([(RX - 4.0, EY - 2.6), (RX + 4.6, EY - 2.6), (RX + 3.6, EY + 2.4), (RX - 3.2, EY + 2.4)]),
                   capsule(LX + 3.8, EY - 2.0, RX - 3.8, EY - 2.0, 0.9))
SHINE = union(capsule(SX, SY, SX, SY + 2.6, 0.6), capsule(SX - 1.3, SY + 1.3, SX + 1.3, SY + 1.3, 0.6))
TEAR_COLOR, SWEAT_COLOR, HEART_COLOR, STAR_COLOR = '#8FD3FF', '#A8E6FF', '#FF9EB8', '#FFF0B8'

C.update({'love': HEART_COLOR, 'starry': STAR_COLOR, 'dizzy': '#C9A7FF', 'cry': '#8FA2FF', 'speechless': '#A7B0C0',
          'cool': '#56DEFF', 'cute': '#9BE7FF', 'scared': '#B8C4FF', 'proud': '#B9F5C8', 'pout': '#FFC4A8'})





def sparkle(cx, cy, r):
    """一颗闪光：细长的十字。"""
    return union(capsule(cx, cy - r, cx, cy + r, 0.55), capsule(cx - r * 0.7, cy, cx + r * 0.7, cy, 0.55))


def note(cx, cy, s=1.0):
    """一个音符：圆头 + 竖杆 + 小旗。"""
    return union(oval(cx, cy, 1.0 * s, 0.8 * s, -20), capsule(cx + 0.85 * s, cy - 0.2 * s, cx + 0.85 * s, cy - 3.6 * s, 0.6 * s),
                 capsule(cx + 0.85 * s, cy - 3.6 * s, cx + 2.0 * s, cy - 2.6 * s, 0.6 * s))


PUFF_COLOR = '#E8F7FF'
PUFF = union(oval(MX, MY + 1.7, 1.3, 1.0), oval(MX + 0.5, MY - 0.4, 0.9, 0.75), oval(MX + 0.9, MY - 2.0, 0.6, 0.5))   # 两眼中间往上飘
DROOL = drop(MX + 1.5, MY + 1.7, 0.8)
NOTES = union(note(SX - 0.8, SY + 4.0, 1.25), note(SX - 5.6, SY + 2.2, 1.0))
SMALL_HEART = heart(RX + 3.4, EY - 4.8, 1.5)
SPARKLES = union(sparkle(SX + 0.6, SY + 1.4, 2.2), sparkle(LX - 5.0, EY - 4.6, 1.6))
C.update({'sorry': '#9FB4E8', 'determined': '#FFB86B', 'yummy': '#FFD08A', 'music': '#B9A7FF', 'excited': '#FFE07A'})


# 大墨镜：两片镜片各盖住一只眼睛还多一圈，中间一道鼻梁
BIG_SUNGLASSES = union(polygon([(LX - 5.6, EY - 3.4), (LX + 4.6, EY - 3.4), (LX + 3.8, EY + 3.0), (LX - 4.6, EY + 3.0)]),
                       polygon([(RX - 4.6, EY - 3.4), (RX + 5.6, EY - 3.4), (RX + 4.6, EY + 3.0), (RX - 3.8, EY + 3.0)]),
                       capsule(LX + 4.4, EY - 2.6, RX - 4.4, EY - 2.6, 1.1))


# ---------- 所有表情 ----------
# 每个表情：两只眼睛的参数、嘴的参数、主色、符号（换掉眼睛的爱心 / 星星…，用主色画）、附加形状（脸红、眼泪…，各有颜色和亮度）、是不是安全状态
SPEC = {}


def face(name, eyes, color, mouth=None, symbol=None, overlays=(), safety=False):
    SPEC[name] = dict(l=eyes[0], r=eyes[1], mouth=mouth or Mouth(), color=color, symbol=symbol, overlays=list(overlays), safety=safety)


def hidden():
    return pair('hidden')


face('calm', pair('calm'), C['calm'])
face('happy', pair('happy'), C['happy'])
face('joy', pair('joy', dy=-0.3), C['joy'])
face('curious', pair('small', 'big', dy_l=0.4, dy_r=-0.6), C['curious'])
face('puzzled', pair('squint', 'calm', dy_r=-0.5), C['puzzled'])
face('surprised', pair('wide'), C['surprised'])
face('sad', pair('sad', dy=0.6), C['sad'])
face('angry', pair('angry'), C['angry'])
face('sleepy', pair('sleepy'), C['sleepy'])
face('blink', pair('blink'), C['blink'])
face('focus', pair('focus'), C['focus'])
face('shy', pair('happy', dy=0.4, dx=1.0), C['shy'], overlays=[(BLUSH, BLUSH_COLOR, 0.55)])
face('look_left', pair('calm', dx=-2.5), C['look'])
face('look_up', pair('calm', dy=-1.8, dx=1.0), C['look'])
face('anxious', pair('small', dy=-0.4), C['anxious'], overlays=[(oval(RX + 4.6, EY - 4.2, 0.7, 1.1), C['anxious'], 1.0)])
face('bored', pair('squint', dx=-2.2, dy=0.4), C['bored'])
face('content', pair('closed'), C['content'], overlays=[(BLUSH, BLUSH_COLOR, 0.5)])
face('look_up_left', pair('calm', dx=-2.2, dy=-1.8), C['look'])
face('shy_away', pair('small', dx=2.6, dy=1.0), C['shy'], overlays=[(BLUSH, BLUSH_COLOR, 0.6)])
# 安全状态：样子和颜色固定，立刻出现
face('confirm', hidden(), C['confirm'], safety=True,
     symbol=union(capsule(LX, EY - 2.2, LX, EY + 2.2, 1.8), capsule(RX, EY - 2.2, RX, EY + 2.2, 1.8)))
face('error', hidden(), C['error'], safety=True,
     symbol=union(capsule(LX - 2.2, EY - 2.2, LX + 2.2, EY + 2.2, 1.4), capsule(LX - 2.2, EY + 2.2, LX + 2.2, EY - 2.2, 1.4),
                  capsule(RX - 2.2, EY - 2.2, RX + 2.2, EY + 2.2, 1.4), capsule(RX - 2.2, EY + 2.2, RX + 2.2, EY - 2.2, 1.4)))
face('mute', hidden(), C['mute'], safety=True,
     symbol=union(capsule(LX - 3, EY + 1, LX + 3, EY + 1, 1.3), capsule(RX - 3, EY + 1, RX + 3, EY + 1, 1.3)))
# 说话（固件里说话时是连续变化的嘴，这三个是给设计稿看的三档）
face('talk_a', pair('calm', dy=-2.2), C['talk'], mouth=talk(0.5))
face('talk_b', pair('calm', dy=-2.2), C['talk'], mouth=talk(0.9))
face('talk_c', pair('calm', dy=-2.2), C['talk'], mouth=talk(1.3))
face('laugh', pair('joy', dy=-2.6), C['joy'], mouth=LAUGH)
face('wow', pair('wide', dy=-2.4), C['surprised'], mouth=SMALL_O)
# 带符号的
face('love', hidden(), C['love'], symbol=union(heart(LX, EY, 3.6), heart(RX, EY, 3.6)))
face('starry', hidden(), C['starry'], symbol=union(star(LX, EY, 4.4), star(RX, EY, 4.4)))
face('dizzy', hidden(), C['dizzy'], symbol=union(spiral(LX, EY), spiral(RX, EY, mirror=True)))
face('wink', (eye_params('closed', LX, EY), eye_params('calm', RX, EY, mirror=True)), C['happy'])
face('kiss', pair('closed', dy=UP), C['happy'], mouth=Mouth(MX, MY + 0.3, 1.05, 1.55, notch=1.0))   # 闭眼、嘴嘟出来（说话时这张嘴跟着动）
face('cry', pair('sad', dy=UP), C['cry'], overlays=[(STREAMS, TEAR_COLOR, 0.9)])
face('moved', pair('shine', dy=UP), C['cute'], overlays=[(TEARS, TEAR_COLOR, 0.9)])
face('lol', pair('joy', dy=-2.6), C['joy'], mouth=LAUGH,
     overlays=[(union(drop(LX - 3.6, EY - 0.4, 0.8), drop(RX + 3.6, EY - 0.4, 0.8)), TEAR_COLOR, 0.9)])
face('awkward', pair('squint', dx=1.6), C['calm'], overlays=[(SWEAT, SWEAT_COLOR, 0.95)])
face('speechless', pair('focus', dx=-1.6, dy=UP), C['speechless'], overlays=[(DOTS, C['speechless'], 1.0)])
face('thinking', pair('calm', dx=-1.8, dy=-1.6), C['puzzled'], overlays=[(THINK_DOTS, C['puzzled'], 0.9)])
face('question', hidden(), C['puzzled'], symbol=union(big_question(LX, EY), big_question(RX, EY)))      # 两只眼睛变成两个问号
face('exclaim', hidden(), C['surprised'], symbol=union(big_exclaim(LX, EY), big_exclaim(RX, EY)))       # 两只眼睛变成两个感叹号
face('sleeping', pair('closed', dy=0.8), C['sleepy'], overlays=[(ZZZ, C['sleepy'], 0.85)])
face('yawn', pair('sleepy', dy=-2.6), C['sleepy'], mouth=YAWN)
face('cute', pair('shine'), C['cute'], overlays=[(BLUSH, BLUSH_COLOR, 0.45)])
face('scared', pair('small', s_l=0.8, s_r=0.8), C['scared'], overlays=[(SWEAT, SWEAT_COLOR, 0.9)])
face('cool', hidden(), C['cool'], symbol=BIG_SUNGLASSES)                                                 # 大墨镜
face('proud', pair('closed', dy=-0.6), C['proud'], overlays=[(SHINE, '#FFFFFF', 0.8)])
face('smug', (eye_params('squint', LX, EY + UP), eye_params('happy', RX, EY + UP, mirror=True)), C['happy'],
     overlays=[(SMIRK, C['happy'], 1.0)])
face('pout', pair('sad', dy=UP, s_l=0.85, s_r=0.85), C['pout'], mouth=POUT, overlays=[(BLUSH, BLUSH_COLOR, 0.5)])
face('listening', pair('big', dy=-0.6), C['calm'])
face('working', pair('focus', dy=UP), C['focus'], overlays=[(DOTS, C['focus'], 1.0)])
# 第三批：对话和家里场景里常用、前面缺的
face('sorry', pair('sad', dy=1.2, s_l=0.9, s_r=0.9), C['sorry'], overlays=[(SWEAT, SWEAT_COLOR, 0.9)])       # 抱歉：低头、一滴汗
face('relieved', pair('closed', dy=0.4), C['content'], overlays=[(PUFF, PUFF_COLOR, 0.85)])                  # 松了口气：闭眼，嘴边呼出一口气
face('determined', pair('angry', dy=-0.4, s_l=1.05, s_r=1.05), C['determined'], overlays=[(SHINE, '#FFFFFF', 0.85)])   # 加油：眼神坚定，一颗亮光
face('yummy', pair('happy', dy=UP), C['yummy'], mouth=Mouth(MX, MY - 0.8, 2.0, 1.6, top_off=0.0),
     overlays=[(DROOL, TEAR_COLOR, 0.9)])                                                                     # 好吃：笑眯眯，嘴角流口水
face('music', pair('closed', dy=0.2, dx=-1.0), C['music'], overlays=[(NOTES, C['music'], 0.95)])            # 陶醉：闭着眼，旁边飘两个音符
face('thanks', pair('closed', dy=-0.2), C['happy'], overlays=[(BLUSH, BLUSH_COLOR, 0.5), (SMALL_HEART, HEART_COLOR, 0.95)])   # 谢谢：闭眼笑，一颗小爱心
face('hmph', pair('angry', dx=1.6, dy=0.4, s_l=0.9, s_r=0.9), C['angry'], overlays=[(BLUSH, BLUSH_COLOR, 0.55)])   # 哼：扭过头去，脸有点红
face('excited', pair('shine', dy=-0.4), C['excited'], overlays=[(SPARKLES, STAR_COLOR, 0.95)])                # 期待：眼睛睁大，旁边闪闪的


def main_shape(sp):
    """眼睛 + 嘴 + 符号合起来的主形状（用主色画）。"""
    l, r, m, sym = sp['l'], sp['r'], sp['mouth'], sp['symbol']
    return lambda x, y: eye_inside(l, x, y) or eye_inside(r, x, y) or mouth_inside(m, x, y) or bool(sym and sym(x, y))


def glow_shape(sp):
    return lambda x, y: glow_inside(sp['l'], x, y) or glow_inside(sp['r'], x, y)


def _compat(sp):
    extras = list(sp['overlays'])
    if sp['l'].glow > 0 or sp['r'].glow > 0:
        extras.insert(0, (glow_shape(sp), sp['color'], max(sp['l'].glow, sp['r'].glow)))
    return main_shape(sp), sp['color'], extras


# 兼容旧代码：名字 → (主形状, 颜色, 额外形状[(形状, 颜色, 亮度)])
FACES = {name: _compat(sp) for name, sp in SPEC.items()}

# 中文名（展示用）
NAMES = {'calm': '平静', 'happy': '开心', 'joy': '大笑', 'curious': '好奇', 'puzzled': '疑惑', 'surprised': '惊讶', 'sad': '难过',
         'angry': '生气', 'sleepy': '困', 'blink': '眨眼', 'focus': '专注', 'shy': '害羞', 'look_left': '看左边', 'look_up': '看上面',
         'anxious': '着急', 'bored': '无聊', 'content': '满足', 'look_up_left': '往左上看', 'shy_away': '害羞躲开',
         'confirm': '等你确认', 'error': '出错', 'mute': '静音', 'talk_a': '说话·小', 'talk_b': '说话·中', 'talk_c': '说话·大',
         'laugh': '哈哈大笑', 'wow': '哇', 'love': '爱心眼', 'starry': '星星眼', 'dizzy': '晕乎乎', 'wink': '眨一只眼', 'kiss': '亲亲',
         'cry': '大哭', 'moved': '感动', 'lol': '笑哭', 'awkward': '尴尬', 'speechless': '无语', 'thinking': '思考', 'question': '问号',
         'exclaim': '发现了', 'sleeping': '睡着了', 'yawn': '打哈欠', 'cute': '卖萌', 'scared': '害怕', 'cool': '酷', 'proud': '得意',
         'smug': '坏笑', 'pout': '委屈', 'listening': '认真听', 'working': '办事中',
         'sorry': '抱歉', 'relieved': '松了口气', 'determined': '加油', 'yummy': '好吃', 'music': '陶醉', 'thanks': '谢谢',
         'hmph': '哼', 'excited': '期待'}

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
            '<path d="M-41 8.75H41" stroke="#56DEFF" stroke-opacity=".7" stroke-width="1.2"></path></g>')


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
