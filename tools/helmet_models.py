"""家庭版头盔（2026-11 第三版）：27 款，每款都是**一个光滑的整体**，靠配色和图案出角色，不靠零件堆。

做法：每款用一个「距离场」描述形状——球面上一层 2.2 mm 的壳（正面开脸的窗口，窗口边、下沿都是圆滚滚的卷边），
耳朵、角、帽顶这些只做成从壳上「长出来」的柔和鼓包（平滑融合，没有接缝、没有细杆、没有插上去的零件），
然后整块一起算出网格（marching cubes），保证是一整块实体。
角色主要靠颜色：色块、条纹、斑点、腮红……每个顶点按位置上色（网页预览用；打印后照着上色，或者用多色打印）。
和底座区分：底座是白色亮面陶瓷，头盔一律不用纯白，表面做哑光软触感（打印后喷哑光 / 软触感漆），一眼看得出是「戴上去的帽子」。

规矩（和固件 GLOBE_HELMET_* 一致）：
  - 内面离球壳 0.2 mm；正面窗口左右 ±50°、极角 56.5° 往下一直开到下沿（只露眼睛这一条）；下沿在极角 97.5°（碗沿上面约 1 cm）。
  - 鼓包不进窗口、不低于下沿，转身碰不到碗沿。左右完全对称（只算左半边再镜像）。
  - 顶上正中里面一个 Ø6.2×2.2 mm 的磁铁窝（S 极朝里，球顶的感应芯片靠它认出头盔）。

  python3 tools/helmet_models.py            → model/helmets/*.stl、static-html/helmets3d/*.json（预览数据）
  python3 tools/helmet_models.py chick fox  → 只做这几款
"""
import base64
import json
import math
import pathlib
import struct
import sys

import manifold3d as M
import numpy as np
from skimage.measure import marching_cubes

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'model' / 'helmets'
WEB = ROOT / 'static-html' / 'helmets3d'

RI = 80.2                          # 壳的内面（球壳外半径 80 + 0.2）
T = 2.2                            # 壳厚
RM = RI + T / 2
WIN_AZ, WIN_TOP, EDGE = 50.0, 56.5, 97.5
KEEP_R = 90.0                      # 窗口方向上离球心这么近的都不能有东西（不挡脸）
WALL = 2.4                         # 鼓包的壁厚（里面是空的）
H = 0.9                            # 网格间距（mm）
BOX = (-100, 100, -16, 150, -100, 100)   # x、y、z 范围
DEG = math.pi / 180


# ---------- 距离场的小工具（numpy，整块网格一起算） ----------
def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def theta_max(az):
    """头盔在这个方位盖到离球顶多少度：正面窗口那段只到窗口上沿，别处到下沿（两边 6° 圆过去）"""
    a = np.abs((az + 180) % 360 - 180)
    t = np.clip((a - WIN_AZ) / 6, 0, 1)
    t = t * t * (3 - 2 * t)
    return WIN_TOP + (EDGE - WIN_TOP) * t


def sph(r, az, pol):
    a, p = az * DEG, pol * DEG
    return np.array([r * math.sin(p) * math.sin(a), r * math.cos(p), r * math.sin(p) * math.cos(a)])


def frame(az, pol):
    """球面上一点的局部坐标：z = 往外，y = 沿球面朝球顶（球顶上朝后），x = y × z"""
    a, p = az * DEG, pol * DEG
    z = np.array([math.sin(p) * math.sin(a), math.cos(p), math.sin(p) * math.cos(a)])
    y = -np.array([math.cos(p) * math.sin(a), -math.sin(p), math.cos(p) * math.cos(a)])
    if np.linalg.norm(y) < 1e-6:
        y = np.array([0.0, 0.0, -1.0])
    y /= np.linalg.norm(y)
    return np.column_stack([np.cross(y, z), y, z])


