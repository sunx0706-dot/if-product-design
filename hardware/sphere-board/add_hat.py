"""球内主板：加一个接「球顶磁场小板」的插座 J8（SH1.0 4P），连到摄像头那条 I2C（CAM_SCL / CAM_SDA）和 3.3V、地。

头盔 / 发箍的感应（hardware/hat-sensor）：小板在球顶，4 根细线下来插这里；固件里和摄像头共用一条 I2C（地址 0x35，不冲突）。
在已经布好线的板上直接加：自动找一块空地放 J8，再用挂坠主板那个格点布线器（hardware/pendant/route_fix.py）把 4 根线连上，
3.3V、地打过孔到整层平面。跑完重新铺铜、出设计规则检查报告。

  python3 add_hat.py      → 改 sphere_board.kicad_pcb（重复跑会先拿掉旧的 J8）
  然后 python3 finish_sphere.py 出生产文件
"""
import importlib.util
import math
import pathlib
import sys

import pcbnew

HERE = pathlib.Path(__file__).resolve().parent
PCB = HERE / 'sphere_board.kicad_pcb'
spec = importlib.util.spec_from_file_location('route_fix', HERE.parent / 'pendant' / 'route_fix.py')
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)

# 球内主板：4 层，中间两层是整层地和 3.3V，只在正面、背面走线；常规过孔 0.5 / 0.3，不做盘中孔
R.PCB = PCB
R.ROUTE_LAYERS = [pcbnew.F_Cu, pcbnew.B_Cu]
R.ALL_CU = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
R.LAYER_COST = {pcbnew.F_Cu: 1.0, pcbnew.B_Cu: 1.4}
R.W, R.CLR = 0.15, 0.12
R.VIA_D, R.VIA_DRILL = 0.5, 0.3
R.pvia_exact = lambda *a, **k: []

FP_LIB = '/usr/share/kicad/footprints/Connector_JST.pretty'
FP_NAME = 'JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal'
PINS = {'1': 'GND', '2': '+3V3', '3': 'CAM_SDA', '4': 'CAM_SCL'}      # 和 hardware/hat-sensor 的焊盘一一对应
BOARD_R = 45.05


def courtyard(fp):
    bb = fp.GetBoundingBox(False, False)
    return (pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))


def overlap(a, b, gap=0.4):
    return not (a[2] + gap < b[0] or b[2] + gap < a[0] or a[3] + gap < b[1] or b[3] + gap < a[1])


def main():
    board = pcbnew.LoadBoard(str(PCB))
    old = board.FindFootprintByReference('J8')
    if old:
        board.Remove(old)
    fp = pcbnew.FootprintLoad(FP_LIB, FP_NAME)
    fp.SetReference('J8')
    fp.SetValue('HAT')
    board.Add(fp)
    for p in fp.Pads():
        if p.GetNumber() in PINS:
            p.SetNet(board.FindNet(PINS[p.GetNumber()]))
    g = R.Grid(board)
    track, via = R.build_maps(board, g, '')                      # 不分网络：所有铜都算障碍（只用来找空地）
    others = [courtyard(f) for f in board.GetFootprints() if f.GetReference() != 'J8']
    j4 = [p for p in board.FindFootprintByReference('J4').Pads() if p.GetNumber() == '13'][0]
    tx, ty = pcbnew.ToMM(j4.GetPosition().x), pcbnew.ToMM(j4.GetPosition().y)
    best = None
    for rot in (0, 90, 180, 270):
        fp.SetOrientationDegrees(rot)
        for xi in range(-32, 12):
            for yi in range(-42, -6):
                x, y = float(xi), float(yi)
                fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
                cy = courtyard(fp)
                if max(math.hypot(cx, cyy) for cx in (cy[0], cy[2]) for cyy in (cy[1], cy[3])) > BOARD_R - 1.2:
                    continue
                if any(overlap(cy, o) for o in others):
                    continue
                okp = True
                for p in fp.Pads():
                    if not p.IsOnLayer(pcbnew.F_Cu):
                        continue
                    for (i, j) in R.pad_cells(g, p, pcbnew.F_Cu):
                        if track[pcbnew.F_Cu][i, j]:
                            okp = False
                            break
                    if not okp:
                        break
                if not okp:
                    continue
                d = math.hypot(x - tx, y - ty)
                if best is None or d < best[0]:
                    best = (d, x, y, rot)
    if not best:
        sys.exit('找不到放 J8 的空地')
    _, x, y, rot = best
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
    print(f'J8 放在 ({x:.1f}, {y:.1f})，转 {rot}°，离摄像头插座 {best[0]:.1f} mm')
    pad = lambda ref, n: [p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == n][0]
    ok = True
    ok &= R.route(board, g, 'CAM_SCL', pad('J8', '4'), pad('J4', '13'))
    ok &= R.route(board, g, 'CAM_SDA', pad('J8', '3'), pad('J4', '14'))
    ok &= R.route(board, g, '+3V3', pad('J8', '2'))
    ok &= R.route(board, g, 'GND', pad('J8', '1'))
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(str(PCB))
    pcbnew.WriteDRCReport(board, str(HERE / 'sphere_board_drc.txt'), pcbnew.EDA_UNITS_MILLIMETRES, True)
    txt = (HERE / 'sphere_board_drc.txt').read_text(encoding='utf-8')
    print([l for l in txt.splitlines() if l.startswith('** Found')])
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
