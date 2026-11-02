"""户外版挂坠的可换外壳（2026-11 第二版）：和家庭版 23 款头盔一一对应（同一个角色、同一套配色），多色 3D 打印。

2026-11：整圈侧边都包住，只留背面（伊芙的脸、光圈、麦克风孔、背面不盖）；底座充电槽跟着加大，带着外壳直接放上去充电。
和头盔一样的做法：一个光滑的整体，耳朵、角、帽顶只是从外圈「长出来」的柔和鼓包，
角色靠配色（tools/multicolor.py：每种颜色一块，拼成一个多色 3MF）。
  - 黑色圆顶（伊芙的脸）、23 颗状态灯那一圈光圈（Ø28.1–Ø32）、两个麦克风孔都不盖（壳的前沿从 Ø34 开始）；
  - 侧边一直包到背面那一圈边上，背面（后盖、无线充）露着；
  - 侧边开好孔：底部 USB-C 口（11.6×5.6 跑道形）、USB-C 两边各 3 条出声孔、左右两组挂绳孔（和机身的孔对上）；
  - 侧面最下沿一圈往里凸 0.25 mm 的卡圈，卡进机身侧面的浅槽（tools/pendant_case.py 的 SKIN_GROOVE），按上去「咔」一声。

  python3 tools/pendant_skins.py            → model/pendant_skins/挂坠外壳-*.3mf、static-html/pendant3d/*.json（预览）
  python3 tools/pendant_skins.py chick fox  → 只做这几款
"""
import json
import math
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import multicolor as MC  # noqa: E402
from multicolor import smin  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'model' / 'pendant_skins'
WEB = ROOT / 'static-html' / 'pendant3d'

# 和 tools/pendant_case.py 对上的尺寸（mm）：挂坠正面朝 +z，上 = +y
R_OUT = 20.0            # 机身外径 Ø40
Z_FRONT = 9.95          # 机身前沿（光圈顶面）离背面的高度
LIP_IN = 17.0           # 壳前沿内径 Ø34
FIT = 0.1
WALL = 0.8
LIP_T = 0.6
BAND = 3.0
BEAD, BEAD_H = 0.25, 0.5
NOTCH_W = 12.6
RO = R_OUT + FIT + WALL                 # 外圈半径 20.9
Z0, Z1 = 0.0, Z_FRONT + FIT + LIP_T             # 壳从背面那一圈边（0）一直到前沿上面（10.65）
Z_BEAD = Z_FRONT - BAND                          # 卡圈的位置（和机身上的浅槽对上）
# 机身侧面的孔（tools/pendant_case.py）
USB_ZC, USB_W, USB_H = 7.6 - 3.26 / 2, 11.6, 5.6
SPK_Z, SPK_DEG = 1.1 + 1.6, [-90 + s * (21 + 4.5 * k) for s in (-1, 1) for k in range(3)]
LANYARD = [(25.0, 18.6), (155.0, 18.6)]
LANYARD_Z, LANYARD_R = 5.0, 0.75
H = 0.14
BOX = (-34, 0.3, -27, 34, Z0 - 0.6, 15)          # 只算左半边
DEG = math.pi / 180


