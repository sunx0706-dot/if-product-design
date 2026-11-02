"""多色 3D 打印的共用小工具（头盔 tools/helmet_models.py、挂坠外壳 tools/pendant_skins.py 都用）。

思路：形状用一个距离场 d（负 = 实体里面），颜色用一层层「图层」（每层一个 0–1 的区域 + 一个颜色）。
在同一张网格上把每种颜色的区域算出来（上面的图层盖住下面的），每种颜色单独出一块实体：
    这种颜色的实体 = 形状 ∩ {这种颜色的权重 > 0.5}
相邻两种颜色的权重加起来是 1，所以两块正好在 0.5 那里贴在一起、不重叠也不留缝。
输出：
  - 一个 3MF（每种颜色一个零件，带颜色；拓竹、Prusa、Orca 切片软件打开就是多色，给每个零件选对应的耗材就能打）；
  - 一个整块的 STL（只打一种颜色时用）；
  - 网页预览用的数据（每个顶点的颜色）。
"""
import base64
import json
import struct
import zipfile

import manifold3d as M
import numpy as np
from skimage.measure import marching_cubes


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def hexrgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])


class Layers:
    """一层层上色：fill 是底色，put(区域, 颜色) 盖在上面（区域是 0–1，边上软过渡）"""

    def __init__(self, n):
        self.n = n
        self.base = None
        self.layers = []

    def fill(self, h):
        self.base = h.upper()

    def put(self, mask, h):
        m = np.clip(np.broadcast_to(np.asarray(mask, float), (self.n,)), 0, 1)
        if m.max() > 0:
            self.layers.append((m, h.upper()))

    def weights(self):
        """每种颜色在每个点占多少（加起来是 1）"""
        w = {self.base: np.ones(self.n)}
        for m, h in self.layers:
            for k in w:
                w[k] = w[k] * (1 - m)
            w[h] = w.get(h, np.zeros(self.n)) + m
        return w

    def colors(self):
        out = np.zeros((self.n, 3))
        for h, w in self.weights().items():
            out += w[:, None] * hexrgb(h)
        return out


def from_volume(vol, origin, H):
    """网格上的距离场（负 = 里面）→ 一个实体（manifold）"""
    vol = np.pad(vol.astype(np.float32), 1, constant_values=10.0)
    if vol.min() >= 0:
        return None
    v, f, _, _ = marching_cubes(vol, 0.0, spacing=(H, H, H))
    v = v - H + np.asarray(origin, float)
    mk = lambda tri: M.Manifold(M.Mesh(vert_properties=v.astype(np.float32), tri_verts=tri.astype(np.uint32).copy()))
    m = mk(f)
    if m.is_empty() or m.volume() < 0:
        m = mk(f[:, ::-1])
    return m


def keep(m, min_vol=2.0):
    """去掉布尔运算 / 网格化留下的碎渣"""
    if m is None or m.is_empty():
        return None
    bodies = [b for b in m.decompose() if b.volume() > min_vol]
    if not bodies:
        return None
    return M.Manifold.batch_boolean(bodies, M.OpType.Add) if len(bodies) > 1 else bodies[0]


def mesh_arrays(m):
    mesh = m.to_mesh()
    return np.asarray(mesh.vert_properties)[:, :3].astype(np.float64), np.asarray(mesh.tri_verts).astype(np.int64)


def write_stl(path, m):
    v, t = mesh_arrays(m)
    p = v[t].astype(np.float32)
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(t), dtype=[('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])
    rec['n'], rec['v'] = n, p
    with open(path, 'wb') as f:
        f.write(b'Eve multicolor part'.ljust(80, b' '))
        f.write(struct.pack('<I', len(t)))
        f.write(rec.tobytes())


def write_3mf(path, parts, title, names=None):
    """多色 3MF：每种颜色一个网格对象（带颜色），再用一个「组合」对象把它们拼成一个零件。
    parts：[(颜色 #RRGGBB, manifold)]；names：每块的名字（切片软件里看得到）"""
    names = names or [f'颜色{i + 1} {c}' for i, (c, _) in enumerate(parts)]
    mats = ''.join(f'<base name="{n}" displaycolor="{c}FF"/>' for n, (c, _) in zip(names, parts))
    objs = []
    for i, ((c, m), n) in enumerate(zip(parts, names)):
        v, t = mesh_arrays(m)
        vs = ''.join(f'<vertex x="{x:.4f}" y="{z:.4f}" z="{y:.4f}"/>' for x, y, z in v)      # 3MF 里 z 朝上：把我们的 y（朝上）换到 z
        ts = ''.join(f'<triangle v1="{a}" v2="{c_}" v3="{b}"/>' for a, b, c_ in t)            # 换轴后翻一下顺序，法线还朝外
        objs.append(f'<object id="{i + 2}" name="{n}" type="model" pid="1" pindex="{i}"><mesh><vertices>{vs}</vertices><triangles>{ts}</triangles></mesh></object>')
    comps = ''.join(f'<component objectid="{i + 2}"/>' for i in range(len(parts)))
    nid = len(parts) + 2
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n'
             '<model unit="millimeter" xml:lang="zh-CN" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
             f'<metadata name="Title">{title}</metadata><resources><basematerials id="1">{mats}</basematerials>'
             f'{"".join(objs)}<object id="{nid}" name="{title}" type="model"><components>{comps}</components></object></resources>'
             f'<build><item objectid="{nid}"/></build></model>')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        z.writestr('_rels/.rels', '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr('3D/3dmodel.model', model)


def preview(path, parts, scale=0.02):
    """网页预览：所有颜色块拼成一个网格，每个顶点带颜色。顶点 int16（× scale mm），三角形 uint32，颜色 uint8"""
    vs, ts, cs, off = [], [], [], 0
    for c, m in parts:
        v, t = mesh_arrays(m)
        vs.append(v)
        ts.append(t + off)
        cs.append(np.tile(np.round(hexrgb(c) * 255).astype(np.uint8), (len(v), 1)))
        off += len(v)
    v, t, c = np.concatenate(vs), np.concatenate(ts), np.concatenate(cs)
    path.write_text(json.dumps({
        's': scale,
        'v': base64.b64encode(np.round(v / scale).astype('<i2').tobytes()).decode(),
        't': base64.b64encode(t.astype('<u4').tobytes()).decode(),
        'c': base64.b64encode(c.tobytes()).decode()}), encoding='utf-8')


def preview_colored(path, m, color_fn, scale=0.02):
    """网页预览（更小）：整块网格 + 每个顶点的颜色（color_fn(顶点) → 0–1 的 RGB）"""
    v, t = mesh_arrays(m)
    c = np.round(np.clip(color_fn(v), 0, 1) * 255).astype(np.uint8)
    path.write_text(json.dumps({
        's': scale,
        'v': base64.b64encode(np.round(v / scale).astype('<i2').tobytes()).decode(),
        't': base64.b64encode(t.astype('<u4').tobytes()).decode(),
        'c': base64.b64encode(c.tobytes()).decode()}), encoding='utf-8')
