"""伊芙灯珠测试板（Eye Test Board v1）：用脚本生成 KiCad 电路板。

圆形 Ø150 mm（底部切平），4 层板：
  F.Cu  灯珠、元件、信号线    In1.Cu 整层地    In2.Cu 整层 5V    B.Cu 地 + 少量信号
内容：400 颗 WS2812B-2020（25 列 × 16 行，5 mm 间距，覆盖设计里全部 50 个表情用到的范围）
      + ESP32-S3-WROOM-1 模组 + USB-C（供电和下载程序）+ 3.3V 稳压 + 5V 电平转换。

用法（需要 KiCad 7 自带的 python3）：
  python3 build_board.py           # 生成 eye_test_board.kicad_pcb 和给自动布线用的 .dsn
之后用 freerouting 布 MCU 区的信号线，再运行 finish_board.py 出生产文件。
"""
import math
import pathlib

import pcbnew

HERE = pathlib.Path(__file__).resolve().parent
FP = '/usr/share/kicad/footprints'
MM = pcbnew.FromMM

BOARD_R = 75.0          # 板子半径
CHORD_Y = 66.0          # 底部切平的位置（天线贴着这条边）
COLS, ROWS, PITCH = 25, 16, 5.0
X0, Y0 = -60.0, -40.5   # 左上角灯珠中心
GRID_COL0, GRID_ROW0 = 3, 3   # 对应设计里 32×32 网格的第 3 列、第 3 行


