"""挂坠固件要的数据 → firmware/pendant/pendant_data.h（不要手改，改了 mini_faces.py 或灯板再跑一次）：
  - 灯珠串接顺序：前 23 颗是状态灯圈（每颗的角度），后面是 17×17 点阵里在圆顶内的那些（每颗在第几列、第几行）；
    和 hardware/pendant/build_led.py 的 ring() / matrix() 一样的排法；
  - 小表情（tools/mini_faces.py）：每个表情的颜色和 17×17 每格亮度（0–255）。「充电」的小电池按电量现画，不在这里。

用法：python3 tools/gen_pendant_fw.py
"""
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import mini_faces  # noqa: E402

src = (ROOT / 'hardware' / 'pendant' / 'build_led.py').read_text(encoding='utf-8')
num = lambda name: float(re.search(rf'^{name} = ([\d.]+)', src, re.M).group(1))
PITCH, GRID_N, MATRIX_R, RING_STEP = num('PITCH'), int(num('GRID_N')), num('MATRIX_R'), int(num('RING_STEP'))

ring = [-RING_STEP - RING_STEP * k for k in range(360 // RING_STEP - 1)]   # 和 build_led.ring() 一样
half = GRID_N // 2
matrix = []
k = 0
for i in range(half, -half - 1, -1):                                         # 和 build_led.matrix() 一样：从最右一列开始蛇形
    rows = [j for j in range(-half, half + 1) if math.hypot(i * PITCH, j * PITCH) <= MATRIX_R]
    if not rows:
        continue
    up = k % 2 == 0
    for j in sorted(rows, reverse=up):
        matrix.append((i + half, j + half))
    k += 1

out = ['/* 由 tools/gen_pendant_fw.py 生成，不要手改。 */', '#ifndef EVE_PENDANT_DATA_H', '#define EVE_PENDANT_DATA_H', '#include <stdint.h>', '',
       f'#define PD_GRID {GRID_N}', f'#define PD_RING {len(ring)}', f'#define PD_MATRIX {len(matrix)}', '#define PD_TOTAL (PD_RING + PD_MATRIX)', '',
       '/* 状态灯圈每颗的角度（度，从正面看：0 = 右边，往上为正，逆时针；天线在右边 0° 那一格空着） */',
       'static const int16_t PD_RING_DEG[PD_RING] = {' + ', '.join(str(-a) for a in ring) + '};', '',
       '/* 点阵每颗在第几列（0 = 从正面看最左）、第几行（0 = 最上） */',
       'static const uint8_t PD_MATRIX_CR[PD_MATRIX][2] = {' + ', '.join(f'{{{c}, {r}}}' for c, r in matrix) + '};', '']
# 灯板是从正面看画的吗？build_led 按「灯珠面」画，x 向右、y 向下，和小表情（列从左、行从上）一致
names = [n for n in mini_faces.FACES if n != 'charging']
out.append(f'#define PD_FACES {len(names)}')
out.append('typedef struct { const char *name; uint8_t rgb[3]; uint8_t cells[PD_GRID * PD_GRID]; } pd_face_t;')
out.append('static const pd_face_t PD_FACE_DATA[PD_FACES] = {')
for n in names:
    col = mini_faces.color(n).lstrip('#')
    rgb = [int(col[i:i + 2], 16) for i in (0, 2, 4)]
    cells = mini_faces.cells(n)
    vals = [round(cells.get((c, r), 0) * 255) for r in range(GRID_N) for c in range(GRID_N)]
    out.append(f'    {{"{n}", {{{rgb[0]}, {rgb[1]}, {rgb[2]}}}, {{' + ','.join(map(str, vals)) + '}},')
out.append('};')
ch = mini_faces.color('charging').lstrip('#')
out.append(f'static const uint8_t PD_CHARGING_RGB[3] = {{{int(ch[0:2], 16)}, {int(ch[2:4], 16)}, {int(ch[4:6], 16)}}};')
out += ['', '#endif', '']
dst = ROOT / 'firmware' / 'pendant' / 'pendant_data.h'
dst.write_text('\n'.join(out), encoding='utf-8')
print(dst, len(ring), 'ring +', len(matrix), 'matrix')
