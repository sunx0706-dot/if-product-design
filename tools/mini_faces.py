"""挂坠圆顶后面的小点阵：17×17 颗、1.6 mm 间距（约 27 mm，正好在 Ø28 圆顶里）。
挂坠是凑近看的东西，比家里那颗球（5 mm 间距）更细。平时不亮，只在拿起来看、跟你说话、回到底座时睁眼几秒。
形状用毫米描述（以圆顶中心为原点），和家里那颗球的眼睛是同一套。
"""
import math

PITCH = 1.6                 # mm
N = 17
HALF = (N - 1) / 2
EYE_X = 5.6                 # 两只眼睛离中心的距离（mm）
EYE_Y = -0.6
SS = 4


def _oval(cx, cy, rx, ry):
    return lambda x, y: ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1


def _eye(kind, cx):
    cy = EYE_Y
    if kind == 'calm':
        return _oval(cx, cy, 2.9, 3.7)
    if kind == 'happy':
        a, b = _oval(cx, cy, 3.3, 3.4), _oval(cx, cy + 4.0, 3.8, 3.0)   # 月牙加粗，缩小后也认得出
        return lambda x, y: a(x, y) and not b(x, y)
    if kind == 'sleepy':
        return _oval(cx, cy + 1.4, 3.1, 0.9)
    if kind == 'wide':
        return _oval(cx, cy, 3.2, 3.9)
    raise ValueError(kind)


# 表情名 → (左眼, 右眼, 颜色)
FACES = {
    'calm': ('calm', 'calm', '#56DEFF'),
    'happy': ('happy', 'happy', '#FFB38A'),
    'sleepy': ('sleepy', 'sleepy', '#7E86E8'),
    'surprised': ('wide', 'wide', '#E6FBFF'),
    'charging': (None, None, '#34D399'),     # 放在底座上、没充满：小电池按电量从下往上填满
    'charged': (None, None, '#8F96F0'),      # 充满了：闭上眼睛、盖上被子睡觉，整体很暗（不显眼）
}
CHARGE_LEVEL = 0.6
CHARGED_DIM = 0.45         # 充满后整体亮度：放在底座上不抢眼


def _charging(level):
    """竖着的小电池：外框 5×9 颗，顶上一颗小帽，里面按电量填满（最上面一格在呼吸，这里画成半亮）。"""
    out = {}
    c0, c1, r0, r1 = 6, 10, 4, 12
    for c in range(c0, c1 + 1):
        for r in range(r0, r1 + 1):
            if c in (c0, c1) or r in (r0, r1):
                out[(c, r)] = 0.45
    for c in (7, 8, 9):
        out[(c, r0 - 1)] = 0.45
    inner = list(range(r1 - 1, r0, -1))               # 从下往上
    filled = level * len(inner)
    for i, r in enumerate(inner):
        v = 1.0 if i + 1 <= filled else (0.5 if i < filled else 0)
        if v:
            for c in (7, 8, 9):
                out[(c, r)] = v
    return out


def _charged():
    """充满了：两只闭着的眼睛（︶ 形的细弧，像安心睡着）+ 下面盖着一床被子（上沿有一道翻边、被面上一条条斜纹），都很暗。"""
    out = {}
    for cx in (-EYE_X, EYE_X):                        # 闭着的眼睛：一条往下弯的弧，两头低一点
        for c in range(N):
            x = (c - HALF) * PITCH - cx
            if abs(x) > 2.6:
                continue
            r = round(HALF + (EYE_Y + 2.2 - 0.22 * x * x) / PITCH)
            out[(c, r)] = 1.0
    for c in range(N):                                 # 被子：从第 11 行往下盖住，上沿翻边亮一点，被面淡淡的斜纹
        for r in range(11, N):
            x0, y0 = (c - HALF) * PITCH, (r - HALF) * PITCH
            if math.hypot(x0, y0) > 13.2:
                continue
            if r == 11:
                v = 0.8
            else:
                v = 0.45 if (c + r) % 3 else 0.65
            out[(c, r)] = v
    return {k: v * CHARGED_DIM for k, v in out.items()}


def cells(name):
    """{(列, 行): 亮度 0–1}，列行从 0 开始，中心是 (HALF, HALF)。"""
    if name == 'charging':
        return _charging(CHARGE_LEVEL)
    if name == 'charged':
        return _charged()
    l, r, _ = FACES[name]
    shapes = (_eye(l, -EYE_X), _eye(r, EYE_X))
    out = {}
    for c in range(N):
        for rr in range(N):
            x0, y0 = (c - HALF) * PITCH, (rr - HALF) * PITCH
            if math.hypot(x0, y0) > 13.6:
                continue
            hit = sum(any(f(x0 + ((i + 0.5) / SS - 0.5) * PITCH, y0 + ((j + 0.5) / SS - 0.5) * PITCH) for f in shapes)
                      for i in range(SS) for j in range(SS))
            if hit:
                out[(c, rr)] = hit / (SS * SS)
    return out


def color(name):
    return FACES[name][2]


def svg_paths(name, cx, cy, dome_r, glow_filter=None, op=1.0):
    """把小眼睛画在圆顶上：dome_r 是圆顶半径（画面单位，对应 14 mm）。"""
    k = dome_r / 14.0
    pitch = PITCH * k
    size = pitch * 0.8
    col = color(name)
    out = []
    for (c, r), v in cells(name).items():
        x = cx + (c - HALF) * pitch - size / 2
        y = cy + (r - HALF) * pitch - size / 2
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}" rx="{size * .25:.1f}" fill="{col}" opacity="{v * op:.2f}"></rect>')
    body = ''.join(out)
    if glow_filter:
        return f'<g filter="url(#{glow_filter})" opacity=".7">{body}</g>{body}'
    return body
