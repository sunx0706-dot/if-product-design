"""把表情数据（tools/glow_faces.py）导出成 C 头文件 firmware/face/face_data.h，给设备固件用。

用法：python3 tools/build_face_data.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from glow_faces import FACES, GRID, lit_cells  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
# 安全相关的样子：颜色和形状固定，不眨眼、不受性格影响
SAFETY = {'confirm', 'error', 'mute'}


def rgb(hex_color):
    h = hex_color.lstrip('#')
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def main():
    names = list(FACES)
    lines = ['/* 自动生成，勿手改：python3 tools/build_face_data.py */', '#ifndef EVE_FACE_DATA_H', '#define EVE_FACE_DATA_H', '',
             '#include <stdint.h>', '', f'#define FACE_GRID {GRID}', f'#define FACE_COUNT {len(names)}', '',
             'typedef struct { uint8_t col, row, level, r, g, b; } face_pixel_t;',
             'typedef struct { const char *name; const face_pixel_t *pixels; uint16_t count; uint8_t safety; } face_def_t;', '',
             'typedef enum {']
    lines += [f'  FACE_{n.upper()},' for n in names] + ['} face_id_t;', '']
    for n in names:
        px = sorted(lit_cells(n))
        body = ', '.join(f'{{{c},{r},{min(255, round(v * 255))},{rgb(col)[0]},{rgb(col)[1]},{rgb(col)[2]}}}' for c, r, v, col in px)
        lines.append(f'static const face_pixel_t FACE_PX_{n.upper()}[{len(px)}] = {{{body}}};')
    lines += ['', 'static const face_def_t FACE_DEFS[FACE_COUNT] = {']
    lines += [f'  {{"{n}", FACE_PX_{n.upper()}, {len(lit_cells(n))}, {1 if n in SAFETY else 0}}},' for n in names]
    lines += ['};', '', '#endif', '']
    out = ROOT / 'firmware' / 'face' / 'face_data.h'
    out.write_text('\n'.join(lines), encoding='utf-8')
    print('built', out.relative_to(ROOT), f'({len(names)} faces)')


if __name__ == '__main__':
    main()
