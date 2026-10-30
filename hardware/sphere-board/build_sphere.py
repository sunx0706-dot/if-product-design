"""IF 球内主板（Sphere Board v0.1）：用脚本生成 KiCad 电路板。

圆形 Ø90 mm，装在球的中间，跟着球一起转。4 层板：
  F.Cu 元件和信号线    In1.Cu 整层地    In2.Cu 整层 3.3V    B.Cu 地 + 少量信号
板上有：ESP32-P4（主控，芯片里带 32 MB PSRAM）+ 16 MB 闪存；ESP32-C5 模组（双频 Wi-Fi 6 / 蓝牙，经 SDIO 接 P4）；
摄像头接口（MIPI CSI，树莓派 15 针排线）；8 路灯珠数据输出（3.3V → 5V）；滑环接口（5V 电源、I2S 声音、和底座的串口）；
USB-C 下载口。

ESP32-P4 周边电路照乐鑫官方 ESP32-P4X-Function-EV-Board（V1.7）原理图和《ESP32-P4 硬件设计指南》；
P4 和 C5 的 SDIO 引脚照 esp-hosted 的官方接法。芯片封装来自乐鑫官方 KiCad 库（lib/，CC-BY-SA 4.0）。

用法（需要 KiCad 7 自带的 python3）：
  python3 build_sphere.py           # 生成 sphere_board.kicad_pcb 和 sphere_board.dsn
  （用 freerouting 布 sphere_board.dsn，得到 sphere_board.ses）
  python3 finish_sphere.py sphere_board.ses
"""
import importlib.util
import math
import pathlib
import re

import pcbnew

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('base', HERE.parent / 'base-board' / 'build_base.py')
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
Builder, keepout, V, MM = base.Builder, base.keepout, base.V, base.MM
res, cap, circle_pts = base.res, base.cap, base.circle_pts

R = 45.0
C0402 = ('Capacitor_SMD', 'C_0402_1005Metric')
JST = 'Connector_JST'
P4X, P4Y = 0.0, 0.0                 # P4 放在正中间，转 180°（SDIO 脚朝右边的 C5，摄像头脚朝上）
C5X, C5Y = 28.0, 0.0                # C5 模组：横放，天线朝右边的板边（上方让给软板插座）


def load_new_fp(name):
    """乐鑫官方库是 KiCad 9 格式，KiCad 7 读不了：按文件里的焊盘重新建一个封装（焊盘位置、大小、形状不变）。"""
    t = (HERE / 'lib' / f'{name}.kicad_mod').read_text(encoding='utf-8')
    fp = pcbnew.FOOTPRINT(None)
    fp.SetFPID(pcbnew.LIB_ID('Espressif', name))
    for m in re.finditer(r'\(pad "([^"]*)" (\w+) (\w+)\s*\(at ([-\d. ]+)\)\s*\(size ([\d. ]+)\)', t):
        num, kind, shape, at, size = m.groups()
        a = [float(v) for v in at.split()]
        w, h = (float(v) for v in size.split())
        p = pcbnew.PAD(fp)
        p.SetNumber(num)
        p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        p.SetShape({'rect': pcbnew.PAD_SHAPE_RECT, 'oval': pcbnew.PAD_SHAPE_OVAL,
                    'roundrect': pcbnew.PAD_SHAPE_ROUNDRECT, 'circle': pcbnew.PAD_SHAPE_CIRCLE}[shape])
        p.SetSize(V(w, h))
        p.SetPosition(V(a[0], a[1]))
        p.SetPos0(V(a[0], a[1]))                 # 封装内的相对坐标：旋转、移动时以它为准
        if len(a) > 2:
            p.SetOrientationDegrees(a[2])
        ls = pcbnew.LSET()
        for layer in (pcbnew.F_Cu, pcbnew.F_Mask, pcbnew.F_Paste):
            ls.AddLayer(layer)
        p.SetLayerSet(ls)
        fp.Add(p)
    if name == 'ESP32-P4':
        # 中间散热焊盘原本是 9 块 2.1 mm 的方块（为了钢网分块开口）：铜皮合成一整块 7.5 mm，锡膏仍分 9 块
        for p in list(fp.Pads()):
            if p.GetNumber() == '105':
                ls = pcbnew.LSET()
                ls.AddLayer(pcbnew.F_Paste)
                p.SetLayerSet(ls)
                p.SetNumber('')
        ep = pcbnew.PAD(fp)
        ep.SetNumber('105')
        ep.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        ep.SetShape(pcbnew.PAD_SHAPE_RECT)
        ep.SetSize(V(7.5, 7.5))
        ep.SetPos0(V(0, 0))
        ls = pcbnew.LSET()
        ep.SetLayerSet(ls.AddLayer(pcbnew.F_Cu).AddLayer(pcbnew.F_Mask))
        fp.Add(ep)
        box = (-5.5, -5.5, 5.5, 5.5)
    else:
        box = (-9.55, -14.05, 10.05, 14.55)
    for layer, (x0, y0, x1, y1) in ((pcbnew.F_CrtYd, box), (pcbnew.F_Fab, box)):
        for (ax, ay), (bx, by) in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            s = pcbnew.FP_SHAPE(fp)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart0(V(ax, ay))
            s.SetEnd0(V(bx, by))
            s.SetLayer(layer)
            s.SetWidth(MM(0.05 if layer == pcbnew.F_CrtYd else 0.1))
            fp.Add(s)
    return fp


