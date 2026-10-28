"""伊芙灯珠板（LED Board v0.1，正式版）：用脚本生成 KiCad 电路板。

和外观设计（Blender 模型）一致：32 × 32 像素网格、5 mm 间距，从正面投到球面上，只铺正面露出底座的部分，共 456 颗。
灯珠板是一块平的圆板，竖着装在球心前方 15 mm；板子前面是 3D 打印的导光格栅（每颗灯一个方管，一直通到球壳内侧），
所以从外面看每个像素都是球面上清楚的一格。

和灯珠测试板的区别：
  - 灯珠多了外面一圈（测试板 400 颗只覆盖表情用到的区域）
  - 板上没有主控：数据和电从球内主板来（J1 接球内主板 J5，J2 接 J6），分 4 路数据，每路 100–130 颗
  - 额头位置留一个 Ø8 mm 的孔给摄像头（摄像头装在灯珠板后面，透过孔和格栅往外看）

4 层板：F.Cu 灯珠和数据线；In1 整层地；In2 整层 5V；B.Cu 地 + 插座。
用法：python3 build_led.py → freerouting 布 led_board.dsn → python3 finish_led.py led_board.ses
"""
import importlib.util
import math
import pathlib

import pcbnew

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('eye', HERE.parent / 'eye-test-board' / 'build_board.py')
eye = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(eye)
Builder, keepout, V, MM = eye.Builder, eye.keepout, eye.V, eye.MM

GRID, PITCH = 32, 5.0
R_PIX = 72.9                  # 像素中心离板中心最远 72.9 mm（= Blender 里 led_r × √0.92）
Z_MIN = -18.0                 # 再往下就被底座挡住了（像素中心最低到球心以下 18 mm）
BOARD_R = 75.5                # 球壳内半径 77.5 mm，板子在球心前 15 mm 处，那里最大能放 Ø152
CHORD_Y = 21.0                # 板子底边切平（球心以下 21 mm）
CAM = (0.0, -65.0)            # 摄像头孔（额头，正好在两行、两列像素中间；板上坐标 y 向下为正）
CAM_R = 3.5
CHANNELS = [(1, 6), (7, 10), (11, 14), (15, 19)]   # 4 路数据：每路负责哪几行（含）


def pixels():
    """所有像素：(列, 行) → 板上坐标。板上坐标 x 向右、y 向下；网格行号越大越低。"""
    pix = {}
    for r in range(GRID):
        for c in range(GRID):
            x = (c - GRID / 2 + 0.5) * PITCH
            z = -(r - GRID / 2 + 0.5) * PITCH          # 向上为正
            if x * x + z * z >= R_PIX ** 2 or z < Z_MIN:
                continue
            y = -z
            if math.hypot(x - CAM[0], y - CAM[1]) < CAM_R + 1.5:
                continue
            pix[(c, r)] = (x, y)
    return pix


TAB_W, TAB_Y = 22.0, 34.5    # 底部舌头：插座放在这里（被底座挡住，从外面看不到；背面没有灯珠的过孔）


def outline_pts(steps=240):
    a0 = math.asin(CHORD_Y / BOARD_R)
    arc = [(BOARD_R * math.cos(a0 - (math.pi + 2 * a0) * i / steps), BOARD_R * math.sin(a0 - (math.pi + 2 * a0) * i / steps))
           for i in range(steps + 1)]
    return arc + [(-TAB_W, CHORD_Y), (-TAB_W, TAB_Y), (TAB_W, TAB_Y), (TAB_W, CHORD_Y)]


def edge(B):
    pts = outline_pts()
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        s = pcbnew.PCB_SHAPE(B.b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(x0, y0))
        s.SetEnd(V(x1, y1))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(MM(0.1))
        B.b.Add(s)
    s = pcbnew.PCB_SHAPE(B.b)                           # 摄像头孔
    s.SetShape(pcbnew.SHAPE_T_CIRCLE)
    s.SetCenter(V(*CAM))
    s.SetEnd(V(CAM[0] + CAM_R, CAM[1]))
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(MM(0.1))
    B.b.Add(s)


