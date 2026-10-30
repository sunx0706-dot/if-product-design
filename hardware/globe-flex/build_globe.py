"""IF 球面灯珠软板（Globe Flex v0.1）：用脚本生成 KiCad 电路板（2 层柔性板，一片 610 颗，整球 3 片一样的）。

外形和灯珠位置见 geometry.py。电路：
  正面（F.Cu）：灯珠、数据线、每圈灯珠外侧的 5V 电源轨
  背面（B.Cu）：整片地；竖脊中间有 3 条竖线：5V 主干（x = 0）、A 路数据（x = -0.85）、跳线通道（x = +0.85）；
                B 路数据从尾巴上来走 x = -2.5
每条带（2 圈）的走法，保证线不交叉：
  上圈从竖脊左边开始往左走到头 → 拐到下圈 → 下圈从左到右一口气走完 → 拐回上圈右头 → 往左走回竖脊右边。
  上圈（往左走）：5V 脚朝球顶一侧，地脚朝两圈中间；下圈（往右走）：5V 朝赤道一侧，地也朝中间 → 中间一排地过孔，5V 轨在带的两边。
带和带之间：在竖脊上打孔下到背面跳线通道，走到下一条带再上来。
A 路：尾巴 → 背面一直上到最上面一条带 → 往下一条一条走到第 9 条（第 1–18 圈，322 颗）。
B 路：尾巴 → 最下面一条带（第 27 圈，单圈）→ 往上走到第 10 条（第 19–27 圈，288 颗）。
尾巴末端是 6 根金手指（5V、5V、地、地、A、B），插到球里转接板的 FPC 插座上。

用法：python3 build_globe.py → freerouting 不需要（全部由脚本走线）→ python3 finish_globe.py
"""
import importlib.util
import math
import pathlib

import pcbnew
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

import geometry as G

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('eye', HERE.parent / 'eye-test-board' / 'build_board.py')
eye = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(eye)
Builder, V, MM = eye.Builder, eye.V, eye.MM

SPINE_W = 7.0
TAIL_Y = 192.0             # 尾巴末端（从球面第 27 圈往下约 55 mm，够得着球里主板边上的插座）
LANE_A, LANE_HOP, LANE_B = -0.8, 0.85, -2.5
RAIL = 1.6                 # 5V 轨、地过孔离这一圈中线的距离
A_BANDS = range(8, -1, -1) # A 路：第 8 条带往上到第 0 条（第 18 圈 → 第 1 圈）
B_BANDS = range(13, 8, -1) # B 路：第 13 条（第 27 圈）往上到第 9 条


def add(p, v, k):
    return (p[0] + v[0] * k, p[1] + v[1] * k)


def unit(a, b):
    d = math.hypot(b[0] - a[0], b[1] - a[1])
    return ((b[0] - a[0]) / d, (b[1] - a[1]) / d)


