"""伊芙「画给你看」：一句话生成会动的小像素画面（「给我一个 3 分钟的沙漏」「画个下雨的样子」）。

模型调用工具 show_picture：常见的直接选一个现成的（沙漏、倒计时、下雨、下雪、星空、烟花、篝火、爱心、日出、海浪、鱼缸、
呼吸练习、彩带），其他的用几个简单元素自己拼（方块、圆、圆圈、线、三角、会填满 / 漏空的方块、粒子、倒计时、几个字）。

这里把画面整理成几十到几百字节的「画面描述」（格式见 firmware/face/pixel_scene.h），放进设备命令队列；
球画成 32×32（正前方、和表情一样大），挂坠画成 17×17。设备按时间自己算每一帧（沙子按真实时间漏完，断网也走完）。

render() 是和固件 pixel_scene.c 一模一样的 Python 画法：测试拿它和 C 版逐格对比；App 和网页预览也用它出图。
"""
import base64
import math
import re
import struct

KINDS = {'rect': 1, 'circle': 2, 'ring': 3, 'line': 4, 'triangle': 5, 'fill': 6, 'particles': 7, 'countdown': 8, 'text': 9}
PARTICLES = ['rain', 'snow', 'stars', 'bubbles', 'confetti', 'fire', 'sparkle', 'fireworks']
ANIMS = ['none', 'blink', 'pulse', 'bounce', 'slide', 'spin', 'fade_in']
FILL_DIR = {'up': 0, 'down': 1, 'right': 2, 'left': 3}
FONT_CH = '0123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZ-!?.+ '
MAX_ITEMS, MAX_BYTES, MAX_PARTICLES = 24, 1024, 48
PALETTE = [(255, 90, 90), (255, 209, 102), (86, 222, 255), (124, 255, 138), (255, 140, 240)]
EYE = '#56DEFF'

PRESETS = {
    'hourglass': '沙漏（seconds = 多久漏完，比如 3 分钟填 180）',
    'countdown': '倒计时数字 + 外圈慢慢走完（seconds = 多久）',
    'rain': '下雨', 'snow': '下雪', 'stars': '星空', 'fireworks': '烟花', 'campfire': '篝火',
    'heart': '跳动的爱心', 'sunrise': '日出', 'ocean': '海浪', 'aquarium': '鱼缸（泡泡、小鱼游）',
    'breathe': '呼吸练习（圆慢慢亮起再暗下：跟着吸气 4 秒、呼气 4 秒）', 'party': '彩带派对',
}


class PixelError(ValueError):
    pass


def _rgb(v, default):
    v = (v or default or '').strip()
    m = re.fullmatch(r'#?([0-9a-fA-F]{6})', v)
    if not m:
        raise PixelError(f'颜色要写成 #RRGGBB：{v}')
    h = m.group(1)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _b(v):
    """0–1 → 0–250 的字节"""
    try:
        return max(0, min(250, round(float(v) * 250)))
    except (TypeError, ValueError):
        raise PixelError(f'坐标、大小要是 0–1 的数：{v}')


def _item(kind, color, params, anim='none', period_s=1.0, dx=0.0, dy=0.0):
    return {'kind': kind, 'rgb': color, 'params': list(params), 'anim': anim, 'period_ms': int(period_s * 1000), 'dx': dx, 'dy': dy}


