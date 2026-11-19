"""IF 演示页的穿戴层：每款头盔（连同配套的挂坠外壳）、每种底座套各渲一层透明图，相机和 render_preview_frames.py 完全一样，
网页把它叠在照片底图上。球、底座设成「挡板」（holdout）：被它们挡住的地方留空，叠上去前后关系就是对的。
底座套用浅灰色渲（只留明暗和布纹），网页里再按选的颜色上色，9 种颜色都能用。

  python3 tools/render_preview_layers.py <完全体.blend> <输出文件夹> [--fast] [--only bear,knit]
输出：h_<头盔>_<角度>.png、s_<材质>_<角度>.png（往下看 8°，每 30° 一张）+ layers.json
"""
import json
import math
import sys

import bpy
from mathutils import Matrix, Vector

args = [a for a in sys.argv[1:] if not a.startswith('--')]
BLEND, OUT = args[0], args[1]
FAST = '--fast' in sys.argv
ONLY = set(sys.argv[sys.argv.index('--only') + 1].split(',')) if '--only' in sys.argv else None
PITCH, STEP, SIZE, LENS = 8, 30, 700, 160.0
HELMETS = {'小厨师': 'chef', '小宇航员': 'astronaut', '小消防员': 'firefighter', '小警察': 'police', '小护士': 'nurse', '小飞行员': 'pilot',
           '小魔法师': 'wizard', '小海盗': 'pirate', '小侦探': 'detective', '小恐龙': 'dino', '小猫': 'kitty', '熊猫': 'panda', '小狗': 'dog',
           '小猪': 'piggy', '小鸡': 'chick', '青蛙': 'frog', '小熊': 'bear', '云朵': 'cloud'}
SLEEVES = {'针织': 'knit', '毛呢': 'wool', '皮革': 'leather', '亲肤硅胶': 'silicone'}

bpy.ops.wm.open_mainfile(filepath=BLEND)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 8 if FAST else 16
sc.cycles.use_denoising = True
sc.render.film_transparent = True
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGBA'
sc.render.resolution_x = sc.render.resolution_y = SIZE
sc.render.resolution_percentage = 100

tops = {c.name.split('（')[0]: c for c in sc.collection.children}
C_HELM, C_SKIN, C_SLV = tops['头盔'], tops['挂坠外壳'], tops['底座套']
dress = set()
for top in (C_HELM, C_SKIN, C_SLV):
    for ch in top.children:
        ch.hide_render = True
        dress.update(o.name for o in ch.all_objects)
for o in bpy.data.objects:                                   # 球、底座、里面的零件：挡板；灯、电源线、桌面：不画
    if o.name in dress or o.type != 'MESH':
        continue
    if o.name.startswith('像素') or o.name.startswith('表情 · ') or o.name in ('电源线', '桌面', '碗沿状态光', '底部待机光'):
        o.hide_render = True
    else:
        o.is_holdout = True
for m in bpy.data.materials:                                 # 底座套：浅灰（网页里上色）
    if m.name.startswith('底座套') and m.use_nodes:
        for n in m.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED':
                n.inputs['Base Color'].default_value = (0.62, 0.62, 0.62, 1)

ball = bpy.data.objects['球壳']
C = ball.matrix_world.translation.copy()
C.z = ball.location.z
R = ball.dimensions.x / 2
TARGET = C + Vector((0, 0, 0.01))                         # 比底图取景宽、往上留空：高帽子、耳朵不出画面
D = (LENS / 36.0) * R / 0.22                               # 球的半径约占画面宽的 22%（网页按 layers.json 的球心、半径缩放对齐）
cam = sc.camera
cam.data.lens = LENS
cam.data.sensor_fit = 'HORIZONTAL'
cam.data.sensor_width = 36.0
lights = [(o, o.location.copy(), o.rotation_euler.copy()) for o in sc.objects if o.type == 'LIGHT']


def shoot(name, yaw):
    a, e = math.radians(yaw), math.radians(PITCH)
    cam.location = TARGET + D * Vector((math.cos(e) * math.sin(a), -math.cos(e) * math.cos(a), math.sin(e)))
    cam.rotation_euler = (TARGET - cam.location).to_track_quat('-Z', 'Y').to_euler()
    rot = Matrix.Rotation(a, 4, 'Z')
    for o, loc, re in lights:
        o.location = rot @ loc
        o.rotation_euler = (rot.to_3x3() @ re.to_matrix()).to_euler()
    bpy.context.view_layer.update()
    sc.render.filepath = f'{OUT}/{name}.png'
    bpy.ops.render.render(write_still=True)
    print('rendered', name, flush=True)


done = {'helm': [], 'sleeve': []}
for top, table, prefix, kind in ((C_HELM, HELMETS, 'h', 'helm'), (C_SLV, SLEEVES, 's', 'sleeve')):
    for ch in top.children:
        cn = ch.name.split('（')[0]
        key = table.get(cn)
        if not key or (ONLY and key not in ONLY):
            continue
        ch.hide_render = False
        skin = next((s for s in C_SKIN.children if s.name.split('（')[0].split('.')[0] == cn), None) if kind == 'helm' else None   # 和头盔同名，Blender 自动加了 .001
        if skin:
            skin.hide_render = False                         # 头盔那一层连同配套的挂坠外壳
        for yaw in range(0, 360, STEP):
            shoot(f'{prefix}_{key}_{yaw:03d}', yaw)
        ch.hide_render = True
        if skin:
            skin.hide_render = True
        done[kind].append(key)
def project(p):
    q = cam.matrix_world.inverted() @ p
    f = cam.data.lens / cam.data.sensor_width
    return SIZE * (0.5 + f * q.x / -q.z), SIZE * (0.5 - f * q.y / -q.z)


cx, cy = project(C)
ex, ey = project(C + cam.matrix_world.to_3x3() @ Vector((R, 0, 0)))
json.dump({'size': SIZE, 'pitch': -PITCH, 'step': STEP, 'cx': round(cx, 2), 'cy': round(cy, 2), 'r': round(math.hypot(ex - cx, ey - cy), 2), **done},
          open(f'{OUT}/layers.json', 'w'))
