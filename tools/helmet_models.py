"""家庭版头盔：27 款的 3D 打印文件（一整块、左右对称），和网页 3D 预览用的数据。

造型照着概念图（tools/helmet_concepts.py → static-html/X14-Helmets.html），每款都守同样的规矩：
  - 基础外壳都一样（model/sphere_skins/README.md、firmware/face/globe.h 的 GLOBE_HELMET_*）：
    内面离球壳 0.2 mm、厚 1.6 mm；正面窗口左右 ±50°、从极角 56.5° 一直通到下沿（2026-11 改小：额头也包住，只露眼睛这一条）；下沿在极角 97.5°（碗沿上面约 1 cm）。
    下沿和窗口边上一圈加厚的卷边（结实、手摸着圆）。
  - 装饰（帽子、耳朵、角、帽檐……）和外壳合成一整块实体（布尔并集），打印出来就是一个零件，没有要粘的小零件；
    细节（斑点、条纹、徽章）是凸起 0.6 mm 的浮雕，打印后照着网页预览的颜色上色（或者用多色打印）。
  - 左右完全对称：只留左半边，再镜像到右边。
  - 装饰不进窗口（离球心 90 mm 以内、窗口方向的部分切掉，脸上的灯一颗不挡），也不低于下沿那个高度（转身不碰碗沿）。
  - 顶上正中留一个 Ø6.2×2.2 mm 的磁铁窝（S 极朝里，球顶的感应芯片靠它认出头盔）。

  python3 tools/helmet_models.py            → model/helmets/*.stl、static-html/helmets3d/*.json（预览数据）
  python3 tools/helmet_models.py chef dino  → 只做这几款
"""
import json
import math
import pathlib
import struct
import sys

import manifold3d as M
import numpy as np
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'model' / 'helmets'
WEB = ROOT / 'static-html' / 'helmets3d'

R_BALL = 80.0                     # 球壳外半径
RI, RO = R_BALL + 0.2, R_BALL + 1.8
WIN_AZ, WIN_TOP, EDGE = 50.0, 56.5, 97.5
KEEP_R = 90.0                     # 窗口方向上，离球心这么近的装饰都切掉（不挡脸）
FLOOR_Y = -6.0                    # 装饰最低到这个高度（下沿在 y ≈ −10.6，碗沿更低）
RELIEF = 0.6                      # 浮雕凸起多高
SEG = 96                          # 外壳的圆分几段
M.set_circular_segments(48)


# ---------- 坐标 ----------
def sph(r, az, pol):
    """az：方位（度，0 = 正前方，往 +x 为正）；pol：离球顶多少度。y 朝上、z 朝前"""
    a, p = math.radians(az), math.radians(pol)
    return np.array([r * math.sin(p) * math.sin(a), r * math.cos(p), r * math.sin(p) * math.cos(a)])


def frame(az, pol, r=RO):
    """球面上一点的局部坐标：z = 往外的法向，y = 沿球面朝球顶（在球顶时朝后），x = y × z"""
    a, p = math.radians(az), math.radians(pol)
    z = np.array([math.sin(p) * math.sin(a), math.cos(p), math.sin(p) * math.cos(a)])
    y = -np.array([math.cos(p) * math.sin(a), -math.sin(p), math.cos(p) * math.cos(a)])
    if np.linalg.norm(y) < 1e-6:
        y = np.array([0.0, 0.0, -1.0])
    y /= np.linalg.norm(y)
    x = np.cross(y, z)
    return np.column_stack([x, y, z]), z * r


def place(m, az, pol, r=RO, roll=0.0, tilt=0.0):
    """把局部坐标里做好的东西放到球面上（roll：绕法向转；tilt：往球顶方向倒多少度）"""
    R, t = frame(az, pol, r)
    c, s = math.cos(math.radians(roll)), math.sin(math.radians(roll))
    Rr = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    c2, s2 = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    Rt = np.array([[1, 0, 0], [0, c2, s2], [0, -s2, c2]])
    A = R @ Rr @ Rt
    return m.transform(np.column_stack([A, t]))


WALL = 2.2                        # 大装饰做成空心，壁厚
VOIDS = []                        # 这一款要挖空的地方（空腔都从头盔里面通出来，打印时树脂流得掉）


def ball(rad, center=(0, 0, 0), scale=(1, 1, 1), hollow=None):
    sc = np.array(scale, float) * rad
    m = M.Manifold.sphere(1.0, 48).scale(sc).translate(center)
    if (hollow is None and sc.min() > 7) or hollow:
        VOIDS.append(M.Manifold.sphere(1.0, 48).scale(np.maximum(sc - WALL, 0.5)).translate(center))
    return m