class Bump:
    """外圈上长出来的鼓包。th：在圆周上的位置（度，0 = 正上方，往左为负）；out：中心离圆心多远；
    size：椭球的（沿圆周、厚度、往外）半轴，或圆锥的（底半径、顶半径、高，往外长）"""

    def __init__(self, kind, th, out, size, z=None, tilt=0.0, blend=1.2):
        self.kind, self.size, self.blend = kind, size, blend
        a = th * DEG
        rad = np.array([math.sin(a), math.cos(a), 0.0])
        tan = np.array([math.cos(a), -math.sin(a), 0.0])
        nz = np.array([0.0, 0.0, 1.0])
        c, s = math.cos(tilt * DEG), math.sin(tilt * DEG)       # tilt：往脸前面翘
        rad, nz = rad * c + nz * s, -rad * s + nz * c
        self.R = np.column_stack([tan, nz, rad])
        self.c = np.array([out * math.sin(a), out * math.cos(a), Z1 - 2.0 if z is None else z])
        self.th = th

    def mirrored(self):
        b = Bump.__new__(Bump)
        b.kind, b.size, b.blend, b.th = self.kind, self.size, self.blend, -self.th
        Mx = np.diag([-1.0, 1.0, 1.0])
        b.R, b.c = Mx @ self.R @ Mx, self.c * np.array([-1, 1, 1])
        return b

    def sdf(self, p):
        q = (p - self.c) @ self.R
        if self.kind == 'ell':
            s = np.array(self.size, float)
            k0 = np.linalg.norm(q / s, axis=-1)
            k1 = np.linalg.norm(q / (s * s), axis=-1)
            return k0 * (k0 - 1) / np.maximum(k1, 1e-9)
        r1, r2, h = self.size
        qx = np.hypot(q[..., 0], q[..., 1])
        qy = q[..., 2]
        b = (r1 - r2) / h
        a = math.sqrt(max(1 - b * b, 1e-9))
        k = -b * qx + a * qy
        return np.where(k < 0, np.hypot(qx, qy) - r1, np.where(k > a * h, np.hypot(qx, qy - h) - r2, qx * a + qy * b - r1))


def rbox(rho, z, r0, r1, z0, z1, rr):
    """（离轴距离, 高度）截面上的圆角矩形"""
    cr, hr, cz, hz = (r0 + r1) / 2, (r1 - r0) / 2, (z0 + z1) / 2, (z1 - z0) / 2
    qx, qz = np.abs(rho - cr) - hr + rr, np.abs(z - cz) - hz + rr
    return np.hypot(np.maximum(qx, 0), np.maximum(qz, 0)) + np.minimum(np.maximum(qx, qz), 0) - rr


def field(bumps, P):
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    rho = np.hypot(x, y)
    d = rbox(rho, z, LIP_IN, RO, Z0, Z1, 0.5)                          # 一圈圆角的环
    for b in bumps:
        d = smin(d, b.sdf(P), b.blend)
    body = np.maximum(rho - (R_OUT + FIT), z - (Z_FRONT + FIT))        # 机身（套进去的地方）
    bead = np.maximum(np.maximum(rho - (R_OUT + FIT), (R_OUT - BEAD) - rho), np.maximum(Z_BEAD - z, z - (Z_BEAD + BEAD_H)))
    d = np.maximum(d, -body)
    d = np.minimum(d, bead)                                            # 卡圈
    d = np.maximum(d, LIP_IN - rho)                                    # 脸、光圈、麦克风孔都不盖
    d = np.maximum(d, Z0 - z)                                          # 背面不盖
    holes = []
    usb = np.hypot(np.maximum(np.abs(x) - (USB_W - USB_H) / 2 - 0.2, 0), z - USB_ZC) - (USB_H / 2 + 0.2)
    holes.append(np.maximum(usb, y + 15.0))                            # 底部 USB-C 口（比机身的孔大 0.2）
    ang = np.arctan2(y, x)
    for deg in SPK_DEG:                                                # 出声孔
        dl = ang - deg * DEG
        t = rho * np.sin(dl)
        holes.append(np.maximum(np.maximum(np.abs(t) - 0.55, np.abs(z - SPK_Z) - 1.35), -np.cos(dl)))
    for deg, rc in LANYARD:                                            # 挂绳孔：和机身里那条直隧道同一条线
        a = deg * DEG
        cx, cy = rc * math.cos(a), rc * math.sin(a)
        tx, ty = -math.sin(a), math.cos(a)
        px, py, pz = x - cx, y - cy, z - LANYARD_Z
        along = px * tx + py * ty
        holes.append(np.sqrt(np.maximum((px - along * tx) ** 2 + (py - along * ty) ** 2 + pz ** 2, 0)) - LANYARD_R)
    for h in holes:
        d = np.maximum(d, -h)
    return d


