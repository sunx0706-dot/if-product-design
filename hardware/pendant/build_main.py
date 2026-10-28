"""挂坠主板（Pendant Main Board v0.1）：用脚本生成 KiCad 电路板。

圆形 Ø34 mm、底边切平（USB-C 在这里），4 层板。装在挂坠里时：元件面朝后（朝电池），光面朝前，灯板平贴在光面上。
这份脚本按「看元件面」画：F.Cu 是元件面，B.Cu 是贴灯板的光面。从正面看到的左右，在这里是反的
（灯板上右边的天线空格、半孔焊盘，在这里都在左边）。
  F.Cu 元件和信号线        In1.Cu 整层地        In2.Cu 整层 3.3V        B.Cu 地 + 接灯板的 6 个焊盘 + 少量信号

板上有：ESP32-S3R8（芯片内 8 MB PSRAM）+ 16 MB 闪存 + 40 MHz 晶振 + 贴片天线（照乐鑫官方 ESP32-S3 参考电路）；
USB-C（充电、下载）；充电（USB 和无线充接收两路，充满自动停）；3.3V 稳压；给灯板的 5V 升压（带电源开关，不亮时彻底断电）；
数据 3.3V → 5V；2 颗 I2S 数字麦克风 + I2S 功放（小喇叭）；线性振动马达驱动；三轴加速度计（拿起来亮屏）；按键（圆顶按下去）。
电池、喇叭、振动马达、无线充线圈都是外接件，焊在板边的焊盘上。

用法（KiCad 7 自带的 python3）：
  python3 build_main.py        → pendant_main.kicad_pcb、pendant_main.dsn
  （用 freerouting 布 pendant_main.dsn → pendant_main.ses）
  python3 finish.py main pendant_main.ses
"""
import importlib.util
import math
import pathlib

import pcbnew

HERE = pathlib.Path(__file__).resolve().parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


eye = _load('eye', HERE.parent / 'eye-test-board' / 'build_board.py')
led = _load('led', HERE / 'build_led.py')
Builder, V, MM = eye.Builder, eye.V, eye.MM

R = 17.0                      # 板子半径
CHORD_Y = 14.5                # 底边切平
BATTERY = (-10.0, -14.5, 10.0, 5.0)   # 电池（约 20 × 20 × 5 mm，150 mAh）压在元件面上的范围：这里只能放矮的元件（≤ 1.2 mm）
ANT_X, ANT_KEEP_X, ANT_KEEP_Y = -15.3, -13.4, 2.6     # 天线（看元件面在左边）和禁区
MIC_ANGLES = (-82.5, -97.5)   # 两颗麦克风的进声孔：在灯板两颗状态灯中间，正上方（声音从挂坠顶上的孔进来）
MIC_PORT_R = 15.5

R0402, C0402, C0603, C0805 = (('Resistor_SMD', 'R_0402_1005Metric'), ('Capacitor_SMD', 'C_0402_1005Metric'),
                              ('Capacitor_SMD', 'C_0603_1608Metric'), ('Capacitor_SMD', 'C_0805_2012Metric'))
CAP_LCSC = {'100nF': ('C1525', '0402 100nF 16V'), '1uF': ('C52923', '0402 1µF 16V'), '10nF': ('C15195', '0402 10nF 50V'),
            '10uF': ('C19702', '0603 10µF 10V'), '15pF': ('C1548', '0402 15pF 50V'), '4.7uF': ('C23733', '0603 4.7µF 10V')}


def mirror(x, y):
    """灯板（从正面看）的坐标 → 这块板（看元件面）的坐标：左右翻过来。"""
    return -x, y


