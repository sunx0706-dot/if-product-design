"""底座套裁片图：把 3D 的底座套（和 tools/build_full_blend.py 同一套尺寸）展平成 1:1 的平面裁片。

  <装了 bpy 的 python> tools/sleeve_pattern.py
输出 model/base_sleeve/：
  底座套裁片_1比1.svg   （单位毫米，用浏览器或 Illustrator 按 100% 打印 / 给打版师）
  底座套裁片_A4拼贴.pdf （家里 A4 打印机按「实际大小」打印，对着十字拼起来）
做法：套子是转体曲面（上宽下窄、中间微鼓），不能完全摊平。Blender「最小拉伸」展开后按真实边长缩放，
每块区域的拉伸都标在报告里：针织、硅胶有弹性没问题；皮革、毛呢按图上的两条省道剪开收掉。
"""
import math
import os
import pathlib

import bpy

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'model' / 'base_sleeve'


# ---- 尺寸：和 build_full_blend.py 一致（毫米，球心坐标） ----
def bz(t, a, b, c, d):
    return (1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t * t * c + t ** 3 * d


WALL = [(bz(t, 83, 87.5, 77, 60), bz(t, -20, -39, -66, -75)) for t in [i / 160 for i in range(161)]]
OFF, TOPY, BAND, RC, OPEN, FLAP = 0.9, -25.0, 8.0, 6.0, 50.0, 14.0
FOLD = 6                                                   # 下沿往里折进底座平台的宽度


def wall_r(y):
    for (r0, y0), (r1, y1) in zip(WALL, WALL[1:]):
        if y1 <= y <= y0:
            return r0 + (r1 - r0) * (y - y0) / (y1 - y0)
    return 60.0


pts = [(wall_r(TOPY), TOPY)] + [p for p in WALL if p[1] < TOPY] + [(60 - k, -75.0) for k in range(1, FOLD + 1)]
prof, s = [], 0.0
for i, p in enumerate(pts):
    a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
    tx, ty = b[0] - a[0], b[1] - a[1]
    l = math.hypot(tx, ty) or 1
    if i:
        s += math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1])
    prof.append((p[0] - ty / l * OFF, p[1] + tx / l * OFF, s, p[1] <= -74.9 and p[0] < 60))
SMAX = max(q[2] for q in prof if not q[3])


def sd_open(az, s_, r):
    x, y = (abs(az) - OPEN) * math.pi / 180 * r, s_ - BAND
    ax, ay = x + RC, RC - y
    return math.hypot(max(ax, 0), max(ay, 0)) + min(max(ax, ay), 0) - RC


# ---- 3D 网格：从背后正中剪开（魔术贴在那里），一侧多出 FLAP 的搭扣 ----
NU = 360
r_top = prof[0][0]
flap_deg = FLAP / r_top * 180 / math.pi
A0, A1 = -180.0, 180.0 + flap_deg                        # 从背后左边绕到背后右边再多一截搭扣
raw, grid = [], []
for (r, y, s_, under) in prof:
    row = []
    for i in range(NU + 1):
        az = A0 + (A1 - A0) * i / NU
        a = math.radians(az)
        inside = sd_open(((az + 180) % 360) - 180, SMAX if under else s_, r) < -0.4   # 开口一直开到底：下面也不折边
        row.append([len(raw), inside, s_, az])
        raw.append((r * math.sin(a), -r * math.cos(a), y + (0.02 if az > 180 else 0)))
    grid.append(row)
fr = []
for j in range(len(grid) - 1):
    for i in range(NU):
        q = [grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]]
        if not any(c[1] for c in q):
            fr.append([c[0] for c in q])
used = sorted({v for f in fr for v in f})
remap = {v: k for k, v in enumerate(used)}
for row in grid:
    for c in row:
        c[0] = remap.get(c[0], -1)
me = bpy.data.meshes.new('sleeve')
me.from_pydata([raw[v] for v in used], [], [[remap[v] for v in f] for f in fr])
ob = bpy.data.objects.new('sleeve', me)
bpy.context.scene.collection.objects.link(ob)
bpy.context.view_layer.objects.active = ob
ob.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
METHOD = os.environ.get('UNWRAP', 'MINIMUM_STRETCH')
if METHOD == 'MINIMUM_STRETCH':
    bpy.ops.uv.unwrap(method=METHOD, margin=0, iterations=200)
else:
    bpy.ops.uv.unwrap(method=METHOD, margin=0)
bpy.ops.object.mode_set(mode='OBJECT')

# ---- 按真实边长缩放成毫米，量每条边的拉伸 ----
uv = me.uv_layers.active.data
vco = {}
for poly in me.polygons:
    for li, vi in zip(poly.loop_indices, poly.vertices):
        vco[vi] = tuple(uv[li].uv)