def _from_json(it, main):
    """模型写的一个元素 → 内部格式（顺便检查）"""
    k = it.get('kind')
    if k not in KINDS:
        raise PixelError(f'不认识的元素 {k}')
    c = _rgb(it.get('color'), main)
    g = lambda key, d=None: it.get(key, d)
    if k == 'rect':
        p = [_b(g('x', 0)), _b(g('y', 0)), _b(g('w', 0.2)), _b(g('h', 0.2))]
    elif k in ('circle', 'ring'):
        p = [_b(g('x', 0.5)), _b(g('y', 0.5)), _b(g('r', 0.2))]
    elif k == 'line':
        p = [_b(g('x', 0)), _b(g('y', 0)), _b(g('x2', 1)), _b(g('y2', 1))]
    elif k == 'triangle':
        pts = g('points') or []
        if len(pts) != 3:
            raise PixelError('三角形要 3 个点 points: [[x,y],[x,y],[x,y]]')
        p = [_b(v) for xy in pts for v in xy[:2]]
    elif k == 'fill':
        if g('direction', 'up') not in FILL_DIR:
            raise PixelError('fill 的 direction 是 up / down / left / right')
        p = [_b(g('x', 0)), _b(g('y', 0)), _b(g('w', 1)), _b(g('h', 1)), FILL_DIR[g('direction', 'up')], _b(g('from', 0)), _b(g('to', 1))]
    elif k == 'particles':
        if g('particle') not in PARTICLES:
            raise PixelError(f'粒子种类是 {"/".join(PARTICLES)} 之一')
        p = [PARTICLES.index(g('particle')), max(1, min(MAX_PARTICLES, int(g('count', 20)))),
             _b(g('x', 0)), _b(g('y', 0)), _b(g('w', 1)), _b(g('h', 1))]
    elif k == 'countdown':
        p = [_b(g('x', 0.1)), _b(g('y', 0.35))]
    else:
        txt = ''.join(ch for ch in str(g('text', '')).upper() if ch in FONT_CH)[:8]
        if not txt:
            raise PixelError('text 只能写数字、英文大写字母和 : - ! ? . +（最多 8 个）')
        p = [_b(g('x', 0.1)), _b(g('y', 0.35))] + [ord(ch) for ch in txt]
    a = it.get('anim', 'none')
    if a not in ANIMS:
        raise PixelError(f'动画是 {"/".join(ANIMS)} 之一')
    return _item(k, c, p, a, float(it.get('period_s', 1) or 1), float(it.get('dx', 0) or 0), float(it.get('dy', 0) or 0))


# ---------- 现成的画面 ----------