class SphereBuilder(Builder):
    def __init__(self):
        super().__init__()
        ds = self.b.GetDesignSettings()
        ds.m_TrackMinWidth = MM(0.1)
        ds.m_ViasMinSize = MM(0.5)
        ds.m_MinThroughDrill = MM(0.3)
        nc = ds.m_NetSettings.m_DefaultNetClass
        nc.SetClearance(MM(0.1))         # P4 引脚间距 0.35 mm，只能用细线（嘉立创 4 层板最小 0.09 mm）
        nc.SetTrackWidth(MM(0.127))
        nc.SetViaDiameter(MM(0.5))
        nc.SetViaDrill(MM(0.3))
        ds.m_HoleClearance = MM(0.2)

    def place_new(self, name, ref, value, x, y, rot, pads, lcsc='', mpn=''):
        fp = load_new_fp(name)
        fp.SetReference(ref)
        fp.SetValue(value)
        self.b.Add(fp)
        fp.SetPosition(V(x, y))
        fp.SetOrientationDegrees(rot)
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        for pad in fp.Pads():
            n = pads.get(pad.GetNumber())
            if n:
                pad.SetNet(self.net(n))
        self.parts.append((ref, value, name, lcsc, mpn))
        return fp


def pin_xy(fp, num):
    for p in fp.Pads():
        if p.GetNumber() == num:
            return pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
    raise KeyError(num)


P4_3V3 = ('9', '21', '62', '85', '96', '101', '102', '75', '77', '51')
P4_HP = ('26', '54', '76', '91')


def p4(B):
    pads = {'105': 'GND', '26': 'VDD_HP', '54': 'VDD_HP', '76': 'VDD_HP', '91': 'VDD_HP',
            '71': 'VDD_FLASH', '30': 'VDD_FLASH', '72': 'VDD_PSRAM', '59': 'VDD_PSRAM', '67': 'VDD_PSRAM',
            '73': 'VDD_MIPI', '41': 'VDD_MIPI', '74': 'VDDO4', '78': 'FB_DCDC', '79': 'EN_DCDC',
            '27': 'FLASH_CS', '28': 'FLASH_Q', '29': 'FLASH_WP', '31': 'FLASH_HOLD', '32': 'FLASH_CK', '33': 'FLASH_D',
            '34': 'DSI_REXT', '48': 'CSI_REXT', '42': 'CSI_D0N', '43': 'CSI_D0P', '44': 'CSI_CKP', '45': 'CSI_CKN',
            '46': 'CSI_D1N', '47': 'CSI_D1P', '52': 'USB_DM', '53': 'USB_DP', '99': 'XTAL_N', '100': 'XTAL_P',
            '103': 'CHIP_PU',
            # 和 C5 的 SDIO（esp-hosted 默认接法）、C5 复位 / 串口（C5 的程序由 P4 经 SDIO 远程升级，下载脚只接上拉）
            '15': 'SD_D0', '16': 'SD_D1', '17': 'SD_D2', '18': 'SD_D3', '19': 'SD_CLK', '20': 'SD_CMD',
            '98': 'C5_EN', '88': 'C5_RXD', '89': 'C5_TXD',
            # 摄像头
            '60': 'CAM_SCL', '61': 'CAM_SDA', '63': 'CAM_EN',
            # 声音（I2S，经滑环到底座）和底座串口
            '10': 'I2S_BCLK', '11': 'I2S_WS', '12': 'MIC_D0', '13': 'MIC_D1', '14': 'SPK_DATA',
            '4': 'TO_BASE', '5': 'FROM_BASE', '2': 'SYNC',
            # 6 路灯珠数据 + 2 个灯珠电源开关（前面两片、后面一片）
            '22': 'LED_D0', '23': 'LED_D1', '24': 'LED_D2', '25': 'LED_D3',
            '55': 'LED_D4', '56': 'LED_D5', '57': 'LED_PWR_F', '58': 'LED_PWR_B',
            '66': 'BOOT'}
    for n in P4_3V3:
        pads[n] = '+3V3'
    u = B.place_new('ESP32-P4', 'U3', 'ESP32-P4NRW32X', P4X, P4Y, 180, pads, 'C54540373', 'ESP32-P4NRW32X')
    for i in range(3):                           # 散热焊盘上 3×3 过孔到地层
        for j in range(3):
            B.via(P4X + (i - 1) * 2.7, P4Y + (j - 1) * 2.7, 'GND')
    return u


