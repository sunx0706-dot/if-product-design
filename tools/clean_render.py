"""去掉渲染图里黑色球面上的高光（灯的倒影），用周围的颜色扩散填补。

用法：python3 tools/clean_render.py 输入 输出 y上限 [x下限 x上限]
只处理 y 上限以上（球体部分）、不透明、偏亮、且不是青色像素（眼睛）的地方。
"""
import sys

import numpy as np
from PIL import Image, ImageFilter


def blur(arr, r):
    return np.asarray(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))).astype(np.float32)


def clean(src, dst, y_max, x_min=0, x_max=None):
    im = Image.open(src).convert('RGBA')
    a = np.asarray(im).astype(np.float32)
    rgb, al = a[..., :3], a[..., 3]
    h, w = al.shape
    x_max = x_max or w
    lum = rgb.mean(-1)
    cyan = (rgb[..., 2] > rgb[..., 0] + 25) & (rgb[..., 1] > rgb[..., 0] + 15)
    # 球体区域：不透明且大体很暗；高光 = 球体里偏亮、不是眼睛的像素
    # 球体区域：用很暗的像素算出球的外接圆（顶点 + 左右最宽处），再往里收一点，避免抹到轮廓
    dark = (al > 250) & (lum < 30)
    dark[y_max:] = False
    ys, xs = np.where(dark)
    left, right, top = xs.min(), xs.max(), ys.min()
    r = (right - left) / 2
    cx, cy = (left + right) / 2, top + r
    yy, xx = np.mgrid[0:h, 0:w]
    ball = (xx - cx) ** 2 + (yy - cy) ** 2 < (r - 14) ** 2
    region = np.zeros_like(ball)
    region[:y_max, x_min:x_max] = True
    mask = ball & region & (al > 250) & (lum > 30) & ~cyan
    mask = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(23))) > 0
    mask &= ~np.asarray(Image.fromarray((cyan * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))).astype(bool)
    acc = rgb.copy()
    known = ~mask
    for r in (3, 6, 12, 24, 48, 96, 160):
        num = blur(acc * known[..., None], r)
        den = blur(known.astype(np.float32) * 255, r)[..., 0:1] / 255 if False else blur(np.repeat((known * 255).astype(np.float32)[..., None], 3, -1), r)[..., :1] / 255
        est = num / np.maximum(den, 1e-3)
        upd = mask & ~known & (den[..., 0] > 0.02)
        acc[upd] = est[upd]
        known = known | upd
    soft = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5))).astype(np.float32)[..., None] / 255
    out = a.copy()
    out[..., :3] = rgb * (1 - soft) + acc * soft
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGBA').save(dst)
    print('cleaned', dst, int(mask.sum()), 'px')


if __name__ == '__main__':
    args = sys.argv[1:]
    clean(args[0], args[1], int(args[2]), *(int(x) for x in args[3:5]))
