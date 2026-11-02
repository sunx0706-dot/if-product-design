"""伊芙的包装：尺寸、刀版图（给印厂的 SVG / PDF）、纸浆内托图，和包装说明页面的插图。

  python3 tools/packaging.py   → packaging/刀版/*.svg、*.pdf，packaging/内托/*.svg，static-html/X16-Packaging.html

所有尺寸都从产品尺寸推出来（毫米），改了产品尺寸重新运行一次就行：
  球 Ø160；底座碗口 Ø166、高 62；挂坠 Ø40×13（套外壳 Ø41.8）；头盔最大 166×160×160。
刀版图约定（和国内印厂一致）：实线 = 切，虚线 = 折（压痕），点线 = 出血 3 mm，蓝色标注 = 尺寸。灰板（裱纸盒骨架）和面纸（包在外面的印刷纸）分开出。
"""
import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'packaging'
DIE = OUT / '刀版'
TRAY = OUT / '内托'

# ---------- 产品 ----------
BALL_D = 160.0
BASE_D, BASE_H = 166.0, 62.0
PEND_D, PEND_T = 41.8, 13.0          # 套着外壳
HELM_W, HELM_H, HELM_D = 166.0, 160.0, 160.0

# ---------- 材料 ----------
BOARD = 2.0          # 灰板厚（1200 g 双灰板）
PAPER = 0.15         # 面纸（157 g 触感纸 / 铜版纸）厚
TURN_IN = 15.0       # 面纸往盒子里面包进去多少
BLEED = 3.0
PULP = 12.0          # 纸浆内托最薄处（护住产品的那一圈）
CLEAR = 1.0          # 盖子和底盒之间的缝（单边 0.5）


class Box:
    """天地盖硬盒：底盒内尺寸 w×d×h；盖子全包（留一道底盒的边露出来）"""

    def __init__(self, key, name, w, d, h, lid_h, reveal):
        self.key, self.name = key, name
        self.w, self.d, self.h = w, d, h                    # 底盒内尺寸
        self.ow, self.od, self.oh = w + 2 * (BOARD + PAPER), d + 2 * (BOARD + PAPER), h + BOARD + PAPER   # 底盒外尺寸
        self.lw, self.ld = self.ow + CLEAR, self.od + CLEAR                               # 盖子内尺寸
        self.low, self.lod = self.lw + 2 * (BOARD + PAPER), self.ld + 2 * (BOARD + PAPER)  # 盖子外尺寸
        self.lid_h = lid_h
        self.reveal = reveal                                                              # 盖上以后底盒露出来的那一道


# 套装 / 家庭版（同一个硬盒，外面的腰封不同）：从上到下 球那层 184 + 底座那层 84 + 配件托 30 + 卡片 2
SET_LAYERS = [('欢迎卡', 2.0), ('球（装在超细纤维袋里，脸朝上）', BALL_D + 2 * PULP), ('底座（挂坠已经坐在充电槽里）', BASE_H + 2 * 11.0),
              ('配件托：电源线、USB-C 线、挂绳、磁吸夹片、说明', 30.0)]
SET_IN = BALL_D + 2 * 16.0           # 内宽：球 160 + 两边各 16（纸浆 12 + 余量）
SET = Box('set', '套装 / 家庭版硬盒', SET_IN, SET_IN, sum(h for _, h in SET_LAYERS), 0, 12.0)
SET.lid_h = SET.oh - SET.reveal
PEND = Box('pendant', '挂坠硬盒', 90.0, 90.0, 40.0, 0, 6.0)
PEND.lid_h = PEND.oh - PEND.reveal
HELM_IN = (HELM_W + 2 * 9, HELM_W + 2 * 9, HELM_H + 12)   # 头盔装扮盒（瓦楞飞机盒）内尺寸
MASTER = {'set': (2, 2, 1), 'pendant': (4, 3, 2), 'helmet': (2, 2, 1)}


# ---------- SVG 小工具 ----------
INK = '#1d1d1f'
CUT, FOLD, BLD, DIM = '#d0021b', '#0f62fe', '#9aa3ad', '#0f62fe'