def V(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


class Builder:
    def __init__(self):
        self.b = pcbnew.BOARD()
        self.b.SetCopperLayerCount(4)
        ds = self.b.GetDesignSettings()
        ds.SetCopperLayerCount(4)
        ds.m_TrackMinWidth = MM(0.15)
        ds.m_ViasMinSize = MM(0.45)
        ds.m_MinThroughDrill = MM(0.2)
        ds.m_CopperEdgeClearance = MM(0.3)
        nc = ds.m_NetSettings.m_DefaultNetClass
        nc.SetClearance(MM(0.15))
        nc.SetTrackWidth(MM(0.2))
        nc.SetViaDiameter(MM(0.6))
        nc.SetViaDrill(MM(0.3))
        self.nets = {}
        self.parts = []      # (ref, value, footprint, lcsc, mpn)

    def net(self, name):
        if name not in self.nets:
            n = pcbnew.NETINFO_ITEM(self.b, name)
            self.b.Add(n)
            self.nets[name] = n
        return self.nets[name]

    def place(self, lib, name, ref, value, x, y, rot=0, pads=None, lcsc='', mpn=''):
        fp = pcbnew.FootprintLoad(f'{FP}/{lib}.pretty', name)
        fp.SetReference(ref)
        fp.SetValue(value)
        self.b.Add(fp)
        fp.SetPosition(V(x, y))
        fp.SetOrientationDegrees(rot)
        fp.Reference().SetVisible(False)
        for pad in fp.Pads():
            n = (pads or {}).get(pad.GetNumber())
            if n:
                pad.SetNet(self.net(n))
        if not name.startswith('MountingHole'):
            self.parts.append((ref, value, name, lcsc, mpn))
        return fp

    def track(self, pts, net, width=0.2, layer=pcbnew.F_Cu, lock=True):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(self.b)
            t.SetStart(V(x0, y0))
            t.SetEnd(V(x1, y1))
            t.SetWidth(MM(width))
            t.SetLayer(layer)
            t.SetNet(self.net(net))
            t.SetLocked(lock)
            self.b.Add(t)

    def via(self, x, y, net, drill=0.3, size=0.6, lock=True):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(V(x, y))
        v.SetDrill(MM(drill))
        v.SetWidth(MM(size))
        v.SetNet(self.net(net))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetLocked(lock)
        self.b.Add(v)

    def zone(self, layer, net, pts, prio=0):
        z = pcbnew.ZONE(self.b)
        z.SetLayer(layer)
        z.SetNet(self.net(net))
        ol = z.Outline()
        ol.NewOutline()
        for x, y in pts:
            ol.Append(MM(x), MM(y))
        z.SetLocalClearance(MM(0.25))
        z.SetMinThickness(MM(0.2))
        z.SetThermalReliefGap(MM(0.25))
        z.SetThermalReliefSpokeWidth(MM(0.35))
        z.SetAssignedPriority(prio)
        self.b.Add(z)

    def outline_pts(self, inset=0.0, steps=240):
        r = BOARD_R - inset
        cy = CHORD_Y - inset
        a0 = math.asin(cy / r)                      # 弦的两个端点对应的角度（y 向下为正）
        pts = []
        for i in range(steps + 1):
            a = a0 - (math.pi + 2 * a0) * i / steps   # 从右下端点沿上方绕到左下端点（y 向下，角度递减）
            pts.append((r * math.cos(a), r * math.sin(a)))
        return pts

    def edge(self):
        pts = self.outline_pts()
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            s = pcbnew.PCB_SHAPE(self.b)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(V(x0, y0))
            s.SetEnd(V(x1, y1))
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetWidth(MM(0.1))
            self.b.Add(s)

    def text(self, s, x, y, size=1.5, layer=pcbnew.F_SilkS):
        t = pcbnew.PCB_TEXT(self.b)
        t.SetText(s)
        t.SetPosition(V(x, y))
        t.SetLayer(layer)
        t.SetTextSize(V(size, size))
        t.SetTextThickness(MM(size * 0.15))
        if layer == pcbnew.B_SilkS:
            t.SetMirrored(True)
        self.b.Add(t)


def led_grid(B, mini=False):
    """400 颗灯珠按蛇形串起来：从右下角开始，最下一行从右往左，上一行从左往右……
    灯珠之间的数据线、每颗灯珠到地层 / 5V 层的过孔、每颗灯珠旁边的 100nF 电容，全部由脚本精确放置。"""
    order = []                                   # 串联顺序：(列, 行)
    for k, j in enumerate(range(ROWS - 1, -1, -1)):
        cols = range(COLS - 1, -1, -1) if k % 2 == 0 else range(COLS)
        order += [(i, j) for i in cols]
    leds = {}
    n = 0
    for idx, (i, j) in enumerate(order):
        x, y = X0 + PITCH * i, Y0 + PITCH * j
        r2l = (ROWS - 1 - j) % 2 == 0            # 这一行从右往左走
        rot = 0 if r2l else 180
        din, dout = f'L{idx}', f'L{idx + 1}'
        pads = {'3': din, '1': dout if idx < len(order) - 1 else '', '4': '+5V', '2': 'GND'}
        ref = f'D{idx + 1}'
        if mini:                                 # 主控区布线用的小板：只放第一颗灯珠，且只接数据输入脚
            if idx == 0:
                B.place('LED_SMD', 'LED_WS2812B-2020_PLCC4_2.0x2.0mm', ref, 'WS2812B-2020', x, y, rot, {'3': din})
            continue
        fp = B.place('LED_SMD', 'LED_WS2812B-2020_PLCC4_2.0x2.0mm', ref, 'WS2812B-2020', x, y, rot, pads,
                     lcsc='C52917434', mpn='WS2812B-2020-V6')
        leds[(i, j)] = (fp, x, y, r2l)
        # 右上的电源脚 → 上方过孔；左下的电源脚 → 下方过孔
        top_net, bot_net = ('+5V', 'GND') if r2l else ('GND', '+5V')
        B.track([(x + 0.92, y - 0.55), (x + 0.92, y - 1.6)], top_net, 0.3)
        B.via(x + 0.92, y - 1.6, top_net)
        B.track([(x - 0.92, y + 0.55), (x - 0.92, y + 1.6)], bot_net, 0.3)
        B.via(x - 0.92, y + 1.6, bot_net)
        # 去耦电容：放在灯珠右上方，一端接上方过孔，另一端自己打一个过孔到另一层
        if not (i == COLS - 1 and j == 0):       # 右上角那颗没地方放（太靠近板边）
            n += 1
            other = bot_net
            B.place('Capacitor_SMD', 'C_0402_1005Metric', f'C{100 + n}', '100nF', x + 2.5, y - 1.6, 0,
                    {'1': top_net, '2': other}, lcsc='C1525', mpn='0402 100nF 16V X7R')
            B.track([(x + 1.22, y - 1.6), (x + 2.02, y - 1.6)], top_net, 0.3)
            B.track([(x + 2.98, y - 1.6), (x + 3.9, y - 1.6)], other, 0.3)
            B.via(x + 3.9, y - 1.6, other)
    if mini:
        return order
    # 数据线
    for idx in range(len(order) - 1):
        (i0, j0), (i1, j1) = order[idx], order[idx + 1]
        _, x, y, r2l = leds[(i0, j0)]
        net = f'L{idx + 1}'
        if j0 == j1:                              # 同一行相邻两颗
            d = -1 if r2l else 1
            a = (x + d * 0.92, y + (-0.55 if r2l else 0.55))
            b_ = (x + d * 4.08, y + (0.55 if r2l else -0.55))
            B.track([a, (a[0] + d * 0.58, a[1]), (b_[0] - d * 1.48, b_[1]), b_], net)
        elif r2l:                                 # 左边转弯：往上接上一行
            B.track([(x - 0.92, y - 0.55), (x - 2.0, y - 0.55), (x - 2.0, y - 5.55), (x - 0.92, y - 5.55)], net)
        else:                                     # 右边转弯
            B.track([(x + 0.92, y + 0.55), (x + 4.6, y + 0.55), (x + 4.6, y - 4.45), (x + 0.92, y - 4.45)], net)
    return order


def mcu(B):
    """主控、USB、稳压、电平转换、按键。这部分的连线交给自动布线。"""
    usb = {'A4': '+5V', 'B4': '+5V', 'A9': '+5V', 'B9': '+5V', 'A1': 'GND', 'B1': 'GND', 'A12': 'GND', 'B12': 'GND',
           'S1': 'GND', 'A5': 'CC1', 'B5': 'CC2', 'A6': 'D+', 'B6': 'D+', 'A7': 'D-', 'B7': 'D-'}
    B.place('Connector_USB', 'USB_C_Receptacle_HRO_TYPE-C-31-M-12', 'J1', 'USB-C', -26, 63.0, 0, usb,
            lcsc='C165948', mpn='TYPE-C-31-M-12')
    # USB-C 的两个 D- 脚夹在两个 D+ 脚中间：先在插座下方把两个 D- 连起来，打孔到背面，剩下的交给自动布线
    B.track([(-26.75, 58.95), (-26.75, 59.95), (-25.75, 59.95), (-25.75, 58.95)], 'D-', 0.2)
    B.track([(-26.25, 59.95), (-26.25, 60.9)], 'D-', 0.2)
    B.via(-26.25, 60.9, 'D-')
    B.place('Resistor_SMD', 'R_0402_1005Metric', 'R3', '5.1k', -31.5, 56.5, 90, {'1': 'CC1', '2': 'GND'}, 'C25905', '0402 5.1kΩ 1%')
    B.place('Resistor_SMD', 'R_0402_1005Metric', 'R4', '5.1k', -20.5, 56.5, 90, {'1': 'CC2', '2': 'GND'}, 'C25905', '0402 5.1kΩ 1%')
    for ref, x, y in (('C1', -36.0, 52.0), ('C2', -16.5, 52.0)):
        B.place('Capacitor_SMD', 'C_0805_2012Metric', ref, '22uF', x, y, 90, {'1': '+5V', '2': 'GND'}, 'C45783', '0805 22µF 25V X5R')
    for ref, x, y in (('C11', -68.0, 8.0), ('C12', 68.0, 8.0), ('C13', -40.0, 40.2), ('C14', 48.0, 40.2)):
        B.place('Capacitor_SMD', 'C_0805_2012Metric', ref, '22uF', x, y, 90 if abs(x) > 60 else 0,
                {'1': '+5V', '2': 'GND'}, 'C45783', '0805 22µF 25V X5R')
    B.place('Package_TO_SOT_SMD', 'SOT-223-3_TabPin2', 'U1', 'AMS1117-3.3', -7.0, 49.0, 0, {'1': 'GND', '2': '+3V3', '3': '+5V'},
            'C6186', 'AMS1117-3.3')
    B.place('Capacitor_SMD', 'C_0805_2012Metric', 'C4', '10uF', -14.0, 49.0, 90, {'1': '+5V', '2': 'GND'}, 'C15850', '0805 10µF 25V X5R')
    B.place('Capacitor_SMD', 'C_0805_2012Metric', 'C5', '22uF', -3.5, 55.5, 90, {'1': '+3V3', '2': 'GND'}, 'C45783', '0805 22µF 25V X5R')
    esp = {'1': 'GND', '40': 'GND', '41': 'GND', '2': '+3V3', '3': 'EN', '4': 'LED_DATA', '13': 'D-', '14': 'D+', '27': 'IO0'}
    u2 = B.place('RF_Module', 'ESP32-S3-WROOM-1', 'U2', 'ESP32-S3-WROOM-1-N16R8', 10.0, 53.0, 180, esp, 'C2913202', 'ESP32-S3-WROOM-1-N16R8')
    # 封装自带的散热孔是 0.2 mm，比嘉立创免费的最小孔（0.3 mm）还小：去掉，换成 4 个 0.3 mm 的过孔
    for pad in list(u2.Pads()):
        if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
            u2.Remove(pad)
    for dx, dy in ((-2.9, 1.76), (-0.1, 1.76), (-2.9, 3.16), (-0.1, 3.16)):
        B.via(10.0 - dx, 53.0 - dy, 'GND')
    B.place('Capacitor_SMD', 'C_0805_2012Metric', 'C7', '10uF', 25.0, 58.6, 0, {'1': '+3V3', '2': 'GND'}, 'C15850', '0805 10µF 25V X5R')
    B.place('Capacitor_SMD', 'C_0402_1005Metric', 'C8', '100nF', 22.0, 59.2, 0, {'1': '+3V3', '2': 'GND'}, 'C1525', '0402 100nF')
    B.place('Resistor_SMD', 'R_0402_1005Metric', 'R1', '10k', 23.5, 54.6, 90, {'1': '+3V3', '2': 'EN'}, 'C25744', '0402 10kΩ 1%')
    B.place('Capacitor_SMD', 'C_0402_1005Metric', 'C9', '1uF', 26.5, 54.6, 90, {'1': 'EN', '2': 'GND'}, 'C52923', '0402 1µF 16V')
    B.place('Button_Switch_SMD', 'SW_Push_1P1T_XKB_TS-1187A', 'SW2', 'RESET', 40.0, 55.0, 0, {'1': 'EN', '2': 'GND'}, 'C318884', 'TS-1187A-B-A-B')
    B.place('Button_Switch_SMD', 'SW_Push_1P1T_XKB_TS-1187A', 'SW1', 'BOOT', -9.0, 41.8, 0, {'1': 'IO0', '2': 'GND'}, 'C318884', 'TS-1187A-B-A-B')
    B.place('Resistor_SMD', 'R_0402_1005Metric', 'R5', '10k', -2.5, 40.6, 0, {'1': '+3V3', '2': 'IO0'}, 'C25744', '0402 10kΩ 1%')
    # 3.3V 的数据信号升到 5V 再进灯珠（WS2812 要求高电平 ≥ 0.7 × 5V）
    B.place('Package_TO_SOT_SMD', 'SOT-23-5', 'U3', '74AHCT1G125', 30.0, 46.0, 0,
            {'1': 'GND', '2': 'LED_DATA', '3': 'GND', '4': 'LED_Y', '5': '+5V'}, '', 'SN74AHCT1G125DBVR')
    B.place('Capacitor_SMD', 'C_0402_1005Metric', 'C10', '100nF', 30.0, 43.4, 0, {'1': '+5V', '2': 'GND'}, 'C1525', '0402 100nF')
    B.place('Resistor_SMD', 'R_0402_1005Metric', 'R2', '33R', 34.5, 46.95, 0, {'1': 'LED_Y', '2': 'L0'}, 'C25105', '0402WGF330JTCE')
    for ref, x, y in (('H1', -70.0, 0.0), ('H2', 70.0, 0.0), ('H3', 0.0, -68.5)):
        B.place('MountingHole', 'MountingHole_3.2mm_M3', ref, 'M3', x, y)


def fanout(B):
    """主控区每个接地 / 5V 的贴片焊盘旁边自动打一个过孔连到内层平面（自动布线不会做这一步）。
    按「先往元件外侧、再试八个方向」找一个不碰其他焊盘、过孔、板边、天线禁区的位置。"""
    pads = [p for fp in B.b.GetFootprints() if not fp.GetReference().startswith(('D', 'H'))
            and not (fp.GetReference().startswith('C') and int(fp.GetReference()[1:]) > 100) for p in fp.Pads()]
    boxes = []
    for p in pads:
        bb = p.GetBoundingBox()
        boxes.append((pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()), p.GetNetname(), p))
    vias = []

    def dist_box(x, y, b):
        dx = max(b[0] - x, 0, x - b[2])
        dy = max(b[1] - y, 0, y - b[3])
        return math.hypot(dx, dy)

    def ok(x, y, net, pad):
        if math.hypot(x, y) > BOARD_R - 1.2 or y > CHORD_Y - 1.2:
            return False
        if -63.5 <= x <= 65.5 and y < 37.6:                  # 灯珠区
            return False
        if -14.5 <= x <= 34.5 and y >= 59.2:                 # 天线禁区
            return False
        if 0.5 <= x <= 19.5 and 40.0 <= y <= 66.0:           # 模组底下不打孔
            return False
        for b in boxes:
            if b[5] is pad:
                continue
            if dist_box(x, y, b) < 0.3 + (0.2 if b[4] != net else 0.05):
                return False
        return all(math.hypot(x - vx, y - vy) >= 0.85 for vx, vy in vias)

    def path_ok(x0, y0, x1, y1, net, pad):
        for k in range(1, 10):
            x, y = x0 + (x1 - x0) * k / 10, y0 + (y1 - y0) * k / 10
            for b in boxes:
                if b[5] is not pad and b[4] != net and dist_box(x, y, b) < 0.25:
                    return False
        return True

    for p in pads:
        net = p.GetNetname()
        if net not in ('GND', '+5V') or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
            continue
        if p.GetParent().GetReference() == 'U2' and p.GetNumber() == '41':
            continue                                          # 模组散热焊盘：封装自带过孔
        px, py = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
        fx, fy = pcbnew.ToMM(p.GetParent().GetPosition().x), pcbnew.ToMM(p.GetParent().GetPosition().y)
        out = math.atan2(py - fy, px - fx) if (px, py) != (fx, fy) else 0.0
        half = max(pcbnew.ToMM(p.GetSize().x), pcbnew.ToMM(p.GetSize().y)) / 2
        placed = False
        for d in (half + 0.55, half + 0.9, half + 1.4, half + 2.0):
            for k in range(16):
                a = out + (k + 1) // 2 * (1 if k % 2 else -1) * math.pi / 8
                x, y = px + d * math.cos(a), py + d * math.sin(a)
                if ok(x, y, net, p) and path_ok(px, py, x, y, net, p):
                    B.track([(px, py), (x, y)], net, 0.3)
                    B.via(x, y, net)
                    vias.append((x, y))
                    placed = True
                    break
            if placed:
                break
        if not placed:
            print('fanout 失败：', p.GetParent().GetReference(), p.GetNumber(), net)


