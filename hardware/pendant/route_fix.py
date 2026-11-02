"""挂坠主板：把自动布线剩下连不上的几根线，用格点 A* 补上。

    python3 route_fix.py        → 直接改 pendant_main.kicad_pcb（改之前自己备份 / 用 git）

做法：0.025 mm 一格，在 F、In2、In3、B 四层走线（In1 整层地、In4 整层 3.3V 只让过孔穿过）。
别的网络的焊盘、走线、过孔按「间距 + 线宽一半」膨胀成障碍；各层的铺地不算障碍（走线会把铺地挖开，最后重新铺）。
过孔要在所有层都离别人够远，钻孔之间还要满足孔距。连完重新铺铜，再用 kicad-cli 跑设计规则检查。
"""
import heapq
import math
import pathlib
import sys

import numpy as np
import pcbnew
from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).resolve().parent
PCB = HERE / 'pendant_main.kicad_pcb'

RES = 0.025                     # mm / 格
W = 0.1                         # 补线线宽（板子最小线宽 0.1）
CLR = 0.1                       # 网络间距
VIA_D, VIA_DRILL = 0.4, 0.2
PVIA_D, PVIA_DRILL = 0.3, 0.15  # 盘中孔：只打在要连的那个焊盘里（芯片脚 0.2 宽、间距 0.4，放不下 0.4 的过孔）
HOLE_CLR = 0.2
HOLE2HOLE = 0.25
EDGE = 0.3
SLOP = 0.03                     # 栅格化误差留的余量
ROUTE_LAYERS = [pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.B_Cu]
ALL_CU = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.B_Cu]
LAYER_COST = {pcbnew.F_Cu: 1.0, pcbnew.In2_Cu: 1.1, pcbnew.In3_Cu: 1.1, pcbnew.B_Cu: 1.3}
VIA_COST = 40                   # 一个过孔相当于走 1 mm


class Grid:
    def __init__(self, board):
        bb = board.GetBoardEdgesBoundingBox()
        self.x0 = pcbnew.ToMM(bb.GetX()) - 0.5
        self.y0 = pcbnew.ToMM(bb.GetY()) - 0.5
        self.nx = int((pcbnew.ToMM(bb.GetWidth()) + 1) / RES) + 1
        self.ny = int((pcbnew.ToMM(bb.GetHeight()) + 1) / RES) + 1

    def img(self):
        return Image.new('1', (self.nx, self.ny), 0)

    def pt(self, x, y):
        return ((x - self.x0) / RES, (y - self.y0) / RES)

    def cell(self, x, y):
        return int(round((x - self.x0) / RES)), int(round((y - self.y0) / RES))

    def mm(self, i, j):
        return float(self.x0 + int(i) * RES), float(self.y0 + int(j) * RES)

    def draw_polyset(self, im, ps):
        """把多边形（可能带洞）叠加到 im 上：先画在一张新图上（洞只挖这张图），再和 im 取并集。"""
        tmp = self.img()
        d = ImageDraw.Draw(tmp)
        for k in range(ps.OutlineCount()):
            o = ps.Outline(k)
            d.polygon([self.pt(pcbnew.ToMM(o.CPoint(i).x), pcbnew.ToMM(o.CPoint(i).y)) for i in range(o.PointCount())], fill=1)
            for h in range(ps.HoleCount(k)):
                hh = ps.Hole(k, h)
                d.polygon([self.pt(pcbnew.ToMM(hh.CPoint(i).x), pcbnew.ToMM(hh.CPoint(i).y)) for i in range(hh.PointCount())], fill=0)
        im.paste(1, mask=tmp)

    def draw_circle(self, im, x, y, r, value=1):
        cx, cy = self.pt(x, y)
        rr = r / RES
        ImageDraw.Draw(im).ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=value)


def item_poly(item, layer, inflate):
    """焊盘外形（膨胀后）。默认误差在里面，所以多膨胀一点补上。"""
    ps = pcbnew.SHAPE_POLY_SET()
    item.TransformShapeToPolygon(ps, layer, pcbnew.FromMM(inflate + 0.005), pcbnew.FromMM(0.005))
    return ps


