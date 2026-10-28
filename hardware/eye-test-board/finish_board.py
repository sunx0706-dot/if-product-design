"""把自动布线结果导回电路板，再出嘉立创下单要的生产文件。

用法：python3 finish_board.py 布线结果.ses
输出 production/：
  eye_test_board_gerber.zip   ← 下单 PCB 时上传
  eye_test_board_bom.csv      ← SMT 贴片时上传（物料清单）
  eye_test_board_cpl.csv      ← SMT 贴片时上传（元件坐标）
"""
import collections
import csv
import pathlib
import shutil
import subprocess
import sys
import zipfile

import pcbnew

HERE = pathlib.Path(__file__).resolve().parent
PCB = HERE / 'eye_test_board.kicad_pcb'
OUT = HERE / 'production'

# 自己画的封装和嘉立创贴片机对「0 度」的理解不同时，在这里补角度（以嘉立创预览为准）
JLC_ROT = {'SOT-223-3_TabPin2': 180, 'SOT-23-5': 270, 'USB_C_Receptacle_HRO_TYPE-C-31-M-12': 0}


def import_ses(ses):
    board = pcbnew.LoadBoard(str(PCB))
    if not pcbnew.ImportSpecctraSES(board, str(ses)):
        sys.exit('导入布线结果失败')
    board.Save(str(PCB))
    board = pcbnew.LoadBoard(str(PCB))       # 重新读回来再铺铜（直接填会崩溃）
    board.BuildConnectivity()
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(str(PCB))
    return board


def gerbers():
    g = OUT / 'gerber'
    if g.exists():
        shutil.rmtree(g)
    g.mkdir(parents=True)
    layers = 'F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts'
    subprocess.run(['kicad-cli', 'pcb', 'export', 'gerbers', '--layers', layers, '--subtract-soldermask',
                    '--no-x2', '-o', str(g) + '/', str(PCB)], check=True)
    # 不生成钻孔说明图（drl_map）：嘉立创会把它当成一层画在板子外面，干扰尺寸识别
    subprocess.run(['kicad-cli', 'pcb', 'export', 'drill', '--format', 'excellon', '--excellon-separate-th',
                    '-o', str(g) + '/', str(PCB)], check=True)
    z = OUT / 'eye_test_board_gerber.zip'
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(g.iterdir()):
            zf.write(f, f.name)
    return z