class Paint(MC.Layers):
    """每个点：th（离正上方多少度，左右对称取绝对值）、rho（离圆心）、z、front（在正面那一圈上）、在哪个鼓包上"""

    def __init__(self, v, bumps):
        super().__init__(len(v))
        self.p = v
        self.rho = np.hypot(v[:, 0], v[:, 1])
        self.th = np.degrees(np.abs(np.arctan2(v[:, 0], v[:, 1])))
        self.z = v[:, 2]
        self.bd = [np.minimum(b.sdf(v), b.mirrored().sdf(v)) for b in bumps]

    @staticmethod
    def soft(x, w=0.3):
        return np.clip(0.5 + x / w, 0, 1)

    def on(self, i):
        return self.soft(-self.bd[i] + 0.25, 0.25) * self.soft(self.rho - RO + 0.2, 0.25)

    def arc(self, t0, t1):
        """圆周上 t0–t1 度这一段（0 = 正上方，180 = 正下方）"""
        return self.soft(np.minimum(self.th - t0, t1 - self.th), 1.5) * self.soft(RO + 0.5 - self.rho, 0.3)

    def dot(self, th, rho, r):
        a = th * DEG
        c = np.array([rho * math.sin(a), rho * math.cos(a)])
        d1 = np.hypot(self.p[:, 0] - c[0], self.p[:, 1] - c[1])
        d2 = np.hypot(self.p[:, 0] + c[0], self.p[:, 1] - c[1])
        return self.soft(r - np.minimum(d1, d2), 0.25)

    def outer(self, w=0.6):
        """外圈侧面最外那一道（像头盔的卷边）"""
        return self.soft(self.rho - (RO - w), 0.25) * self.soft(Z1 - 0.3 - self.z, 0.3)


E = lambda th, out, size, **k: Bump('ell', th, out, size, **k)
C = lambda th, out, size, **k: Bump('cone', th, out, size, **k)


# ---------- 23 款（和 tools/helmet_models.py 一一对应，同一套颜色） ----------
def chef(P=None):
    b = [E(0, RO + 1.5, (8.5, 1.9, 5.5), blend=1.6), E(-26, RO + 0.6, (5, 1.8, 4), blend=1.4)]
    if P is None:
        return b
    P.fill('#E6D9C3'); P.put(P.on(0) + P.on(1), '#EFE6D6'); P.put(P.outer(), '#E06A55')


def astronaut(P=None):
    b = [E(-90, RO + 0.6, (3.6, 1.9, 2.6), blend=1.0)]
    if P is None:
        return b
    P.fill('#C5D0DC'); P.put(P.on(0), '#F08A4B'); P.put(P.dot(-90, RO + 2.2, 1.4), '#3E4A61'); P.put(P.dot(0, 18.9, 1.1), '#F08A4B')
    P.put(P.outer(), '#3E4A61')


def firefighter(P=None):
    b = [E(0, RO + 0.4, (2.2, 1.9, 3.4), blend=1.0)]
    if P is None:
        return b
    P.fill('#C8463A'); P.put(P.on(0), '#2E2A2B'); P.put(P.arc(120, 180), '#F2C94C'); P.put(P.outer(), '#2E2A2B')


def police(P=None):
    if P is None:
        return []
    P.fill('#8FA8C8'); P.put(P.arc(0, 75), '#2C3E66'); P.put(P.dot(0, 18.9, 1.3), '#E3B341'); P.put(P.outer(), '#2C3E66')


def nurse(P=None):
    if P is None:
        return []
    P.fill('#EFD3D6')
    x, y = np.abs(P.p[:, 0]), P.p[:, 1] - 18.9
    cross = ((x < 0.45) & (np.abs(y) < 1.4)) | ((x < 1.4) & (np.abs(y) < 0.45))
    P.put(cross, '#D9473F'); P.put(P.outer(), '#D99AA6')


def pilot(P=None):
    b = [E(-28, RO + 0.8, (3.2, 2.1, 3.2), blend=0.9)]
    if P is None:
        return b
    P.fill('#9C6B4A'); P.put(P.on(0), '#C7A07A'); P.put(P.on(0) * P.dot(-28, RO + 1.3, 1.8) * P.soft(P.z - Z1 + 0.2, 0.3), '#F0B44C')
    P.put(P.outer(), '#5E3F2C')


