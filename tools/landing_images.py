"""把 tools/render_product.py 渲出来的产品图处理成落地页用的图（static-html/landing/*.webp）：
影子调淡一半（桌面阴影本来很重）、缩到 1000 像素宽、存成带透明的 WebP。

  python3 tools/landing_images.py <渲染图文件夹>
"""
import pathlib
import sys

import numpy as np
from PIL import Image

SRC = pathlib.Path(sys.argv[1])
OUT = pathlib.Path(__file__).resolve().parent.parent / 'static-html' / 'landing'
NAMES = {'整机-左前': 'hero', '整机-正面': 'front', '整机-侧面': 'side', '整机-背面': 'back', '整机-俯视': 'top', '挂坠特写': 'pendant',
         '穿戴-小熊': 'dress-bear', '穿戴-熊猫': 'dress-panda', '穿戴-小宇航员': 'dress-astronaut', '穿戴-小恐龙': 'dress-dino',
         '穿戴-小厨师': 'dress-chef', '穿戴-小猫': 'dress-kitty'}

OUT.mkdir(parents=True, exist_ok=True)
for t in sorted(SRC.glob('turn-*.png')):                              # 转台的 24 张（render_product.py --turntable）
    NAMES.setdefault(t.stem, t.stem)
for src, dst in NAMES.items():
    p = SRC / f'{src}.png'
    if not p.exists():
        print('缺', p.name)
        continue
    a = np.asarray(Image.open(p).convert('RGBA')).astype(np.float32)
    al = a[..., 3] / 255
    shadow = (al < 0.985) & (a[..., :3].max(axis=-1) < 40)          # 半透明、很暗的 = 桌面上的影子
    al[shadow] *= 0.5
    a[..., 3] = al * 255
    im = Image.fromarray(a.clip(0, 255).astype(np.uint8), 'RGBA')
    w = 800 if src.startswith('turn-') else 1000
    im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    im.save(OUT / f'{dst}.webp', 'WEBP', quality=84, method=6)
    print(dst, im.size, round((OUT / f'{dst}.webp').stat().st_size / 1024), 'KB')
