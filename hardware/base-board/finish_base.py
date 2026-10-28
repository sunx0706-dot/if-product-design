"""把自动布线结果并回底座主板，再出嘉立创下单要的生产文件（和灯珠测试板同一套流程）。

用法：python3 finish_base.py base_board.ses
输出 production/：base_board_gerber.zip、base_board_bom.csv、base_board_cpl.csv、预览图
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
route.FULL = fin.PCB = HERE / 'base_board.kicad_pcb'
fin.HERE, fin.OUT = HERE, HERE / 'production'

NOTES = {
    'J1': '12V 电源插座', 'F1': '自恢复保险丝', 'D1': 'TVS：插反 / 过压保护', 'U1': '12V → 5V 降压（最大 5A）', 'L1': '降压电感',
    'U2': '5V → 3.3V', 'J2': 'USB-C：只用来给底座的 ESP32 下载程序', 'D2': 'USB 供电二极管（防倒灌）',
    'U3': 'ESP32-S3：底座辅助主控', 'SW1': '硬件静音开关：直接断开麦克风电源，同时点亮红灯', 'SW2': 'RESET', 'SW3': 'BOOT',
    'U4': '碗沿灯数据 3.3V → 5V', 'U5': 'I2S 功放 3W', 'U6': '云台电机三相驱动', 'U7': '麦克风时钟缓冲：由 MIC_VDD 供电，静音时一起断电', 'Q1': '挂坠无线充电源开关', 'Q2': 'Q1 的驱动管',
    'J5': '喇叭', 'J6': '电机三相线', 'J7': '磁编码器（测转角）', 'J8': '指纹模块（R502 类）', 'J9': '挂坠无线充发射模块',
    'J10': '碗沿板：4 颗麦克风 + 状态灯 + 静音红灯', 'J11': '滑环：5V / 地（去球里）', 'J12': '滑环：声音、串口（去球里）',
}


def schematic(board):
    pins = collections.defaultdict(list)
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname():
                pins[fp.GetReference()].append((pad.GetNumber(), pad.GetNetname()))
    lines = ['# 底座主板 v0.1 · 原理图（文字版）', '',
             '电路板由 `build_base.py` 按下面的连接关系生成，这份文件由 `finish_base.py` 从电路板里导出，两者一致。', '',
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
    z.rename(fin.OUT / 'base_board_gerber.zip')
    n, kinds = fin.bom_cpl(board)
    for kind in ('bom', 'cpl'):
        (fin.OUT / f'eye_test_board_{kind}.csv').rename(fin.OUT / f'base_board_{kind}.csv')
    schematic(board)
    import subprocess
    for layers, name in (('F.Cu,F.Silkscreen,Edge.Cuts', 'top'), ('B.Cu,B.Silkscreen,Edge.Cuts', 'bottom')):
        subprocess.run(['kicad-cli', 'pcb', 'export', 'svg', '--layers', layers, '--page-size-mode', '2', '--exclude-drawing-sheet',
                        '-o', str(fin.OUT / f'preview_{name}.svg'), str(fin.PCB)], check=True)
    print(f'BOM: {n} 个元件 / {kinds} 种')


if __name__ == '__main__':
    main()