def wizard(P=None):
    b = [C(0, RO - 2.5, (5.5, 0.9, 13), blend=1.5)]
    if P is None:
        return b
    P.fill('#5B4A8B'); P.put(P.on(0) * P.soft(P.rho - 27, 0.4), '#6C59A3')
    for th, r in ((-60, 0.9), (-120, 0.9), (-170, 0.8), (0, 0.0)):
        if r:
            P.put(P.dot(th, 18.9, r), '#E8C766')
    P.put(P.dot(0, RO + 6, 1.2), '#E8C766'); P.put(P.outer(), '#3F3363')


def pirate(P=None):
    if P is None:
        return []
    P.fill('#D9C4A3'); top = P.arc(0, 100); P.put(top, '#C64A3E')
    for th in (-15, -45, -75):
        P.put(top * P.dot(th, 18.9, 0.7), '#F5EFE6')
    P.put(P.outer(), '#2B2320')


def detective(P=None):
    b = [E(0, RO + 0.2, (1.4, 1.4, 1.4), blend=0.6)]
    if P is None:
        return b
    P.fill('#B48A62')
    lines = (np.abs(np.sin(P.th * DEG * 18)) < 0.18) | (np.abs(np.sin(P.rho * 2.2)) < 0.18)
    P.put(lines * 0.8 + P.on(0), '#7A5A3F'); P.put(P.outer(), '#6A4C35')


def builder(P=None):
    b = [E(0, RO + 0.3, (2.6, 1.9, 2.8), blend=1.0)]
    if P is None:
        return b
    P.fill('#EDBB3E'); P.put(P.on(0), '#D9A12C'); P.put(P.arc(125, 180) * P.soft(np.abs(P.rho - 19) - 0.0, 0.3) * 0 + P.arc(125, 180), '#F3F1EA')
    P.put(P.outer(), '#4A4F59')


def dino(P=None):
    b = [C(t, RO - 0.8, (2.0, 0.5, 3.6), blend=0.8) for t in (0, -24)]
    if P is None:
        return b
    P.fill('#9CC98A'); P.put(P.on(0) + P.on(1), '#F0A35C')
    for th in (-55, -100, -140):
        P.put(P.dot(th, 18.9, 0.9), '#6FA45E')
    P.put(P.outer(), '#6FA45E')


def kitty(P=None):
    b = [C(-36, RO - 1.2, (4.4, 0.9, 8.0), blend=1.0)]
    if P is None:
        return b
    P.fill('#F2C79C'); P.put(P.on(0) * P.dot(-36, RO + 1.8, 1.4) * P.soft(P.z - Z1 + 0.25, 0.3), '#EBA0A0')
    P.put((np.abs(np.sin(P.th * DEG * 14)) < 0.2) * P.arc(15, 70), '#D99460'); P.put(P.outer(), '#D99460')


def panda(P=None):
    b = [E(-40, RO + 1.0, (3.6, 1.9, 3.6), blend=1.0)]
    if P is None:
        return b
    P.fill('#E4DCCD'); P.put(P.on(0), '#2E2B2A'); P.put(P.outer(), '#2E2B2A')


def dog(P=None):
    b = [E(-72, RO + 0.2, (2.6, 1.8, 6.0), tilt=0, blend=1.0)]
    if P is None:
        return b
    P.fill('#EDD9B8'); P.put(P.on(0), '#9C6B4A'); P.put(P.arc(0, 22), '#C49A70'); P.put(P.outer(), '#9C6B4A')


def tiger(P=None):
    b = [E(-40, RO + 0.8, (3.2, 1.9, 3.2), blend=1.0)]
    if P is None:
        return b
    P.fill('#E9954E'); P.put(P.on(0) * P.dot(-40, RO + 1.3, 1.6) * P.soft(P.z - Z1 + 0.25, 0.3), '#F4E3C8')
    P.put((np.abs(np.sin(P.th * DEG * 10)) < 0.16) * P.arc(30, 170), '#2E2B2A'); P.put(P.outer(), '#F4E3C8')