def hollow_cone(h, r0, r1, seg=48):
    """空心的圆锥（魔法帽那种）：开口朝下"""
    VOIDS.append(M.Manifold.cylinder(h - WALL * 1.5, r0 - WALL, max(r1 - WALL, 0.3), seg).translate([0, 0, -0.01]))
    return M.Manifold.cylinder(h, r0, r1, seg)


def cone(h, r0, r1, seg=40):
    return M.Manifold.cylinder(h, r0, r1, seg)


def plate(pts, thick, round_r=0.0):
    """2D 外形（x 横向、y 沿法向往外）→ 一块板：厚度沿局部 y（朝前 / 朝后）。round_r：角磨圆"""
    poly = Polygon(pts)
    if round_r:
        poly = poly.buffer(-round_r).buffer(round_r)
    poly = orient(poly, 1.0)                                  # 逆时针（不然挤出来是空的）
    cs = M.CrossSection([list(poly.exterior.coords)[:-1]])
    m = M.Manifold.extrude(cs, thick).translate([0, 0, -thick / 2])
    return m.transform(np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0]], float))   # (x, y, z) → (x, −z, y)：外形的 y 变成法向


def revolve(profile, seg=SEG):
    """绕竖轴转一圈（profile：(离轴多远, 高度)）"""
    m = M.Manifold.revolve(M.CrossSection([profile]), seg)
    return m.rotate([-90, 0, 0])


def cone_region(pol_of_az, n_az=SEG, n_t=24, r=300.0):
    """从球心出发、方向在「极角 ≤ pol_of_az(方位)」以内的一块实体（用来裁外壳、找窗口）"""
    verts = [(0.0, 0.0, 0.0), (0.0, r, 0.0)]
    idx = {}
    for i in range(n_az):
        az = 360.0 * i / n_az
        pm = pol_of_az(az)
        for j in range(1, n_t + 1):
            idx[i, j] = len(verts)
            verts.append(tuple(sph(r, az, pm * j / n_t)))
    tris = []
    for i in range(n_az):
        k = (i + 1) % n_az
        tris.append((1, idx[i, 1], idx[k, 1]))
        for j in range(1, n_t):
            a, b, c, d = idx[i, j], idx[k, j], idx[k, j + 1], idx[i, j + 1]
            tris += [(a, c, b), (a, d, c)]
        tris.append((0, idx[k, n_t], idx[i, n_t]))
    v = np.array(verts, np.float32)
    t = np.array(tris, np.uint32)
    p = v.astype(float)[t]
    if np.einsum('ij,ij->i', p[:, 0], np.cross(p[:, 1], p[:, 2])).sum() < 0:       # 方向反了就翻过来（体积要是正的）
        t = t[:, ::-1].copy()
    m = M.Manifold(M.Mesh(vert_properties=v, tri_verts=t))
    assert m.status() == M.Error.NoError and m.volume() > 0, m.status()
    return m


def theta_max(az):
    a = abs((az + 180) % 360 - 180)
    t = min(1.0, max(0.0, (a - WIN_AZ) / 6))
    t = t * t * (3 - 2 * t)
    return WIN_TOP + (EDGE - WIN_TOP) * t


KEEP = cone_region(theta_max)                               # 外壳所在的方向
KEEP_IN = cone_region(lambda az: theta_max(az) * 0.9)      # 卷边以内
BALL_IN = M.Manifold.sphere(RI, SEG)
NO_GO = M.Manifold.sphere(KEEP_R, SEG) - KEEP               # 窗口和下沿下面、离球近的地方


def band_region(p0, p1, r=300.0):
    """极角 p0–p1 之间的一圈（所有方位）"""
    return cone_region(lambda az: p1) - cone_region(lambda az: p0) if p0 > 0 else cone_region(lambda az: p1)


def shell_part():
    return (M.Manifold.sphere(RO, SEG) - BALL_IN) ^ KEEP


def rim_part():
    """下沿和窗口一圈卷边"""
    return ((M.Manifold.sphere(RO + 1.6, SEG) - M.Manifold.sphere(RO - 0.4, SEG)) ^ KEEP) - KEEP_IN


def relief_disk(az, pol, rad, scale=(1, 1), roll=0):
    """球面上一块凸起的圆斑（浮雕）"""
    c = M.Manifold.cylinder(RELIEF + 1.2, rad, rad, 40).scale([scale[0], scale[1], 1]).translate([0, 0, -1.2])
    return place(c, az, pol, RO, roll)


def relief_poly(az, pol, pts, roll=0, h=RELIEF):
    """球面上一块凸起的平面图形（星星、十字、条纹）：pts 在局部 (x, y) 里"""
    cs = M.CrossSection([list(orient(Polygon(pts), 1.0).exterior.coords)[:-1]])
    m = M.Manifold.extrude(cs, h + 1.2).translate([0, 0, -1.2])
    return place(m, az, pol, RO, roll)


