"""用真实渲染图重做的发布会风格页面：P1 封面、P2 家庭版主视觉、P2b 多角度。

用法：python3 tools/build_hero_pages.py
渲染抠图在 assets/hero/（由 renders/clean/ 去掉地面影子得到，见 README）。
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_dc import main as build_dc  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
IMG = '../assets/hero'

HEAD = '''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=1600">
<title>{title}</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@200;300;400;500;600&amp;family=JetBrains+Mono:wght@300;400&amp;display=swap">
<style>body{{margin:0}}</style>
<style>body{{background:#07090C}}</style>
</head>
<body>
'''
FOOT = '</body>\n</html>\n'

# 统一的舞台：聚光灯背景 + 落地影 + 落地光晕
STAGE = ('background: radial-gradient(ellipse {w}% {h}% at {x}% {y}%, #2A3039 0%, #12161C 52%, #07090C 100%); '
         "color: #F5F5F7; font-family: 'Noto Sans SC', system-ui, sans-serif")


def product(src, left, top, width, glow=True, shadow=True, label=''):
    """一张产品抠图，自带落地影和底部青色光晕（光晕代表底部缝里的待机光）。"""
    sh = (f'<div style="position: absolute; left: {left + width * .14:.0f}px; top: {top + width * 1.0:.0f}px; width: {width * .72:.0f}px; height: {width * .07:.0f}px; '
          'border-radius: 50%; background: radial-gradient(ellipse at center, rgba(0,0,0,.85), rgba(0,0,0,0) 70%)"></div>') if shadow else ''
    gl = (f'<div style="position: absolute; left: {left + width * .08:.0f}px; top: {top + width * .96:.0f}px; width: {width * .84:.0f}px; height: {width * .12:.0f}px; '
          'border-radius: 50%; background: radial-gradient(ellipse at center, rgba(127,232,255,.22), rgba(127,232,255,0) 70%)"></div>') if glow else ''
    halo = (f'<div style="position: absolute; left: {left - width * .15:.0f}px; top: {top - width * .2:.0f}px; width: {width * 1.3:.0f}px; height: {width * 1.3:.0f}px; '
            'border-radius: 50%; background: radial-gradient(circle, rgba(170,195,225,.10), rgba(170,195,225,0) 62%)"></div>')
    return (halo + sh + gl + f'<img src="{IMG}/{src}" alt="{label}" style="position: absolute; left: {left}px; top: {top}px; width: {width}px; '
            'filter: drop-shadow(0 0 40px rgba(150,180,215,.12))">')


def eyebrow(t):
    return f"<div style=\"font-family: 'JetBrains Mono', monospace; font-size: 13px; letter-spacing: .32em; color: #7FE8FF\">{t}</div>"


def headline(t, size=64, weight=300):
    return (f'<div style="font-size: {size}px; font-weight: {weight}; line-height: 1.15; letter-spacing: .02em; '
            f'background: linear-gradient(180deg, #FFFFFF 35%, #AEB8C8); -webkit-background-clip: text; background-clip: text; color: transparent">{t}</div>')


def p1():
    body = f'''<div style="width: 1600px; height: 900px; position: relative; overflow: hidden; {STAGE.format(w=48, h=72, x=66, y=46)}">
{product('front.png', 820, 110, 640, label='伊芙：暖白底座上的黑色亮面球，球里一双发光的眼睛，底座正面半嵌着挂坠')}
<div style="position: absolute; left: 120px; top: 0; bottom: 0; width: 640px; display: flex; flex-direction: column; justify-content: center; gap: 30px">
{eyebrow('IF · 伊芙')}
{headline('一个代理，<br>两个身体。', 76, 200)}
<div style="font-size: 19px; font-weight: 300; line-height: 1.9; color: #A1A9B6; max-width: 520px">家里一颗会转身看你的球，出门一枚挂在胸前的挂坠。<br>同一个账号，同一份记忆，同一个它。</div>
</div>
<div style="position: absolute; left: 120px; bottom: 56px; font-size: 12px; font-weight: 300; letter-spacing: .2em; color: #5D6675">投资人概念稿　·　2026.10　·　名称暂定</div>
<div style="position: absolute; right: 120px; bottom: 56px; font-size: 12px; font-weight: 300; letter-spacing: .1em; color: #5D6675">3D 渲染，非最终外观</div>
</div>
'''
    return HEAD.format(title='封面') + body + FOOT


def p2():
    specs = [('16', '球体直径 · cm'), ('360°', '转向说话的人'), ('≈2,000', '像素灯珠'), ('4+', '环形麦克风'), ('16.2', '整机高度 · cm'), ('插电', '内置电源')]
    spec_html = ''.join(f'''<div><div style="font-family: 'JetBrains Mono', monospace; font-size: 34px; font-weight: 300; color: #F5F5F7">{v}</div>
<div style="font-size: 13px; font-weight: 300; color: #7D8695; margin-top: 6px; letter-spacing: .05em">{k}</div></div>''' for v, k in specs)
    # 标注：点在 front.png 上的像素坐标，标签统一放在产品左侧
    from PIL import Image
    iw, ih = Image.open(ROOT / 'assets' / 'hero' / 'front.png').size
    left, top, width = 360, 110, 600
    k = width / iw
    notes = [((iw * .5, ih * .30), 230, '隐藏式摄像头', '在两眼之间，看不见，画面不外传'),
             ((iw * .045, ih * .555), 400, '碗沿状态光', '听、想、做，颜色都不一样'),
             ((iw * .5, ih * .84), 560, '挂坠充电槽', '回家放进去，充电并交接'),
             ((iw * .2, ih * .96), 720, '悬浮底脚', '出声孔和待机光藏在缝里')]
    lines, labels = [], []
    for (ix, iy), ty, t, d in notes:
        px, py = left + ix * k, top + iy * k
        lines.append(f'<path d="M{px:.0f} {py:.0f}L300 {ty + 12}H286" stroke="#4A5260" stroke-width="1" fill="none"></path>'
                     f'<circle cx="{px:.0f}" cy="{py:.0f}" r="3.5" fill="#F5F5F7"></circle><circle cx="{px:.0f}" cy="{py:.0f}" r="9" fill="none" stroke="#F5F5F7" stroke-opacity=".35"></circle>')
        labels.append(f'''<div style="position: absolute; left: 70px; top: {ty}px; width: 206px; text-align: right">
<div style="font-size: 15px; font-weight: 400; color: #F5F5F7">{t}</div><div style="font-size: 12.5px; font-weight: 300; color: #7D8695; margin-top: 4px; line-height: 1.5">{d}</div></div>''')
    lines, labels = ''.join(lines), ''.join(labels)
    body = f'''<div style="width: 1600px; height: 900px; position: relative; overflow: hidden; {STAGE.format(w=40, h=70, x=40, y=48)}">
{product('front.png', left, top, width, label='伊芙家庭版正面')}
<svg aria-hidden="true" width="1600" height="900" style="position: absolute; inset: 0">{lines}</svg>
{labels}
<div style="position: absolute; left: 1060px; top: 120px; width: 440px; display: flex; flex-direction: column; gap: 26px">
{eyebrow('02 · 家庭版')}
{headline('会转身看你的<br>那颗球。', 54, 300)}
<div style="font-size: 16px; font-weight: 300; line-height: 1.95; color: #A1A9B6">叫它的时候，整颗球转过来，正脸对着你；听不清会皱眉，做完了会笑。不用的时候，只透出一点呼吸光。</div>
<div style="display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 30px 20px; margin-top: 18px; padding-top: 30px; border-top: 1px solid #222832">{spec_html}</div>
<div style="font-size: 11.5px; font-weight: 300; color: #5D6675; letter-spacing: .05em">数值均为估算，待原型验证</div>
</div>
</div>
'''
    return HEAD.format(title='家庭版主视觉') + body + FOOT


def p2b():
    shots = [('back_right.png', '右后方', '电源线从底脚背面的缝里走', 92), ('back.png', '背面', '没有按键、没有接口外露', 74),
             ('top.png', '俯视', '碗沿一圈麦克风', 76), ('pendant_closeup.png', '挂坠充电', '放进槽里，显示电量', 100)]
    cells = ''.join(f'''<div style="position: relative; background: radial-gradient(ellipse 70% 70% at 50% 45%, #232932, #0D1015 80%); border-radius: 22px; overflow: hidden; display: flex; flex-direction: column">
<div style="flex: 1; display: flex; align-items: center; justify-content: center; padding: 30px 18px 0"><img src="{IMG}/{f}" alt="{t}" style="width: {w}%; filter: drop-shadow(0 18px 24px rgba(0,0,0,.55))"></div>
<div style="padding: 16px 22px 20px"><div style="font-size: 15px; color: #F5F5F7">{t}</div><div style="font-size: 12.5px; font-weight: 300; color: #7D8695; margin-top: 4px">{d}</div></div></div>'''
                    for f, t, d, w in shots)
    body = f'''<div style="width: 1600px; height: 900px; box-sizing: border-box; padding: 70px 96px 60px; display: flex; flex-direction: column; gap: 36px; {STAGE.format(w=70, h=60, x=50, y=0)}">
<div style="display: flex; justify-content: space-between; align-items: flex-end">
<div style="display: flex; flex-direction: column; gap: 18px">{eyebrow('02b · 家庭版')}{headline('从哪个角度看，<br>都只是一颗安静的球。', 46, 300)}</div>
<div style="font-size: 15px; font-weight: 300; line-height: 1.9; color: #A1A9B6; max-width: 520px; text-align: right">背面没有按键，接口藏在底脚的缝里；唯一露在外面的，是那枚挂坠。</div>
</div>
<div style="flex: 1; min-height: 0; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 18px">{cells}</div>
</div>
'''
    return HEAD.format(title='多角度') + body + FOOT


def main():
    out = ROOT / 'static-html'
    (out / 'P1-Cover.html').write_text(p1(), encoding='utf-8')
    (out / 'P2-Home.html').write_text(p2(), encoding='utf-8')
    (out / 'P2b-Gallery.html').write_text(p2b(), encoding='utf-8')
    build_dc(['P1-Cover', 'P2-Home', 'P2b-Gallery'])


if __name__ == '__main__':
    main()