class MainBuilder(Builder):
    def __init__(self):
        super().__init__()
        ds = self.b.GetDesignSettings()
        ds.m_TrackMinWidth = MM(0.1)
        ds.m_ViasMinSize = MM(0.4)
        ds.m_ViasMinAnnularWidth = MM(0.1)
        ds.m_MinThroughDrill = MM(0.2)
        ds.m_HoleClearance = MM(0.2)
        ds.m_CopperEdgeClearance = MM(0.3)
        nc = ds.m_NetSettings.m_DefaultNetClass
        nc.SetClearance(MM(0.1))           # S3 引脚间距 0.4 mm
        nc.SetTrackWidth(MM(0.12))
        nc.SetViaDiameter(MM(0.4))
        nc.SetViaDrill(MM(0.2))
        self.boxes = []                    # 已经放下的元件（外框），自动摆放时避开

    def put(self, lib, name, ref, value, x, y, rot, pads, lcsc='', mpn=''):
        fp = self.place(lib, name, ref, value, x, y, rot, pads, lcsc, mpn)
        fp.Value().SetVisible(False)
        self.boxes.append((ref, box_of(fp)))
        return fp

    def near(self, lib, name, ref, value, x, y, pads, lcsc='', mpn='', rot=0, avoid_battery=False, gap=0.05):
        """放在 (x, y) 附近第一个不和别人重叠、在板子里面的地方（由近到远一圈圈找）。"""
        fp = self.place(lib, name, ref, value, x, y, rot, pads, lcsc, mpn)
        fp.Value().SetVisible(False)
        for d in [0] + [0.2 * k for k in range(1, 90)]:
            n = max(1, int(2 * math.pi * d / 0.2))
            for k in range(n):
                a = 2 * math.pi * k / n
                fp.SetPosition(V(x + d * math.cos(a), y + d * math.sin(a)))
                for r in (rot, rot + 90):                   # 横着放不下就竖着放
                    fp.SetOrientationDegrees(r)
                    bb = box_of(fp)
                    if fits(bb, avoid_battery) and not any(overlap(bb, o, gap) for _, o in self.boxes):
                        self.boxes.append((ref, bb))
                        return fp
        raise RuntimeError(f'{ref} 找不到地方放')


def box_of(fp):
    """元件外框：用封装里画的「占地框」（courtyard），没有就用焊盘的外框。"""
    try:
        fp.BuildCourtyardCaches()
        cy = fp.GetCourtyard(pcbnew.F_CrtYd)
        if cy.OutlineCount():
            bb = cy.BBox()
            return [pcbnew.ToMM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())]
    except (AttributeError, TypeError):
        pass
    xs, ys = [], []
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        xs += [bb.GetLeft(), bb.GetRight()]
        ys += [bb.GetTop(), bb.GetBottom()]
    return [pcbnew.ToMM(min(xs)) - 0.2, pcbnew.ToMM(min(ys)) - 0.2, pcbnew.ToMM(max(xs)) + 0.2, pcbnew.ToMM(max(ys)) + 0.2]


def overlap(a, b, gap=0.0):
    return a[0] - gap < b[2] and b[0] - gap < a[2] and a[1] - gap < b[3] and b[1] - gap < a[3]


def fits(bb, avoid_battery=False):
    for x in (bb[0], bb[2]):
        for y in (bb[1], bb[3]):
            if math.hypot(x, y) > R - 0.35 or y > CHORD_Y - 0.35:
                return False
            if x < ANT_KEEP_X + 0.2 and abs(y) < ANT_KEEP_Y + 0.3:
                return False
    if avoid_battery and overlap(bb, BATTERY):
        return False
    return True


def pin_xy(fp, num):
    for p in fp.Pads():
        if p.GetNumber() == num:
            return pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
    raise KeyError(num)


def cap(B, ref, val, x, y, a, b='GND', rot=0):
    big = False
    mid = val in ('4.7uF', '10uF')
    lcsc, mpn = CAP_LCSC[val]
    return B.near(*(C0805 if big else C0603 if mid else C0402), ref, val, x, y, {'1': a, '2': b}, lcsc, mpn, rot)


def res(B, ref, val, x, y, a, b, lcsc='', rot=0):
    return B.near(*R0402, ref, val, x, y, {'1': a, '2': b}, lcsc, f'0402 {val}Ω 1%', rot)


def edge(B):
    a0 = math.asin(CHORD_Y / R)
    pts = []
    n = 300
    for i in range(n + 1):
        a = a0 - (math.pi + 2 * a0) * i / n          # 从右下沿上面绕到左下
        pts.append((R * math.cos(a), R * math.sin(a)))
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        s = pcbnew.PCB_SHAPE(B.b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(x0, y0))
        s.SetEnd(V(x1, y1))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(MM(0.1))
        B.b.Add(s)
    return pts


# ---------------- ESP32-S3 ----------------
S3_PINS = {
    '1': 'RF_CHIP', '2': 'VDD3P3', '3': 'VDD3P3', '4': 'CHIP_PU', '5': 'BTN', '6': 'VBAT_ADC', '7': 'PWR_DET',
    '9': 'I2S_BCLK', '10': 'I2S_WS', '11': 'AMP_DIN', '12': 'MIC_DATA', '13': 'AMP_SD', '14': 'LED_D33', '15': 'LED_EN',
    '16': 'I2C_SDA', '17': 'I2C_SCL', '18': 'IMU_INT', '19': 'HAP_EN', '20': '+3V3', '21': 'CHG_STAT',
    '25': 'USB_DM', '26': 'USB_DP', '29': 'VDD_SPI', '30': 'FL_HOLD', '31': 'FL_WP', '32': 'FL_CS', '33': 'FL_CLK',
    '34': 'FL_DO', '35': 'FL_DI', '46': '+3V3', '49': 'UART_TX', '50': 'UART_RX', '53': 'XTAL_N', '54': 'XTAL_P_CHIP',
    '55': '+3V3', '56': '+3V3', '57': 'GND',
}
S3_XY = (-6.0, -2.0)


