"""宣传片：把渲染核心和固件数据塞进 video/promo_src.html，得到能直接打开的 video/out/promo.html；
加 --mp4 再录成 1080p 视频（每帧由无头浏览器画好交给 ffmpeg，配乐也是网页里代码合成的）。

用法：
  (cd firmware/face && make preview)       # 先让固件把演示帧算出来（开机、氛围灯、音乐那几段要用）
  python3 tools/build_promo.py              # → video/out/promo.html
  python3 tools/build_promo.py --mp4        # → video/伊芙IF_宣传片_1080p.mp4（几分钟）
"""
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FACE = ROOT / 'firmware' / 'face'
OUT = ROOT / 'video' / 'out'
sys.path[:0] = [str(ROOT / 'tools')]
import mini_faces  # noqa: E402

page = (ROOT / 'video' / 'promo_src.html').read_text(encoding='utf-8')
preview = (FACE / 'globe_preview.html').read_text(encoding='utf-8')
core = re.search(r'/\*CORE\{\*/(.*?)/\*\}CORE\*/', preview, re.S).group(1)
mini = {n: {'color': mini_faces.color(n), 'cells': [[c, r, round(v, 2)] for (c, r), v in sorted(mini_faces.cells(n).items())]}
        for n in mini_faces.FACES}
for key, text in (('/*RENDER_CORE*/', core), ('/*FACE_ENGINE*/', (FACE / 'face_engine.js').read_text(encoding='utf-8')),
                  ('/*FACE_DATA*/', (FACE / 'face_data.json').read_text(encoding='utf-8')),
                  ('/*MINI_DATA*/', json.dumps(mini, separators=(',', ':'))),
                  ('/*GLOBE_DATA*/', (FACE / 'preview' / 'globe_data.js').read_text(encoding='utf-8'))):
    assert key in page, key
    page = page.replace(key, text)
OUT.mkdir(parents=True, exist_ok=True)
html = OUT / 'promo.html'
html.write_text(page, encoding='utf-8')
# 发布成网页用的版本：只要 <head> 里的样式和 <body> 里的内容
body = re.search(r'<body>(.*)</body>', page, re.S).group(1)
style = re.search(r'(<link[^>]*>\s*<style>.*?</style>)', page, re.S).group(1)
(OUT / 'promo_body.html').write_text('<title>伊芙 IF 宣传片</title>\n' + style + '\n' + body, encoding='utf-8')
print(html.relative_to(ROOT), f'{len(page) / 1e6:.1f} MB')

if '--mp4' in sys.argv:
    # 可以先录到别的地方（录完再拷回来，录的过程中仓库里的文件一直是完整的）：--mp4 输出路径
    k = sys.argv.index('--mp4')
    mp4 = pathlib.Path(sys.argv[k + 1]).resolve() if len(sys.argv) > k + 1 else ROOT / 'video' / '伊芙IF_宣传片_1080p.mp4'
    raw = OUT / 'promo_raw.mp4'
    subprocess.run(['node', str(ROOT / 'tools' / 'render_promo.js'), str(html), str(OUT), str(raw)], check=True)
    # 胶片颗粒每帧都变，直接存会有 160 MB；按颗粒优化重新压一遍，约 14 MB，画质看不出差别
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(raw), '-c:v', 'libx264', '-preset', 'slow', '-crf', '26', '-tune', 'grain',
                    '-pix_fmt', 'yuv420p', '-c:a', 'copy', '-movflags', '+faststart', str(mp4)], check=True)
    raw.unlink()
    print(mp4)
