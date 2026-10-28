"""伊芙碗沿板（Rim Board v0.1）：用脚本生成 KiCad 电路板。

一圈环形板（内径 154 mm、外径 163 mm），卡在底座碗沿口唇的下面，4 层板：
  正面（朝上）：24 颗 WS2812B-2020 状态灯（照进碗沿外侧的导光圈）+ 正前方一颗静音红灯
  背面（朝下）：4 颗 I2S 数字麦克风（ICS-43434，声音从碗沿顶上的小孔 → 板上的孔 → 麦克风）+ 时钟缓冲
  内层 1：整层地    内层 2：一圈圈同心的环线（麦克风电源、时钟、数据，5V），各元件打孔接上来
后面伸出一个小舌头放排线插座，排线接底座主板的 J10。

硬件静音：麦克风和它的时钟缓冲都由 MIC_VDD 供电，MIC_VDD 直接来自底座上的静音拨动开关；
拨到静音，麦克风断电，时钟也送不进去（缓冲芯片断电时输入端不倒灌）。红灯也直接接在开关上，软件改不了。

用法（需要 KiCad 7 自带的 python3）：
  python3 build_rim.py             # 生成 rim_board.kicad_pcb 和 rim_board.dsn
  （用 freerouting 布 rim_board.dsn，得到 rim_board.ses）
  python3 finish_rim.py rim_board.ses
"""
import importlib.util
import math
import pathlib

import pcbnew

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('base', HERE.parent / 'base-board' / 'build_base.py')
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
Builder, V, MM = base.Builder, base.V, base.MM

R_IN, R_OUT = 77.0, 81.5          # 环的内外半径（球在这个高度半径约 75.7 mm，留 1.3 mm 间隙）
TAB_R, TAB_HALF = 84.6, 7.5       # 后面插座的小舌头：外半径、半宽（底座内壁在这里挖一个槽）
R_LED, R_MIC = 80.0, 79.3         # 灯珠中心、麦克风中心（麦克风的进声孔在中心外 0.71 mm，正好对着碗沿上的小孔 r = 80 mm）
# 方向：y 正 = 背面（插座），y 负 = 正面（红灯）
MIC_ANGLES = (45, 135, 225, 315)
BUSES = [(77.6, 'MIC_VDD', 0.3), (78.05, 'M_BCLK', 0.2), (78.5, 'M_WS', 0.2), (78.95, 'MIC_D0', 0.2), (79.4, 'MIC_D1', 0.2),
         (80.85, '+5V', 0.4)]          # 让开 r = 80 mm 那一圈：麦克风的进声孔在那里
N_LED = 24


def polar(r, deg):
    a = math.radians(deg)
    return r * math.cos(a), r * math.sin(a)


def edge(B):
    """外圈（带后面的小舌头）+ 内圈。"""
    def seg(p, q):
        s = pcbnew.PCB_SHAPE(B.b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(*p))
        s.SetEnd(V(*q))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(MM(0.1))
        B.b.Add(s)
    a0 = math.degrees(math.asin(TAB_HALF / R_OUT))           # 舌头两侧和外圈的交点（舌头在 +y 方向）
    n = 360
    # 外圈从舌头左侧（90° + a0）绕一整圈到舌头右侧（450° − a0），再沿舌头外沿回来
    pts = [polar(R_OUT, 90 + a0 + (360 - 2 * a0) * i / n) for i in range(n + 1)]
    y_tab = math.sqrt(TAB_R ** 2 - TAB_HALF ** 2)
    pts += [(TAB_HALF, y_tab), (-TAB_HALF, y_tab)]
    for p, q in zip(pts, pts[1:] + pts[:1]):
        seg(p, q)
    inner = [polar(R_IN, 360 * i / n) for i in range(n)]
    for p, q in zip(inner, inner[1:] + inner[:1]):
        seg(p, q)
    return pts, inner


def place_on(B, lib, name, ref, value, x, y, rot, pads, lcsc='', mpn='', bottom=False):
    fp = B.place(lib, name, ref, value, x, y, rot, pads, lcsc, mpn)
    if bottom:
        fp.Flip(fp.GetPosition(), False)
        fp.SetOrientationDegrees(rot)
    return fp


def tangent_rot(deg):
    """让元件的局部 y 轴指向圆心外（径向），x 轴沿圆周。"""
    return (-(deg - 90)) % 360