def s3(B):
    # 转一个角度，让 1 脚（射频）朝左边的天线
    best = None
    for rot in (0, 90, 180, 270):
        fp = B.place('Package_DFN_QFN', 'QFN-56-1EP_7x7mm_P0.4mm_EP5.6x5.6mm', 'U1', 'ESP32-S3R8', *S3_XY, rot, S3_PINS)
        x, y = pin_xy(fp, '1')
        score = math.hypot(x - ANT_X, y)
        B.b.Remove(fp)
        B.parts.pop()
        if best is None or score < best[0]:
            best = (score, rot)
    u = B.put('Package_DFN_QFN', 'QFN-56-1EP_7x7mm_P0.4mm_EP5.6x5.6mm', 'U1', 'ESP32-S3R8', *S3_XY, best[1], S3_PINS,
              '', 'ESP32-S3R8')
    for i in range(3):                               # 散热焊盘 3×3 过孔到地层
        for j in range(3):
            B.via(S3_XY[0] + (i - 1) * 1.6, S3_XY[1] + (j - 1) * 1.6, 'GND', drill=0.3, size=0.5)
    return u


def s3_support(B, u):
    """照乐鑫 ESP32-S3 核心电路（esp-hardware-design-guidelines）：每个电源脚的去耦、模拟电源的 LC、复位 RC、晶振、射频匹配。"""
    px = lambda n: pin_xy(u, n)
    # 模拟电源：3.3V → 10 µF / 1 µF / 0.1 µF → 2.0 nH → 0.1 µF → VDD3P3（2、3 脚）
    x, y = px('2')
    B.near('Inductor_SMD', 'L_0402_1005Metric', 'L1', '2.0nH', x, y, {'1': '+3V3', '2': 'VDD3P3'}, '', '0402 2.0nH ±0.1nH 500mA')
    cap(B, 'C1', '100nF', x, y, 'VDD3P3')
    cap(B, 'C2', '100nF', x, y, '+3V3')
    cap(B, 'C3', '1uF', x, y, '+3V3')
    # VDDA（55、56 脚）：1 µF + 10 nF
    x, y = px('55')
    cap(B, 'C4', '1uF', x, y, '+3V3')
    cap(B, 'C5', '10nF', x, y, '+3V3')
    # VDD3P3_RTC（20）、VDD3P3_CPU（46）：各 0.1 µF
    cap(B, 'C6', '100nF', *px('20'), '+3V3')
    cap(B, 'C7', '100nF', *px('46'), '+3V3')
    # VDD_SPI（29）：闪存电源，0.1 µF + 1 µF
    cap(B, 'C8', '100nF', *px('29'), 'VDD_SPI')
    cap(B, 'C9', '1uF', *px('29'), 'VDD_SPI')
    # CHIP_PU：10 kΩ 上拉 + 1 µF（上电延时）
    x, y = px('4')
    res(B, 'R1', '10k', x, y, '+3V3', 'CHIP_PU', 'C25744')
    cap(B, 'C10', '1uF', x, y, 'CHIP_PU')
    # 40 MHz 晶振（±10 ppm，负载 10 pF）+ 两个 15 pF + XTAL_P 上串一个 24 nH
    x, y = px('54')
    B.near('Crystal', 'Crystal_SMD_2520-4Pin_2.5x2.0mm', 'Y1', '40MHz', x, y - 3.0,
           {'1': 'XTAL_P', '2': 'GND', '3': 'XTAL_N', '4': 'GND'}, '', '40MHz 2520 CL10pF ±10ppm')
    B.near('Inductor_SMD', 'L_0402_1005Metric', 'L2', '24nH', x, y, {'1': 'XTAL_P', '2': 'XTAL_P_CHIP'}, '', '0402 24nH')
    cap(B, 'C11', '15pF', x, y - 3.0, 'XTAL_P')
    cap(B, 'C12', '15pF', x, y - 3.0, 'XTAL_N')
    # 射频：1 脚 → 并联 C（先不贴）→ 串联 0 Ω → 并联 C（先不贴）→ 天线。实物上用网络分析仪调好再换成电容电感
    x, y = px('1')
    B.near(*R0402, 'R2', '0R', x - 2.5, y, {'1': 'RF_CHIP', '2': 'RF_ANT'}, 'C17168', '0402 0Ω（射频匹配，可调）', 90)
    B.near(*C0402, 'C13', 'DNP', x - 1.5, y, {'1': 'RF_CHIP', '2': 'GND'}, '', '射频匹配（先不贴）', 90)
    B.near(*C0402, 'C14', 'DNP', x - 3.5, y, {'1': 'RF_ANT', '2': 'GND'}, '', '射频匹配（先不贴）', 90)
    B.put('RF_Antenna', 'Johanson_2450AT18x100', 'ANT1', '2450AT18A100', ANT_X, 0.0, 90, {'1': 'RF_ANT', '2': ''},
          'C89334', '2450AT18A100E')
    # 串口（测试焊盘，调试用）
    # 闪存 16 MB（WSON-8 6×5）
    x, y = px('32')
    B.near('Package_SON', 'WSON-8-1EP_6x5mm_P1.27mm_EP3.4x4mm', 'U2', 'W25Q128JVPIQ', x + 4.0, y,
           {'1': 'FL_CS', '2': 'FL_DO', '3': 'FL_WP', '4': 'GND', '5': 'FL_DI', '6': 'FL_CLK', '7': 'FL_HOLD',
            '8': 'VDD_SPI', '9': 'GND'}, '', 'W25Q128JVPIQ')