def piggy(P=None):
    b = [C(-34, RO - 1.0, (3.0, 0.8, 4.0), tilt=20, blend=0.9)]
    if P is None:
        return b
    P.fill('#F2BFC1'); P.put(P.on(0), '#E9A3A8'); P.put(P.outer(), '#E9A3A8')


def penguin(P=None):
    b = [E(-100, RO + 0.2, (4.0, 1.6, 2.2), blend=1.0)]
    if P is None:
        return b
    P.fill('#33405A'); P.put(P.arc(110, 180), '#E8E3D8'); P.put(P.dot(0, 18.9, 1.0), '#EBA75A'); P.put(P.outer(), '#26304A')


def chick(P=None):
    b = [E(0, RO + 1.4, (1.8, 1.8, 2.2), blend=0.8), E(-9, RO + 0.6, (1.4, 1.5, 1.8), blend=0.8)]
    if P is None:
        return b
    P.fill('#F2D57E'); P.put(P.dot(-110, 18.9, 1.1), '#F0A7A0'); P.put(P.dot(0, 18.9, 0.9), '#E8955A'); P.put(P.outer(), '#E3BE5C')


def fox(P=None):
    b = [C(-32, RO - 1.5, (4.2, 0.7, 9.0), blend=1.0)]
    if P is None:
        return b
    P.fill('#E07B45'); P.put(P.on(0) * P.soft(P.rho - 27.5, 0.4), '#3B2F2C'); P.put(P.arc(120, 180), '#F5EBDD'); P.put(P.outer(), '#B85E33')


def unicorn(P=None):
    b = [C(0, RO - 1.0, (2.4, 0.5, 9.0), blend=0.9)]
    if P is None:
        return b
    P.fill('#DED6EC'); P.put(P.on(0), '#E8C766')
    for i, th in enumerate((-25, -45, -65, -85)):
        P.put(P.arc(abs(th) - 8, abs(th) + 8) * (1 if True else 0), '#E9A3B2' if i % 2 == 0 else '#9DB8E3')
    P.put(P.outer(), '#9DB8E3')


def frog(P=None):
    b = [E(-28, RO + 1.4, (3.8, 2.4, 3.8), blend=1.0)]
    if P is None:
        return b
    P.fill('#86BE7E'); top = P.soft(P.z - Z1 + 0.1, 0.3) * P.on(0)
    P.put(top * P.dot(-28, RO + 1.8, 2.2), '#F5F3EF'); P.put(top * P.dot(-28, RO + 2.0, 1.0), '#2B2320'); P.put(P.outer(), '#5E9757')


def bear(P=None):
    b = [E(-42, RO + 1.0, (3.6, 1.9, 3.6), blend=1.0)]
    if P is None:
        return b
    P.fill('#A87A5A'); P.put(P.on(0) * P.dot(-42, RO + 1.4, 1.7) * P.soft(P.z - Z1 + 0.25, 0.3), '#E8C9A9'); P.put(P.outer(), '#7D573F')


def cloud(P=None):
    b = [E(0, RO + 1.6, (5.5, 1.9, 4.2), blend=1.6), E(-22, RO + 1.0, (4.2, 1.9, 3.6), blend=1.6), E(-44, RO + 0.2, (3.6, 1.9, 3.0), blend=1.6)]
    if P is None:
        return b
    P.fill('#B9D6EA'); P.put(P.on(0) + P.on(1) + P.on(2), '#E9EEF4'); P.put(P.dot(-110, 18.9, 1.1), '#F1BFC6'); P.put(P.outer(), '#9CC1DD')


