"""工作页 static-html/X12-Pixels.html：「画给你看」的现成画面，球上（32×32）和挂坠上（17×17）各是什么样子。

画法用的是大脑里的 brain/eve/pixels.py（和固件一模一样），动图放在 static-html/pixels/。
用法：python3 tools/build_pixel_scenes.py
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'brain'))
from build_faces import SHELL, header, page  # noqa: E402
from eve import pixels  # noqa: E402

OUT = ROOT / 'static-html' / 'pixels'
SECONDS = {'hourglass': 180, 'countdown': 90, 'sunrise': 40}       # 计时的按快进看


def build():
    OUT.mkdir(exist_ok=True)
    cells = []
    for name, desc in pixels.PRESETS.items():
        data, sec = pixels.build({'preset': name, 'seconds': SECONDS.get(name, 30)})
        for n, cell in ((32, 6), (17, 6)):
            (OUT / f'{name}_{n}.gif').write_bytes(pixels.gif(data, n=n, cell=cell, seconds=4, fps=8))
        cells.append(f'<div style="display: flex; flex-direction: column; gap: 6px; width: 290px">'
                     f'<div style="display: flex; gap: 10px; align-items: flex-end">'
                     f'<img src="pixels/{name}_32.gif" width="192" height="192" style="border-radius: 50%; background: #08080A">'
                     f'<img src="pixels/{name}_17.gif" width="77" height="77" style="border-radius: 50%; background: #08080A"></div>'
                     f'<div style="font-size: 15px; color: #EEF1F6">{name}</div>'
                     f'<div style="font-size: 12px; line-height: 1.5; color: #A1A9B6">{desc}</div></div>')
    body = (SHELL.format(gap=24)
            + header('工作页 · 画给你看', '一句话，画在球上和挂坠上',
                     '「给我一个 3 分钟的沙漏」「画个下雨」：大脑选一个现成的画面，或用方块、圆、线、粒子自己拼，发给设备，设备按真实时间自己动'
                     '（沙漏、倒计时断网也能走完，到点叮一声）。大图是球的正面 32×32，小图是挂坠 17×17。计时类的这里是快进。', 700)
            + '<div style="display: flex; flex-wrap: wrap; gap: 22px 18px">' + ''.join(cells) + '</div>\n</div>\n')
    (ROOT / 'static-html' / 'X12-Pixels.html').write_text(page('画给你看', body).replace('height: 900px', 'min-height: 900px'), encoding='utf-8')


if __name__ == '__main__':
    build()