# ---------------- 电源 ----------------
def power(B):
    # USB-C（只充电、下载程序）：开口朝下边
    B.put('Connector_USB', 'USB_C_Receptacle_HRO_TYPE-C-31-M-12', 'J1', 'USB-C', 0.0, CHORD_Y - 4.17 + 0.6, 0,
          {'A4': 'VBUS', 'A9': 'VBUS', 'B4': 'VBUS', 'B9': 'VBUS', 'A1': 'GND', 'A12': 'GND', 'B1': 'GND', 'B12': 'GND',
           'S1': 'GND', 'A5': 'CC1', 'B5': 'CC2', 'A6': 'USB_DP', 'B6': 'USB_DP', 'A7': 'USB_DM', 'B7': 'USB_DM'},
          'C165948', 'TYPE-C-31-M-12')
    res(B, 'R3', '5.1k', -3.0, 5.0, 'CC1', 'GND', 'C25905')
    res(B, 'R4', '5.1k', 3.0, 5.0, 'CC2', 'GND', 'C25905')
    B.near('Package_TO_SOT_SMD', 'SOT-23-6', 'U9', 'USBLC6-2SC6', 0.0, 4.0,
           {'1': 'USB_DM', '2': 'GND', '3': 'USB_DP', '4': 'USB_DP', '5': 'VBUS', '6': 'USB_DM'}, 'C7519', 'USBLC6-2SC6')
    # 两路充电输入（USB、无线充接收）各经一个肖特基二极管并到充电芯片
    B.near('Diode_SMD', 'D_SOD-323', 'D1', 'B5819WS', 6.0, 6.5, {'1': 'CHG_IN', '2': 'VBUS'}, '', 'B5819WS')
    B.near('Diode_SMD', 'D_SOD-323', 'D2', 'B5819WS', 9.0, 5.5, {'1': 'CHG_IN', '2': 'QI_5V'}, '', 'B5819WS')
    # 充电：MCP73831（4.2V，PROG 12 kΩ ≈ 83 mA，电池 150 mAh 约 0.5C）。STAT：充电中低、充满高
    B.near('Package_TO_SOT_SMD', 'SOT-23-5', 'U3', 'MCP73831-2-OT', 8.0, 2.0,
           {'1': 'CHG_STAT', '2': 'GND', '3': 'VBAT', '4': 'CHG_IN', '5': 'PROG'}, 'C424093', 'MCP73831T-2ACI/OT')
    res(B, 'R5', '12k', 8.0, 2.0, 'PROG', 'GND')
    cap(B, 'C15', '4.7uF', 8.0, 2.0, 'CHG_IN')
    cap(B, 'C16', '4.7uF', 8.0, 2.0, 'VBAT')
    res(B, 'R6', '100k', 8.0, 2.0, '+3V3', 'CHG_STAT', 'C25741')
    # 有没有插电（USB 或无线充）：分压后给 S3 读
    res(B, 'R7', '100k', 6.0, 4.0, 'CHG_IN', 'PWR_DET', 'C25741')
    res(B, 'R8', '100k', 6.0, 4.0, 'PWR_DET', 'GND', 'C25741')
    # 电池电压：1 MΩ / 1 MΩ 分压
    res(B, 'R9', '1M', 3.0, 1.0, 'VBAT', 'VBAT_ADC', 'C26083')
    res(B, 'R10', '1M', 3.0, 1.0, 'VBAT_ADC', 'GND', 'C26083')
    cap(B, 'C17', '100nF', 3.0, 1.0, 'VBAT_ADC')
    # 3.3V：AP2112K（600 mA，压差小）
    B.near('Package_TO_SOT_SMD', 'SOT-23-5', 'U4', 'AP2112K-3.3', 4.0, -6.0,
           {'1': 'VBAT', '2': 'GND', '3': 'VBAT', '5': '+3V3'}, 'C51118', 'AP2112K-3.3TRG1')
    cap(B, 'C18', '1uF', 4.0, -6.0, 'VBAT')
    cap(B, 'C19', '10uF', 4.0, -6.0, '+3V3')


