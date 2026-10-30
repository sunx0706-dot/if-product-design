"""给小智开源服务端（xiaozhi-esp32-server）打一个小补丁，让 IF 的全部表情都能传到球上。

小智服务端只看回答里的第一个 emoji 决定表情，自己只认 21 个；不认识的一律当「开心」。
这个补丁在它的 EMOJI_MAP 后面加上 IF 每个表情的 emoji → IF 的表情名（球里的程序直接认这些名字）。

用法：python3 patch_emotions.py /path/to/xiaozhi-esp32-server
重复运行没关系（会替换上次加的那段）；小智服务端更新后重新跑一次。
"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from eve import faces  # noqa: E402

BEGIN, END = '# --- IF：表情 emoji → IF 的表情名（brain/xiaozhi-server/patch_emotions.py 加的）---', '# --- IF end ---'


def block():
    rows = ''.join(f'    {e!r}: {n!r},\n' for n, e in faces.EMOJI.items())
    return f'{BEGIN}\nEMOJI_MAP.update({{\n{rows}}})\n{END}\n'


def patch(root):
    p = pathlib.Path(root) / 'main' / 'xiaozhi-server' / 'core' / 'utils' / 'textUtils.py'
    if not p.exists():
        raise SystemExit(f'找不到 {p}：路径要指向 xiaozhi-esp32-server 文件夹')
    s = p.read_text(encoding='utf-8')
    s = re.sub(re.escape(BEGIN) + r'.*?' + re.escape(END) + r'\n', '', s, flags=re.S)   # 去掉上次加的
    m = re.search(r'^EMOJI_MAP = \{.*?^\}\n', s, flags=re.S | re.M)
    if not m:
        raise SystemExit('没找到 EMOJI_MAP：小智服务端的代码可能改过了，需要按新版本调整这个补丁')
    s = s[:m.end()] + block() + s[m.end():]
    p.write_text(s, encoding='utf-8')
    return p


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('用法：python3 patch_emotions.py /path/to/xiaozhi-esp32-server')
    print('已打补丁：', patch(sys.argv[1]))
