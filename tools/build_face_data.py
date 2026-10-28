"""把表情数据（tools/glow_faces.py）导出给设备固件和网页预览用。

生成：
  firmware/face/face_data.h    每个表情：两只眼睛的参数、嘴的参数、主色，以及符号 / 附加形状的像素（固件用）
  firmware/face/face_ref.h     每个表情静止时 32×32 网格的「标准答案」（测试用：固件算出来的必须和这里一样）
  firmware/face/face_data.json 和 face_data.h 一样的数据（网页预览里实时变形用）

用法：python3 tools/build_face_data.py
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from glow_faces import (EYE_FIELDS, GRID, MOUTH_FIELDS, MX, MY, NAMES, SPEC, SS, coverage, lit_cells)  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'firmware' / 'face'


def rgb(hex_color):
    h = hex_color.lstrip('#')
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def fixed_pixels(sp):
    """符号（用主色）+ 附加形状（各自颜色和亮度）：这些不变形，换表情时淡入淡出。"""
    out = []
    if sp['symbol']:
        out += [(c, r, v, sp['color']) for (c, r), v in coverage(sp['symbol']).items()]
    for shape, color, op in sp['overlays']:
        out += [(c, r, v * op, color) for (c, r), v in coverage(shape).items()]
    return sorted(out)


def f(v):
    t = f'{v + 0.0:.5g}'
    if '.' not in t and 'e' not in t:
        t += '.0'
    return t + 'f'


def main():
    names = list(SPEC)
    lines = ['/* 自动生成，勿手改：python3 tools/build_face_data.py */', '#ifndef EVE_FACE_DATA_H', '#define EVE_FACE_DATA_H', '',
             '#include <stdint.h>', '', f'#define FACE_GRID {GRID}', f'#define FACE_COUNT {len(names)}', f'#define FACE_SS {SS}',
             f'#define FACE_MOUTH_X {f(MX)}', f'#define FACE_MOUTH_Y {f(MY)}', '',
             '/* 一只眼睛：位置、大小、圆角（n：2 = 椭圆，越大越方）、旋转；上下眼皮（相对中心的偏移和斜率）；'
             '下切口 / 上切口（挖掉一个椭圆做月牙）；高光小洞；外侧暗灯 */',
             'typedef struct { float ' + ', '.join(EYE_FIELDS) + '; } face_eye_t;',
             '/* 嘴：椭圆，top_off 以上切掉（大笑的半圆），中间可以挖空（圆嘴） */',
             'typedef struct { float ' + ', '.join(MOUTH_FIELDS) + '; } face_mouth_t;',
             'typedef struct { uint8_t col, row, level, r, g, b; } face_pixel_t;',
             'typedef struct {', '    const char *name;', '    face_eye_t l, r;', '    face_mouth_t m;', '    uint8_t rgb[3];',
             '    const face_pixel_t *pixels;   /* 符号和附加形状（爱心、眼泪、脸红…），不变形，换表情时淡入淡出 */',
             '    uint16_t count;', '    uint8_t safety;               /* 安全状态：颜色和样子固定，立刻出现 */', '} face_def_t;', '',
             'typedef enum {']
    lines += [f'  FACE_{n.upper()},' for n in names] + ['} face_id_t;', '']
    js = {'grid': GRID, 'ss': SS, 'mouth': [MX, MY], 'eye_fields': EYE_FIELDS, 'mouth_fields': MOUTH_FIELDS, 'faces': []}
    for n in names:
        px = fixed_pixels(SPEC[n])
        body = ', '.join(f'{{{c},{r},{min(255, round(v * 255))},{rgb(col)[0]},{rgb(col)[1]},{rgb(col)[2]}}}' for c, r, v, col in px)
        lines.append(f'static const face_pixel_t FACE_PX_{n.upper()}[{max(1, len(px))}] = {{{body or "{0}"}}};')
    lines += ['', 'static const face_def_t FACE_DEFS[FACE_COUNT] = {']
    for n in names:
        sp = SPEC[n]
        r_, g_, b_ = rgb(sp['color'])
        eye = lambda e: '{' + ', '.join(f(v) for v in e.values()) + '}'  # noqa: E731
        lines.append(f'  {{"{n}", {eye(sp["l"])}, {eye(sp["r"])}, {{{", ".join(f(v) for v in sp["mouth"].values())}}}, '
                     f'{{{r_}, {g_}, {b_}}}, FACE_PX_{n.upper()}, {len(fixed_pixels(sp))}, {1 if sp["safety"] else 0}}},')
        js['faces'].append({'name': n, 'cn': NAMES[n], 'l': sp['l'].values(), 'r': sp['r'].values(), 'm': sp['mouth'].values(),
                            'rgb': [r_, g_, b_], 'safety': sp['safety'],
                            'px': [[c, r, min(255, round(v * 255)), *rgb(col)] for c, r, v, col in fixed_pixels(sp)]})
    lines += ['};', '', '#endif', '']
    (OUT / 'face_data.h').write_text('\n'.join(lines), encoding='utf-8')
    (OUT / 'face_data.json').write_text(json.dumps(js, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')

    # 标准答案：静止时每一格的颜色（所有形状的亮度 × 颜色加起来）
    ref = ['/* 自动生成，勿手改：python3 tools/build_face_data.py。每个表情静止时 32×32 网格的颜色（测试用） */',
           '#ifndef EVE_FACE_REF_H', '#define EVE_FACE_REF_H', '#include <stdint.h>',
           'typedef struct { uint8_t col, row, r, g, b; } face_ref_px_t;']
    table = []
    for n in names:
        acc = {}
        for c, r, v, col in lit_cells(n):
            a = acc.setdefault((c, r), [0.0, 0.0, 0.0])
            for i, ch in enumerate(rgb(col)):
                a[i] += v * ch
        px = [(c, r, *[min(255, round(x)) for x in a]) for (c, r), a in sorted(acc.items())]
        ref.append(f'static const face_ref_px_t REF_{n.upper()}[{len(px)}] = {{' +
                   ', '.join('{%d,%d,%d,%d,%d}' % p for p in px) + '};')
        table.append(f'  {{REF_{n.upper()}, {len(px)}}},')
    ref += ['static const struct { const face_ref_px_t *px; uint16_t count; } FACE_REF[] = {'] + table + ['};', '#endif', '']
    (OUT / 'face_ref.h').write_text('\n'.join(ref), encoding='utf-8')
    print('built firmware/face/face_data.h, face_ref.h, face_data.json', f'({len(names)} faces)')


if __name__ == '__main__':
    main()