def relief_band(p0, p1):
    """一整圈凸起的带子（极角 p0–p1）"""
    return ((M.Manifold.sphere(RO + RELIEF, SEG) - M.Manifold.sphere(RO - 0.4, SEG)) ^ band_region(p0, p1)) ^ KEEP


def ccw(pts):
    return list(orient(Polygon(pts), 1.0).exterior.coords)[:-1]


def star_pts(r1, r2, n=5, rot=90):
    return [(r1 if k % 2 == 0 else r2) * np.array([math.cos(math.radians(rot + 180 * k / n)), math.sin(math.radians(rot + 180 * k / n))]) for k in range(2 * n)]


def rib(az, w=3.0, h=1.4, p0=-80, p1=80):
    """沿经线的一道筋：从方位 az 那边的极角 p0（负数 = 对面）翻到 p1"""
    m = revolve([(RO - 0.4, -w / 2), (RO + h, -w / 2), (RO + h, w / 2), (RO - 0.4, w / 2)])     # 一个圆环（在水平面里）
    m = m.rotate([0, 0, 90]).rotate([0, az, 0])                                                   # 竖起来，转到经线上
    return m ^ KEEP


# ---------- 27 款 ----------
INK = '#2B2320'


def chef():
    parts = [('#FFFFFF', shell_part()), ('#FFFFFF', rim_part())]
    puff = ball(30, sph(RO + 8, 0, 0)) + ball(25, sph(RO + 2, 90, 22)) + ball(25, sph(RO + 2, -90, 22)) + \
        ball(24, sph(RO + 2, 0, 20) + [0, 4, 0]) + ball(24, sph(RO + 2, 180, 22))
    parts.append(('#FFFFFF', puff))
    parts.append(('#F4F1EA', relief_band(22, 27.5) + ((M.Manifold.sphere(RO + 3.5, SEG) - BALL_IN) ^ band_region(22, 27.5) ^ KEEP)))
    return parts


def astronaut():
    parts = [('#F4F6FA', shell_part()), ('#9AD7F5', rim_part())]
    for s in (-1, 1):
        parts.append(('#FF8FA3', place(cone(7, 15, 13), s * 90, 55, RO - 1)))
    parts.append(('#FFD45C', place(cone(5, 11, 10), 0, 0, RO - 1)))
    parts.append(('#FFF3B0', relief_poly(0, 0, star_pts(7, 3), h=4.6)))
    return parts


def firefighter():
    parts = [('#E8473D', shell_part()), ('#B5302A', rim_part())]
    brim = revolve([(RO - 0.5, 14), (RO + 13, 6), (RO + 13, 3.6), (RO - 0.5, 11.4)])
    brim = brim - cone_region(lambda az: 180 if abs((az + 180) % 360 - 180) < 62 else 0)          # 前面不要（露脸）
    parts.append(('#B5302A', brim))
    parts.append(('#B5302A', rib(0, 5, 2.4)))
    shield = plate([(-13, 0), (13, 0), (12, 16), (0, 24), (-12, 16)], 3, 1.5)
    parts.append(('#FFD45C', place(shield.rotate([0, 0, 180]).translate([0, 24, 0]), 0, 34, RO - 1, tilt=70)))
    parts.append(('#E8473D', place(M.Manifold.extrude(M.CrossSection([ccw(star_pts(6, 2.6))]), 2).translate([0, 0, 1.4]), 0, 34, RO + 0.4, tilt=0)))
    return parts


def police():
    parts = [('#3B5BA5', shell_part()), ('#2A3F78', rim_part())]
    crown = ball(1, (0, 64, 2), (70, 26, 72), hollow=False) - M.Manifold.cube([200, 100, 200]).translate([-100, -40, -100])
    VOIDS.append(ball(1, (0, 64, 2), (70 - WALL, 26 - WALL, 72 - WALL), hollow=False).trim_by_plane([0, 1, 0], 62.5))   # 空心，底下留 2.5 mm 连着头盔
    parts.append(('#2A3F78', crown))
    visor = plate([(-40, 0), (40, 0), (28, 18), (0, 24), (-28, 18)], 2.4, 3)
    parts.append(('#1E2A4A', place(visor, 0, 46, RO - 2, tilt=-10)))
    parts.append(('#FFD45C', place(M.Manifold.extrude(M.CrossSection([ccw(star_pts(8, 3.5))]), 3).translate([0, 0, -1]), 0, 24, 88)))
    return parts


