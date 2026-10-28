"""把自动布线结果并回灯珠板，再出嘉立创下单要的生产文件（和灯珠测试板同一套流程）。

用法：python3 finish_led.py led_board.ses
输出 production/：led_board_gerber.zip、led_board_bom.csv、led_board_cpl.csv、预览图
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
route.FULL = fin.PCB = HERE / 'led_board.kicad_pcb'
fin.HERE, fin.OUT = HERE, HERE / 'production'

NOTES = {'J1': '数据 4 路（接球内主板 J5）', 'J2': '电源（接球内主板 J6）'}


def led_map():
    """导出固件用的对应表：表情网格 (列, 行) → 第几路、这一路的第几颗。写成 firmware/face/led_map.h。"""
    spec = importlib.util.spec_from_file_location('build_led', HERE / 'build_led.py')
    bl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bl)
    rows = []
    for ch, chain in enumerate(bl.chains(bl.fit_pixels())):
        for i, item in enumerate(chain):
            rows.append((item[5], item[3], ch, i))
    counts = [sum(1 for r in rows if r[2] == ch) for ch in range(len(bl.CHANNELS))]
    lines = ['/* 灯珠板（hardware/led-board）的像素对应表，由 finish_led.py 生成，不要手改。',
             ' * 每一项：表情网格的列、行 → 第几路数据、这一路的第几颗。 */',
             '#ifndef EVE_LED_MAP_H', '#define EVE_LED_MAP_H', '#include <stdint.h>',
             f'#define LED_COUNT {len(rows)}', f'#define LED_CHANNELS {len(counts)}',
             'static const uint16_t LED_PER_CHANNEL[LED_CHANNELS] = {' + ', '.join(map(str, counts)) + '};',
             'static const uint8_t LED_MAP[LED_COUNT][4] = {  /* 列, 行, 路, 序号（序号 < 256） */']
    for c, r, ch, i in sorted(rows, key=lambda t: (t[2], t[3])):
        lines.append(f'    {{{c}, {r}, {ch}, {i}}},')
    lines += ['};', '#endif', '']
    (HERE.parent.parent / 'firmware' / 'face' / 'led_map.h').write_text('\n'.join(lines), encoding='utf-8')
    return len(rows), counts


def schematic(board):
    pins = collections.defaultdict(list)
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname():
                pins[fp.GetReference()].append((pad.GetNumber(), pad.GetNetname()))
    lines = ['# 灯珠板 v0.1 · 原理图（文字版）', '',
             '电路板由 `build_led.py` 按下面的连接关系生成，这份文件由 `finish_led.py` 从电路板里导出，两者一致。', '',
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
    z.rename(fin.OUT / 'led_board_gerber.zip')
    n, kinds = fin.bom_cpl(board)
    for kind in ('bom', 'cpl'):
        (fin.OUT / f'eye_test_board_{kind}.csv').rename(fin.OUT / f'led_board_{kind}.csv')
    schematic(board)
    import subprocess
    for layers, name in (('F.Cu,F.Silkscreen,Edge.Cuts', 'top'), ('B.Cu,B.Silkscreen,Edge.Cuts', 'bottom')):
        subprocess.run(['kicad-cli', 'pcb', 'export', 'svg', '--layers', layers, '--page-size-mode', '2', '--exclude-drawing-sheet',
                        '-o', str(fin.OUT / f'preview_{name}.svg'), str(fin.PCB)], check=True)
    total, counts = led_map()
    print(f'BOM: {n} 个元件 / {kinds} 种；灯珠 {total} 颗，4 路分别 {counts}')


if __name__ == '__main__':
    main()