class Bump:
    """从壳上长出来的一个鼓包（局部坐标里的椭球 / 圆头圆锥），平滑融进壳里"""

    def __init__(self, kind, az, pol, off, size, tilt=0.0, roll=0.0, blend=6.0):
        self.kind, self.size, self.blend = kind, size, blend
        c, s = math.cos(roll * DEG), math.sin(roll * DEG)
        Rr = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
        c2, s2 = math.cos(tilt * DEG), math.sin(tilt * DEG)
        Rt = np.array([[1, 0, 0], [0, c2, s2], [0, -s2, c2]])
        self.R = frame(az, pol) @ Rr @ Rt
        self.c = sph(RM + off, az, pol)

    def mirrored(self):
        b = Bump.__new__(Bump)
        b.kind, b.size, b.blend = self.kind, self.size, self.blend
        Mx = np.diag([-1.0, 1.0, 1.0])
        b.R = Mx @ self.R @ Mx
        b.c = self.c * np.array([-1, 1, 1])
        return b

    def sdf(self, p):
        q = (p - self.c) @ self.R
        if self.kind == 'ell':                                  # 椭球（近似距离）
            s = np.array(self.size, float)
            k0 = np.linalg.norm(q / s, axis=-1)
            k1 = np.linalg.norm(q / (s * s), axis=-1)
            return k0 * (k0 - 1) / np.maximum(k1, 1e-9)
        if self.kind == 'cone':                                 # 圆头圆锥：底半径 r1、顶半径 r2、高 h，沿局部 z
            r1, r2, h = self.size
            qx = np.hypot(q[..., 0], q[..., 1])
            qy = q[..., 2]
            b = (r1 - r2) / h
            a = math.sqrt(max(1 - b * b, 1e-9))
            k = -b * qx + a * qy
            d1 = np.hypot(qx, qy) - r1
            d2 = np.hypot(qx, qy - h) - r2
            d3 = qx * a + qy * b - r1
            return np.where(k < 0, d1, np.where(k > a * h, d2, d3))
        raise ValueError(self.kind)


def field(bumps, xs, ys, zs):
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing='ij')
    P = np.stack([X, Y, Z], axis=-1)
    r = np.linalg.norm(P, axis=-1)
    pol = np.degrees(np.arccos(np.clip(Y / np.maximum(r, 1e-6), -1, 1)))
    az = np.degrees(np.arctan2(X, Z))
    d_cut = (pol - theta_max(az)) * DEG * r                     # 窗口、下沿：在外面为正
    d = np.abs(r - RM) - T / 2
    d = smax(d, d_cut, 1.1)                                     # 边上圆角
    bead = np.where(d_cut > -8, np.hypot(r - (RM + 0.6), d_cut + 1.7) - 1.7, 1e3)   # 窗口边、下沿一圈圆滚滚的卷边
    d = smin(d, bead, 0.8)
    for b in bumps:
        d = smin(d, b.sdf(P), b.blend)
    if bumps:                                                   # 鼓包做成空心（壁厚 WALL），不然太重
        d = np.maximum(d, -(d + WALL))
    d = np.maximum(d, RI - r)                                   # 里面不碰球
    d = np.maximum(d, np.minimum(d_cut, KEEP_R - r))            # 窗口方向、离球近的地方不能有东西
    return d


def build_mesh(bumps):
    x0, x1, y0, y1, z0, z1 = BOX
    xs = np.arange(x0, x1 + H, H)
    ys = np.arange(y0, y1 + H, H)
    zs = np.arange(z0, z1 + H, H)
    left = xs[xs <= H * 2]                                      # 只算左半边（x ≤ 0，多算两格），再镜像
    vol = np.concatenate([field(bumps, left, ys[i:i + 40], zs) for i in range(0, len(ys), 40)], axis=1).astype(np.float32)
    vol = np.pad(vol, 1, constant_values=10.0)
    v, f, _, _ = marching_cubes(vol, 0.0, spacing=(H, H, H))
    v = v - H + np.array([left[0], ys[0], zs[0]])
    mk = lambda tri: M.Manifold(M.Mesh(vert_properties=v.astype(np.float32), tri_verts=tri.astype(np.uint32).copy()))
    m = mk(f)
    if m.is_empty() or m.volume() < 0:
        m = mk(f[:, ::-1])
    half = m.trim_by_plane([-1, 0, 0], 0)
    whole = half + half.mirror([1, 0, 0])
    magnet = M.Manifold.cylinder(2.4, 3.1, 3.1, 32).rotate([-90, 0, 0]).translate([0, RI - 0.2, 0])
    whole = whole - magnet
    for b in bumps:                                             # 每个鼓包底下从里面开一个 Ø4 的小孔：光固化打印时空腔里的树脂流得出来
        n = b.c / np.linalg.norm(b.c)
        if abs(n[1]) > 0.999:
            n = np.array([0.0, 1.0, 0.0]) if n[1] > 0 else n
        hole = M.Manifold.cylinder(T + 2.0, 2.0, 2.0, 24).translate([0, 0, RI - 1.0])
        z = np.array([0, 0, 1.0])
        axis = np.cross(z, n)
        ang = math.degrees(math.acos(np.clip(np.dot(z, n), -1, 1)))
        if np.linalg.norm(axis) > 1e-6:
            axis /= np.linalg.norm(axis)
            K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
            Rm = np.eye(3) + math.sin(ang * DEG) * K + (1 - math.cos(ang * DEG)) * K @ K
            hole = hole.transform(np.column_stack([Rm, np.zeros(3)]))
        whole = whole - hole
    bodies = sorted(whole.decompose(), key=lambda b: -b.volume())
    return bodies[0], len([b for b in bodies if b.volume() > 5])