def build():
    B = Builder()
    outer, inner = edge(B)
    # 内层 2：同心环线（环太细，自动布线绕不过来，所以这些长线由脚本直接画成圆）
    for r, net, w in BUSES:
        pts = [polar(r, i) for i in range(0, 361)]
        B.track(pts, net, w, pcbnew.In2_Cu)

    # 背面舌头上的排线插座（立式，排线从下面插，接底座主板 J10）
    cx, cy = 0.0, 81.0
    place_on(B, 'Connector_JST', 'JST_SH_BM10B-SRSS-TB_1x10-1MP_P1.00mm_Vertical', 'J1', 'TO BASE', cx, cy, 180,
             {'1': '+5V', '2': 'GND', '3': 'MIC_VDD', '4': 'MUTE_LED', '5': 'I2S_BCLK', '6': 'I2S_WS', '7': 'MIC_D0',
              '8': 'MIC_D1', '9': 'RIM_LED', '10': 'GND'}, '', 'SH1.0 10P 立贴', bottom=True)
    base.cap(B, 'C1', '10uF', *polar(79.0, 101), tangent_rot(101), '+5V')

    # 时钟缓冲（背面）：由 MIC_VDD 供电，静音时一起断电
    x, y = polar(79.3, 76)
    place_on(B, 'Package_TO_SOT_SMD', 'SOT-363_SC-70-6', 'U1', '74LVC2G34', x, y, tangent_rot(76),
             {'1': 'I2S_BCLK', '2': 'GND', '3': 'I2S_WS', '4': 'M_WS', '5': 'MIC_VDD', '6': 'M_BCLK'}, '', 'SN74LVC2G34DCKR', bottom=True)
    x, y = polar(79.3, 72.5)
    place_on(B, 'Capacitor_SMD', 'C_0402_1005Metric', 'C2', '100nF', x, y, tangent_rot(72.5), {'1': 'MIC_VDD', '2': 'GND'},
             'C1525', '0402 100nF 16V', bottom=True)
    for i, (net, deg) in enumerate((('MIC_D0', 107), ('MIC_D1', 110.5))):
        x, y = polar(79.3, deg)
        place_on(B, 'Resistor_SMD', 'R_0402_1005Metric', f'R{i + 1}', '100k', x, y, tangent_rot(deg), {'1': net, '2': 'GND'},
                 'C25741', '0402 100kΩ 1%', bottom=True)

    # 4 颗麦克风（背面）：两两一组共用一根数据线，一颗设成左声道、一颗右声道
    for i, deg in enumerate(MIC_ANGLES):
        data = 'MIC_D0' if i < 2 else 'MIC_D1'
        lr = 'GND' if i % 2 == 0 else 'MIC_VDD'
        x, y = polar(R_MIC, deg)
        place_on(B, 'Sensor_Audio', 'InvenSense_ICS-43434-6_3.5x2.65mm', f'MK{i + 1}', 'ICS-43434', x, y, tangent_rot(deg) + 180,
                 {'1': 'M_WS', '2': lr, '3': 'GND', '4': 'M_BCLK', '5': 'MIC_VDD', '6': data}, '', 'ICS-43434', bottom=True)
        x, y = polar(R_MIC, deg + 3.2)
        place_on(B, 'Capacitor_SMD', 'C_0402_1005Metric', f'C{3 + i}', '100nF', x, y, tangent_rot(deg + 3.2),
                 {'1': 'MIC_VDD', '2': 'GND'}, 'C1525', '0402 100nF 16V', bottom=True)

    # 24 颗状态灯（正面），从插座右边开始顺时针串起来
    for i in range(N_LED):
        deg = 90 - 7.5 - 15 * i
        x, y = polar(R_LED, deg)
        din = 'RIM_LED' if i == 0 else f'RL{i}'
        dout = f'RL{i + 1}' if i < N_LED - 1 else ''
        B.place('LED_SMD', 'LED_WS2812B-2020_PLCC4_2.0x2.0mm', f'D{i + 1}', 'WS2812B-2020', x, y, tangent_rot(deg),
                {'1': dout, '2': 'GND', '3': din, '4': '+5V'}, 'C52917434', 'WS2812B-2020-V6')
        if i % 2 == 0:
            x, y = polar(R_LED, deg - 4.0)
            B.place('Capacitor_SMD', 'C_0402_1005Metric', f'C{10 + i // 2}', '100nF', x, y, tangent_rot(deg - 4.0),
                    {'1': '+5V', '2': 'GND'}, 'C1525', '0402 100nF 16V')

    # 静音红灯（正面、正前方）：电直接来自静音开关
    x, y = polar(R_LED, -90)
    B.place('LED_SMD', 'LED_0603_1608Metric', 'D25', 'RED', x, y, 0, {'1': 'GND', '2': 'MUTE_LED_K'}, '', '0603 红色 LED')
    x, y = polar(R_LED, -86.5)
    B.place('Resistor_SMD', 'R_0402_1005Metric', 'R3', '330', x, y, tangent_rot(-86.5), {'1': 'MUTE_LED', '2': 'MUTE_LED_K'},
            '', '0402 330Ω 1%')

    # 正面、背面、内层 1 都铺地
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu):
        z = pcbnew.ZONE(B.b)
        z.SetLayer(layer)
        z.SetNet(B.net('GND'))
        ol = z.Outline()
        ol.NewOutline()
        for p in outer:
            ol.Append(MM(p[0]), MM(p[1]))
        ol.NewHole()
        for p in inner:
            ol.Append(MM(p[0]), MM(p[1]), 0, 0)
        z.SetLocalClearance(MM(0.25))
        z.SetMinThickness(MM(0.2))
        z.SetThermalReliefGap(MM(0.25))
        z.SetThermalReliefSpokeWidth(MM(0.35))
        B.b.Add(z)
    B.text('IF RIM v0.1', *polar(79.25, -60), 1.0)
    out = HERE / 'rim_board.kicad_pcb'
    B.b.Save(str(out))
    board = pcbnew.LoadBoard(str(out))
    board.BuildConnectivity()
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(str(out))
    dsn = out.with_suffix('.dsn')
    pcbnew.ExportSpecctraDSN(board, str(dsn))
    text = dsn.read_text(encoding='utf-8')
    text = text.replace('(layer In1.Cu\n      (type signal)', '(layer In1.Cu\n      (type power)')
    dsn.write_text(text, encoding='utf-8')
    (HERE / 'parts.tsv').write_text('\n'.join('\t'.join(p) for p in B.parts), encoding='utf-8')
    print('saved', out.name, len(B.parts), 'parts')


if __name__ == '__main__':
    build()
