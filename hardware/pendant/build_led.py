"""挂坠灯板（Pendant LED Board v0.1）：用脚本生成 KiCad 电路板。

圆形 Ø33 mm，4 层板，叠在挂坠主板正面（贴平放，边上 6 个半孔焊盘和主板焊在一起，不用插座、不占高度）。
  F.Cu  灯珠和灯珠之间的数据线        In1.Cu 整层地        In2.Cu 整层 5V（灯珠电源）        B.Cu 地 + 换行的数据线
正面：17×17 点阵（1.6 mm 间距，只放圆顶 Ø28 里面看得见的那些）+ 圆顶外一圈 23 颗状态灯（每 15° 一颗，右边天线那一格空着）。
灯珠：XINGLIGHT XL-1010RGBC-WS2812B（1.0 × 1.0 mm，5V，自带驱动，一根数据线串起来）。
每颗灯的电源、地焊盘里直接打孔到内层（盘中孔：下单时选「树脂塞孔 + 电镀盖帽」），点阵太密，灯珠之间放不下过孔。
背面只有过孔和走线，没有元件，所以能平贴在主板上。

用法（KiCad 7 自带的 python3）：python3 build_led.py  →  pendant_led.kicad_pcb；然后 python3 finish.py led
"""
import importlib.util
import math
import pathlib

import pcbnew

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('eye', HERE.parent / 'eye-test-board' / 'build_board.py')
eye = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(eye)
Builder, V, MM = eye.Builder, eye.V, eye.MM

R = 16.5                       # 灯板半径
PITCH = 1.6                    # 点阵间距
GRID_N = 17                    # 17 × 17
MATRIX_R = 13.0                # 圆顶 Ø28：只放中心在 13 mm 以内的灯（焊盘外沿到 13.65）
RING_R = 15.4                  # 状态灯圈
RING_STEP = 15                 # 每 15° 一颗
ANT_ANGLE = 0                  # 主板天线在右边（0°）：这一格不放灯，各层都不铺铜
ANT_KEEP = (13.4, 2.6)         # 天线禁区：x > 13.4、|y| < 2.6
# 和主板焊在一起的 6 个半孔焊盘：角度（0° = 右，往下为正）→ 网络。避开天线（0°）和主板底边切平处（50°–130°）
# 放在两颗状态灯正中间（7.5° 的位置），免得压到灯
EDGE_PADS = [(-22.5, 'LED_DIN'), (-67.5, 'GND'), (-97.5, '+5V_LED'), (-142.5, 'GND'), (157.5, '+5V_LED'), (37.5, 'GND')]
INNER_R = 14.4                 # 点阵和状态灯圈之间那一圈空地：背面长线沿这个半径绕
LCSC_LED = 'C5349953'
VIA_IN_PAD = (0.3, 0.15)       # 盘中孔：外径 0.3、孔 0.15（焊盘 0.45）

# 1010 灯珠的焊盘（XINGLIGHT 规格书，pad 1 在左上）：1 DOUT、2 VDD、3 GND、4 DIN
LED_PADS = {'1': (-0.425, -0.425), '2': (0.425, -0.425), '3': (-0.425, 0.425), '4': (0.425, 0.425)}


def led_footprint():
    fp = pcbnew.FOOTPRINT(None)
    fp.SetFPID(pcbnew.LIB_ID('Pendant', 'LED_XL-1010RGBC-WS2812B'))
    for num, (x, y) in LED_PADS.items():
        p = pcbnew.PAD(fp)
        p.SetNumber(num)
        p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        p.SetShape(pcbnew.PAD_SHAPE_RECT)
        p.SetSize(V(0.45, 0.45))
        p.SetPosition(V(x, y))
        p.SetPos0(V(x, y))
        ls = pcbnew.LSET()
        for layer in (pcbnew.F_Cu, pcbnew.F_Mask, pcbnew.F_Paste):
            ls.AddLayer(layer)
        p.SetLayerSet(ls)
        fp.Add(p)
    # 1 脚标记（丝印小点）
    s = pcbnew.FP_SHAPE(fp)
    s.SetShape(pcbnew.SHAPE_T_CIRCLE)
    s.SetStart0(V(-0.85, -0.85))
    s.SetEnd0(V(-0.75, -0.85))
    s.SetLayer(pcbnew.F_Fab)
    fp.Add(s)
    cy = pcbnew.FP_SHAPE(fp)
    cy.SetShape(pcbnew.SHAPE_T_RECT)
    cy.SetStart0(V(-0.75, -0.75))
    cy.SetEnd0(V(0.75, 0.75))
    cy.SetLayer(pcbnew.F_CrtYd)
    cy.SetWidth(MM(0.05))
    fp.Add(cy)
    return fp