def decouple(B, u):
    """每个电源脚配一个 0.1 µF：电容沿芯片四边摆一圈、朝外放（内侧焊盘接电源脚，外侧焊盘打孔到地），
    电源脚先直着往外拉出引脚区再拐到电容，不会蹭到旁边的引脚。"""
    plan = [(n, '+3V3') for n in P4_3V3] + [(n, 'VDD_HP') for n in P4_HP] + \
           [('30', 'VDD_FLASH'), ('59', 'VDD_PSRAM'), ('67', 'VDD_PSRAM'), ('41', 'VDD_MIPI')]
    ring, jog, pv = 7.6, 5.7, 6.35          # 电容中心、拐弯处、3.3V 过孔离芯片中心的距离
    spans = {'L': [], 'R': [], 'T': [], 'B': []}
    taken = {'L': [], 'R': [], 'T': [], 'B': []}
    k = 100
    items = []
    for num, net in plan:
        x, y = pin_xy(u, num)
        x, y = x - P4X, y - P4Y
        side = 'R' if x > 4.5 else 'L' if x < -4.5 else 'T' if y < 0 else 'B'
        items.append([num, net, x, y, side, y if side in 'LR' else x])
    slot = {}
    for side in 'LRTB':                           # 每条边：挤在一起的电容整组居中排开（间距 1.1 mm），拐弯线互不交叉
        row = sorted((it for it in items if it[4] == side), key=lambda it: it[5])
        groups = [[it] for it in row]
        merged = True
        while merged:
            merged = False
            for g in range(len(groups) - 1):
                a, b = groups[g], groups[g + 1]
                ca = sum(it[5] for it in a) / len(a) + (len(a) - 1) * 0.55
                cb = sum(it[5] for it in b) / len(b) - (len(b) - 1) * 0.55
                if cb - ca < 1.1:
                    groups[g:g + 2] = [a + b]
                    merged = True
                    break
        for grp in groups:
            c = sum(it[5] for it in grp) / len(grp)
            for n, it in enumerate(grp):
                slot[it[0]] = c + (n - (len(grp) - 1) / 2) * 1.1
    for num, net, x, y, side, along in sorted(items, key=lambda it: int(it[0])):
        t = slot[num]
        if abs(t) > 5.2:
            raise RuntimeError(f'P4 第 {num} 脚的电容排到芯片外面去了')
        sx, sy = {'R': (1, 0), 'L': (-1, 0), 'T': (0, -1), 'B': (0, 1)}[side]
        def at(r, a):                              # 「离中心 r、沿边 a」→ 板上坐标
            return (P4X + (sx * r if sx else a), P4Y + (sy * r if sy else a))
        rot = {'R': 0, 'L': 180, 'T': 90, 'B': 270}[side]
        k += 1
        cx, cy = at(ring, t)
        B.place(*C0402, f'C{k}', '100nF', cx, cy, rot, {'1': net, '2': 'GND'}, 'C1525', '0402 100nF 16V')
        lo, hi = min(along, t) - 0.15, max(along, t) + 0.15
        if any(lo < h and l < hi for l, h, n in spans[side] if n != net):
            raise RuntimeError(f'P4 第 {num} 脚的拐弯线会碰到别的电源线')
        spans[side].append((lo, hi, net))
        pts = [(P4X + x, P4Y + y), at(jog, along)]
        if abs(t - along) > 1e-6:
            pts.append(at(jog, t))
        pts.append(at(ring - 0.48, t))
        B.track(pts, net, 0.2)
        if net == '+3V3':                          # 3.3V 是内层整片：在电源脚和电容之间打孔连上去
            B.via(*at(pv, t), '+3V3')
        g = at(ring + 0.48, t)
        v = at(ring + 1.25, t)
        B.track([g, v], 'GND', 0.25)
        B.via(*v, 'GND')
    return k