def preset(name, seconds, color=None):
    c = lambda v: _rgb(color, v)
    W, Y, B, R = (230, 230, 220), (255, 196, 90), (86, 222, 255), (255, 90, 90)
    if name == 'hourglass':
        sand = c('#FFC45A')
        glass = (120, 140, 160)
        return [
            # 上半杯的沙从满到空（被两边的黑三角切成漏斗形），下半杯从空到满，中间一线沙在流
            _item('fill', sand, [_b(.28), _b(.12), _b(.44), _b(.36), 0, _b(1), _b(0)]),
            _item('fill', sand, [_b(.28), _b(.52), _b(.44), _b(.36), 0, _b(0), _b(1)]),
            _item('triangle', (0, 0, 0), [_b(.27), _b(.11), _b(.27), _b(.5), _b(.49), _b(.5)]),
            _item('triangle', (0, 0, 0), [_b(.73), _b(.11), _b(.73), _b(.5), _b(.51), _b(.5)]),
            _item('triangle', (0, 0, 0), [_b(.27), _b(.89), _b(.27), _b(.5), _b(.49), _b(.5)]),
            _item('triangle', (0, 0, 0), [_b(.73), _b(.89), _b(.73), _b(.5), _b(.51), _b(.5)]),
            _item('rect', (0, 0, 0), [_b(.2), _b(.47), _b(.29), _b(.06)]),
            _item('rect', (0, 0, 0), [_b(.51), _b(.47), _b(.29), _b(.06)]),
            _item('line', sand, [_b(.5), _b(.48), _b(.5), _b(.86)], 'blink', 0.25),
            _item('line', glass, [_b(.26), _b(.1), _b(.74), _b(.1)]),
            _item('line', glass, [_b(.26), _b(.9), _b(.74), _b(.9)]),
            _item('line', glass, [_b(.26), _b(.1), _b(.5), _b(.5)]),
            _item('line', glass, [_b(.74), _b(.1), _b(.5), _b(.5)]),
            _item('line', glass, [_b(.26), _b(.9), _b(.5), _b(.5)]),
            _item('line', glass, [_b(.74), _b(.9), _b(.5), _b(.5)]),
        ]
    if name == 'countdown':
        col = c(EYE)
        return [_item('ring', (30, 50, 60), [_b(.5), _b(.5), _b(.46)]),
                _item('fill', col, [_b(.04), _b(.9), _b(.92), _b(.06), 2, _b(1), _b(0)]),
                _item('countdown', col, [_b(.06), _b(.34)])]
    if name == 'rain':
        return [_item('rect', (60, 70, 90), [_b(.1), _b(0), _b(.8), _b(.18)]),
                _item('circle', (60, 70, 90), [_b(.3), _b(.16), _b(.16)]),
                _item('circle', (70, 80, 100), [_b(.62), _b(.12), _b(.2)]),
                _item('particles', c('#6FB8FF'), [0, 30, _b(.05), _b(.25), _b(.9), _b(.75)])]
    if name == 'snow':
        return [_item('particles', c('#F0F6FF'), [1, 36, 0, 0, _b(1), _b(1)]),
                _item('rect', (200, 210, 225), [0, _b(.9), _b(1), _b(.1)])]
    if name == 'stars':
        return [_item('particles', c('#FFF4D6'), [2, 30, 0, 0, _b(1), _b(.8)]),
                _item('circle', (255, 236, 180), [_b(.74), _b(.24), _b(.13)]),
                _item('circle', (0, 0, 0), [_b(.8), _b(.2), _b(.11)])]
    if name == 'fireworks':
        return [_item('particles', W, [7, 48, 0, 0, _b(1), _b(.8)]),
                _item('rect', (20, 20, 40), [0, _b(.88), _b(1), _b(.12)])]
    if name == 'campfire':
        return [_item('particles', c('#FFD25A'), [5, 44, _b(.25), _b(.25), _b(.5), _b(.6)]),
                _item('line', (110, 60, 30), [_b(.25), _b(.9), _b(.75), _b(.8)]),
                _item('line', (110, 60, 30), [_b(.25), _b(.8), _b(.75), _b(.9)])]
    if name == 'heart':
        col = c('#FF5A78')
        return [_item('circle', col, [_b(.35), _b(.38), _b(.17)], 'pulse', 0.9),
                _item('circle', col, [_b(.65), _b(.38), _b(.17)], 'pulse', 0.9),
                _item('triangle', col, [_b(.19), _b(.45), _b(.81), _b(.45), _b(.5), _b(.82)], 'pulse', 0.9)]
    if name == 'sunrise':
        sun = c('#FFB45A')
        return [_item('fill', (255, 120, 60), [0, 0, _b(1), _b(1), 0, _b(0), _b(.75)], 'fade_in', seconds),
                _item('circle', sun, [_b(.5), _b(1.02), _b(.3)], 'slide', seconds, 0, -0.45),
                _item('rect', (30, 40, 60), [0, _b(.8), _b(1), _b(.2)])]
    if name == 'ocean':
        col = c('#2E8BFF')
        return [_item('rect', col, [0, _b(.6), _b(1), _b(.4)]),
                _item('circle', (120, 200, 255), [_b(0), _b(.62), _b(.12)], 'slide', 3, 1.0, 0),
                _item('circle', (120, 200, 255), [_b(.5), _b(.62), _b(.12)], 'slide', 3, 1.0, 0),
                _item('circle', (90, 170, 255), [_b(.05), _b(.68), _b(.08)], 'bounce', 2.5, 0.9, 0),
                _item('circle', (255, 220, 120), [_b(.75), _b(.22), _b(.12)])]
    if name == 'aquarium':
        return [_item('rect', (10, 40, 80), [0, 0, _b(1), _b(1)]),
                _item('particles', (180, 230, 255), [3, 14, _b(.1), _b(.1), _b(.8), _b(.85)]),
                _item('triangle', c('#FF9A3C'), [_b(.18), _b(.5), _b(.38), _b(.4), _b(.38), _b(.6)], 'bounce', 6, 0.45, 0.05),
                _item('triangle', c('#FF9A3C'), [_b(.1), _b(.42), _b(.1), _b(.58), _b(.2), _b(.5)], 'bounce', 6, 0.45, 0.05),
                _item('rect', (40, 120, 60), [_b(.1), _b(.85), _b(.8), _b(.15)])]
    if name == 'breathe':
        col = c(EYE)
        return [_item('circle', col, [_b(.5), _b(.5), _b(.4)], 'pulse', 8),
                _item('ring', col, [_b(.5), _b(.5), _b(.46)])]
    if name == 'party':
        return [_item('particles', W, [4, 40, 0, 0, _b(1), _b(1)]),
                _item('particles', Y, [6, 12, 0, 0, _b(1), _b(1)])]
    raise PixelError(f'没有现成的「{name}」')