class SVG:
    def __init__(self, w, h, title, pad=40):
        self.w, self.h, self.pad, self.items, self.title = w, h, pad, [], title

    def add(self, s):
        self.items.append(s)

    def line(self, x0, y0, x1, y1, kind='cut'):
        style = {'cut': f'stroke="{CUT}" stroke-width="0.5"', 'fold': f'stroke="{FOLD}" stroke-width="0.5" stroke-dasharray="4 2"',
                 'bleed': f'stroke="{BLD}" stroke-width="0.35" stroke-dasharray="1 1.5"', 'thin': f'stroke="{INK}" stroke-width="0.35"'}[kind]
        self.add(f'<line x1="{x0:.2f}" y1="{y0:.2f}" x2="{x1:.2f}" y2="{y1:.2f}" {style}/>')

    def poly(self, pts, kind='cut', fill='none'):
        style = {'cut': f'stroke="{CUT}" stroke-width="0.5"', 'bleed': f'stroke="{BLD}" stroke-width="0.35" stroke-dasharray="1 1.5"',
                 'thin': f'stroke="{INK}" stroke-width="0.35"', 'none': 'stroke="none"'}[kind]
        d = ' '.join(f'{x:.2f},{y:.2f}' for x, y in pts)
        self.add(f'<polygon points="{d}" fill="{fill}" {style}/>')

    def rect(self, x, y, w, h, kind='cut', fill='none'):
        self.poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], kind, fill)

    def circle(self, x, y, r, kind='cut', fill='none'):
        style = {'cut': f'stroke="{CUT}" stroke-width="0.5"', 'thin': f'stroke="{INK}" stroke-width="0.35"', 'fold': f'stroke="{FOLD}" stroke-width="0.5" stroke-dasharray="4 2"'}[kind]
        self.add(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{fill}" {style}/>')

    def text(self, x, y, s, size=4.2, anchor='middle', color=INK, weight=400):
        self.add(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" text-anchor="{anchor}" fill="{color}" font-weight="{weight}" '
                 f'font-family="WenQuanYi Zen Hei, Noto Sans SC, PingFang SC, sans-serif">{s}</text>')

    def dim(self, x0, y0, x1, y1, off=8, label=None):
        """尺寸线：两端点，往左手边偏 off 画"""
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        nx, ny = -dy / L * off, dx / L * off
        a0, a1 = (x0 + nx, y0 + ny), (x1 + nx, y1 + ny)
        self.add(f'<line x1="{x0:.2f}" y1="{y0:.2f}" x2="{a0[0]:.2f}" y2="{a0[1]:.2f}" stroke="{DIM}" stroke-width="0.25"/>')
        self.add(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{a1[0]:.2f}" y2="{a1[1]:.2f}" stroke="{DIM}" stroke-width="0.25"/>')
        self.add(f'<line x1="{a0[0]:.2f}" y1="{a0[1]:.2f}" x2="{a1[0]:.2f}" y2="{a1[1]:.2f}" stroke="{DIM}" stroke-width="0.3" marker-start="url(#ar)" marker-end="url(#ar)"/>')
        mx, my = (a0[0] + a1[0]) / 2, (a0[1] + a1[1]) / 2
        ang = math.degrees(math.atan2(dy, dx))
        if ang > 90 or ang < -90:
            ang += 180
        lab = label or f'{L:.1f}'
        tx, ty = mx + nx / off * 3.2, my + ny / off * 3.2
        self.add(f'<text x="{tx:.2f}" y="{ty:.2f}" font-size="4.6" text-anchor="middle" dominant-baseline="middle" fill="{DIM}" '
                 f'transform="rotate({ang:.1f} {tx:.2f} {ty:.2f})" font-family="WenQuanYi Zen Hei, Noto Sans SC, PingFang SC, sans-serif">{lab}</text>')

    def svg(self, legend=True):
        W, H = self.w + 2 * self.pad, self.h + 2 * self.pad + (22 if legend else 0)
        leg = ''
        if legend:
            y = self.h + 2 * self.pad + 6
            leg = (f'<g transform="translate({self.pad} {y})" font-family="WenQuanYi Zen Hei, Noto Sans SC, PingFang SC, sans-serif" font-size="4">'
                   f'<line x1="0" y1="2" x2="14" y2="2" stroke="{CUT}" stroke-width="0.6"/><text x="17" y="3.5" fill="{INK}">切</text>'
                   f'<line x1="32" y1="2" x2="46" y2="2" stroke="{FOLD}" stroke-width="0.6" stroke-dasharray="4 2"/><text x="49" y="3.5" fill="{INK}">折（压痕）</text>'
                   f'<line x1="82" y1="2" x2="96" y2="2" stroke="{BLD}" stroke-width="0.5" stroke-dasharray="1 1.5"/><text x="99" y="3.5" fill="{INK}">出血 3 mm</text>'
                   f'<text x="140" y="3.5" fill="{DIM}">尺寸单位：毫米（1:1）</text><text x="{W - 2 * self.pad}" y="3.5" text-anchor="end" fill="{INK}">{self.title}</text></g>')
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}mm" height="{H}mm" viewBox="0 0 {W} {H}">'
                f'<defs><marker id="ar" viewBox="0 0 6 6" refX="3" refY="3" markerWidth="4" markerHeight="4" orient="auto-start-reverse">'
                f'<path d="M0,0 L6,3 L0,6 z" fill="{DIM}"/></marker></defs><rect width="{W}" height="{H}" fill="#ffffff"/>'
                f'<g transform="translate({self.pad} {self.pad})">{"".join(self.items)}</g>{leg}</svg>')


def cross_blank(svg, x0, y0, w, d, h, label, dims=True):
    """灰板：一块十字形（底 + 四面墙），四个角切掉，折起来用护角纸粘"""
    pts = [(x0 + h, y0), (x0 + h + w, y0), (x0 + h + w, y0 + h), (x0 + 2 * h + w, y0 + h), (x0 + 2 * h + w, y0 + h + d),
           (x0 + h + w, y0 + h + d), (x0 + h + w, y0 + 2 * h + d), (x0 + h, y0 + 2 * h + d), (x0 + h, y0 + h + d),
           (x0, y0 + h + d), (x0, y0 + h), (x0 + h, y0 + h)]
    svg.poly(pts)
    for a, b in (((x0 + h, y0 + h), (x0 + h + w, y0 + h)), ((x0 + h, y0 + h + d), (x0 + h + w, y0 + h + d)),
                 ((x0 + h, y0 + h), (x0 + h, y0 + h + d)), ((x0 + h + w, y0 + h), (x0 + h + w, y0 + h + d))):
        svg.line(*a, *b, 'fold')
    svg.text(x0 + h + w / 2, y0 + h + d / 2, label, 5, weight=600)
    if dims:
        svg.dim(x0 + h, y0, x0 + h + w, y0, 8)
        svg.dim(x0 + 2 * h + w, y0 + h, x0 + 2 * h + w, y0 + h + d, 8)
        svg.dim(x0 + h + w, y0, x0 + h + w, y0 + h, 8)