def led_power(B):
    """灯板电源：P-MOS 开关（不亮时彻底断电：236 颗灯不亮也要吃电）→ MT3608 升到 5.1V → 灯板。数据 3.3V → 5V。"""
    B.near('Package_TO_SOT_SMD', 'SOT-23', 'Q1', 'AO3401A', 11.0, -4.0, {'1': 'LED_G', '2': 'VBAT', '3': 'LED_IN'}, 'C15127', 'AO3401A')
    B.near('Package_TO_SOT_SMD', 'SOT-23', 'Q2', '2N7002', 11.0, -4.0, {'1': 'LED_EN', '2': 'GND', '3': 'LED_G'}, 'C8545', '2N7002')
    res(B, 'R11', '100k', 11.0, -4.0, 'VBAT', 'LED_G', 'C25741')
    res(B, 'R12', '100k', 11.0, -4.0, 'LED_EN', 'GND', 'C25741')
    B.near('Package_TO_SOT_SMD', 'SOT-23-6', 'U5', 'MT3608', 12.0, 2.0,
           {'1': 'BST_SW', '2': 'GND', '3': 'BST_FB', '4': 'LED_IN', '5': 'LED_IN'}, 'C84817', 'MT3608')
    B.near('Inductor_SMD', 'L_1008_2520Metric', 'L3', '4.7uH', 12.0, 2.0, {'1': 'LED_IN', '2': 'BST_SW'}, '', '2520 4.7µH ≥1.5A')
    B.near('Diode_SMD', 'D_SOD-323', 'D3', 'B5819WS', 12.0, 2.0, {'1': '+5V_LED', '2': 'BST_SW'}, '', 'B5819WS')
    res(B, 'R13', '75k', 12.0, 2.0, '+5V_LED', 'BST_FB')
    res(B, 'R14', '10k', 12.0, 2.0, 'BST_FB', 'GND', 'C25744')
    cap(B, 'C20', '10uF', 12.0, 2.0, 'LED_IN')
    cap(B, 'C21', '10uF', 12.0, 2.0, '+5V_LED')
    cap(B, 'C22', '10uF', 12.0, 2.0, '+5V_LED')
    # 数据 3.3V → 5V（灯珠要 0.7 × VDD 才认高电平），放在灯板进线焊盘旁边
    x, y = mirror(*polar(led.R - 0.4, led.EDGE_PADS[0][0]))
    B.near('Package_TO_SOT_SMD', 'SOT-23-5', 'U6', '74AHCT1G125', x + 2.5, y + 0.5,
           {'1': 'GND', '2': 'LED_D33', '3': 'GND', '4': 'LED_D5V', '5': '+5V_LED'}, '', 'SN74AHCT1G125DBVR')
    cap(B, 'C23', '100nF', x + 2.5, y + 0.5, '+5V_LED')
    res(B, 'R15', '33', x + 2.5, y + 0.5, 'LED_D5V', 'LED_DIN', 'C25105')


def polar(r, deg):
    return r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg))