def p4_support(B, u):
    # 外部 DCDC 给 P4 内核供电（VDD_HP，约 1.1 V，电压由 P4 自己通过 FB_DCDC 调）——照官方 TLV62569 电路
    B.place('Package_TO_SOT_SMD', 'SOT-23-5', 'U2', 'TLV62569', -11.0, 13.0, 0,
            {'1': 'EN_DCDC', '2': 'GND', '3': 'SW_HP', '4': '+3V3', '5': 'FB_DCDC'}, '', 'TLV62569DBVR')
    B.place('Inductor_SMD', 'L_1008_2520Metric', 'L2', '2.2uH', -11.0, 17.0, 0, {'1': 'SW_HP', '2': 'VDD_HP'}, '',
            '2.2µH 1008 ≥2A')
    res(B, 'R5', '499k', -7.5, 15.5, 90, 'VDD_HP', 'FB_DCDC', '')
    res(B, 'R6', '499k', -7.5, 18.5, 90, 'FB_DCDC', 'GND', '')
    B.place(*C0402, 'C6', '22pF', -6.0, 15.5, 90, {'1': 'VDD_HP', '2': 'FB_DCDC'}, 'C1555', '0402 22pF 50V')
    cap(B, 'C7', '22uF', -14.5, 17.0, 90, 'VDD_HP')
    cap(B, 'C8', '10uF', -14.5, 13.0, 90, '+3V3')
    # 40 MHz 晶振
    B.place('Crystal', 'Crystal_SMD_3225-4Pin_3.2x2.5mm', 'Y1', '40MHz', 5.0, 12.0, 0,
            {'1': 'XTAL_P', '2': 'GND', '3': 'XTAL_N', '4': 'GND'}, '', '40MHz 3225 CL15pF ±10ppm')
    B.place(*C0402, 'C9', '22pF', 2.3, 12.0, 90, {'1': 'XTAL_P', '2': 'GND'}, 'C1555', '0402 22pF 50V')
    B.place(*C0402, 'C10', '22pF', 7.7, 12.0, 90, {'1': 'XTAL_N', '2': 'GND'}, 'C1555', '0402 22pF 50V')
    # 16 MB 闪存（3.3 V，由 P4 的 VDDO_FLASH 供电）
    B.place('Package_SO', 'SOIC-8_5.23x5.23mm_P1.27mm', 'U4', 'GD25Q128ESIG', 7.0, -17.0, 0,
            {'1': 'FLASH_CS', '2': 'FLASH_Q', '3': 'FLASH_WP', '4': 'GND', '5': 'FLASH_D', '6': 'FLASH_CK',
             '7': 'FLASH_HOLD', '8': 'VDD_FLASH'}, '', 'GD25Q128ESIGR')
    res(B, 'R7', '10k', -1.0, -19.0, 0, 'VDD_FLASH', 'FLASH_CS', 'C25744')
    B.place(*C0402, 'C11', '1uF', -1.0, -15.0, 0, {'1': 'VDD_FLASH', '2': 'GND'}, 'C52923', '0402 1µF 16V')
    B.place(*C0402, 'C12', '100nF', -1.0, -17.0, 0, {'1': 'VDD_FLASH', '2': 'GND'}, 'C1525', '0402 100nF 16V')
    # P4 内部稳压器输出：各接 1 µF；MIPI 那一路再加 10 nF
    B.place(*C0402, 'C13', '1uF', -10.8, 0.5, 0, {'1': 'VDD_PSRAM', '2': 'GND'}, 'C52923', '0402 1µF 16V')
    B.place(*C0402, 'C14', '1uF', -10.8, 1.7, 0, {'1': 'VDDO4', '2': 'GND'}, 'C52923', '0402 1µF 16V')
    B.place(*C0402, 'C15', '1uF', -10.8, 2.9, 0, {'1': 'VDD_FLASH', '2': 'GND'}, 'C52923', '0402 1µF 16V')
    B.place(*C0402, 'C16', '1uF', -10.8, 4.1, 0, {'1': 'VDD_MIPI', '2': 'GND'}, 'C52923', '0402 1µF 16V')
    B.place(*C0402, 'C17', '10nF', -0.5, -10.8, 90, {'1': 'VDD_MIPI', '2': 'GND'}, 'C15195', '0402 10nF 50V')
    # USB PHY 电源：10 nF + 0.1 µF + 4.7 µF
    B.place(*C0402, 'C18', '10nF', -4.4, -10.8, 90, {'1': '+3V3', '2': 'GND'}, 'C15195', '0402 10nF 50V')
    B.place(*C0402, 'C19', '100nF', -5.6, -10.8, 90, {'1': '+3V3', '2': 'GND'}, 'C1525', '0402 100nF 16V')
    B.place('Capacitor_SMD', 'C_0603_1608Metric', 'C20', '4.7uF', -7.2, -10.8, 90, {'1': '+3V3', '2': 'GND'}, '', '0603 4.7µF 10V')
    # MIPI 外接电阻
    res(B, 'R8', '4.02k', 1.9, -10.8, 90, 'DSI_REXT', 'GND', '')
    res(B, 'R9', '4.02k', -3.0, -12.8, 90, 'CSI_REXT', 'GND', '')
    # 上电复位：10k + 1µF；RESET / BOOT 按键（GPIO35 = 下载模式）
    res(B, 'R10', '10k', 11.0, 7.0, 0, '+3V3', 'CHIP_PU', 'C25744')
    B.place(*C0402, 'C21', '1uF', 11.0, 8.5, 0, {'1': 'CHIP_PU', '2': 'GND'}, 'C52923', '0402 1µF 16V')
    res(B, 'R11', '10k', -12.5, -1.5, 0, '+3V3', 'BOOT', 'C25744')
    B.place('Button_Switch_SMD', 'SW_Push_1P1T_XKB_TS-1187A', 'SW1', 'RESET', 17.0, 22.0, 0, {'1': 'CHIP_PU', '2': 'GND'},
            'C318884', 'TS-1187A-B-A-B')
    B.place('Button_Switch_SMD', 'SW_Push_1P1T_XKB_TS-1187A', 'SW2', 'BOOT', -24.0, 26.0, 0, {'1': 'BOOT', '2': 'GND'},
            'C318884', 'TS-1187A-B-A-B')