def wrap_paper(svg, x0, y0, w, d, h, label, art=None):
    """面纸：比灰板每面多出 板厚 + 包进去的边（TURN_IN）；两侧墙多一个 15 mm 的包角舌头"""
    t = BOARD + PAPER
    H2 = h + t + TURN_IN                      # 墙这一块从底边折痕量出去（包过墙顶、进到里面 15）
    tab = 15.0
    # 中间底面
    cx0, cy0 = x0 + H2 + tab, y0 + H2
    pts = [(cx0, y0), (cx0 + w, y0), (cx0 + w, y0 + H2 - h - t), (cx0 + w + tab, y0 + H2 - h - t + 4), (cx0 + w + tab, cy0),
           (cx0 + w + H2, cy0), (cx0 + w + H2, cy0 + d), (cx0 + w + tab, cy0 + d), (cx0 + w + tab, cy0 + d + h + t - 4),
           (cx0 + w, cy0 + d + h + t), (cx0 + w, cy0 + d + H2), (cx0, cy0 + d + H2), (cx0, cy0 + d + h + t),
           (cx0 - tab, cy0 + d + h + t - 4), (cx0 - tab, cy0 + d), (cx0 - H2, cy0 + d), (cx0 - H2, cy0), (cx0 - tab, cy0),
           (cx0 - tab, y0 + H2 - h - t + 4), (cx0, y0 + H2 - h - t)]
    if art:
        svg.add(art(cx0, cy0, w, d, h, t, H2))
    svg.poly([(px + (BLEED if px > cx0 + w / 2 else -BLEED), py + (BLEED if py > cy0 + d / 2 else -BLEED)) for px, py in pts], 'bleed')
    svg.poly(pts)
    for a, b in (((cx0, cy0), (cx0 + w, cy0)), ((cx0, cy0 + d), (cx0 + w, cy0 + d)), ((cx0, cy0), (cx0, cy0 + d)), ((cx0 + w, cy0), (cx0 + w, cy0 + d))):
        svg.line(*a, *b, 'fold')
    for yy in (y0 + TURN_IN, cy0 + d + H2 - TURN_IN):          # 墙顶那道折
        svg.line(cx0, yy, cx0 + w, yy, 'fold')
    for xx in (cx0 - H2 + TURN_IN, cx0 + w + H2 - TURN_IN):
        svg.line(xx, cy0, xx, cy0 + d, 'fold')
    for yy in (y0 + H2 - h - t, cy0 + d + h + t):               # 包角舌头的折
        svg.line(cx0 - tab, yy if yy < cy0 else yy, cx0, yy, 'fold') if False else None
    svg.line(cx0, y0 + H2 - h - t, cx0, cy0, 'fold'); svg.line(cx0 + w, y0 + H2 - h - t, cx0 + w, cy0, 'fold')
    svg.line(cx0, cy0 + d, cx0, cy0 + d + h + t, 'fold'); svg.line(cx0 + w, cy0 + d, cx0 + w, cy0 + d + h + t, 'fold')
    svg.text(cx0 + w / 2, cy0 + d + 9, label, 4.6, weight=600)
    svg.dim(cx0, y0, cx0 + w, y0, 8, f'{w:.1f}')
    svg.dim(cx0 + w + H2, cy0, cx0 + w + H2, cy0 + d, 8, f'{d:.1f}')
    svg.dim(cx0 + w, y0, cx0 + w, cy0, -10, f'{H2:.1f}（墙 {h:.1f} + 板厚 + 包边 {TURN_IN:.0f}）')
    return 2 * H2 + 2 * tab + w, 2 * H2 + d


def box_dieline(box, art_lid=None, art_base=None):
    """一个天地盖硬盒的全部刀版：底盒灰板、盖子灰板、底盒面纸、盖子面纸"""
    bh = box.oh - BOARD - PAPER                         # 底盒墙高（灰板）
    lid_wall = box.lid_h - BOARD - PAPER
    gw, gd = box.w + 2 * BOARD, box.d + 2 * BOARD        # 底盒灰板底面（外量）
    lw, ld = box.lw + 2 * BOARD, box.ld + 2 * BOARD
    out = {}
    s = SVG(2 * bh + gw + 2 * lid_wall + lw + 40, max(2 * bh + gd, 2 * lid_wall + ld), f'伊芙 · {box.name} · 灰板（1200 g 双灰板，{BOARD:.0f} mm）')
    cross_blank(s, 0, 0, gw, gd, bh, '底盒')
    cross_blank(s, 2 * bh + gw + 40, 0, lw, ld, lid_wall, '盖子')
    out['灰板'] = s
    t = BOARD + PAPER
    H2b, H2l = bh + t + TURN_IN, lid_wall + t + TURN_IN
    s = SVG(2 * H2b + 30 + box.ow, 2 * H2b + box.od, f'伊芙 · {box.name} · 底盒面纸（157 g 黑色触感纸，出血 3 mm）')
    wrap_paper(s, 0, 0, box.ow, box.od, bh, '底盒面纸', art_base)
    out['底盒面纸'] = s
    s = SVG(2 * H2l + 30 + box.low, 2 * H2l + box.lod, f'伊芙 · {box.name} · 盖子面纸（157 g 白色触感纸，出血 3 mm）')
    wrap_paper(s, 0, 0, box.low, box.lod, lid_wall, '盖子面纸', art_lid)
    out['盖子面纸'] = s
    return out