def audio(B):
    # 2 颗 I2S 数字麦克风（左 / 右声道共用一根数据线），进声孔对着灯板上两颗状态灯中间的小孔
    for i, a in enumerate(MIC_ANGLES):
        px, py = mirror(*polar(MIC_PORT_R, a))
        out = (px / math.hypot(px, py), py / math.hypot(px, py))
        rot = math.degrees(math.atan2(out[0], out[1]))      # 封装里进声孔在 (0, 0.71)：让它朝外
        cx, cy = px - 0.71 * out[0], py - 0.71 * out[1]
        B.put('Sensor_Audio', 'InvenSense_ICS-43434-6_3.5x2.65mm', f'MK{i + 1}', 'ICS-43434', cx, cy, rot,
              {'1': 'I2S_WS', '2': 'GND' if i == 0 else '+3V3', '3': 'GND', '4': 'I2S_BCLK', '5': '+3V3', '6': 'MIC_DATA'},
              'C5656610', 'ICS-43434')
        # 进声孔：封装里自带 Ø0.5 的孔（和灯板上的孔对齐），不用另外打
        cap(B, f'C{24 + i}', '100nF', cx, cy + 2.5, '+3V3')
    res(B, 'R16', '100k', 0.0, -12.0, 'MIC_DATA', 'GND', 'C25741')
    # 功放：MAX98357A，电池直接供电，推 Ø10 mm 小喇叭
    B.near('Package_DFN_QFN', 'TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm', 'U7', 'MAX98357A', -6.0, 6.0,
           {'1': 'AMP_DIN', '3': 'GND', '4': 'AMP_SDM', '7': 'VBAT', '8': 'VBAT', '9': 'SPK_P', '10': 'SPK_N',
            '11': 'GND', '14': 'I2S_WS', '15': 'GND', '16': 'I2S_BCLK', '17': 'GND'}, 'C910544', 'MAX98357AETE+T')
    res(B, 'R17', '100k', -6.0, 6.0, 'AMP_SD', 'AMP_SDM', 'C25741')    # SD_MODE 经 100 kΩ：开 = 左声道（单声道够了）
    cap(B, 'C26', '10uF', -6.0, 6.0, 'VBAT')
    cap(B, 'C27', '100nF', -6.0, 6.0, 'VBAT')


def sensors(B):
    # 三轴加速度计 LIS3DH（I2C 地址 0x18）：拿起来亮屏、放下熄屏；INT1 能把 S3 从深睡里叫醒
    B.near('Package_LGA', 'LGA-16_3x3mm_P0.5mm', 'U8', 'LIS3DH', 1.0, -8.0,
           {'1': '+3V3', '4': 'I2C_SCL', '5': 'GND', '6': 'I2C_SDA', '7': 'GND', '8': '+3V3', '10': 'GND',
            '11': 'IMU_INT', '12': 'GND', '14': '+3V3'}, '', 'LIS3DHTR')
    cap(B, 'C28', '100nF', 1.0, -8.0, '+3V3')
    # 线性振动马达驱动 DRV2605L（I2C 地址 0x5A，自动找马达谐振频率）
    B.near('Package_SO', 'VSSOP-10_3x3mm_P0.5mm', 'U10', 'DRV2605L', 6.0, -10.0,
           {'1': 'HAP_REG', '2': 'I2C_SCL', '3': 'I2C_SDA', '4': 'GND', '5': 'HAP_EN', '6': 'VBAT', '7': 'LRA_P',
            '8': 'GND', '9': 'LRA_N', '10': 'VBAT'}, '', 'DRV2605LDGSR')
    cap(B, 'C29', '1uF', 6.0, -10.0, 'HAP_REG')
    cap(B, 'C30', '1uF', 6.0, -10.0, 'VBAT')
    res(B, 'R18', '4.7k', -1.0, -10.5, '+3V3', 'I2C_SDA', 'C25900')
    res(B, 'R19', '4.7k', -1.0, -10.5, '+3V3', 'I2C_SCL', 'C25900')


def ui(B):
    # 按键：圆顶连同灯板、主板一起往下按，压到背面这个小按键（结构样机再细调行程）。接 GPIO0（深睡时也能叫醒）
    B.put('Button_Switch_SMD', 'SW_SPST_PTS810', 'SW1', 'PTS810', 8.3, 10.2, 0, {'1': 'BTN', '2': 'GND'}, '', 'PTS810 SJM 250 SMTR LFS')
    res(B, 'R20', '10k', 8.3, 7.0, '+3V3', 'BTN', 'C25744')


def wire_pads(B):
    """外接件的焊盘：电池、喇叭、振动马达、无线充接收线圈；串口调试焊盘。"""
    pads = [('TP1', 'VBAT', 9.0, -12.0, '电池 +'), ('TP2', 'GND', 7.0, -13.0, '电池 −'),
            ('TP3', 'SPK_P', -9.5, 9.0, '喇叭 +'), ('TP4', 'SPK_N', -9.5, 11.3, '喇叭 −'),
            ('TP5', 'LRA_P', 13.0, -6.0, '振动 +'), ('TP6', 'LRA_N', 12.0, -8.0, '振动 −'),
            ('TP7', 'QI_5V', -12.6, 6.0, '无线充 +'), ('TP8', 'GND', -12.6, 8.3, '无线充 −'),
            ('TP9', 'UART_TX', -6.0, -13.0, 'TX'), ('TP10', 'UART_RX', -4.5, -11.5, 'RX')]
    for ref, net, x, y, label in pads:
        # 板子太挤，有的焊盘会压在电池边上：组装时先焊好线（线沿板面走到电池旁边出去），再贴上电池（电池底下垫一层绝缘泡棉）
        B.near('TestPoint', 'TestPoint_Pad_1.0x1.0mm', ref, label, x, y, {'1': net})
        B.parts.pop()                              # 焊盘不进 BOM