class LedBuilder(Builder):
    def __init__(self):
        super().__init__()
        ds = self.b.GetDesignSettings()
        ds.m_TrackMinWidth = MM(0.09)
        ds.m_ViasMinSize = MM(0.3)
        ds.m_ViasMinAnnularWidth = MM(0.075)
        ds.m_MinThroughDrill = MM(0.15)
        ds.m_HoleClearance = MM(0.15)
        ds.m_CopperEdgeClearance = MM(0.25)
        nc = ds.m_NetSettings.m_DefaultNetClass
        nc.SetClearance(MM(0.1))
        nc.SetTrackWidth(MM(0.1))
        nc.SetViaDiameter(MM(0.3))
        nc.SetViaDrill(MM(0.15))
        self.leds = []                 # 串起来的顺序：(位号, 封装)

    def led(self, x, y, rot):
        fp = led_footprint()
        ref = f'D{len(self.leds) + 1}'
        fp.SetReference(ref)
        fp.SetValue('XL-1010RGBC-WS2812B')
        self.b.Add(fp)
        fp.SetPosition(V(x, y))
        fp.SetOrientationDegrees(rot)
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        n = len(self.leds)
        for p in fp.Pads():
            p.SetNet(self.net({'1': f'L{n + 1}', '2': '+5V_LED', '3': 'GND', '4': f'L{n}' if n else 'LED_DIN'}[p.GetNumber()]))
        self.parts.append((ref, 'XL-1010RGBC-WS2812B', 'LED_XL-1010RGBC-WS2812B', LCSC_LED, 'XL-1010RGBC-WS2812B'))
        self.leds.append(fp)
        return fp


def pad_xy(fp, num):
    for p in fp.Pads():
        if p.GetNumber() == num:
            return pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
    raise KeyError(num)


def edge(B):
    n = 360
    pts = [(R * math.cos(2 * math.pi * i / n), R * math.sin(2 * math.pi * i / n)) for i in range(n)]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        s = pcbnew.PCB_SHAPE(B.b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(x0, y0))
        s.SetEnd(V(x1, y1))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(MM(0.1))
        B.b.Add(s)


def rot_for(direction):
    """让灯珠的「DIN → DOUT」朝 direction（数据往这个方向走）：封装里 DIN 在右下、DOUT 在左上，数据往 −x 走。"""
    dx, dy = direction
    # 屏幕上逆时针转 φ：(x, y) → (x cosφ + y sinφ, −x sinφ + y cosφ)；要 (−1, 0) → (dx, dy)
    return math.degrees(math.atan2(dy, -dx))