def eyes_art(cx, cy, w, d, scale=1.0, color='#56DEFF', box=False):
    """盖子正中两只伊芙的像素眼睛（7×6 圆角方块，和球上一样的形状）；印刷：专色 + 局部 UV"""
    g = []
    cell = 3.4 * scale
    for side in (-1, 1):
        ex = cx + w / 2 + side * 13 * scale
        ey = cy + d / 2
        for i in range(7):
            for j in range(6):
                if (i in (0, 6)) and (j in (0, 5)):
                    continue
                x = ex + (i - 3) * cell * 1.12 - cell / 2
                y = ey + (j - 2.5) * cell * 1.12 - cell / 2
                g.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{cell:.2f}" height="{cell:.2f}" rx="{cell * 0.22:.2f}" fill="{color}"/>')
    return ''.join(g)


def lid_art(cx, cy, w, d, h, t, H2):
    """盖子面纸的画面：白底；顶面正中一双眼睛；正面墙上「伊芙」小字"""
    bg = f'<rect x="{cx - H2 - 18}" y="{cy - H2 - 3}" width="{w + 2 * H2 + 36}" height="{d + 2 * H2 + 6}" fill="#F7F6F3"/>'
    word = (f'<text x="{cx + w / 2}" y="{cy + d + h * 0.55}" font-size="{min(14, h * 0.08):.1f}" text-anchor="middle" fill="#2B2B2E" '
            f'font-family="WenQuanYi Zen Hei, Noto Sans SC, PingFang SC, sans-serif" letter-spacing="2">伊芙 · Eve</text>')
    return bg + eyes_art(cx, cy, w, d, scale=w / 190) + word


def base_art(cx, cy, w, d, h, t, H2):
    return f'<rect x="{cx - H2 - 18}" y="{cy - H2 - 3}" width="{w + 2 * H2 + 36}" height="{d + 2 * H2 + 6}" fill="#111214"/>'


def sleeve_dieline(box, sku, lines):
    """腰封（套在硬盒外面的印刷纸套，上下开口）：四面 + 一条 12 mm 粘口；高度只包中间一段，露出盖子顶面的眼睛"""
    w, d = box.low + 0.6, box.lod + 0.6
    h = round(box.lid_h * 0.62)
    glue = 12.0
    s = SVG(2 * w + 2 * d + glue, h, f'伊芙 · {sku} 腰封（350 g 白卡，四色 + 哑膜，出血 3 mm）')
    s.rect(-BLEED, -BLEED, 2 * w + 2 * d + glue + 2 * BLEED, h + 2 * BLEED, 'bleed')
    panels = [('正面', w), ('右侧', d), ('背面', w), ('左侧', d)]
    x = 0.0
    for i, (name, pw) in enumerate(panels):
        s.add(f'<rect x="{x:.2f}" y="0" width="{pw:.2f}" height="{h:.2f}" fill="{"#F7F6F3" if i % 2 == 0 else "#EFEDE8"}"/>')
        s.text(x + pw / 2, 20, name, 4.5, color='#6b6b70')
        for k, ln in enumerate(lines.get(name, [])):
            s.text(x + pw / 2, 34 + k * 7.5, ln, 4.6 if k else 7, weight=700 if k == 0 else 400)
        if i:
            s.line(x, 0, x, h, 'fold')
        x += pw
    s.line(x, 0, x, h, 'fold')
    s.poly([(x, 0), (x + glue, 4), (x + glue, h - 4), (x, h)])
    s.text(x + glue / 2, h / 2, '粘口', 3.6)
    s.poly([(0, 0), (x, 0), (x, h), (0, h)], 'cut') if False else None
    s.line(0, 0, x, 0); s.line(0, h, x, h); s.line(0, 0, 0, h)
    s.dim(0, 0, w, 0, -8, f'{w:.1f}')
    s.dim(w, 0, w + d, 0, -8, f'{d:.1f}')
    s.dim(2 * w + 2 * d + glue, 0, 2 * w + 2 * d + glue, h, 8, f'{h:.0f}')
    return s