def npth(B, x, y, d):
    fp = pcbnew.FOOTPRINT(B.b)
    fp.SetFPID(pcbnew.LIB_ID('Pendant', 'MicHole'))
    p = pcbnew.PAD(fp)
    p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
    p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
    p.SetSize(V(d, d))
    p.SetDrillSize(V(d, d))
    p.SetLayerSet(pcbnew.PAD.UnplatedHoleMask())
    fp.Add(p)
    B.b.Add(fp)
    fp.SetPosition(V(x, y))
    fp.SetReference(f'H{len([f for f in B.b.GetFootprints() if f.GetReference().startswith("H")]) + 1}')
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)


def led_board_pads(B):
    """光面（B.Cu）上接灯板半孔的 6 个焊盘，位置和灯板一一对应（左右翻过来）。"""
    for k, (a, net) in enumerate(led.EDGE_PADS):
        x, y = mirror(*polar(16.45, a))          # 焊盘往外放：5V 那个和麦克风进声孔同一个角度，要离孔远一点
        fp = pcbnew.FOOTPRINT(B.b)
        fp.SetFPID(pcbnew.LIB_ID('Pendant', 'LedBoardPad'))
        p = pcbnew.PAD(fp)
        p.SetNumber('1')
        p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        p.SetShape(pcbnew.PAD_SHAPE_RECT)
        p.SetSize(V(1.0, 0.8))
        ls = pcbnew.LSET()
        for layer in (pcbnew.B_Cu, pcbnew.B_Mask):
            ls.AddLayer(layer)
        p.SetLayerSet(ls)
        fp.Add(p)
        B.b.Add(fp)
        fp.SetPosition(V(x, y))
        fp.SetOrientationDegrees(90 - math.degrees(math.atan2(y, x)))
        fp.SetReference(f'P{k + 1}')
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        for pad in fp.Pads():
            pad.SetNet(B.net(net))
            pad.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)


def keepouts(B):
    eye.keepout(B, [(-R - 1, -ANT_KEEP_Y), (ANT_KEEP_X, -ANT_KEEP_Y), (ANT_KEEP_X, ANT_KEEP_Y), (-R - 1, ANT_KEEP_Y)], copper=True)
    # 板边 0.5 mm 不走线
    z = pcbnew.ZONE(B.b)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowCopperPour(False)
    z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    for layer in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
        ls.AddLayer(layer)
    z.SetLayerSet(ls)
    ol = z.Outline()
    ol.NewOutline()
    for x, y in [(R + 2, -R - 2), (R + 2, R + 2), (-R - 2, R + 2), (-R - 2, -R - 2)]:
        ol.Append(MM(x), MM(y))
    ol.NewHole()
    for x, y in outline(0.5):
        ol.Append(MM(x), MM(y), 0, 0)
    B.b.Add(z)


def outline(inset):
    r, cy = R - inset, CHORD_Y - inset
    a0 = math.asin(cy / r)
    return [(r * math.cos(a0 - (math.pi + 2 * a0) * i / 120), r * math.sin(a0 - (math.pi + 2 * a0) * i / 120)) for i in range(121)]


