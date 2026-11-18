"""伊芙碗沿板（Rim Board v0.1）：用脚本生成 KiCad 电路板。

一圈环形板（内径 154 mm、外径 163 mm），卡在底座碗沿口唇的下面，4 层板：
  正面（朝上）：24 颗 WS2812B-2020 状态灯（照进碗沿外侧的导光圈）+ 正前方一颗静音红灯
  背面（朝下）：4 颗 I2S 数字麦克风（ICS-43434，声音从碗沿顶上的小孔 → 板上的孔 → 麦克风）
  内层 1：整层地    内层 2：一圈圈同心的环线（麦克风电源、时钟、数据、静音灯、5V），各元件打孔接上来
后面伸出一个小舌头放排线插座，排线接底座主板的 J10。

硬件静音：麦克风由 MIC_VDD 供电，MIC_VDD 直接来自底座上的静音拨动开关；麦克风的时钟先经过底座主板上的缓冲芯片
（也由 MIC_VDD 供电），拨到静音时麦克风断电、时钟也送不进来。红灯也直接接在开关上，软件改不了。
所有线都由脚本按固定规律画（环太细，自动布线绕不过来）。

用法（需要 KiCad 7 自带的 python3）：
  python3 build_rim.py             # 生成 rim_board.kicad_pcb（放元件 + 画好全部的线）
  python3 finish_rim.py            # 出生产文件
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
TAB_HALF, TAB_SIDE_Y = 7.5, 81.9  # 后面插座的小舌头：两侧 x = ±7.5，侧边到 y = 81.9 后切角
TAB_FLAT, TAB_TOP = 5.5, 83.07    # 切角后外沿是一条直边：x = ±5.5、y = 83.07（离圆心最远 83.25；底座外壁在这里是 84.0，外面留 0.75–0.9 mm 壁；底座内壁挖槽）
J1_Y = 80.65                      # 插座中心：焊盘里端 81.2，刚好在 5V 环线的过孔外面（2026-11 从 81.0 往里挪，舌头才能缩短）
R_LED, R_MIC = 80.0, 79.3         # 灯珠中心、麦克风中心（麦克风的进声孔在中心外 0.71 mm，正好对着碗沿上的小孔 r = 80 mm）
# 方向：y 正 = 背面（插座），y 负 = 正面（红灯）
MIC_ANGLES = (45, 135, 225, 315)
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
    pts += [(TAB_HALF, TAB_SIDE_Y), (TAB_FLAT, TAB_TOP), (-TAB_FLAT, TAB_TOP), (-TAB_HALF, TAB_SIDE_Y)]
    for p, q in zip(pts, pts[1:] + pts[:1]):
        seg(p, q)
    inner = [polar(R_IN, 360 * i / n) for i in range(n)]
    for p, q in zip(inner, inner[1:] + inner[:1]):
        seg(p, q)
    return pts, inner


def to_polar(p):
    x, y = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
    return math.hypot(x, y), math.degrees(math.atan2(y, x))


def arc(r, a0, a1, step=0.25):
    """沿圆弧走线；经过麦克风进声孔（r = 80 mm）附近时往外 / 往里让开一点。"""
    n = max(1, int(abs(a1 - a0) / step))
    pts = []
    for k in range(n + 1):
        a = a0 + (a1 - a0) * k / n
        near = min(abs(((a - m) + 180) % 360 - 180) for m in MIC_ANGLES)
        rr = r
        if near < 1.2:
            rr = 80.95 if r > 80 else 79.05
        pts.append(polar(rr, a))
    return pts


def route_leds(B, leds):
    """灯珠这一圈的线由脚本直接画：
    - 5V：外排 5V 焊盘旁打孔，落在内层 2 的 5V 环线上（r = 80.85）
    - 地：内排地焊盘旁打孔到内层 1 整层地（孔放在 r = 79.95，正好在内层 2 两条环线中间的空当里）
    - 数据：上一颗的「数据出」（外排）沿外排走，到两颗灯中间往里拐到内排，再进下一颗的「数据进」
      （拐弯的位置避开碗沿上的麦克风进声孔）"""
    dv = math.degrees(1.85 / R_LED)               # 过孔离灯中心 1.85 mm（沿圆周）
    for k, (deg, pads) in enumerate(leds):
        (r1, a1), (r2, a2), (r3, a3), (r4, a4) = pads['1'], pads['2'], pads['3'], pads['4']
        assert r1 > r3 and a1 < a3, '灯珠方向不对：数据出应在外排、朝下一颗'
        B.track([polar(r4, a4), polar(80.85, deg + dv)], '+5V', 0.3)
        B.via(*polar(80.85, deg + dv), '+5V', size=0.5)
        B.track([polar(r2, a2), polar(79.95, deg - dv)], 'GND', 0.3)
        B.via(*polar(79.95, deg - dv), 'GND', size=0.5)
        if k + 1 < len(leds):
            ndeg, npads = leds[k + 1]
            (rn, an) = npads['3']
            mid = (deg + ndeg) / 2
            if any(abs(((mid - m) + 180) % 360 - 180) < 2.0 for m in MIC_ANGLES):
                mid -= 3.5                         # 经过麦克风时走外排（内排附近留给麦克风接环线的过孔）
            net = f'RL{k + 1}'
            B.track(arc(r1, a1, mid) + arc(rn, mid, an), net, 0.2)


# 内层 2 上的环线半径。间距 0.43 mm：任何一根环线半径上打的小过孔（0.35 mm）都和相邻环线保持安全距离，
# 所以每个焊盘只要「背面拉一小段线 → 在自己那根环线的半径上打孔」就接上了，线和线永远不交叉。
LANE = {'MIC_VDD': 77.55, 'M_BCLK': 77.98, 'M_WS': 78.41, 'DATA': 78.84, 'MUTE_LED': 79.27}
LANE_W = 0.15
R_5V = 80.85           # 5V 环线（0.4 mm 宽）
GAP_R = 79.95          # 静音线和 5V 环线中间的空当：地过孔、跳到正面的过孔放在这个半径上
D0_MICS = (45, 315)    # MIC_D0 往插座右边（角度减小）走，接这两颗；MIC_D1 往左边走，接 135° 和 225°


def lane_r(net):
    return LANE['DATA'] if net in ('MIC_D0', 'MIC_D1') else LANE[net]


def pad_polar(B, ref, num, near=None):
    fp = B.b.FindFootprintByReference(ref)
    for p in fp.Pads():
        if p.GetNumber() == num:
            r, a = to_polar(p)
            if near is not None:
                a = near + ((a - near + 180) % 360 - 180)
            return r, a
    raise KeyError((ref, num))


def pad_net(B, ref, num):
    return B.b.FindFootprintByReference(ref).FindPadByNumber(num).GetNetname()


def lanes(B):
    """内层 2 的环线。时钟、麦克风电源整圈；两根数据线共用一圈，在插座处断开各走一边；静音线从插座往左绕半圈到正前方。"""
    def arc_lane(r, a0, a1, net, w=LANE_W):
        n = max(2, int(abs(a1 - a0) / 0.5))
        B.track([polar(r, a0 + (a1 - a0) * i / n) for i in range(n + 1)], net, w, pcbnew.In2_Cu)
    for net in ('MIC_VDD', 'M_BCLK', 'M_WS'):
        arc_lane(LANE[net], 0, 360, net)
    arc_lane(R_5V, 0, 360, '+5V', 0.4)
    a0 = pad_polar(B, 'J1', '7')[1]
    a1 = pad_polar(B, 'J1', '8')[1]
    assert a0 < a1
    arc_lane(LANE['DATA'], a0, -45, 'MIC_D0')
    arc_lane(LANE['DATA'], a1, 225, 'MIC_D1')
    arc_lane(LANE['MUTE_LED'], pad_polar(B, 'J1', '4')[1], MUTE_END, 'MUTE_LED')


MUTE_END = 274.0       # 静音线在内层 2 上的终点（正前方偏右一点），从这里打孔上到正面接电阻


def route_rest(B):
    """插座、麦克风、电阻电容到环线的连接。"""
    def T(pts, net, layer=pcbnew.B_Cu, w=0.15):
        B.track([polar(r, a) for r, a in pts], net, w, layer)

    def via(r, a, net, size=0.35, drill=0.2):
        B.via(*polar(r, a), net, drill=drill, size=size)

    # 插座 J1（背面舌头上）：每根脚沿径向往里拉到自己的环线，在那个半径上打孔
    for num in map(str, range(1, 11)):
        r, a = pad_polar(B, 'J1', num)
        net = pad_net(B, 'J1', num)
        if net == 'RIM_LED':                       # 灯的数据：往里打孔到空当（GAP_R）上到正面，沿舌头绕到第一颗灯的「数据进」
            T([(r, a), (GAP_R, a)], net)
            via(GAP_R, a, net)
            d_r, d_a = pad_polar(B, 'D1', '3')
            pts = [(82.2, a - (a - 86.0) * i / 30) for i in range(1, 31)]
            T([(GAP_R, a), (82.2, a)] + pts + [(80.95, 84.75), (d_r, 84.35), (d_r, d_a)], net, pcbnew.F_Cu)
            continue
        if net == 'GND':
            T([(r, a), (GAP_R, a)], net, w=0.3)
            via(GAP_R, a, net, 0.5, 0.3)
            continue
        if net == '+5V':
            T([(r, a), (R_5V, a)], net, w=0.3)
            via(R_5V, a, net, 0.5, 0.3)
            continue
        T([(r, a), (lane_r(net), a)], net)
        via(lane_r(net), a, net)
    # 5V 储能电容：5V 焊盘外侧打孔到 5V 环线；地焊盘靠背面铺地
    (r1, a1), (r2, a2) = pad_polar(B, 'C1', '1'), pad_polar(B, 'C1', '2')
    av = a1 + math.copysign(1.1, a1 - a2)
    T([(r1, a1), (R_5V, av)], '+5V', w=0.3)
    via(R_5V, av, '+5V', 0.5, 0.3)
    # 数据线下拉电阻：一端往里打孔到数据环线，另一端靠铺地
    for ref in ('R1', 'R2'):
        r, a = pad_polar(B, ref, '1')
        T([(r, a), (LANE['DATA'], a)], pad_net(B, ref, '1'))
        via(LANE['DATA'], a, pad_net(B, ref, '1'))
    # 4 颗麦克风。焊盘：内排 1 WS / 6 数据 / 5 电源，外排 2 左右声道 / 4 BCLK，外面一圈 3 是进声孔周围的地
    for i, m in enumerate(MIC_ANGLES):
        ref = f'MK{i + 1}'
        P = {n: pad_polar(B, ref, n, m) for n in '123456'}
        s = math.copysign(1, P['1'][1] - m)       # WS、左右声道在这一边（s），BCLK、电源在另一边
        # 6 数据：从两排焊盘正中间往外拉，正好落在数据环线上
        r, a = P['6']
        T([(r, a), (LANE['DATA'], m)], pad_net(B, ref, '6'))
        via(LANE['DATA'], m, pad_net(B, ref, '6'))
        # 1 WS：沿内排往外侧走出麦克风，再斜上到 WS 环线
        r, a = P['1']
        T([(r, a), (r, m + s * 1.6), (LANE['M_WS'], m + s * 1.95)], 'M_WS')
        via(LANE['M_WS'], m + s * 1.95, 'M_WS')
        # 5 电源：往里斜下到电源环线
        r, a = P['5']
        T([(r, a), (LANE['MIC_VDD'], m - s * 1.6)], 'MIC_VDD')
        via(LANE['MIC_VDD'], m - s * 1.6, 'MIC_VDD')
        # 4 BCLK：沿外排往外侧走出麦克风，再斜下到 BCLK 环线
        r, a = P['4']
        T([(r, a), (r, m - s * 1.5), (LANE['M_BCLK'], m - s * 2.4)], 'M_BCLK')
        via(LANE['M_BCLK'], m - s * 2.4, 'M_BCLK')
        # 去耦电容（WS 那一边）：电源焊盘往里打孔到电源环线，地焊盘靠铺地
        c = f'C{3 + i}'
        cv = [n for n in '12' if pad_net(B, c, n) == 'MIC_VDD'][0]
        cr, ca = pad_polar(B, c, cv, m)
        T([(cr, ca), (LANE['MIC_VDD'], ca)], 'MIC_VDD')
        via(LANE['MIC_VDD'], ca, 'MIC_VDD')
        # 2 左右声道：接地的直接连到进声孔那圈地上；接电源的往外打孔到正面，斜着下来接电容的电源过孔
        r, a = P['2']
        lr = pad_net(B, ref, '2')
        if lr == 'GND':
            T([(r, a), (80.01 - 0.47, m + s * math.degrees(0.47 / 79.54))], lr)
        else:
            T([(r, a), (r, m + s * 1.0), (GAP_R, m + s * 1.6)], lr)
            via(GAP_R, m + s * 1.6, lr)
            T([(GAP_R, m + s * 1.6), (LANE['MIC_VDD'], ca)], lr, pcbnew.F_Cu)
    # 静音红灯：环线终点打孔上来 → 电阻 → 灯 → 地（正面铺地）
    via(LANE['MUTE_LED'], MUTE_END, 'MUTE_LED')
    rr = sorted((pad_polar(B, 'R3', n, 270) + (n,) for n in '12'), key=lambda t: -t[1])
    T([(LANE['MUTE_LED'], MUTE_END), rr[0][:2]], 'MUTE_LED', pcbnew.F_Cu, 0.2)
    T([rr[1][:2], pad_polar(B, 'D25', '2', 270)], 'MUTE_LED_K', pcbnew.F_Cu, 0.2)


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
    ds = B.b.GetDesignSettings()
    ds.m_ViasMinSize = MM(0.35)          # 环线之间的小过孔 0.35 / 0.2 mm（嘉立创 4 层板可做）
    ds.m_ViasMinAnnularWidth = MM(0.075)
    outer, inner = edge(B)
    # 内层 2：同心环线（环太细，自动布线绕不过来，所以这些长线由脚本直接画成圆）

    # 背面舌头上的排线插座（立式，排线从下面插，接底座主板 J10）
    cx, cy = 0.0, J1_Y
    place_on(B, 'Connector_JST', 'JST_SH_BM10B-SRSS-TB_1x10-1MP_P1.00mm_Vertical', 'J1', 'TO BASE', cx, cy, 180,
             {'1': '+5V', '2': 'GND', '3': 'MIC_VDD', '4': 'MUTE_LED', '5': 'M_BCLK', '6': 'M_WS', '7': 'MIC_D0',
              '8': 'MIC_D1', '9': 'RIM_LED', '10': 'GND'}, '', 'SH1.0 10P 立贴', bottom=True)
    # 5V 储能电容（背面，插座左边）
    place_on(B, 'Capacitor_SMD', 'C_0805_2012Metric', 'C1', '10uF', *polar(80.3, 102.5), tangent_rot(102.5),
             {'1': '+5V', '2': 'GND'}, 'C15850', '0805 10µF 25V', bottom=True)
    # 数据线下拉电阻：各放在自己那一半数据环线上（MIC_D0 在插座右边，MIC_D1 在左边）
    for i, (net, deg) in enumerate((('MIC_D0', 77.0), ('MIC_D1', 106.5))):
        x, y = polar(79.75, deg)
        place_on(B, 'Resistor_SMD', 'R_0402_1005Metric', f'R{i + 1}', '100k', x, y, tangent_rot(deg), {'1': net, '2': 'GND'},
                 'C25741', '0402 100kΩ 1%', bottom=True)

    # 4 颗麦克风（背面）：两两一组共用一根数据线，一颗设成左声道、一颗右声道
    for i, deg in enumerate(MIC_ANGLES):
        data = 'MIC_D0' if deg in D0_MICS else 'MIC_D1'
        lr = 'GND' if i % 2 == 0 else 'MIC_VDD'          # 每根数据线上一颗左声道（接地）、一颗右声道（接电源）
        x, y = polar(R_MIC, deg)
        fp = place_on(B, 'Sensor_Audio', 'InvenSense_ICS-43434-6_3.5x2.65mm', f'MK{i + 1}', 'ICS-43434', x, y,
                      tangent_rot(deg) + 180, {'1': 'M_WS', '2': lr, '3': 'GND', '4': 'M_BCLK', '5': 'MIC_VDD', '6': data},
                      'C5656610', 'ICS-43434', bottom=True)
        for pad in fp.Pads():                  # 地焊盘挤在别的焊盘中间，直接整块连到铺地（不用十字花）
            if pad.GetNetname() == 'GND':
                pad.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        x, y = polar(R_MIC, deg - 4.2)
        place_on(B, 'Capacitor_SMD', 'C_0402_1005Metric', f'C{3 + i}', '100nF', x, y, tangent_rot(deg - 4.2),
                 {'1': 'MIC_VDD', '2': 'GND'}, 'C1525', '0402 100nF 16V', bottom=True)

    # 24 颗状态灯（正面），从插座右边开始顺时针串起来。
    # 每颗灯：外排是「数据出、5V」，内排是「数据进、地」；数据出朝下一颗那边。
    leds = []
    for i in range(N_LED):
        deg = 90 - 7.5 - 15 * i
        x, y = polar(R_LED, deg)
        din = 'RIM_LED' if i == 0 else f'RL{i}'
        dout = f'RL{i + 1}' if i < N_LED - 1 else ''
        fp = B.place('LED_SMD', 'LED_WS2812B-2020_PLCC4_2.0x2.0mm', f'D{i + 1}', 'WS2812B-2020', x, y, tangent_rot(deg) + 180,
                     {'1': dout, '2': 'GND', '3': din, '4': '+5V'}, 'C52917434', 'WS2812B-2020-V6')
        pads = {}
        for p in fp.Pads():
            r, a = to_polar(p)
            pads[p.GetNumber()] = (r, deg + ((a - deg + 180) % 360 - 180))   # 角度接着 deg 连续（不在 ±180° 跳）
        leds.append((deg, pads))
    route_leds(B, leds)

    # 静音红灯（正面、正前方，内圈）：电直接来自静音开关，经内层 2 的静音线从插座那边绕过来
    def front(ref, lib, name, val, deg, pads, mpn, first):
        # 让 first 这个焊盘朝角度大的一边（朝电阻 / 静音线来的方向）
        for flip in (0, 180):
            fp = B.place(lib, name, ref, val, *polar(78.2, deg), tangent_rot(deg) + flip, pads, '', mpn)
            if pad_polar(B, ref, first, 270)[1] > deg:
                return
            B.b.Remove(fp)
            B.parts.pop()
        raise RuntimeError(ref)
    front('D25', 'LED_SMD', 'LED_0603_1608Metric', 'RED', 270.0, {'1': 'GND', '2': 'MUTE_LED_K'}, '0603 红色 LED', '2')
    front('R3', 'Resistor_SMD', 'R_0402_1005Metric', '330', 272.8, {'1': 'MUTE_LED_K', '2': 'MUTE_LED'}, '0402 330Ω 1%', '2')
    lanes(B)
    route_rest(B)

    # 板子内外边缘各留 0.35 mm 不许走线（自动布线会贴着板边走）
    for ring_pts in (outer, inner):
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
        for x, y in ring_pts:
            ol.Append(MM(x), MM(y))
        ol.NewHole()
        sign = -1 if ring_pts is outer else 1
        for x, y in ring_pts:
            r = math.hypot(x, y)
            k = (r + sign * 0.35) / r if ring_pts is inner else 1.0
            if ring_pts is outer:                  # 外圈（含舌头）往里缩 0.6 mm：用简单的径向缩放
                k = (r - 0.35) / r
            ol.Append(MM(x * k), MM(y * k), 0, 0)
        B.b.Add(z)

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
    B.text('IF RIM v0.1', *polar(79.25, 0), 1.0)
    for d in B.b.Drawings():
        if isinstance(d, pcbnew.PCB_TEXT) and d.GetText().startswith('IF RIM'):
            d.SetTextAngleDegrees(90)
    out = HERE / 'rim_board.kicad_pcb'
    B.b.Save(str(out))
    board = pcbnew.LoadBoard(str(out))
    board.BuildConnectivity()
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(str(out))
    (HERE / 'parts.tsv').write_text('\n'.join('\t'.join(p) for p in B.parts), encoding='utf-8')
    print('saved', out.name, len(B.parts), 'parts')


if __name__ == '__main__':
    build()