# ---------- 上色 ----------
def hexrgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])


class Paint:
    """每个顶点的位置量：方位 az、极角 pol（度）、离球心 r、窗口边 edge（离开口边多少度）、在哪个鼓包上。所有图案左右自动对称"""

    def __init__(self, v, bumps):
        self.p = v
        self.r = np.linalg.norm(v, axis=1)
        self.pol = np.degrees(np.arccos(np.clip(v[:, 1] / self.r, -1, 1)))
        self.az = np.degrees(np.arctan2(v[:, 0], v[:, 2]))
        self.aaz = np.abs(self.az)
        self.edge = theta_max(self.az) - self.pol
        self.u = v / self.r[:, None]
        self.bd = [np.minimum(b.sdf(v), b.mirrored().sdf(v)) for b in bumps]
        self.col = np.zeros((len(v), 3))

    def fill(self, h):
        self.col[:] = hexrgb(h)

    def put(self, mask, h):
        m = np.clip(np.asarray(mask, float), 0, 1)[:, None]
        self.col = self.col * (1 - m) + hexrgb(h) * m

    @staticmethod
    def soft(x, w=0.8):
        return np.clip(0.5 + x / w, 0, 1)

    def ang(self, az, pol):
        """离某个方向多少度（左右两边取近的那个）"""
        a = sph(1, az, pol)
        b = a * np.array([-1, 1, 1])
        return np.degrees(np.arccos(np.clip(np.maximum(self.u @ a, self.u @ b), -1, 1)))

    def spot(self, az, pol, rad, w=1.0):
        return self.soft(rad - self.ang(az, pol), w)

    def lat(self, p0, p1, w=1.0):
        return self.soft(np.minimum(self.pol - p0, p1 - self.pol), w)

    def above(self, p, w=1.0):
        return self.soft(p - self.pol, w)

    def on(self, i, w=0.6):
        return self.soft(-self.bd[i] + 0.8, w) * self.soft(self.r - (RM + T / 2 + 0.6), 0.6)

    def rim(self, w=2.6):
        return self.soft(w - self.edge, 0.8)

    def frame(self, w):
        """窗口周围一圈（不含下沿）"""
        return self.soft(w - self.edge, 1.0) * self.soft(self.pol - 40, 1) * self.soft(60 - self.aaz, 2) * self.soft(EDGE - 3 - self.pol, 1)


# ---------- 27 款：形状只是几个柔和的鼓包，角色靠颜色 ----------
def E(az, pol, off, size, **k):
    return Bump('ell', az, pol, off, size, **k)


def C(az, pol, off, size, **k):
    return Bump('cone', az, pol, off, size, **k)


def chef(P=None):
    """小厨师：顶上一朵蓬蓬的帽顶（和壳长在一起），白帽子 + 浅灰帽箍，下沿一圈番茄红"""
    bumps = [E(0, 0, 10, (46, 46, 20), blend=10), E(-70, 22, 4, (22, 22, 14), blend=9)]
    if P is None:
        return bumps
    P.fill('#E6D9C3')
    P.put(P.on(0) + P.on(1), '#EFE6D6')
    P.put(P.lat(31, 36), '#C9B79A')
    P.put(P.rim(), '#E06A55')


