"""生成 07b「戴一整天」页 static-html/P7b-PendantDay.html：挂坠的佩戴、充电、提示、防误触、灯圈性格、续航。

用法：python3 tools/build_pendant_day.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_dc import main as build_dc  # noqa: E402
from build_faces import SHELL, header, page  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
CYAN, GREEN, AMBER, LILAC = '#7FE8FF', '#34D399', '#FFC233', '#C9A7FF'

DEFS = '''<radialGradient id="pw" cx="40%" cy="32%" r="80%"><stop offset="0" stop-color="#FBF8F3"></stop><stop offset=".7" stop-color="#E6E0D6"></stop><stop offset="1" stop-color="#BDB6AB"></stop></radialGradient>
<radialGradient id="pd" cx="38%" cy="30%" r="75%"><stop offset="0" stop-color="#2E3440"></stop><stop offset=".5" stop-color="#0C0E13"></stop><stop offset="1" stop-color="#020304"></stop></radialGradient>
<filter id="pgl" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2.5"></feGaussianBlur></filter>
'''


def pendant(x, y, r, ring=CYAN, ring_dash='', lugs=False, ring_op=1.0):
    d = r * 0.74
    dash = f' stroke-dasharray="{ring_dash}"' if ring_dash else ''
    lug = ''
    if lugs:
        lug = ''.join(f'<circle cx="{x + s * r * 0.64:.1f}" cy="{y - r * 0.8:.1f}" r="{r * 0.1:.1f}" fill="#E6E0D6"></circle>' for s in (-1, 1))
    return (lug + f'<circle cx="{x}" cy="{y}" r="{r}" fill="url(#pw)"></circle>'
            f'<circle cx="{x}" cy="{y}" r="{d + r * 0.03:.1f}" fill="none" stroke="{ring}" stroke-width="{max(2, r * 0.05):.1f}" opacity="{ring_op}" filter="url(#pgl)"{dash}></circle>'
            f'<circle cx="{x}" cy="{y}" r="{d + r * 0.03:.1f}" fill="none" stroke="{ring}" stroke-width="{max(1.5, r * 0.035):.1f}" opacity="{ring_op}"{dash}></circle>'
            f'<circle cx="{x}" cy="{y}" r="{d:.1f}" fill="url(#pd)"></circle>')


def svg(w, h, inner, label):
    return f'<svg role="img" aria-label="{label}" viewBox="0 0 {w} {h}" width="{w}" height="{h}">{inner}</svg>'


def text(x, y, t, size=12, color='#8E9AAF', anchor='middle'):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{color}" font-family="Noto Sans SC, system-ui, sans-serif">{t}</text>'


def wear():
    neck = ('<path d="M40 8C46 40 52 52 58 60M100 8C94 40 88 52 82 60" stroke="#5A6272" stroke-width="3" fill="none"></path>'
            + pendant(70, 78, 20, lugs=True) + text(70, 122, '挂在脖子上'))
    clip = ('<rect x="160" y="34" width="70" height="72" rx="8" fill="#2A3448"></rect><path d="M160 46h70" stroke="#3A4660" stroke-width="2"></path>'
            + pendant(195, 72, 20) + text(195, 122, '磁吸夹在衣服上'))
    desk = ('<path d="M268 98h96" stroke="#3A4252" stroke-width="2"></path>'
            '<path d="M296 98v-12h40v12z" fill="#D9D2C7"></path>' + pendant(316, 70, 18) + text(316, 122, '放在桌上'))
    return svg(380, 130, neck + clip + desk, '三种戴法：挂脖、磁吸夹在衣服上、放在桌上')


def charge():
    home = ('<path d="M20 100C20 60 40 30 90 30C140 30 160 60 160 100Z" fill="#ECE6DC"></path>'
            '<circle cx="90" cy="76" r="25" fill="#0E1117"></circle>' + pendant(90, 76, 22, ring_op=.2) + __import__('mini_faces').svg_paths('charging', 90, 76, 22 * 0.74)
            + text(90, 122, '回家：半嵌进底座充电槽'))
    qi = ('<rect x="230" y="70" width="110" height="26" rx="13" fill="#2A303C"></rect><ellipse cx="285" cy="72" rx="46" ry="6" fill="#3A4252"></ellipse>'
          + pendant(285, 52, 22, ring=GREEN, ring_dash='70 60') + text(285, 122, '出门：任何手机无线充电板'))
    return svg(380, 130, home + qi, '两种充电方式：回家半嵌进底座充电槽；出门放在任何支持 Qi 的手机无线充电板上')


def notice():
    buzz = (pendant(62, 62, 26) + ''.join(f'<path d="M{24 - i * 7} {48 + i * 0}q-4 14 0 28M{100 + i * 7} 48q4 14 0 28" stroke="{AMBER}" stroke-width="2" fill="none" opacity="{1 - i * .3}"></path>' for i in range(2))
            + text(62, 116, '要你确认', 12, '#EEF1F6') + text(62, 134, '短震一下'))
    ear = ('<path d="M168 56a22 22 0 0 1 44 0v18" fill="none" stroke="#8E9AAF" stroke-width="3"></path>'
           '<rect x="160" y="62" width="14" height="24" rx="6" fill="#ECE6DC"></rect><rect x="206" y="62" width="14" height="24" rx="6" fill="#ECE6DC"></rect>'
           + text(190, 116, '戴着耳机', 12, '#EEF1F6') + text(190, 134, '提示音'))
    peek = (pendant(318, 62, 26, ring_op=0.25)
            + f'<circle cx="318" cy="62" r="20.5" fill="none" stroke="{CYAN}" stroke-width="3" stroke-dasharray="90 200" transform="rotate(-90 318 62)"></circle>'
            + f'<circle cx="341" cy="40" r="8" fill="{AMBER}"></circle>' + text(341, 44, '1', 11, '#0B0E14')
            + text(318, 116, '拿起来看一眼', 12, '#EEF1F6') + text(318, 134, '电量 + 待确认数'))
    return svg(380, 142, buzz + ear + peek, '戴的人怎么收到提示：需要确认时短震一下；戴耳机时用提示音；拿起来看一眼，灯圈显示电量和待确认的数量')


def guard():
    press = (pendant(62, 62, 26) + '<path d="M62 14v18M54 24l8 8 8-8" stroke="#EEF1F6" stroke-width="2.5" fill="none"></path>'
             + text(62, 116, '用力按到底', 12, '#EEF1F6') + text(62, 134, '才算一次'))
    hold = (pendant(190, 62, 26, ring='#FF4D4D')
            + '<path d="M190 62m-34 0a34 34 0 1 1 68 0" stroke="#8E9AAF" stroke-width="2" fill="none" stroke-dasharray="3 4"></path>'
            + text(190, 116, '长按 3 秒关机', 12, '#EEF1F6') + text(190, 134, '提示音 + 震动'))
    flip = ('<circle cx="318" cy="62" r="26" fill="#D9D2C7"></circle><circle cx="318" cy="62" r="14" fill="none" stroke="#A9A398" stroke-width="3"></circle>'
            '<path d="M288 30a40 40 0 0 1 58 0" stroke="#EEF1F6" stroke-width="2" fill="none"></path><path d="M346 30l-2-8M346 30l-8 1" stroke="#EEF1F6" stroke-width="2"></path>'
            + text(318, 116, '翻到背面', 12, '#EEF1F6') + text(318, 134, '震动提醒翻回来'))
    return svg(380, 142, press + hold + flip, '防误触：用力按到底才算一次按下；长按 3 秒关机并有提示音和震动；翻到背面时震动提醒翻回来')


def mood():
    from mini_faces import svg_paths
    items = [('平时', None, CYAN, .2, '圆顶全黑'), ('拿起来看', 'calm', CYAN, 1, '睁眼几秒'),
             ('跟你说话', 'calm', CYAN, 1, '灯圈跟着声音'), ('放在底座', 'charging', CYAN, .2, '充电中；满了黑屏')]
    out = []
    for i, (name, face, ring, op, how) in enumerate(items):
        x = 50 + i * 94
        eyes = svg_paths(face, x, 58, 24 * 0.74, 'pgl') if face else ''
        out.append(pendant(x, 58, 24, ring=ring, ring_op=op) + eyes + text(x, 104, name, 12, '#EEF1F6') + text(x, 122, how))
    return svg(380, 130, ''.join(out), '圆顶需要时才亮：平时全黑；拿起来看时睁眼几秒；跟你说话时灯圈跟着声音；放在底座上待机，没充满显示电池图案，充满后黑屏')


CARDS = [
    ('三种戴法', wear, '挂绳左右两点固定，走路不打转、不翻面；也可以配一片磁吸垫片，隔着衣服夹在领口或口袋边，离嘴更近、收音更好。'),
    ('在哪充电', charge, '三种都行：回家半嵌进底座的槽里（槽口上沿有斜倒角，手指一勾就拿出来）；手机通用的 Qi 无线充电板；没有无线充电时，用底部的 USB-C 插线充。'),
    ('戴的人怎么知道', notice, '灯朝外，主要告诉旁人「它在听」；给你本人的提示靠震动和耳机。震动只用于需要你确认的事。'),
    ('不会误触', guard, '拥抱、背包带压到都不算；关机必须长按 3 秒；传感器发现翻面时提醒你翻回来，避免灯被挡、麦克风被捂住。'),
    ('需要时才睁眼', mood, '圆顶后面藏着 17×17 的细点阵（1.6 mm 间距），平时不亮省电；需要时睁眼几秒；放在底座上一直待机，没充满时显示绿色小电池，充满就黑屏。眼睛和灯圈的节奏（开心闪两下、听不清左右晃、在想慢慢流动）和家里那颗球是同一套性格。安全状态的灯光固定不变。'),
]


def build():
    cards = []
    for title, fn, desc in CARDS:
        cards.append(f'''<div style="background: #10141C; border-radius: 14px; padding: 18px 20px; display: flex; flex-direction: column; gap: 10px">
<div style="font-size: 18px; font-weight: 500">{title}</div>
<div style="display: flex; justify-content: center">{fn()}</div>
<div style="font-size: 13.5px; line-height: 1.65; color: #B7C1D1">{desc}</div>
</div>''')
    battery = '''<div style="background: #10141C; border-radius: 14px; padding: 18px 20px; display: flex; flex-direction: column; gap: 12px">
<div style="font-size: 18px; font-weight: 500">续航、接口与耳机</div>
<div style="display: flex; gap: 28px">
<div><div style="font-family: 'JetBrains Mono', monospace; font-size: 30px; font-weight: 500">≈1 天</div><div style="font-size: 13px; color: #8E9AAF; margin-top: 4px">150–200 mAh · 待原型实测</div></div>
<div><div style="font-family: 'JetBrains Mono', monospace; font-size: 30px; font-weight: 500">USB-C</div><div style="font-size: 13px; color: #8E9AAF; margin-top: 4px">充电 + 有线耳机</div></div>
</div>
<div style="font-size: 13.5px; line-height: 1.65; color: #B7C1D1">体积小，电池也小，一直等着听唤醒词大约能用一天。「每天回家放上底座」本来就是交接的动作，充电顺便完成。底部一个 USB-C 接口：没有无线充电板时插线就能充，也能插 USB-C 有线耳机；蓝牙耳机同样支持。</div>
</div>'''
    body = (SHELL.format(gap=22)
            + f'<svg aria-hidden="true" width="0" height="0" style="position: absolute"><defs>{DEFS}</defs></svg>\n'
            + header('07b · 外出版', '戴一整天，它怎么跟你相处',
                     '挂坠挂在胸前，你看不到它的灯，它也可能被压到、翻面、没电。这一页是它在这些时刻的样子。', 520)
            + '<div style="display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); grid-template-rows: repeat(2, minmax(0, 1fr)); gap: 18px; flex: 1">\n'
            + '\n'.join(cards) + '\n' + battery + '\n</div>\n</div>\n')
    (ROOT / 'static-html' / 'P7b-PendantDay.html').write_text(page('挂坠的一天', body), encoding='utf-8')
    build_dc(['P7b-PendantDay'])


if __name__ == '__main__':
    build()
