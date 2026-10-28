"""生成 model/home_unit_blender.py：把 tools/blender_template.py 和当前的表情数据（tools/glow_faces.py）合成一个独立脚本。

用法：python3 tools/build_blender.py
"""
import json
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from glow_faces import FACES, lit_cells  # noqa: E402
import mini_faces  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
faces = {name: [[c, r, round(v, 3), col] for c, r, v, col in sorted(lit_cells(name))] for name in FACES}
src = (ROOT / 'tools' / 'blender_template.py').read_text(encoding='utf-8')
mini = {n: [[[c, r, round(v, 3)] for (c, r), v in sorted(mini_faces.cells(n).items())], mini_faces.color(n)] for n in mini_faces.FACES}
sys.path.insert(0, str(ROOT / 'hardware' / 'globe-flex'))
import geometry  # noqa: E402
leds = [[k, round((a + p * geometry.SPAN - geometry.SPAN / 2 + 180) % 360 - 180, 3)]   # 正前方 = 第 0、1 片之间的接缝
        for p in range(geometry.PIECES) for _, k, _, a, _, _, _ in geometry.leds()]
src = src.replace('__LEDS__', json.dumps(leds, separators=(',', ':'))).replace('__ROW_DEG__', repr(math.degrees(geometry.DPHI)))
src = src.replace('__FACES__', json.dumps(faces, separators=(',', ':'))).replace('__MINI__', json.dumps(mini, separators=(',', ':')))
out = ROOT / 'model' / 'home_unit_blender.py'
out.parent.mkdir(exist_ok=True)
out.write_text(src, encoding='utf-8')
print('built', out.relative_to(ROOT))