L3 = Lu = 0.0
edges = []
for e in me.edges:
    a, b = e.vertices
    l3 = (me.vertices[a].co - me.vertices[b].co).length
    lu = math.dist(vco[a], vco[b])
    L3 += l3
    Lu += lu
    edges.append((a, b, l3, lu))
K = L3 / Lu
str_ = sorted(abs(lu * K / l3 - 1) for a, b, l3, lu in edges if l3 > 0.2)
p95 = str_[int(len(str_) * 0.95)] * 100
pmax = str_[-1] * 100
P = {vi: (u * K, v * K) for vi, (u, v) in vco.items()}

# 摆正：背后两条剪口的中点连线放水平（上沿在上）
ia, ib = grid[0][0][0], grid[0][NU][0]
(xa, ya), (xb, yb) = P[ia], P[ib]
ang = math.atan2(yb - ya, xb - xa)
bot = grid[len(prof) - 1][NU // 4][0]                # 底下某一点：判断要不要翻转
ca, sa = math.cos(-ang), math.sin(-ang)
P = {k: ((x - xa) * ca - (y - ya) * sa, (x - xa) * sa + (y - ya) * ca) for k, (x, y) in P.items()}
if P[bot][1] < 0:                                         # 上沿朝上（拱门形）
    P = {k: (x, -y) for k, (x, y) in P.items()}
xs = [p[0] for p in P.values()]
ys = [p[1] for p in P.values()]
x0, y1 = min(xs), max(ys)
P = {k: (x - x0, y1 - y) for k, (x, y) in P.items()}          # SVG：y 往下
W = max(p[0] for p in P.values())
H = max(p[1] for p in P.values())

# 外轮廓：只属于一个面的边
cnt = {}
for poly in me.polygons:
    vs = list(poly.vertices)
    for k in range(len(vs)):
        e = tuple(sorted((vs[k], vs[(k + 1) % len(vs)])))
        cnt[e] = cnt.get(e, 0) + 1
bnd = [e for e, c in cnt.items() if c == 1]
adj = {}
for a, b in bnd:
    adj.setdefault(a, []).append(b)
    adj.setdefault(b, []).append(a)
loops, seen = [], set()
for st in adj:
    if st in seen:
        continue
    lp, prev, cur = [st], None, st
    seen.add(st)
    while True:
        nxt = [n for n in adj[cur] if n != prev and n not in seen]
        if not nxt:
            break
        prev, cur = cur, nxt[0]
        seen.add(cur)
        lp.append(cur)
    loops.append(lp)
loops.sort(key=len, reverse=True)

# 参考线：底下折进去的那条线、魔术贴搭扣、正中
fold_row = [g for g in grid[len(prof) - 1 - FOLD] if g[0] in P]
flap_line = [g for g in (row[min(range(NU + 1), key=lambda i: abs(row[i][3] - 180))] for row in grid) if g[0] in P]
front = [g for g in (row[NU * 180 // int(A1 - A0) if False else min(range(NU + 1), key=lambda i: abs(row[i][3]))] for row in grid) if g[0] in P]


def smooth(pts, close, n=4):
    # 网格是一格一格切出来的，轮廓上有小台阶：沿轮廓做几遍滑动平均磨平（不改整体尺寸）
    for _ in range(n):
        m = len(pts)
        pts = [pts[i] if (not close and i in (0, m - 1)) else
               ((pts[i - 1][0] + 2 * pts[i][0] + pts[(i + 1) % m][0]) / 4, (pts[i - 1][1] + 2 * pts[i][1] + pts[(i + 1) % m][1]) / 4)
               for i in range(m)]
    return pts


def path(vs, close=False):
    d = 'M' + ' L'.join(f'{x:.2f},{y:.2f}' for x, y in smooth([P[v] for v in vs], close))
    return d + (' Z' if close else '')


M = 15
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" data-pattern="{W:.1f} {H:.1f}" width="{W + 2 * M:.1f}mm" height="{H + 2 * M + 40:.1f}mm" viewBox="{-M} {-M} {W + 2 * M:.1f} {H + 2 * M + 40:.1f}">',
       '<rect x="-15" y="-15" width="100%" height="100%" fill="white"/>',
       f'<path d="{path(loops[0], True)}" fill="#f4efe6" stroke="black" stroke-width="0.5"/>']
for lp in loops[1:]:
    svg.append(f'<path d="{path(lp, True)}" fill="white" stroke="black" stroke-width="0.5"/>')
for lo, hi in ((-181, -OPEN), (OPEN, 999)):
    seg = [g[0] for g in fold_row if lo <= g[3] <= hi]
    svg.append(f'<path d="{path(seg)}" fill="none" stroke="#2b6cb0" stroke-width="0.35" stroke-dasharray="3 2"/>')
svg.append(f'<path d="{path([g[0] for g in flap_line])}" fill="none" stroke="#c05621" stroke-width="0.35" stroke-dasharray="1.5 1.5"/>')
svg.append(f'<path d="{path([g[0] for g in front])}" fill="none" stroke="#888" stroke-width="0.25" stroke-dasharray="6 2 1 2"/>')
# 10 cm 校准尺
svg.append(f'<g transform="translate(0,{H + 12})"><rect x="0" y="0" width="100" height="4" fill="none" stroke="black" stroke-width="0.3"/>'
           + ''.join(f'<line x1="{k * 10}" y1="0" x2="{k * 10}" y2="{4 if k % 5 == 0 else 2}" stroke="black" stroke-width="0.3"/>' for k in range(11))
           + '<text x="0" y="10" font-size="4">校准：这条应该正好 100 mm（打印后用尺量）</text></g>')
def at(row, az):
    r_ = grid[row]
    return P[min((c for c in r_ if c[0] in P), key=lambda c: abs(c[3] - az))[0]]


ft = at(0, 0)
fb = at(int(BAND), 0)
svg.append(f'<text x="{ft[0]:.1f}" y="{ft[1] + 5:.1f}" font-size="4" text-anchor="middle" fill="#333">正面 8 mm 横带</text>')
for az_ in (-115, 115):
    q = at(0, az_)
    svg.append(f'<text x="{q[0]:.1f}" y="{q[1] + 7:.1f}" font-size="4" text-anchor="middle" fill="#333">上沿（这条长边，包边）</text>')
svg.append(f'<text x="{fb[0]:.1f}" y="{fb[1] + 14:.1f}" font-size="4" text-anchor="middle" fill="#333">正面开口 ±50°（一圈包边），挂坠和指纹区露在这里</text>')
lb = at(len(prof) - 1, -120)
# 牙口：折边那 6 mm 往里折时周长要缩 10%，每隔约 12 mm 剪一个 5 mm 深的小三角
fo, fi = grid[len(prof) - 1 - FOLD], grid[len(prof) - 1]
for az in range(-178, 181, 9):
    if abs(az) < OPEN + 4:
        continue
    o = min((c for c in fo if c[0] in P), key=lambda c: abs(c[3] - az))
    i_ = min((c for c in fi if c[0] in P), key=lambda c: abs(c[3] - az))
    (x1, y1_), (x2, y2) = P[o[0]], P[i_[0]]
    mx, my = x1 + (x2 - x1) * 0.15, y1_ + (y2 - y1_) * 0.15
    dx, dy = (y2 - y1_) * 0.25, -(x2 - x1) * 0.25
    svg.append(f'<path d="M{x2 + dx:.2f},{y2 + dy:.2f} L{mx:.2f},{my:.2f} L{x2 - dx:.2f},{y2 - dy:.2f}" fill="none" stroke="#2b6cb0" stroke-width="0.3"/>')
svg.append(f'<text x="{lb[0]:.1f}" y="{lb[1] - 4:.1f}" font-size="3.5" fill="#2b6cb0">蓝虚线外 6 mm 往里折进底座最下面的平台；小三角 = 剪牙口（皮革、毛呢要剪，针织可不剪）</text>')
fl_ = at(len(prof) // 2, 180 + flap_deg / 2)
svg.append(f'<text x="{fl_[0] - 4:.1f}" y="{fl_[1]:.1f}" font-size="3.5" text-anchor="end" fill="#c05621">橙点线右边 14 mm：魔术贴搭扣（勾面缝在里面）→</text>')
fl2 = at(len(prof) // 2, -178)
svg.append(f'<text x="{fl2[0] + 4:.1f}" y="{fl2[1]:.1f}" font-size="3.5" fill="#c05621">← 这一头外面缝毛面</text>')
svg.append(f'<text x="0" y="{H + 30:.1f}" font-size="4">伊芙底座套 · 1 片 · 1:1 · 布厚 1–1.5 mm · 净尺寸（上沿、开口包边，不加缝份）· 展开拉伸 95% 区域 ≤{p95:.1f}%</text>')
svg.append('</svg>')
OUT.mkdir(parents=True, exist_ok=True)
(OUT / '底座套裁片_1比1.svg').write_text('\n'.join(svg), encoding='utf-8')
print(f'METHOD {METHOD} size {W:.1f}x{H:.1f} mm  stretch p95 {p95:.2f}%  max {pmax:.2f}%  loops {[len(l) for l in loops]}')