def mailer_0427(key, name, L, W, H):
    """飞机盒（FEFCO 0427，E 坑微瓦楞 1.5 mm）：底 + 前后左右墙 + 盖 + 盖舌 + 防尘耳。L×W×H 是内尺寸"""
    T = 1.5
    s = SVG(L + 4 * H + 4 * T + 40, W + 3 * H + W + 40, f'伊芙 · {name}（E 坑微瓦楞 1.5 mm，外面四色、里面单色）')
    x0, y0 = 2 * H + 2 * T, H + 2 * T + W + 20
    s.rect(x0, y0, L, W, 'thin')                                 # 底
    s.text(x0 + L / 2, y0 + W / 2, '底', 6, weight=600)
    s.poly([(x0, y0 + W), (x0 + L, y0 + W), (x0 + L, y0 + W + H), (x0, y0 + W + H)], 'thin')   # 前墙（双层，往里翻）
    s.poly([(x0, y0 + W + H), (x0 + L, y0 + W + H), (x0 + L - 4, y0 + W + 2 * H - 2), (x0 + 4, y0 + W + 2 * H - 2)], 'thin')
    s.text(x0 + L / 2, y0 + W + H / 2, '前墙（双层）', 4.5)
    for side in (-1, 1):                                          # 左右墙（双层）+ 防尘耳
        xa = x0 if side < 0 else x0 + L
        s.poly([(xa, y0), (xa + side * H, y0), (xa + side * H, y0 + W), (xa, y0 + W)], 'thin')
        s.poly([(xa + side * H, y0 + 3), (xa + side * (2 * H - 2), y0 + 6), (xa + side * (2 * H - 2), y0 + W - 6), (xa + side * H, y0 + W - 3)], 'thin')
        s.poly([(xa, y0 + W), (xa + side * (H - 3), y0 + W + 3), (xa + side * (H - 3), y0 + W + H - 6), (xa, y0 + W + H)], 'thin')
    s.poly([(x0, y0), (x0 + L, y0), (x0 + L, y0 - H), (x0, y0 - H)], 'thin')          # 后墙
    s.poly([(x0, y0 - H), (x0 + L, y0 - H), (x0 + L, y0 - H - W), (x0, y0 - H - W)], 'thin')   # 盖
    s.text(x0 + L / 2, y0 - H - W / 2, '盖（印正面）', 6, weight=600)
    s.poly([(x0 + 4, y0 - H - W), (x0 + L - 4, y0 - H - W), (x0 + L - 10, y0 - H - W - H + 4), (x0 + 10, y0 - H - W - H + 4)], 'thin')   # 盖舌
    for side in (-1, 1):
        xa = x0 if side < 0 else x0 + L
        s.poly([(xa, y0 - H - 2), (xa + side * (H - 4), y0 - H - 6), (xa + side * (H - 4), y0 - H - W + 6), (xa, y0 - H - W + 2)], 'thin')
    for xx, yy, xx2, yy2 in ((x0, y0, x0 + L, y0), (x0, y0 + W, x0 + L, y0 + W), (x0, y0, x0, y0 + W), (x0 + L, y0, x0 + L, y0 + W),
                             (x0, y0 - H, x0 + L, y0 - H), (x0, y0 - H - W, x0 + L, y0 - H - W), (x0, y0 + W + H, x0 + L, y0 + W + H)):
        s.line(xx, yy, xx2, yy2, 'fold')
    s.dim(x0, y0 + W + 2 * H + 4, x0 + L, y0 + W + 2 * H + 4, -6, f'{L:.0f}')
    s.dim(x0 + L + 2 * H + 2, y0, x0 + L + 2 * H + 2, y0 + W, 6, f'{W:.0f}')
    s.dim(x0 + L + 2, y0 - H, x0 + L + 2, y0, 6, f'{H:.0f}')
    return s


def rsc_0201(name, L, W, H):
    """外箱（FEFCO 0201，五层 BC 坑 K=K，约 6.5 mm）：L×W×H 内尺寸"""
    T = 6.5
    flap = W / 2 + T / 2
    glue = 35.0
    s = SVG(glue + 2 * L + 2 * W + 4 * T, H + 2 * flap, f'伊芙 · {name}（五层 BC 坑 K=K，单色印刷）')
    x = glue
    s.poly([(0, flap + 6), (glue, flap), (glue, flap + H), (0, flap + H - 6)])
    s.text(glue / 2, flap + H / 2, '钉 / 粘口', 3.6)
    for i, pw in enumerate((L + T, W + T, L + T, W + T)):
        s.rect(x, flap, pw, H, 'thin')
        s.rect(x + 1.5, 0, pw - 3, flap, 'thin')
        s.rect(x + 1.5, flap + H, pw - 3, flap, 'thin')
        s.text(x + pw / 2, flap + H / 2, ['长面（印唛头）', '短面（印箱号、毛重）', '长面', '短面'][i], 5)
        s.line(x, flap, x + pw, flap, 'fold'); s.line(x, flap + H, x + pw, flap + H, 'fold')
        s.line(x, flap, x, flap + H, 'fold')
        x += pw
    s.dim(glue, flap + H + flap + 4, glue + L + T, flap + H + flap + 4, -6, f'{L:.0f}')
    s.dim(glue + L + T, flap + H + flap + 4, glue + L + W + 2 * T, flap + H + flap + 4, -6, f'{W:.0f}')
    s.dim(x + 4, flap, x + 4, flap + H, 6, f'{H:.0f}')
    return s


# ---------- 纸浆内托（白色甘蔗渣纸浆，湿压，壁厚 1.2 mm） ----------
def tray_drawing(name, w, d, h, features, note):
    """内托俯视 + 剖面：features = [(类型, 参数…)]"""
    s = SVG(w + 40 + w, max(d, h + 20), f'伊芙 · {name}（甘蔗渣纸浆湿压，壁厚 1.2 mm）', pad=30)
    s.rect(0, 0, w, d, 'thin', '#f3efe6')
    for f in features:
        if f[0] == 'circle':
            _, x, y, r, dep, lab = f
            s.circle(x, y, r, 'thin', '#e4ddcc')
            s.text(x, y + 1.5, lab, 4)
            s.dim(x - r, y + r + 2, x + r, y + r + 2, -5, f'Ø{2 * r:.1f}')
        elif f[0] == 'rect':
            _, x, y, rw, rd, dep, lab = f
            s.add(f'<rect x="{x}" y="{y}" width="{rw}" height="{rd}" rx="3" fill="#e4ddcc" stroke="{INK}" stroke-width="0.35"/>')
            s.text(x + rw / 2, y + rd / 2 + 1.5, lab, 3.6)
    s.dim(0, 0, w, 0, 7, f'{w:.0f}')
    s.dim(w, 0, w, d, 7, f'{d:.0f}')
    s.text(w / 2, d + 10, '俯视', 4.5, weight=600)
    # 剖面（中间那条线切开）
    x0 = w + 40
    s.rect(x0, 0, w, h, 'thin', '#f3efe6')
    for f in features:
        if f[0] == 'circle':
            _, x, y, r, dep, lab = f
            s.add(f'<path d="M{x0 + x - r:.1f},0 A{r:.1f},{dep:.1f} 0 0 0 {x0 + x + r:.1f},0 Z" fill="#ffffff" stroke="{INK}" stroke-width="0.35"/>')
        elif f[0] == 'rect':
            _, x, y, rw, rd, dep, lab = f
            s.add(f'<rect x="{x0 + x}" y="0" width="{rw}" height="{dep}" fill="#ffffff" stroke="{INK}" stroke-width="0.35"/>')
    s.dim(x0 + w, 0, x0 + w, h, 7, f'{h:.0f}')
    s.text(x0 + w / 2, h + 10, '剖面', 4.5, weight=600)
    s.text(0, -12, note, 3.8, anchor='start', color='#55555a')
    return s


