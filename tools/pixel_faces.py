"""按成品分辨率绘制的像素表情。

球体正面按 5 mm 像素间距约 32 颗宽（网格 0–31 列 / 行，球心在 15.5）。
眼睛尺寸在下面的 EYE_W / EYE_H / EYE_GAP 里定义，表情用眼睛、眉毛、嘴和小符号组合出来。
改完运行 python3 tools/build_faces.py 重新生成 06、06b 两页。
"""
import math

GRID = 32
EYE_W, EYE_H, EYE_GAP = 6, 8, 4       # 定稿：一只眼睛 6×8 颗（3×4 cm），两眼间隔 4 颗
EYE_TOP = 7                           # 眼睛最上面一行
L = GRID // 2 - (2 * EYE_W + EYE_GAP) // 2   # 左眼第一列
R = L + EYE_W + EYE_GAP                      # 右眼第一列
MOUTH = EYE_TOP + EYE_H + 2                  # 嘴所在行（不被碗沿挡住）

# 情绪色：避开三种安全色（确认琥珀、出错粉、静音红）的近似色相
C = {
    'calm': '#56DEFF', 'happy': '#FFA77A', 'anxious': '#FF9F6B', 'curious': '#5CC8FF',
    'excited': '#B8F36B', 'sad': '#9FA8FF', 'bored': '#9CA3AF', 'sleepy': '#818CF8',
    'content': '#86EFAC', 'puzzled': '#F0ABFC', 'think': '#A78BFA', 'shy': '#FFBFA0',
    'confirm': '#FFC233', 'error': '#FF3D8B', 'mute': '#FF4D4D',
}
EXTRA_COLORS = {'b': ('#FF9E80', .45), 'm': ('#CFE3FF', 1)}   # 脸红（低亮度暖橘）、月亮（冷白）


# ---------- 基本形状（返回网格坐标集合） ----------

def blob(c0, r0, w, h):
    """圆角眼睛（超椭圆）。"""
    cx, cy = c0 + (w - 1) / 2, r0 + (h - 1) / 2
    return {(c, r) for c in range(c0, c0 + w) for r in range(r0, r0 + h)
            if abs((c - cx) / (w / 2)) ** 2.6 + abs((r - cy) / (h / 2)) ** 2.6 <= 1.0}


