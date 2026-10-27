"""给手工制作的页面（不是脚本生成的）套上全稿统一质感，可重复运行。

用法：python3 tools/polish_pages.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_dc import main as build_dc  # noqa: E402
from build_faces import polish  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
HAND_MADE = ['P3-HomeViews', 'P4-HomeSection', 'P5-Idle', 'P7-Pendant', 'P8-Relay', 'P9-Trust']

if __name__ == '__main__':
    for name in HAND_MADE:
        f = ROOT / 'static-html' / f'{name}.html'
        f.write_text(polish(f.read_text(encoding='utf-8')), encoding='utf-8')
    build_dc(HAND_MADE)
