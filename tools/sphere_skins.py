"""家庭版的「头饰」（2026-11 定：球也可以换装扮，脸不换）：一条跨过球顶的细发箍，两头是耳朵，磁铁吸在球上。

为什么是发箍：
  - 只走球顶和左右两侧（左右各 42° 以内），正面的眼睛、表情、「画给你看」那一块一点不挡；
  - 离碗沿很远（碗沿在球顶往下约 100°），球 360° 转也碰不到；
  - 很轻（树脂 3–6 g），电机感觉不到；球顶那几圈灯被盖住一点，只在整球氛围灯、放歌时用，看不太出来。
固定：发箍内侧三处各粘一片 Ø5×1 mm 磁铁（顶上一片、两头各一片），球壳里面对应的位置粘三片（正好落在灯珠之间的缝里，打样时定位置）。

造型：猫耳、熊耳、兔耳、小花（和挂坠外壳成套：tools/pendant_skins.py）。
不用 Blender：直接算网格写 STL；效果图用一个小小的光栅化器画（球、底座、发箍，和挂坠外壳摆在一起）。

  python3 tools/sphere_skins.py      → model/sphere_skins/*.stl、renders/skins_sets.png
"""
import math
import pathlib
import struct
import sys

import numpy as np
from shapely.affinity import rotate as srot
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import pendant_skins  # noqa: E402

OUT = ROOT / 'model' / 'sphere_skins'
FONT = next((str(f) for f in [pathlib.Path('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'), pathlib.Path('/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc')] if f.exists()), '')
R_SHELL = 80.0          # 球壳外半径（和 tools/blender_template.py 一样：Ø160）
GAP = 0.2               # 发箍内面离球壳
BAND_T, BAND_W = 2.0, 9.0   # 发箍厚、宽
BAND_PHI = 44.0         # 发箍从球顶往左右各走多少度
EAR_PHI = 34.0          # 耳朵长在哪（离球顶多少度）
EAR_SCALE = 1.8         # 耳朵放大多少（下面的形状按 1 倍画；球 Ø160，耳朵约 2.5–4 厘米才看得出来）
EAR_T = 4.0             # 耳朵厚

STYLES = {'cat': '猫耳', 'bear': '熊耳', 'bunny': '兔耳', 'flower': '小花'}
COLORS = {'cat': '#F3C9C2', 'bear': '#C9A27E', 'bunny': '#F2EEE8', 'flower': '#BFD8E8'}


# ---------- 网格 ----------
def quad(tris, a, b, c, d):
    tris.append((a, b, c))
    tris.append((a, c, d))


def band():
    """发箍：球面上一条窄带（内外两面 + 四条边），在 x-y 平面里跨过球顶"""
    ri, ro = R_SHELL + GAP, R_SHELL + GAP + BAND_T
    nphi, npsi = 64, 6
    phis = np.radians(np.linspace(-BAND_PHI, BAND_PHI, nphi + 1))
    psis = np.linspace(-BAND_W / 2, BAND_W / 2, npsi + 1)

    def P(r, phi, w):
        psi = w / r
        return (r * math.sin(phi) * math.cos(psi), r * math.cos(phi) * math.cos(psi), r * math.sin(psi))

    tris = []
    for i in range(nphi):
        for j in range(npsi):
            a, b = phis[i], phis[i + 1]
            u, v = psis[j], psis[j + 1]
            quad(tris, P(ro, a, u), P(ro, b, u), P(ro, b, v), P(ro, a, v))       # 外面
            quad(tris, P(ri, a, u), P(ri, a, v), P(ri, b, v), P(ri, b, u))       # 里面
        quad(tris, P(ri, phis[i], psis[0]), P(ri, phis[i + 1], psis[0]), P(ro, phis[i + 1], psis[0]), P(ro, phis[i], psis[0]))    # 两条长边
        quad(tris, P(ri, phis[i], psis[-1]), P(ro, phis[i], psis[-1]), P(ro, phis[i + 1], psis[-1]), P(ri, phis[i + 1], psis[-1]))
    for k, phi in ((0, phis[0]), (1, phis[-1])):                               # 两头的端面
        for j in range(npsi):
            u, v = psis[j], psis[j + 1]
            if k == 0:
                quad(tris, P(ri, phi, u), P(ro, phi, u), P(ro, phi, v), P(ri, phi, v))
            else:
                quad(tris, P(ri, phi, u), P(ri, phi, v), P(ro, phi, v), P(ro, phi, u))
    return tris


