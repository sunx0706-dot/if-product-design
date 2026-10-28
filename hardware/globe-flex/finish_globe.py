"""球面灯珠软板：出嘉立创下单要的生产文件、预览图，以及固件用的灯珠位置表。

用法：python3 finish_globe.py
输出 production/：globe_flex_gerber.zip、globe_flex_bom.csv、globe_flex_cpl.csv、预览图；
      firmware/face/globe_map.h（每颗灯在球上的位置：第几圈、方位角 → 第几路第几颗）
"""
import importlib.util
import json
import pathlib
import shutil
import subprocess
import zipfile

import pcbnew

import geometry as G

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('finish_board', HERE.parent / 'eye-test-board' / 'finish_board.py')
fin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fin)
fin.HERE, fin.OUT = HERE, HERE / 'production'
PCB = HERE / 'globe_flex.kicad_pcb'


def gerbers():
    g = fin.OUT / 'gerber'
    if g.exists():
        shutil.rmtree(g)
    g.mkdir(parents=True)
    layers = 'F.Cu,B.Cu,F.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts'
    subprocess.run(['kicad-cli', 'pcb', 'export', 'gerbers', '--layers', layers, '--subtract-soldermask', '--no-x2',
                    '-o', str(g) + '/', str(PCB)], check=True, capture_output=True)
    subprocess.run(['kicad-cli', 'pcb', 'export', 'drill', '--format', 'excellon', '--excellon-separate-th',
                    '-o', str(g) + '/', str(PCB)], check=True, capture_output=True)
    z = fin.OUT / 'globe_flex_gerber.zip'
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(g.iterdir()):
            zf.write(f, f.name)


def globe_map():
    order = json.loads((HERE / 'led_order.json').read_text(encoding='utf-8'))
    counts = {'A': 0, 'B': 0}
    for ch, n, k, a in order:
        counts[ch] = max(counts[ch], n + 1)
    lines = ['/* 球面灯珠（hardware/globe-flex）的位置表，由 finish_globe.py 生成，不要手改。',
             ' * 整球 3 片一样的软板，每片 A、B 两路；第 p 片（0–2）的方位角要再加 p × 120°。',
             ' * 每一项：第几圈（1–27，从球顶往下）、方位角（0.01°，相对这一片的竖脊）。按「路、序号」排好。 */',
             '#ifndef EVE_GLOBE_MAP_H', '#define EVE_GLOBE_MAP_H', '#include <stdint.h>',
             f'#define GLOBE_PIECES {G.PIECES}', f'#define GLOBE_LED_A {counts["A"]}', f'#define GLOBE_LED_B {counts["B"]}',
             f'#define GLOBE_ROWS {G.N_ROWS}', f'#define GLOBE_ROW_DEG {G.DPHI * 180 / 3.141592653589793:.6f}f   /* 相邻两圈的极角差 */',
             'typedef struct { uint8_t row; int16_t az_cdeg; } globe_led_t;']
    for ch in ('A', 'B'):
        items = [x for x in order if x[0] == ch]
        lines.append(f'static const globe_led_t GLOBE_{ch}[GLOBE_LED_{ch}] = {{')
        lines += [f'    {{{k}, {round(a * 100)}}},' for _, _, k, a in sorted(items, key=lambda t: t[1])]
        lines.append('};')
    lines += ['#endif', '']
    (HERE.parent.parent / 'firmware' / 'face' / 'globe_map.h').write_text('\n'.join(lines), encoding='utf-8')
    return counts


def main():
    fin.OUT.mkdir(exist_ok=True)
    gerbers()
    board = pcbnew.LoadBoard(str(PCB))
    n, kinds = fin.bom_cpl(board)
    for kind in ('bom', 'cpl'):
        (fin.OUT / f'eye_test_board_{kind}.csv').rename(fin.OUT / f'globe_flex_{kind}.csv')
    for layers, name in (('F.Cu,F.Silkscreen,Edge.Cuts', 'top'), ('B.Cu,B.Silkscreen,Edge.Cuts', 'bottom')):
        subprocess.run(['kicad-cli', 'pcb', 'export', 'svg', '--layers', layers, '--page-size-mode', '2', '--exclude-drawing-sheet',
                        '-o', str(fin.OUT / f'preview_{name}.svg'), str(PCB)], check=True, capture_output=True)
    counts = globe_map()
    print(f'BOM: {n} 个元件 / {kinds} 种；A 路 {counts["A"]} 颗，B 路 {counts["B"]} 颗')


if __name__ == '__main__':
    main()