def draw_item(g, im, it, layer, inflate):
    if isinstance(it, pcbnew.PAD):
        g.draw_polyset(im, item_poly(it, layer, inflate))
        return
    if isinstance(it, pcbnew.PCB_VIA):
        g.draw_circle(im, pcbnew.ToMM(it.GetPosition().x), pcbnew.ToMM(it.GetPosition().y), pcbnew.ToMM(it.GetWidth()) / 2 + inflate)
        return
    # 走线：粗线 + 两头圆
    r = pcbnew.ToMM(it.GetWidth()) / 2 + inflate
    a = (pcbnew.ToMM(it.GetStart().x), pcbnew.ToMM(it.GetStart().y))
    b = (pcbnew.ToMM(it.GetEnd().x), pcbnew.ToMM(it.GetEnd().y))
    if isinstance(it, pcbnew.PCB_ARC):
        m = (pcbnew.ToMM(it.GetMid().x), pcbnew.ToMM(it.GetMid().y))
        pts = [a, m, b]
    else:
        pts = [a, b]
    d = ImageDraw.Draw(im)
    for p, q in zip(pts, pts[1:]):
        dx, dy = q[0] - p[0], q[1] - p[1]
        L = math.hypot(dx, dy) or 1e-9
        nx, ny = -dy / L * r, dx / L * r
        d.polygon([g.pt(p[0] + nx, p[1] + ny), g.pt(q[0] + nx, q[1] + ny), g.pt(q[0] - nx, q[1] - ny), g.pt(p[0] - nx, p[1] - ny)], fill=1)
    for p in pts:
        g.draw_circle(im, p[0], p[1], r)


def copper_items(board):
    for fp in board.GetFootprints():
        for p in fp.Pads():
            yield p
    for t in board.GetTracks():
        yield t


def build_maps(board, g, net):
    """返回 track[layer]（线中心不能去的格子）和 via（过孔中心不能放的格子），都是 bool 数组，True = 不能。"""
    track = {l: g.img() for l in ROUTE_LAYERS}
    via = g.img()
    t_infl = CLR + W / 2 + SLOP
    v_infl = CLR + VIA_D / 2 + SLOP
    for it in copper_items(board):
        is_via = isinstance(it, pcbnew.PCB_VIA)
        is_pad = isinstance(it, pcbnew.PAD)
        if it.GetNetname() == net and net:
            if is_via or (is_pad and it.GetDrillSizeX() > 0):      # 自己网络的孔也要满足孔距
                r = pcbnew.ToMM(it.GetDrillValue() if is_via else it.GetDrillSizeX()) / 2
                g.draw_circle(via, pcbnew.ToMM(it.GetPosition().x), pcbnew.ToMM(it.GetPosition().y), r + VIA_DRILL / 2 + HOLE2HOLE + SLOP)
            continue
        for l in ALL_CU:
            if not it.IsOnLayer(l):
                continue
            if is_pad and not it.IsOnCopperLayer():
                continue
            if is_pad and not it.FlashLayer(l):
                continue    # 内层没铜的通孔：下面按孔处理
            if l in track:
                draw_item(g, track[l], it, l, t_infl)
            draw_item(g, via, it, l, v_infl)
        # 钻孔：孔距、孔到铜
        if is_via or (is_pad and it.GetDrillSizeX() > 0):
            r = pcbnew.ToMM(it.GetDrillValue() if is_via else it.GetDrillSizeX()) / 2
            x, y = pcbnew.ToMM(it.GetPosition().x), pcbnew.ToMM(it.GetPosition().y)
            g.draw_circle(via, x, y, r + VIA_DRILL / 2 + HOLE2HOLE + SLOP)
            for l in ROUTE_LAYERS:
                g.draw_circle(track[l], x, y, r + 0.2 + W / 2 + SLOP)      # 孔到铜 0.2
    # 禁布区
    for z in board.Zones():
        if not z.GetIsRuleArea():
            continue
        for l in ROUTE_LAYERS:
            if z.GetDoNotAllowTracks() and z.IsOnLayer(l):
                g.draw_polyset(track[l], z.Outline())
        if z.GetDoNotAllowVias():
            g.draw_polyset(via, z.Outline())
    # 板边
    out = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(out)
    for infl, im_list in ((EDGE + W / 2 + SLOP, list(track.values())), (EDGE + VIA_D / 2 + SLOP, [via])):
        inside = out.CloneDropTriangulation() if hasattr(out, 'CloneDropTriangulation') else pcbnew.SHAPE_POLY_SET(out)
        inside.Deflate(pcbnew.FromMM(infl), 16)
        ok = g.img()
        g.draw_polyset(ok, inside)
        okarr = np.array(ok, dtype=bool)
        for im in im_list:
            arr = np.array(im, dtype=bool) | ~okarr
            im.paste(Image.fromarray(arr))
    return {l: np.array(track[l], dtype=bool).T for l in ROUTE_LAYERS}, np.array(via, dtype=bool).T


