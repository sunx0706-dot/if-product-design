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


# ---------- 一只眼睛的各种样子（以左眼为准，右眼镜像） ----------

def eye(kind, cx, cy, s=1.0, mirror=False):
    m = -1 if mirror else 1
    rx, ry = 4.5 * s, 3.6 * s      # 一只眼睛 9×7 颗、四角切得比较圆（按效果图：每行 6/8/9/9/9/8/6 颗，角上那几颗暗一些）
    if kind == 'calm':          # 端正的圆角方块
        return squircle(cx, cy, rx, ry)
    if kind == 'wide':          # 惊讶：睁圆
        return squircle(cx, cy - 0.4, rx, ry * 1.12)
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
        return both(squircle(cx, cy + 0.4, rx, ry * 0.95, 10 * m), below(cx, cy - 0.6, -0.45 * m))
    if kind == 'angry':         # 生气：内侧眼皮压低
        return both(squircle(cx, cy, rx, ry), below(cx, cy - 0.3, 0.55 * m))
    if kind == 'squint':        # 眯眼、认真
        return both(squircle(cx, cy, rx, ry), below(cx, cy - 0.2, 0))
    if kind == 'focus':         # 专注：上下都收，像一条宽缝
        return both(both(squircle(cx, cy, rx * 1.05, ry), below(cx, cy - 1.4, 0)), above(cx, cy + 1.4, 0))
    if kind == 'small':
        return squircle(cx, cy + 0.3, rx * 0.72, ry * 0.72)
    if kind == 'big':
        return squircle(cx, cy - 0.3, rx * 1.15, ry * 1.2)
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


def side_glow(dx=0.0, dy=0.0):
    """眼睛外侧（左眼的左边、右眼的右边）中间多 3 颗暗一点的灯，像效果图里光往外渗出来一点。"""
    def cells(col, row0):
        return lambda x, y: col - 0.5 <= x < col + 0.5 and row0 - 0.5 <= y < row0 + 2.5
    edge = 5                                          # 眼睛占中心左右各 4 列，紧挨着的就是第 5 列
    row0 = round(EY + dy) - 1                         # 从中间偏上那一行往下 3 行
    return union(cells(round(LX + dx - edge), row0), cells(round(RX + dx + edge), row0))


SIDE_GLOW = 0.45                  # 外侧那 3 颗的亮度（相对眼睛）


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
    'calm': '#56DEFF', 'happy': '#FFB38A', 'joy': '#C6F68D', 'shy': '#FFC4A8', 'curious': '#6FD0FF',
    'puzzled': '#C9A7FF', 'surprised': '#E6FBFF', 'sad': '#8FA2FF', 'angry': '#FF9A5C', 'focus': '#B5F2FF',
    'sleepy': '#7E86E8', 'blink': '#56DEFF', 'look': '#56DEFF', 'talk': '#56DEFF',   # 平时的眼睛：浅青（#7FE8FF）和青蓝（#2ED3FF）各一半
}