def data_path(a, b):
    """一颗灯的「数据出」到下一颗的「数据进」。
    同一行相邻：直接连。同一行中间隔着摄像头孔、或者换行：从两行灯珠中间的空隙（离灯珠中心 2.5 mm）绕过去。"""
    x, y, r2l = a[0], a[1], a[2]
    nx, ny = b[0], b[1]
    d = -1 if r2l else 1                               # 这一行往哪边走
    out = (x + d * 0.92, y + (-0.55 if r2l else 0.55))
    if ny == y:
        inn = (nx - d * 0.92, y + (0.55 if r2l else -0.55))
        if abs(nx - x) < PITCH + 0.1:
            return [out, (out[0] + d * 0.58, out[1]), (inn[0] - d * 1.48, inn[1]), inn]
        ch = y + (2.5 if CAM[1] < y else -2.5)         # 绕开摄像头孔：走离孔远的那条缝
        return [out, (x + d * 1.6, out[1]), (x + d * 1.6, ch), (nx - d * 1.6, ch), (nx - d * 1.6, inn[1]), inn]
    # 换行（往上一行，下一行反方向走）：出口往外 1.6 mm → 上到两行中间的缝 → 横着走到下一行第一颗外侧 → 下去进
    inn = (nx + d * 0.92, ny + (0.55 if not r2l else -0.55))
    ch = y - 2.5
    return [out, (x + d * 1.6, out[1]), (x + d * 1.6, ch), (nx + d * 1.6, ch), (nx + d * 1.6, inn[1]), inn]


def path_ok(pts):
    """线上每一点都在板子里（离边 ≥ 0.4 mm）、离摄像头孔 ≥ 0.4 mm。"""
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 0.3))
        for k in range(n + 1):
            x, y = x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n
            if math.hypot(x, y) > BOARD_R - 0.4 or math.hypot(x - CAM[0], y - CAM[1]) < CAM_R + 0.4:
                return False
    return True


def chains(pix):
    """按 4 路排好每一路的顺序：(x, y, 这一行是否往左走, 行号, 是否行尾)。"""
    rows = {}
    for (c, r), xy in pix.items():
        rows.setdefault(r, []).append((c, xy))
    result = []
    for r0, r1 in CHANNELS:
        chain = []
        for k, r in enumerate(range(r1, r0 - 1, -1)):
            row = sorted(rows.get(r, []), key=lambda t: t[0])
            r2l = k % 2 == 0
            row = row[::-1] if r2l else row
            for j, (c, (x, y)) in enumerate(row):
                chain.append((x, y, r2l, r, j == len(row) - 1, c))
        result.append(chain)
    return result


def fit_pixels():
    """边缘上转弯的线放不下的灯去掉，直到所有线都在板子里。"""
    pix = pixels()
    while True:
        bad = None
        for chain in chains(pix):
            for a, b in zip(chain, chain[1:]):
                if not path_ok(data_path(a, b)):
                    bad = (a[5], a[3]) if math.hypot(a[0], a[1]) >= math.hypot(b[0], b[1]) else (b[5], b[3])
                    break
            if bad:
                break
        if not bad:
            return pix
        del pix[bad]


def leds(B, pix):
    """每一路：从这一组最下面一行的最右边开始，蛇形往上（和测试板一样的走法）。
    行的长短不一样，转弯时先往外走到两行都够不着的地方，再上去、再进下一行。"""
    rows = {}
    for (c, r), xy in pix.items():
        rows.setdefault(r, []).append((c, xy))
    n_led = 0
    n_cap = 0
    firsts = []
    for ch, (r0, r1) in enumerate(CHANNELS):
        order = []
        for k, r in enumerate(range(r1, r0 - 1, -1)):
            row = sorted(rows[r], key=lambda t: t[0])
            r2l = k % 2 == 0
            order.append((r, row[::-1] if r2l else row, r2l))
        idx = 0
        chain = []
        for r, row, r2l in order:
            for j, (c, (x, y)) in enumerate(row):
                din, dout = f'C{ch}_{idx}', f'C{ch}_{idx + 1}'
                if idx == 0:
                    din = f'LED_O{ch}'
                chain.append((x, y, r2l, r, j == len(row) - 1))
                rot = 0 if r2l else 180
                n_led += 1
                last_in_channel = (r == order[-1][0] and j == len(row) - 1)
                pads = {'3': din, '1': '' if last_in_channel else dout, '4': '+5V', '2': 'GND'}
                B.place('LED_SMD', 'LED_WS2812B-2020_PLCC4_2.0x2.0mm', f'D{n_led}', 'WS2812B-2020', x, y, rot, pads,
                        lcsc='C52917434', mpn='WS2812B-2020-V6')
                top_net, bot_net = ('+5V', 'GND') if r2l else ('GND', '+5V')
                B.track([(x + 0.92, y - 0.55), (x + 0.92, y - 1.6)], top_net, 0.3)
                B.via(x + 0.92, y - 1.6, top_net)
                B.track([(x - 0.92, y + 0.55), (x - 0.92, y + 1.6)], bot_net, 0.3)
                B.via(x - 0.92, y + 1.6, bot_net)
                # 去耦电容放灯珠右上方；每行最右边那颗不放（右边要留给转弯的线）
                rightmost = (r2l and j == 0) or (not r2l and j == len(row) - 1)
                if not rightmost and (c + 1, r) in pix:
                    n_cap += 1
                    B.place('Capacitor_SMD', 'C_0402_1005Metric', f'C{100 + n_cap}', '100nF', x + 2.5, y - 1.6, 0,
                            {'1': top_net, '2': bot_net}, lcsc='C1525', mpn='0402 100nF 16V X7R')
                    B.track([(x + 1.22, y - 1.6), (x + 2.02, y - 1.6)], top_net, 0.3)
                    B.track([(x + 2.98, y - 1.6), (x + 3.9, y - 1.6)], bot_net, 0.3)
                    B.via(x + 3.9, y - 1.6, bot_net)
                idx += 1
        firsts.append(chain[0][:2])
        # 数据线
        for i in range(len(chain) - 1):
            x, y, r2l, r, end = chain[i]
            nx, ny, nr2l, nr, _ = chain[i + 1]
            B.track(data_path(chain[i], chain[i + 1]), f'C{ch}_{i + 1}')
    return n_led, firsts