def power(B):
    """滑环送上来的 5V → 3.3V（2A）。USB 只用来下载程序，经二极管也能临时供电。"""
    B.place(JST, 'JST_PH_S4B-PH-SM4-TB_1x04-1MP_P2.00mm_Horizontal', 'J1', 'RING PWR', 0.0, 34.0, 180,
            {'1': '+5V', '2': '+5V', '3': 'GND', '4': 'GND'}, '', 'PH2.0 4P 卧贴')
    B.place(JST, 'JST_SH_SM08B-SRSS-TB_1x08-1MP_P1.00mm_Horizontal', 'J2', 'RING SIG', 22.0, -22.0, 0,
            {'1': 'I2S_BCLK', '2': 'I2S_WS', '3': 'MIC_D0', '4': 'MIC_D1', '5': 'SPK_DATA', '6': 'FROM_BASE', '7': 'TO_BASE',
             '8': 'SYNC'}, '', 'SH1.0 8P 卧贴')
    B.place('Package_TO_SOT_SMD', 'SOT-23-5', 'U1', 'TLV62569', -6.0, 23.0, 0,
            {'1': '+5V', '2': 'GND', '3': 'SW33', '4': '+5V', '5': 'FB33'}, '', 'TLV62569DBVR')
    B.place('Inductor_SMD', 'L_1008_2520Metric', 'L1', '2.2uH', -6.0, 27.0, 0, {'1': 'SW33', '2': '+3V3'}, '', '2.2µH 1008 ≥2A')
    res(B, 'R3', '453k', -2.0, 22.0, 90, '+3V3', 'FB33', '')       # 0.6 V × (1 + 453k/100k) = 3.32 V
    res(B, 'R4', '100k', -2.0, 25.0, 90, 'FB33', 'GND', 'C25741')
    B.place(*C0402, 'C5', '22pF', -0.5, 22.0, 90, {'1': '+3V3', '2': 'FB33'}, 'C1555', '0402 22pF 50V')
    cap(B, 'C1', '10uF', -10.0, 23.0, 90, '+5V')
    cap(B, 'C2', '22uF', -10.0, 27.0, 90, '+3V3')
    cap(B, 'C3', '22uF', -13.0, 27.0, 90, '+3V3')
    cap(B, 'C4', '10uF', 8.0, 25.0, 90, '+5V')
    x, y = -38.6, 14.0
    pads = {'A4': 'VBUS', 'B4': 'VBUS', 'A9': 'VBUS', 'B9': 'VBUS', 'A1': 'GND', 'B1': 'GND', 'A12': 'GND', 'B12': 'GND',
            'S1': 'GND', 'A5': 'CC1', 'B5': 'CC2', 'A6': 'USB_DP', 'B6': 'USB_DP', 'A7': 'USB_DM', 'B7': 'USB_DM'}
    B.place('Connector_USB', 'USB_C_Receptacle_HRO_TYPE-C-31-M-12', 'J3', 'USB-C', x, y, 270, pads, 'C165948', 'TYPE-C-31-M-12')
    # 插座转了 270°：局部 (dx, dy) → 板上 (x - dy, y + dx)
    def L(dx, dy):
        return x - dy, y + dx
    # D- 两个脚在后面绕一个 U 形连起来；被 U 包住的 D+ 脚和外面的 D+ 脚各打一个孔，在背面连起来
    B.track([L(-0.75, -4.05), L(-0.75, -5.9), L(0.25, -5.9), L(0.25, -4.05)], 'USB_DM', 0.2)
    B.track([L(-0.25, -5.9), L(-0.25, -6.4)], 'USB_DM', 0.2)
    B.via(*L(-0.25, -6.4), 'USB_DM')
    for dx in (-0.25, 0.75):
        B.track([L(dx, -4.05), L(dx, -5.1)], 'USB_DP', 0.2)
        B.via(*L(dx, -5.1), 'USB_DP')
    B.track([L(-0.25, -5.1), L(0.75, -5.1)], 'USB_DP', 0.2, pcbnew.B_Cu)
    for dx in (-2.45, 2.45):
        B.track([L(dx, -4.05), L(dx, -7.1)], 'VBUS', 0.4)
        B.via(*L(dx, -7.1), 'VBUS')
    B.track([L(-2.45, -7.1), L(2.45, -7.1)], 'VBUS', 0.4, pcbnew.B_Cu)
    res(B, 'R1', '5.1k', *L(-5.5, -6.5), 0, 'CC1', 'GND', 'C25905')
    res(B, 'R2', '5.1k', *L(5.5, -6.5), 0, 'CC2', 'GND', 'C25905')
    B.place('Diode_SMD', 'D_SOD-123', 'D1', 'B5819W', -29.0, 21.5, 0, {'1': '+5V', '2': 'VBUS'}, 'C8598', 'B5819W')