# 情绪：名字 → (主形状, 颜色, 额外形状[(形状, 颜色, 亮度)])
FACES = {
    'calm': (pair('calm'), C['calm'], [(side_glow(0, 0), C['calm'], SIDE_GLOW)]),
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
    'look_left': (pair('calm', dx=-2.5), C['look'], [(side_glow(-2.5, 0), C['look'], SIDE_GLOW)]),
    'look_up': (pair('calm', dy=-1.8, dx=1.0), C['look'], [(side_glow(1.0, -1.8), C['look'], SIDE_GLOW)]),
    'anxious': (union(pair('small', dy=-0.4), oval(RX + 4.6, EY - 4.2, 0.7, 1.1)), C['anxious'], []),
    'bored': (pair('squint', dx=-2.2, dy=0.4), C['bored'], []),
    'content': (pair('closed'), C['content'], [(BLUSH, BLUSH_COLOR, 0.5)]),
    'look_up_left': (pair('calm', dx=-2.2, dy=-1.8), C['look'], [(side_glow(-2.2, -1.8), C['look'], SIDE_GLOW)]),
    'shy_away': (pair('small', dx=2.6, dy=1.0), C['shy'], [(BLUSH, BLUSH_COLOR, 0.6)]),
    # 安全状态：样子和颜色固定，不参与随机变化
    'confirm': (union(capsule(LX, EY - 2.2, LX, EY + 2.2, 1.8), capsule(RX, EY - 2.2, RX, EY + 2.2, 1.8)), C['confirm'], []),
    'error': (union(capsule(LX - 2.2, EY - 2.2, LX + 2.2, EY + 2.2, 1.4), capsule(LX - 2.2, EY + 2.2, LX + 2.2, EY - 2.2, 1.4),
                    capsule(RX - 2.2, EY - 2.2, RX + 2.2, EY + 2.2, 1.4), capsule(RX - 2.2, EY + 2.2, RX + 2.2, EY - 2.2, 1.4)), C['error'], []),
    'mute': (union(capsule(LX - 3, EY + 1, LX + 3, EY + 1, 1.3), capsule(RX - 3, EY + 1, RX + 3, EY + 1, 1.3)), C['mute'], []),
    # 有嘴的时候
    'talk_a': (union(pair('calm', dy=-2.2), talk(0.5)), C['talk'], [(side_glow(0, -2.2), C['talk'], SIDE_GLOW)]),
    'talk_b': (union(pair('calm', dy=-2.2), talk(0.9)), C['talk'], [(side_glow(0, -2.2), C['talk'], SIDE_GLOW)]),
    'talk_c': (union(pair('calm', dy=-2.2), talk(1.3)), C['talk'], [(side_glow(0, -2.2), C['talk'], SIDE_GLOW)]),
    'laugh': (union(pair('joy', dy=-2.6), LAUGH), C['joy'], []),
    'wow': (union(pair('wide', dy=-2.4), SMALL_O), C['surprised'], []),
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


def catchlight(kind, cx, cy, s=1.0, mirror=False):
    """大眼睛里留一个高光小洞，显得水汪汪。"""
    hx = cx - 1.4 * s * (-1 if mirror else 1)
    return minus(eye(kind, cx, cy, s, mirror), oval(hx, cy - 1.2 * s, 0.9 * s, 0.8 * s))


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
POUT = oval(MX, MY + 0.2, 0.9, 0.7)
YAWN = oval(MX, MY - 0.2, 1.7, 1.9)
SMIRK = stroke([(MX - 1.2, MY + 0.3), (MX + 0.6, MY + 0.3), (MX + 1.6, MY - 0.5)], 0.8)
KISS_HEART = heart(RX + 3.4, EY + 3.6, 1.4)
SUNGLASSES = union(polygon([(LX - 4.6, EY - 2.6), (LX + 4.0, EY - 2.6), (LX + 3.2, EY + 2.4), (LX - 3.6, EY + 2.4)]),
                   polygon([(RX - 4.0, EY - 2.6), (RX + 4.6, EY - 2.6), (RX + 3.6, EY + 2.4), (RX - 3.2, EY + 2.4)]),
                   capsule(LX + 3.8, EY - 2.0, RX - 3.8, EY - 2.0, 0.9))
SHINE = union(capsule(SX, SY, SX, SY + 2.6, 0.6), capsule(SX - 1.3, SY + 1.3, SX + 1.3, SY + 1.3, 0.6))
TEAR_COLOR, SWEAT_COLOR, HEART_COLOR, STAR_COLOR = '#8FD3FF', '#A8E6FF', '#FF9EB8', '#FFF0B8'

C.update({'love': HEART_COLOR, 'starry': STAR_COLOR, 'dizzy': '#C9A7FF', 'cry': '#8FA2FF', 'speechless': '#A7B0C0',
          'cool': '#56DEFF', 'cute': '#9BE7FF', 'scared': '#B8C4FF', 'proud': '#B9F5C8', 'pout': '#FFC4A8'})

FACES.update({
    'love': (union(heart(LX, EY, 3.6), heart(RX, EY, 3.6)), C['love'], []),                                   # 爱心眼
    'starry': (union(star(LX, EY, 4.4), star(RX, EY, 4.4)), C['starry'], []),                                 # 星星眼
    'dizzy': (union(spiral(LX, EY), spiral(RX, EY, mirror=True)), C['dizzy'], []),                            # 晕乎乎
    'wink': (union(eye('closed', LX, EY), eye('calm', RX, EY, mirror=True)), C['happy'], []),                 # 眨一只眼
    'kiss': (union(eye('closed', LX, EY), eye('closed', RX, EY, mirror=True)), C['happy'], [(KISS_HEART, HEART_COLOR, 1.0)]),  # 亲亲
    'cry': (pair('sad', dy=UP), C['cry'], [(STREAMS, TEAR_COLOR, 0.9)]),                                     # 大哭
    'moved': (union(catchlight('big', LX, EY + UP), catchlight('big', RX, EY + UP, mirror=True)), C['cute'], [(TEARS, TEAR_COLOR, 0.9)]),  # 感动
    'lol': (union(pair('joy', dy=-2.6), LAUGH), C['joy'], [(union(drop(LX - 3.6, EY - 0.4, 0.8), drop(RX + 3.6, EY - 0.4, 0.8)), TEAR_COLOR, 0.9)]),                        # 笑哭
    'awkward': (pair('squint', dx=1.6), C['calm'], [(SWEAT, SWEAT_COLOR, 0.95)]),                             # 尴尬
    'speechless': (union(pair('focus', dx=-1.6, dy=UP), DOTS), C['speechless'], []),                         # 无语
    'thinking': (pair('calm', dx=-1.8, dy=-1.6), C['puzzled'], [(side_glow(-1.8, -1.6), C['puzzled'], SIDE_GLOW), (THINK_DOTS, C['puzzled'], 0.9)]),            # 思考
    'question': (pair('squint', 'calm', dy_r=-0.5), C['puzzled'], [(QUESTION, C['puzzled'], 1.0)]),           # 疑问
    'exclaim': (pair('wide'), C['surprised'], [(EXCLAIM, C['surprised'], 1.0)]),                              # 发现了
    'sleeping': (pair('closed', dy=0.8), C['sleepy'], [(ZZZ, C['sleepy'], 0.85)]),                            # 睡着
    'yawn': (union(pair('sleepy', dy=-2.6), YAWN), C['sleepy'], []),                                         # 打哈欠
    'cute': (union(catchlight('big', LX, EY), catchlight('big', RX, EY, mirror=True)), C['cute'], [(BLUSH, BLUSH_COLOR, 0.45)]),  # 卖萌
    'scared': (pair('small', dx=0, s_l=0.8, s_r=0.8), C['scared'], [(SWEAT, SWEAT_COLOR, 0.9)]),             # 害怕
    'cool': (SUNGLASSES, C['cool'], []),                                                                      # 酷（墨镜）
    'proud': (pair('closed', dy=-0.6), C['proud'], [(SHINE, '#FFFFFF', 0.8)]),                               # 得意
    'smug': (union(eye('squint', LX, EY + UP), eye('happy', RX, EY + UP, mirror=True), SMIRK), C['happy'], []),         # 坏笑
    'pout': (union(pair('sad', dy=UP, s_l=0.85, s_r=0.85), POUT), C['pout'], [(BLUSH, BLUSH_COLOR, 0.5)]),   # 委屈撒娇
    'listening': (pair('big', dy=-0.6), C['calm'], []),                                                       # 认真在听
    'working': (union(pair('focus', dy=UP), DOTS), C['focus'], []),                                                  # 在办事
})

# 中文名（展示用）
NAMES = {'calm': '平静', 'happy': '开心', 'joy': '大笑', 'curious': '好奇', 'puzzled': '疑惑', 'surprised': '惊讶', 'sad': '难过',
         'angry': '生气', 'sleepy': '困', 'blink': '眨眼', 'focus': '专注', 'shy': '害羞', 'look_left': '看左边', 'look_up': '看上面',
         'anxious': '着急', 'bored': '无聊', 'content': '满足', 'look_up_left': '往左上看', 'shy_away': '害羞躲开',
         'confirm': '等你确认', 'error': '出错', 'mute': '静音', 'talk_a': '说话·小', 'talk_b': '说话·中', 'talk_c': '说话·大',
         'laugh': '哈哈大笑', 'wow': '哇', 'love': '爱心眼', 'starry': '星星眼', 'dizzy': '晕乎乎', 'wink': '眨一只眼', 'kiss': '亲亲',
         'cry': '大哭', 'moved': '感动', 'lol': '笑哭', 'awkward': '尴尬', 'speechless': '无语', 'thinking': '思考', 'question': '问号',
         'exclaim': '发现了', 'sleeping': '睡着了', 'yawn': '打哈欠', 'cute': '卖萌', 'scared': '害怕', 'cool': '酷', 'proud': '得意',
         'smug': '坏笑', 'pout': '委屈', 'listening': '认真听', 'working': '办事中'}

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