def connectors(B, firsts):
    """背面靠下：J1 数据（接球内主板 J5）、J2 电源（接 J6）。每一路的第一颗灯旁边打孔下到背面，由自动布线接到插座。"""
    B.place('Connector_JST', 'JST_SH_SM10B-SRSS-TB_1x10-1MP_P1.00mm_Horizontal', 'J1', 'LED DATA', -11.0, 27.5, 0,
            {'1': 'LED_O0', '2': 'LED_O1', '3': 'LED_O2', '4': 'LED_O3', '5': 'LED_O4', '6': 'LED_O5', '7': 'LED_O6',
             '8': 'LED_O7', '9': 'GND', '10': 'GND'}, '', 'SH1.0 10P 卧贴')
    B.place('Connector_JST', 'JST_PH_S4B-PH-SM4-TB_1x04-1MP_P2.00mm_Horizontal', 'J2', 'LED PWR', 11.0, 28.5, 0,
            {'1': '+5V', '2': '+5V', '3': 'GND', '4': 'GND'}, '', 'PH2.0 4P 卧贴')
    for fp in B.b.GetFootprints():
        if fp.GetReference() in ('J1', 'J2'):
            fp.Flip(fp.GetPosition(), False)
    for ch, (x, y) in enumerate(firsts):                 # 第一颗灯（这一行最右边）的「数据进」脚在右下
        B.track([(x + 0.92, y + 0.55), (x + 2.0, y + 0.55)], f'LED_O{ch}', 0.2)
        B.via(x + 2.0, y + 0.55, f'LED_O{ch}', size=0.5)
    # 插座的电源 / 地脚：就近打孔到内层
    for fp in B.b.GetFootprints():
        if fp.GetReference() not in ('J1', 'J2'):
            continue
        for p in fp.Pads():
            n = p.GetNetname()
            if n in ('+5V', 'GND'):
                px, py = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
                vy = py - 1.6 if p.GetNumber() != 'MP' else py + 1.8
                B.track([(px, py), (px, vy)], n, 0.4, pcbnew.B_Cu)
                B.via(px, vy, n)


def main():
    B = Builder()
    edge(B)
    pix = fit_pixels()
    n, firsts = leds(B, pix)
    connectors(B, firsts)
    full = outline_pts(120)
    B.zone(pcbnew.In1_Cu, 'GND', full)
    B.zone(pcbnew.In2_Cu, '+5V', full)
    B.zone(pcbnew.B_Cu, 'GND', full)
    B.text('IF / EVE  -  LED board v0.1  -  456x WS2812B-2020', 0, 4, 1.6, pcbnew.B_SilkS)
    B.text('CAM', 0, -58.5, 1.0, pcbnew.B_SilkS)
    out = HERE / 'led_board.kicad_pcb'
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
    dsn.write_text(text, encoding='utf-8')
    (HERE / 'parts.tsv').write_text('\n'.join('\t'.join(p) for p in B.parts), encoding='utf-8')
    print('saved', out.name, n, 'LEDs', len(B.parts), 'parts')


if __name__ == '__main__':
    main()
