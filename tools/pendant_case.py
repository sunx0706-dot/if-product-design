"""挂坠外壳：3 个打印件 + 里面所有零件按实际尺寸摆好，查碰撞、查按键行程，导出 STL、出剖面图。

单位毫米。坐标：从正面看 x 向右、y 向上，z 从背面（0）往正面（圆顶顶上）。
电路板的位置直接读 hardware/pendant 里的两块板（主板是按「看元件面」画的，换到正面看要左右、上下都翻一下）。

运行（需要 Blender 的 bpy 模块，或在 Blender 里打开这个文件运行）：
  python3 tools/pendant_case.py            # 出 STL（model/pendant_case/）、剖面图和爆炸图（renders/）、检查报告
"""
import math
import pathlib
import re

import bpy  # noqa: I001  先导入 bpy，bmesh / mathutils 才找得到
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'model' / 'pendant_case'
RENDERS = ROOT / 'renders'
MAIN_PCB = ROOT / 'hardware' / 'pendant' / 'pendant_main.kicad_pcb'

# ---------- 尺寸（mm） ----------
R_OUT = 20.0            # 外径 Ø40（主板从 Ø34 加到 Ø36，走线才放得下）
R_IN = 18.4             # 机身内壁（主板 Ø36，四周留 0.4）
BACK_T = 0.6            # 后盖厚（光固化树脂打印没问题；FDM 建议 0.8）
COIL_D, COIL_T = 25.0, 0.5            # Qi 接收线圈（带铁氧体片）
BAT = (-10.0, -6.0, 10.0, 14.0)       # 电池 20×20（x0, y0, x1, y1）：靠上放，下面给 USB-C 和喇叭让位
BAT_T = 5.0                           # 502020 电池 5 mm
LOW_PARTS = 1.2         # 主板上电池那片区域元件最高 1.2 mm（build_main.py 的 BATTERY 区）
TRAVEL = 0.3            # 按键行程：整块「圆顶 + 两块板」往里按 0.3 mm 就压到 SW1（PTS810 按下去约 0.2 mm 出声）
PRESS_GAP = 0.2         # 按到底以后，主板元件离电池还留的空（2026-11 加：原来 0 余量，按到底元件正好顶到电池；挂坠因此厚 0.2 mm）
BOARD_T = 0.6           # 灯板 0.6 mm
MB_T = 0.8              # 主板 6 层，0.8 mm（6 层板最薄）
LED_H = 0.35            # 1010 灯珠高
LED_GAP = 0.1           # 灯珠顶到光圈底面
FLANGE_T = 0.5          # 光圈（灯珠上面那一层透光圈）厚
DOME_R, DOME_H, DOME_SHELL = 14.06, 3.0, 1.0      # 圆顶 Ø28.1、凸出 3 mm、壳厚 1 mm
LIP_R = 16.0            # 机身前沿内径：露出 Ø28.1–Ø32 的一圈光圈（23 颗状态灯在 r 15.4）
MB_R = 18.0             # 主板半径（Ø36）
STEP_R = 17.3           # 光圈外沿（藏在前沿下面，顺便把整块板定在中间）
CHORD_Y = -15.5         # 主板底边切平的位置（正面看在下面）

# 电路板上的零件（正面看的坐标）
SW1 = (-8.3, -10.2)                  # 按键（主板背面）
J1_X, J1_W, J1_H, J1_MOUTH, J1_BACK = 0.0, 8.94, 3.26, -15.4, -8.05   # USB-C：宽、高、插口在哪、尾巴在哪
SW_H = 2.5
MIC_ANGLES = (82.5, 97.5)            # 两个麦克风进声孔（穿过两块板，在顶上两颗状态灯中间），r 15.5
MIC_R = 15.5

# 板子外面另买的零件
SPK = ((5.0, -11.15), 10.0, 2.5)    # Ø10×2.5 喇叭，出声面朝前（朝主板），声音从底部 USB-C 两侧的孔出去
LRA = ((-13.6, 0.0), 6.0, 2.5)       # Ø6×2.5 扁平振动马达（电池旁边只剩 7 mm 宽，Ø8 的放不下），左边
# 无线充接收芯片（BQ51050B）已经在主板上，线圈两根线直接焊到主板焊盘，不再有单独的接收小板
MAGNETS = [(-12.0, 9.5), (12.0, 9.5), (-5.2, -14.2)]   # Ø3×1 磁铁（放进底座槽时对位、夹衣服用），不对称 = 只能 USB 朝下放进去
MAG_D, MAG_T = 3.0, 1.0
LANYARD_DEG = (25.0, 155.0)          # 挂绳孔：左右各一组（正面看从右边水平方向逆时针量）
LANYARD_Z, LANYARD_D = 5.0, 1.2

