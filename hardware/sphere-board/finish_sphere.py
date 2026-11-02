"""把自动布线结果并回球内主板，再出嘉立创下单要的生产文件（和灯珠测试板同一套流程）。

用法：python3 finish_sphere.py sphere_board.ses
输出 production/：sphere_board_gerber.zip、sphere_board_bom.csv、sphere_board_cpl.csv、预览图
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
route.FULL = fin.PCB = HERE / 'sphere_board.kicad_pcb'
fin.HERE, fin.OUT = HERE, HERE / 'production'

NOTES = {
    'U3': 'ESP32-P4：主控（芯片内 32 MB PSRAM）', 'U4': '16 MB 闪存', 'Y1': '40 MHz 晶振', 'U2': 'P4 内核供电 DCDC（电压由 P4 控制）',
    'U1': '5V → 3.3V（2A）', 'L1': '3.3V 降压电感', 'L2': '内核降压电感', 'U5': 'ESP32-C5：双频 Wi-Fi 6 / 蓝牙（SDIO 接 P4）',
    'U6': '8 路灯珠数据 3.3V → 5V', 'J1': '滑环电源（5V / 地）', 'J2': '滑环信号（声音、底座串口）', 'J3': 'USB-C：下载程序',
    'J4': '摄像头（树莓派 15 针排线）', 'J8': '球顶磁场小板（认头盔、发箍）', 'J5': '灯珠数据 8 路', 'J6': '灯珠电源', 'SW1': 'RESET', 'SW2': 'BOOT（按住上电 = 下载模式）',
    'D1': 'USB 供电二极管', 'R8': 'MIPI DSI 外接电阻', 'R9': 'MIPI CSI 外接电阻',
}


def schematic(board):
    pins = collections.defaultdict(list)
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname():
                pins[fp.GetReference()].append((pad.GetNumber(), pad.GetNetname()))
    lines = ['# 球内主板 v0.1 · 原理图（文字版）', '',
             '电路板由 `build_sphere.py` 按下面的连接关系生成，这份文件由 `finish_sphere.py` 从电路板里导出，两者一致。', '',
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
    z.rename(fin.OUT / 'sphere_board_gerber.zip')
    n, kinds = fin.bom_cpl(board)
    for kind in ('bom', 'cpl'):
        (fin.OUT / f'eye_test_board_{kind}.csv').rename(fin.OUT / f'sphere_board_{kind}.csv')
    schematic(board)
    import subprocess
    for layers, name in (('F.Cu,F.Silkscreen,Edge.Cuts', 'top'), ('B.Cu,B.Silkscreen,Edge.Cuts', 'bottom')):
        subprocess.run(['kicad-cli', 'pcb', 'export', 'svg', '--layers', layers, '--page-size-mode', '2', '--exclude-drawing-sheet',
                        '-o', str(fin.OUT / f'preview_{name}.svg'), str(fin.PCB)], check=True)
    print(f'BOM: {n} 个元件 / {kinds} 种')


if __name__ == '__main__':
    main()
