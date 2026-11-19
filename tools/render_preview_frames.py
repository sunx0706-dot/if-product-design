"""IF 演示页（firmware/face/globe_preview.html）用的照片级底图：完全体模型绕一圈拍，球上的灯全关、背景透明（桌面只留影子），
网页按用户拖到的角度挑最近的一张当底图，再把固件算出来的 1830 颗灯、碗沿光、头盔叠上去。

  python3 tools/render_preview_frames.py <完全体.blend> <输出文件夹> [--fast] [--only 平视]
输出：<输出文件夹>/p08_000.png …（往下看 8° 每 10° 一张、35° 每 30°、60° 每 45°）+ frames.json（每张图里球心在哪、球多大）

相机：长焦（160 mm）、离得远（约 1.2 m），几乎没有透视，和网页里按正交投影画的灯对得上。
灯光跟着相机一起绕（像机器放在转盘上转），每个角度都一样好看。
"""
import json
import math
import sys

import bpy
from mathutils import Matrix, Vector

args = [a for a in sys.argv[1:] if not a.startswith('--')]
BLEND, OUT = args[0], args[1]
FAST = '--fast' in sys.argv
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else None
SETS = [(8, 10), (35, 30), (60, 45)]                      # (往下看的角度, 每隔几度一张)：共 56 张
SIZE = 1000
LENS = 160.0

bpy.ops.wm.open_mainfile(filepath=BLEND)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 10 if FAST else 24
sc.cycles.use_denoising = True
sc.render.film_transparent = True
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGBA'
sc.render.resolution_x = sc.render.resolution_y = SIZE
sc.render.resolution_percentage = 100
desk = bpy.data.objects.get('桌面')
if desk:
    desk.is_shadow_catcher = True
for o in bpy.data.objects:
    if o.name.startswith('像素') or o.name.startswith('表情 · ') or o.name in ('电源线', '碗沿状态光', '底部待机光'):
        o.hide_render = True                              # 球上的灯、碗沿光、底部待机光全关（网页按状态自己画）；电源线在透明背景下会断掉
for top in sc.collection.children:                        # 不穿戴：头盔、挂坠外壳、底座套都收起来
    if top.name.startswith(('头盔', '挂坠外壳', '底座套')):
        for ch in top.children:
            ch.hide_render = True

ball = bpy.data.objects['球壳']
C = ball.matrix_world.translation.copy()
C.z = ball.location.z
R = ball.dimensions.x / 2
TARGET = C + Vector((0, 0, -0.035))                       # 画面中心比球心低一点，底座整个放得下
D = (LENS / 36.0) * R / 0.30                              # 球的半径约占画面宽的 30%
cam = sc.camera
cam.data.lens = LENS
cam.data.sensor_fit = 'HORIZONTAL'
cam.data.sensor_width = 36.0
cam.data.clip_end = 10
lights = [(o, o.location.copy(), o.rotation_euler.copy()) for o in sc.objects if o.type == 'LIGHT']


def project(p):
    inv = cam.matrix_world.inverted()
    q = inv @ p
    f = cam.data.lens / cam.data.sensor_width
    return SIZE * (0.5 + f * q.x / -q.z), SIZE * (0.5 - f * q.y / -q.z)


frames = []
for pitch, step in SETS:
    if ONLY and ONLY != f'p{pitch:02d}':
        continue
    for yaw in range(0, 360, step):
        a, e = math.radians(yaw), math.radians(pitch)
        cam.location = TARGET + D * Vector((math.cos(e) * math.sin(a), -math.cos(e) * math.cos(a), math.sin(e)))
        cam.rotation_euler = (TARGET - cam.location).to_track_quat('-Z', 'Y').to_euler()
        rot = Matrix.Rotation(a, 4, 'Z')
        for o, loc, re in lights:
            o.location = rot @ loc
            o.rotation_euler = (rot.to_3x3() @ re.to_matrix()).to_euler()
        bpy.context.view_layer.update()
        name = f'p{pitch:02d}_{yaw:03d}'
        sc.render.filepath = f'{OUT}/{name}.png'
        bpy.ops.render.render(write_still=True)
        cx, cy = project(C)
        right = cam.matrix_world.to_3x3() @ Vector((1, 0, 0))
        ex, ey = project(C + right * R)
        frames.append({'name': name, 'pitch': -pitch, 'yaw': yaw, 'cx': round(cx, 2), 'cy': round(cy, 2), 'r': round(math.hypot(ex - cx, ey - cy), 2)})
        print('rendered', name, flush=True)
json.dump({'size': SIZE, 'frames': frames}, open(f'{OUT}/frames.json', 'w'), ensure_ascii=False)