def wifi(B):
    """ESP32-C5 模组：SDIO 4 线接 P4（esp-hosted），CMD 和 4 根数据线必须有 51k 上拉。"""
    pads = {'1': 'GND', '28': 'GND', '29': 'GND', '2': '+3V3', '3': 'C5_EN', '10': 'SD_D0', '9': 'SD_D1', '14': 'SD_D2',
            '13': 'SD_D3', '11': 'SD_CLK', '12': 'SD_CMD', '15': 'C5_BOOT', '24': 'C5_RXD', '25': 'C5_TXD'}
    B.place_new('ESP32-C5-WROOM-1', 'U5', 'ESP32-C5-WROOM-1-N16R8', C5X, C5Y, 270, pads, 'C53054799', 'ESP32-C5-WROOM-1-N16R8')
    for i, net in enumerate(('SD_CMD', 'SD_D0', 'SD_D1', 'SD_D2', 'SD_D3')):
        res(B, f'R{20 + i}', '51k', 11.0, -4.0 + i * 1.3, 0, '+3V3', net, '')
    res(B, 'R25', '10k', 11.0, 3.0, 0, '+3V3', 'C5_EN', 'C25744')
    B.place(*C0402, 'C30', '1uF', 11.0, 4.3, 0, {'1': 'C5_EN', '2': 'GND'}, 'C52923', '0402 1µF 16V')
    res(B, 'R26', '10k', 11.0, 12.0, 90, '+3V3', 'C5_BOOT', 'C25744')
    cap(B, 'C31', '10uF', 16.0, -13.0, 0, '+3V3')
    B.place(*C0402, 'C32', '100nF', 16.0, -15.5, 0, {'1': '+3V3', '2': 'GND'}, 'C1525', '0402 100nF 16V')


def camera(B):
    """摄像头：树莓派标准 15 针 1.0 mm 排线（2 路 MIPI 数据 + 时钟 + I2C + 3.3V）。只在本地判断有没有人、人在哪。"""
    B.place('Connector_FFC-FPC', 'TE_1-84953-5_1x15-1MP_P1.0mm_Horizontal', 'J4', 'CAMERA', -6.0, -27.0, 180,
            {'1': 'GND', '2': 'CSI_D0N', '3': 'CSI_D0P', '4': 'GND', '5': 'CSI_D1N', '6': 'CSI_D1P', '7': 'GND',
             '8': 'CSI_CKN', '9': 'CSI_CKP', '10': 'GND', '11': 'CAM_EN', '13': 'CAM_SCL', '14': 'CAM_SDA', '15': '+3V3'},
            '', 'FPC 1.0mm 15P 卧贴（树莓派摄像头排线）')
    res(B, 'R12', '2.2k', -16.0, -21.0, 90, '+3V3', 'CAM_SCL', '')
    res(B, 'R13', '2.2k', -14.7, -21.0, 90, '+3V3', 'CAM_SDA', '')
    B.place(*C0402, 'C33', '100nF', -13.4, -21.0, 90, {'1': '+3V3', '2': 'GND'}, 'C1525', '0402 100nF 16V')


# 3 片软板的尾巴从各自竖脊的正下方垂下来，插座必须 120° 一个，放在板边、开口朝外。
# 板上角度（KiCad 坐标，从 +x 往 +y 转）：第 0 片 180°、第 1 片 300°、第 2 片 60°；
# 第 0、1 片之间的接缝（IF 的正前方，摄像头那边）在 240°，即板子左上方。
FLEX = (('J5', 180.0), ('J6', 300.0), ('J7', 60.0))
FLEX_R = 37.5


