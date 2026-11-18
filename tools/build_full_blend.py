"""伊芙「完全体」Blender 文件：整机 + 18 款头盔 + 18 款挂坠外壳 + 4 种底座套，全部按真实位置装好，存成一个 .blend。

在 Blender 里打开后，右上角「大纲」里每一款都是一个集合：点集合右边的小眼睛就能一款一款换着看（渲染也跟着换）。
默认只开着：整机 + 小熊头盔 + 小熊挂坠外壳 + 燕麦针织底座套。

运行（Blender 5.2；需要 bpy）：
  python3 tools/build_full_blend.py [输出路径]        # 用 pip 装的 bpy
  blender -b -P tools/build_full_blend.py -- [输出路径]
默认输出 model/伊芙完全体.blend。
"""
import json
import math
import pathlib
import sys
import xml.etree.ElementTree as ET
import zipfile

import bpy
import bmesh
from mathutils import Matrix, Vector

ROOT = pathlib.Path(__file__).resolve().parent.parent
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
OUT = pathlib.Path(args[0]) if args else ROOT / 'model' / '伊芙完全体.blend'

# ---------- 1. 先用家庭版脚本把整机搭出来 ----------
src = (ROOT / 'model' / 'home_unit_blender.py').read_text(encoding='utf-8')
g = {'__name__': '__main__', '__file__': str(ROOT / 'model' / 'home_unit_blender.py')}
exec(compile(src, 'home_unit_blender.py', 'exec'), g)
CENTER = Vector((0, 0, g['CENTER_Z'] * 0.01))                       # 球心（米）
NS = 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'


def hex_rgb(h):
    return tuple((int(h[i:i + 2], 16) / 255) ** 2.2 for i in (1, 3, 5))


def mat(name, hexcol, rough=0.8, sheen=0.08, bump=None):
    """哑光软触感（头盔、挂坠外壳）/ 布料（底座套，bump = 纹理大小，米）"""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except AttributeError:
        pass
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    c = hex_rgb(hexcol)
    bsdf.inputs['Base Color'].default_value = (*c, 1)
    bsdf.inputs['Roughness'].default_value = rough
    for key in ('Sheen Weight', 'Sheen'):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = sheen
            break
    if bump:
        tex = nt.nodes.new('ShaderNodeTexNoise')
        tex.inputs['Scale'].default_value = 1 / bump
        tex.inputs['Detail'].default_value = 6
        bn = nt.nodes.new('ShaderNodeBump')
        bn.inputs['Strength'].default_value = 0.35
        bn.inputs['Distance'].default_value = 0.0004
        nt.links.new(tex.outputs['Fac'], bn.inputs['Height'])
        nt.links.new(bn.outputs['Normal'], bsdf.inputs['Normal'])
    m.diffuse_color = (*c, 1)                                        # 视口「实体」模式下也是这个颜色
    return m


def collection(name, parent):
    c = bpy.data.collections.new(name)
    parent.children.link(c)
    return c


def read_3mf(path):
    """每种颜色一块：[(颜色, 顶点[(x,y,z)…], 三角形[(a,b,c)…])]，3MF 坐标（毫米，z 朝上）"""
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read('3D/3dmodel.model'))
    cols = [b.get('displaycolor')[:7] for b in root.iter(f'{{{NS}}}base')]
    out = []
    for ob in root.iter(f'{{{NS}}}object'):
        mesh = ob.find(f'{{{NS}}}mesh')
        if mesh is None:
            continue
        vs = [(float(v.get('x')), float(v.get('y')), float(v.get('z'))) for v in mesh.iter(f'{{{NS}}}vertex')]
        ts = [(int(t.get('v1')), int(t.get('v2')), int(t.get('v3'))) for t in mesh.iter(f'{{{NS}}}triangle')]
        out.append((cols[int(ob.get('pindex', 0))], vs, ts))
    return out


def add_mesh(name, verts, tris, xform, material, coll):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(xform(v)) for v in verts], [], tris)
    me.validate()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(material)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    try:
        ob.modifiers.new('平滑法线', 'WEIGHTED_NORMAL')
    except Exception:
        pass
    return ob


# 头盔：3MF 里 (x, y3, z3) = 我们的 (x, z, y)（y 朝上、z 朝前，球心为原点，毫米）→ Blender（z 朝上、正面朝 -y，米）
def helmet_xf(v):
    x, y3, z3 = v
    return CENTER + Vector((x, -y3, z3)) * 0.001


