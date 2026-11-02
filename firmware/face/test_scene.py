"""检查「画给你看」的固件 C 版（pixel_scene.c）和大脑 Python 版（brain/eve/pixels.py）画出来一样：python3 test_scene.py
每个现成画面 + 一个自己拼的画面，在 17×17（挂坠）和 32×32（球）上各取几个时刻逐格对比。
C 用 float、Python 用 double，边界上的格子偶尔差一格：每帧允许不超过 2% 的格子差得多。"""
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / 'brain'))
from eve import pixels  # noqa: E402

scenes = {name: pixels.build({'preset': name, 'seconds': 60})[0] for name in pixels.PRESETS}
scenes['custom'] = pixels.build({'items': [
    {'kind': 'rect', 'x': .1, 'y': .1, 'w': .3, 'h': .2, 'color': '#FF0000', 'anim': 'bounce', 'dx': .3, 'period_s': 2},
    {'kind': 'line', 'x': .5, 'y': .5, 'x2': .5, 'y2': .1, 'anim': 'spin', 'period_s': 4},
    {'kind': 'triangle', 'points': [[.2, .8], [.5, .5], [.8, .8]], 'color': '#00FF88', 'anim': 'spin', 'period_s': 5},
    {'kind': 'text', 'text': 'HI!', 'x': .1, 'y': .6},
    {'kind': 'particles', 'particle': 'sparkle', 'count': 20},
], 'seconds': 20})[0]
cases = [(name, data, n, t) for name, data in scenes.items() for n in (17, 32) for t in (0, 777, 12345, 59000)]
inp = ''.join(f'{d.hex()} {n} {t}\n' for _, d, n, t in cases)
out = subprocess.run(['./scene_dump'], input=inp, capture_output=True, text=True, check=True).stdout.strip().split('\n')
bad = 0
for (name, data, n, t), line in zip(cases, out):
    if line == 'bad':
        print(f'{name}：C 版读不了这份描述'); bad += 1; continue
    c = list(map(int, line.split()))
    py = pixels.render(pixels.decode(data), t, n)
    off = sum(1 for i in range(n * n) if max(abs(c[i * 3 + k] - py[i * 3 + k]) for k in range(3)) > 8)
    if off > n * n * 0.02:
        print(f'{name} {n}×{n} {t} ms：{off} 格不一样'); bad += 1
print(f'画面：{len(cases)} 帧对比，{bad} 帧不一致')
sys.exit(1 if bad else 0)
