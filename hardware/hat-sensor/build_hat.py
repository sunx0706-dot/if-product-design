"""球顶磁场小板（认头盔 / 发箍）：一颗 TMAG5273 三轴霍尔芯片 + 一颗电容 + 4 个焊线焊盘。

装在球顶正中、三片灯珠软板碰头的地方（软板背面，贴着软板），4 根细线下到球内主板的 J8（SH1.0 4P）。
芯片量 Z 方向（垂直球面）的磁场：发箍顶上那片磁铁 N 极朝里、头盔 S 极朝里，固件分得出来（firmware/sphere 的 eve_magnet）。

  python3 build_hat.py     → hat_sensor.kicad_pcb、production/（嘉立创下单：gerber、BOM、坐标）
板子 Ø10 mm、2 层、0.6 mm 厚；背面整片地。引脚照 TI 规格书（SLYS045B）：1 SCL、2 GND、3 GND（测试脚接地）、4 VCC、5 INT（不用）、6 SDA。
"""
import importlib.util
import pathlib
import shutil
import subprocess
import zipfile

import pcbnew

HERE = pathlib.Path(__file__).resolve().parent
PCB = HERE / 'hat_sensor.kicad_pcb'
OUT = HERE / 'production'
LIB = '/usr/share/kicad/footprints'
MM = pcbnew.FromMM
R_BOARD = 5.0
WIRES = [('1', 'GND'), ('2', '+3V3'), ('3', 'SDA'), ('4', 'SCL')]      # 和球内主板 J8 的 1–4 脚一一对应（线别交叉）


def net(b, name):
    n = b.FindNet(name)
    if not n:
        n = pcbnew.NETINFO_ITEM(b, name)
        b.Add(n)
    return n


def place(b, lib, name, ref, value, x, y, rot, pads):
    fp = pcbnew.FootprintLoad(f'{LIB}/{lib}.pretty', name)
    fp.SetReference(ref)
    fp.SetValue(value)
    fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    fp.SetOrientationDegrees(rot)
    b.Add(fp)
    for p in fp.Pads():
        if p.GetNumber() in pads:
            p.SetNet(net(b, pads[p.GetNumber()]))
    return fp


def wire_pads(b):
    """4 个焊线的焊盘（1.0 × 1.6 mm，间距 1.8 mm），在板子下半边"""
    fp = pcbnew.FOOTPRINT(b)
    fp.SetReference('J1')
    fp.SetValue('WIRES')
    fp.SetPosition(pcbnew.VECTOR2I(0, MM(2.6)))
    b.Add(fp)
    for i, (num, n) in enumerate(WIRES):
        p = pcbnew.PAD(fp)
        p.SetNumber(num)
        p.SetShape(pcbnew.PAD_SHAPE_ROUNDRECT)
        p.SetRoundRectRadiusRatio(0.25)
        p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        ls = pcbnew.LSET()
        ls.AddLayer(pcbnew.F_Cu)
        ls.AddLayer(pcbnew.F_Mask)
        p.SetLayerSet(ls)
        p.SetSize(pcbnew.VECTOR2I(MM(1.0), MM(1.6)))
        fp.Add(p)
        p.SetPos0(pcbnew.VECTOR2I(MM((i - 1.5) * 1.8), 0))                     # 相对这个封装的位置（存文件时按这个存）
        p.SetPosition(pcbnew.VECTOR2I(MM((i - 1.5) * 1.8), MM(2.6)))
        p.SetNet(net(b, n))
    return fp


def build():
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(2)
    ds = b.GetDesignSettings()
    ds.SetBoardThickness(MM(0.6))
    ds.m_TrackMinWidth = MM(0.15)
    ds.m_ViasMinSize = MM(0.5)
    ds.m_CopperEdgeClearance = MM(0.25)
    nc = ds.m_NetSettings.m_DefaultNetClass
    nc.SetClearance(MM(0.15))
    nc.SetTrackWidth(MM(0.2))
    nc.SetViaDiameter(MM(0.5))
    nc.SetViaDrill(MM(0.3))
    c = pcbnew.PCB_SHAPE(b)
    c.SetShape(pcbnew.SHAPE_T_CIRCLE)
    c.SetCenter(pcbnew.VECTOR2I(0, 0))
    c.SetEnd(pcbnew.VECTOR2I(MM(R_BOARD), 0))
    c.SetLayer(pcbnew.Edge_Cuts)
    c.SetWidth(MM(0.1))
    b.Add(c)
    place(b, 'Package_TO_SOT_SMD', 'SOT-23-6', 'U1', 'TMAG5273A1', 0, -1.6, 90,
          {'1': 'SCL', '2': 'GND', '3': 'GND', '4': '+3V3', '6': 'SDA'})
    place(b, 'Capacitor_SMD', 'C_0402_1005Metric', 'C1', '100nF', 2.8, -1.6, 90, {'1': '+3V3', '2': 'GND'})
    wire_pads(b)
    # 背面整片地
    z = pcbnew.ZONE(b)
    z.SetLayer(pcbnew.B_Cu)
    z.SetNet(net(b, 'GND'))
    ol = z.Outline()
    ol.NewOutline()
    for k in range(64):
        import math
        a = 2 * math.pi * k / 64
        ol.Append(MM(5.5 * math.cos(a)), MM(5.5 * math.sin(a)))
    z.SetLocalClearance(MM(0.2))
    z.SetMinThickness(MM(0.2))
    b.Add(z)
    b.Save(str(PCB))
    return b