# 挂坠外壳：3MF 里 (x, y3, z3) = 挂坠坐标 (x, z, y)（x 朝右、y 朝上、z 从背面往前），原点 = 挂坠背面中心
tilt = math.radians(g['POCKET_TILT'])
P_N = Vector((0, -math.cos(tilt), -math.sin(tilt)))                  # 挂坠朝外（朝前、朝下 30°）
P_X = Vector((1, 0, 0))
P_Y = P_N.cross(P_X).normalized()                                    # 挂坠的「上」
P_O = g['CTX']['pendant_back']                                       # 挂坠背面中心（米）


def pendant_xf(v):
    x, y3, z3 = v
    return P_O + (P_X * x + P_Y * z3 + P_N * y3) * 0.001


scene_root = bpy.context.scene.collection
c_helm = collection('头盔（18 款，点小眼睛切换）', scene_root)
c_skin = collection('挂坠外壳（18 款）', scene_root)
c_slv = collection('底座套（4 种材质）', scene_root)

index = json.loads((ROOT / 'static-html' / 'helmets3d' / 'index.json').read_text(encoding='utf-8'))
for k, info in enumerate(index):
    name = info['name']
    ch = collection(name, c_helm)
    for i, (col, vs, ts) in enumerate(read_3mf(ROOT / 'model' / 'helmets' / f'头盔-{name}.3mf')):
        add_mesh(f'头盔 {name} · 色{i + 1}', vs, [(a, c, b) for a, b, c in ts], helmet_xf, mat(f'头盔 {col}', col), ch)
    cs = collection(name, c_skin)
    for i, (col, vs, ts) in enumerate(read_3mf(ROOT / 'model' / 'pendant_skins' / f'挂坠外壳-{name}.3mf')):
        add_mesh(f'挂坠外壳 {name} · 色{i + 1}', vs, [(a, c, b) for a, b, c in ts], pendant_xf, mat(f'头盔 {col}', col), cs)
    print('头盔 + 挂坠外壳', name, flush=True)

# ---------- 底座套：一圈围上、背后魔术贴；正面上沿 8 mm 横带，横带下面 ±50° 开口（上面两个角 R6） ----------
def bz(t, a, b, c, d):
    return (1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t * t * c + t ** 3 * d


WALL = [(bz(t, 83, 87.5, 77, 60), bz(t, -20, -39, -66, -75)) for t in [i / 160 for i in range(161)]]
OFF, TOPY, BAND, RC, OPEN, FLAP = 0.9, -25.0, 8.0, 6.0, 50.0, 14.0


def wall_r(y):
    for (r0, y0), (r1, y1) in zip(WALL, WALL[1:]):
        if y1 <= y <= y0:
            return r0 + (r1 - r0) * (y - y0) / (y1 - y0)
    return 60.0


prof, s = [], 0.0                                                    # 剖面：从上沿顺着外壁往下，到底再往里折 6 mm
pts = [(wall_r(TOPY), TOPY)] + [p for p in WALL if p[1] < TOPY] + [(60 - k, -75.0) for k in range(1, 7)]
for i, p in enumerate(pts):
    a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
    tx, ty = b[0] - a[0], b[1] - a[1]
    l = math.hypot(tx, ty) or 1
    nx, ny = -ty / l, tx / l
    if i:
        s += math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1])
    prof.append((p[0] + nx * OFF, p[1] + ny * OFF, s, p[1] <= -74.9 and p[0] < 60))
SMAX = max(q[2] for q in prof if not q[3])


def sd_open(az, s_, r):
    x, y = (abs(az) - OPEN) * math.pi / 180 * r, s_ - BAND
    ax, ay = x + RC, RC - y
    return math.hypot(max(ax, 0), max(ay, 0)) + min(max(ax, ay), 0) - RC


def ball_xf(r, y, az_deg):                                           # 球心坐标（毫米，方位角从正前方量）→ Blender
    a = math.radians(az_deg)
    return CENTER + Vector((r * math.sin(a), -r * math.cos(a), y)) * 0.001


def prof_at(s_):
    for q0, q1 in zip(prof, prof[1:]):
        if q1[2] >= s_:
            f = (s_ - q0[2]) / ((q1[2] - q0[2]) or 1)
            return q0[0] + (q1[0] - q0[0]) * f, q0[1] + (q1[1] - q0[1]) * f
    return prof[-1][0], prof[-1][1]