def pvia_exact(board, g, net, cells, *pads):
    """盘中孔能放在哪些格子：用 KiCad 自己的几何精确判断（格子误差比这里的余量还大）。"""
    near = []
    for pd in pads:
        if pd is None:
            continue
        box = pd.GetBoundingBox()
        box.Inflate(pcbnew.FromMM(1.0))
        for it in copper_items(board):
            if it.GetNetname() != net and box.Intersects(it.GetBoundingBox()):
                near.append(it)
    ok = []
    for i, j in cells:
        x, y = g.mm(i, j)
        c = pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))
        ring = pcbnew.SHAPE_CIRCLE(c, pcbnew.FromMM(PVIA_D / 2))
        hole = pcbnew.SHAPE_CIRCLE(c, pcbnew.FromMM(PVIA_DRILL / 2))
        bad = False
        for it in near:
            is_via = isinstance(it, pcbnew.PCB_VIA)
            for l in ALL_CU:
                if not it.IsOnLayer(l) or (isinstance(it, pcbnew.PAD) and not it.FlashLayer(l)):
                    continue
                sh = it.GetEffectiveShape(l)
                if sh.Collide(ring, pcbnew.FromMM(CLR + 0.005)) or sh.Collide(hole, pcbnew.FromMM(HOLE_CLR + 0.005)):
                    bad = True
                    break
            if not bad and (is_via or (isinstance(it, pcbnew.PAD) and it.GetDrillSizeX() > 0)):
                r = pcbnew.ToMM(it.GetDrillValue() if is_via else it.GetDrillSizeX()) / 2
                if math.hypot(pcbnew.ToMM(it.GetPosition().x) - x, pcbnew.ToMM(it.GetPosition().y) - y) < r + PVIA_DRILL / 2 + HOLE2HOLE + 0.005:
                    bad = True
            if bad:
                break
        if not bad:
            ok.append((int(i), int(j)))
    return ok


def build_pvia_map(board, g, net):
    """小过孔（盘中孔）中心不能放的格子：离别的铜 ≥ 间距、孔离别的铜 ≥ 0.2、孔距 ≥ 0.25。余量只留 0.01，最后靠 DRC 把关。"""
    m = g.img()
    infl = max(CLR + PVIA_D / 2, HOLE_CLR + PVIA_DRILL / 2) + 0.01
    for it in copper_items(board):
        if it.GetNetname() == net and net:
            continue
        is_via = isinstance(it, pcbnew.PCB_VIA)
        is_pad = isinstance(it, pcbnew.PAD)
        for l in ALL_CU:
            if not it.IsOnLayer(l) or (is_pad and not it.FlashLayer(l)):
                continue
            draw_item(g, m, it, l, infl)
        if is_via or (is_pad and it.GetDrillSizeX() > 0):
            r = pcbnew.ToMM(it.GetDrillValue() if is_via else it.GetDrillSizeX()) / 2
            g.draw_circle(m, pcbnew.ToMM(it.GetPosition().x), pcbnew.ToMM(it.GetPosition().y), r + PVIA_DRILL / 2 + HOLE2HOLE + 0.01)
    return np.array(m, dtype=bool).T


def pad_cells(g, pad, layer):
    im = g.img()
    g.draw_polyset(im, item_poly(pad, layer, -0.02))
    a = np.array(im, dtype=bool).T
    return set(zip(*np.nonzero(a)))