def write(path, svg_obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    txt = svg_obj.svg()
    path.write_text(txt, encoding='utf-8')
    try:
        import cairosvg
        cairosvg.svg2pdf(bytestring=txt.encode('utf-8'), write_to=str(path.with_suffix('.pdf')))
    except Exception as e:                                       # 没装 cairosvg 就只出 SVG
        print('  （没出 PDF：', e, '）')
    return txt


def main():
    files = {}
    for k, v in box_dieline(SET, lid_art, base_art).items():
        files[f'套装硬盒-{k}'] = write(DIE / f'套装硬盒-{k}.svg', v)
    for k, v in box_dieline(PEND, lid_art, base_art).items():
        files[f'挂坠硬盒-{k}'] = write(DIE / f'挂坠硬盒-{k}.svg', v)
    files['套装腰封'] = write(DIE / '套装腰封.svg', sleeve_dieline(SET, '套装', {
        '正面': ['伊芙 · 套装', '家里一颗会转身的球 + 随身挂坠'], '右侧': ['盒子里有', '球 · 底座 · 挂坠 · 电源线', 'USB-C 线 · 挂绳 · 磁吸夹片'],
        '背面': ['她会转过来看你', '记得你 · 替你办事 · 付款先问你', '画面只在本地，不上传'], '左侧': ['规格', '球 Ø160 mm · 整机高 162 mm', '挂坠 Ø40 × 13 mm']}))
    files['家庭版腰封'] = write(DIE / '家庭版腰封.svg', sleeve_dieline(SET, '家庭版', {
        '正面': ['伊芙 · 家庭版', '家里一颗会转身的球'], '右侧': ['盒子里有', '球 · 底座 · 电源线', '挂坠可以单独加购'],
        '背面': ['她会转过来看你', '记得你 · 替你办事 · 付款先问你', '画面只在本地，不上传'], '左侧': ['规格', '球 Ø160 mm · 整机高 162 mm', '插电使用（内置电源）']}))
    files['挂坠腰封'] = write(DIE / '挂坠腰封.svg', sleeve_dieline(PEND, '挂坠', {
        '正面': ['伊芙 · 挂坠', '把她带出门'], '右侧': ['盒子里有', '挂坠 · USB-C 线', '挂绳 · 磁吸夹片'],
        '背面': ['长按 10 秒报警', '导航 · 来消息 · 等你确认'], '左侧': ['规格', 'Ø40 × 13 mm', '约 30 克']}))
    HL, HW, HH = HELM_IN
    files['装扮盒'] = write(DIE / '装扮盒-头盔加挂坠外壳.svg', mailer_0427('helmet', '装扮盒：头盔 + 配套挂坠外壳', HL, HW, HH))
    nx, ny, nz = MASTER['set']
    files['套装外箱'] = write(DIE / '外箱-套装4台.svg', rsc_0201('外箱：套装 4 台', nx * SET.low + 6, ny * SET.lod + 6, nz * SET.oh + 8))
    px, py, pz = MASTER['pendant']
    files['挂坠外箱'] = write(DIE / '外箱-挂坠24个.svg', rsc_0201('外箱：挂坠 24 个', px * PEND.low + 6, py * PEND.lod + 6, pz * PEND.oh + 6))
    # 纸浆内托
    files['托-球'] = write(TRAY / '内托-球（上下两半）.svg', tray_drawing('球内托（上下两半，各托住半个球）', SET.w, SET.d, BALL_D / 2 + PULP,
        [('circle', SET.w / 2, SET.d / 2, BALL_D / 2 + 0.5, BALL_D / 2, '球 Ø160（装在超细纤维袋里）')],
        '两半合起来正好包住球，脸朝上；上半有一条拉带，往上一提就能把球连托一起拿出来'))
    files['托-底座'] = write(TRAY / '内托-底座.svg', tray_drawing('底座内托', SET.w, SET.d, BASE_H + 11,
        [('circle', SET.w / 2, SET.d / 2, BASE_D / 2 + 0.5, BASE_H + 1, '底座 Ø166（碗口朝上）'),
         ('rect', SET.w / 2 - 25, SET.d - 12, 50, 9, 12, '拉带')],
        '底座碗口朝上坐进去；挂坠坐在底座正面的充电槽里（槽口压一片纸浆小舌头，不会掉出来）'))
    files['托-配件'] = write(TRAY / '内托-配件.svg', tray_drawing('配件托（最下层）', SET.w, SET.d, 30,
        [('rect', 8, 8, 84, 84, 26, '电源线（1.5 m，扎纸带）'), ('rect', 100, 8, 84, 40, 14, 'USB-C 线 1 m'),
         ('rect', 100, 52, 40, 40, 12, '挂绳'), ('rect', 144, 52, 40, 40, 6, '磁吸夹片'),
         ('rect', 8, 100, 176, 84, 4, '快速上手卡 · 安全须知 · 保修卡（平放）')],
        '每样东西一个格子，放回去也知道放哪；没有塑料袋，线用纸扎带'))
    files['托-挂坠'] = write(TRAY / '内托-挂坠.svg', tray_drawing('挂坠内托', PEND.w, PEND.d, 22,
        [('circle', PEND.w / 2, PEND.d / 2, PEND_D / 2 + 0.6, PEND_T + 1, '挂坠'), ('rect', 6, 6, 18, 18, 3, '拉舌')],
        '挂坠脸朝上；下面一层放 USB-C 线、挂绳、磁吸夹片和卡片'))
    print('刀版 / 内托：', len(files), '张 →', OUT)
    return files



# ---------- 插图：等轴测（合上的盒子、开箱分解图） ----------
C30, S30 = math.cos(math.radians(30)), math.sin(math.radians(30))


def iso(x, y, z):
    return (C30 * (x - y), S30 * (x + y) - z)


def cuboid(x, y, z, w, d, h, top, left, right, stroke='#2b2b2e'):
    P = lambda a, b, c: '%.1f,%.1f' % iso(x + a, y + b, z + c)
    return ((f'<polygon points="{P(0, 0, h)} {P(w, 0, h)} {P(w, d, h)} {P(0, d, h)}" fill="{top}" stroke="{stroke}" stroke-width="0.6"/>' if top else '') +
            f'<polygon points="{P(0, d, 0)} {P(w, d, 0)} {P(w, d, h)} {P(0, d, h)}" fill="{left}" stroke="{stroke}" stroke-width="0.6"/>'
            f'<polygon points="{P(w, 0, 0)} {P(w, d, 0)} {P(w, d, h)} {P(w, 0, h)}" fill="{right}" stroke="{stroke}" stroke-width="0.6"/>')


def iso_eyes(x, y, z, w, d, color='#56DEFF', s=1.0):
    g = []
    cell = 4.2 * s
    for side in (-1, 1):
        for i in range(7):
            for j in range(6):
                if (i in (0, 6)) and (j in (0, 5)):
                    continue
                cx = x + w / 2 + side * 22 * s + (i - 3) * cell * 1.12
                cy = y + d / 2 + (j - 2.5) * cell * 1.12
                pts = [iso(cx - cell / 2, cy - cell / 2, z), iso(cx + cell / 2, cy - cell / 2, z), iso(cx + cell / 2, cy + cell / 2, z), iso(cx - cell / 2, cy + cell / 2, z)]
                g.append('<polygon points="%s" fill="%s"/>' % (' '.join('%.1f,%.1f' % p for p in pts), color))
    return ''.join(g)


def iso_ball(cx, cy, cz, r, fill='#0d0e10'):
    X, Y = iso(cx, cy, cz)
    return (f'<circle cx="{X:.1f}" cy="{Y:.1f}" r="{r:.1f}" fill="{fill}" stroke="#2b2b2e" stroke-width="0.6"/>'
            f'<ellipse cx="{X - r * 0.35:.1f}" cy="{Y - r * 0.42:.1f}" rx="{r * 0.18:.1f}" ry="{r * 0.09:.1f}" transform="rotate(-35 {X - r * 0.35:.1f} {Y - r * 0.42:.1f})" fill="#ffffff" opacity="0.55"/>')


def iso_cyl(cx, cy, z, r, h, fill='#f4f3f0', top='#ffffff'):
    X0, Y0 = iso(cx, cy, z)
    X1, Y1 = iso(cx, cy, z + h)
    rx, ry = r * C30 * 1.414 * 0.71 * 1.41, r * S30 * 1.414 * 0.71 * 1.41
    return (f'<path d="M{X0 - rx:.1f},{Y0:.1f} A{rx:.1f},{ry:.1f} 0 0 0 {X0 + rx:.1f},{Y0:.1f} L{X1 + rx:.1f},{Y1:.1f} A{rx:.1f},{ry:.1f} 0 0 1 {X1 - rx:.1f},{Y1:.1f} Z" fill="{fill}" stroke="#2b2b2e" stroke-width="0.6"/>'
            f'<ellipse cx="{X1:.1f}" cy="{Y1:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{top}" stroke="#2b2b2e" stroke-width="0.6"/>')


def iso_svg(body, x0, y0, x1, y1):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0} {y0} {x1 - x0} {y1 - y0}" role="img">{body}</svg>'


