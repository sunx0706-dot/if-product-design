"""看一眼「硬件抬头」的效果：整颗球绕球心往上仰（需要加俯仰电机），对比「只用眼睛往上看」（不改硬件）。

  python3 tools/render_tilt.py <完全体.blend> <输出文件夹> [仰角度数，默认 8] [--fast]
输出：tilt-0-平视.png、tilt-1-硬件抬头.png、tilt-2-眼睛往上看.png、tilt-3-侧面硬件抬头.png
"""
import math
import sys

import bpy
from mathutils import Matrix, Vector

args = [a for a in sys.argv[1:] if not a.startswith('--')]
BLEND, OUT = args[0], args[1]
DEG = float(args[2]) if len(args) > 2 else 8.0
FAST = '--fast' in sys.argv
bpy.ops.wm.open_mainfile(filepath=BLEND)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 12 if FAST else 48
sc.cycles.use_denoising = True
sc.render.film_transparent = False
sc.render.resolution_x = sc.render.resolution_y = 900
sc.render.resolution_percentage = 40 if FAST else 100
for o in bpy.data.objects:
    if o.name == '电源线':
        o.hide_render = True
for c in bpy.data.collections:                             # 不穿戴
    if c.name.startswith(('头盔', '挂坠外壳', '底座套')):
        for ch in c.children:
            ch.hide_render = True

BALL = ['球壳', '扩散膜', '球面灯珠软板（3 片）', '球形骨架（3D 打印）', '像素（整球）', '球底板', '主控板', '隐藏摄像头',
        '转接盘（3D 打印）', '滑环（12 路）', '主板支柱（3D 打印）']
ball_objs = [o for o in bpy.data.objects if o.name in BALL or o.name.startswith('表情 · ')]
pix = [o for o in bpy.data.objects if o.name == '像素（整球）' or o.name.startswith('表情 · ')]
C = bpy.data.objects['球壳'].location.copy()
base = {o.name: o.matrix_world.copy() for o in ball_objs}


def tilt(objs, deg):
    """绕过球心、左右方向的轴转：deg > 0 = 正脸往上仰"""
    R = Matrix.Translation(C) @ Matrix.Rotation(math.radians(-deg), 4, 'X') @ Matrix.Translation(-C)
    for o in ball_objs:
        o.matrix_world = base[o.name]
    for o in objs:
        o.matrix_world = R @ base[o.name]


cam = sc.camera


def shoot(name, yaw, height, dist):
    a = math.radians(yaw)
    t = Vector((0, 0, 0.075))
    cam.location = t + Vector((dist * math.sin(a), -dist * math.cos(a), height))
    cam.rotation_euler = (t - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = 85
    sc.render.filepath = f'{OUT}/{name}.png'
    bpy.context.view_layer.update()
    bpy.ops.render.render(write_still=True)
    print('rendered', name, flush=True)


tilt([], 0)
shoot('tilt-0-平视', -12, 0.1, 0.52)
tilt(ball_objs, DEG)
shoot('tilt-1-硬件抬头', -12, 0.1, 0.52)
tilt(pix, 13)                                              # 球不动，只有亮着的灯往上挪 13°（眼睛在球面上往上看）
shoot('tilt-2-眼睛往上看', -12, 0.1, 0.52)
tilt(ball_objs, DEG)
shoot('tilt-3-侧面硬件抬头', -90, 0.06, 0.52)