def astronaut(P=None):
    """小宇航员：两边圆圆的通讯器，白壳，窗口一圈橘色框，顶上一颗小星"""
    bumps = [E(-90, 58, 2, (15, 15, 6), blend=4)]
    if P is None:
        return bumps
    P.fill('#C5D0DC')
    P.put(P.frame(6), '#F08A4B')
    P.put(P.on(0), '#F08A4B')
    P.put(P.spot(-90, 58, 7), '#3E4A61')
    P.put(P.spot(0, 0, 5), '#F4C95D')
    P.put(P.rim(), '#8E9DB0')


def firefighter(P=None):
    """小消防员：顶上一道筋，红壳 + 黄色反光条，额头金色盾牌"""
    bumps = [E(0, 0, 3, (9, 70, 7), blend=5)]
    if P is None:
        return bumps
    P.fill('#C8463A')
    P.put(P.on(0), '#8E2E27')
    P.put(P.lat(70, 76) * P.soft(P.aaz - 55, 2), '#F2C94C')
    P.put(P.lat(71.8, 74.2) * P.soft(P.aaz - 55, 2), '#E9E4D6')
    P.put(P.spot(0, 38, 9), '#E3B341')
    P.put(P.spot(0, 38, 4), '#C8463A')
    P.put(P.rim(), '#2E2A2B')


def police(P=None):
    """小警察：藏青色帽顶，额头一道深色帽檐色块和金色警徽，下面浅蓝"""
    bumps = []
    if P is None:
        return bumps
    P.fill('#8FA8C8')
    P.put(P.above(44), '#2C3E66')
    P.put(P.lat(44, 50.5) * P.soft(70 - P.aaz, 2), '#1E2433')
    P.put(P.spot(0, 30, 6), '#E3B341')
    P.put(P.rim(), '#2C3E66')


def nurse(P=None):
    """小护士：白色，额头一个红十字，下面一道粉色"""
    bumps = []
    if P is None:
        return bumps
    P.fill('#EFD3D6')
    a, pol = P.aaz, P.pol
    cross = ((a < 3.2) & (np.abs(pol - 32) < 9)) | ((a < 9) & (np.abs(pol - 32) < 3.2))
    P.put(cross, '#D9473F')
    P.put(P.lat(48, 52), '#F5ECE4')
    P.put(P.rim(), '#D99AA6')


def pilot(P=None):
    """小飞行员：皮帽色，额头一副风镜（两个圆鼓包）"""
    bumps = [E(-20, 40, 2, (12, 12, 6), blend=3)]
    if P is None:
        return bumps
    P.fill('#9C6B4A')
    P.put(P.lat(36, 44), '#5E3F2C')
    P.put(P.on(0), '#C7A07A')
    P.put(P.spot(-20, 40, 7.5) * P.soft(P.r - RM - 3, 0.5), '#F0B44C')
    P.put(P.rim(), '#5E3F2C')


def wizard(P=None):
    """小魔法师：尖帽顶和壳长成一体，深紫色，金色星星"""
    bumps = [C(0, 0, -6, (40, 4, 66), blend=14)]
    if P is None:
        return bumps
    P.fill('#5B4A8B')
    P.put(P.soft(P.p[:, 1] - 88, 1), '#6C59A3')
    for az, pol, rr in ((0, 32, 5), (-55, 45, 3.5), (-120, 30, 4), (-150, 60, 3), (-90, 75, 3.5), (180, 15, 3.5)):
        P.put(P.spot(az, pol, rr), '#E8C766')
    P.put(P.soft(2 - np.abs(P.p[:, 1] - 84), 1), '#E8C766')
    P.put(P.rim(), '#3F3363')