def _arc(c0, r0, w, up):
    a, b = (w - 1) / 2, max(2, w // 2 - 0.5)
    cx = c0 + a
    cells = set()
    for c in range(c0, c0 + w):
        k = b * math.sqrt(max(0, 1 - ((c - cx) / a) ** 2))
        y = r0 + b - k if up else r0 + k
        for r in range(r0, r0 + int(b) + 1):
            if abs(r - y) <= 0.75:
                cells.add((c, r))
    return cells


def hline(c0, c1, r):
    return {(c, r) for c in range(c0, c1 + 1)}


# ---------- 眼睛 ----------

def eye(kind, c0, dx=0, dy=0):
    c0, t = c0 + dx, EYE_TOP + dy
    w, h = EYE_W, EYE_H
    if kind == 'open':
        return blob(c0, t, w, h)
    if kind == 'tall':
        return blob(c0, t - 2, w, h + 2)
    if kind == 'small':
        return blob(c0 + 1, t + 1, w - 2, h - 2)
    if kind == 'dot':
        return blob(c0 + 1, t + 2, w - 2, w - 2)
    if kind == 'happy':                       # ^ 笑眼
        return _arc(c0, t + 2, w, up=True)
    if kind == 'closed':                      # ∪ 闭眼
        return _arc(c0, t + 3, w, up=False)
    if kind == 'slit':                        # 眯成一条
        return hline(c0, c0 + w - 1, t + 3) | hline(c0 + 1, c0 + w - 2, t + 4)
    if kind == 'line':
        return hline(c0, c0 + w - 1, t + 4)
    if kind == 'half':                        # 眼皮垂下一半
        return hline(c0, c0 + w - 1, t + 3) | blob(c0, t + 3, w, h - 3)
    if kind == 'star':
        cx, cy = c0 + (w - 1) / 2, t + (h - 1) / 2
        return {(c, r) for c in range(c0, c0 + w) for r in range(t, t + h)
                if abs(c - cx) + abs(r - cy) <= 3 and not (abs(c - cx) == 1.5 and abs(r - cy) == 1.5)}
    if kind == 'x':
        return {(c0 + i, t + 1 + i) for i in range(w)} | {(c0 + w - 1 - i, t + 1 + i) for i in range(w)}
    if kind == 'bar':                         # 确认状态的竖条
        return {(c, r) for c in (c0 + 2, c0 + 3) for r in range(t + 1, t + h - 1)}
    raise ValueError(kind)


def pupil(c0, where, dx=0, dy=0):
    """在睁开的眼睛上挖出 2×2 的瞳孔。"""
    c0, t = c0 + dx, EYE_TOP + dy
    pc = {'l': c0 + 1, 'c': c0 + 2, 'r': c0 + EYE_W - 3}[where[-1]]
    pr = {'u': t + 1, 'm': t + 3, 'd': t + 5}[where[0]]
    return {(c, r) for c in (pc, pc + 1) for r in (pr, pr + 1)}


def eyes(kind, dx=0, dy=0, look=None):
    cells = eye(kind, L, dx, dy) | eye(kind, R, dx, dy)
    if look:
        cells -= pupil(L, look, dx, dy) | pupil(R, look, dx, dy)
    return cells


# ---------- 眉毛 ----------

def brows(kind):
    a, b = L + 1, R + 1          # 眉毛从眼睛第二列开始，4 颗长
    top = EYE_TOP - 2
    if kind == 'flat':
        return hline(a, a + 3, top) | hline(b, b + 3, top)
    if kind == 'worried':        # 内侧上扬
        return {(a, top), (a + 1, top), (a + 2, top - 1), (a + 3, top - 1),
                (b, top - 1), (b + 1, top - 1), (b + 2, top), (b + 3, top)}
    if kind == 'angry':          # 内侧压低
        return {(a, top - 1), (a + 1, top - 1), (a + 2, top), (a + 3, top),
                (b, top), (b + 1, top), (b + 2, top - 1), (b + 3, top - 1)}
    if kind == 'raise_right':    # 左边平，右边挑起
        return hline(a, a + 3, top) | {(b, top - 1), (b + 1, top - 1), (b + 2, top - 2), (b + 3, top - 2)}
    raise ValueError(kind)


# ---------- 嘴 ----------

def mouth(kind, width=6, dx=0):
    m = MOUTH
    c0 = GRID // 2 - width // 2 + dx
    c1 = c0 + width - 1
    if kind == 'smile':
        return hline(c0 + 1, c1 - 1, m) | {(c0, m - 1), (c1, m - 1)}
    if kind == 'frown':
        return hline(c0 + 1, c1 - 1, m - 1) | {(c0, m), (c1, m)}
    if kind == 'grin':
        return hline(c0, c1, m - 1) | hline(c0 + 1, c1 - 1, m) | hline(c0 + 2, c1 - 2, m + 1)
    if kind == 'flat':
        return hline(c0, c1, m)
    if kind == 'o':
        return {(c0, m - 1), (c0 + 1, m - 1), (c0 - 1, m), (c0 + 2, m), (c0, m + 1), (c0 + 1, m + 1)}
    if kind == 'yawn':
        return (hline(c0, c0 + 1, m - 2) | hline(c0, c0 + 1, m + 2)
                | {(c0 - 1, r) for r in range(m - 1, m + 2)} | {(c0 + 2, r) for r in range(m - 1, m + 2)})
    if kind == 'wavy':
        return {(c0, m), (c0 + 1, m - 1), (c0 + 2, m), (c0 + 3, m - 1), (c0 + 4, m), (c0 + 5, m - 1)}
    if kind == 'dots':
        return {(GRID // 2 - 3 + dx, m), (GRID // 2 - 1 + dx, m), (GRID // 2 + 1 + dx, m)}
    if kind == 'smirk':
        return hline(c0, c1 - 1, m) | {(c1, m - 1)}
    if kind == 'pout':
        return {(c0 + 2, m - 1), (c0 + 3, m - 1), (c0 + 1, m)}
    raise ValueError(kind)


# ---------- 小符号（都在球面右上角，网格 23–26 列） ----------

SYMBOLS = {
    'sweat': {(25, 4), (24, 5), (25, 5), (24, 6), (25, 6)},
    'z': {(23, 3), (24, 3), (25, 3), (25, 4), (24, 5), (23, 6), (24, 6), (25, 6)},
    'question': {(24, 2), (25, 2), (26, 3), (25, 4), (24, 5), (24, 7)},
    'bang': {(25, 2), (25, 3), (25, 4), (25, 5), (25, 7)},
    'sparkle': {(25, 3), (24, 4), (25, 4), (26, 4), (25, 5)},
}
TEAR = {(L + 1, EYE_TOP + EYE_H), (L + 1, EYE_TOP + EYE_H + 1)}
BLUSH = hline(L - 2, L - 1, EYE_TOP + EYE_H) | hline(R + EYE_W, R + EYE_W + 1, EYE_TOP + EYE_H)
MOON = {(24, 3), (25, 3), (23, 4), (23, 5), (24, 6), (25, 6)}


def _face(*parts, blush=False, moon=False):
    cells = {(c, r, '#') for p in parts for c, r in p}
    if blush:
        cells |= {(c, r, 'b') for c, r in BLUSH}
    if moon:
        cells |= {(c, r, 'm') for c, r in MOON}
    return cells


S = SYMBOLS
FACES = {
    # 心情地图
    'calm': _face(eyes('open'), mouth('smile', 6)),
    'happy': _face(eyes('happy'), mouth('smile', 8)),
    'anxious': _face(brows('worried'), eyes('small'), mouth('wavy'), S['sweat']),
    'curious': _face(eyes('open', look='ur'), mouth('o', 2)),
    'excited': _face(eyes('star'), mouth('grin', 8)),
    'sad': _face(brows('worried'), eye('closed', L) | eye('closed', R), TEAR, mouth('frown', 6)),
    'bored': _face(eyes('half', dx=-1), mouth('flat', 4)),
    'sleepy': _face(eyes('closed'), mouth('o', 2), S['z']),
    'content': _face(eyes('closed'), mouth('smile', 6), blush=True),
    # 同一个“开心”
    'happy_tilt': _face(eye('open', L), eye('open', R, dy=-2), mouth('grin', 6, dx=-1)),
    'happy_look': _face(eyes('open') - {(L + 1, EYE_TOP + 1), (R + 1, EYE_TOP + 1)}, mouth('smile', 8)),
    'happy_sly': _face(eye('happy', L), eye('open', R, dx=1), mouth('smirk', 6)),
    # 同一个“疑惑”
    'puzzled_tilt': _face(eye('open', L), eye('dot', R, dy=1), mouth('wavy')),
    'puzzled_up': _face(eyes('slit', dy=-2), mouth('flat', 4), S['question']),
    'puzzled_brow': _face(brows('raise_right'), eye('small', L), eye('open', R), mouth('smirk', 6)),
    'puzzled_roll': _face(eyes('open', look='ul'), mouth('dots')),
    # 安全状态：样子和颜色固定
    'confirm': _face(eyes('bar')),
    'error': _face(eyes('x')),
    'mute': _face(eyes('line')),
    # 06b 片段
    'drift': _face(eyes('open', dx=-2, dy=-2), mouth('flat', 4, dx=-1)),
    'drowsy_lids': _face(eyes('half', dx=-2), mouth('flat', 2, dx=-1)),
    'yawn': _face(eyes('line'), mouth('yawn', 2)),
    'groggy': _face(eyes('closed'), mouth('flat', 2)),
    'wide_awake': _face(eyes('tall'), mouth('o', 2), S['bang']),
    'beam_blush': _face(eyes('happy'), mouth('grin', 8), blush=True),
    'startled': _face(eyes('dot'), mouth('o', 2)),
    'shy_away': _face(eyes('dot', dx=2, dy=2), mouth('flat', 2, dx=2), blush=True),
    'shy_peek': _face(eye('happy', L), eye('open', R, dx=1), mouth('smile', 6), blush=True),
    'frown': _face(brows('angry'), eyes('slit'), mouth('flat', 4)),
    'eyes_up': _face(eyes('open', look='uc'), mouth('dots')),
    'eureka': _face(eyes('star'), mouth('smile', 8), S['sparkle']),
    'pout': _face(eyes('half'), mouth('pout', 4, dx=1)),
    'serious': _face(brows('flat'), eyes('open'), mouth('flat', 6)),
    'worried': _face(brows('worried'), eyes('open'), mouth('flat', 4)),
    'gentle_moon': _face(eyes('closed'), mouth('smile', 6), moon=True),
}


# ---------- 输出 SVG ----------

def rects(cells, pitch, size):
    """网格坐标 → SVG 路径。pitch 是一颗的间距，size 是亮起方块的边长。"""
    return ''.join(f'M{(c - GRID / 2 + .5) * pitch - size / 2:.2f} {(r - GRID / 2 + .5) * pitch - size / 2:.2f}'
                   f'h{size}v{size}h-{size}z' for c, r in sorted(cells))


def defs():
    """每页放一次的公共定义：未点亮像素的点阵、球体底、发光滤镜。"""
    return ('<pattern id="px" x="-40" y="-40" width="2.5" height="2.5" patternUnits="userSpaceOnUse">'
            '<circle cx="1.25" cy="1.25" r=".55" fill="#9FDCFF" opacity=".13"></circle></pattern>\n'
            '<filter id="pg" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="1.4"></feGaussianBlur></filter>\n'
            '<g id="b"><circle r="40" fill="#0D1016"></circle><circle r="40" fill="url(#px)"></circle>'
            '<circle r="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-width="2"></circle></g>')


def face_svg(name, color, size, label, extra=''):
    groups = {}
    for c, r, ch in FACES[name]:
        groups.setdefault(ch, set()).add((c, r))
    parts = []
    main = rects(groups.pop('#', set()), 2.5, 2.1)
    if main:
        parts.append(f'<path d="{main}" fill="currentColor" filter="url(#pg)" opacity=".6"></path>'
                     f'<path d="{main}" fill="currentColor"></path>')
    for ch, cells in groups.items():
        fill, op = EXTRA_COLORS[ch]
        parts.append(f'<path d="{rects(cells, 2.5, 2.1)}" fill="{fill}" opacity="{op}"></path>')
    return (f'<svg role="img" aria-label="{label}" viewBox="-48 -48 96 96" width="{size}" height="{size}" '
            f'style="color: {color}"><use href="#b"></use>{"".join(parts)}{extra}</svg>')


def render_path(name, pitch=10, size=8):
    """大图用：把某个表情的主色像素输出成路径（球半径 160 时 pitch=10）。"""
    return rects({(c, r) for c, r, ch in FACES[name] if ch == '#'}, pitch, size)