def leds(B):
    """灯珠数据：3.3V → 5V（74HCT245），每路串 33Ω，接到 3 片球面灯珠软板（每片 A、B 两路）。
    灯珠电源：两个 P 沟道 MOS 开关，前面两片（眼睛在这两片上）一个、后面一片一个。
    睡着时两个都断开：1830 颗灯珠不亮也要耗 3–5 W，断开后是 0；只亮眼睛时后面那片也可以断开。"""
    B.place('Package_SO', 'TSSOP-20_4.4x6.5mm_P0.65mm', 'U6', '74HCT245', -20.0, -2.0, 0,
            {'1': '+5V', '2': 'LED_D0', '3': 'LED_D1', '4': 'LED_D2', '5': 'LED_D3', '6': 'LED_D4', '7': 'LED_D5',
             '8': 'GND', '9': 'GND', '10': 'GND', '18': 'LED_Y0', '17': 'LED_Y1', '16': 'LED_Y2', '15': 'LED_Y3',
             '14': 'LED_Y4', '13': 'LED_Y5', '19': 'GND', '20': '+5V'}, '', '74HCT245PW')
    B.place(*C0402, 'C34', '100nF', -20.0, -6.2, 0, {'1': '+5V', '2': 'GND'}, 'C1525', '0402 100nF 16V')
    for i in range(6):                             # 3 片球面灯珠软板 × A、B 两路
        res(B, f'R{30 + i}', '33', -25.5 - (i % 2) * 2.2, -4.0 + (i // 2) * 1.6, 0, f'LED_Y{i}', f'LED_O{i}', 'C25105')
    # 插座（FPC 1.0 mm 6P，下接触）：地、B、A、5V、5V、地
    for k, (ref, a) in enumerate(FLEX):
        x, y = FLEX_R * math.cos(math.radians(a)), FLEX_R * math.sin(math.radians(a))
        pwr = 'LED5V_F' if k < 2 else 'LED5V_B'
        B.place('Connector_FFC-FPC', 'TE_84953-6_1x06-1MP_P1.0mm_Horizontal', ref, f'LED FLEX {k}', x, y, (90 - a) % 360,
                {'1': 'GND', '2': f'LED_O{2 * k + 1}', '3': f'LED_O{2 * k}', '4': pwr, '5': pwr, '6': 'GND'}, '',
                'FPC 1.0mm 6P 卧贴下接')
    # 灯珠电源开关：P4 输出高 → 2N7002 导通 → 把 AO3401A 的栅极拉低 → 5V 接通；P4 不管（上电、复位）时默认断开
    for q, (net, en, x, y) in enumerate((('LED5V_F', 'LED_PWR_F', -27.0, -14.0), ('LED5V_B', 'LED_PWR_B', 15.5, 14.0))):
        g = f'LED_G{q}'
        B.place('Package_TO_SOT_SMD', 'SOT-23', f'Q{1 + 2 * q}', 'AO3401A', x, y, 0, {'1': g, '2': '+5V', '3': net}, 'C15127', 'AO3401A')
        B.place('Package_TO_SOT_SMD', 'SOT-23', f'Q{2 + 2 * q}', '2N7002', x + 4.0, y, 0, {'1': en, '2': 'GND', '3': g}, 'C8545', '2N7002')
        res(B, f'R{40 + 2 * q}', '100k', x, y + 2.6, 0, '+5V', g, 'C25741')
        res(B, f'R{41 + 2 * q}', '100k', x + 4.0, y + 2.6, 0, en, 'GND', 'C25741')
    cap(B, 'C35', '22uF', -29.0, -9.0, 0, 'LED5V_F')
    cap(B, 'C36', '22uF', -25.0, -9.0, 0, 'LED5V_F')
    cap(B, 'C37', '22uF', 23.0, 20.0, 90, 'LED5V_B')


def fanout(B):
    """接地 / 3.3V 的贴片焊盘旁边打过孔连到内层平面（P4 的引脚除外：它们的电容已经打好孔）。"""
    pads = [p for fp in B.b.GetFootprints() for p in fp.Pads()]
    boxes = []
    for p in pads:
        bb = p.GetBoundingBox()
        boxes.append((pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()),
                      p.GetNetname(), p))
    vias = [(pcbnew.ToMM(v.GetPosition().x), pcbnew.ToMM(v.GetPosition().y)) for v in B.b.GetTracks() if isinstance(v, pcbnew.PCB_VIA)]
    segs = [(pcbnew.ToMM(t.GetStart().x), pcbnew.ToMM(t.GetStart().y), pcbnew.ToMM(t.GetEnd().x), pcbnew.ToMM(t.GetEnd().y), t.GetNetname())
            for t in B.b.GetTracks() if not isinstance(t, pcbnew.PCB_VIA)]

    def dist_box(x, y, b):
        return math.hypot(max(b[0] - x, 0, x - b[2]), max(b[1] - y, 0, y - b[3]))

    def dist_seg(x, y, sg):
        ax, ay, bx, by = sg[:4]
        L2 = (bx - ax) ** 2 + (by - ay) ** 2
        t = 0 if L2 == 0 else max(0, min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / L2))
        return math.hypot(x - ax - t * (bx - ax), y - ay - t * (by - ay))

    def ok(x, y, net, pad):
        if math.hypot(x, y) > R - 1.2:
            return False
        if ANTENNA[0][0] - 0.5 < x < ANTENNA[1][0] + 0.5 and ANTENNA[0][1] - 0.5 < y < ANTENNA[2][1] + 0.5:
            return False
        if abs(x - P4X) < 5.6 and abs(y - P4Y) < 5.6:
            return False
        for b in boxes:
            if b[5] is not pad and dist_box(x, y, b) < 0.25 + (0.2 if b[4] != net else 0.05):
                return False
        for sg in segs:
            if sg[4] != net and dist_seg(x, y, sg) < 0.5:
                return False
        for hx, hy in HOLES:
            if math.hypot(x - hx, y - hy) < 3.6:
                return False
        return all(math.hypot(x - vx, y - vy) >= 0.75 for vx, vy in vias)

    def path_ok(x0, y0, x1, y1, net, pad):
        for k in range(1, 10):
            x, y = x0 + (x1 - x0) * k / 10, y0 + (y1 - y0) * k / 10
            for b in boxes:
                if b[5] is not pad and b[4] != net and dist_box(x, y, b) < 0.25:
                    return False
        return True

    for p in pads:
        net = p.GetNetname()
        ref = p.GetParent().GetReference()
        if net not in ('GND', '+3V3') or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD or ref == 'U3':
            continue
        if ref.startswith('C1') and len(ref) == 4 and ref[1] == '1' and int(ref[1:]) > 100:
            continue                                   # P4 去耦电容：已经连好
        px, py = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
        fx, fy = pcbnew.ToMM(p.GetParent().GetPosition().x), pcbnew.ToMM(p.GetParent().GetPosition().y)
        out = math.atan2(py - fy, px - fx) if (abs(px - fx) + abs(py - fy)) > 1e-3 else 0.0
        half = max(pcbnew.ToMM(p.GetSize().x), pcbnew.ToMM(p.GetSize().y)) / 2
        done = False
        for d in (half + 0.5, half + 0.8, half + 1.2, half + 1.8, half + 2.6):
            for k in range(16):
                a = out + (k + 1) // 2 * (1 if k % 2 else -1) * math.pi / 8
                x, y = px + d * math.cos(a), py + d * math.sin(a)
                if ok(x, y, net, p) and path_ok(px, py, x, y, net, p):
                    B.track([(px, py), (x, y)], net, 0.25)
                    B.via(x, y, net)
                    vias.append((x, y))
                    done = True
                    break
            if done:
                break
        if not done:
            print('fanout 失败：', ref, p.GetNumber(), net)