DESIGNS = [
    ('职业', 'chef', '小厨师', chef), ('职业', 'astronaut', '小宇航员', astronaut), ('职业', 'firefighter', '小消防员', firefighter),
    ('职业', 'police', '小警察', police), ('职业', 'nurse', '小护士', nurse), ('职业', 'pilot', '小飞行员', pilot),
    ('职业', 'wizard', '小魔法师', wizard), ('职业', 'pirate', '小海盗', pirate), ('职业', 'detective', '小侦探', detective),
    ('职业', 'builder', '小建筑工', builder),
    ('动物', 'dino', '小恐龙', dino), ('动物', 'kitty', '小猫', kitty), ('动物', 'panda', '熊猫', panda), ('动物', 'dog', '小狗', dog),
    ('动物', 'tiger', '小老虎', tiger), ('动物', 'piggy', '小猪', piggy), ('动物', 'penguin', '企鹅', penguin),
    ('动物', 'chick', '小鸡', chick), ('动物', 'fox', '小狐狸', fox), ('动物', 'unicorn', '独角兽', unicorn), ('动物', 'frog', '青蛙', frog),
    ('动物', 'bear', '小熊', bear), ('其他', 'cloud', '云朵', cloud),
]


def build(fn):
    bumps = fn()
    allb = bumps + [b.mirrored() for b in bumps]
    x0, x1, y0, y1, z0, z1 = BOX
    xs, ys, zs = np.arange(x0, x1 + H, H), np.arange(y0, y1 + H, H), np.arange(z0, z1 + H, H)
    ds, ws = [], {}
    for i in range(0, len(xs), 30):
        X, Y, Z = np.meshgrid(xs[i:i + 30], ys, zs, indexing='ij')
        P = np.stack([X, Y, Z], axis=-1)
        d = field(allb, P)
        paint = Paint(P.reshape(-1, 3), bumps)
        fn(paint)
        w = paint.weights()
        for k in set(ws) | set(w):
            ws.setdefault(k, [np.zeros(x.shape) for x in ds])
            ws[k].append(w[k].reshape(d.shape) if k in w else np.zeros(d.shape))
        ds.append(d)
    d = np.concatenate(ds, axis=0)
    origin = (xs[0], ys[0], zs[0])

    def finish(m):
        if m is None:
            return None
        half = m.trim_by_plane([-1, 0, 0], 0)
        return MC.keep(half + half.mirror([1, 0, 0]), 0.05)
    whole = finish(MC.from_volume(d, origin, H))
    parts = []
    for c, wl in ws.items():
        m = finish(MC.from_volume(np.maximum(d, 0.5 - np.concatenate(wl, axis=0)), origin, H))
        if m is not None and m.volume() > 0.3:
            parts.append((c, m.simplify(0.01)))
    parts.sort(key=lambda cm: -cm[1].volume())
    return whole.simplify(0.008), len(whole.decompose()), parts


def main(keys=None):
    OUT.mkdir(parents=True, exist_ok=True)
    WEB.mkdir(parents=True, exist_ok=True)
    if not keys:
        for old in list(OUT.glob('挂坠外壳-*')) + list(WEB.glob('*.json')):
            old.unlink()
    idx_path = WEB / 'index.json'
    index = {x['key']: x for x in json.loads(idx_path.read_text(encoding='utf-8'))} if keys and idx_path.exists() else {}
    for grp, key, name, fn in DESIGNS:
        if keys and key not in keys:
            continue
        whole, bodies, parts = build(fn)
        bb = whole.bounding_box()
        MC.write_3mf(OUT / f'挂坠外壳-{name}.3mf', parts, f'伊芙挂坠外壳 {name}')
        MC.preview(WEB / f'{key}.json', [(c, m.simplify(0.03)) for c, m in parts], scale=0.002)   # 按颜色块拼（平面上的小图案也清楚）；预览精度低一点，文件小
        cols = [c for c, _ in parts]
        grams = whole.volume() / 1000 * 1.15
        print(f'{name:5s} 实体 {bodies} 块  {len(cols)} 色  约 {grams:.1f} g  外形 {bb[3] - bb[0]:.1f}×{bb[4] - bb[1]:.1f} mm', flush=True)
        index[key] = {'group': grp, 'key': key, 'name': name, 'grams': round(grams, 1), 'bodies': bodies, 'colors': cols,
                      'size': [round(bb[3] - bb[0], 1), round(bb[4] - bb[1], 1)]}
    order = [k for _, k, _, _ in DESIGNS if k in index]
    idx_path.write_text(json.dumps([index[k] for k in order], ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    main(sys.argv[1:] or None)