def astar(g, track, via, starts, goals, goal_any_via=False, pvia_ok=frozenset()):
    """starts / goals：{(i, j, layer_index)}。goal_any_via：放下任意一个过孔就算到（接 In4 整层 3.3V）。"""
    L = ROUTE_LAYERS
    gi = [(i, j) for i, j, _ in goals]
    def h(i, j):
        if goal_any_via or not gi:
            return 0
        return min(math.hypot(i - a, j - b) for a, b in gi[::max(1, len(gi) // 20)]) * 0.9
    goalset = set(goals)
    openq, best, prev = [], {}, {}
    for s in starts:
        best[s] = 0
        heapq.heappush(openq, (h(s[0], s[1]), 0, s))
    steps = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]
    n = 0
    while openq:
        f, c, s = heapq.heappop(openq)
        if c > best.get(s, 1e18):
            continue
        n += 1
        i, j, li = s
        if s in goalset and not goal_any_via:
            return backtrack(prev, s), n
        can_via = not via[i, j] or (i, j) in pvia_ok
        if goal_any_via and can_via:
            return backtrack(prev, s), n        # 离起点最近、能放过孔的地方
        lay = L[li]
        for di, dj, cost in steps:
            a, b = i + di, j + dj
            if not (0 <= a < track[lay].shape[0] and 0 <= b < track[lay].shape[1]):
                continue
            if track[lay][a, b] or (di and dj and (track[lay][a, j] or track[lay][i, b])):
                if (a, b, li) not in goalset:
                    continue
            nc = c + cost * LAYER_COST[lay]
            t = (a, b, li)
            if nc < best.get(t, 1e18):
                best[t] = nc
                prev[t] = s
                heapq.heappush(openq, (nc + h(a, b), nc, t))
        if can_via:
            for lj in range(len(L)):
                if lj == li:
                    continue
                t = (i, j, lj)
                nc = c + VIA_COST
                if nc < best.get(t, 1e18):
                    best[t] = nc
                    prev[t] = s
                    heapq.heappush(openq, (nc + h(i, j), nc, t))
    return None, n


def backtrack(prev, s):
    path = [s]
    while s in prev:
        s = prev[s]
        path.append(s)
    return path[::-1]


def commit(board, g, net, path, end_via=False, pvia_ok=frozenset()):
    """路径 → 走线（共线的格子合成一段）+ 过孔。"""
    ni = board.FindNet(net)
    def add_track(a, b, li):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(g.mm(*a)[0]), pcbnew.FromMM(g.mm(*a)[1])))
        t.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(g.mm(*b)[0]), pcbnew.FromMM(g.mm(*b)[1])))
        t.SetWidth(pcbnew.FromMM(W))
        t.SetLayer(ROUTE_LAYERS[li])
        t.SetNet(ni)
        board.Add(t)
    def add_via(p):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(g.mm(*p)[0]), pcbnew.FromMM(g.mm(*p)[1])))
        small = tuple(p) in pvia_ok
        v.SetDrill(pcbnew.FromMM(PVIA_DRILL if small else VIA_DRILL))
        v.SetWidth(pcbnew.FromMM(PVIA_D if small else VIA_D))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(ni)
        board.Add(v)
    path = merge_close_vias(path)
    seg_start = path[0]
    vias = 0
    for k in range(1, len(path)):
        a, b = path[k - 1], path[k]
        if a[2] != b[2]:
            if seg_start[:2] != a[:2]:
                add_track(seg_start[:2], a[:2], a[2])
            add_via((int(a[0]), int(a[1])))
            vias += 1
            seg_start = b
            continue
        nxt = path[k + 1] if k + 1 < len(path) else None
        if nxt is None or nxt[2] != b[2] or (nxt[0] - b[0], nxt[1] - b[1]) != (b[0] - a[0], b[1] - a[1]):
            add_track(seg_start[:2], b[:2], b[2])
            seg_start = b
    if end_via:
        add_via((int(path[-1][0]), int(path[-1][1])))
        vias += 1
    length = sum(math.hypot(path[k][0] - path[k - 1][0], path[k][1] - path[k - 1][1]) for k in range(1, len(path))) * RES
    return length, vias