# ---------- 打包 ----------

def encode(items, seconds, bg=(0, 0, 0), chime=False):
    if not 1 <= len(items) <= MAX_ITEMS:
        raise PixelError(f'元素要 1–{MAX_ITEMS} 个')
    seconds = max(1, min(3600, int(seconds)))
    out = bytearray(b'P\x01') + bytes([1 if chime else 0, *bg]) + struct.pack('<H', seconds) + bytes([len(items)])
    for it in items:
        per = max(1, min(65535, round(it['period_ms'] / 10)))
        dx = max(-100, min(100, round(it['dx'] * 100)))
        dy = max(-100, min(100, round(it['dy'] * 100)))
        out += bytes([KINDS[it['kind']], *it['rgb'], ANIMS.index(it['anim'])]) + struct.pack('<Hbb', per, dx, dy)
        out += bytes([len(it['params']), *it['params']])
    if len(out) > MAX_BYTES:
        raise PixelError('画面太复杂了，少放几个元素')
    return bytes(out)


def build(inp):
    """工具输入 → (描述字节, 秒数)"""
    name = inp.get('preset')
    timer = name in ('hourglass', 'countdown')
    seconds = int(inp.get('seconds') or (180 if timer else 30))
    seconds = max(5, min(3600, seconds))
    bg = _rgb(inp.get('background'), '#000000')
    if name:
        items = preset(name, seconds, inp.get('color'))
    else:
        raw = inp.get('items') or []
        if not raw:
            raise PixelError('要么选一个现成的 preset，要么用 items 拼')
        items = [_from_json(it, inp.get('color') or EYE) for it in raw[:MAX_ITEMS]]
        timer = any(it['kind'] in ('countdown', 'fill') for it in items)
    return encode(items, seconds, bg, chime=timer), seconds


def device_cmd(data, seconds, what=''):
    return {'type': 'scene', 'data': base64.b64encode(data).decode(), 'seconds': seconds, 'what': what[:40]}


# ---------- 画（和 firmware/face/pixel_scene.c 一行一行对应） ----------

FONT = [
    (7, 5, 5, 5, 7), (2, 6, 2, 2, 7), (7, 1, 7, 4, 7), (7, 1, 7, 1, 7), (5, 5, 7, 1, 1),
    (7, 4, 7, 1, 7), (7, 4, 7, 5, 7), (7, 1, 1, 2, 2), (7, 5, 7, 5, 7), (7, 5, 7, 1, 7),
    (0, 4, 0, 4, 0),
    (2, 5, 7, 5, 5), (6, 5, 6, 5, 6), (3, 4, 4, 4, 3), (6, 5, 5, 5, 6), (7, 4, 6, 4, 7),
    (7, 4, 6, 4, 4), (3, 4, 5, 5, 3), (5, 5, 7, 5, 5), (7, 2, 2, 2, 7), (1, 1, 1, 5, 2),
    (5, 5, 6, 5, 5), (4, 4, 4, 4, 7), (5, 7, 7, 5, 5), (6, 5, 5, 5, 5), (2, 5, 5, 5, 2),
    (6, 5, 6, 4, 4), (2, 5, 5, 6, 3), (6, 5, 6, 5, 5), (3, 4, 2, 1, 6), (7, 2, 2, 2, 2),
    (5, 5, 5, 5, 7), (5, 5, 5, 5, 2), (5, 5, 7, 7, 5), (5, 5, 2, 5, 5), (5, 5, 2, 2, 2),
    (7, 1, 2, 4, 7), (0, 0, 7, 0, 0), (2, 2, 2, 0, 2), (6, 1, 2, 0, 2), (0, 0, 0, 0, 2),
    (0, 2, 7, 2, 0), (0, 0, 0, 0, 0),
]
M32 = 0xFFFFFFFF