def pirate(P=None):
    """小海盗：上半是红色白点头巾，下面米色，额头小骷髅"""
    bumps = []
    if P is None:
        return bumps
    P.fill('#D9C4A3')
    top = P.above(52)
    P.put(top, '#C64A3E')
    dots = sum(P.spot(az, pol, 3.2) for az, pol in ((-20, 20), (-55, 32), (-90, 25), (-125, 40), (-160, 22), (-75, 46), (-40, 46), (180, 45), (0, 6)))
    P.put(dots * top, '#F5EFE6')
    P.put(P.spot(0, 36, 6), '#F5EFE6')
    P.put(P.spot(-2.6, 35, 1.6), '#2B2320')
    P.put(P.rim(), '#2B2320')


def detective(P=None):
    """小侦探：驼色格纹，顶上一颗小扣子"""
    bumps = [E(0, 0, 2, (6, 6, 4), blend=2)]
    if P is None:
        return bumps
    P.fill('#B48A62')
    grid = (np.abs(np.sin(P.az * DEG * 18)) < 0.12) | (np.abs(np.sin(P.pol * DEG * 18)) < 0.12)
    P.put(grid * 0.75, '#7A5A3F')
    P.put(P.on(0), '#7A5A3F')
    P.put(P.rim(), '#6A4C35')


def farmer(P=None):
    """小农夫：草帽色的帽顶（微微鼓起），红帽带，下面牛仔蓝"""
    bumps = [E(0, 0, 8, (54, 54, 14), blend=10)]
    if P is None:
        return bumps
    P.fill('#5C7EA6')
    P.put(P.above(48), '#E7C878')
    P.put(P.lat(40, 46), '#C64A3E')
    P.put(P.rim(), '#3F5C80')


def painter(P=None):
    """小画家：顶上一顶扁扁的贝雷帽（长在壳上），奶白身子，彩色颜料点"""
    bumps = [E(0, 6, 5, (58, 58, 9), blend=6), E(0, 0, 16, (4, 4, 5), blend=3)]
    if P is None:
        return bumps
    P.fill('#E3CFB2')
    P.put(P.on(0) + P.on(1), '#C64A3E')
    for az, pol, c in ((-70, 62, '#E6A23C'), (-100, 80, '#4E9AC7'), (-130, 60, '#79B26B'), (-160, 78, '#D46A8B'), (-85, 50, '#8E6BB8')):
        P.put(P.spot(az, pol, 4.5), c)
    P.put(P.rim(), '#B89C77')


def builder(P=None):
    """小建筑工：黄色安全帽，顶上一道筋，白色反光条"""
    bumps = [E(0, 0, 3, (11, 72, 7), blend=6)]
    if P is None:
        return bumps
    P.fill('#EDBB3E')
    P.put(P.on(0), '#D9A12C')
    P.put(P.lat(72, 77) * P.soft(P.aaz - 55, 2), '#F3F1EA')
    P.put(P.spot(0, 40, 5), '#4A4F59')
    P.put(P.rim(), '#4A4F59')


def dino(P=None):
    """小恐龙：后脑一排圆圆的小背刺（长在壳上），浅绿身子、深绿斑点"""
    bumps = [E(180, p, 2, (5, 9, 9 + (3 if 20 < p < 70 else 0)), blend=4) for p in (5, 22, 40, 58, 76)]
    if P is None:
        return bumps
    P.fill('#9CC98A')
    for i in range(len(bumps)):
        P.put(P.on(i), '#F0A35C')
    for az, pol, rr in ((-40, 30, 5), (-80, 50, 6), (-120, 30, 5), (-110, 72, 4.5), (-150, 52, 5), (-65, 78, 4)):
        P.put(P.spot(az, pol, rr), '#6FA45E')
    P.put(P.frame(5), '#E3EBC9')
    P.put(P.rim(), '#6FA45E')


def kitty(P=None):
    """小猫：两只圆头三角耳（长在壳上），奶橘色、头顶虎斑纹，粉鼻子"""
    bumps = [C(-48, 28, -2, (14, 3, 22), tilt=-10, blend=6)]
    if P is None:
        return bumps
    P.fill('#F2C79C')
    stripes = P.above(40) * (np.abs(np.sin(P.az * DEG * 7)) < 0.2) * P.soft(P.aaz - 12, 1)
    P.put(stripes, '#D99460')
    P.put(P.on(0), '#E9B583')
    P.put(P.on(0) * P.spot(-48, 28, 6, 1), '#F2A9A9')
    P.put(P.spot(0, 42, 3), '#E38C8C')
    P.put(P.rim(), '#D99460')


