"""把 globe_preview 跑出来的数据塞进网页，得到一个单文件预览：preview/globe.html（双击就能在浏览器里打开）。

用法：make preview && python3 make_preview.py
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
page = (HERE / 'globe_preview.html').read_text(encoding='utf-8')
data = (HERE / 'preview' / 'globe_data.js').read_text(encoding='utf-8')
page = page.replace('/*GLOBE_DATA*/', data)
page = page.replace('/*FACE_ENGINE*/', (HERE / 'face_engine.js').read_text(encoding='utf-8'))
page = page.replace('/*FACE_DATA*/', (HERE / 'face_data.json').read_text(encoding='utf-8'))
# 挂坠圆顶的小点阵（tools/mini_faces.py）和大脑用的 emoji（brain/eve/faces.py）
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'brain' / 'eve')]
import mini_faces  # noqa: E402
import faces  # noqa: E402
mini = {n: {'color': mini_faces.color(n), 'cells': [[c, r, round(v, 2)] for (c, r), v in sorted(mini_faces.cells(n).items())]}
        for n in mini_faces.FACES}
page = page.replace('/*MINI_DATA*/', json.dumps(mini, separators=(',', ':')))
page = page.replace('/*FACE_EMOJI*/', json.dumps(faces.EMOJI, ensure_ascii=False))
# 照片级底图（tools/render_preview_frames.py → static-html/pframes/）：没有就用网页自己画的球
pf = ROOT / 'static-html' / 'pframes' / 'frames.json'
page = page.replace('/*PHOTO_FRAMES*/', pf.read_text(encoding='utf-8') if pf.exists() else 'null')
pl = ROOT / 'static-html' / 'pframes' / 'layers.json'                # 穿戴层（tools/render_preview_layers.py）
page = page.replace('/*PHOTO_LAYERS*/', pl.read_text(encoding='utf-8') if pl.exists() else 'null')
(HERE / 'preview' / 'globe_body.html').write_text(page, encoding='utf-8')          # 不带外壳（发布成网页用）
(HERE / 'preview' / 'globe.html').write_text(
    '<!doctype html>\n<html lang="zh-CN"><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"></head><body>\n'
    + page + '\n</body></html>\n', encoding='utf-8')
# 头盔 3D 的数据（tools/helmet_models.py → static-html/helmets3d/）：本地打开时用链接；发布网页时把这个文件夹作为附带文件一起发
for name in ('helmets3d', 'pendant3d', 'pframes'):              # 头盔、挂坠外壳的 3D 数据、照片级底图
    link = HERE / 'preview' / name
    if not link.exists():
        link.symlink_to(ROOT / 'static-html' / name)
print('preview/globe.html', round(len(page) / 1e6, 1), 'MB')