def merge_close_vias(path, near=24):
    """两次换层隔得很近（< near 格 = 0.6 mm）时，过孔是通孔，一个就够：中间那段直接走后一层。"""
    path = list(path)
    changed = True
    while changed:
        changed = False
        idx = [k for k in range(1, len(path)) if path[k][2] != path[k - 1][2]]
        for a, b in zip(idx, idx[1:]):
            if math.hypot(path[b][0] - path[a][0], path[b][1] - path[a][1]) < near:
                lay = path[b][2]
                for k in range(a, b):
                    path[k] = (path[k][0], path[k][1], lay)
                path = [q for k, q in enumerate(path) if k == 0 or q != path[k - 1]]
                changed = True
                break
    return path


def solid_ground(board):
    """晶振 Y1 的地脚、USB-C 外壳脚、无线充芯片 U11 的地脚（也帮它散热）：铺地用实心连接（十字连接只连上一根，检查会报「连接不足」）。"""
    n = 0
    for ref in ('Y1', 'J1', 'U11'):
        for p in board.FindFootprintByReference(ref).Pads():
            if p.GetNetname() == 'GND':
                p.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
                n += 1
    return n


def pad(board, ref, num):
    return [p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == str(num)][0]


def touches(track, pad):
    """走线 / 过孔是不是直接接在这个焊盘上（不能把起点自己当终点）。"""
    pts = [track.GetPosition()] if isinstance(track, pcbnew.PCB_VIA) else [track.GetStart(), track.GetEnd()]
    return any(pad.HitTest(q, pcbnew.FromMM(0.05)) for q in pts)


def route(board, g, net, src, dst=None, to_net=False):
    track, via = build_maps(board, g, net)
    li_f = ROUTE_LAYERS.index(pcbnew.F_Cu)
    src_cells = pad_cells(g, src, pcbnew.F_Cu)
    dst_cells = pad_cells(g, dst, pcbnew.F_Cu) if dst else set()
    pvia_ok = frozenset(pvia_exact(board, g, net, src_cells | dst_cells, src, dst))
    starts = {(i, j, li_f) for i, j in src_cells}
    for s in starts:                       # 自己焊盘里面一定能走
        track[pcbnew.F_Cu][s[0], s[1]] = False
    if dst is None:
        path, n = astar(g, track, via, starts, set(), goal_any_via=True, pvia_ok=pvia_ok)
    else:
        goals = {(i, j, li_f) for i, j in dst_cells}
        if to_net:      # 接到这根线上已经布好的任何一段走线 / 过孔都行
            for it in board.GetTracks():
                if it.GetNetname() != net or touches(it, src):
                    continue
                for li, l in enumerate(ROUTE_LAYERS):
                    if it.IsOnLayer(l):
                        im = g.img()
                        draw_item(g, im, it, l, -0.02)
                        goals |= {(int(i), int(j), li) for i, j in zip(*np.nonzero(np.array(im, dtype=bool).T))}
        path, n = astar(g, track, via, starts, goals, pvia_ok=pvia_ok)
    if not path:
        print(f'  {net}：没找到路（搜了 {n} 格，焊盘里能打盘中孔的格子 {len(pvia_ok)} 个）')
        return False
    length, vias = commit(board, g, net, path, end_via=dst is None, pvia_ok=pvia_ok)
    print(f'  {net}：{src.GetParent().GetReference()}.{src.GetNumber()} → '
          f'{dst.GetParent().GetReference() + "." + dst.GetNumber() if dst else net + " 整层"}，长 {length:.1f} mm，过孔 {vias} 个（搜了 {n} 格）')
    return True


def main():
    board = pcbnew.LoadBoard(str(PCB))
    g = Grid(board)
    jobs = [
        ('+3V3', ('U1', 46), None),
        ('IMU_INT', ('U1', 18), ('U8', 11)),
        ('QI_CHG', ('U11', 7), ('U1', 22)),
        ('QI_CHG', ('R25', 2), ('U11', 7), True),
    ]
    ok = True
    for net, s, d, *opt in jobs:
        ok &= route(board, g, net, pad(board, *s), pad(board, *d) if d else None, *opt)
    print(f'  地：{solid_ground(board)} 个焊盘改成实心连接铺地')
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(str(PCB))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