def panda(P=None):
    """熊猫：两只圆耳朵（黑），白脸，窗口两个上角是黑眼圈"""
    bumps = [E(-52, 26, 3, (14, 14, 9), blend=6)]
    if P is None:
        return bumps
    P.fill('#E4DCCD')
    P.put(P.on(0), '#2E2B2A')
    P.put(P.spot(-30, 52, 9), '#2E2B2A')
    P.put(P.rim(), '#2E2B2A')


def dog(P=None):
    """小狗：两只耷拉的大耳朵（长在两侧），奶油色，耳朵和头顶一块咖啡色"""
    bumps = [E(-86, 50, 3, (9, 26, 6), roll=-12, blend=6)]
    if P is None:
        return bumps
    P.fill('#EDD9B8')
    P.put(P.on(0), '#9C6B4A')
    P.put(P.spot(0, 18, 16), '#C49A70')
    P.put(P.spot(-36, 50, 3.5), '#EFA9A3')
    P.put(P.rim(), '#9C6B4A')


def bunny(P=None):
    """小兔：两只长耳朵（长在头顶两侧），白色，耳朵里粉色"""
    bumps = [E(-30, 14, 20, (8, 6, 26), tilt=-10, blend=8)]
    if P is None:
        return bumps
    P.fill('#EAD6DC')
    P.put(P.on(0) * P.soft(P.p[:, 2] - 2, 1.5) * P.soft(P.r - 95, 3), '#E7A3B1')
    P.put(P.spot(-38, 52, 3.5), '#E7A3B1')
    P.put(P.rim(), '#D7B8C2')


def tiger(P=None):
    """小老虎：两只圆耳朵，橘色、黑色虎纹，额头「王」"""
    bumps = [E(-54, 27, 2, (12, 12, 7), blend=5)]
    if P is None:
        return bumps
    P.fill('#E9954E')
    P.put(P.on(0) * P.spot(-54, 27, 6), '#F4E3C8')
    stripes = (np.abs(np.sin(P.pol * DEG * 9 + P.aaz * DEG * 1.5)) < 0.2) * P.soft(P.aaz - 62, 2) * P.soft(90 - P.pol, 1)
    P.put(stripes, '#2E2B2A')
    a, pol = P.aaz, P.pol
    wang = ((a < 6) & ((np.abs(pol - 28) < 0.9) | (np.abs(pol - 33) < 0.9) | (np.abs(pol - 38) < 0.9))) | ((a < 0.9) & (np.abs(pol - 33) < 5))
    P.put(wang, '#2E2B2A')
    P.put(P.rim(), '#F4E3C8')


def piggy(P=None):
    """小猪：两只小耳朵、额头一个猪鼻子（都是柔和的鼓包），粉色"""
    bumps = [C(-46, 30, -2, (11, 3, 14), tilt=25, blend=5), E(0, 40, 2, (11, 8, 5), blend=3)]
    if P is None:
        return bumps
    P.fill('#F2BFC1')
    P.put(P.on(0) + P.on(1), '#E9A3A8')
    P.put(P.spot(-3.2, 40, 1.6) * P.soft(P.r - RM - 4, 0.5), '#B86D74')
    P.put(P.rim(), '#E9A3A8')


def penguin(P=None):
    """企鹅：深蓝身子，窗口周围一圈白色脸，小黄嘴"""
    bumps = [C(0, 50, -1, (5, 1, 8), tilt=-60, blend=2)]
    if P is None:
        return bumps
    P.fill('#33405A')
    P.put(P.frame(10) + P.soft(54 - P.pol, 2) * P.soft(P.pol - 38, 2) * P.soft(32 - P.aaz, 3), '#E8E3D8')
    P.put(P.on(0), '#EBA75A')
    P.put(P.spot(-40, 60, 3.5), '#EFA9A3')
    P.put(P.rim(), '#26304A')