def nurse():
    parts = [('#FFFFFF', shell_part()), ('#FFFFFF', rim_part())]
    parts.append(('#FFB3C7', relief_band(22, 26.5)))
    cap = plate([(-24, 0), (24, 0), (20, 20), (-20, 20)], 3, 2)
    parts.append(('#FFFFFF', place(cap, 0, 8, RO - 1, tilt=-60)))
    cross = [(-2.5, -8), (2.5, -8), (2.5, -2.5), (8, -2.5), (8, 2.5), (2.5, 2.5), (2.5, 8), (-2.5, 8), (-2.5, 2.5), (-8, 2.5), (-8, -2.5), (-2.5, -2.5)]
    parts.append(('#E8473D', place(M.Manifold.extrude(M.CrossSection([ccw(cross)]), 1.2).translate([0, 0, 1.2]), 0, 8, RO - 1, tilt=-60).translate([0, 0, 0])))
    return parts


def pilot():
    parts = [('#A9744F', shell_part()), ('#8A5C3C', rim_part())]
    parts.append(('#6E4A30', relief_band(44, 49) + ((M.Manifold.sphere(RO + 2, SEG) - BALL_IN) ^ band_region(44, 49) ^ KEEP)))
    for s in (-1, 1):
        parts.append(('#C9A27E', place(cone(8, 14, 13), s * 22, 38, RO - 1)))
        parts.append(('#FFC233', place(cone(9.2, 9.5, 9), s * 22, 38, RO - 1)))
    for az in (30, 60, 120, 150):
        parts.append(('#8A5C3C', rib(az, 2.0, 0.8)))
    return parts


def wizard():
    parts = [('#7B5BC9', shell_part()), ('#6A48B8', rim_part())]
    hat = hollow_cone(64, 44, 6)
    VOIDS[-1] = VOIDS[-1].rotate([-90, 0, 0]).translate([0, 70, 0])
    hat = hat.rotate([-90, 0, 0]).translate([0, 70, 0]) + ball(7, (0, 134, 0), hollow=False)
    parts.append(('#8E6FE0', hat))
    brim = revolve([(30, 71), (84, 69), (84, 71.6), (30, 73.6)])
    parts.append(('#6A48B8', brim))
    for y, a, sc in ((96, 0, 1.0), (88, 60, 0.8), (88, -60, 0.8), (110, 180, 0.8)):
        r_at = 44 - (y - 70) * 38 / 64
        st = M.Manifold.extrude(M.CrossSection([ccw(star_pts(7 * sc, 3 * sc))]), 3).translate([0, 0, -1.5])
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        parts.append(('#FFD45C', st.rotate([-25, 0, 0]).rotate([0, a, 0]).translate([r_at * s, y, r_at * c])))
    return parts


def pirate():
    parts = [('#E8473D', shell_part()), ('#C93A31', rim_part())]
    for az, pol in ((-30, 22), (-60, 35), (-90, 55), (-120, 40), (-150, 60), (-100, 80), (-60, 80), (-170, 30), (-90, 25)):
        parts.append(('#FFF3E8', relief_disk(az, pol, 4.5)))
    parts.append(('#FFF3E8', relief_disk(0, 34, 10)))
    parts.append(('#FFF3E8', relief_poly(0, 43, [(-5, -3), (5, -3), (5, 3), (-5, 3)])))
    for s in (-1, 1):
        parts.append((INK, place(M.Manifold.cylinder(RELIEF + 1.6, 2.6, 2.6, 24).translate([0, 0, -1]), s * 4.2, 33.5, RO)))
    return parts


def detective():
    parts = [('#B8875C', shell_part()), ('#9C6E47', rim_part())]
    for az in (0, 30, 60, 90, 120, 150):
        parts.append(('#8A5C3C', rib(az, 1.6, 0.7)))
    for p in (40, 60, 80):
        parts.append(('#8A5C3C', relief_band(p, p + 1.6)))
    for az, pol in ((0, 22), (180, 70)):
        visor = plate([(-24, 0), (24, 0), (16, 12), (0, 15), (-16, 12)], 2.4, 3)
        parts.append(('#9C6E47', place(visor, az, pol, RO - 1, tilt=-15)))
    parts.append(('#9C6E47', ball(6, sph(RO + 2, 0, 0))))
    return parts


def farmer():
    parts = [('#F3D9A4', shell_part()), ('#E8C88A', rim_part())]
    crown = revolve([(0, 60), (52, 60), (50, 88), (40, 98), (0, 100)])
    VOIDS.append(revolve([(0, 50), (49.8, 50), (47.8, 86), (38.5, 95.6), (0, 97.6)]))
    parts.append(('#F5C86A', crown))
    parts.append(('#E8473D', revolve([(0, 72), (53, 72), (52.5, 80), (0, 80)])))
    brim = revolve([(40, 72), (104, 68), (104, 70.4), (40, 74.6)])
    parts.append(('#F5C86A', brim))
    return parts