def ear_shape(style):
    """耳朵的 2D 外形：s 沿发箍方向（往外为正），t 沿球面法向往外（0 = 球壳表面）"""
    base_t = GAP + 0.3                      # 底边埋进发箍里，不碰球壳
    if style == 'cat':
        tri = Polygon([(-7.5, base_t), (7.5, base_t), (3.5, 15.0)])
        return tri.buffer(1.6, quad_segs=10).buffer(-1.2, quad_segs=10).intersection(Polygon([(-20, base_t), (20, base_t), (20, 30), (-20, 30)]))
    if style == 'bear':
        return unary_union([Point(0, 8.0).buffer(8.0, quad_segs=24), Polygon([(-6, base_t), (6, base_t), (6, 6), (-6, 6)])])
    if style == 'bunny':
        e = Point(0, 0).buffer(1.0, quad_segs=24)
        from shapely.affinity import scale, translate
        e = translate(scale(e, 4.6, 14.0), 0, 13.5)
        return unary_union([srot(e, -12, origin=(0, base_t)), Polygon([(-4, base_t), (4, base_t), (4, 4), (-4, 4)])])
    # 小花：五片花瓣
    petals = [Point(5.2 * math.cos(math.radians(90 + 72 * k)), 9.0 + 5.2 * math.sin(math.radians(90 + 72 * k))).buffer(4.0, quad_segs=16) for k in range(5)]
    return unary_union(petals + [Point(0, 9.0).buffer(3.5), Polygon([(-3, base_t), (3, base_t), (3, 4), (-3, 4)])])


def ears(style):
    """两只耳朵：2D 外形放到发箍两头（x-y 平面里），沿 z 拉伸 EAR_T 厚"""
    from shapely.affinity import scale as sscale
    tris = []
    shape = sscale(ear_shape(style), EAR_SCALE, EAR_SCALE, origin=(0, GAP + 0.3))
    for side in (-1, 1):
        phi = math.radians(side * EAR_PHI)
        ux, uy = math.sin(phi), math.cos(phi)            # 法向（往外）
        vx, vy = math.cos(phi), -math.sin(phi)           # 沿发箍（往右）
        def to_xy(s, t):
            s = s * side                                  # 左边的耳朵镜像：都往外歪
            r = R_SHELL + t
            return (r * ux + s * vx, r * uy + s * vy)
        g = shape
        poly = Polygon([to_xy(s, t) for s, t in g.exterior.coords])
        if not poly.is_valid:
            poly = poly.buffer(0)
        tris += pendant_skins.extrude(poly, -EAR_T / 2, EAR_T / 2)
    return tris


# ---------- 头盔（2026-11 定：包裹式）：整个球包住，只露正面「脸」那一块；要整球亮就摘掉 ----------
# 开口和固件一样（firmware/face/globe.h 的 GLOBE_HELMET_*）：左右 ±50°、从极角 30° 到下沿；下沿在极角 97.5°（碗沿上面约 1 cm，转身不碰）。
# 顶上正中那片磁铁 S 极朝里（给球顶的磁场芯片认，hardware/hat-sensor）；吸住用的几对磁铁离球顶 40° 以外。
HELMETS = {'astronaut': '宇航员', 'hardhat': '安全帽', 'cathelmet': '猫耳头盔'}
HELMET_COLORS = {'astronaut': '#F4F5F7', 'hardhat': '#FFC233', 'cathelmet': '#F3C9C2'}
WIN_AZ, WIN_TOP, EDGE_DEG, HT = 50.0, 58.0, 97.5, 1.6
FRONT_DEG, BACK_DEG = WIN_TOP - 1.5, EDGE_DEG


def theta_max(az):
    """头盔下沿在这个方位（度，0 = 正前方）离球顶多少度：正面窗口那一段只盖到窗口上沿，别处一直盖到下沿"""
    a = abs((az + 180) % 360 - 180)
    t = min(1.0, max(0.0, (a - WIN_AZ) / 6))            # 窗口两边 6° 收过去（圆角）
    t = t * t * (3 - 2 * t)
    return FRONT_DEG + (BACK_DEG - FRONT_DEG) * t


def sph(r, az_deg, pol_deg):
    a, p = math.radians(az_deg), math.radians(pol_deg)
    return (r * math.sin(p) * math.sin(a), r * math.cos(p), r * math.sin(p) * math.cos(a))