def tube(name, points, radius, material, coll, closed=False):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = radius
    cu.bevel_resolution = 4
    sp = cu.splines.new('POLY')
    sp.points.add(len(points) - 1)
    for p, v in zip(sp.points, points):
        p.co = (v.x, v.y, v.z, 1)
    sp.use_cyclic_u = closed
    cu.materials.append(material)
    ob = bpy.data.objects.new(name, cu)
    coll.objects.link(ob)
    return ob


SLEEVES = [('针织', '#D9C9AE', 0.95, 0.35, 0.004), ('毛呢', '#4B4C52', 1.0, 0.5, 0.0015),
           ('皮革', '#A8683C', 0.5, 0.0, 0.003), ('亲肤硅胶', '#8EA3B9', 0.42, 0.0, None)]
NU = 720
for k, (mname, hexcol, rough, sheen, bump) in enumerate(SLEEVES):
    cs = collection(f'{mname}（{ {"#D9C9AE": "燕麦", "#4B4C52": "炭灰", "#A8683C": "焦糖", "#8EA3B9": "雾蓝"}[hexcol]}）', c_slv)
    m = mat(f'底座套 {mname}', hexcol, rough, sheen, bump)
    verts, faces, sdv = [], [], []
    for (r, y, s_, under) in prof:
        for i in range(NU + 1):
            az = -180 + 360 * i / NU
            verts.append(ball_xf(r, y, az))
            sdv.append(sd_open(az, SMAX if under else s_, r))   # 开口一直开到底：开口下面也不往里折
    W = NU + 1
    for j in range(len(prof) - 1):
        for i in range(NU):
            a, b, c, d = j * W + i, j * W + i + 1, (j + 1) * W + i, (j + 1) * W + i + 1
            if min(sdv[a], sdv[b], sdv[c], sdv[d]) < -0.4:
                continue
            faces.append((a, c, d, b))
    me = bpy.data.meshes.new(f'底座套 {mname}')
    me.from_pydata([tuple(v) for v in verts], [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(m)
    ob = bpy.data.objects.new(f'底座套 {mname}', me)
    cs.objects.link(ob)
    sol = ob.modifiers.new('厚度 1.5 mm', 'SOLIDIFY')
    sol.thickness = 0.0015
    sol.offset = 1
    # 包边：上沿一整圈、正面开口一圈；背后魔术贴搭扣的边
    hr = 0.0016 if mname == '针织' else 0.0012
    tube(f'底座套 {mname} · 上沿包边', [ball_xf(prof[0][0] + 1.2, prof[0][1], -180 + 2 * i) for i in range(180)], hr, m, cs, closed=True)
    path = []
    for side in (-1, 1):
        half = []
        s_ = SMAX
        while s_ > BAND + RC:
            r, y = prof_at(s_)
            half.append((OPEN + 0 / (math.pi / 180 * r), s_))
            s_ -= 1.5
        for q in range(17):
            t = q / 16 * math.pi / 2
            xx, yy = -RC + RC * math.cos(t), RC - RC * math.sin(t)
            r, _ = prof_at(yy + BAND)
            half.append((OPEN + xx / (math.pi / 180 * r), yy + BAND))
        if side < 0:
            path += [(-a, s2) for a, s2 in half]
            a0, st = half[-1]
            path += [(-a0 + 2 * a0 * q / 40, st) for q in range(1, 40)]
        else:
            path += list(reversed(half))
    tube(f'底座套 {mname} · 开口包边', [ball_xf(prof_at(s2)[0] + 1.2, prof_at(s2)[1], a) for a, s2 in path], hr, m, cs)
    azf = 180 - FLAP / 64 * 180 / math.pi
    fl, s_ = [], 0.0
    while s_ <= SMAX:
        r, y = prof_at(s_)
        fl.append(ball_xf(r + 1.8, y, azf))
        s_ += 1.5
    tube(f'底座套 {mname} · 魔术贴搭扣边', fl, hr * 0.9, m, cs)
    print('底座套', mname, flush=True)

# ---------- 默认只开一套：小熊 + 燕麦针织；其余点小眼睛打开 ----------
vl = bpy.context.view_layer.layer_collection


def lc(c, root=vl):
    for ch in root.children:
        if ch.collection == c:
            return ch
        r = lc(c, ch)
        if r:
            return r


def show_only(parent, keep):
    for ch in parent.children:
        on = ch.name.startswith(keep)
        lc(ch).hide_viewport = not on
        ch.hide_render = not on


show_only(c_helm, '小熊')
show_only(c_skin, '小熊')
show_only(c_slv, '针织')

OUT.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT), compress=True)
print('saved', OUT, round(OUT.stat().st_size / 1e6, 1), 'MB', flush=True)