def chick(P=None):
    """小鸡：头顶一撮圆呆毛（三个小鼓包），奶黄色，橘色小嘴，腮红"""
    bumps = [E(0, 0, 6, (7, 7, 7), blend=4), E(-12, 8, 4, (5.5, 5.5, 6), blend=4), C(0, 48, -1, (5, 1, 7), tilt=-60, blend=2)]
    if P is None:
        return bumps
    P.fill('#F2D57E')
    P.put(P.on(2), '#E8955A')
    P.put(P.spot(-38, 54, 4), '#F0A7A0')
    P.put(P.rim(), '#E3BE5C')


def fox(P=None):
    """小狐狸：两只大尖耳（长在壳上），橘红色，窗口下面一圈白，耳尖深色"""
    bumps = [C(-44, 24, -2, (15, 2.5, 30), tilt=-8, blend=6)]
    if P is None:
        return bumps
    P.fill('#E07B45')
    P.put(P.on(0) * P.soft(P.p[:, 1] - 108, 2), '#3B2F2C')
    P.put(P.frame(7) * P.soft(P.pol - 70, 2), '#F5EBDD')
    P.put(P.soft(P.pol - 82, 2) * P.soft(P.aaz - 50, 2), '#F5EBDD')
    P.put(P.rim(), '#B85E33')


def unicorn(P=None):
    """独角兽：额头一只金色角（长在壳上），白色，后脑一道彩虹鬃毛"""
    bumps = [C(0, 16, -2, (8, 1.5, 34), tilt=-25, blend=5)]
    if P is None:
        return bumps
    P.fill('#DED6EC')
    P.put(P.on(0), '#E8C766')
    band = P.soft(14 - (180 - P.aaz), 1.5)
    for i, c in enumerate(['#E9A3B2', '#F2C79C', '#F2E39A', '#AEDBB8', '#A9C4E8', '#C7B3E5']):
        P.put(band * P.lat(5 + i * 13, 18 + i * 13, 0.8), c)
    P.put(P.spot(-38, 52, 3.5), '#F1BFC6')
    P.put(P.rim(), '#B9AED6')


def frog(P=None):
    """青蛙：头顶两只大眼睛（鼓包），绿色，眼白眼珠画上去，窗口周围浅绿"""
    bumps = [E(-30, 22, 6, (14, 14, 13), blend=6)]
    if P is None:
        return bumps
    P.fill('#86BE7E')
    eye = P.on(0)
    P.put(eye * P.spot(-30, 32, 9), '#F5F3EF')
    P.put(eye * P.spot(-30, 34, 4.5), '#2B2320')
    P.put(P.frame(7), '#C9E2B8')
    P.put(P.spot(-38, 58, 3.5), '#EFA9A3')
    P.put(P.rim(), '#5E9757')


def bear(P=None):
    """小熊：两只圆耳朵，栗色，耳朵里浅色，窗口下面浅色嘴套"""
    bumps = [E(-54, 27, 3, (14, 14, 8), blend=6)]
    if P is None:
        return bumps
    P.fill('#A87A5A')
    P.put(P.on(0) * P.spot(-54, 27, 7), '#E8C9A9')
    P.put(P.frame(6) * P.soft(P.pol - 75, 2), '#E8C9A9')
    P.put(P.rim(), '#7D573F')


def cloud(P=None):
    """云朵：顶上一团软软的云（几个大鼓包融在一起），上白下天蓝"""
    bumps = [E(0, 0, 8, (30, 30, 16), blend=12), E(-45, 28, 4, (22, 22, 12), blend=12), E(180, 28, 4, (22, 22, 12), blend=12),
             E(-110, 32, 4, (22, 22, 12), blend=12)]
    if P is None:
        return bumps
    P.fill('#B9D6EA')
    P.put(P.soft(P.p[:, 1] - 55, 6), '#E9EEF4')
    P.put(P.spot(-36, 52, 3.5), '#F1BFC6')
    P.put(P.rim(), '#9CC1DD')


def afro(P=None):
    """彩虹：一圈一圈柔和的彩虹色带（形状就是光滑的圆壳）"""
    bumps = []
    if P is None:
        return bumps
    cols = ['#E9A3B2', '#F2C79C', '#F2E39A', '#AEDBB8', '#A9C4E8', '#C7B3E5']
    P.fill(cols[-1])
    for i, c in enumerate(cols):
        P.put(P.lat(i * 16 - 5, i * 16 + 11, 1.2), c)
    P.put(P.rim(), '#C7B3E5')