def shell(r_in, r_out, f0=0.0, f1=1.0, n_az=144, n_t=20):
    """球面上的一片壳：每个方位从极角 f0·θmax 到 f1·θmax，厚度 r_in–r_out。f0 = 0 时从球顶开始（顶上收成一点）"""
    tris = []
    azs = [360 * i / n_az for i in range(n_az + 1)]
    ts = [f0 + (f1 - f0) * j / n_t for j in range(n_t + 1)]
    P = lambda r, az, t: sph(r, az, t * theta_max(az))
    for i in range(n_az):
        a, b = azs[i], azs[i + 1]
        for j in range(n_t):
            u, v = ts[j], ts[j + 1]
            quad(tris, P(r_out, a, u), P(r_out, a, v), P(r_out, b, v), P(r_out, b, u))
            quad(tris, P(r_in, a, u), P(r_in, b, u), P(r_in, b, v), P(r_in, a, v))
        quad(tris, P(r_in, a, f1), P(r_in, b, f1), P(r_out, b, f1), P(r_out, a, f1))          # 下沿
        if f0 > 0:
            quad(tris, P(r_in, a, f0), P(r_out, a, f0), P(r_out, b, f0), P(r_in, b, f0))      # 上沿（卷边那一圈的上边）
    return [t for t in tris if len({t[0], t[1], t[2]}) == 3]


