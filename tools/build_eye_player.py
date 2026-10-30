"""外观样机用的「眼睛播放器」：static-html/eyes.html。

旧手机用浏览器打开这个网页，放进亚克力球罩后面，就能看到 IF 的像素眼睛在球里眨眼、换表情。
不用买像素屏、不用焊接。点一下屏幕换下一个表情；双击进入全屏。

用法：python3 tools/build_eye_player.py
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from glow_faces import FACES, _rects, coverage  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
PITCH, CELL = 10, 8.4

# (表情, 停留毫秒)：平时多、眨眼短，像在发呆、看你、开心、想事情
SEQUENCE = [('calm', 2600), ('blink', 140), ('calm', 1800), ('look_left', 1400), ('calm', 900), ('happy', 2200),
            ('calm', 1500), ('blink', 140), ('calm', 1200), ('curious', 1800), ('puzzled', 1800), ('joy', 2000),
            ('calm', 1600), ('look_up', 1200), ('content', 2000), ('blink', 140), ('calm', 1400), ('shy', 1800),
            ('sleepy', 2400), ('calm', 1500), ('wink', 1200), ('calm', 1400), ('thinking', 2000), ('exclaim', 1200),
            ('starry', 1800), ('calm', 1500), ('blink', 140), ('love', 1800), ('calm', 1600), ('cute', 1800), ('yawn', 1600), ('sleeping', 2600)]


def face_group(name):
    shape, color, extras = FACES[name]
    parts = []
    for op, d in _rects(coverage(shape), PITCH, CELL):
        parts.append(f'<path d="{d}" fill="{color}" opacity="{op:.2f}" filter="url(#g)"></path><path d="{d}" fill="{color}" opacity="{op:.2f}"></path>')
    for ex_shape, ex_color, ex_op in extras:
        for op, d in _rects(coverage(ex_shape), PITCH, CELL):
            parts.append(f'<path d="{d}" fill="{ex_color}" opacity="{op * ex_op:.2f}"></path>')
    return ''.join(parts)


def build():
    names = sorted({n for n, _ in SEQUENCE})
    faces = {n: face_group(n) for n in names}
    html = f'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="theme-color" content="#000000">
<title>IF 的眼睛</title>
<style>
html, body {{ margin: 0; height: 100%; background: #000; overflow: hidden; }}
svg {{ position: fixed; inset: 0; width: 100vw; height: 100vh; }}
#tip {{ position: fixed; left: 0; right: 0; bottom: 24px; text-align: center; color: #333; font: 13px system-ui, sans-serif; transition: opacity 1s; }}
</style>
</head>
<body>
<svg viewBox="-170 -170 340 340" preserveAspectRatio="xMidYMid meet" aria-label="IF 的像素眼睛">
<defs><filter id="g" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="6"></feGaussianBlur></filter></defs>
<g id="face"></g>
</svg>
<div id="tip">点一下换表情 · 双击全屏 · 把亮度调到最高</div>
<script>
const FACES = {json.dumps(faces, ensure_ascii=False)};
const SEQ = {json.dumps(SEQUENCE)};
const face = document.getElementById('face');
let i = 0, timer = null;
function show() {{
  const [name, ms] = SEQ[i];
  face.innerHTML = FACES[name];
  timer = setTimeout(() => {{ i = (i + 1) % SEQ.length; show(); }}, ms);
}}
document.body.addEventListener('click', () => {{ clearTimeout(timer); i = (i + 1) % SEQ.length; show(); }});
document.body.addEventListener('dblclick', () => {{ const el = document.documentElement; (el.requestFullscreen || el.webkitRequestFullscreen || (() => {{}})).call(el); }});
setTimeout(() => {{ document.getElementById('tip').style.opacity = 0; }}, 4000);
// 防止手机自动锁屏（支持的浏览器上）
if ('wakeLock' in navigator) {{ navigator.wakeLock.request('screen').catch(() => {{}}); }}
show();
</script>
</body>
</html>
'''
    (ROOT / 'static-html' / 'eyes.html').write_text(html, encoding='utf-8')
    print('built eyes.html')


if __name__ == '__main__':
    build()
