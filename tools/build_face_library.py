"""表情库工作页 static-html/X11-FaceLibrary.html：所有表情按用途分组摆出来。

用法：python3 tools/build_face_library.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_dc import main as build_dc  # noqa: E402
from build_faces import SHELL, header, page  # noqa: E402
from glow_faces import FACES, NAMES, defs, face_svg  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
GROUPS = [
    ('日常情绪', ['calm', 'happy', 'joy', 'content', 'curious', 'puzzled', 'surprised', 'sad', 'angry', 'shy', 'shy_away',
              'bored', 'anxious', 'focus', 'sleepy', 'blink', 'look_left', 'look_up', 'look_up_left']),
    ('第二批 · 带符号和小动作', ['love', 'starry', 'dizzy', 'wink', 'kiss', 'cry', 'moved', 'lol', 'awkward', 'speechless', 'thinking',
                      'question', 'exclaim', 'sleeping', 'yawn', 'cute', 'scared', 'cool', 'proud', 'smug', 'pout', 'listening', 'working']),
    ('第三批 · 道歉、道谢、吃饭、听歌…', ['sorry', 'thanks', 'relieved', 'determined', 'excited', 'yummy', 'music', 'hmph']),
    ('说话时', ['talk_a', 'talk_b', 'talk_c', 'laugh', 'wow']),
    ('安全（样子和颜色固定）', ['confirm', 'error', 'mute']),
]


def build():
    missing = set(FACES) - {n for _, g in GROUPS for n in g}
    assert not missing, missing
    blocks = []
    for title, names in GROUPS:
        cells = ''.join(f'<div style="display: flex; flex-direction: column; align-items: center; gap: 2px; width: 76px">{face_svg(n, 70, NAMES[n])}'
                        f'<div style="font-size: 12px; color: {"#F5F5F7" if title.startswith("第二批") else "#A1A9B6"}">{NAMES[n]}</div></div>' for n in names)
        blocks.append(f'<div><div style="font-size: 13px; letter-spacing: .1em; color: #56DEFF; margin-bottom: 6px">{title} · {len(names)}</div>'
                      f'<div style="display: flex; flex-wrap: wrap; gap: 4px 6px">{cells}</div></div>')
    body = (SHELL.format(gap=14)
            + f'<svg aria-hidden="true" width="0" height="0" style="position: absolute"><defs>{defs()}</defs></svg>\n'
            + header('工作页 · 表情库', f'一共 {len(FACES)} 个表情', '只用眼睛就能表达的放在前面；第二批加了爱心、星星、眼泪、汗、问号、zzz 这些符号；第三批是道歉、道谢、松口气、吃饭、听歌这些常用场合。安全相关的三个样子固定不变。', 620)
            + '<div style="display: grid; grid-template-columns: 1fr; gap: 10px">' + blocks[1] + '</div>'
            + '<div style="display: grid; grid-template-columns: 1fr; gap: 10px">' + blocks[0] + '</div>'
            + '<div style="display: flex; gap: 40px">' + blocks[2] + blocks[3] + blocks[4] + '</div>\n</div>\n')
    (ROOT / 'static-html' / 'X11-FaceLibrary.html').write_text(page('表情库', body), encoding='utf-8')
    build_dc(['X11-FaceLibrary'])


if __name__ == '__main__':
    build()