def route(b):
    spec = importlib.util.spec_from_file_location('route_fix', HERE.parent / 'pendant' / 'route_fix.py')
    R = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(R)
    R.PCB = PCB
    R.ROUTE_LAYERS = [pcbnew.F_Cu]
    R.ALL_CU = [pcbnew.F_Cu, pcbnew.B_Cu]
    R.LAYER_COST = {pcbnew.F_Cu: 1.0}
    R.W, R.CLR, R.VIA_D, R.VIA_DRILL, R.EDGE = 0.2, 0.15, 0.5, 0.3, 0.25
    R.pvia_exact = lambda *a, **k: []
    g = R.Grid(b)
    pad = lambda ref, n: [p for p in b.FindFootprintByReference(ref).Pads() if p.GetNumber() == n][0]
    ok = True
    ok &= R.route(b, g, 'SCL', pad('J1', '4'), pad('U1', '1'))
    ok &= R.route(b, g, 'SDA', pad('J1', '3'), pad('U1', '6'))
    ok &= R.route(b, g, '+3V3', pad('J1', '2'), pad('U1', '4'))
    ok &= R.route(b, g, '+3V3', pad('C1', '1'), pad('U1', '4'), True)
    # 地：各打一个过孔到背面整片地。过孔不打在芯片、电容的焊盘里（回流焊时锡会从孔里漏下去），放在焊盘旁边、拉一小段线过去
    for ref, n in (('J1', '1'), ('U1', '2'), ('U1', '3'), ('C1', '2')):
        src = pad(ref, n)
        track, _ = R.build_maps(b, g, 'GND')
        _, via = R.build_maps(b, g, '__没有这个网络__')              # 所有焊盘（包括地的）都不能打孔
        li = R.ROUTE_LAYERS.index(pcbnew.F_Cu)
        starts = {(i, j, li) for i, j in R.pad_cells(g, src, pcbnew.F_Cu)}
        for st in starts:
            track[pcbnew.F_Cu][st[0], st[1]] = False
        path, _ = R.astar(g, track, via, starts, set(), goal_any_via=True)
        if not path:
            print('  地：', ref, n, '找不到打孔的地方')
            ok = False
            continue
        length, _ = R.commit(b, g, 'GND', path, end_via=True)
        print(f'  地：{ref}.{n} → 旁边打孔，线长 {length:.1f} mm')
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(str(PCB))
    return ok


def production(b):
    OUT.mkdir(exist_ok=True)
    gd = OUT / 'gerber'
    if gd.exists():
        shutil.rmtree(gd)
    gd.mkdir()
    subprocess.run(['kicad-cli', 'pcb', 'export', 'gerbers', '--layers', 'F.Cu,B.Cu,F.Paste,F.Silkscreen,F.Mask,B.Mask,Edge.Cuts',
                    '--subtract-soldermask', '--no-x2', '-o', str(gd) + '/', str(PCB)], check=True, capture_output=True)
    subprocess.run(['kicad-cli', 'pcb', 'export', 'drill', '--format', 'excellon', '--excellon-separate-th', '-o', str(gd) + '/', str(PCB)],
                   check=True, capture_output=True)
    with zipfile.ZipFile(OUT / 'hat_sensor_gerber.zip', 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(gd.iterdir()):
            z.write(f, f.name)
    (OUT / 'hat_sensor_bom.csv').write_text(
        'Comment,Designator,Footprint,LCSC Part #\n'
        'TMAG5273A1QDBVR,U1,SOT-23-6,\n'
        '100nF 0402,C1,0402,C1525\n', encoding='utf-8')
    rows = ['Designator,Mid X,Mid Y,Layer,Rotation']
    for ref in ('U1', 'C1'):
        f = b.FindFootprintByReference(ref)
        rows.append(f'{ref},{pcbnew.ToMM(f.GetPosition().x):.3f}mm,{-pcbnew.ToMM(f.GetPosition().y):.3f}mm,Top,{f.GetOrientationDegrees():.0f}')
    (OUT / 'hat_sensor_cpl.csv').write_text('\n'.join(rows) + '\n', encoding='utf-8')


def main():
    build()
    b = pcbnew.LoadBoard(str(PCB))                 # 从文件读回来再布线、查（直接用内存里新建的板子，设计规则检查会崩）
    ok = route(b)
    b = pcbnew.LoadBoard(str(PCB))
    pcbnew.WriteDRCReport(b, str(HERE / 'hat_sensor_drc.txt'), pcbnew.EDA_UNITS_MILLIMETRES, True)
    print([l for l in (HERE / 'hat_sensor_drc.txt').read_text(encoding='utf-8').splitlines() if l.startswith('** Found')])
    production(b)
    raise SystemExit(0 if ok else 1)


if __name__ == '__main__':
    main()