DESIGNS = [
    ('职业', 'chef', '小厨师', chef), ('职业', 'astronaut', '小宇航员', astronaut), ('职业', 'firefighter', '小消防员', firefighter),
    ('职业', 'police', '小警察', police), ('职业', 'nurse', '小护士', nurse), ('职业', 'pilot', '小飞行员', pilot),
    ('职业', 'wizard', '小魔法师', wizard), ('职业', 'pirate', '小海盗', pirate), ('职业', 'detective', '小侦探', detective),
    ('职业', 'farmer', '小农夫', farmer), ('职业', 'painter', '小画家', painter), ('职业', 'builder', '小建筑工', builder),
    ('动物', 'dino', '小恐龙', dino), ('动物', 'kitty', '小猫', kitty), ('动物', 'panda', '熊猫', panda), ('动物', 'dog', '小狗', dog),
    ('动物', 'bunny', '小兔', bunny), ('动物', 'tiger', '小老虎', tiger), ('动物', 'piggy', '小猪', piggy), ('动物', 'penguin', '企鹅', penguin),
    ('动物', 'chick', '小鸡', chick), ('动物', 'fox', '小狐狸', fox), ('动物', 'unicorn', '独角兽', unicorn), ('动物', 'frog', '青蛙', frog),
    ('动物', 'bear', '小熊', bear), ('其他', 'cloud', '云朵', cloud), ('其他', 'afro', '彩虹', afro),
]


# ---------- 输出 ----------
def write_stl(path, v, t):
    p = v[t]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(t), dtype=[('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])
    rec['n'], rec['v'] = n, p
    with open(path, 'wb') as f:
        f.write(b'Eve helmet'.ljust(80, b' '))
        f.write(struct.pack('<I', len(t)))
        f.write(rec.tobytes())


def make(fn):
    bumps = fn()
    body, n_bodies = build_mesh(bumps + [b.mirrored() for b in bumps])
    body = body.simplify(0.03)
    mesh = body.to_mesh()
    v = np.asarray(mesh.vert_properties)[:, :3].astype(np.float64)
    t = np.asarray(mesh.tri_verts).astype(np.int64)
    P = Paint(v, bumps)
    fn(P)
    return body, n_bodies, v, t, P.col


def main(keys=None):
    OUT.mkdir(parents=True, exist_ok=True)
    WEB.mkdir(parents=True, exist_ok=True)
    if not keys:
        for old in OUT.glob('头盔-*.stl'):
            old.unlink()
    idx_path = WEB / 'index.json'
    index = {x['key']: x for x in json.loads(idx_path.read_text(encoding='utf-8'))} if keys and idx_path.exists() else {}
    for grp, key, name, fn in DESIGNS:
        if keys and key not in keys:
            continue
        body, n_bodies, v, t, col = make(fn)
        bb = body.bounding_box()
        grams = body.volume() / 1000 * 1.15
        write_stl(OUT / f'头盔-{name}.stl', v.astype(np.float32), t)
        rgb = np.round(np.clip(col, 0, 1) * 255).astype(np.uint8)
        (WEB / f'{key}.json').write_text(json.dumps({
            'v': base64.b64encode(np.round(v / 0.02).astype('<i2').tobytes()).decode(),
            't': base64.b64encode(t.astype('<u4').tobytes()).decode(),
            'c': base64.b64encode(rgb.tobytes()).decode()}), encoding='utf-8')
        print(f'{name:5s} 实体 {n_bodies} 块  约 {grams:.0f} g  外形 {bb[3] - bb[0]:.0f}×{bb[4] - bb[1]:.0f}×{bb[5] - bb[2]:.0f} mm  三角形 {len(t)}', flush=True)
        index[key] = {'group': grp, 'key': key, 'name': name, 'grams': round(grams), 'bodies': n_bodies,
                      'size': [round(bb[3] - bb[0]), round(bb[4] - bb[1]), round(bb[5] - bb[2])],
                      'top': round(bb[4]), 'half_w': round(max(-bb[0], bb[3]))}
    order = [k for _, k, _, _ in DESIGNS if k in index]
    idx_path.write_text(json.dumps([index[k] for k in order], ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    main(sys.argv[1:] or None)