POWER_NETS = {'+5V': 0.6, 'LED5V_F': 0.6, 'LED5V_B': 0.5, 'SW33': 0.6, 'SW_HP': 0.5, 'VDD_HP': 0.4, 'VBUS': 0.3, 'VDD_PSRAM': 0.25, 'VDD_FLASH': 0.25,
              'VDD_MIPI': 0.25}


HOLES = [(40.0 * math.cos(math.radians(a)), 40.0 * math.sin(math.radians(a))) for a in (-125, 25, 120)]
ANTENNA = [(C5X + 6.9, C5Y - 9.5), (C5X + 14.5, C5Y - 9.5), (C5X + 14.5, C5Y + 10.0), (C5X + 6.9, C5Y + 10.0)]   # 模组转了 270°


def main():
    B = SphereBuilder()
    base.R = R
    base.edge(B)
    u = p4(B)
    p4_support(B, u)
    decouple(B, u)
    power(B)
    wifi(B)
    camera(B)
    leds(B)
    for i, (x, y) in enumerate(HOLES):
        B.place('MountingHole', 'MountingHole_3.2mm_M3', f'H{i + 1}', 'M3', x, y)
    fanout(B)
    keepout(B, ANTENNA, copper=True)
    base.edge_ring(B)
    full = circle_pts(R, 120)
    B.zone(pcbnew.In1_Cu, 'GND', full)
    B.zone(pcbnew.In2_Cu, '+3V3', full)
    B.zone(pcbnew.B_Cu, 'GND', full)
    B.text('IF SPHERE v0.1', 22.0, 14.0, 1.2)
    B.text('CAMERA', -6.0, -19.5, 1.0)
    B.text('USB', -31.0, 9.0, 1.0)
    B.text('BOOT', -24.0, 30.5, 1.0)
    B.text('RESET', 17.0, 26.5, 1.0)
    B.text('IF / EVE  -  sphere board v0.1  -  ESP32-P4 + ESP32-C5', 0, 0, 1.4, pcbnew.B_SilkS)
    out = HERE / 'sphere_board.kicad_pcb'
    B.b.Save(str(out))
    board = pcbnew.LoadBoard(str(out))
    board.BuildConnectivity()
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(str(out))
    dsn = out.with_suffix('.dsn')
    pcbnew.ExportSpecctraDSN(board, str(dsn))
    text = dsn.read_text(encoding='utf-8')
    for inner in ('In1.Cu', 'In2.Cu'):
        text = text.replace(f'(layer {inner}\n      (type signal)', f'(layer {inner}\n      (type power)')
    classes = ''.join(f'\n    (class pw_{i} "{n}"\n      (circuit\n        (use_via "Via[0-3]_500:300_um")\n      )\n      (rule\n        (width {int(w * 1000)})\n        (clearance 150)\n      )\n    )'
                      for i, (n, w) in enumerate(POWER_NETS.items()))
    i = text.index('    (class kicad_default')
    text = text[:i] + classes.lstrip('\n') + '\n' + text[i:]
    dsn.write_text(text, encoding='utf-8')
    (HERE / 'parts.tsv').write_text('\n'.join('\t'.join(p) for p in B.parts), encoding='utf-8')
    print('saved', out.name, len(B.parts), 'parts')
    return B


if __name__ == '__main__':
    main()
