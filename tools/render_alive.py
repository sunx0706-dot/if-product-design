"""落地页「活的伊芙」用的底图：球上的灯全关（网页自己把灯点画上去），再把相机参数导出成 JSON，
网页按同一个相机把球面上每颗灯投影到图上，灯点就正好落在真的球面上。

  python3 tools/render_alive.py <完全体.blend> <输出文件夹> [--fast]
输出：alive.png（透明背景）、alive.json（相机、球心、半径）
"""
import json
import math
import sys

import bpy
from mathutils import Vector

BLEND, OUT = sys.argv[1], sys.argv[2]
FAST = '--fast' in sys.argv
bpy.ops.wm.open_mainfile(filepath=BLEND)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 16 if FAST else 96
sc.cycles.use_denoising = True
sc.render.film_transparent = True
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGBA'
for name in ('桌面',):
    o = bpy.data.objects.get(name)
    if o:
        o.is_shadow_catcher = True
for o in bpy.data.objects:
    if o.name.startswith('像素') or o.name == '电源线':
        o.hide_render = True                                   # 灯全关；电源线在透明背景下会断掉
vl = bpy.context.view_layer.layer_collection


def hide_dress(root=vl):
    for ch in root.children:
        if ch.collection.name.split('（')[0] in ('头盔', '挂坠外壳', '底座套') or (ch.collection.users and any(p.name.startswith(('头盔', '挂坠外壳', '底座套')) for p in bpy.data.collections if ch.collection.name in p.children)):
            ch.hide_viewport = True
            ch.collection.hide_render = True
        hide_dress(ch)


hide_dress()
ball = bpy.data.objects['球壳']
C = ball.matrix_world.translation.copy()
C.z = ball.location.z
R = ball.dimensions.x / 2
cam = sc.camera
yaw, height, dist = -10, 0.1, 0.5
target = Vector((0, 0, 0.075))
a = math.radians(yaw)
cam.location = target + Vector((dist * math.sin(a), -dist * math.cos(a), height))
cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
cam.data.lens = 85
cam.data.sensor_fit = 'HORIZONTAL'
size = 1600
sc.render.resolution_x = sc.render.resolution_y = size
sc.render.resolution_percentage = 40 if FAST else 100
sc.render.filepath = f'{OUT}/alive.png'
bpy.context.view_layer.update()
bpy.ops.render.render(write_still=True)
inv = cam.matrix_world.inverted()
info = {'size': size, 'f': cam.data.lens / cam.data.sensor_width, 'inv': [list(r) for r in inv], 'center': list(C), 'radius': R,
        'base_top': C.z - 0.02}                                # 碗口在球心下 2 cm：再往下的灯被底座挡住
json.dump(info, open(f'{OUT}/alive.json', 'w'))
print('rendered alive', info['center'], R, flush=True)