# 由上面推出来的高度
Z_COIL = BACK_T
Z_BAT = Z_COIL + COIL_T
Z_MB = Z_BAT + BAT_T + TRAVEL + PRESS_GAP + LOW_PARTS      # 主板背面（元件面）
Z_LB = Z_MB + MB_T                             # 灯板背面
Z_LED = Z_LB + BOARD_T                         # 灯板正面
Z_FL = Z_LED + LED_H + LED_GAP                 # 光圈底面
Z_FRONT = Z_FL + FLANGE_T                      # 机身前沿 = 光圈顶面
Z_TOP = Z_FRONT + DOME_H
SEAM_H = 1.0            # 后盖插进机身的那一圈高
# 可换外壳（tools/pendant_skins.py）的卡槽：机身侧面一圈 0.3 mm 深的浅槽，壳最下沿的卡圈卡进来
SKIN_BAND, SKIN_GROOVE_D, SKIN_GROOVE_H = 3.0, 0.3, 0.6

report = []
OBJ = {}


# ---------- 网格小工具 ----------
def mesh_obj(name, bm, mat=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mat:
        ob.data.materials.append(mat)
    OBJ[name] = ob
    return ob


def revolve(profile, segs=160):
    """profile：[(r, z)...] 闭合轮廓，绕 z 轴转一圈"""
    bm = bmesh.new()
    rings = []
    for k in range(segs):
        a = 2 * math.pi * k / segs
        rings.append([bm.verts.new((r * math.cos(a), r * math.sin(a), z)) for r, z in profile])
    n = len(profile)
    for k in range(segs):
        A, B = rings[k], rings[(k + 1) % segs]
        for i in range(n):
            j = (i + 1) % n
            vs = [A[i], A[j], B[j], B[i]]
            if len({v.index if v.index >= 0 else id(v) for v in vs}) == 4:
                try:
                    bm.faces.new(vs)
                except ValueError:
                    pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def prism(pts, z0, z1):
    """xy 多边形往 z 方向拉伸"""
    bm = bmesh.new()
    lo = [bm.verts.new((x, y, z0)) for x, y in pts]
    hi = [bm.verts.new((x, y, z1)) for x, y in pts]
    n = len(pts)
    for i in range(n):
        bm.faces.new((lo[i], lo[(i + 1) % n], hi[(i + 1) % n], hi[i]))
    bm.faces.new(list(reversed(lo)))
    bm.faces.new(hi)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def circle_pts(cx, cy, r, n=64):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def cyl(cx, cy, r, z0, z1, n=64):
    return prism(circle_pts(cx, cy, r, n), z0, z1)


def box(x0, y0, x1, y1, z0, z1):
    return prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1)


def stadium(w, h, n=24):
    """宽 w、高 h 的跑道形（xz 平面），中心在原点"""
    r = h / 2
    pts = [(w / 2 - r + r * math.cos(-math.pi / 2 + math.pi * k / n), r * math.sin(-math.pi / 2 + math.pi * k / n)) for k in range(n + 1)]
    pts += [(-w / 2 + r + r * math.cos(math.pi / 2 + math.pi * k / n), r * math.sin(math.pi / 2 + math.pi * k / n)) for k in range(n + 1)]
    return pts