def fanout(B):
    """每个接地 / 3.3V 的贴片焊盘旁边打一个过孔连到内层平面（自动布线不做这一步）。S3 的细脚不在这里打，留给自动布线。"""
    pads = [p for fp in B.b.GetFootprints() for p in fp.Pads()]
    boxes = []
    for p in pads:
        bb = p.GetBoundingBox()
        boxes.append((pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()),
                      p.GetNetname(), p))
    vias = [(pcbnew.ToMM(v.GetPosition().x), pcbnew.ToMM(v.GetPosition().y)) for v in B.b.GetTracks() if isinstance(v, pcbnew.PCB_VIA)]

    def dist_box(x, y, b):
        return math.hypot(max(b[0] - x, 0, x - b[2]), max(b[1] - y, 0, y - b[3]))

    def ok(x, y, net, pad):
        if not fits([x - 0.25, y - 0.25, x + 0.25, y + 0.25]):
            return False
        for b in boxes:
            if b[5] is not pad and dist_box(x, y, b) < 0.2 + (0.15 if b[4] != net else 0.05):
                return False
        return all(math.hypot(x - vx, y - vy) >= 0.65 for vx, vy in vias)

    def path_ok(x0, y0, x1, y1, net, pad):
        for k in range(1, 8):
            x, y = x0 + (x1 - x0) * k / 8, y0 + (y1 - y0) * k / 8
            for b in boxes:
                if b[5] is not pad and b[4] != net and dist_box(x, y, b) < 0.18:
                    return False
        return True

    fails = 0
    for p in pads:
        net = p.GetNetname()
        ref = p.GetParent().GetReference()
        if net not in ('GND', '+3V3') or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD or ref == 'U1' or not p.IsOnLayer(pcbnew.F_Cu):
            continue
        if ref == 'U2' and p.GetNumber() == '9':
            continue
        px, py = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
        fx, fy = pcbnew.ToMM(p.GetParent().GetPosition().x), pcbnew.ToMM(p.GetParent().GetPosition().y)
        out = math.atan2(py - fy, px - fx) if abs(px - fx) + abs(py - fy) > 1e-3 else 0.0
        half = max(pcbnew.ToMM(p.GetSize().x), pcbnew.ToMM(p.GetSize().y)) / 2
        done = False
        for d in (half + 0.35, half + 0.6, half + 0.9, half + 1.3, half + 1.8):
            for k in range(16):
                a = out + (k + 1) // 2 * (1 if k % 2 else -1) * math.pi / 8
                x, y = px + d * math.cos(a), py + d * math.sin(a)
                if ok(x, y, net, p) and path_ok(px, py, x, y, net, p):
                    B.track([(px, py), (x, y)], net, 0.2, lock=False)
                    B.via(x, y, net, drill=0.2, size=0.4, lock=False)
                    vias.append((x, y))
                    done = True
                    break
            if done:
                break
        if not done:
            fails += 1
            print('fanout 失败：', ref, p.GetNumber(), net)
    # 功放散热焊盘：中间一个过孔到地
    u7 = B.b.FindFootprintByReference('U7')
    B.via(pcbnew.ToMM(u7.GetPosition().x), pcbnew.ToMM(u7.GetPosition().y), 'GND', drill=0.2, size=0.4)
    # 闪存散热焊盘：两个过孔到地
    u2 = B.b.FindFootprintByReference('U2')
    cx, cy = pcbnew.ToMM(u2.GetPosition().x), pcbnew.ToMM(u2.GetPosition().y)
    for dx in (-0.8, 0.8):
        B.via(cx + dx, cy, 'GND', drill=0.2, size=0.4)
    return fails


POWER_NETS = {'VBAT': 0.4, 'LED_IN': 0.4, '+5V_LED': 0.4, 'BST_SW': 0.4, 'CHG_IN': 0.3, 'VBUS': 0.3, 'QI_5V': 0.3,
              'SPK_P': 0.3, 'SPK_N': 0.3, 'LRA_P': 0.25, 'LRA_N': 0.25, 'VDD3P3': 0.25, 'VDD_SPI': 0.2, 'RF_CHIP': 0.25,
              'RF_ANT': 0.25}


def main():
    B = MainBuilder()
    edge(B)
    u = s3(B)
    s3_support(B, u)
    sensors(B)
    power(B)
    led_power(B)
    audio(B)
    ui(B)
    wire_pads(B)
    led_board_pads(B)
    fanout(B)
    keepouts(B)
    full = outline(0.0)
    B.zone(pcbnew.In1_Cu, 'GND', full)
    B.zone(pcbnew.In2_Cu, '+3V3', full)
    B.zone(pcbnew.B_Cu, 'GND', full)
    B.zone(pcbnew.F_Cu, 'GND', full)
    B.text('IF PENDANT v0.1', 0.0, -12.0, 0.8)
    out = HERE / 'pendant_main.kicad_pcb'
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
    classes = ''.join(f'\n    (class pw_{i} "{n}"\n      (circuit\n        (use_via "Via[0-3]_400:200_um")\n      )\n      (rule\n        (width {int(w * 1000)})\n        (clearance 120)\n      )\n    )'
                      for i, (n, w) in enumerate(POWER_NETS.items()))
    i = text.index('    (class kicad_default')
    text = text[:i] + classes.lstrip('\n') + '\n' + text[i:]
    dsn.write_text(text, encoding='utf-8')
    (HERE / 'parts_main.tsv').write_text('\n'.join('\t'.join(p) for p in B.parts), encoding='utf-8')
    print('saved', out.name, len(B.parts), 'parts')
    return B


if __name__ == '__main__':
    main()