def ring(B):
    """状态灯圈：从天线空格上方（−15°）开始，往上绕一圈到天线空格下方（15°）。"""
    angles = [-RING_STEP - RING_STEP * k for k in range(360 // RING_STEP - 1)]
    for a in angles:
        t = math.radians(a)
        x, y = RING_R * math.cos(t), RING_R * math.sin(t)
        travel = (math.sin(t), -math.cos(t))                 # 角度减小的方向
        B.led(x, y, rot_for(travel))
    return angles


def matrix_cols():
    cols = []
    half = GRID_N // 2
    for i in range(half, -half - 1, -1):                     # 从最右边一列开始往左（离圈的最后一颗最近）
        ys = [j * PITCH for j in range(-half, half + 1) if math.hypot(i * PITCH, j * PITCH) <= MATRIX_R]
        if ys:
            cols.append((i * PITCH, ys))
    return cols


def matrix(B):
    """点阵：一列一列蛇形串起来（这一列往上，下一列往下），从最右边一列的下端开始。"""
    cols = matrix_cols()
    start = len(B.leds)
    for k, (x, ys) in enumerate(cols):
        up = k % 2 == 0
        for y in sorted(ys, reverse=up):
            B.led(x, y, rot_for((0, -1) if up else (0, 1)))
    return start, cols


def arc(r, a0, a1, steps=None):
    steps = steps or max(2, int(abs(a1 - a0) / 4))
    return [(r * math.cos(math.radians(a0 + (a1 - a0) * k / steps)), r * math.sin(math.radians(a0 + (a1 - a0) * k / steps)))
            for k in range(steps + 1)]


def ang(x, y):
    return math.degrees(math.atan2(y, x))


def chain_tracks(B, ring_count, row_links):
    """F.Cu：同一行、同一圈里相邻两颗之间的斜线。
    B.Cu：换行、圈 → 点阵、进线——两头的焊盘里各打一个孔下到背面再连（点阵里正面没地方绕）。"""
    leds = B.leds
    w = 0.1
    links = dict(row_links)
    for i in range(len(leds) - 1):
        a, b = leds[i], leds[i + 1]
        net = f'L{i + 1}'
        x0, y0 = pad_xy(a, '1')
        x1, y1 = pad_xy(b, '4')
        if i < ring_count - 1 or (i >= ring_count and i not in links):
            B.track([(x0, y0), (x1, y1)], net, w)              # 正面直接连
            continue
        B.via(x0, y0, net, drill=VIA_IN_PAD[1], size=VIA_IN_PAD[0])
        B.via(x1, y1, net, drill=VIA_IN_PAD[1], size=VIA_IN_PAD[0])
        if i == ring_count - 1:
            # 圈的最后一颗（右下 15°）→ 点阵第一颗（最下面一行右端）：先顺着走向离开灯，再往里到 INNER_R，沿圆弧绕过去
            cx, cy = pcbnew.ToMM(a.GetPosition().x), pcbnew.ToMM(a.GetPosition().y)
            t = math.radians(ang(cx, cy))
            tx, ty = math.sin(t), -math.cos(t)                  # 圈的走向（角度减小）
            ex, ey = x0 + 0.6 * tx, y0 + 0.6 * ty
            # 从点阵第一颗灯走向的反方向（下面）接进 DIN，免得擦过它旁边的电源孔
            bx, by = pcbnew.ToMM(b.GetPosition().x), pcbnew.ToMM(b.GetPosition().y)
            dx, dy = bx - x1, by - y1
            ax, ay = x1, y1 + 0.6
            pts = [(x0, y0), (ex, ey)] + arc(INNER_R, ang(ex, ey), ang(ax + 1.2, ay)) + [(ax, ay), (x1, y1)]
            del dx, dy
            B.track(pts, net, w, pcbnew.B_Cu)
        else:
            # 换列：出列尾往外让 0.5 mm → 走到两列正中间那条缝 → 竖着走到下一列开头外面 → 进 DIN
            s_ = 1 if y0 > 0 else -1
            cx0 = pcbnew.ToMM(a.GetPosition().x)
            cx1 = pcbnew.ToMM(b.GetPosition().x)
            xm = (cx0 + cx1) / 2
            ye, ye2 = y0 + s_ * 0.5, y1 + s_ * 0.5
            pts = [(x0, y0), (x0, ye), (xm, ye), (xm, ye2), (x1, ye2), (x1, y1)]
            pts = [p for k, p in enumerate(pts) if k == 0 or math.dist(p, pts[k - 1]) > 1e-6]
            B.track(pts, net, w, pcbnew.B_Cu)
    # 进线：半孔焊盘（−22.5°）→ 往里到 INNER_R → 沿圆弧 → 第一颗灯的 DIN（背面走，正面的圈不用断开）
    x1, y1 = pad_xy(leds[0], '4')
    B.via(x1, y1, 'LED_DIN', drill=VIA_IN_PAD[1], size=VIA_IN_PAD[0])
    a = EDGE_PADS[0][0]
    t = math.radians(a)
    pts = [((R - 0.5) * math.cos(t), (R - 0.5) * math.sin(t))] + arc(INNER_R, a, ang(x1, y1)) + [(x1, y1)]
    B.track(pts, 'LED_DIN', 0.12, pcbnew.B_Cu)


def power_vias(B):
    for fp in B.leds:
        for num in ('2', '3'):
            x, y = pad_xy(fp, num)
            B.via(x, y, '+5V_LED' if num == '2' else 'GND', drill=VIA_IN_PAD[1], size=VIA_IN_PAD[0])


def edge_pads(B):
    """边上的半孔焊盘：孔心正好在板边上，铣边后剩一半，焊到主板正面同样位置的焊盘上。"""
    for k, (a, net) in enumerate(EDGE_PADS):
        t = math.radians(a)
        fp = pcbnew.FOOTPRINT(B.b)
        fp.SetFPID(pcbnew.LIB_ID('Pendant', 'Castellated_1.0mm'))
        fp.SetReference(f'P{k + 1}')
        fp.SetValue(net)
        p = pcbnew.PAD(fp)
        p.SetNumber('1')
        p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        p.SetShape(pcbnew.PAD_SHAPE_OVAL)
        p.SetSize(V(1.2, 1.0))
        p.SetDrillSize(V(0.6, 0.6))
        p.SetLayerSet(pcbnew.PAD.PTHMask())
        fp.Add(p)
        B.b.Add(fp)
        fp.SetPosition(V(R * math.cos(t), R * math.sin(t)))
        fp.SetOrientationDegrees(-a)
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        for pad in fp.Pads():
            pad.SetNet(B.net(net))
            pad.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)


def antenna_keepout(B):
    x0, hy = ANT_KEEP
    z = pcbnew.ZONE(B.b)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(False)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowCopperPour(True)
    z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    for layer in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
        ls.AddLayer(layer)
    z.SetLayerSet(ls)
    ol = z.Outline()
    ol.NewOutline()
    for x, y in ((x0, -hy), (R + 1, -hy), (R + 1, hy), (x0, hy)):
        ol.Append(MM(x), MM(y))
    B.b.Add(z)


def main():
    B = LedBuilder()
    edge(B)
    ring(B)
    ring_count = len(B.leds)
    start, cols = matrix(B)
    bounds = []
    k = start
    for x, ys in cols:
        bounds.append((k, k + len(ys) - 1))
        k += len(ys)
    # 换行：上一行最后一颗 → 下一行第一颗
    pairs = [(bounds[r][1], bounds[r + 1][0]) for r in range(len(bounds) - 1)]
    chain_tracks(B, ring_count, pairs)
    power_vias(B)
    edge_pads(B)
    antenna_keepout(B)
    circle = [(R * math.cos(2 * math.pi * i / 120), R * math.sin(2 * math.pi * i / 120)) for i in range(120)]
    B.zone(pcbnew.In1_Cu, 'GND', circle)
    B.zone(pcbnew.In2_Cu, '+5V_LED', circle)
    B.zone(pcbnew.B_Cu, 'GND', circle)
    B.text('IF PENDANT LED v0.1', 0, 4.0, 0.8, pcbnew.B_SilkS)
    out = HERE / 'pendant_led.kicad_pcb'
    B.b.Save(str(out))
    board = pcbnew.LoadBoard(str(out))
    board.BuildConnectivity()
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(str(out))
    (HERE / 'parts_led.tsv').write_text('\n'.join('\t'.join(p) for p in B.parts), encoding='utf-8')
    print('saved', out.name, f'{len(B.leds)} 颗灯（圈 {ring_count} + 点阵 {len(B.leds) - ring_count}）')


if __name__ == '__main__':
    main()