def label(x, y, tx, ty, num, text, sub=''):
    return (f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{tx - 4:.1f}" y2="{ty:.1f}" stroke="#8a8a90" stroke-width="0.6"/>'
            f'<circle cx="{tx + 6:.1f}" cy="{ty:.1f}" r="7" fill="#1d1d1f"/><text x="{tx + 6:.1f}" y="{ty + 3.4:.1f}" font-size="9" text-anchor="middle" fill="#ffffff" '
            f'font-family="WenQuanYi Zen Hei, Noto Sans SC, sans-serif" font-weight="700">{num}</text>'
            f'<text x="{tx + 18:.1f}" y="{ty + 1:.1f}" font-size="10.5" fill="#1d1d1f" font-family="WenQuanYi Zen Hei, Noto Sans SC, sans-serif" font-weight="700">{text}</text>'
            f'<text x="{tx + 18:.1f}" y="{ty + 13:.1f}" font-size="8.5" fill="#6b6b70" font-family="WenQuanYi Zen Hei, Noto Sans SC, sans-serif">{sub}</text>')


def iso_closed(box, sleeve=True, title=''):
    w, d = box.low, box.lod
    body = cuboid(0, 0, 0, box.ow, box.od, box.reveal, '#151618', '#0f1012', '#1b1c1f')            # 底盒露出来的黑边
    body += cuboid(-(w - box.ow) / 2, -(d - box.od) / 2, box.reveal, w, d, box.lid_h, '#f7f6f3', '#e9e7e2', '#f1efea')
    if sleeve:
        sh = box.lid_h * 0.62
        z0 = box.reveal + (box.lid_h - sh) / 2
        body += cuboid(-(w - box.ow) / 2 - 0.3, -(d - box.od) / 2 - 0.3, z0, w + 0.6, d + 0.6, sh, None, '#ffffff', '#f4f3ef')
        X, Y = iso(-(w - box.ow) / 2, -(d - box.od) / 2 + d, z0 + sh * 0.62)
        body += (f'<text x="{X + 40:.1f}" y="{Y + 22:.1f}" font-size="{w * 0.075:.1f}" fill="#1d1d1f" font-family="WenQuanYi Zen Hei, Noto Sans SC, sans-serif" '
                 f'font-weight="700" transform="skewY(30) translate(0 {-(X + 40) * 0.577:.1f})">{title}</text>')
    body += iso_eyes(-(w - box.ow) / 2, -(d - box.od) / 2, box.reveal + box.lid_h, w, d, s=w / 200)
    x0, y0 = iso(-10 + -(w - box.ow) / 2, d + 10, 0)[0] - 10, iso(0, 0, box.reveal + box.lid_h + 10)[1] - 20
    x1, y1 = iso(w + 10, -10, 0)[0] + 10, iso(w + 10, d + 10, -10)[1] + 10
    return iso_svg(body, x0, y0, x1, y1)