def _hash(x):
    x &= M32
    x ^= x >> 16
    x = (x * 0x7feb352d) & M32
    x ^= x >> 15
    x = (x * 0x846ca68b) & M32
    x ^= x >> 16
    return x


def _unit(h):
    return (h & 0xFFFFFF) / 16777216.0


def _frac(v):
    return v - math.floor(v)


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def decode(data):
    if len(data) < 9 or data[0] != ord('P') or data[1] != 1:
        raise PixelError('不是画面描述')
    flags, bg, seconds, n = data[2], tuple(data[3:6]), struct.unpack('<H', data[6:8])[0], data[8]
    at, items = 9, []
    for _ in range(n):
        kind, r, g, b, anim = data[at:at + 5]
        per, dx, dy = struct.unpack('<Hbb', data[at + 5:at + 9])
        np_ = data[at + 9]
        items.append({'kind': kind, 'rgb': (r, g, b), 'anim': anim, 'period_ms': min(65535, per * 10) or 1000,
                      'dx': dx / 100, 'dy': dy / 100, 'p': list(data[at + 10:at + 10 + np_])})
        at += 10 + np_
    return {'flags': flags, 'bg': bg, 'seconds': seconds, 'items': items}


def render(scene, t_ms, n):
    """画成 n×n，返回 [r, g, b, r, g, b, …]（0–255）"""
    buf = [[c / 255 for c in scene['bg']] for _ in range(n * n)]

    def blend(col, row, rgb, a):
        if col < 0 or row < 0 or col >= n or row >= n or a <= 0:
            return
        a = min(a, 1)
        p = buf[row * n + col]
        for i in range(3):
            p[i] += (rgb[i] - p[i]) * a

    def point(x, y, rgb, a):
        blend(math.floor(x * n), math.floor(y * n), rgb, a)

    t = float(t_ms)
    total = scene['seconds'] * 1000.0
    progress = _clamp(t / total, 0, 1)
    for idx, it in enumerate(scene['items']):
        P = lambda i: it['p'][i] / 250
        rgb = [c / 255 for c in it['rgb']]
        per = float(it['period_ms'])
        ph = _frac(t / per)
        a, ox, oy, ang = 1.0, 0.0, 0.0, 0.0
        an = it['anim']
        if an == 1:
            a = 1.0 if ph < 0.5 else 0.0
        elif an == 2:
            a = 0.35 + 0.65 * (0.5 - 0.5 * math.cos(2 * math.pi * ph))
        elif an == 3:
            k = 0.5 - 0.5 * math.cos(2 * math.pi * ph)
            ox, oy = it['dx'] * k, it['dy'] * k
        elif an == 4:
            ox, oy = it['dx'] * ph, it['dy'] * ph
        elif an == 5:
            ang = 2 * math.pi * ph
        elif an == 6:
            a = _clamp(t / per, 0, 1)
        if a <= 0:
            continue
        kind = it['kind']
        if kind == 7:
            _particles(it, idx, t, rgb, a, n, point)
            continue
        if kind in (8, 9):
            if kind == 8:
                left = max(0, math.ceil((total - t) / 1000))
                txt = f'{(left + 59) // 60:02d}'[-2:] if left >= 600 else f'{left // 60}:{left % 60:02d}'
            else:
                txt = ''.join(chr(c) for c in it['p'][2:])
            scale = 2 if n >= 24 else 1
            col, row = round_half_away(P(0) + ox, n), round_half_away(P(1) + oy, n)
            for ch in txt:
                ch = ch.upper()
                if ch in FONT_CH:
                    g = FONT[FONT_CH.index(ch)]
                    for r in range(5):
                        for k in range(3):
                            if g[r] & (4 >> k):
                                for sy in range(scale):
                                    for sx in range(scale):
                                        blend(col + k * scale + sx, row + r * scale + sy, rgb, a)
                col += (2 if ch == ':' else 4) * scale
            continue
        level = P(5) + (P(6) - P(5)) * progress if kind == 6 else 0
        for row in range(n):
            for col in range(n):
                hit = 0
                for j in range(2):
                    for i in range(2):
                        px, py = (col + 0.25 + 0.5 * i) / n, (row + 0.25 + 0.5 * j) / n
                        hit += _inside(it, P, px - ox, py - oy, ang, level, n)
                if hit:
                    blend(col, row, rgb, a * hit / 4)
    out = []
    for p in buf:
        out += [int(_clamp(c, 0, 1) * 255 + 0.5) for c in p]
    return out


