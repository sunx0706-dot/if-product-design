"""挂坠可换外壳（2026-11 定：可以换，脸不换）：套在挂坠正面那一圈的薄壳，4 种造型，出 3D 打印文件和效果图。

只盖机身正面那一圈（前沿 + 侧面往下 3 mm）：
  - 黑色圆顶、23 颗状态灯那一圈光圈（Ø28.1–Ø32）、两个麦克风孔都不盖（壳的前沿从 Ø34 开始）；
  - 后面不盖：挂坠放进底座充电槽时，坐进槽里的是后半截，壳在槽外面（底座不用改；第一次打印试装时确认）；
  - 底部给 USB-C 口和出声孔让开一个缺口，挂绳孔在壳下面，也不挡。
壳的侧面最下沿有一圈往里凸 0.25 mm 的卡圈，卡进机身侧面的一圈浅槽（tools/pendant_case.py 里的 SKIN_GROOVE），按上去「咔」一声。

造型：素圈、猫耳、熊耳、花边、兔耳（和家庭版的头饰成套：tools/sphere_skins.py）（小造型都长在外圈上，不往里伸）。
不用 Blender：shapely 画截面，一层层拉伸成实体，写成 STL。

  python3 tools/pendant_skins.py      → model/pendant_skins/*.stl、renders/pendant_skins.png
"""
import math
import pathlib
import struct
import sys

import numpy as np
import shapely
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'model' / 'pendant_skins'

# 和 tools/pendant_case.py 对上的尺寸（mm）
R_OUT = 20.0            # 挂坠机身外径 Ø40
Z_FRONT = 9.95          # 机身前沿（光圈顶面）离背面的高度
LIP_IN = 17.0           # 壳前沿内径 Ø34：露出 Ø32 的光圈和一点白边
FIT = 0.1               # 壳内壁和机身之间的缝
WALL = 0.8              # 壳侧壁厚（光固化树脂；尼龙 / FDM 用 1.0）
LIP_T = 0.6             # 壳前沿厚（盖在机身前沿上）
BAND = 3.0              # 侧面往下盖多少
BEAD, BEAD_H = 0.25, 0.5   # 卡圈：往里凸多少、多高
NOTCH_W = 12.6          # 底部缺口（USB-C 口 11.6 宽 + 两边各 0.5）
SEG = 180

STYLES = {
    'plain': '素圈',
    'cat': '猫耳',
    'bear': '熊耳',
    'scallop': '花边',
    'bunny': '兔耳',
}