def bom_cpl(board):
    parts = {}
    for line in (HERE / 'parts.tsv').read_text(encoding='utf-8').splitlines():
        ref, value, fp, lcsc, mpn = line.split('\t')
        parts[ref] = (value, fp, lcsc, mpn)
    groups = collections.OrderedDict()
    cpl = []
    for fp in sorted(board.GetFootprints(), key=lambda f: f.GetReference()):
        ref = fp.GetReference()
        if ref not in parts:
            continue
        value, fpname, lcsc, mpn = parts[ref]
        groups.setdefault((value, fpname, lcsc, mpn), []).append(ref)
        pos = fp.GetPosition()
        rot = (fp.GetOrientationDegrees() + JLC_ROT.get(fpname, 0)) % 360
        # 嘉立创坐标：毫米，y 轴向上
        side = 'Bottom' if fp.IsFlipped() else 'Top'      # 背面的件（比如碗沿板的麦克风）要标 Bottom，否则会被贴到正面
        cpl.append([ref, f'{pcbnew.ToMM(pos.x):.3f}mm', f'{-pcbnew.ToMM(pos.y):.3f}mm', side, f'{rot:.0f}'])
    with open(OUT / 'eye_test_board_bom.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #', 'Manufacturer Part'])
        for (value, fpname, lcsc, mpn), refs in groups.items():
            # 嘉立创的位号格子有长度上限：同一种元件很多时拆成几行，每行最多 100 个位号
            refs = sorted(refs, key=lambda r: (r.rstrip('0123456789'), int(r[len(r.rstrip('0123456789')):] or 0)))
            for k in range(0, len(refs), 100):
                w.writerow([value, ','.join(refs[k:k + 100]), fpname, lcsc, mpn])
    with open(OUT / 'eye_test_board_cpl.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
        w.writerows(cpl)
    return sum(len(r) for r in groups.values()), len(groups)


NOTES = {
    'J1': 'USB-C 插座：供电 + 下载程序', 'U1': '5V 转 3.3V 稳压', 'U2': 'ESP32-S3 主控模组（Wi-Fi + 蓝牙）',
    'U3': '电平转换：3.3V 数据信号升到 5V', 'R1': 'EN 上拉', 'R2': '数据线串联电阻', 'R3': 'CC1 下拉（告诉充电器要 5V）',
    'R4': 'CC2 下拉', 'R5': 'BOOT 上拉', 'C9': 'EN 延时上电', 'SW1': 'BOOT 键：按住再插 USB 进入下载模式', 'SW2': 'RESET 键：重启',
}


def schematic(board):
    """原理图（文字版）：主控部分逐个引脚列出；400 颗灯珠的接法统一说明。"""
    pins = collections.defaultdict(list)
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref.startswith('D') or (ref.startswith('C') and ref[1:].isdigit() and int(ref[1:]) > 100) or ref.startswith('H'):
            continue
        for pad in fp.Pads():
            if pad.GetNetname():
                pins[ref].append((pad.GetNumber(), pad.GetNetname()))
    lines = ['# 灯珠测试板 v1 · 原理图（文字版）', '',
             '电路板由 `build_board.py` 直接按下面的连接关系生成，这份文件由 `finish_board.py` 从电路板里导出，两者一致。', '',
             '## 主控部分', '', '| 元件 | 作用 | 引脚 → 网络 |', '| --- | --- | --- |']
    for ref in sorted(pins, key=lambda r: (r.rstrip('0123456789'), int(''.join(c for c in r if c.isdigit()) or 0))):
        conn = '，'.join(f'{n}→{net}' for n, net in sorted(set(pins[ref]), key=lambda x: x[0]))
        lines.append(f'| {ref} | {NOTES.get(ref, "")} | {conn} |')
    lines += ['', '## 灯珠部分（D1–D400）', '',
              '- 每颗 WS2812B-2020：VDD → +5V，VSS → GND，DIN ← 上一颗的 DOUT，DOUT → 下一颗的 DIN。',
              '- D1 的 DIN 接 R2（33Ω）← U3 输出；D400 的 DOUT 不接。',
              '- 串联顺序：从右下角开始，最下一行从右往左，上一行从左往右，蛇形往上。程序里的坐标换算见固件。',
              '- 每颗灯珠旁边一个 100nF 去耦电容（C101–C499，右上角那颗除外）。',
              '- 网络：+5V 来自 USB；+3V3 来自 U1；GND 整层。', '']
    (HERE / 'schematic.md').write_text('\n'.join(lines), encoding='utf-8')


def main():
    if len(sys.argv) > 1:
        import_ses(pathlib.Path(sys.argv[1]))
    board = pcbnew.LoadBoard(str(PCB))
    OUT.mkdir(exist_ok=True)
    z = gerbers()
    n, kinds = bom_cpl(board)
    schematic(board)
    for svg_layers, name in (('F.Cu,F.Silkscreen,Edge.Cuts', 'top'), ('B.Cu,B.Silkscreen,Edge.Cuts', 'bottom')):
        subprocess.run(['kicad-cli', 'pcb', 'export', 'svg', '--layers', svg_layers, '--page-size-mode', '2', '--exclude-drawing-sheet',
                        '-o', str(OUT / f'preview_{name}.svg'), str(PCB)], check=True)
    print(f'gerber: {z.name}; BOM: {n} 个元件 / {kinds} 种')


if __name__ == '__main__':
    main()