def stalk(az, pol, r0, length, rad, n=16):
    """从球面往外伸的小圆柱（天线、耳机那样的东西）：方位 az、极角 pol 处，沿法向"""
    d = np.array(sph(1, az, pol))
    e1 = np.cross(d, [0, 1, 0]) if abs(d[1]) < 0.9 else np.cross(d, [1, 0, 0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(d, e1)
    ring = lambda r_: [tuple(d * r_ + rad * (math.cos(2 * math.pi * k / n) * e1 + math.sin(2 * math.pi * k / n) * e2)) for k in range(n)]
    lo, hi = ring(r0), ring(r0 + length)
    tris = []
    for k in range(n):
        quad(tris, lo[k], lo[(k + 1) % n], hi[(k + 1) % n], hi[k])
    c0, c1 = tuple(d * r0), tuple(d * (r0 + length))
    for k in range(n):
        tris.append((c0, lo[(k + 1) % n], lo[k]))
        tris.append((c1, hi[k], hi[(k + 1) % n]))
    return tris


def ball(center, rad, n=12):
    c = np.array(center)
    tris = []
    pts = [[tuple(c + rad * np.array([math.sin(math.pi * i / n) * math.cos(2 * math.pi * k / n), math.cos(math.pi * i / n),
                                      math.sin(math.pi * i / n) * math.sin(2 * math.pi * k / n)])) for k in range(2 * n)] for i in range(n + 1)]
    for i in range(n):
        for k in range(2 * n):
            a, b, c2, d = pts[i][k], pts[i][(k + 1) % (2 * n)], pts[i + 1][(k + 1) % (2 * n)], pts[i + 1][k]
            for t in ((a, d, c2), (a, c2, b)):
                if len(set(t)) == 3:
                    tris.append(t)
    return tris


def brim(az0=-62, az1=62, length=13.0, n=48):
    """安全帽的帽檐：从前面下沿往外伸出去、稍微往下压一点的一片"""
    ri = R_SHELL + GAP
    tris = []
    def P(az, s, up):
        base = np.array(sph(ri + HT * 0.5, az, theta_max(az)))
        out = np.array([math.sin(math.radians(az)), -0.25, math.cos(math.radians(az))])
        out /= np.linalg.norm(out)
        return tuple(base + s * length * out + np.array([0, up, 0]))
    azs = [az0 + (az1 - az0) * i / n for i in range(n + 1)]
    for i in range(n):
        a, b = azs[i], azs[i + 1]
        quad(tris, P(a, 0, 0.8), P(b, 0, 0.8), P(b, 1, 0.8), P(a, 1, 0.8))
        quad(tris, P(a, 0, -0.8), P(a, 1, -0.8), P(b, 1, -0.8), P(b, 0, -0.8))
        quad(tris, P(a, 1, -0.8), P(a, 1, 0.8), P(b, 1, 0.8), P(b, 1, -0.8))
        quad(tris, P(a, 0, -0.8), P(b, 0, -0.8), P(b, 0, 0.8), P(a, 0, 0.8))
    for az, sgn in ((az0, 1), (az1, -1)):
        q = [P(az, 0, -0.8), P(az, 1, -0.8), P(az, 1, 0.8), P(az, 0, 0.8)]
        quad(tris, *(q if sgn > 0 else q[::-1]))
    return tris


def helmet(style):
    ri, ro = R_SHELL + GAP, R_SHELL + GAP + HT
    tris = shell(ri, ro) + shell(ro - 0.2, ro + 1.4, 0.86, 1.0, n_t=4)          # 壳 + 下沿一圈卷边
    if style == 'astronaut':
        for side in (-1, 1):                                                       # 两边圆圆的「通讯器」
            tris += stalk(side * 90, 50, ro - 0.3, 3.5, 9.0, 32)
        tris += stalk(150, 24, ro - 0.3, 16.0, 1.2)                                # 天线
        tris += ball(np.array(sph(ro + 17.5, 150, 24)), 3.0)
    elif style == 'hardhat':
        tris += brim(-48, 48)
        tris += stalk(0, 1, ro - 0.3, 2.2, 5.0, 24)                                # 顶上一个小圆钮
        for k in range(-1, 2):                                                     # 三道竖筋（从前往后）
            tris += rib(k * 14)
    elif style == 'cathelmet':
        tris += ears('cat')
    return tris


def rib(az, w=4.0, h=1.6, n=60):
    """沿经线的一道筋：从方位 az 那边的下沿翻过球顶，到对面（az + 180）的下沿"""
    ro = R_SHELL + GAP + HT
    f, b = theta_max(az) * 0.95, theta_max(az + 180) * 0.95
    def P(u, side, r):                       # u：−1 = 前面下沿，0 = 球顶，1 = 后面下沿
        aa, pol = (az, -u * f) if u < 0 else (az + 180, u * b)
        base = np.array(sph(r, aa, pol))
        e = np.array([math.cos(math.radians(az)), 0, -math.sin(math.radians(az))])   # 和这条经线垂直的水平方向
        return tuple(base + side * w / 2 * e)
    us = [-1 + 2 * i / n for i in range(n + 1)]
    tris = []
    for i in range(n):
        a, c = us[i], us[i + 1]
        quad(tris, P(a, -1, ro + h), P(c, -1, ro + h), P(c, 1, ro + h), P(a, 1, ro + h))
        quad(tris, P(a, -1, ro - 0.3), P(a, 1, ro - 0.3), P(c, 1, ro - 0.3), P(c, -1, ro - 0.3))
        quad(tris, P(a, -1, ro - 0.3), P(c, -1, ro - 0.3), P(c, -1, ro + h), P(a, -1, ro + h))
        quad(tris, P(a, 1, ro - 0.3), P(a, 1, ro + h), P(c, 1, ro + h), P(c, 1, ro - 0.3))
    for u, sg in ((-1, 1), (1, -1)):
        q = [P(u, -1, ro - 0.3), P(u, -1, ro + h), P(u, 1, ro + h), P(u, 1, ro - 0.3)]
        quad(tris, *(q if sg > 0 else q[::-1]))
    return tris


def solid(style):
    return band() + ears(style)


def write_stl(path, tris):
    pendant_skins.write_stl(path, tris)


# ---------- 效果图：一个小光栅化器 ----------
def raster(W, H, cam, light):
    """返回画布（颜色、深度）和画三角形 / 解析球的函数。正交投影，从正面略往下看"""
    img = np.zeros((H, W, 3), np.float32)
    zb = np.full((H, W), -1e9, np.float32)
    scale, ox, oy = cam['scale'], W / 2, cam['cy']
    pitch, yaw = math.radians(cam['pitch']), math.radians(cam.get('yaw', 0))
    cp, sp, cy_, sy_ = math.cos(pitch), math.sin(pitch), math.cos(yaw), math.sin(yaw)

    def view(p):                       # 世界 → 相机（先绕竖轴转 yaw，再绕 x 轴转一点，从上往下看）
        x0, y, z0 = p[..., 0], p[..., 1], p[..., 2]
        x, z = x0 * cy_ - z0 * sy_, x0 * sy_ + z0 * cy_
        return np.stack([x, y * cp - z * sp, y * sp + z * cp], -1)

    def tri_list(tris, color, gloss=0.25):
        T = view(np.array(tris, np.float32))                                   # (n, 3, 3)
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
        flip = n[:, 2] < 0
        n[flip] *= -1                                                           # 两面都画（发箍里面朝外的那面也看得到）
        L = np.array(light, np.float32) / np.linalg.norm(light)
        diff = np.clip(n @ L, 0, 1)
        hv = (L + np.array([0, 0, 1], np.float32))
        hv /= np.linalg.norm(hv)
        spec = np.clip(n @ hv, 0, 1) ** 40
        base = np.array(color, np.float32)
        cols = base[None] * (0.38 + 0.62 * diff[:, None]) + gloss * spec[:, None]
        for (a, b, c), col in zip(T, cols):
            xs = np.array([a[0], b[0], c[0]]) * scale + ox
            ys = oy - np.array([a[1], b[1], c[1]]) * scale
            x0, x1 = int(max(0, xs.min())), int(min(W - 1, xs.max() + 1))
            y0, y1 = int(max(0, ys.min())), int(min(H - 1, ys.max() + 1))
            if x0 > x1 or y0 > y1:
                continue
            X, Y = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            d = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
            if abs(d) < 1e-9:
                continue
            w0 = ((ys[1] - ys[2]) * (X - xs[2]) + (xs[2] - xs[1]) * (Y - ys[2])) / d
            w1 = ((ys[2] - ys[0]) * (X - xs[2]) + (xs[0] - xs[2]) * (Y - ys[2])) / d
            w2 = 1 - w0 - w1
            m = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
            if not m.any():
                continue
            z = w0 * a[2] + w1 * b[2] + w2 * c[2]
            sub = zb[y0:y1 + 1, x0:x1 + 1]
            m &= z > sub
            sub[m] = z[m]
            img[y0:y1 + 1, x0:x1 + 1][m] = col

    def sphere(R, eyes):
        """熏黑亮面球壳 + 一双平静的眼睛（像素点）"""
        yy, xx = np.mgrid[0:H, 0:W]
        X = (xx + 0.5 - ox) / scale
        Y = (oy - yy - 0.5) / scale
        rr = X * X + Y * Y
        m = rr < R * R
        Z = np.sqrt(np.clip(R * R - rr, 0, None))
        m &= Z > zb
        n = np.stack([X, Y, Z], -1) / R
        L = np.array(light, np.float32) / np.linalg.norm(light)
        hv = L + np.array([0, 0, 1.0])
        hv /= np.linalg.norm(hv)
        spec = np.clip(n @ hv, 0, 1) ** 120
        fres = (1 - np.clip(n[..., 2], 0, 1)) ** 3
        col = 0.02 + 0.5 * spec[..., None] + 0.16 * fres[..., None]
        col = np.repeat(col, 3, -1)
        # 眼睛：球面上的点阵（世界坐标里的方向 → 相机）
        for (ex, ey, ew, eh) in eyes:
            for i in range(int(ew)):
                for j in range(int(eh)):
                    corner = (i in (0, int(ew) - 1)) and (j in (0, int(eh) - 1))
                    if corner:
                        continue
                    az = math.radians((ex + (i - ew / 2 + 0.5) * 3.75))
                    pol = math.radians(ey + (j - eh / 2 + 0.5) * 3.77)
                    p = np.array([math.sin(pol) * math.sin(az), math.cos(pol), math.sin(pol) * math.cos(az)]) * R * 0.99
                    q = view(p)
                    if q[2] <= 0:
                        continue
                    cx, cy = q[0] * scale + ox, oy - q[1] * scale
                    rad = 1.4 * scale * math.sqrt(max(q[2] / R, 0.2))
                    yy0, yy1 = int(cy - rad), int(cy + rad) + 1
                    xx0, xx1 = int(cx - rad), int(cx + rad) + 1
                    sub = col[max(0, yy0):yy1, max(0, xx0):xx1]
                    sub[...] = np.maximum(sub, np.array([0x56, 0xDE, 0xFF]) / 255 * 0.62)
        img[m] = col[m]
        zb[m] = Z[m]

    return img, zb, tri_list, sphere


def base_mesh():
    """白色底座（剖面和 tools/blender_template.py 一样，单位换成 mm），绕 y 轴转一圈"""
    s = 80.0
    bz = lambda t, a, b, c, d: (1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t * t * c + t ** 3 * d
    prof = [(0.987 * s, -0.25 * s), (1.0375 * s, -0.25 * s)]
    prof += [(bz(t, 1.0375, 1.09375, 0.9625, 0.75) * s, bz(t, -0.25, -0.4875, -0.825, -0.9375) * s) for t in np.linspace(0.02, 1, 30)]
    prof += [(0.625 * s, -0.9375 * s), (0.625 * s, -1.025 * s)]
    tris = []
    n = 96
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        for (r0, y0), (r1, y1) in zip(prof, prof[1:]):
            quad(tris, (r0 * math.sin(a0), y0, r0 * math.cos(a0)), (r0 * math.sin(a1), y0, r0 * math.cos(a1)),
                 (r1 * math.sin(a1), y1, r1 * math.cos(a1)), (r1 * math.sin(a0), y1, r1 * math.cos(a0)))
    return tris


def hexrgb(h):
    return [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]


def render_set(style, W=520, H=600, mesh=None, color=None, yaw=0):
    cam = {'scale': 2.3, 'cy': 300, 'pitch': 10, 'yaw': yaw}
    light = (-0.5, 0.8, 0.9)
    img, zb, tri_list, sphere = raster(W, H, cam, light)
    tri_list(base_mesh(), [0.93, 0.925, 0.91], gloss=0.15)
    tri_list(mesh if mesh is not None else solid(style), hexrgb(color or COLORS[style]), gloss=0.3)
    sphere(R_SHELL, [(-24.4, 79, 9, 7), (24.4, 79, 9, 7)])
    bg = np.linspace(0.92, 0.85, H)[:, None, None] * np.ones((H, W, 3))
    empty = zb < -1e8
    img[empty] = bg[empty]
    from PIL import Image
    return Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    from PIL import Image, ImageDraw, ImageFont
    sets = []
    for st, name in STYLES.items():
        tris = solid(st)
        write_stl(OUT / f'球头饰-{name}.stl', tris)
        vol = lambda ts: abs(sum(np.dot(a, np.cross(b, c)) / 6 for a, b, c in (tuple(map(np.array, t)) for t in ts)))
        e = ears(st)                                    # 两只耳朵是两个封闭的块，分开算再加
        v = vol(band()) + vol(e[:len(e) // 2]) + vol(e[len(e) // 2:])
        print(name, f'约 {v * 1.15 / 1000:.1f} g（树脂）', len(tris), '个三角形')
        sets.append((st, name, render_set(st)))
    # 和挂坠外壳摆在一起（同一款）
    pend_names = {'cat': 'cat', 'bear': 'bear', 'bunny': 'bunny', 'flower': 'scallop'}
    tmp = OUT / '_p.png'
    W, H = 520, 790
    sheet = Image.new('RGB', (W * len(sets), H), (236, 238, 241))
    try:
        font = ImageFont.truetype(FONT, 34)
    except OSError:
        font = ImageFont.load_default()
    for k, (st, name, im) in enumerate(sets):
        sheet.paste(im, (k * W, 0))
        pendant_skins.render([pend_names[st]], tmp, bg='#ECEEF1', fg='#282C34')
        p = Image.open(tmp).convert('RGB')
        p = p.resize((int(p.width * 170 / p.height), 170))
        x = k * W + (W - p.width) // 2
        sheet.paste(p, (x, 600))
        d = ImageDraw.Draw(sheet)
        d.text((k * W + 24, 20), name, fill=(40, 44, 52), font=font)
    tmp.unlink()
    (ROOT / 'renders').mkdir(exist_ok=True)
    sheet.save(ROOT / 'renders' / 'skins_sets.png')
    # 头盔：每款正面 + 斜着看
    hs = Image.new('RGB', (W * len(HELMETS), 600 * 2), (236, 238, 241))
    for k, (st, name) in enumerate(HELMETS.items()):
        m = helmet(st)
        write_stl(OUT / f'球头盔-{name}.stl', m)
        shell_only = shell(R_SHELL + GAP, R_SHELL + GAP + HT)
        v = abs(sum(np.dot(a, np.cross(b, c)) / 6 for a, b, c in (tuple(map(np.array, t)) for t in shell_only)))
        print(name, f'壳约 {v * 1.15 / 1000:.0f} g（树脂，不算装饰）', len(m), '个三角形')
        hs.paste(render_set(st, mesh=m, color=HELMET_COLORS[st]), (k * W, 0))
        hs.paste(render_set(st, mesh=m, color=HELMET_COLORS[st], yaw=-35), (k * W, 600))
        ImageDraw.Draw(hs).text((k * W + 24, 20), name, fill=(40, 44, 52), font=font)
    hs.save(ROOT / 'renders' / 'helmets.png')


if __name__ == '__main__':
    main()