def iso_exploded_set():
    b = SET
    gap = 46
    z = 0
    out = []
    W, D = b.w, b.d
    # 底盒（黑）
    out.append(cuboid(-2.2, -2.2, z, b.ow, b.od, 34, '#151618', '#0f1012', '#1b1c1f'))
    zt = z + 6
    out.append(cuboid(0, 0, zt, W, D, 26, '#ece6d8', '#e0d8c5', '#e6dfcd'))                       # 配件托
    marks = [('配件托', '电源线 · USB-C 线 · 挂绳 · 磁吸夹片 · 说明', iso(W, 0, zt + 20))]
    z2 = zt + 26 + gap
    out.append(cuboid(0, 0, z2, W, D, BASE_H * 0.55, '#ece6d8', '#e0d8c5', '#e6dfcd'))            # 底座托
    out.append(iso_cyl(W / 2, D / 2, z2 + BASE_H * 0.35, BASE_D / 2 * 0.98, BASE_H * 0.55, '#f4f3f0', '#fbfbfa'))
    marks.append(('底座 + 挂坠', '挂坠坐在充电槽里；拉带一提整层出来', iso(W, 0, z2 + BASE_H * 0.5)))
    z3 = z2 + BASE_H + gap
    out.append(cuboid(0, 0, z3, W, D, BALL_D * 0.5, '#ece6d8', '#e0d8c5', '#e6dfcd'))             # 球下半托
    out.append(iso_ball(W / 2, D / 2, z3 + BALL_D * 0.5 + 6, BALL_D / 2 * 1.06))
    marks.append(('球', '装在超细纤维袋里，脸朝上；袋子印着她闭着的眼睛', iso(W, 0, z3 + BALL_D * 0.45)))
    z4 = z3 + BALL_D + gap * 0.9
    out.append(cuboid(0, 0, z4, W, D, 3, '#ffffff', '#f0f0ee', '#f6f6f4'))                        # 欢迎卡
    X, Y = iso(W / 2, D / 2, z4 + 3)
    out.append(f'<text x="{X:.1f}" y="{Y + 4:.1f}" font-size="11" text-anchor="middle" fill="#1d1d1f" font-family="WenQuanYi Zen Hei, Noto Sans SC, sans-serif" '
               f'transform="matrix(0.866 0.5 -0.866 0.5 {X - 0.866 * X + 0.866 * (Y + 4):.1f} {Y + 4 - 0.5 * X - 0.5 * (Y + 4):.1f})">嘘，她还在睡</text>')
    marks.append(('欢迎卡', '「嘘，她还在睡」——先读这张', iso(W, 0, z4 + 2)))
    z5 = z4 + 3 + gap
    out.append(cuboid(-(b.low - b.ow) / 2 - 2.2, -(b.lod - b.od) / 2 - 2.2, z5, b.low, b.lod, 70, '#f7f6f3', '#e9e7e2', '#f1efea'))   # 盖子（截短画）
    out.append(iso_eyes(-(b.low - b.ow) / 2 - 2.2, -(b.lod - b.od) / 2 - 2.2, z5 + 70, b.low, b.lod, s=1.0))
    marks.append(('盖子', '慢慢往上提（盖子和底盒之间留了空气阻尼）', iso(b.low, 0, z5 + 50)))
    body = ''.join(out)
    marks.reverse()
    lx = iso(W + 60, -20, 0)[0] + 30
    for i, (t, sub, (mx, my)) in enumerate(marks):
        body += label(mx, my, lx, my, i + 1, t, sub)
    x0 = iso(0, D + 10, 0)[0] - 20
    y0 = iso(0, 0, z5 + 80)[1] - 30
    return iso_svg(body, x0, y0, lx + 300, iso(W, D, 0)[1] + 20)


def illustrations():
    ill = OUT / '插图'
    ill.mkdir(parents=True, exist_ok=True)
    (ill / '套装-合上.svg').write_text(iso_closed(SET, True, '伊芙'), encoding='utf-8')
    (ill / '挂坠-合上.svg').write_text(iso_closed(PEND, True, '伊芙'), encoding='utf-8')
    (ill / '套装-开箱分解.svg').write_text(iso_exploded_set(), encoding='utf-8')


if __name__ == '__main__':
    main()
    illustrations()
