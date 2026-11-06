"""产品渲染图：打开完全体 .blend（tools/build_full_blend.py 生成），按现在的模型重渲一套透明背景的产品图（桌面只留影子）。

  python3 tools/render_product.py <完全体.blend> <输出文件夹> [只渲这几张的名字…] [--fast]
需要 bpy（pip install bpy==5.2.3，和用户电脑上的 Blender 同版本）。
"""
import math
import sys

import bpy
from mathutils import Matrix, Vector

args = [a for a in sys.argv[1:] if not a.startswith('--')]
FAST = '--fast' in sys.argv
BLEND, OUT, ONLY = args[0], args[1], set(args[2:])

bpy.ops.wm.open_mainfile(filepath=BLEND)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 24 if FAST else 64
sc.cycles.use_denoising = True
sc.render.film_transparent = True                      # 背景透明，网页上自己配底色
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGBA'
desk = bpy.data.objects.get('桌面')
if desk:
    desk.is_shadow_catcher = True                      # 桌面只留影子
cable = bpy.data.objects.get('电源线')
if cable:
    cable.hide_render = True                           # 透明背景下电源线会突然断掉，产品图里不画
cam = sc.camera
vl = bpy.context.view_layer.layer_collection


def lc(c, root=vl):
    for ch in root.children:
        if ch.collection == c:
            return ch
        r = lc(c, ch)
        if r:
            return r


def group(prefix):
    return next(c for c in sc.collection.children if c.name.startswith(prefix))


HELM, SKIN, SLV = group('头盔'), group('挂坠外壳'), group('底座套')


def dress(helm='', sleeve=''):
    for parent, key in ((HELM, helm), (SKIN, helm), (SLV, sleeve)):
        for ch in parent.children:
            on = bool(key) and ch.name.startswith(key)
            lc(ch).hide_viewport = not on
            ch.hide_render = not on


def shoot(name, yaw, height, dist, target, size=(1200, 1200), exposure=0.0, lens=85):
    if ONLY and name not in ONLY:
        return
    a = math.radians(yaw)
    t = Vector(target)
    cam.location = t + Vector((dist * math.sin(a), -dist * math.cos(a), height))
    cam.rotation_euler = (t - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.resolution_percentage = 40 if FAST else 100
    sc.view_settings.exposure = exposure
    sc.render.filepath = f'{OUT}/{name}.png'
    bpy.ops.render.render(write_still=True)
    print('rendered', name, flush=True)


C = (0, 0, 0.075)
if '--turntable' in sys.argv:
    # 转台：24 张，每 15° 一张。灯跟着相机一起绕，效果等于机器放在转盘上转（背面也一样亮）
    dress()
    lights = [(o, o.location.copy(), o.rotation_euler.copy()) for o in sc.objects if o.type == 'LIGHT']
    sc.cycles.samples = 12 if FAST else 32
    for i in range(24):
        yaw = i * 15
        rot = Matrix.Rotation(math.radians(yaw), 4, 'Z')
        for o, loc, re in lights:
            o.location = rot @ loc
            o.rotation_euler = (rot.to_3x3() @ re.to_matrix()).to_euler()
        shoot(f'turn-{i:02d}', yaw, 0.12, 0.52, C, size=(900, 900))
    sys.exit(0)
# 不穿戴：整机几个角度
dress()
shoot('整机-正面', 0, 0.12, 0.5, C)
shoot('整机-左前', -35, 0.15, 0.5, C)
shoot('整机-侧面', -90, 0.1, 0.5, C)
shoot('整机-背面', 180, 0.13, 0.5, C)
shoot('整机-俯视', -20, 0.42, 0.24, (0, 0, 0.06))
shoot('挂坠特写', -15, 0.03, 0.27, (0, -0.075, 0.03), size=(1200, 900), lens=100)
# 穿戴：头盔 + 同款挂坠外壳 + 底座套（头盔颜色在这套很亮的灯下会发白，曝光压一点）
for helm, sleeve in (('小熊', '针织'), ('熊猫', '毛呢'), ('小宇航员', '亲肤硅胶'), ('小恐龙', '皮革'), ('小厨师', '针织'), ('小猫', '亲肤硅胶')):
    dress(helm, sleeve)
    shoot(f'穿戴-{helm}', -28, 0.16, 0.58, (0, 0, 0.088), exposure=-0.6)