def round_half_away(v, n):
    x = v * n
    return int(math.floor(x + 0.5)) if x >= 0 else -int(math.floor(-x + 0.5))


def _seg(px, py, ax, ay, bx, by):
    vx, vy, wx, wy = bx - ax, by - ay, px - ax, py - ay
    l2 = vx * vx + vy * vy
    t = _clamp((wx * vx + wy * vy) / l2, 0, 1) if l2 > 0 else 0
    return math.hypot(wx - t * vx, wy - t * vy)


def _edge(ax, ay, bx, by, px, py):
    return (bx - ax) * (py - ay) - (by - ay) * (px - ax)


def _inside(it, P, px, py, ang, level, n):
    k = it['kind']
    if k == 1:
        return P(0) <= px < P(0) + P(2) and P(1) <= py < P(1) + P(3)
    if k == 2:
        return (px - P(0)) ** 2 + (py - P(1)) ** 2 <= P(2) ** 2
    if k == 3:
        return abs(math.hypot(px - P(0), py - P(1)) - P(2)) <= 0.6 / n
    if k == 4:
        ax, ay, bx, by = P(0), P(1), P(2), P(3)
        if ang:
            c, s = math.cos(ang), math.sin(ang)
            vx, vy = bx - ax, by - ay
            bx, by = ax + vx * c - vy * s, ay + vx * s + vy * c
        return _seg(px, py, ax, ay, bx, by) <= 0.6 / n
    if k == 5:
        x, y = [P(0), P(2), P(4)], [P(1), P(3), P(5)]
        if ang:
            cx, cy, c, s = sum(x) / 3, sum(y) / 3, math.cos(ang), math.sin(ang)
            for i in range(3):
                vx, vy = x[i] - cx, y[i] - cy
                x[i], y[i] = cx + vx * c - vy * s, cy + vx * s + vy * c
        e0, e1, e2 = _edge(x[0], y[0], x[1], y[1], px, py), _edge(x[1], y[1], x[2], y[2], px, py), _edge(x[2], y[2], x[0], y[0], px, py)
        return (e0 >= 0 and e1 >= 0 and e2 >= 0) or (e0 <= 0 and e1 <= 0 and e2 <= 0)
    if k == 6:
        x, y, w, h = P(0), P(1), P(2), P(3)
        if not (x <= px < x + w and y <= py < y + h):
            return False
        d = it['p'][4]
        return py >= y + h * (1 - level) if d == 0 else py < y + h * level if d == 1 else px < x + w * level if d == 2 else px >= x + w * (1 - level)
    return False


