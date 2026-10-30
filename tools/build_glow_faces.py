"""生成第二版表情的工作页 static-html/X4-GlowFaces.html（只有眼睛、柔和光边）。

用法：python3 tools/build_glow_faces.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_faces import SHELL, header, page  # noqa: E402
from glow_faces import defs, face_svg  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
ITEMS = [('calm', '平静'), ('happy', '开心'), ('joy', '大笑'), ('shy', '害羞'), ('curious', '好奇'), ('puzzled', '疑惑'), ('surprised', '惊讶'),
         ('sad', '难过'), ('angry', '生气'), ('focus', '专注'), ('sleepy', '困了'), ('blink', '眨眼'), ('look_left', '看向一边'), ('look_up', '往上想')]
MOUTH = [('talk_a', '说话 ①'), ('talk_b', '说话 ②'), ('talk_c', '说话 ③'), ('laugh', '大笑（张嘴）'), ('wow', '惊讶（小圆嘴）')]


def cell(k, n, size=136):
    return (f'<div style="display: flex; flex-direction: column; align-items: center; gap: 4px; font-size: 13px; color: #B7C1D1">'
            f'{face_svg(k, size, n)}<div>{n}</div></div>')


def build():
    grid = '\n'.join(cell(k, n) for k, n in ITEMS)
    mouth = '\n'.join(cell(k, n) for k, n in MOUTH)
    body = (SHELL.format(gap=18)
            + f'<svg aria-hidden="true" width="0" height="0" style="position: absolute"><defs>{defs()}</defs></svg>\n'
            + header('工作页 · 第二版表情', '平时只用眼睛，说话时才有嘴',
                     '参考《机器人总动员》里 IF 的表达方式：眼睛是柔和发光的形状，靠变形表达情绪；每种情绪有自己的颜色，但避开安全状态的琥珀、粉红、正红。下部浅色是被底座挡住的部分。', 640)
            + f'<div style="display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 8px 12px; justify-items: center">\n{grid}\n</div>\n'
            + '<div style="display: flex; align-items: center; gap: 28px; padding-top: 10px; border-top: 1px solid #1E2636">'
            + '<div style="flex: 0 0 210px; font-size: 14px; line-height: 1.7; color: #B7C1D1"><b style="color: #EEF1F6; font-size: 16px; font-weight: 500">有嘴的时候</b><br>'
              '说话时出现一张一合的小嘴，让人一眼看出它在说话；大笑、惊讶时嘴巴短暂出现一两秒。其余时候只有眼睛。</div>'
            + f'<div style="display: flex; gap: 22px">\n{mouth}\n</div></div>\n'
            + '</div>\n')
    (ROOT / 'static-html' / 'X4-GlowFaces.html').write_text(page('第二版表情', body), encoding='utf-8')
    print('built X4-GlowFaces')


if __name__ == '__main__':
    build()