def disk(r, cx=0.0, cy=0.0):
    return Point(cx, cy).buffer(r, quad_segs=SEG // 4)


def silhouette(style):
    """从正面看的外轮廓（壳的外边）"""
    ro = R_OUT + FIT + WALL
    base = disk(ro)
    if style == 'cat':
        ears = []
        for side in (-1, 1):
            a = math.radians(90 - side * 38)                  # 顶上左右各一只，离正上方 38°
            ux, uy = math.cos(a), math.sin(a)
            tx, ty = -uy, ux
            c = (ro - 1.2) * ux, (ro - 1.2) * uy
            tip = (c[0] + 5.2 * ux + side * 1.0 * tx, c[1] + 5.2 * uy + side * 1.0 * ty)   # 耳尖往外歪一点
            tri = Polygon([(c[0] + 3.4 * tx, c[1] + 3.4 * ty), tip, (c[0] - 3.4 * tx, c[1] - 3.4 * ty)])
            ears.append(tri.buffer(0.9, quad_segs=12).buffer(-0.4, quad_segs=12))       # 圆一下角
        return unary_union([base] + ears)
    if style == 'bear':
        ears = [disk(3.4, (ro + 0.6) * math.cos(math.radians(90 - s * 40)), (ro + 0.6) * math.sin(math.radians(90 - s * 40))) for s in (-1, 1)]
        return unary_union([base] + ears)
    if style == 'bunny':
        from shapely.affinity import rotate, scale, translate
        ears = []
        for side in (-1, 1):
            e = translate(scale(Point(0, 0).buffer(1.0, quad_segs=24), 2.6, 7.0), 0, ro + 4.5)
            ears.append(rotate(e, side * 22, origin=(0, 0)))
        return unary_union([base] + ears)
    if style == 'scallop':
        n, amp = 14, 0.9
        pts = []
        for k in range(SEG * 2):
            t = 2 * math.pi * k / (SEG * 2)
            r = ro + amp * abs(math.cos(n * t / 2))
            pts.append((r * math.cos(t), r * math.sin(t)))
        return Polygon(pts)
    return base


def section(style, z):
    """高度 z（从壳最下沿算）处的截面"""
    sil = silhouette(style)
    notch = box(-NOTCH_W / 2, -R_OUT - 10, NOTCH_W / 2, -R_OUT + 2.5)
    if z >= BAND:                                           # 前沿：盖在机身前沿上，内径 Ø34
        return sil.difference(disk(LIP_IN))
    inner = R_OUT + FIT - (BEAD + FIT if z < BEAD_H else 0)  # 最下面一圈是卡圈
    return sil.difference(disk(inner)).difference(notch)


def extrude(poly, z0, z1):
    """一个（可能带洞的）多边形拉伸成封闭的三角网格：[(v0, v1, v2), …]"""
    tris = []
    polys = list(poly.geoms) if hasattr(poly, 'geoms') else [poly]
    for p in polys:
        cdt = shapely.constrained_delaunay_triangles(p)
        for t in cdt.geoms:
            (x0, y0), (x1, y1), (x2, y2) = list(t.exterior.coords)[:3]
            if (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0) < 0:   # 统一成逆时针
                (x1, y1), (x2, y2) = (x2, y2), (x1, y1)
            tris.append(((x0, y0, z1), (x1, y1, z1), (x2, y2, z1)))      # 顶面朝上
            tris.append(((x0, y0, z0), (x2, y2, z0), (x1, y1, z0)))      # 底面朝下
        rings = [shapely.geometry.polygon.orient(p, 1).exterior] + list(shapely.geometry.polygon.orient(p, 1).interiors)
        for ring in rings:
            c = list(ring.coords)
            for (ax, ay), (bx, by) in zip(c, c[1:]):
                # 外圈逆时针、洞顺时针（orient 过），侧面法线都朝外
                tris.append(((ax, ay, z0), (bx, by, z0), (bx, by, z1)))
                tris.append(((ax, ay, z0), (bx, by, z1), (ax, ay, z1)))
    return tris


def solid(style):
    """按截面变化的地方分几层拉伸（几层上下贴在一起，切片软件当一个零件打）"""
    layers = [(0, BEAD_H), (BEAD_H, BAND), (BAND, BAND + LIP_T)]
    tris = []
    for z0, z1 in layers:
        tris += extrude(section(style, (z0 + z1) / 2), z0, z1)
    return tris


def write_stl(path, tris):
    with open(path, 'wb') as f:
        f.write(b'eve pendant skin'.ljust(80, b' '))
        f.write(struct.pack('<I', len(tris)))
        for a, b, c in tris:
            a, b, c = np.array(a), np.array(b), np.array(c)
            n = np.cross(b - a, c - a)
            n = n / (np.linalg.norm(n) or 1)
            f.write(struct.pack('<12fH', *n, *a, *b, *c, 0))


def check(style, tris):
    """体积（算重量）、有没有盖到光圈和麦克风孔、截面是不是一整块"""
    v = 0.0
    for a, b, c in tris:
        v += np.dot(a, np.cross(b, c)) / 6
    lip = section(style, BAND + 0.1)
    covers_ring = lip.intersects(disk(16.0))                   # 光圈外沿 Ø32
    mic = any(lip.contains(Point(15.5 * math.cos(math.radians(d)), 15.5 * math.sin(math.radians(d)))) for d in (82.5, 97.5))
    pieces = [len(getattr(section(style, z), 'geoms', [0])) for z in (0.2, 1.5, BAND + 0.3)]
    w, h = silhouette(style).bounds[2] - silhouette(style).bounds[0], silhouette(style).bounds[3] - silhouette(style).bounds[1]
    return {'体积 mm³': round(v), '重量 g（树脂 1.15）': round(v * 1.15 / 1000, 2), '外形 mm': f'{w:.1f}×{h:.1f}',
            '盖到光圈': covers_ring, '盖到麦克风孔': mic, '每层几块': pieces}


def matrix_face(name):
    """从挂坠固件的数据（firmware/pendant/pendant_data.h）读出点阵每颗灯的位置和这个表情的亮度"""
    import re
    h = (ROOT / 'firmware' / 'pendant' / 'pendant_data.h').read_text(encoding='utf-8')
    cr = [tuple(map(int, m)) for m in re.findall(r'\{(\d+), (\d+)\}', h.split('PD_MATRIX_CR')[1].split(';')[0])]
    m = re.search(r'\{"' + name + r'", \{[\d, ]+\}, \{([\d,]+)\}\}', h)
    cells = list(map(int, m.group(1).split(',')))
    return [((c, r), cells[r * 17 + c] / 255) for c, r in cr]


def render(styles, path, bg='#0B0E14', fg='#EEF1F6'):
    """效果图：正面看 + 斜着看，每种一列"""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, PathPatch
    from matplotlib.path import Path as MPath
    plt.rcParams['font.sans-serif'] = ['Noto Sans CJK SC', 'WenQuanYi Zen Hei', 'DejaVu Sans']
    colors = {'plain': '#E8E6E1', 'cat': '#F3C9C2', 'bear': '#C9A27E', 'scallop': '#BFD8E8', 'bunny': '#F2EEE8'}
    fig, axes = plt.subplots(1, len(styles), figsize=(4 * len(styles), 4.4), facecolor=bg, squeeze=False)
    axes = axes[0]
    for ax, st in zip(axes, styles):
        ax.set_facecolor(bg)
        lip = section(st, BAND + 0.1)
        for g in getattr(lip, 'geoms', [lip]):
            verts = list(g.exterior.coords)
            codes = [MPath.MOVETO] + [MPath.LINETO] * (len(verts) - 2) + [MPath.CLOSEPOLY]
            for hole in g.interiors:
                hv = list(hole.coords)
                verts += hv
                codes += [MPath.MOVETO] + [MPath.LINETO] * (len(hv) - 2) + [MPath.CLOSEPOLY]
            ax.add_patch(PathPatch(MPath(verts, codes), fc=colors[st], ec='#00000033', lw=0.6, zorder=3))
        ax.add_patch(Circle((0, 0), 17.0, fc='#FAFAF8', zorder=1))                       # 机身前沿露出的一点白边
        ax.add_patch(Circle((0, 0), 16.0, fc='#9FE9FF', alpha=0.55, zorder=2))           # 光圈
        for k in range(23):
            a = math.radians(15 + 15 * k)
            ax.add_patch(Circle((15.4 * math.cos(a), 15.4 * math.sin(a)), 0.45, fc='#56DEFF', zorder=4))
        ax.add_patch(Circle((0, 0), 14.06, fc='#0A0A0C', zorder=5))                     # 黑色圆顶
        # 圆顶后面的 17×17 点阵（1.6 mm 一颗，和真机一样）：画平静的眼睛，没亮的灯是暗点
        for (c, r), v in matrix_face('calm'):
            x, y = (c - 8) * 1.6, (8 - r) * 1.6
            col = (0x56 / 255 * v + 0.07 * (1 - v), 0xDE / 255 * v + 0.07 * (1 - v), 0xFF / 255 * v + 0.08 * (1 - v))
            ax.add_patch(Circle((x, y), 0.55, fc=col, zorder=6))
        ax.set_xlim(-28, 28)
        ax.set_ylim(-26, 34)
        ax.set_aspect('equal')
        ax.axis('off')
        ax.set_title(STYLES[st], color=fg, fontsize=16, pad=4)
    if len(styles) > 1:
        fig.suptitle('挂坠可换外壳（正面看，壳只盖外圈，圆顶、灯圈、麦克风孔都露着）', color='#B7C1D1', fontsize=12, y=0.04)
    plt.savefig(path, dpi=110, facecolor=bg, bbox_inches='tight')


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ok = True
    for st, name in STYLES.items():
        tris = solid(st)
        write_stl(OUT / f'挂坠外壳-{name}.stl', tris)
        r = check(st, tris)
        print(name, r)
        ok &= not r['盖到光圈'] and not r['盖到麦克风孔'] and r['体积 mm³'] > 0
    (ROOT / 'renders').mkdir(exist_ok=True)
    render(list(STYLES), ROOT / 'renders' / 'pendant_skins.png')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