def painter():
    parts = [('#FFF1DC', shell_part()), ('#F0DDBF', rim_part())]
    for az, pol, c in ((-70, 45, '#FF8FA3'), (-100, 70, '#7EC8F2'), (-120, 40, '#FFD45C'), (-150, 60, '#8FD694'), (-80, 85, '#C7A6F0')):
        parts.append((c, relief_disk(az, pol, 6)))
    beret = ball(1, (0, 70, -4), (84, 18, 84)) - M.Manifold.cube([200, 100, 200]).translate([-100, -50, -100])
    parts.append(('#E8473D', beret))
    parts.append(('#E8473D', cone(6, 4, 3).rotate([-90, 0, 0]).translate([0, 86, -4]) + ball(4, (0, 92, -4))))
    return parts


def builder():
    parts = [('#FFC233', shell_part()), ('#E0A21A', rim_part())]
    y0 = RO * math.cos(math.radians(50)); r0 = RO * math.sin(math.radians(50)) - 0.5
    brim = revolve([(r0, y0), (r0 + 13, y0 - 7), (r0 + 13, y0 - 9.4), (r0, y0 - 2.4)])
    brim = brim - cone_region(lambda az: 0 if abs((az + 180) % 360 - 180) > 50 else 90)            # 只要前面一段
    parts.append(('#E0A21A', brim))
    for az in (0, 25, 155):
        parts.append(('#E0A21A', rib(az, 4, 1.8)))
    lamp = M.Manifold.cube([20, 12, 9]).translate([-10, -6, -1])
    parts.append(('#5A5F6B', place(lamp, 0, 38, RO - 1)))
    parts.append(('#FFF3B0', place(M.Manifold.cylinder(9.5, 4.5, 4.5, 32).translate([0, 0, -1]), 0, 38, RO - 1)))
    return parts


def dino():
    parts = [('#9ED98A', shell_part()), ('#7CC46A', rim_part())]
    for pol, h in ((-8, 16), (8, 20), (24, 22), (40, 22), (56, 20), (72, 16)):
        spike = cone(h, 9, 0.8, 32).scale([0.45, 1, 1])
        az = 0 if pol >= 0 else 180
        parts.append(('#FFA45C', place(spike, 180, pol + 16, RO - 2) if True else None))
    for az, pol in ((-60, 30), (-100, 55), (-130, 35), (-80, 85), (-160, 60)):
        parts.append(('#6FBF63', relief_disk(az, pol, 6)))
    return parts


def ear_plate(pts, inner=None, thick=5, az=60, pol=30, tilt=-15, roll=0, col='#000', inner_col='#FFB3BA'):
    """一只耳朵：板子立在球面上（板面朝前），inner 是里面那块颜色（往前凸一点）"""
    out = [(col, place(plate(pts, thick, 2), az, pol, RO - 2, roll=roll, tilt=tilt))]
    if inner:
        out.append((inner_col, place(plate(inner, 1.2, 1).translate([0, -thick / 2 - 0.4, 0]), az, pol, RO - 2, roll=roll, tilt=tilt)))
    return out


def kitty():
    parts = [('#F7C9A6', shell_part()), ('#EDB48D', rim_part())]
    for s in (-1, 1):
        parts += ear_plate([(-17, 0), (17, 0), (2, 30)], [(-9, 4), (9, 4), (1.5, 21)], az=s * 52, pol=26, roll=s * 6, col='#F7C9A6')
        for k in (-1, 0, 1):
            parts.append((INK, relief_poly(s * 72, 62 + k * 7, [(-10, -0.8), (10, -0.8 + k * 2), (10, 0.8 + k * 2), (-10, 0.8)])))
    parts.append(('#FF8FA3', relief_poly(0, 42, [(-5, 3), (5, 3), (0, -3)], h=1.2)))
    return parts


def panda():
    parts = [('#FFFFFF', shell_part()), ('#F0F0F0', rim_part())]
    for s in (-1, 1):
        parts.append(('#2B2320', ball(1, sph(RO + 4, s * 55, 28), (18, 18, 18)) ^ M.Manifold.sphere(200)))
        parts.append(('#2B2320', relief_disk(s * 30, 50, 7, (1.6, 1), roll=s * 25)))
    return parts


def dog():
    parts = [('#F3D9B1', shell_part()), ('#E2C49A', rim_part())]
    parts.append(('#C9A27E', relief_disk(0, 6, 16, (1.5, 1))))
    for s in (-1, 1):
        ear = ball(1, (0, 0, 0), (9, 32, 18))
        parts.append(('#A9744F', place(ear, s * 88, 52, RO + 4, roll=s * 14)))
        parts.append(('#FFB3BA', relief_disk(s * 30, 48, 4, (1.6, 1))))
    return parts