def _particles(it, idx, t, base, a, n, point):
    p = it['p']
    kind, cnt = p[0], min(MAX_PARTICLES, p[1])
    ax, ay, aw, ah = p[2] / 250, p[3] / 250, p[4] / 250, p[5] / 250
    ts = t / 1000
    for i in range(cnt):
        h1 = _hash(idx * 7919 + i * 104729 + 1)
        h2 = _hash(h1)
        h3 = _hash(h2)
        u1, u2, u3 = _unit(h1), _unit(h2), _unit(h3)
        rgb = list(base)
        if kind == 0:
            y, x = ay + ah * _frac(u3 + ts * (0.9 + 0.5 * u2)), ax + aw * u1
            point(x, y, rgb, a)
            point(x, y - 1 / n, rgb, a * 0.45)
        elif kind == 1:
            point(ax + aw * _frac(u1 + 0.03 * math.sin(ts * 1.4 + u2 * 6.28)), ay + ah * _frac(u3 + ts * (0.12 + 0.1 * u2)), rgb, a)
        elif kind == 2:
            tw = 0.25 + 0.75 * (0.5 + 0.5 * math.sin(ts * (1.5 + 2.5 * u2) + u3 * 6.28))
            point(ax + aw * u1, ay + ah * u3, rgb, a * tw)
        elif kind == 3:
            life = _frac(u3 + ts * (0.2 + 0.2 * u2))
            point(ax + aw * _frac(u1 + 0.02 * math.sin(ts * 3 + u2 * 6.28)), ay + ah * (1 - life), rgb, a * (0.8 if life < 0.9 else (1 - life) * 8))
        elif kind == 4:
            rgb = [c / 255 for c in PALETTE[i % 5]]
            point(ax + aw * _frac(u1 + 0.04 * math.sin(ts * 2.2 + u2 * 6.28)), ay + ah * _frac(u3 + ts * (0.3 + 0.3 * u2)), rgb, a)
        elif kind == 5:
            life = _frac(u3 + ts * (0.7 + 0.6 * u2))
            x, y = ax + aw * (0.5 + (u1 - 0.5) * (1 - 0.7 * life)), ay + ah * (1 - life)
            rgb = [base[0] + (1 - base[0]) * life, base[1] * (1 - life), base[2] * (1 - life)]
            point(x, y, rgb, a * (1 - life))
        elif kind == 6:
            ph = ts / 0.5 + u3
            k = int(math.floor(ph)) & M32
            hp = _hash(h1 ^ ((k * 2654435761) & M32))
            hq = _hash(hp)
            f = _frac(ph)
            tri = f * 2 if f < 0.5 else (1 - f) * 2
            point(ax + aw * _unit(hp), ay + ah * _unit(hq), rgb, a * tri)
        elif kind == 7:
            b = i % 3
            ph = ts / 1.8 + b / 3
            cyc = int(math.floor(ph)) & M32
            hb = _hash(idx * 31 + b * 977 + cyc * 7777)
            f = _frac(ph)
            cx, cy = ax + aw * (0.2 + 0.6 * _unit(hb)), ay + ah * (0.2 + 0.45 * _unit(_hash(hb)))
            rgb = [c / 255 for c in PALETTE[hb % 5]]
            ang = 2 * math.pi * (i // 3) / ((cnt + 2) // 3) + _unit(hb) * 6.28
            r = 0.28 * aw * (1 - (1 - f) * (1 - f))
            point(cx + r * math.cos(ang), cy + r * math.sin(ang) + 0.08 * ah * f * f, rgb, a * (1 - f))


def gif(data, n=32, cell=10, seconds=None, fps=10):
    """做一张预览动图（App、网页、微信里给人看）。返回 GIF 字节；没装 Pillow 返回 None。"""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None
    import io
    sc = decode(data)
    dur = min(sc['seconds'], seconds or 6)
    frames = []
    for f in range(int(dur * fps)):
        t = f * 1000 / fps if sc['seconds'] <= dur else f * sc['seconds'] * 1000 / (dur * fps)   # 很长的（沙漏）快进着看
        px = render(sc, t, n)
        im = Image.new('RGB', (n * cell, n * cell), (8, 8, 10))
        d = ImageDraw.Draw(im)
        for i in range(n * n):
            r, c = divmod(i, n)
            col = tuple(px[i * 3:i * 3 + 3])
            d.ellipse([c * cell + 1, r * cell + 1, (c + 1) * cell - 2, (r + 1) * cell - 2], fill=col)
        frames.append(im)
    out = io.BytesIO()
    frames[0].save(out, 'GIF', save_all=True, append_images=frames[1:], duration=int(1000 / fps), loop=0)
    return out.getvalue()