class Globe:
    def __init__(self):
        self.B = Builder()
        self.B.b.SetCopperLayerCount(2)
        ds = self.B.b.GetDesignSettings()
        ds.SetCopperLayerCount(2)
        ds.m_TrackMinWidth = MM(0.1)
        ds.m_ViasMinSize = MM(0.5)
        ds.m_MinThroughDrill = MM(0.3)
        ds.m_HoleClearance = MM(0.2)
        nc = ds.m_NetSettings.m_DefaultNetClass
        nc.SetClearance(MM(0.12))
        nc.SetTrackWidth(MM(0.15))
        self.n_led = 0
        self.order = []          # (路, 第几颗, 第几圈, 方位角)
        self.bands = [G.Band(rows) for rows in G.bands()]

    # ---------- 灯珠 ----------
    def place_row(self, band, k, travel, nets_in, idx0, chan):
        """放一圈（一片里这一圈的全部 m 颗）中的一段。travel = +1 往右（α 增大）/ -1 往左。
        返回 [(焊盘位置字典, 往前方向 u, 朝球顶方向 n, 方位角)]，按走的顺序。"""
        s = G.R * G.phi(k)
        m = G.row_count(k) // G.PIECES
        out = []
        for i in nets_in:
            a = -G.SPAN / 2 + (i + 0.5) * G.SPAN / m
            x, y = band.flat(s, a)
            t = band.tangent(s, a)
            u = (t[0] * travel, t[1] * travel)
            pole = unit(band.flat(s, a), band.flat(s - 0.01, a))
            rot = math.degrees(math.atan2(u[1], -u[0]))
            self.n_led += 1
            fp = self.B.place('LED_SMD', 'LED_WS2812B-2020_PLCC4_2.0x2.0mm', f'D{self.n_led}', 'WS2812B-2020', x, y, rot,
                              {'2': 'GND', '4': '+5V'}, lcsc='C52917434', mpn='WS2812B-2020-V6')
            pads = {p.GetNumber(): (pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)) for p in fp.Pads()}
            out.append({'fp': fp, 'pads': pads, 'u': u, 'n': pole, 'xy': (x, y), 'a': a, 's': s, 'band': band})
        return out

    def set_net(self, led, pad, net):
        for p in led['fp'].Pads():
            if p.GetNumber() == pad:
                p.SetNet(self.B.net(net))

    def power(self, row):
        """这一圈：5V 脚往外拉到电源轨，地脚旁边打孔到背面整片地。返回电源轨要覆盖的方位角范围。"""
        alphas = []
        for L in row:
            vdd, gnd = L['pads']['4'], L['pads']['2']
            side = 1 if (vdd[0] - L['xy'][0]) * L['n'][0] + (vdd[1] - L['xy'][1]) * L['n'][1] > 0 else -1   # 5V 在球顶侧 = +1
            band = L['band']
            s_r = L['s'] - side * RAIL
            a_r = band.alpha_at(vdd)
            self.B.track([vdd, band.flat(s_r, a_r)], '+5V', 0.3)
            alphas.append(a_r)
            gv = add(gnd, (L['n'][0] * -side, L['n'][1] * -side), RAIL - 0.55)
            self.B.track([gnd, gv], 'GND', 0.3)
            self.B.via(*gv, 'GND', size=0.5)
            L['rail_side'] = side
        return alphas

    def alpha_of(self, band, s, p):
        """软板上点 p 在半径 s 那一圈上对应的方位角（用来让电源轨顺着圈弯）。"""
        lo, hi = -G.SPAN / 2 - 5, G.SPAN / 2 + 5          # 别超过 ±65°：再大扇形角会过 90°，x 不再单调
        for _ in range(50):
            mid = (lo + hi) / 2
            if band.flat(s, mid)[0] < p[0]:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    def rail(self, band, s_rail, alphas, extend_to_center=False):
        """电源轨：顺着这一圈的弧线画（每 0.5° 一段），不走直线切到板边外面。"""
        lo, hi = min(alphas), max(alphas)
        if extend_to_center:
            lo, hi = min(lo, 0.0), max(hi, 0.0)
        segs = []
        a = lo
        while a < hi:
            segs.append(band.flat(s_rail, a))
            a += 0.5
        segs.append(band.flat(s_rail, hi))
        if extend_to_center and lo < 0 < hi and not (min(alphas) < 0 < max(alphas)):
            pass
        self.B.track(segs, '+5V', 0.4)
        if extend_to_center:
            self.B.via(*band.flat(s_rail, 0.0), '+5V', size=0.5)

    def link(self, a, b, net):
        """同一圈相邻两颗：a 的「数据出」→ b 的「数据进」。"""
        p, q = a['pads']['1'], b['pads']['3']
        band = a['band']
        m = band.flat(a['s'], (a['a'] + b['a']) / 2)          # 两颗灯正中间（这一圈的中线上）
        self.B.track([p, add(p, a['u'], 0.62), m, add(q, b['u'], -0.62), q], net, 0.15)

    def turn(self, a, b, net):
        """拐弯（带的两头，上下两圈之间）：a 的「数据出」往前 0.6 mm → 垂直走到两圈正中间那条缝 →
        沿缝走到 b 外侧 → 垂直到 b「数据进」后面 0.6 mm → 进 b。缝离两边的地过孔都有 0.9 mm。"""
        band = a['band']
        s_mid = (a['s'] + b['s']) / 2
        p, q = a['pads']['1'], b['pads']['3']
        p1, p2 = add(p, a['u'], 0.6), add(q, b['u'], -0.6)
        def reach(L):                                  # 球顶附近圈很弯，越往缝里越往里收：外圈那颗要在缝里多往外让一点
            k = abs(band.rho(L['s']) / band.rho(s_mid))
            return max(0.6, 1.55 * max(1.0, k) - 0.92)
        a1, a2 = band.alpha_at(add(p, a['u'], reach(a))), band.alpha_at(add(q, b['u'], -reach(b)))
        lim = G.SPAN / 2 - 0.25 - math.degrees(0.5 / abs(band.rho(s_mid) * band.k))   # 离带的两头至少 0.5 mm
        a1, a2 = max(-lim, min(lim, a1)), max(-lim, min(lim, a2))
        n = max(2, int(abs(a2 - a1) / 0.5))
        mid = [band.flat(s_mid, a1 + (a2 - a1) * i / n) for i in range(n + 1)]
        self.B.track([p, p1] + mid + [p2, q], net, 0.15)

    def chain(self, leds, ch, start):
        """把一串灯的数据脚连起来（网络名 Cx_序号），返回下一个序号。"""
        n = start
        for i, L in enumerate(leds):
            self.set_net(L, '3', f'{ch}_{n}')
            self.set_net(L, '1', f'{ch}_{n + 1}')
            L['net_out'] = f'{ch}_{n + 1}'
            self.order.append((ch, n, L['band'].rows.index(round(L['s'] / G.R / G.DPHI)) if False else round(L['s'] / G.R / G.DPHI), L['a']))
            n += 1
        return n

    # ---------- 一条带 ----------
    def band(self, b, ch, n0):
        band = self.bands[b]
        k1 = band.rows[0]
        m1 = G.row_count(k1) // G.PIECES
        if len(band.rows) == 2:
            k2 = band.rows[1]
            m2 = G.row_count(k2) // G.PIECES
            left1 = self.place_row(band, k1, -1, range(m1 // 2 - 1, -1, -1), 0, ch)       # 竖脊左边 → 左头
            row2 = self.place_row(band, k2, +1, range(0, m2), 0, ch)                       # 左头 → 右头
            right1 = self.place_row(band, k1, -1, range(m1 - 1, m1 // 2 - 1, -1), 0, ch)  # 右头 → 竖脊右边
            seq = left1 + row2 + right1
            n_end = self.chain(seq, ch, n0)
            for part in (left1, row2, right1):
                for x, y in zip(part, part[1:]):
                    self.link(x, y, f'{ch}_{n0 + seq.index(y)}')
            self.turn(left1[-1], row2[0], f'{ch}_{n0 + len(left1)}')
            self.turn(row2[-1], right1[0], f'{ch}_{n0 + len(left1) + len(row2)}')
            s1, s2 = G.R * G.phi(k1), G.R * G.phi(k2)
            p1 = self.power(left1) + self.power(right1)
            self.rail(band, s1 - RAIL, p1, extend_to_center=True)
            p2 = self.power(row2)
            self.rail(band, s2 + RAIL, p2, extend_to_center=True)
            return seq, n_end
        # 单圈（第 27 圈，B 路的第一条）：B 路从尾巴沿背面 x = -2.5 上来，打孔到正面，沿球顶侧一根线走到左头，
        # 从左往右一口气走完，再从右头沿球顶侧走回竖脊，打孔下到跳线通道往上去
        row = self.place_row(band, k1, +1, range(0, m1), 0, ch)
        n_end = self.chain(row, ch, n0)
        for x, y in zip(row, row[1:]):
            self.link(x, y, f'{ch}_{n0 + row.index(y)}')
        s1 = G.R * G.phi(k1)
        p = self.power(row)
        self.rail(band, s1 + RAIL, p, extend_to_center=True)
        s_l = s1 - 2.4
        lim = G.SPAN / 2 - 0.25 - math.degrees(0.5 / abs(band.rho(s_l) * band.k))
        # 进
        a_in = band.alpha_at((LANE_B, band.flat(s_l, 0)[1]))
        vin = band.flat(s_l, a_in)
        self.B.via(*vin, f'{ch}_{n0}', size=0.5)
        q = row[0]['pads']['3']
        q2 = add(q, row[0]['u'], -0.6)
        a_q = max(-lim, band.alpha_at(q2))
        pts = [band.flat(s_l, a_in - (a_in - a_q) * i / 120) for i in range(121)]
        self.B.track(pts + [q2, q], f'{ch}_{n0}', 0.15)
        self.B.track([vin, (LANE_B, TAIL_Y - 7.0)], f'{ch}_{n0}', 0.15, pcbnew.B_Cu)
        self.lane_b_end = (LANE_B, TAIL_Y - 7.0)
        # 出
        last = row[-1]
        p0 = last['pads']['1']
        p1 = add(p0, last['u'], 0.6)
        a_p = min(lim, band.alpha_at(add(p0, last['u'], 1.2)))
        a_out = band.alpha_at((LANE_HOP, band.flat(s_l, 0)[1]))
        pts = [band.flat(s_l, a_p - (a_p - a_out) * i / 120) for i in range(121)]
        self.B.track([p0, p1] + pts, last['net_out'], 0.15)
        self.single_return = band.flat(s_l, a_out)
        return row, n_end

    # ---------- 带和带之间、进出 ----------
    def enter(self, first, via_xy, net):
        """从过孔（竖脊上）到这条带上圈竖脊左边那颗的「数据进」。"""
        q = first['pads']['3']
        mid = (via_xy[0], q[1] + (via_xy[1] - q[1]) * 0.0)
        self.B.track([via_xy, (min(via_xy[0], q[0] + 0.7), via_xy[1]), (q[0] + 0.7, q[1]), q], net, 0.15)

    def leave(self, last, via_xy, net):
        """从这条带上圈竖脊右边那颗的「数据出」到竖脊上的过孔。"""
        p = last['pads']['1']
        self.B.track([p, (via_xy[0], p[1]), via_xy], net, 0.15)


def obstacles(B):
    """板上现有的铜：[(类型, 网络, 几何…)]，用来给过孔找空位。"""
    items = []
    for t in B.b.GetTracks():
        n = t.GetNetname()
        if isinstance(t, pcbnew.PCB_VIA):
            items.append(('v', n, pcbnew.ToMM(t.GetPosition().x), pcbnew.ToMM(t.GetPosition().y), pcbnew.ToMM(t.GetWidth()) / 2))
        else:
            items.append(('t', n, pcbnew.ToMM(t.GetStart().x), pcbnew.ToMM(t.GetStart().y), pcbnew.ToMM(t.GetEnd().x),
                          pcbnew.ToMM(t.GetEnd().y), pcbnew.ToMM(t.GetWidth()) / 2))
    for fp in B.b.GetFootprints():
        for p in fp.Pads():
            bb = p.GetBoundingBox()
            items.append(('p', p.GetNetname(), pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()),
                          pcbnew.ToMM(bb.GetBottom())))
    return items


def clear_at(items, x, y, net, r=0.25, gap=0.125):
    for it in items:
        if it[1] == net:
            continue
        if it[0] == 'v':
            d = math.hypot(x - it[2], y - it[3]) - it[4]
        elif it[0] == 't':
            ax, ay, bx, by, w = it[2], it[3], it[4], it[5], it[6]
            L2 = (bx - ax) ** 2 + (by - ay) ** 2
            t = 0 if L2 == 0 else max(0, min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / L2))
            d = math.hypot(x - ax - t * (bx - ax), y - ay - t * (by - ay)) - w
        else:
            d = math.hypot(max(it[2] - x, 0, x - it[4]), max(it[3] - y, 0, y - it[5]))
        if d < r + gap:
            return False
    return True


def free_y(items, x, y0, net, span=2.0):
    """在竖线 x 上、y0 附近找一个过孔放得下的位置。"""
    for k in range(int(span / 0.05) + 1):
        for y in (y0 + k * 0.05, y0 - k * 0.05):
            if clear_at(items, x, y, net):
                return y
    raise RuntimeError(f'({x:.2f}, {y0:.2f}) 附近放不下过孔')


def y_at(band, s):
    """竖脊中线（α = 0）上，离球顶经线弧长 s 处在软板上的 y。"""
    return band.flat(s, 0.0)[1]


def hops(gl, ends, nA, nB):
    """带和带之间的数据跳线、两路数据从尾巴上来、5V 主干。都在背面竖脊上。"""
    B = gl.B
    S = lambda L: L['s']
    # A 路：尾巴 → 背面 x = -0.8 上到第 8 条带 → 上来进这条带的第一颗（之后一条一条往上走到球顶）
    fa = ends[A_BANDS[0]][0]
    band_a0 = gl.bands[A_BANDS[0]]
    items = obstacles(B)
    va = (LANE_A, free_y(items, LANE_A, y_at(band_a0, S(fa) + 1.0), 'A_0'))
    B.via(*va, 'A_0', size=0.5)
    q = fa['pads']['3']
    B.track([va, (q[0] + 0.6, va[1]), (q[0] + 0.6, q[1]), q], 'A_0', 0.15)
    B.track([va, (LANE_A, TAIL_Y - 7.0)], 'A_0', 0.15, pcbnew.B_Cu)
    gl.lane_a_end = (LANE_A, TAIL_Y - 7.0)
    # 带和带之间
    order = [('A', list(A_BANDS)), ('B', list(B_BANDS))]
    for ch, bl in order:
        for b0, b1 in zip(bl, bl[1:]):
            last = ends[b0][1]
            first = ends[b1][0]
            down = False                          # 两路都是从下往上一条一条走
            band_a, band_b = gl.bands[b0], gl.bands[b1]
            # 离开：上圈竖脊右边那颗的「数据出」→ 往竖脊斜着走 → 打孔（往下走的在两圈中间一侧，往上走的在球顶一侧）
            items = obstacles(B)
            net = last['net_out']
            if len(band_a.rows) == 1:               # 第 27 圈：走到右头，再沿球顶侧回到竖脊
                vd = gl.single_return
            else:
                p = last['pads']['1']
                y0 = y_at(band_a, S(last) + (1.0 if down else -1.0))
                vd = (LANE_HOP, free_y(items, LANE_HOP, y0, net))
                if down:
                    B.track([p, (LANE_HOP + 0.15, p[1]), (LANE_HOP, p[1] + 0.75), vd], net, 0.15)
                else:
                    B.track([p, (LANE_HOP, p[1]), vd], net, 0.15)
            B.via(*vd, net, size=0.5)
            # 到达：在下一条带上圈「竖脊左边那颗」旁边打孔上来，进它的「数据进」
            items = obstacles(B)
            y0 = y_at(band_b, S(first) + (-1.0 if down else 1.0))
            va = (LANE_HOP, free_y(items, LANE_HOP, y0, net))
            B.via(*va, net, size=0.5)
            B.track([vd, va], net, 0.15, pcbnew.B_Cu)
            q = first['pads']['3']
            if down:
                B.track([va, (0.3, va[1]), (q[0] + 0.6, q[1]), q], net, 0.15)
            else:
                B.track([va, (q[0] + 0.7, va[1]), (q[0] + 0.6, q[1]), q], net, 0.15)
    # 5V 主干：从最上面一条带的电源轨过孔，一直到尾巴
    ys = [y_at(gl.bands[0], G.R * G.phi(gl.bands[0].rows[0]) - 1.6)]
    B.track([(0.0, ys[0]), (0.0, TAIL_Y - 7.0)], '+5V', 0.8, pcbnew.B_Cu)


def tail(gl):
    """尾巴：背面 6 根金手指（1.0 mm 间距），从左到右：地、B、A、5V、5V、地。插到球里转接板的 FPC 插座上（下接触）。
    背面通道到这里拐到各自的金手指。"""
    B = gl.B
    fp = pcbnew.FOOTPRINT(B.b)
    fp.SetReference('J1')
    fp.SetValue('FPC 6P 1.0mm')
    fp.Reference().SetVisible(False)
    B.b.Add(fp)
    nets = ['GND', 'B_0', 'A_0', '+5V', '+5V', 'GND']
    y0, y1 = TAIL_Y - 4.5, TAIL_Y - 0.5
    for i, net in enumerate(nets):
        x = -2.5 + i
        p = pcbnew.PAD(fp)
        p.SetNumber(str(i + 1))
        p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        p.SetShape(pcbnew.PAD_SHAPE_RECT)
        p.SetSize(V(0.6, y1 - y0))
        p.SetPosition(V(x, (y0 + y1) / 2))
        p.SetPos0(V(x, (y0 + y1) / 2))
        ls = pcbnew.LSET()
        p.SetLayerSet(ls.AddLayer(pcbnew.B_Cu).AddLayer(pcbnew.B_Mask))
        p.SetNet(B.net(net))
        fp.Add(p)
    ya = TAIL_Y - 7.0
    # 两边的地手指往上拉一段，接进背面整片地（左边让开 B 路那根线，贴着板边走）
    B.track([(2.5, y0), (2.5, ya - 6.0)], 'GND', 0.5, pcbnew.B_Cu)
    B.track([(-2.5, y0), (-3.05, y0 - 0.5), (-3.05, ya - 6.0)], 'GND', 0.3, pcbnew.B_Cu)
    B.track([gl.lane_a_end, (-0.5, ya + 1.0), (-0.5, y0)], 'A_0', 0.15, pcbnew.B_Cu)
    B.track([gl.lane_b_end, (-1.5, ya + 1.0), (-1.5, y0)], 'B_0', 0.15, pcbnew.B_Cu)
    B.track([(0.0, ya), (0.5, ya + 1.0), (0.5, y0)], '+5V', 0.5, pcbnew.B_Cu)
    B.track([(0.0, ya), (1.5, ya + 1.2), (1.5, y0)], '+5V', 0.5, pcbnew.B_Cu)


CAM_SLIT = 20.5        # 摄像头在第 20、21 圈中间（极角约 77°，和眼睛一样高，在两只眼睛中间）
CAM_HOLE_R = 1.2


def outline(gl):
    polys = []
    for b, rows in enumerate(G.bands()):
        polys.append(Polygon(G.band_polygon(rows, margin_row=3.2 if len(rows) == 1 else 2.7 if b == 0 else 2.3)))
    spine = box(-SPINE_W / 2, 3.0, SPINE_W / 2, TAIL_Y)
    shape = unary_union(polys + [spine])
    # 摄像头孔：两片软板的接缝、第 20 和第 21 圈之间的那道缝，4 块软板的角在这里碰头。
    # 每个角切掉 1/4 圆，拼起来就是一个约 2.4 mm 的孔，一颗灯也不用少。3 片都切（保持一模一样），正前方那个给摄像头。
    s_cam = G.R * G.phi(CAM_SLIT)
    for rows in G.bands():
        if CAM_SLIT - 0.5 in rows or CAM_SLIT + 0.5 in rows:
            band = G.Band(rows)
            for a in (-G.SPAN / 2, G.SPAN / 2):
                shape = shape.difference(Point(band.flat(s_cam, a)).buffer(CAM_HOLE_R, 32))
    return shape


def main():
    gl = Globe()
    B = gl.B
    shape = outline(gl)
    coords = list(shape.exterior.coords)
    for (x0, y0), (x1, y1) in zip(coords, coords[1:]):
        s = pcbnew.PCB_SHAPE(B.b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(x0, y0))
        s.SetEnd(V(x1, y1))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(MM(0.1))
        B.b.Add(s)

    # A 路：第 0–8 条带，从上往下；B 路：第 13 条（第 27 圈）往上到第 9 条
    ends = {}
    n = 0
    for b in A_BANDS:
        seq, n = gl.band(b, 'A', n)
        ends[b] = (seq[0], seq[-1])
    nA = n
    n = 0
    for b in B_BANDS:
        seq, n = gl.band(b, 'B', n)
        ends[b] = (seq[0], seq[-1])
    nB = n
    print('A 路', nA, '颗；B 路', nB, '颗；一共', gl.n_led)
    hops(gl, ends, nA, nB)
    tail(gl)
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        B.zone(layer, 'GND', [tuple(p) for p in coords[:-1]])
    out = HERE / 'globe_flex.kicad_pcb'
    for t in list(B.b.GetTracks()):                # 拐弯处偶尔生成 0 长度的线段，删掉
        if t.GetClass() == 'PCB_TRACK' and t.GetStart() == t.GetEnd():
            B.b.Remove(t)
    B.b.Save(str(out))
    board = pcbnew.LoadBoard(str(out))
    board.BuildConnectivity()
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(str(out))
    import json
    (HERE / 'led_order.json').write_text(json.dumps(sorted(gl.order)), encoding='utf-8')
    (HERE / 'parts.tsv').write_text('\n'.join('\t'.join(p) for p in B.parts), encoding='utf-8')
    return gl, ends, shape


if __name__ == '__main__':
    main()