def bunny():
    parts = [('#FFFFFF', shell_part()), ('#F2EEE8', rim_part())]
    for s in (-1, 1):
        ear = ball(1, (0, 0, 22), (11, 6, 30))
        parts.append(('#FFFFFF', place(ear, s * 75, 16, RO - 4, roll=0, tilt=0)))
        inner = ball(1, (0, 0, 22), (5.5, 3, 22))
        parts.append(('#FFC2D1', place(inner, s * 75, 16, RO - 4).translate([0, 0, 4.2])))
        parts.append(('#FFC2D1', relief_disk(s * 58, 45, 5, (1.6, 1))))
    return parts


def tiger():
    parts = [('#FF9F45', shell_part()), ('#E8862D', rim_part())]
    for s in (-1, 1):
        parts += ear_plate([(math.cos(math.radians(a)) * 16, math.sin(math.radians(a)) * 18) for a in range(0, 181, 15)],
                           [(math.cos(math.radians(a)) * 8, 3 + math.sin(math.radians(a)) * 9) for a in range(0, 181, 15)],
                           az=s * 55, pol=28, col='#FF9F45', inner_col='#FFF1DC')
        for pol in (45, 62, 79):
            parts.append((INK, relief_poly(s * 75, pol, [(-11, -2), (11, 0), (11, 3), (-11, 1)], roll=s * 15)))
        parts.append((INK, relief_poly(s * 140, 40, [(-12, -2), (12, 0), (12, 3), (-12, 1)], roll=s * 15)))
    for y in (-6, 0, 6):
        parts.append((INK, relief_poly(0, 36 - y * 0.7, [(-8, -1.4), (8, -1.4), (8, 1.4), (-8, 1.4)])))
    parts.append((INK, relief_poly(0, 36, [(-1.4, -6), (1.4, -6), (1.4, 6), (-1.4, 6)])))
    return parts


def piggy():
    parts = [('#FFC2CC', shell_part()), ('#F5ABB8', rim_part())]
    for s in (-1, 1):
        parts += ear_plate([(-15, 0), (15, 0), (s * 10, 24)], az=s * 50, pol=26, tilt=-45, col='#FFA3B4')
    snout = ball(1, (0, 0, 0), (13, 9, 6))
    parts.append(('#FFA3B4', place(snout, 0, 40, RO + 1)))
    for s in (-1, 1):
        parts.append((INK, place(ball(1, (0, 0, 0), (2.4, 3.4, 2)), s * 3.6, 40, RO + 6.4)))
    return parts


def penguin():
    parts = [('#2F3A56', shell_part()), ('#26304A', rim_part())]
    beak = cone(10, 6, 0.8, 32).scale([1.3, 0.8, 1])
    parts.append(('#FFB347', place(beak, 0, 48, RO - 1, tilt=-55)))
    for s in (-1, 1):
        wing = ball(1, (0, 0, 0), (6, 24, 12))
        parts.append(('#2F3A56', place(wing, s * 100, 72, RO + 2, roll=s * 20)))
        parts.append(('#FF9AA2', relief_disk(s * 60, 48, 5, (1.6, 1))))
    parts.append(('#FFFFFF', relief_disk(0, 8, 10, (1.4, 1))))
    return parts


def chick():
    parts = [('#FFE066', shell_part()), ('#F2CF4E', rim_part())]
    for dx, r, up in ((-9, 8, 0), (9, 8, 0), (0, 10, 5)):
        parts.append(('#FFE066', ball(r, (dx, RO + 3 + up, -2))))
    beak = cone(9, 6, 0.8, 32).scale([1.4, 0.8, 1])
    parts.append(('#FF9F45', place(beak, 0, 46, RO - 1, tilt=-55)))
    for s in (-1, 1):
        parts.append(('#FF9AA2', relief_disk(s * 58, 48, 5, (1.6, 1))))
    return parts


def fox():
    parts = [('#FF8A3D', shell_part()), ('#E9742A', rim_part())]
    for s in (-1, 1):
        parts += ear_plate([(-18, 0), (18, 0), (s * 4, 40)], [(-9, 4), (9, 4), (s * 2.5, 28)], az=s * 48, pol=24, roll=s * 8,
                           col='#FF8A3D', inner_col='#FFF3E8')
        for k in range(3):
            parts.append(('#FFF3E8', relief_poly(s * 82, 62 + k * 9, [(-9, 0), (9, -4), (9, 4)], roll=s * 10)))
    return parts


def unicorn():
    parts = [('#FFFFFF', shell_part()), ('#F2EEE8', rim_part())]
    horn = cone(42, 8, 1.2, 40)
    parts.append(('#FFD45C', place(horn, 0, 10, RO - 2, tilt=-25)))
    cols = ['#FF9AA2', '#FFDAC1', '#B5EAD7', '#C7CEEA', '#FF9AA2', '#FFDAC1', '#B5EAD7']
    for k, pol in enumerate((18, 32, 46, 60, 74, 86)):
        parts.append((cols[k], ball(9 - k * 0.5, sph(RO + 2, 180, pol))))
    for s in (-1, 1):
        parts.append(('#FF9AA2', relief_disk(s * 58, 48, 5, (1.6, 1))))
    return parts


