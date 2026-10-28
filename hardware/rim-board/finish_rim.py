"""把自动布线结果并回碗沿板，再出嘉立创下单要的生产文件（和灯珠测试板同一套流程）。

用法：python3 finish_rim.py rim_board.ses
输出 production/：rim_board_gerber.zip、rim_board_bom.csv、rim_board_cpl.csv、预览图
"""
import collections
import importlib.util
import pathlib
import sys

import pcbnew

HERE = pathlib.Path(__file__).resolve().parent
EYE = HERE.parent / 'eye-test-board'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


route = load('route_mcu', EYE / 'route_mcu.py')
fin = load('finish_board', EYE / 'finish_board.py')
route.FULL = fin.PCB = HERE / 'rim_board.kicad_pcb'
fin.HERE, fin.OUT = HERE, HERE / 'production'

NOTES = {
    'J1': '排线插座：接底座主板 J10', 'U1': '麦克风时钟缓冲（由 MIC_VDD 供电，静音时一起断电）', 'C1': '5V 储能',
    'MK1': '麦克风 1（左，数据线 0）', 'MK2': '麦克风 2（右，数据线 0）', 'MK3': '麦克风 3（左，数据线 1）', 'MK4': '麦克风 4（右，数据线 1）',
    'D1': '状态灯第 1 颗（共 24 颗，串在一起）', 'D25': '静音红灯：电直接来自静音开关', 'R3': '红灯限流', 'R1': '数据线下拉', 'R2': '数据线下拉',
}


def schematic(board):
    pins = collections.defaultdict(list)
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname():
                pins[fp.GetReference()].append((pad.GetNumber(), pad.GetNetname()))
    lines = ['# 碗沿板 v0.1 · 原理图（文字版）', '',
             '电路板由 `build_rim.py` 按下面的连接关系生成，这份文件由 `finish_rim.py` 从电路板里导出，两者一致。', '',
             '| 元件 | 作用 | 引脚 → 网络 |', '| --- | --- | --- |']
    for ref in sorted(pins, key=lambda r: (r.rstrip('0123456789'), int(''.join(c for c in r if c.isdigit()) or 0))):
        conn = '，'.join(f'{n}→{net}' for n, net in sorted(set(pins[ref]), key=lambda x: x[0]))
        lines.append(f'| {ref} | {NOTES.get(ref, "")} | {conn} |')
    (HERE / 'schematic.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def main():
    if len(sys.argv) > 1:
        route.merge(sys.argv[1])
    board = pcbnew.LoadBoard(str(fin.PCB))
    fin.OUT.mkdir(exist_ok=True)
    z = fin.gerbers()
    z.rename(fin.OUT / 'rim_board_gerber.zip')
    n, kinds = fin.bom_cpl(board)
    for kind in ('bom', 'cpl'):
        (fin.OUT / f'eye_test_board_{kind}.csv').rename(fin.OUT / f'rim_board_{kind}.csv')
    schematic(board)
    import subprocess
    for layers, name in (('F.Cu,F.Silkscreen,Edge.Cuts', 'top'), ('B.Cu,B.Silkscreen,Edge.Cuts', 'bottom')):
        subprocess.run(['kicad-cli', 'pcb', 'export', 'svg', '--layers', layers, '--page-size-mode', '2', '--exclude-drawing-sheet',
                        '-o', str(fin.OUT / f'preview_{name}.svg'), str(fin.PCB)], check=True)
    print(f'BOM: {n} 个元件 / {kinds} 种')


if __name__ == '__main__':
    main()
