"""生成 App 形象皮套工作页 static-html/X8-AvatarSkins.html：13 款毛绒头套 + 套着头套的封面。

用法：python3 tools/build_avatar_skins.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from avatar_skins import SKINS, avatar_defs, plush_avatar  # noqa: E402
from build_faces import SHELL, header, page  # noqa: E402
from build_skins import DEFS as UNIT_DEFS  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
FACES = ['calm', 'happy', 'curious', 'joy']


def cover(skin, face):
    return f'''<div style="width: 200px; height: 412px; border-radius: 30px; background: #05070A; padding: 6px; box-sizing: border-box; box-shadow: 0 0 0 1.5px #2A3345">
<div style="position: relative; width: 100%; height: 100%; border-radius: 25px; overflow: hidden; background: #000">
<div style="position: absolute; left: 50%; top: 42%; width: 280px; height: 280px; margin: -140px 0 0 -140px; border-radius: 50%; background: radial-gradient(circle, rgba(127,232,255,.15), rgba(127,232,255,0) 65%)"></div>
<div style="position: absolute; left: 0; right: 0; top: 56px; display: flex; justify-content: center">{unit('c' + skin, '#F3EEE6', '#B9B2A6', size=176, hood=skin, face=face)}</div>
<div style="position: absolute; left: 0; right: 0; bottom: 58px; text-align: center; font-family: 'Noto Sans SC', system-ui, sans-serif">
<div style="font-size: 21px; font-weight: 600; letter-spacing: .06em; color: #F5F5F7">伊芙 IF</div>
<div style="font-size: 10px; color: #8E9AAF; margin-top: 4px; letter-spacing: .12em">一个代理，两个身体</div></div>
</div></div>'''


def build():
    grid = ''.join(f'<div style="display: flex; flex-direction: column; align-items: center; gap: 2px">{plush_avatar(k, FACES[i % 4], 128, "g" + k)}'
                   f'<div style="font-size: 13px; color: #B7C1D1">{v[0]}</div></div>' for i, (k, v) in enumerate(SKINS.items()))
    big = ''.join(f'<div style="display: flex; flex-direction: column; align-items: center; gap: 4px">{plush_avatar(k, f, 196, "b" + k)}<div style="font-size: 14px; color: #B7C1D1">{SKINS[k][0]}</div></div>' for k, f in (('bear', 'happy'), ('bunny', 'calm'), ('panda', 'joy')))
    body = (SHELL.format(gap=18)
            + f'<svg aria-hidden="true" width="0" height="0" style="position: absolute"><defs>{UNIT_DEFS}{avatar_defs()}</defs></svg>\n'
            + header('工作页 · App 形象', '给伊芙换一顶毛绒头套', '只用在 App 里的头像上（聊天、首页、通知）。脸（黑色屏幕和发光眼睛）不变，表情照常；启动封面、桌面图标和实体产品都保持原样。', 560)
            + f'''<div style="display: flex; gap: 40px; flex: 1; min-height: 0">
<div style="flex: 1; display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 6px 4px; align-content: start">{grid}</div>
<div style="display: flex; flex-direction: column; gap: 10px"><div style="font-size: 15px; color: #8E9AAF">头像放大看</div><div style="display: flex; gap: 22px">{big}</div>
<div style="font-size: 13px; line-height: 1.7; color: #B7C1D1; max-width: 640px; margin-top: 6px">头套是纯数字的：没有生产和库存成本，可以按节日、季节、IP 联名持续上新；也可以和实体底座套配成一套（比如焦糖色底座套送小熊头套）。</div></div>
</div>
</div>
''')
    (ROOT / 'static-html' / 'X8-AvatarSkins.html').write_text(page('App 形象皮套', body), encoding='utf-8')
    print('built X8-AvatarSkins')


if __name__ == '__main__':
    build()
