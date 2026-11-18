# -*- coding: utf-8 -*-
"""
家庭版球体 · Blender 建模脚本（自动生成，请勿手改表情数据部分）

用法：
  1. 打开 Blender（4.2 或更新版本），切到顶部的「Scripting」标签页
  2. 在文本编辑器里点「打开」，选这个文件，然后点 ▶（Run Script）
  3. 切回「Layout」标签页；按小键盘 0 进入相机视角，按 F12 渲染
  注意：运行时会清空当前场景，请在新建的空白文件里运行。

所有尺寸单位都是厘米，改下面「参数」区的数字后重新运行即可。
运行后在 Scripting 页的文本编辑器里切到「检查报告」可以看到间隙检查结果。
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

# ======================== 参数 ========================
SPHERE_R = 8.0          # 球半径（球径 16）
SHELL_T = 0.25          # 球壳厚度
EXPOSED = 10.0          # 露出底座的高度
BASE_H = 6.2            # 底座高度（= 露出 × 0.618）
BASE_TOP_R = 8.3        # 底座口外半径（口径 16.6，和球差不多宽）
BASE_CURVE = ((8.75, 4.3), (7.7, 1.6))   # 外壁曲线的两个控制点 (半径, 高度)：顺着球的弧线往下收
BASE_BOTTOM_R = 6.0     # 底座主体下沿半径
FOOT_R = 5.0            # 悬浮底脚半径（比主体内缩 1 cm）
FOOT_H = 0.7            # 底脚高度（阴影缝高 7 mm）
GLOW_BRIGHTNESS = 3.0   # 底部缝里的待机光亮度（0 = 不亮）
WALL_T = 0.6            # 底座壁厚
FLOOR_T = 0.6           # 底座底板厚
LIP_DEPTH = 0.6         # 碗沿唇边厚度
SLOT = 0.15             # 碗口与球之间的窄缝
RIM_BOARD_R = (7.7, 8.15)   # 碗沿板（环形电路板）内外半径：内圈离球 1.3 mm，外圈留 2 mm 壁厚（见 hardware/rim-board）
RIM_BOARD_T = 0.1       # 碗沿板厚度（1.0 mm）
MIC_ANGLES = (45, 135, 225, 315)   # 4 颗麦克风的方位（0° = 右，90° = 背面），碗沿顶上各开一个 Ø1.4 mm 进声孔，正对板上的麦克风
MIC_HOLE_R = 8.0        # 进声孔离中心的距离（和碗沿板上麦克风进声孔的位置一致）
FLAT_BELOW_CENTER = 3.3 # 球底切平的位置：球心以下多少（藏在底座里，外面看不到）。切到 3.3 给底座腾出约 3.6 cm 净高，放得下 30 W 内置电源和电机

# 内部零件的实际尺寸（cm），型号见 正式样机零件清单.md
BASE_BOARD_R = 4.3      # 底座主板 Ø86
MOTOR_D, MOTOR_H = 3.5, 2.5       # iFlight GM2804 带 AS5048A 编码器：Ø35 × 25 mm，空心轴内径 6.5 mm
MOTOR_LEG_ANGLES = (90, 210, 330) # 电机支架三条腿的方向（0° = 右，90° = 背面），避开正面的挂坠槽
SLIP_D, SLIP_H = 1.25, 2.0        # 12 路胶囊滑环：Ø12.5 × 约 20 mm
PSU_SIZE = (6.95, 3.9, 2.4)       # 明纬 IRM-30-5：69.5 × 39 × 24 mm
SPK_D, SPK_H = 4.0, 1.5           # Ø40 喇叭
QI_COIL_D = 3.0                   # 无线充发射线圈 ≤ Ø30
FP_MODULE_D, FP_MODULE_H = 2.2, 0.5   # R502-A 指纹模块 Ø22 × 5 mm
MOVING_GAP = 0.12                 # 转动的零件（球那边）和不动的零件（底座那边）之间至少留 1.2 mm（碗沿板离球本来就是 1.3 mm）

LED_SIZE = 0.36         # 单颗灯珠发光面边长
LED_GAP = 0.15          # 灯珠到球壳内表面的距离：贴近（1.5 mm）像素方块清楚；拉远到约 5 mm 会柔化成光斑

PENDANT_D = 4.0         # 挂坠直径（为了在收窄的底座上半嵌从 Ø45 缩到 Ø38；主板走线放不下，又加到 Ø40）
PENDANT_T = 1.315       # 挂坠厚度 13.15 mm（机身 10.15 + 圆顶 3；tools/pendant_case.py 算出来的）
POCKET_Z = 2.6          # 挂坠槽中心离桌面的高度
POCKET_TILT = 30        # 槽口朝下倾斜的角度（顺着底座下半部的斜度）
SKIN_T = 0.09          # 挂坠可换外壳侧壁 0.8 mm + 缝 0.1 mm（tools/pendant_skins.py）
POCKET_DEPTH = 0.4      # 槽深：挂坠一半坐进去，另一半露在外面
POCKET_FLOOR_T = 0.3    # 槽底厚度（背后放充电线圈）
POCKET_WALL_T = 0.25    # 槽周围加厚的壁厚
SHOW_CABLE = True       # 是否画出从背面接出的电源线
SHOW_PENDANT = True     # 是否把挂坠放进槽里
PENDANT_FACE = 'charging'  # 挂坠圆顶的小点阵。放在底座上时一直待机：'charging' 没充满时的充电图案 / 'charged' 充满后闭眼盖被子（很暗）；
                           # 戴在身上时的表情：'calm' / 'happy' / 'sleepy' / 'surprised'
PENDANT_RING = 0.0      # 挂坠灯圈亮度：放在底座上待机时不亮（0）；戴着工作时约 5
FP_ANGLE = 40           # 指纹区：从正面往右转多少度
FP_Z = 3.3              # 指纹区中心离桌面的高度（放 Ø22 的 R502-A 模块，再高背后会碰到转动的球）
FP_D = 1.6              # 指纹区直径（16 mm：R502-A 感应面约 15.5 mm）
CHAMFER = 0.3           # 槽口上沿 45° 斜倒角的宽度（3 mm）：手指从上方一勾就能把挂坠拿出来

SHELL_ROUGH = 0.04      # 球壳外表面的粗糙度。定稿：亮面（0.04）；0.4 是哑光磨砂，仅供对比
SHELL_GLOSS = 0.3       # 反光强度：1 = 普通亮面塑料，0.3 ≈ 加了防反光（AR）镀膜，0 = 完全不反光
SHELL_TINT = 0.16       # 球壳透光（烟熏深浅）：越小越黑。定稿：再黑一点（0.16）
DIFFUSION = 0.9         # 球壳内侧扩散膜：0 = 没有膜（能看进球里），1 = 完全看不进去
LED_BRIGHTNESS = 9.0    # 亮起像素的亮度
RIM_LIGHT_BRIGHTNESS = 3.0   # 碗沿状态光亮度（0 = 不亮，比如待机时）

FACE = 'calm'           # 球上显示的表情：calm 平静 / happy 开心 / joy 大笑 / shy 害羞 / curious 好奇 / puzzled 疑惑 / surprised 惊讶 /
                        # sad 难过 / sleepy 困了 / focus 专注 / content 满足 / talk_b 说话 / laugh 大笑张嘴 / wow 惊讶小圆嘴 / confirm / error / mute
SECTION = False         # True：沿中线切开，从侧面看内部结构
EXPORT_DIR = ''         # 填一个文件夹路径（如 'C:/Users/me/Desktop/stl'）就导出 3D 打印文件（STL，毫米）：底座、样机版底座、球形骨架、球壳、4 个内部结构件（挂坠用 tools/pendant_case.py）
RENDER_PATH = ''        # 填一个图片路径（如 'C:/Users/me/Desktop/render.png'）运行后直接渲染并保存
BASE_FINISH = '白陶瓷'  # 底座材质。定稿：白陶瓷 #FAFAF8（量产用白色哑光塑料仿陶瓷）；其余 '哑光金属' / '织物包覆' / '胡桃木' 仅供对比
COMPARE_DIR = ''        # 填一个文件夹路径，就把四种底座各渲染一张存进去（每张一两分钟）
TRANSPARENT_BG = False  # True：背景透明、只保留影子，出的 PNG 可以直接放进设计稿
DECK_DIR = ''           # 填一个文件夹路径：用透明背景把几个常用表情各渲染一张，给设计稿用
DECK_FACES = ('calm', 'happy', 'curious', 'talk_b')   # DECK_DIR 要出的表情
ANGLES_DIR = ''         # 填一个文件夹路径：透明背景出 6 个角度（正面 / 左前 45° / 右侧 / 背面 / 俯视 / 挂坠特写）
VIDEO_DIR = ''          # 填一个文件夹路径：渲染约 32 秒的产品介绍视频（MP4），用 EEVEE 引擎
VIDEO_PREVIEW = True    # True：先出半分辨率、低采样的预览（快）；看着满意再改成 False 出 1080p 正式版
EXTRA_FACES = ()        # （内部用）视频里要切换的表情
EXTRA_MINI = ()         # （内部用）视频里挂坠要切换的小图案
CTX = {}                # （内部用）build() 留给视频、多角度用的位置信息
# =====================================================

# ---- 表情数据（由 tools/build_blender.py 从 tools/pixel_faces.py 生成） ----
MINI_FACES = __MINI__   # 挂坠小眼睛：表情名 → [[列, 行, 亮度], 颜色]，17×17、1.6 mm 间距
FACES = __FACES__     # 表情名 → [[列, 行, 亮度 0–1, 颜色]]（第二版：柔和光边，边缘灯珠只亮一部分）
GRID = 32
GLOBE_LEDS = __LEDS__   # 整球 1830 颗灯：[第几圈, 方位角（度，0 = 正前方，往右为正）]，由 hardware/globe-flex/geometry.py 算出
ROW_DEG = __ROW_DEG__   # 相邻两圈的极角差
GRID_ROW0 = 9           # 表情网格第 0 行 = 第 9 圈（和固件一样）
GRID_COL_DEG = 3.75     # 一列 = 360° / 96
CAM_POLAR = 20.5 * ROW_DEG   # 摄像头：第 20、21 圈中间，正前方（两只眼睛正中间）
CAM_HOLE_R = 0.45       # 骨架上摄像头孔半径（Ø9 mm，软板上的孔 Ø2.4 mm）
SKELETON_GAP = 0.12     # 灯珠表面到骨架外表面：灯珠 0.85 mm + 软板 0.3 mm
SKELETON_T = 0.2        # 骨架壁厚 2 mm

CENTER_Z = BASE_H + (EXPOSED - SPHERE_R)            # 球心离桌面的高度（碗口在球心以下 2 cm）
RIM_Z = BASE_H
report = []
PRINTED = []            # 要 3D 打印的内部结构件（导出 STL 时一起出）


# ---------------- 工具函数 ----------------

def globe_dir(polar_deg, az_deg):
    """球面方向：极角从球顶算起，方位角 0 = 正前方（-Y），往右（+X）为正。"""
    t, a = math.radians(polar_deg), math.radians(az_deg)
    return Vector((math.sin(t) * math.sin(a), -math.sin(t) * math.cos(a), math.cos(t)))


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_rgb(h):
    h = h.lstrip('#')
    return tuple(srgb_to_linear(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))


def material(name, color, rough=0.5, metal=0.0, transmission=0.0, ior=1.45, emission=None, strength=0.0):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True          # Blender 5 起默认就是节点材质
    except AttributeError:
        pass
    bsdf = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')

    def put(key, value):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = value

    put('Base Color', (*color, 1))
    put('Roughness', rough)
    put('Metallic', metal)
    put('IOR', ior)
    put('Transmission Weight', transmission)
    put('Transmission', transmission)
    if emission:
        put('Emission Color', (*emission, 1))
        put('Emission', (*emission, 1))
        put('Emission Strength', strength)
    m.diffuse_color = (*color, 1)
    return m


def eevee_transparent(m):
    """EEVEE 里让透明材质正确混合（Cycles 不受影响）。"""
    for attr, val in (('surface_render_method', 'DITHERED'), ('blend_method', 'HASHED')):
        try:
            setattr(m, attr, val)
        except (AttributeError, TypeError):
            pass


def shell_material():
    """烟熏球壳：透光部分保持清晰（像素不糊），反光部分按 SHELL_ROUGH 柔化。
    细磨砂只是外表面一层浅纹理，它改变的是反光，不应该把透过去的像素也磨糊。"""
    m = bpy.data.materials.new('烟熏球壳')
    try:
        m.use_nodes = True
    except AttributeError:
        pass
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    mix = nt.nodes.new('ShaderNodeMixShader')
    fres = nt.nodes.new('ShaderNodeFresnel')
    fres.inputs['IOR'].default_value = 1.49
    refr = nt.nodes.new('ShaderNodeBsdfTransparent')   # 薄壳：直接透过去，不让整颗球像透镜一样把像素放大变形
    refr.inputs['Color'].default_value = (SHELL_TINT, SHELL_TINT * 1.03, SHELL_TINT * 1.08, 1)
    try:
        gloss = nt.nodes.new('ShaderNodeBsdfGlossy')
    except RuntimeError:
        gloss = nt.nodes.new('ShaderNodeBsdfAnisotropic')
    gloss.inputs['Roughness'].default_value = SHELL_ROUGH
    gloss_amt = nt.nodes.new('ShaderNodeMath')
    gloss_amt.operation = 'MULTIPLY'
    gloss_amt.inputs[1].default_value = SHELL_GLOSS
    nt.links.new(fres.outputs['Fac'], gloss_amt.inputs[0])
    nt.links.new(gloss_amt.outputs[0], mix.inputs[0])
    nt.links.new(refr.outputs[0], mix.inputs[1])
    nt.links.new(gloss.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    m.diffuse_color = (0.05, 0.055, 0.06, 1)
    eevee_transparent(m)
    return m


def diffuser_material():
    """球壳内侧的扩散膜：一部分光被打散（看不到里面的结构），一部分直接透过（像素保持轮廓）。"""
    m = bpy.data.materials.new('扩散膜')
    try:
        m.use_nodes = True
    except AttributeError:
        pass
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    mix = nt.nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value = DIFFUSION
    clear = nt.nodes.new('ShaderNodeBsdfTransparent')
    soft = nt.nodes.new('ShaderNodeBsdfTranslucent')
    soft.inputs['Color'].default_value = (0.6, 0.6, 0.62, 1)
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(soft.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    m.diffuse_color = (0.05, 0.055, 0.06, 1)
    eevee_transparent(m)
    return m


def base_material(finish):
    """底座的四种候选材质。"""
    if finish == '白陶瓷':
        return material('底座 · 白陶瓷', hex_rgb('#FAFAF8'), rough=0.38)
    if finish == '哑光金属':
        return material('底座 · 哑光金属', hex_rgb('#5A606A'), rough=0.42, metal=1.0)
    m = material(f'底座 · {finish}', (0.5, 0.5, 0.5), rough=0.6)
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    coord = nt.nodes.new('ShaderNodeTexCoord')
    if finish == '织物包覆':
        bsdf.inputs['Base Color'].default_value = (*hex_rgb('#7D828A'), 1)
        bsdf.inputs['Roughness'].default_value = 0.95
        for key in ('Sheen Weight', 'Sheen'):
            if key in bsdf.inputs:
                bsdf.inputs[key].default_value = 0.6
        noise = nt.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = 900
        noise.inputs['Detail'].default_value = 2
        bump = nt.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = 0.35
        nt.links.new(coord.outputs['Object'], noise.inputs['Vector'])
        nt.links.new(noise.outputs['Fac'], bump.inputs['Height'])
        nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    elif finish == '胡桃木':
        bsdf.inputs['Roughness'].default_value = 0.5
        wave = nt.nodes.new('ShaderNodeTexWave')
        wave.wave_type = 'BANDS'
        wave.bands_direction = 'Z'
        wave.inputs['Scale'].default_value = 140     # 物体坐标是米：约 4–5 mm 一道木纹
        wave.inputs['Distortion'].default_value = 4
        wave.inputs['Detail'].default_value = 3
        ramp = nt.nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].color = (*hex_rgb('#3A2416'), 1)
        ramp.color_ramp.elements[1].color = (*hex_rgb('#6E4B32'), 1)
        nt.links.new(coord.outputs['Object'], wave.inputs['Vector'])
        nt.links.new(wave.outputs['Fac'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    else:
        raise ValueError(f'不认识的底座材质：{finish}')
    return m


def collection(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def to_object(name, bm, coll, mats, smooth=True, sharp_angle=35):
    if smooth:
        for f in bm.faces:
            f.smooth = True
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if smooth:
        try:
            me.set_sharp_from_angle(angle=math.radians(sharp_angle))
        except AttributeError:
            me.use_auto_smooth = True
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def apply_modifiers(ob):
    mats = list(ob.data.materials)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    if not me.materials:
        for m in mats:
            me.materials.append(m)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    bpy.data.meshes.remove(old)


def boolean(ob, cutter, op='DIFFERENCE'):
    """布尔运算。结果为空（或面数异常变少）时换另一种算法重试；都失败就保留原样并写进检查报告，
    避免出现「整个底座消失」的情况。"""
    backup = ob.data.copy()
    before = len(ob.data.polygons)
    for solver in ('EXACT', 'FLOAT', 'FAST', 'MANIFOLD'):
        mod = ob.modifiers.new('bool', 'BOOLEAN')
        mod.operation = op
        mod.object = cutter
        try:
            mod.solver = solver
        except TypeError:
            ob.modifiers.remove(mod)
            continue
        apply_modifiers(ob)
        if len(ob.data.polygons) >= max(8, before // 4):
            bpy.data.meshes.remove(backup)
            return True
        broken = ob.data
        ob.data = backup.copy()
        bpy.data.meshes.remove(broken)
    ob.data = backup
    report.append(f'⚠ {ob.name} 和 {cutter.name} 的布尔运算失败，已跳过这一步（模型其余部分正常）')
    return False


def revolve(profile, segs=128, matrix=None):
    """把 (r, z) 轮廓绕 Z 轴旋转一圈。"""
    bm = bmesh.new()
    rings = []
    for i in range(segs):
        a = 2 * math.pi * i / segs
        rings.append([bm.verts.new((r * math.cos(a), r * math.sin(a), z)) for r, z in profile])
    n = len(profile)
    for i in range(segs):
        A, B = rings[i], rings[(i + 1) % segs]
        for j in range(n):
            k = (j + 1) % n
            try:
                bm.faces.new((A[j], B[j], B[k], A[k]))
            except ValueError:
                pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if matrix:
        bmesh.ops.transform(bm, matrix=matrix, verts=bm.verts)
    return bm


def ring(r, z, minor, segs=128):
    pts = [(r + minor * math.cos(2 * math.pi * i / 16), z + minor * math.sin(2 * math.pi * i / 16)) for i in range(16)]
    return revolve(pts, segs)


def cylinder(radius, depth, matrix, segs=64, bm=None):
    bm = bm or bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=radius, radius2=radius, depth=depth, matrix=matrix)
    return bm


def box(size, matrix):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=matrix @ Matrix.Diagonal((*size, 1)))
    return bm


def align_z(direction, location):
    """把 Z 轴转到 direction 方向，放到 location。"""
    rot = Vector((0, 0, 1)).rotation_difference(Vector(direction).normalized()).to_matrix().to_4x4()
    return Matrix.Translation(location) @ rot


def truncated_sphere(radius, cut_z_local):
    """球心在原点、在 cut_z_local 处切掉下部的开口球面。"""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=128, v_segments=64, radius=radius)
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, cut_z_local), plane_no=(0, 0, 1), clear_inner=True)
    return bm


# ---------------- 底座轮廓 ----------------

def bezier(t, p0, p1, p2, p3):
    u = 1 - t
    return tuple(u ** 3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t ** 3 * d for a, b, c, d in zip(p0, p1, p2, p3))


# 外壁曲线和平面稿一致：(口外沿) → (底面边)
OUTER = [bezier(i / 64, (BASE_TOP_R, BASE_H), BASE_CURVE[0], BASE_CURVE[1], (BASE_BOTTOM_R, FOOT_H)) for i in range(65)]


def outer_r(z):
    pts = sorted(OUTER, key=lambda p: p[1])
    for (r0, z0), (r1, z1) in zip(pts, pts[1:]):
        if z0 <= z <= z1:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0 or 1)
    return pts[-1][0] if z > pts[-1][1] else pts[0][0]


def sphere_r_at(z):
    dz = z - CENTER_Z
    return math.sqrt(max(0.0, SPHERE_R ** 2 - dz ** 2))


def inner_r(z):
    """底座内壁：外壁往里一个壁厚；离球太近时让壁变薄一点，但始终在外壁里面。"""
    return max(outer_r(z) - WALL_T, min(sphere_r_at(z) + 0.2, outer_r(z) - 0.25))


def base_profile():
    opening = sphere_r_at(RIM_Z) + SLOT
    lip_bottom = BASE_H - LIP_DEPTH
    shelf = FOOT_H + WALL_T
    prof = [(0.0, 0.0), (FOOT_R, 0.0), (FOOT_R, FOOT_H)]    # 底脚：底面、侧面
    prof += [(r, z) for r, z in reversed(OUTER)]            # 主体外壁：从下沿到口
    prof += [(opening, BASE_H), (opening, lip_bottom)]      # 口沿上表面、唇边内侧
    rim_bottom = lip_bottom - RIM_BOARD_T - 0.02
    prof += [(RIM_BOARD_R[1] + 0.05, lip_bottom), (RIM_BOARD_R[1] + 0.05, rim_bottom)]   # 唇边下面一圈浅槽：碗沿板卡在这里
    steps = 40
    for i in range(steps + 1):                               # 内壁：从唇边下面到主体底板
        z = rim_bottom - (rim_bottom - shelf) * i / steps
        prof.append((inner_r(z), z))
    prof += [(FOOT_R - WALL_T, shelf), (FOOT_R - WALL_T, FLOOR_T), (0.0, FLOOR_T)]   # 底脚内腔（电机放在这里）
    return prof, opening


# ---------------- 主流程 ----------------

def clear_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
        for item in list(block):
            if item.users == 0:
                block.remove(item)


def build():
    clear_scene()
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.length_unit = 'CENTIMETERS'

    M = {
        'shell': shell_material(),
        'diffuser': diffuser_material(),
        'carrier': material('灯板（黑）', (0.008, 0.008, 0.01), rough=0.8),
        'led_off': material('灯珠（不亮）', (0.008, 0.008, 0.01), rough=0.8),   # 和灯板一样纯黑，避免正面出现一圈色差
        'base': base_material(BASE_FINISH),
        'felt': material('毛毡唇边（浅灰，和底座接近）', hex_rgb('#BDB6AB'), rough=1.0),
        'mic_hole': material('麦克风孔', (0.02, 0.02, 0.022), rough=1.0),
        'rim_light': material('碗沿状态光', (1, 1, 1), emission=hex_rgb('#56DEFF'), strength=RIM_LIGHT_BRIGHTNESS),
        'pendant': material('挂坠机身（白）', hex_rgb('#FAFAF8'), rough=0.38),
        'pendant_dome': material('挂坠圆顶（黑色亮面）', (0.006, 0.006, 0.008), rough=0.06),
        'pendant_light': material('挂坠灯圈', (0.6, 0.62, 0.6), emission=hex_rgb('#56DEFF'), strength=PENDANT_RING),
        'board': material('电路板', hex_rgb('#2E7D4F'), rough=0.6),
        'metal': material('金属件', hex_rgb('#8AA0C0'), rough=0.3, metal=1.0),
        'part': material('零件占位', hex_rgb('#C9D1DC'), rough=0.6),
        'psu': material('电源占位', hex_rgb('#E58A5A'), rough=0.6),
        'floor': material('桌面', (0.012, 0.013, 0.016), rough=0.6),
    }

    body = collection('外观')
    inner = collection('内部结构')
    tmp = collection('_临时')
    center = Vector((0, 0, CENTER_Z))
    cut_local = -FLAT_BELOW_CENTER

    # 球壳：开口球面 + 实体化（向内加厚），底部切平
    shell = to_object('球壳', truncated_sphere(SPHERE_R, cut_local), body, [M['shell']])
    shell.location = center
    sol = shell.modifiers.new('厚度', 'SOLIDIFY')
    sol.thickness = SHELL_T
    sol.offset = -1
    sol.use_rim = True
    apply_modifiers(shell)

    # 球底板（球体底部切平后的封板，转轴固定在这里）
    plate_r = math.sqrt(max(0.0, (SPHERE_R - SHELL_T) ** 2 - FLAT_BELOW_CENTER ** 2))
    to_object('球底板', cylinder(plate_r, SHELL_T, Matrix.Translation((0, 0, CENTER_Z - FLAT_BELOW_CENTER + SHELL_T / 2))),
              body, [M['carrier']], smooth=False)

    # 扩散膜：贴在球壳内侧
    diffuser = to_object('扩散膜', truncated_sphere(SPHERE_R - SHELL_T - 0.01, cut_local), body, [M['diffuser']])
    diffuser.location = center

    # 球面灯珠软板（3 片，黑色），贴在 3D 打印的球形骨架上
    led_r = SPHERE_R - SHELL_T - LED_GAP
    carrier = to_object('球面灯珠软板（3 片）', truncated_sphere(led_r - 0.06, cut_local), body, [M['carrier']])
    carrier.location = center
    cam_dir = globe_dir(CAM_POLAR, 0.0)
    skel_r = led_r - SKELETON_GAP
    skeleton = to_object('球形骨架（3D 打印）', truncated_sphere(skel_r, cut_local), inner, [M['part']])
    skeleton.location = center
    sk = skeleton.modifiers.new('厚度', 'SOLIDIFY')
    sk.thickness = SKELETON_T
    sk.offset = -1
    apply_modifiers(skeleton)
    hole = to_object('_摄像头孔', cylinder(CAM_HOLE_R, 2.0, align_z(cam_dir, center + cam_dir * skel_r)), tmp, [], smooth=False)
    boolean(skeleton, hole)
    report.append(f'球形骨架：外半径 {skel_r * 10:.1f} mm、壁厚 {SKELETON_T * 10:.0f} mm，软板贴在外面；'
                  f'摄像头孔 Ø{CAM_HOLE_R * 20:.0f} mm 在两眼正中间（极角 {CAM_POLAR:.1f}°）')

    # 像素：整球 1830 颗，位置和 hardware/globe-flex 的软板完全一样（第 17 圈到碗沿每圈 96 颗，一列一列对齐）。
    # 表情和固件（firmware/face/globe.c）一样：表情网格一格 = 一颗灯，第 r 行 = 第 r + 9 圈，第 c 列 = 从正前方往右 (c − 15.5) × 3.75°
    led_mats = [M['led_off']]
    mat_index = {}

    def led_material(v, col):
        level = max(1, round(v * 6))                         # 亮度分 6 档
        key = (col, level)
        if key not in mat_index:
            mat_index[key] = len(led_mats)
            led_mats.append(material(f'灯珠 {col} {level}/6', (1, 1, 1), emission=hex_rgb(col), strength=LED_BRIGHTNESS * level / 6))
        return mat_index[key]

    def face_cells(face):
        cells = {}
        for c, r, v, col in FACES.get(face, []):           # 同一格有几层时（如外侧暗灯、脸红）亮度相加、颜色取亮的
            old = cells.get((c, r))
            cells[(c, r)] = (min(1.0, v + old[0]), col if v > old[0] else old[1]) if old else (v, col)
        return cells

    def led_value(cells, row, az):
        """和固件 sample_face 一样：对齐的那几圈正好落在格子上；上面几圈在左右两格之间平滑取值。"""
        gr = row - GRID_ROW0
        u = GRID / 2 - 0.5 + az / GRID_COL_DEG
        u0 = math.floor(u)
        fu = u - u0
        if fu > 0.98:
            u0, fu = u0 + 1, 0.0
        if fu < 0.02:
            fu = 0.0
        v, col = 0.0, None
        for du, w in ((0, 1 - fu), (1, fu)):
            cell = cells.get((u0 + du, gr))
            if cell and w > 0:
                v += w * cell[0]
                if col is None or w >= 0.5:
                    col = cell[1]
        return v, col

    def led_quad(bm, row, az, lift):
        n = globe_dir(row * ROW_DEG, az)
        east = Vector((math.cos(math.radians(az)), math.sin(math.radians(az)), 0))
        north = n.cross(east).normalized()
        p = n * led_r
        s = LED_SIZE / 2
        return bm.faces.new([bm.verts.new(p + n * lift + a * east * s + b * north * s)
                             for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])

    def visible(row, az):
        return CENTER_Z + globe_dir(row * ROW_DEG, az).z * led_r > RIM_Z - 0.3     # 碗沿以下的看不见，不画

    cells = face_cells(FACE)
    bm = bmesh.new()
    count = lit_count = 0
    for row, az in GLOBE_LEDS:
        if not visible(row, az):
            continue
        v, col = led_value(cells, row, az)
        f = led_quad(bm, row, az, 0.01)
        f.material_index = led_material(v, col) if v > 0.01 else 0
        count += 1
        lit_count += v > 0.01
    leds = to_object('像素（整球）', bm, body, led_mats, smooth=False)
    leds.location = center
    report.append(f'整球像素 {len(GLOBE_LEDS)} 颗（露在碗沿上面 {count} 颗，亮起 {lit_count} 颗，表情：{FACE}）')

    def face_overlay(face, name):
        """只含亮起像素的一层，略高于底层灯珠；视频里靠显示 / 隐藏它来切换表情。"""
        fc = face_cells(face)
        obm = bmesh.new()
        for row, az in GLOBE_LEDS:
            v, col = led_value(fc, row, az)
            if v > 0.01 and visible(row, az):
                led_quad(obm, row, az, 0.02).material_index = led_material(v, col)
        ob = to_object(name, obm, body, list(led_mats), smooth=False)
        ob.location = center
        return ob

    for f in EXTRA_FACES:
        face_overlay(f, f'表情 · {f}')

    # 底座
    prof, opening = base_profile()
    base = to_object('底座', revolve(prof), body, [M['base']])
    report.append(f'底座网格：{len(base.data.polygons)} 个面' + ('' if len(base.data.polygons) > 100 else '（⚠ 生成异常）'))

    # 挂坠半嵌槽：槽口平面先放在外壁上，再往里推到整圈槽边都在外壁里面
    pocket_r = PENDANT_D / 2 + SKIN_T + 0.05       # 2026-11：挂坠外壳整圈包住侧边，带着外壳直接放进来充电
    rim_r = pocket_r + POCKET_WALL_T
    tilt = math.radians(POCKET_TILT)
    normal = Vector((0, -math.cos(tilt), -math.sin(tilt)))        # 朝前、朝下
    side = Vector((1, 0, 0))
    in_plane = normal.cross(side).normalized()
    surface = Vector((0, -outer_r(POCKET_Z), POCKET_Z))

    def ring_pts(center, radius, back=0.0, count=72):
        return [center + radius * (math.cos(a) * side + math.sin(a) * in_plane) - normal * back
                for a in [2 * math.pi * k / count for k in range(count)]]

    inset = -1.0
    while inset < 3.0:
        mouth = surface - normal * inset
        if all(p.z > FOOT_H + 0.05 and math.hypot(p.x, p.y) - outer_r(p.z) < -0.02 for p in ring_pts(mouth, rim_r)):
            break
        inset += 0.02
    floor_pt = mouth - normal * (POCKET_DEPTH + 0.05)
    boss_len = POCKET_DEPTH + 0.05 + POCKET_FLOOR_T
    boss = to_object('_槽加厚', cylinder(rim_r, boss_len, align_z(normal, mouth - normal * boss_len / 2), segs=160), tmp, [])
    boolean(base, boss, 'UNION')
    cutter = to_object('_槽', cylinder(pocket_r, 3.0, align_z(normal, floor_pt + normal * 1.5), segs=160), tmp, [])
    boolean(base, cutter)
    if CHAMFER > 0:
        # 只在上沿：一个往上偏心的斜筒，下口和槽一样大、和槽同心，越往外越往上偏，切出 45° 的斜面
        bot_c = mouth - normal * CHAMFER
        top_c = mouth + normal * 2.0 + in_plane * (2.0 + CHAMFER)
        cb = bmesh.new()
        rings = []
        for ctr in (bot_c, top_c):
            rings.append([cb.verts.new(ctr + pocket_r * (math.cos(a) * side + math.sin(a) * in_plane))
                          for a in [2 * math.pi * k / 160 for k in range(160)]])
        for k in range(160):
            cb.faces.new((rings[0][k], rings[0][(k + 1) % 160], rings[1][(k + 1) % 160], rings[1][k]))
        cb.faces.new(list(reversed(rings[0])))
        cb.faces.new(rings[1])
        bmesh.ops.recalc_face_normals(cb, faces=cb.faces)
        boolean(base, to_object('_上沿倒角', cb, tmp, [], smooth=False))

    plate_z0 = CENTER_Z - FLAT_BELOW_CENTER

    def clearance(p):
        if p.z >= plate_z0:
            return (p - Vector((0, 0, CENTER_Z))).length - SPHERE_R
        return math.hypot(max(0.0, math.hypot(p.x, p.y) - sphere_r_at(plate_z0)), plate_z0 - p.z)

    back_gap = min(clearance(p) for p in ring_pts(mouth, rim_r, boss_len) + [mouth - normal * boss_len])
    center_out = PENDANT_T - POCKET_DEPTH - inset                 # 外壁在这里鼓出来，中间凸出得少
    edge_out = PENDANT_T - POCKET_DEPTH
    report.append(f'挂坠槽：挂坠 Ø{PENDANT_D * 10:.0f}×{PENDANT_T * 10:.0f} mm，槽口朝下 {POCKET_TILT}°，从外壁量下去约 {(POCKET_DEPTH + inset) * 10:.0f} mm 深；'
                  f'挂坠中间{"凸出" if center_out >= 0 else "低于"}外壁 {abs(center_out) * 10:.1f} mm，边缘凸出约 {edge_out * 10:.0f} mm；槽背面离球 {back_gap * 10:.1f} mm')
    if back_gap < 0.2:
        report.append('⚠ 槽背面离球不到 2 mm，可减小 POCKET_DEPTH、挂坠尺寸，或调 POCKET_Z / POCKET_TILT')

    # 碗沿板背后的小舌头和排线插座（hardware/rim-board：舌头外沿 y = 83.07 mm、x = ±5.5，切角到 x = ±7.5；
    # 插座立贴在背面、中心 y = 80.65 mm，排线从下面插）：浅槽在背面加宽放舌头，下面再挖一个放插座和插头的小窝，开口朝里
    lip_bottom = BASE_H - LIP_DEPTH
    rim_bottom = lip_bottom - RIM_BOARD_T - 0.02
    slot_h = lip_bottom - rim_bottom + 0.04                         # 往下多 0.4 mm：舌头背面插座焊盘的焊锡
    for w, y1 in ((0.56, 8.317), (0.76, 8.200)):                  # 舌头 + 0.1 mm 间隙（两块叠出切角）
        y0 = RIM_BOARD_R[0]
        boolean(base, to_object('_舌头槽', box((2 * w, y1 - y0, slot_h), Matrix.Translation((0, (y0 + y1) / 2, lip_bottom - slot_h / 2))), tmp, [], smooth=False))
    nest_d = 1.0                                                   # 插座（3 mm 高）+ 插头 + 线弯过来要约 10 mm
    y0, y1 = 7.60, 8.20                                            # 插座本体 y = 78.7–81.7 mm、x = ±6.05，四周留 0.3 mm
    boolean(base, to_object('_插座窝', box((1.28, y1 - y0, nest_d), Matrix.Translation((0, (y0 + y1) / 2, rim_bottom - nest_d / 2 + 0.001))), tmp, [], smooth=False))
    skin = min(outer_r(z) - math.hypot(0.56, 8.317) for z in (rim_bottom, lip_bottom)), min(outer_r(rim_bottom - nest_d) - y1, outer_r(rim_bottom) - y1)
    report.append(f'碗沿板舌头槽 + 插座窝（背面）：外面剩下的壁最薄 {skin[0] * 10:.2f} mm（舌头槽角上）/ {skin[1] * 10:.2f} mm（插座窝）')
    if min(skin) < 0.05:
        report.append('⚠ 碗沿板舌头槽 / 插座窝外面的壁不到 0.5 mm')

    # 指纹区：底座右前方，付款时按一下（只有付款用指纹，其余确认说一声就行）
    fa = math.radians(-90 + FP_ANGLE)
    radial = Vector((math.cos(fa), math.sin(fa), 0))
    slope = (outer_r(FP_Z + 0.2) - outer_r(FP_Z - 0.2)) / 0.4
    fp_n = (radial - Vector((0, 0, slope))).normalized()
    fp_c = radial * outer_r(FP_Z) + Vector((0, 0, FP_Z)) - fp_n * 0.03
    fp_cut = to_object('_指纹凹位', cylinder(FP_D / 2 + 0.06, 1.0, align_z(fp_n, fp_c + fp_n * 0.5), segs=64), tmp, [])
    boolean(base, fp_cut)
    M['fp'] = material('指纹区', (0.03, 0.032, 0.036), rough=0.25)
    M['fp_ring'] = material('指纹金属环', hex_rgb('#C9CED6'), rough=0.3, metal=1.0)
    to_object('指纹区', cylinder(FP_D / 2, 0.04, align_z(fp_n, fp_c + fp_n * 0.01), segs=64), body, [M['fp']])
    to_object('指纹金属环', revolve([(FP_D / 2 + 0.01 + 0.025 * math.cos(2 * math.pi * i / 10), 0.03 + 0.025 * math.sin(2 * math.pi * i / 10))
                                     for i in range(10)], 64, align_z(fp_n, fp_c)), body, [M['fp_ring']])
    report.append(f'指纹区：底座右前方 {FP_ANGLE}°、离桌面 {FP_Z} cm，直径 {FP_D * 10:.0f} mm（背后模块离球多远见下面的内部结构检查）')

    # 出声孔：藏在底部阴影缝里（主体底面一圈）
    holes = bmesh.new()
    hole_r = (FOOT_R + BASE_BOTTOM_R) / 2
    for i in range(48):
        a = 2 * math.pi * i / 48
        cylinder(0.1, 1.0, Matrix.Translation((hole_r * math.cos(a), hole_r * math.sin(a), FOOT_H)), segs=12, bm=holes)
    hole_ob = to_object('_出声孔', holes, tmp, [], smooth=False)
    boolean(base, hole_ob)

    # 底部缝里的待机光：洒到桌面上
    if GLOW_BRIGHTNESS > 0:
        M['glow'] = material('底部待机光', (1, 1, 1), emission=hex_rgb('#56DEFF'), strength=GLOW_BRIGHTNESS)
        to_object('底部待机光', ring(FOOT_R + 0.2, FOOT_H - 0.05, 0.05), body, [M['glow']])

    # 碗沿：毛毡唇边、状态光、麦克风孔
    to_object('毛毡唇边', ring(opening + 0.01, BASE_H - 0.06, 0.05), body, [M['felt']])
    # 状态光在碗沿外侧边缘、比顶面低一点：朝外打，球面照不到它，不会在亮面球壳上留下倒影
    rim_z = BASE_H - 0.12
    to_object('碗沿状态光', ring(outer_r(rim_z) + 0.01, rim_z, 0.05), body, [M['rim_light']])
    for i, deg in enumerate(MIC_ANGLES):
        a = math.radians(deg)
        to_object(f'麦克风孔 {i + 1}', cylinder(0.07, 0.04, Matrix.Translation((MIC_HOLE_R * math.cos(a), MIC_HOLE_R * math.sin(a), BASE_H + 0.01)), 16),
                  body, [M['mic_hole']], smooth=False)

    # 挂坠（半嵌在槽里）
    if SHOW_PENDANT:
        # 小伊芙：白色机身（6 mm）+ 黑色亮面圆顶（3 mm，本身是按键）+ 交界处一圈状态灯
        body_t = PENDANT_T - 0.3
        back = floor_pt + normal * 0.05
        dome_r = PENDANT_D / 2 * 0.74
        body_prof = [(0, 0), (PENDANT_D / 2 - 0.1, 0), (PENDANT_D / 2, 0.1), (PENDANT_D / 2, body_t - 0.12),
                     (PENDANT_D / 2 - 0.12, body_t), (dome_r + 0.12, body_t), (0, body_t)]
        to_object('挂坠机身', revolve(body_prof, 128, align_z(normal, back)), body, [M['pendant']])
        cap_h = 0.3                                                   # 圆顶高 3 mm：一段球冠
        cap_R = (dome_r ** 2 + cap_h ** 2) / (2 * cap_h)
        cap = [(dome_r * i / 24, body_t + cap_h - (cap_R - math.sqrt(cap_R ** 2 - (dome_r * i / 24) ** 2))) for i in range(25)]
        to_object('挂坠圆顶（按键）', revolve(cap + [(0, body_t)], 128, align_z(normal, back)), body, [M['pendant_dome']])
        CTX['pendant_profiles'] = (body_prof, [(r, z - body_t) for r, z in cap] + [(0, 0)])   # 导出 3D 打印文件用（平放在原点）
        to_object('挂坠灯圈', revolve([(dome_r + 0.06 + 0.04 * math.cos(2 * math.pi * i / 12), body_t + 0.01 + 0.04 * math.sin(2 * math.pi * i / 12))
                                       for i in range(12)], 128, align_z(normal, back)), body, [M['pendant_light']])
        CTX['pendant_back'] = back * 0.01
        CTX['pendant_normal'] = normal.copy()

        def make_mini(face, name):
            mtx = align_z(normal, back)
            up = mtx.to_3x3().inverted() @ Vector((0, 0, 1))
            up.z = 0
            up.normalize()
            right = up.cross(Vector((0, 0, 1)))
            cells, col = MINI_FACES[face]
            mbm = bmesh.new()
            pitch, half = 0.16, 8
            for c, r, v in cells:
                px, py = (c - half) * pitch, (r - half) * pitch
                rho = math.hypot(px, py)
                z = body_t + cap_h - (cap_R - math.sqrt(max(0.0, cap_R ** 2 - rho ** 2))) + 0.004
                ctr = right * px - up * py + Vector((0, 0, z))
                h = pitch * 0.46
                vs = [mbm.verts.new(ctr + a * right * h + b * up * h) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                mbm.faces.new(vs).material_index = led_material(v, col)
            bmesh.ops.transform(mbm, matrix=mtx, verts=mbm.verts)
            return to_object(name, mbm, body, list(led_mats), smooth=False)

        if PENDANT_FACE in MINI_FACES:
            make_mini(PENDANT_FACE, '挂坠小眼睛')
        for f in EXTRA_MINI:
            make_mini(f, f'挂坠小眼睛 · {f}')

    # ---------- 内部结构：按选定零件的实际尺寸（见 正式样机零件清单.md） ----------
    # 底座里：底座主板平放在底脚内腔；3D 打印的电机支架跨过主板、三条腿站在台阶上；电机（空心轴）站在支架中间，
    # 外转子顶上的打印转接盘托住球底板。滑环在球里、电机正上方：外壳跟球转，中间的线往下穿过电机空心轴到底座主板。
    # 电源模块在背面（离电源线近），喇叭在左边朝下（声音从底部阴影缝的出声孔出去），无线充发射板在正面挂坠槽后面。
    plate_z = CENTER_Z - FLAT_BELOW_CENTER                         # 球底板下表面
    shelf = FOOT_H + WALL_T                                        # 底座主体内底面（底脚外面那一圈台阶）
    foot_in = FOOT_R - WALL_T                                      # 底脚内腔半径
    PARTS = {}                                                     # 名字 → (物体, 跟球转?)，最后统一查碰撞

    def part(name, bm, mat, rot=False, printed=False):
        ob = to_object(name, bm, inner, [M[mat]], smooth=False)
        PARTS[name] = (ob, rot)
        if printed:
            PRINTED.append(ob)
        return ob

    M['printed'] = material('3D 打印件', hex_rgb('#F2C14E'), rough=0.6)
    bb_z = FLOOR_T + 0.3                                           # 底座主板垫高 3 mm（下面走线）
    part('底座主板 Ø86', cylinder(BASE_BOARD_R, 0.16, Matrix.Translation((0, 0, bb_z + 0.08))), 'board')
    arm_z0, arm_t = 1.7, 0.4                                       # 电机支架：比主板上最高的插座（约 6 mm）高
    sup = bmesh.new()
    cylinder(2.0, arm_t, Matrix.Translation((0, 0, arm_z0 + arm_t / 2)), bm=sup)
    leg_r = foot_in + 0.5                                          # 腿落在台阶上（底脚壁外侧）
    for a in MOTOR_LEG_ANGLES:
        rad = math.radians(a)
        d = Vector((math.cos(rad), math.sin(rad), 0))
        m = Matrix.Translation(d * (leg_r / 2) + Vector((0, 0, arm_z0 + arm_t / 2))) @ Matrix.Rotation(rad, 4, 'Z')
        bmesh.ops.create_cube(sup, size=1.0, matrix=m @ Matrix.Diagonal((leg_r, 0.8, arm_t, 1)))
        cylinder(0.4, arm_z0 - shelf, Matrix.Translation(d * leg_r + Vector((0, 0, (shelf + arm_z0) / 2))), segs=24, bm=sup)
    part('电机支架（3D 打印）', sup, 'printed', printed=True)
    m_z0 = arm_z0 + arm_t
    part('云台电机 GM2804（带编码器）', cylinder(MOTOR_D / 2, MOTOR_H, Matrix.Translation((0, 0, m_z0 + MOTOR_H / 2))), 'metal')
    hub_t = plate_z - (m_z0 + MOTOR_H)
    if hub_t > 0.05:
        part('转接盘（3D 打印）', cylinder(1.5, hub_t - 0.02, Matrix.Translation((0, 0, m_z0 + MOTOR_H + hub_t / 2))), 'printed',
             rot=True, printed=True)
    sr_z0 = plate_z + SHELL_T
    part('滑环（12 路）', cylinder(SLIP_D / 2, SLIP_H, Matrix.Translation((0, 0, sr_z0 + SLIP_H / 2))), 'part', rot=True)
    board_z = sr_z0 + SLIP_H + 0.3                                  # 球内主板在滑环上面
    part('主控板', cylinder(4.5, 0.16, Matrix.Translation((0, 0, board_z + 0.08))), 'board', rot=True)
    posts = bmesh.new()
    for k in range(3):
        a = math.radians(90 + 120 * k)
        cylinder(0.35, board_z - sr_z0, Matrix.Translation((3.6 * math.cos(a), 3.6 * math.sin(a), (board_z + sr_z0) / 2)), segs=24, bm=posts)
    part('主板支柱（3D 打印）', posts, 'printed', rot=True, printed=True)
    # 电源模块：背面，平放在打印托架上（托架两条腿站在台阶上）
    px, py, pz = PSU_SIZE
    psu_y = MOTOR_D / 2 + 0.3 + py / 2
    psu_z0 = arm_z0 + arm_t + 0.2                                 # 托架压在电机支架背面那条腿上方
    part('内置电源 IRM-30-5', box(PSU_SIZE, Matrix.Translation((0, psu_y, psu_z0 + pz / 2))), 'psu')
    tray = bmesh.new()
    bmesh.ops.create_cube(tray, size=1.0, matrix=Matrix.Translation((0, psu_y, psu_z0 - 0.1)) @ Matrix.Diagonal((px * 0.9, py * 0.6, 0.18, 1)))
    for sx in (-1, 1):
        lx, ly = sx * px * 0.3, psu_y + py * 0.25
        cylinder(0.3, psu_z0 - 0.2 - shelf, Matrix.Translation((lx, ly, (shelf + psu_z0 - 0.2) / 2)), segs=24, bm=tray)
    part('电源托架（3D 打印）', tray, 'printed', printed=True)
    # 喇叭：左边，朝下
    spk_c = Vector((-(foot_in - 0.2), -1.2, 0))
    spk_z0 = arm_z0 + arm_t + 0.15
    part('喇叭 Ø40（朝下）', cylinder(SPK_D / 2, SPK_H, Matrix.Translation(spk_c + Vector((0, 0, spk_z0 + SPK_H / 2)))), 'part')
    # 无线充：线圈在挂坠槽底背面，发射板平放在正面
    part('充电线圈', cylinder(min(QI_COIL_D / 2, pocket_r - 0.3), 0.2, align_z(normal, floor_pt - normal * (POCKET_FLOOR_T + 0.1))), 'metal')
    part('无线充发射板', box((2.5, 2.0, 0.3), Matrix.Translation((0, -(MOTOR_D / 2 + 1.6), arm_z0 + arm_t + 0.3))), 'board')
    # 指纹模块：贴在指纹区背面
    part('指纹模块 R502-A', cylinder(FP_MODULE_D / 2, FP_MODULE_H, align_z(fp_n, fp_c - fp_n * (WALL_T + FP_MODULE_H / 2 - 0.05))), 'part')
    z1 = BASE_H - LIP_DEPTH - 0.005
    z0 = z1 - RIM_BOARD_T
    r0, r1 = RIM_BOARD_R
    part('碗沿板（4 麦克风 + 24 状态灯）', revolve([(r0, z0), (r1, z0), (r1, z1), (r0, z1)], 128), 'board')
    # 隐藏摄像头：在球形骨架里面，镜头对着软板接缝上的小孔（两眼正中间），透过熏黑球壳往外看
    cam_c = center + cam_dir * (skel_r - SKELETON_T - 0.35)
    to_object('隐藏摄像头', box((0.8, 0.6, 0.8), align_z(cam_dir, cam_c)), inner, [M['carrier']], smooth=False)

    # ---------- 碰撞和间隙检查（cm） ----------
    # 跟球转的（球壳、球底板、骨架、转接盘、滑环、主控板）和不动的（底座和里面的零件）之间至少留 MOVING_GAP；
    # 不动的零件之间只查有没有穿模（本来就该贴在一起的除外）
    from mathutils.bvhtree import BVHTree

    def tree(ob):
        tb = bmesh.new()
        tb.from_mesh(ob.data)
        tb.transform(ob.matrix_world)
        t = BVHTree.FromBMesh(tb)
        vs = [v.co.copy() for v in tb.verts]
        tb.free()
        return t, vs

    statics = {n: o for n, (o, r) in PARTS.items() if not r}
    movers = {n: o for n, (o, r) in PARTS.items() if r}
    statics['底座外壳'] = base
    movers.update({'球壳': shell, '球底板': bpy.data.objects['球底板'], '球形骨架': skeleton})
    T = {n: tree(o) for n, o in {**statics, **movers}.items()}
    big = {'底座外壳', '球壳', '球形骨架'}

    def gap(a, b):
        ta, va = T[a]
        tb_, vb = T[b]
        if ta.overlap(tb_):
            return -1.0
        ds = []
        if a not in big:
            ds.append(min(tb_.find_nearest(v)[3] for v in va))
        if b not in big:
            ds.append(min(ta.find_nearest(v)[3] for v in vb))
        return min(ds) if ds else 9.0

    bolted = {('云台电机 GM2804（带编码器）', '转接盘（3D 打印）')}
    touching = {frozenset(p) for p in [('电机支架（3D 打印）', '底座外壳'), ('电机支架（3D 打印）', '云台电机 GM2804（带编码器）'),
                                         ('电源托架（3D 打印）', '底座外壳'), ('电源托架（3D 打印）', '内置电源 IRM-30-5'),
                                         ('指纹模块 R502-A', '底座外壳'), ('充电线圈', '底座外壳'),
                                         ('碗沿板（4 麦克风 + 24 状态灯）', '底座外壳')]}
    problems = []
    tightest = []
    for a in statics:
        for b in movers:
            if (a, b) in bolted:
                continue
            g = gap(a, b)
            tightest.append((g, a, b))
            if g < MOVING_GAP:
                problems.append(f'{a} ↔ {b}（转动件）：{"穿模" if g < 0 else f"只有 {g * 10:.1f} mm"}')
    names = list(statics)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if frozenset((a, b)) in touching:
                continue
            if T[a][0].overlap(T[b][0]):
                problems.append(f'{a} ↔ {b}：穿模')
    tightest.sort()
    report.append('内部结构（按实际零件尺寸）：' + ('没有碰撞，转动件间隙都够' if not problems else '⚠ ' + '；'.join(problems)))
    report.append('转动件最紧的几处：' + '；'.join(f'{a}↔{b} {g * 10:.1f} mm' for g, a, b in tightest[:4]))
    report.append(f'球底切平：球心下 {FLAT_BELOW_CENTER} cm（离桌面 {plate_z:.1f} cm），切口直径 {2 * sphere_r_at(plate_z):.1f} cm；'
                  f'底座净高 {plate_z - shelf:.1f} cm；球内主板离桌面 {board_z:.1f} cm')

    # ---------- 剖面 ----------
    if SECTION:
        # 沿 x = 0 平面切掉右半边（用平面切，不用布尔：软板、扩散膜这些是没有厚度的曲面，布尔会出错）
        cut_too = [bpy.data.objects['球底板']] + [o for o, _ in PARTS.values() if o.name.startswith(('碗沿板', '主控板', '底座主板'))]
        for ob in (shell, diffuser, carrier, skeleton, leds, base, *cut_too):
            apply_modifiers(ob)
            inv = ob.matrix_basis.inverted()
            cbm = bmesh.new()
            cbm.from_mesh(ob.data)
            bmesh.ops.bisect_plane(cbm, geom=cbm.verts[:] + cbm.edges[:] + cbm.faces[:], plane_co=inv @ Vector((0, 0, 0)),
                                   plane_no=(inv.to_3x3() @ Vector((1, 0, 0))).normalized(), clear_outer=True)
            cbm.to_mesh(ob.data)
            cbm.free()

    # 电源接口：底脚背面，藏在阴影缝里，从正面看不到
    port = to_object('_电源口', box((1.0, 1.2, 0.45), Matrix.Translation((0, FOOT_R, 0.32))), tmp, [], smooth=False)
    boolean(base, port)
    if SHOW_CABLE:
        M['cable'] = material('电源线', (0.02, 0.02, 0.022), rough=0.6)
        to_object('电源线', cylinder(0.22, 25.0, align_z((0, 1, 0), Vector((0, FOOT_R - 0.3 + 12.5, 0.24))), segs=24), body, [M['cable']])
    report.append('电源：插墙上插座（内置电源模块，无需外置适配器），接口在底脚背面的阴影缝里')

    # 布尔运算后重新整理底座的光滑着色，避免挖槽周围出现发虚的色块
    base.data.polygons.foreach_set('use_smooth', [True] * len(base.data.polygons))
    try:
        base.data.set_sharp_from_angle(angle=math.radians(30))
    except AttributeError:
        base.data.use_auto_smooth = True
        base.data.auto_smooth_angle = math.radians(30)
    wn = base.modifiers.new('加权法线', 'WEIGHTED_NORMAL')
    wn.keep_sharp = True

    # 清理临时物体
    for ob in list(tmp.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.collections.remove(tmp)

    # 统一换算成米（Blender 默认单位），灯光和相机按米设置
    for ob in list(body.objects) + list(inner.objects):
        ob.data.transform(Matrix.Scale(0.01, 4))
        ob.location *= 0.01

    # 桌面
    stage = collection('场景')
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1.5)
    floor = to_object('桌面', bm, stage, [M['floor']], smooth=False)
    if TRANSPARENT_BG:
        floor.is_shadow_catcher = True          # 只留影子，桌面本身透明

    setup_render(stage)

    # ---------- 检查报告 ----------
    slot = opening - sphere_r_at(RIM_Z)
    report.insert(0, f'底座材质：{BASE_FINISH}')
    report.insert(0, f'整机总高 {CENTER_Z + SPHERE_R:.1f} cm，底座高 {BASE_H} cm，露出 {EXPOSED} cm，比例 {BASE_H / EXPOSED:.3f}')
    report.append(f'碗口窄缝：{slot * 10:.1f} mm')
    if EXPORT_DIR:
        export_parts(shell, base)
    text = bpy.data.texts.get('检查报告') or bpy.data.texts.new('检查报告')
    text.from_string('\n'.join(report))
    print('\n'.join(report))

    if RENDER_PATH:
        sc.render.filepath = RENDER_PATH
        bpy.ops.render.render(write_still=True)


def setup_render(stage):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 128
    try:
        sc.cycles.use_denoising = True
    except AttributeError:
        pass
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1200
    sc.render.film_transparent = TRANSPARENT_BG
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA' if TRANSPARENT_BG else 'RGB'
    sc.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in sc.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Filmic'

    world = sc.world or bpy.data.worlds.new('World')
    sc.world = world
    try:
        world.use_nodes = True
    except AttributeError:
        pass
    bg = world.node_tree.nodes.get('Background') if world.node_tree else None
    if bg:
        bg.inputs[0].default_value = (0.004, 0.005, 0.008, 1)
        bg.inputs[1].default_value = 1.0

    def light(name, loc, energy, size, color=(1, 1, 1), mirror=True):
        ld = bpy.data.lights.new(name, 'AREA')
        ld.energy, ld.size, ld.color = energy, size, color
        ld.shape = 'DISK'                           # 圆形灯：球面上的高光是柔和的圆点，不像窗户
        ob = bpy.data.objects.new(name, ld)
        ob.location = loc
        ob.rotation_euler = (Vector((0, 0, 0.08)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        if not mirror:                              # 只照亮东西，不在亮面球壳上映出灯的样子
            try:
                ob.visible_glossy = False
            except AttributeError:
                pass
            try:
                ld.specular_factor = 0.0             # EEVEE 用这个：这盏灯不出高光倒影
            except AttributeError:
                pass
        stage.objects.link(ob)

    light('主光', (-0.75, -0.25, 1.25), 110, 0.3)      # 高、偏侧：球上的倒影落在左上方，不压在眼睛上
    light('轮廓光', (0.35, 0.4, 0.35), 30, 0.3, (0.8, 0.9, 1.0))
    light('补光', (0.85, 0.05, 0.55), 14, 0.9, mirror=False)   # 侧上方的大柔光：只照亮，不在球壳上映出一块灰色大圆片（以前右上角那块「像零件」的就是它）

    cd = bpy.data.cameras.new('相机')
    cd.lens = 85
    cam = bpy.data.objects.new('相机', cd)
    if SECTION:
        cam.location = (0.6, -0.22, 0.11)                      # 从右前方侧面看切开的一半：底座里和球底的零件都看得到
        target = Vector((0, 0, 0.05))
    else:
        cam.location = (0.0, -0.66, 0.24)
        target = Vector((0, 0, 0.078))
    cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
    stage.objects.link(cam)
    sc.camera = cam


def pivot(name, loc, names):
    """建一个空物体当转轴，把这些物体挂上去（保持原位）。"""
    piv = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(piv)
    piv.location = loc
    bpy.context.view_layer.update()
    inv = piv.matrix_world.inverted()
    for ob in bpy.data.objects:
        if any(ob.name == n or (n.endswith('*') and ob.name.startswith(n[:-1])) for n in names):
            ob.parent = piv
            ob.matrix_parent_inverse = inv
    return piv


BALL_PARTS = ['球壳', '扩散膜', '球面灯珠软板（3 片）', '球形骨架（3D 打印）', '像素（整球）', '球底板', '主控板', '隐藏摄像头', '表情 · *',
              '转接盘（3D 打印）', '滑环（12 路）', '主板支柱（3D 打印）']
PENDANT_PARTS = ['挂坠机身', '挂坠圆顶（按键）', '挂坠灯圈', '挂坠小眼睛*']


def aim(cam, loc, target, lens=None):
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    if lens:
        cam.data.lens = lens


ANGLES = [  # 名字, 相机位置, 看向, 镜头, 球转多少度（正脸朝向相机）
    ('01_正面', (0.0, -0.66, 0.24), (0, 0, 0.078), 85, 0),
    ('02_左前45度', (-0.47, -0.47, 0.22), (0, 0, 0.078), 85, -45),
    ('03_右侧', (0.66, -0.02, 0.18), (0, 0, 0.078), 85, 0),
    ('04_背面', (0.22, 0.62, 0.14), (0, 0, 0.07), 85, 0),
    ('05_俯视', (0.0, -0.32, 0.62), (0, 0, 0.06), 85, 0),
    ('06_挂坠特写', (0.06, -0.33, 0.07), (0, -0.07, 0.035), 85, 0),
]


def render_angles():
    import os
    global TRANSPARENT_BG
    os.makedirs(ANGLES_DIR, exist_ok=True)
    TRANSPARENT_BG = True
    for name, loc, target, lens, turn in ANGLES:
        build()
        piv = pivot('球体转轴', (0, 0, CENTER_Z * 0.01), BALL_PARTS)
        piv.rotation_euler.z = math.radians(turn)
        aim(bpy.context.scene.camera, loc, target, lens)
        bpy.context.scene.render.filepath = os.path.join(ANGLES_DIR, f'{name}.png')
        bpy.ops.render.render(write_still=True)


# ---------- 视频 ----------
VIDEO_FACES = ('calm', 'blink', 'happy', 'curious', 'talk_a', 'talk_b', 'talk_c', 'joy')
END = 960      # 30 fps，32 秒

# 球上的表情时间线：(从第几帧开始, 表情)；None = 不亮
FACE_TIMELINE = [(1, None), (100, 'calm'), (150, 'blink'), (155, 'calm'), (210, 'happy'), (270, 'curious')]
FACE_TIMELINE += [(330 + i * 5, ('talk_b', 'talk_c', 'talk_a', 'talk_b', 'talk_a', 'talk_c')[i % 6]) for i in range(16)]
FACE_TIMELINE += [(410, 'calm'), (700, 'joy'), (770, 'calm'), (880, 'blink'), (885, 'calm')]
MINI_TIMELINE = [(1, None), (470, 'calm'), (600, None), (665, 'charging')]

TITLES = [  # 文字, 开始帧, 结束帧, 字号（米）, 上下位置
    ('伊芙。', 15, 88, 0.011, 0.0),
    ('会转身，看着你。', 140, 205, 0.0072, 0.042),
    ('一双会说话的眼睛。', 225, 400, 0.0072, 0.042),
    ('出门，它跟着你。', 480, 595, 0.0072, 0.042),
    ('回家，它接着办。', 670, 770, 0.0072, 0.042),
    ('伊芙 iF', 870, END, 0.013, 0.008),
    ('一个代理，两个身体。', 885, END, 0.0055, -0.012),
]

CAMERA_KEYS = [  # 帧, 相机位置, 看向
    (1, (0, -1.15, 0.13), (0, 0, 0.075)),
    (150, (0, -0.78, 0.15), (0, 0, 0.075)),
    (210, (0, -0.72, 0.17), (0, 0, 0.075)),
    (300, (-0.22, -0.68, 0.19), (0, 0, 0.075)),
    (400, (-0.42, -0.56, 0.22), (0, 0, 0.075)),
    (450, (-0.10, -0.38, 0.08), (0, -0.07, 0.045)),
    (480, (0.04, -0.30, 0.065), (0, -0.075, 0.05)),
    (600, (0.05, -0.29, 0.06), (0, -0.075, 0.05)),
    (680, (-0.18, -0.66, 0.16), (0, 0, 0.075)),
    (780, (0, -0.72, 0.17), (0, 0, 0.075)),
    (END, (0, -1.05, 0.40), (0, 0, 0.09)),
]
BALL_TURN = [(1, -75), (95, -75), (140, 0), (300, 0), (360, -35), (600, -35), (660, 0)]


def find_font():
    import os
    for path in ('C:/Windows/Fonts/msyh.ttc', 'C:/Windows/Fonts/msyhbd.ttc', 'C:/Windows/Fonts/simhei.ttf',
                 '/System/Library/Fonts/PingFang.ttc', '/System/Library/Fonts/STHeiti Medium.ttc',
                 '/System/Library/Fonts/Hiragino Sans GB.ttc', '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'):
        if os.path.exists(path):
            try:
                return bpy.data.fonts.load(path)
            except RuntimeError:
                continue
    return None


def emission_input(mat):
    bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    return bsdf.inputs['Emission Strength']


def key_value(sock, frame, value):
    sock.default_value = value
    sock.keyframe_insert('default_value', frame=frame)


def show_spans(ob, spans):
    def vis(frame, on):
        ob.hide_render = ob.hide_viewport = not on
        ob.keyframe_insert('hide_render', frame=frame)
        ob.keyframe_insert('hide_viewport', frame=frame)
    vis(1, False)
    for a, b in spans:
        vis(a, True)
        if b <= END:
            vis(b, False)


def timeline_spans(timeline, name):
    spans = []
    for i, (start, face) in enumerate(timeline):
        if face == name:
            end = timeline[i + 1][0] if i + 1 < len(timeline) else END + 1
            spans.append((start, end))
    return spans


def use_eevee(sc):
    for engine in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
        try:
            sc.render.engine = engine
            break
        except TypeError:
            continue
    for attr, val in (('use_raytracing', True), ('taa_render_samples', 16 if VIDEO_PREVIEW else 64),
                      ('use_bloom', True), ('use_ssr', True), ('use_gtao', True)):
        try:
            setattr(sc.eevee, attr, val)
        except AttributeError:
            pass


def set_video_output(sc):
    import os
    os.makedirs(VIDEO_DIR, exist_ok=True)
    st = sc.render.image_settings
    try:
        st.media_type = 'VIDEO'
    except (AttributeError, TypeError):
        pass
    try:
        st.file_format = 'FFMPEG'
        sc.render.ffmpeg.format = 'MPEG4'
        sc.render.ffmpeg.codec = 'H264'
        sc.render.ffmpeg.constant_rate_factor = 'HIGH'
        sc.render.filepath = os.path.join(VIDEO_DIR, '伊芙IF_产品视频_' + ('预览' if VIDEO_PREVIEW else '1080p') + '_')
        return '视频文件（MP4）'
    except (AttributeError, TypeError):
        try:
            st.media_type = 'IMAGE'
        except (AttributeError, TypeError):
            pass
        st.file_format = 'PNG'
        sc.render.filepath = os.path.join(VIDEO_DIR, 'frames', 'frame_')
        return '逐帧 PNG 图片（这个 Blender 版本不能直接出 MP4）'


def make_video():
    global FACE, PENDANT_FACE, EXTRA_FACES, EXTRA_MINI, TRANSPARENT_BG
    FACE, PENDANT_FACE, TRANSPARENT_BG = '', '', False
    EXTRA_FACES, EXTRA_MINI = VIDEO_FACES, ('calm', 'charging')
    build()
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, END
    sc.render.fps = 30
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.resolution_percentage = 50 if VIDEO_PREVIEW else 100
    use_eevee(sc)
    out = set_video_output(sc)

    # 球：转身看向镜头
    ball = pivot('球体转轴', (0, 0, CENTER_Z * 0.01), BALL_PARTS)
    for frame, deg in BALL_TURN:
        ball.rotation_euler.z = math.radians(deg)
        ball.keyframe_insert('rotation_euler', index=2, frame=frame)

    # 表情切换
    for f in VIDEO_FACES:
        ob = bpy.data.objects.get(f'表情 · {f}')
        if ob:
            show_spans(ob, timeline_spans(FACE_TIMELINE, f))
    for f in ('calm', 'charging'):
        ob = bpy.data.objects.get(f'挂坠小眼睛 · {f}')
        if ob:
            show_spans(ob, timeline_spans(MINI_TIMELINE, f))

    # 挂坠：从槽里出来，再回去
    if 'pendant_back' in CTX:
        pend = pivot('挂坠转轴', CTX['pendant_back'], PENDANT_PARTS)
        home = pend.location.copy()
        out_pos = home + CTX['pendant_normal'] * 0.03 + Vector((0, 0, 0.025))
        for frame, loc in ((1, home), (450, home), (500, out_pos), (600, out_pos), (650, home)):
            pend.location = loc
            pend.keyframe_insert('location', frame=frame)

    # 灯光：从全黑里慢慢亮起，结尾再暗下去
    lights = {n: bpy.data.objects[n].data for n in ('主光', '轮廓光', '补光')}
    for name, keys in (('主光', ((1, 0), (70, 110), (900, 110), (950, 15))),
                       ('轮廓光', ((1, 0), (40, 30), (930, 30), (960, 10))),
                       ('补光', ((1, 0), (90, 10), (950, 2)))):
        for frame, energy in keys:
            lights[name].energy = energy
            lights[name].keyframe_insert('energy', frame=frame)

    # 发光件：底部待机光呼吸、聆听时碗沿亮、挂坠拿出来时灯圈亮
    glows = {'底部待机光': ((1, 0), (40, 3), (80, 0.6), (860, 0.6), (900, 3), (940, 0.6)),
             '碗沿状态光': ((1, 0), (330, 0), (336, 3), (405, 3), (412, 0)),
             '挂坠灯圈': ((1, 0), (470, 0), (476, 4), (595, 4), (600, 0))}
    for mat_name, keys in glows.items():
        mat = bpy.data.materials.get(mat_name)
        if mat:
            for frame, val in keys:
                key_value(emission_input(mat), frame, val)

    # 相机：用一个目标点控制朝向
    cam = sc.camera
    cam.data.lens = 50
    target = bpy.data.objects.new('相机目标', None)
    sc.collection.objects.link(target)
    con = cam.constraints.new('TRACK_TO')
    con.target = target
    con.track_axis = 'TRACK_NEGATIVE_Z'
    con.up_axis = 'UP_Y'
    for frame, loc, tgt in CAMERA_KEYS:
        cam.location, target.location = loc, tgt
        cam.keyframe_insert('location', frame=frame)
        target.keyframe_insert('location', frame=frame)

    # 标题：白字，淡入淡出，挂在相机前面
    font = find_font()
    if font is None:
        report.append('⚠ 没找到中文字体，视频里不加文字（可以之后在剪辑软件里加）')
    else:
        for i, (text, a, b, size, y) in enumerate(TITLES):
            cu = bpy.data.curves.new(f'标题{i}', 'FONT')
            cu.body = text
            cu.font = font
            cu.size = size
            cu.align_x, cu.align_y = 'CENTER', 'CENTER'
            ob = bpy.data.objects.new(f'标题{i}', cu)
            sc.collection.objects.link(ob)
            ob.parent = cam
            ob.location = (0, y, -0.3)
            for attr in ('visible_shadow', 'visible_glossy', 'visible_diffuse', 'visible_transmission'):
                try:
                    setattr(ob, attr, False)
                except AttributeError:
                    pass
            mat = material(f'标题{i}', (0, 0, 0), emission=(1, 1, 1), strength=0)
            cu.materials.append(mat)
            sock = emission_input(mat)
            for frame, val in ((a, 0), (a + 12, 2.5), (max(a + 13, b - 12), 2.5), (b, 0)):
                key_value(sock, min(frame, END), val)

    sc.frame_set(1)
    report.append(f'视频：{END} 帧（30 fps，约 {END / 30:.0f} 秒），输出为{out}，保存到 {VIDEO_DIR}')
    text = bpy.data.texts.get('检查报告') or bpy.data.texts.new('检查报告')
    text.from_string('\n'.join(report))
    bpy.ops.render.render(animation=True)


def export_parts(shell, base):
    """导出 3D 打印文件（STL，单位毫米）：
    底座（正式版）、底座_样机版（底板中间开 Ø50 孔：买来的 16 cm 亚克力整球放进去，正好卡在设计高度）、
    挂坠机身、挂坠圆顶、球形骨架（软板贴在它外面），以及球壳（想用透明树脂打印时用）。挂坠零件平放在原点，方便切片软件直接打印。"""
    parts = [base, shell, bpy.data.objects['球形骨架（3D 打印）']] + PRINTED
    # 样机版底座：整球的底部会碰到底脚内腔的底板，开一个孔让球沉下去，孔边正好托住球
    mock = base.copy()
    mock.data = base.data.copy()
    mock.name = '底座_样机版'
    bpy.context.scene.collection.objects.link(mock)
    floor_z = FLOOR_T
    hole_r = math.sqrt(max(SPHERE_R ** 2 - (CENTER_Z - floor_z) ** 2, 0.0))
    cutter = to_object('_样机孔', cylinder(hole_r, 4.0, Matrix.Translation((0, 0, 0))), bpy.context.scene.collection, [], smooth=False)
    cutter.data.transform(Matrix.Scale(0.01, 4))
    boolean(mock, cutter)
    bpy.data.objects.remove(cutter, do_unlink=True)
    parts.append(mock)
    report.append(f'样机版底座：底板中间开 Ø{2 * hole_r * 10:.0f} mm 孔，16 cm 亚克力球放进去后球心在 {CENTER_Z:.1f} cm，和设计一致')
    # 挂坠的打印件不从这里出：以 tools/pendant_case.py 为准（机身带外壳卡槽、后盖、圆顶光圈三件）
    export_stl(parts)
    for ob in parts:
        if ob.name.endswith('_打印') or ob is mock:
            bpy.data.objects.remove(ob, do_unlink=True)


def export_stl(objs):
    import os
    os.makedirs(EXPORT_DIR, exist_ok=True)
    for ob in objs:
        bpy.ops.object.select_all(action='DESELECT')
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        path = os.path.join(EXPORT_DIR, f'{ob.name}.stl')
        try:
            bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True, global_scale=1000)
        except AttributeError:
            bpy.ops.export_mesh.stl(filepath=path, use_selection=True, global_scale=1000)
        report.append(f'已导出 {path}（单位毫米）')


if VIDEO_DIR:
    make_video()
elif ANGLES_DIR:
    render_angles()
elif DECK_DIR:
    import os
    os.makedirs(DECK_DIR, exist_ok=True)
    TRANSPARENT_BG = True
    for FACE in DECK_FACES:
        build()
        bpy.context.scene.render.filepath = os.path.join(DECK_DIR, f'设计稿_{FACE}.png')
        bpy.ops.render.render(write_still=True)
elif COMPARE_DIR:
    import os
    os.makedirs(COMPARE_DIR, exist_ok=True)
    for BASE_FINISH in ('哑光金属', '白陶瓷', '织物包覆', '胡桃木'):
        build()
        bpy.context.scene.render.filepath = os.path.join(COMPARE_DIR, f'底座_{BASE_FINISH}.png')
        bpy.ops.render.render(write_still=True)
else:
    build()