def frog():
    parts = [('#8FD694', shell_part()), ('#77C27D', rim_part())]
    for s in (-1, 1):
        c = sph(RO + 6, s * 38, 20)
        parts.append(('#8FD694', ball(18, c)))
        n = c / np.linalg.norm(c)
        fwd = np.array([0, 0.25, 1.0]); fwd /= np.linalg.norm(fwd)
        parts.append(('#FFFFFF', ball(12.5, c + fwd * 7.5)))
        parts.append((INK, ball(6, c + fwd * 15.5)))
        parts.append(('#FFFFFF', ball(1.8, c + fwd * 20.5 + [s * -1.5, 2, 0])))
        parts.append(('#FFB3BA', relief_disk(s * 58, 48, 5, (1.6, 1))))
    return parts


def bear():
    parts = [('#C9A27E', shell_part()), ('#B48E6A', rim_part())]
    for s in (-1, 1):
        parts.append(('#C9A27E', ball(1, sph(RO + 4, s * 56, 28), (17, 17, 17))))
        parts.append(('#F3C9C2', place(ball(1, (0, 0, 0), (9, 9, 4)), s * 56, 28, RO + 6)))
    for az in (0, 22, 44, 66, 88, 110, 132, 154):
        parts.append(('#A9825F', rib(az, 1.4, 0.7)))
    parts.append(('#F3E5D0', ball(12, (0, RO + 9, 0))))
    return parts


def cloud():
    parts = [('#DDF0FB', shell_part()), ('#C9E6F7', rim_part())]
    puffs = ball(28, sph(RO + 4, 0, 0))
    for az, pol, r in ((-50, 18, 22), (-95, 30, 24), (-140, 26, 24), (180, 22, 24), (-120, 55, 20), (-80, 62, 18), (0, 14, 18)):
        puffs += ball(r, sph(RO + 2, az, pol))
    parts.append(('#FFFFFF', puffs))
    for s in (-1, 1):
        parts.append(('#FFC2CC', relief_disk(s * 30, 46, 4, (1.6, 1))))
    return parts


def afro():
    parts = [('#F6E7FF', shell_part()), ('#E8D2F7', rim_part())]
    cols = ['#FF9AA2', '#FFB7B2', '#FFDAC1', '#E2F0CB', '#B5EAD7', '#C7CEEA', '#D5B8F5']
    k = 0
    for pol, azs, r in ((0, (0,), 20), (20, (-30, -75, -120, -165, 0), 18), (42, (-58, -95, -132, -170), 18), (68, (-62, -100, -140, -178), 16)):
        for az in azs:
            parts.append((cols[k % len(cols)], ball(r, sph(RO + 4, az, pol))))
            k += 1
    return parts


DESIGNS = [
    ('职业', 'chef', '小厨师', chef), ('职业', 'astronaut', '小宇航员', astronaut), ('职业', 'firefighter', '小消防员', firefighter),
    ('职业', 'police', '小警察', police), ('职业', 'nurse', '小护士', nurse), ('职业', 'pilot', '小飞行员', pilot),
    ('职业', 'wizard', '小魔法师', wizard), ('职业', 'pirate', '小海盗', pirate), ('职业', 'detective', '小侦探', detective),
    ('职业', 'farmer', '小农夫', farmer), ('职业', 'painter', '小画家', painter), ('职业', 'builder', '小建筑工', builder),
    ('动物', 'dino', '小恐龙', dino), ('动物', 'kitty', '小猫', kitty), ('动物', 'panda', '熊猫', panda), ('动物', 'dog', '小狗', dog),
    ('动物', 'bunny', '小兔', bunny), ('动物', 'tiger', '小老虎', tiger), ('动物', 'piggy', '小猪', piggy), ('动物', 'penguin', '企鹅', penguin),
    ('动物', 'chick', '小鸡', chick), ('动物', 'fox', '小狐狸', fox), ('动物', 'unicorn', '独角兽', unicorn), ('动物', 'frog', '青蛙帽', frog),
    ('动物', 'bear', '小熊毛线帽', bear), ('其他', 'cloud', '云朵帽', cloud), ('其他', 'afro', '彩虹蓬蓬头', afro),
]


# ---------- 合成、检查、输出 ----------
MAGNET = M.Manifold.cylinder(2.2 + 0.2, 3.1, 3.1, 32).rotate([-90, 0, 0]).translate([0, RI - 0.2, 0])   # 顶上正中的磁铁窝（从里面开）