def keepout(B, pts, copper=False):
    z = pcbnew.ZONE(B.b)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowCopperPour(copper)
    z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    n = B.b.GetCopperLayerCount()                  # 板子有几层铜就禁几层（4 层板、6 层板都对）
    for layer in [pcbnew.F_Cu] + [pcbnew.In1_Cu + i for i in range(n - 2)] + [pcbnew.B_Cu]:
        ls.AddLayer(layer)
    z.SetLayerSet(ls)
    ol = z.Outline()
    ol.NewOutline()
    for x, y in pts:
        ol.Append(MM(x), MM(y))
    B.b.Add(z)


def main(mini=False):
    B = Builder()
    B.edge()
    led_grid(B, mini)
    mcu(B)
    fanout(B)
    # ESP32 模组自带的天线禁铜区不包含第二个内层，这里补一个覆盖所有铜层的（天线下方不能有任何铜）
    keepout(B, [(-14.0, 59.75), (34.0, 59.75), (34.0, 70.0), (-14.0, 70.0)], copper=True)
    if mini:
        # 灯珠区整块禁止走线，只在第一颗灯珠的数据输入脚（60.92, 35.05）下方留一个口子
        keepout(B, [(-64, -45), (67, -45), (67, 37.4), (61.6, 37.4), (61.6, 34.4), (60.3, 34.4), (60.3, 37.4), (-64, 37.4)])
    # 整层的地和 5V；B.Cu 也铺地
    full = B.outline_pts(inset=0.0, steps=120)
    B.zone(pcbnew.In1_Cu, 'GND', full)
    B.zone(pcbnew.In2_Cu, '+5V', full)
    B.zone(pcbnew.B_Cu, 'GND', full)
    B.text('IF EYE TEST BOARD v1', -38, 46, 1.6)
    B.text('USB 5V', -26, 54.6, 1.2)
    B.text('BOOT', -16.5, 41.8, 1.0)
    B.text('RESET', 40, 59.0, 1.0)
    B.text('IF / EVE  -  eye test board v1  -  400x WS2812B-2020  -  ESP32-S3', 0, 50, 1.6, pcbnew.B_SilkS)
    out = HERE / ('mcu_only.kicad_pcb' if mini else 'eye_test_board.kicad_pcb')
    B.b.Save(str(out))
    # 铺铜要在「从文件读回来的板子」上做（直接在新建的板子上填会崩溃）
    board = pcbnew.LoadBoard(str(out))
    board.BuildConnectivity()
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(str(out))
    dsn = out.with_suffix('.dsn')
    pcbnew.ExportSpecctraDSN(board, str(dsn))
    text = dsn.read_text(encoding='utf-8')
    for inner in ('In1.Cu', 'In2.Cu'):          # 内层是整层地 / 5V，不让自动布线在上面走线
        text = text.replace(f'(layer {inner}\n      (type signal)', f'(layer {inner}\n      (type power)')
    dsn.write_text(text, encoding='utf-8')
    if mini:
        return
    (HERE / 'parts.tsv').write_text('\n'.join('\t'.join(p) for p in B.parts), encoding='utf-8')
    print('saved', out.name, len(B.parts), 'parts')


if __name__ == '__main__':
    import sys
    main(mini='--mini' in sys.argv)