def cutter(bm, matrix=None):
    if matrix is not None:
        bm.transform(matrix)
    me = bpy.data.meshes.new('_cut')
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new('_cut', me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def boolean(ob, cut, op='DIFFERENCE'):
    m = ob.modifiers.new('b', 'BOOLEAN')
    m.operation = op
    m.solver = 'EXACT'
    m.object = cut
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(cut, do_unlink=True)


def material(name, rgb, rough=0.5, metal=0.0, alpha=1.0, emit=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*rgb, 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    if alpha < 1:
        p.inputs['Alpha'].default_value = alpha
    if emit:
        key = 'Emission Color' if 'Emission Color' in p.inputs else 'Emission'
        p.inputs[key].default_value = (*emit, 1)
        p.inputs['Emission Strength'].default_value = 3.0
    return m


def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


# ---------- 主板上的元件：读电路板文件 ----------
HEIGHT = {'R_0402': 0.35, 'C_0402': 0.55, 'L_0402': 0.35, 'C_0603': 0.9, 'QFN-56': 0.9, 'WSON-8': 0.8, 'SOT-23': 1.1,
          'Crystal_SMD_2520': 0.6, 'D_SOD-323': 1.0, 'TQFN-16': 0.8, 'InvenSense': 1.0, 'LGA-16': 1.0, 'VSSOP-10': 1.1,
          'L_1008': 1.2, 'Johanson': 1.0}


def main_parts():
    """[(位号, x0, y0, x1, y1, 高)]，正面看的坐标；USB-C、按键、焊盘另外处理"""
    out = []
    if not MAIN_PCB.exists():
        return out
    text = MAIN_PCB.read_text(encoding='utf-8')
    starts = [m.start() for m in re.finditer(r'\(footprint "', text)] + [len(text)]
    for a, b in zip(starts, starts[1:]):                      # 一个元件一段地找（整份 2 MB 的板子一次用 .*? 去匹配会慢到跑不完）
        blk = text[a:b]
        m = re.match(r'\(footprint "([^"]+)"', blk)
        at = re.search(r'\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)', blk)
        rf = re.search(r'\(fp_text reference "([^"]+)"|\(property "Reference" "([^"]+)"', blk)   # KiCad 7 / 8 两种写法
        if not (m and at and rf):
            continue
        lib, x, y, rot, ref = m.group(1), float(at.group(1)), float(at.group(2)), float(at.group(3) or 0), rf.group(1) or rf.group(2)
        if ref[:2] in ('TP', 'P1', 'P2', 'P3', 'P4', 'P5', 'P6', 'H1', 'H2') or ref in ('J1', 'SW1'):
            continue
        h = next((v for k, v in HEIGHT.items() if k in lib), 1.0)
        # 外形按封装名里的尺寸估（够查碰撞用）
        size = {'R_0402': (1.0, 0.5), 'C_0402': (1.0, 0.5), 'L_0402': (1.0, 0.5), 'C_0603': (1.6, 0.8), 'QFN-56': (7, 7),
                'WSON-8': (6, 5), 'SOT-23-5': (2.9, 2.8), 'SOT-23-6': (2.9, 2.8), 'SOT-23': (2.9, 2.4), 'Crystal': (2.5, 2.0),
                'SOD-323': (2.5, 1.3), 'TQFN-16': (3, 3), 'InvenSense': (3.5, 2.65), 'LGA-16': (3, 3), 'VSSOP-10': (3, 4.9),
                'L_1008': (2.5, 2.0), 'Johanson': (3.2, 1.6)}
        w, d = next((v for k, v in size.items() if k in lib), (1.0, 1.0))
        if int(round(rot)) % 180 == 90:
            w, d = d, w
        fx, fy = -x, -y
        out.append((ref, fx - w / 2, fy - d / 2, fx + w / 2, fy + d / 2, h))
    return out


# ---------- 三个打印件 ----------
def back_cover(mat):
    """后盖：0.6 mm 平板 + 插进机身的一圈；上面有按键顶柱、磁铁座"""
    prof = [(0, 0), (R_OUT - 0.3, 0), (R_OUT, 0.3), (R_OUT, BACK_T), (R_IN + 0.75, BACK_T),
            (R_IN + 0.75, BACK_T + SEAM_H - 0.05), (R_IN + 0.05, BACK_T + SEAM_H - 0.05), (R_IN + 0.05, BACK_T), (0, BACK_T)]
    ob = mesh_obj('挂坠后盖', revolve(prof), mat)
    # 按键顶柱：顶到 SW1，留 0.05 mm 预压，整块板被按键自己的弹力顶在前沿上，不晃
    top = Z_MB - SW_H + 0.05
    boolean(ob, cutter(cyl(*SW1, 0.9, BACK_T - 0.01, top, 32)), 'UNION')
    report.append(f'按键顶柱：Ø1.8，从后盖顶到 SW1（高 {top - BACK_T:.2f} mm），预压 0.05 mm')
    # 磁铁座：从里面放进去，外面留 0.3 mm 皮
    for x, y in MAGNETS:
        boolean(ob, cutter(cyl(x, y, MAG_D / 2 + 0.6, BACK_T - 0.01, 0.3 + MAG_T + 0.05, 32)), 'UNION')
        boolean(ob, cutter(cyl(x, y, MAG_D / 2 + 0.05, 0.3, 0.3 + MAG_T + 0.2, 32)))
    return ob


def body(mat):
    """机身：Ø40 的环，前沿压住光圈；底部 USB-C 口和出声孔，左右各一组挂绳孔"""
    f = 0.8                                                       # 前沿外圆角
    prof = [(R_IN + 0.75 + 0.1, BACK_T), (R_OUT, BACK_T)]
    prof += [(R_OUT - f + f * math.cos(a), Z_FRONT - f + f * math.sin(a)) for a in [math.pi / 2 * i / 8 for i in range(9)]]
    prof += [(LIP_R + 0.2, Z_FRONT), (LIP_R, Z_FRONT - 0.2), (LIP_R, Z_FL), (R_IN, Z_FL),
             (R_IN, BACK_T + SEAM_H), (R_IN + 0.75 + 0.1, BACK_T + SEAM_H)]
    ob = mesh_obj('挂坠机身', revolve(prof), mat)
    # 挂绳孔里面加厚（内壁往里 1 mm）
    for deg in LANYARD_DEG:
        a = math.radians(deg)
        sector = [(0, 0)] + [((R_IN + 0.3) * math.cos(a + t), (R_IN + 0.3) * math.sin(a + t)) for t in [-0.3 + 0.6 * i / 12 for i in range(13)]]
        blk = cutter(prism(sector, LANYARD_Z - 1.6, LANYARD_Z + 1.6))
        ring_cut = cutter(cyl(0, 0, R_IN - 1.0, LANYARD_Z - 2, LANYARD_Z + 2, 160))
        boolean(blk, ring_cut)
        boolean(ob, blk, 'UNION')
        # 一条直的隧道：在外表面开两个孔，绳子从一个穿进、另一个穿出
        rc = R_IN + 0.2
        bm = cyl(0, 0, LANYARD_D / 2, -6, 6, 24)
        bm.transform(Matrix.Translation((rc * math.cos(a), rc * math.sin(a), LANYARD_Z)) @ Matrix.Rotation(a, 4, 'Z') @ Matrix.Rotation(math.pi / 2, 4, 'X'))
        boolean(ob, cutter(bm))
    # 可换外壳的卡槽：离前沿 3 mm 往下、0.6 mm 高的一圈浅槽（壳的卡圈 0.5 mm 高，留 0.1 mm）
    z0 = Z_FRONT - SKIN_BAND - 0.05
    groove = cutter(cyl(0, 0, R_OUT + 1.0, z0, z0 + SKIN_GROOVE_H, 180))
    boolean(groove, cutter(cyl(0, 0, R_OUT - SKIN_GROOVE_D, z0 - 0.1, z0 + SKIN_GROOVE_H + 0.1, 180)))
    boolean(ob, groove)
    report.append(f'可换外壳卡槽：前沿往下 {SKIN_BAND} mm 处一圈 {SKIN_GROOVE_D} mm 深、{SKIN_GROOVE_H} mm 高（外壳见 tools/pendant_skins.py）')
    # USB-C 插口：外面开大一点让线头的胶壳伸进去
    zc = Z_MB - J1_H / 2
    st = stadium(11.6, 5.6)
    bm = bmesh.new()                                   # 跑道形在 xz 平面里，沿 −y 方向穿过底部的壁
    lo = [bm.verts.new((x, -15.8, zc + z)) for x, z in st]
    hi = [bm.verts.new((x, -21.0, zc + z)) for x, z in st]
    n = len(st)
    for i in range(n):
        bm.faces.new((lo[i], lo[(i + 1) % n], hi[(i + 1) % n], hi[i]))
    bm.faces.new(lo)
    bm.faces.new(list(reversed(hi)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    boolean(ob, cutter(bm))
    report.append(f'USB-C 口：外壳开 11.6×5.6 mm，插口缩进外表面约 {R_OUT + J1_MOUTH:.1f} mm（细头的线能插到底；很粗的线头插不进，见「待定」）')
    # 出声孔：USB-C 两侧各 3 条
    for side in (-1, 1):
        for k in range(3):
            deg = -90 + side * (21 + 4.5 * k)
            a = math.radians(deg)
            bm = box(-0.4, -1.2, 0.4, 1.2, -3, 3)
            bm.transform(Matrix.Translation((R_OUT * math.cos(a), R_OUT * math.sin(a), Z_BAT + 1.6)) @ Matrix.Rotation(a - math.pi / 2, 4, 'Z') @ Matrix.Rotation(math.pi / 2, 4, 'X'))
            boolean(ob, cutter(bm))
    return ob


def dome_ring(mat_dome):
    """圆顶 + 光圈：一个透明件。圆顶外面喷熏黑（亮面），光圈那一圈磨砂不喷，23 颗状态灯从这里透出来"""
    capR = (DOME_R ** 2 + DOME_H ** 2) / (2 * DOME_H)
    cz = Z_TOP - capR
    outer = [(DOME_R * i / 32, cz + math.sqrt(capR ** 2 - (DOME_R * i / 32) ** 2)) for i in range(33)]
    ir = capR - DOME_SHELL
    r_in = math.sqrt(max(0, ir ** 2 - (Z_FL - cz) ** 2))       # 内壁和光圈底面相交的地方
    inner = [(r_in * i / 24, cz + math.sqrt(ir ** 2 - (r_in * i / 24) ** 2)) for i in range(24, -1, -1)]
    prof = outer + [(LIP_R - 0.05, Z_FRONT), (LIP_R - 0.05, Z_FL + 0.05), (STEP_R, Z_FL + 0.05), (STEP_R, Z_LED),
                    (16.6, Z_LED), (16.6, Z_FL)] + inner
    ob = mesh_obj('挂坠圆顶光圈', revolve(prof), mat_dome)
    for deg in MIC_ANGLES:
        a = math.radians(deg)
        boolean(ob, cutter(cyl(MIC_R * math.cos(a), MIC_R * math.sin(a), 0.4, Z_LED - 1, Z_FRONT + 1, 24)))
    report.append(f'圆顶：Ø{DOME_R * 2:.1f}、凸出 {DOME_H} mm、壳厚 {DOME_SHELL} mm；光圈露出 Ø{DOME_R * 2:.1f}–Ø{LIP_R * 2:.0f}；'
                  f'光圈顶上两个 Ø0.8 麦克风进声孔（顶部 ±7.5°，正好在两颗状态灯中间）')
    return ob


# ---------- 里面的零件 ----------
def internals(M):
    xs = math.sqrt(MB_R ** 2 - CHORD_Y ** 2)
    a0 = math.atan2(CHORD_Y, xs)                                   # 主板：Ø36 圆，底边在 CHORD_Y 切平
    pts = [(MB_R * math.cos(a0 + (math.pi - 2 * a0) * k / 200), MB_R * math.sin(a0 + (math.pi - 2 * a0) * k / 200)) for k in range(201)]
    mesh_obj('主板', prism(pts, Z_MB, Z_LB), M['pcb'])
    mesh_obj('灯板', cyl(0, 0, 16.5, Z_LB, Z_LED, 128), M['pcb'])
    mesh_obj('灯珠层', cyl(0, 0, 15.95, Z_LED, Z_LED + LED_H, 128), M['led'])
    mesh_obj('线圈', cyl(0, 0, COIL_D / 2, Z_COIL, Z_COIL + COIL_T, 96), M['coil'])
    mesh_obj('电池', box(BAT[0], BAT[1], BAT[2], BAT[3], Z_BAT, Z_BAT + BAT_T), M['bat'])
    (sx, sy), sd, sh = SPK
    mesh_obj('喇叭', cyl(sx, sy, sd / 2, Z_BAT, Z_BAT + sh, 48), M['metal'])
    (lx, ly), ld, lh = LRA
    mesh_obj('振动马达', cyl(lx, ly, ld / 2, Z_BAT, Z_BAT + lh, 48), M['metal'])
    for i, (x, y) in enumerate(MAGNETS):
        mesh_obj(f'磁铁{i + 1}', cyl(x, y, MAG_D / 2, 0.3, 0.3 + MAG_T, 24), M['metal'])
    mesh_obj('USB-C', box(J1_X - J1_W / 2, J1_MOUTH, J1_X + J1_W / 2, J1_BACK, Z_MB - J1_H, Z_MB), M['metal'])
    mesh_obj('按键 SW1', box(SW1[0] - 2.1, SW1[1] - 1.6, SW1[0] + 2.1, SW1[1] + 1.6, Z_MB - SW_H, Z_MB), M['metal'])
    parts = main_parts()
    if parts:
        bm = bmesh.new()
        for ref, x0, y0, x1, y1, h in parts:
            t = box(x0, y0, x1, y1, Z_MB - h, Z_MB)
            me = bpy.data.meshes.new('t')
            t.to_mesh(me)
            t.free()
            bm.from_mesh(me)
            bpy.data.meshes.remove(me)
        mesh_obj('主板元件', bm, M['chip'])
        tall = [p for p in parts if p[5] > LOW_PARTS]
        report.append(f'主板元件 {len(parts)} 个（从电路板读的位置）；比 {LOW_PARTS} mm 高的：' + ('、'.join(f'{p[0]} {p[5]} mm' for p in tall) or '没有'))


# ---------- 检查 ----------
def tree(ob, dz=0.0):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(Matrix.Translation((0, 0, dz)) @ ob.matrix_world)
    t = BVHTree.FromBMesh(bm)
    bm.free()
    return t


MOVING = ['挂坠圆顶光圈', '灯板', '灯珠层', '主板', '主板元件', 'USB-C', '按键 SW1']
TOUCH = {frozenset(p) for p in [('挂坠后盖', '挂坠机身'), ('挂坠后盖', '线圈'), ('线圈', '电池'), ('线圈', '喇叭'), ('线圈', '振动马达'),
                                ('挂坠后盖', '振动马达'), ('挂坠后盖', '喇叭'),
                                ('挂坠后盖', '电池'), ('灯板', '主板'), ('灯板', '灯珠层'), ('主板', '主板元件'), ('主板', 'USB-C'),
                                ('主板', '按键 SW1'), ('挂坠圆顶光圈', '灯板'), ('挂坠后盖', '磁铁1'), ('挂坠后盖', '磁铁2'), ('挂坠后盖', '磁铁3'),
                                ('挂坠后盖', '按键 SW1'), ('挂坠机身', '挂坠圆顶光圈'), ('主板元件', 'USB-C'), ('主板元件', '按键 SW1')]}


def check():
    names = list(OBJ)
    problems = []
    for dz, what in ((0.0, '平时'), (-TRAVEL, f'按下去 {TRAVEL} mm')):
        T = {n: tree(OBJ[n], dz if n in MOVING else 0.0) for n in names}
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if frozenset((a, b)) in TOUCH:
                    continue
                if (a in MOVING) == (b in MOVING) and dz:
                    continue
                if T[a].overlap(T[b]):
                    problems.append(f'{what}：{a} ↔ {b} 碰到了')
    report.append('碰撞检查：' + ('全部通过（平时和按下去都没有碰到）' if not problems else '；'.join(problems)))
    # 关键间隙
    gaps = [('电池顶 → 主板最低元件', Z_MB - LOW_PARTS - (Z_BAT + BAT_T)),
            ('灯珠顶 → 光圈底面', Z_FL - (Z_LED + LED_H)),
            ('喇叭顶 → USB-C 底', (Z_MB - J1_H) - (Z_BAT + SPK[2])),
            ('电池角 → 内壁', R_IN - max(math.hypot(x, y) for x in BAT[::2] for y in BAT[1::2])),
            ('喇叭边 → 内壁', R_IN - (math.hypot(*SPK[0]) + SPK[1] / 2)),
            ('振动马达边 → 内壁', R_IN - (math.hypot(*LRA[0]) + LRA[1] / 2))]
    report.append('间隙：' + '，'.join(f'{n} {g:.2f} mm' for n, g in gaps))
    return problems


# ---------- 出图 ----------
def render(path, cam_loc, target, section=None, explode=False, size=(1400, 1000)):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 48
    sc.cycles.device = 'CPU'
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.film_transparent = False
    world = bpy.data.worlds.new('w') if not sc.world else sc.world
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs[0].default_value = (0.92, 0.93, 0.94, 1)
    world.node_tree.nodes['Background'].inputs[1].default_value = 0.9
    sc.view_settings.view_transform = 'Standard'
    hidden = []
    copies = []
    for n, ob in OBJ.items():
        c = ob.copy()
        c.data = ob.data.copy()
        sc.collection.objects.link(c)
        ob.hide_render = True
        hidden.append(ob)
        if explode:
            lift = {'挂坠后盖': -10, '线圈': -6, '磁铁1': -8, '磁铁2': -8, '磁铁3': -8, '电池': -2, '喇叭': -2, '振动马达': -2,
                    '挂坠机身': 4, '挂坠圆顶光圈': 16}.get(n, 9 if n in MOVING else 0)
            c.location.z += lift
        if section is not None:
            cb = box(section, -30, 40, 30, -30, 40)
            boolean(c, cutter(cb))
        copies.append(c)
    cam_data = bpy.data.cameras.new('cam')
    cam_data.lens = 70
    cam = bpy.data.objects.new('cam', cam_data)
    sc.collection.objects.link(cam)
    cam.location = cam_loc
    d = Vector(target) - Vector(cam_loc)
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sc.camera = cam
    for name, loc, e in (('k', (-60, 40, 90), 60000), ('f', (70, -50, 40), 25000)):
        ld = bpy.data.lights.new(name, 'AREA')
        ld.energy = e
        ld.size = 60
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        sc.collection.objects.link(lo)
        copies.append(lo)
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    for c in copies:
        bpy.data.objects.remove(c, do_unlink=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    for ob in hidden:
        ob.hide_render = False


def export():
    OUT.mkdir(parents=True, exist_ok=True)
    for n in ('挂坠后盖', '挂坠机身', '挂坠圆顶光圈'):
        ob = OBJ[n]
        bpy.ops.object.select_all(action='DESELECT')
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        path = OUT / f'{n}.stl'
        try:
            bpy.ops.wm.stl_export(filepath=str(path), export_selected_objects=True, global_scale=1.0)
        except AttributeError:
            bpy.ops.export_mesh.stl(filepath=str(path), use_selection=True, global_scale=1.0)
    report.append(f'导出 STL（毫米）：{OUT.relative_to(ROOT)}/ 挂坠后盖、挂坠机身、挂坠圆顶光圈')


def main():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    M = {'white': material('白', lin('#FAFAF8'), 0.4), 'dome': material('熏黑亮面', (0.01, 0.01, 0.012), 0.05),
         'pcb': material('电路板', (0.02, 0.12, 0.05), 0.4), 'led': material('灯珠', (0.9, 0.9, 0.85), 0.3),
         'coil': material('线圈', (0.45, 0.2, 0.06), 0.35, 0.8), 'bat': material('电池', (0.7, 0.72, 0.75), 0.35, 0.6),
         'metal': material('金属', (0.6, 0.6, 0.62), 0.3, 0.9), 'chip': material('芯片', (0.05, 0.05, 0.06), 0.5)}
    report.append(f'整体：Ø{R_OUT * 2:.0f} mm，厚 {Z_TOP:.2f} mm（机身 {Z_FRONT:.2f} + 圆顶 {DOME_H}）')
    report.append(f'从背面往前：后盖 {BACK_T} → 线圈 {COIL_T} → 电池 {BAT_T} → 按键行程 {TRAVEL} → 按到底的余量 {PRESS_GAP} → 主板元件 {LOW_PARTS} → 主板 {MB_T} → 灯板 {BOARD_T} '
                  f'→ 灯珠 {LED_H} → 间隙 {LED_GAP} → 光圈 {FLANGE_T} → 圆顶 {DOME_H}')
    back_cover(M['white'])
    body(M['white'])
    dome_ring(M['dome'])
    internals(M)
    problems = check()
    export()
    RENDERS.mkdir(exist_ok=True)
    render(RENDERS / '挂坠外壳_剖面.png', (95, -60, 40), (0, -2, 5), section=3.0)
    render(RENDERS / '挂坠外壳_爆炸图.png', (110, -110, 90), (0, 0, 8), explode=True)
    report.append('出图：renders/挂坠外壳_剖面.png、renders/挂坠外壳_爆炸图.png')
    print('\n'.join(report))
    return problems


if __name__ == '__main__':
    main()