def symmetric(m):
    left = m.trim_by_plane([-1, 0, 0], 0)
    return left + left.mirror([1, 0, 0])


def build(fn):
    VOIDS.clear()
    parts = fn()
    return parts, list(VOIDS)


def clean(m):
    """布尔运算留下的碎渣（体积不到 5 mm³ 的小块）去掉"""
    bodies = [b for b in m.decompose() if b.volume() > 5]
    return M.Manifold.batch_boolean(bodies, M.OpType.Add) if len(bodies) > 1 else bodies[0]


def refine(col):
    """配色统一调一遍（2026-11：原来的颜色太艳、太「塑料」）：饱和度降一成半、往暖奶油色靠一点，
    像软胶公仔那种雾面的高级感；纯白变成象牙白；深色（描边、黑耳朵）不动"""
    import colorsys
    r, g, b = (int(col[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, l, sat = colorsys.rgb_to_hls(r, g, b)
    if l < 0.22:
        return col
    sat *= 0.85
    l = l * 0.93 + 0.03
    r, g, b = colorsys.hls_to_rgb(h, l, sat)
    cream = (0.953, 0.925, 0.871)
    r, g, b = (v * 0.92 + c * 0.08 for v, c in zip((r, g, b), cream))
    return '#%02X%02X%02X' % tuple(round(min(1, max(0, v)) * 255) for v in (r, g, b))


def finish(parts, voids=()):
    """每块：不进球里、不进窗口、不低于下沿高度、左右对称；同色合在一起。返回 [(颜色, 实体)] 和合起来的整块"""
    by = {}
    for i, (col, m) in enumerate(parts):
        if m is None or m.is_empty():
            continue
        m = m - BALL_IN
        if i >= 2:                                         # 外壳、卷边以外的装饰
            m = (m - NO_GO).trim_by_plane([0, 1, 0], FLOOR_Y)
        m = m - MAGNET
        if voids:
            m = m - M.Manifold.batch_boolean(list(voids), M.OpType.Add)
        if m.volume() > 1:
            by.setdefault(refine(col), []).append(m)
    out = [(c, symmetric(M.Manifold.batch_boolean(ms, M.OpType.Add))) for c, ms in by.items()]
    out = [(c, clean(m)) for c, m in out if m.volume() > 1]
    whole = clean(M.Manifold.batch_boolean([m for _, m in out], M.OpType.Add))
    return out, whole


def write_stl(path, m):
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties)[:, :3]
    t = np.asarray(mesh.tri_verts)
    p = v[t]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(t), dtype=[('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])
    rec['n'], rec['v'] = n, p
    with open(path, 'wb') as f:
        f.write(b'Eve helmet'.ljust(80, b' '))
        f.write(struct.pack('<I', len(t)))
        f.write(rec.tobytes())


def web_mesh(m):
    """预览用：顶点按 0.02 mm 取整成 int16，三角形下标"""
    import base64
    mesh = m.to_mesh()
    v = np.round(np.asarray(mesh.vert_properties)[:, :3] / 0.02).astype('<i2')
    t = np.asarray(mesh.tri_verts).astype('<u4')
    return {'v': base64.b64encode(v.tobytes()).decode(), 't': base64.b64encode(t.tobytes()).decode()}


def main(keys=None):
    OUT.mkdir(parents=True, exist_ok=True)
    WEB.mkdir(parents=True, exist_ok=True)
    index = []
    for grp, key, name, fn in DESIGNS:
        if keys and key not in keys:
            continue
        parts, whole = finish(*build(fn))
        bb = whole.bounding_box()
        n_bodies = len(whole.decompose())
        grams = whole.volume() / 1000 * 1.15
        write_stl(OUT / f'头盔-{name}.stl', whole)
        (WEB / f'{key}.json').write_text(json.dumps({'parts': [{'c': c, **web_mesh(m)} for c, m in parts]}), encoding='utf-8')
        print(f'{name:6s} 实体 {n_bodies} 块  约 {grams:.0f} g  外形 {bb[3] - bb[0]:.0f}×{bb[4] - bb[1]:.0f}×{bb[5] - bb[2]:.0f} mm  三角形 {whole.num_tri()}')
        index.append({'group': grp, 'key': key, 'name': name, 'grams': round(grams), 'bodies': n_bodies,
                      'size': [round(bb[3] - bb[0]), round(bb[4] - bb[1]), round(bb[5] - bb[2])], 'top': round(bb[4]), 'half_w': round(max(-bb[0], bb[3]))})
    if not keys:
        (WEB / 'index.json').write_text(json.dumps(index, ensure_ascii=False), encoding='utf-8')
    return index


if __name__ == '__main__':
    main(sys.argv[1:] or None)
