"""生成挂坠外观方向对比页 static-html/X5-PendantOptions.html（工作页）。

用法：python3 tools/build_pendant_options.py
尺寸：挂坠 Ø38 × 9 mm，图中 1 mm = 5 px。
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_faces import SHELL, header, page  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
K = 5            # 1 mm = 5 px
R = 19 * K       # 挂坠半径
CYAN, GREEN, RED = '#56DEFF', '#34D399', '#FF4D4D'

DEFS = '''<radialGradient id="dome" cx="38%" cy="30%" r="75%"><stop offset="0" stop-color="#2E3440"></stop><stop offset=".5" stop-color="#0C0E13"></stop><stop offset="1" stop-color="#020304"></stop></radialGradient>
<radialGradient id="white" cx="40%" cy="32%" r="80%"><stop offset="0" stop-color="#FBF8F3"></stop><stop offset=".7" stop-color="#E6E0D6"></stop><stop offset="1" stop-color="#BDB6AB"></stop></radialGradient>
<radialGradient id="black" cx="38%" cy="30%" r="80%"><stop offset="0" stop-color="#3A4150"></stop><stop offset=".6" stop-color="#1A1E26"></stop><stop offset="1" stop-color="#0B0D12"></stop></radialGradient>
<linearGradient id="sideW" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#F4F0EA"></stop><stop offset="1" stop-color="#C9C2B7"></stop></linearGradient>
<linearGradient id="sideB" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#2A303C"></stop><stop offset="1" stop-color="#0E1016"></stop></linearGradient>
<filter id="pg" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="4"></feGaussianBlur></filter>
<filter id="ps" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="8"></feGaussianBlur></filter>
'''


def bail(body_fill):
    return (f'<path d="M-14 {-R - 6}h28v-14a14 14 0 0 0 -28 0z" fill="{body_fill}" stroke="#8E9AAF" stroke-opacity=".4"></path>'
            f'<path d="M-6 {-R - 26}V{-R - 70}M6 {-R - 26}V{-R - 70}" stroke="#5A6272" stroke-width="5" stroke-linecap="round"></path>')


def front_a():
    """A 小 IF：暖白机身 + 黑色亮面小圆顶 + 交界处一圈灯。"""
    d = 14 * K
    return (bail('#E6E0D6') + f'<circle r="{R}" fill="url(#white)"></circle>'
            f'<circle r="{d + 5}" fill="{CYAN}" opacity=".55" filter="url(#pg)"></circle>'
            f'<circle r="{d + 2.5}" fill="none" stroke="{CYAN}" stroke-width="4"></circle>'
            f'<circle r="{d}" fill="url(#dome)"></circle>'
            f'<ellipse cx="-24" cy="-30" rx="22" ry="10" transform="rotate(-30 -24 -30)" fill="#fff" opacity=".22"></ellipse>'
            + ''.join(f'<circle cx="{x}" cy="{-R + 8}" r="2" fill="#8F897F"></circle>' for x in (-14, 0, 14)))


def side_a():
    return (f'<path d="M{-R} 0v{-6 * K}h{2 * R}v{6 * K}z" fill="url(#sideW)"></path>'
            f'<path d="M{-14 * K} {-6 * K}A{14 * K} {3 * K} 0 0 1 {14 * K} {-6 * K}z" fill="url(#dome)"></path>'
            f'<path d="M{-14 * K - 3} {-6 * K}H{14 * K + 3}" stroke="{CYAN}" stroke-width="3"></path>'
            f'<rect x="{R - 2}" y="{-4.6 * K}" width="5" height="{2.4 * K}" rx="2" fill="{RED}"></rect>')


def front_b():
    """B 黑色鹅卵石：整体黑色亮面，正面一圈灯。"""
    return (bail('#1A1E26') + f'<circle r="{R}" fill="url(#black)" stroke="#596173" stroke-width="2"></circle>'
            f'<circle r="{13 * K}" fill="none" stroke="{CYAN}" stroke-width="5" opacity=".6" filter="url(#pg)"></circle>'
            f'<circle r="{13 * K}" fill="none" stroke="{CYAN}" stroke-width="3.5"></circle>'
            f'<ellipse cx="-30" cy="-40" rx="26" ry="11" transform="rotate(-30 -30 -40)" fill="#fff" opacity=".12"></ellipse>')


def side_b():
    return (f'<path d="M{-R} 0C{-R} {-5 * K} {-R + 10} {-9 * K} 0 {-9 * K}C{R - 10} {-9 * K} {R} {-5 * K} {R} 0z" fill="url(#sideB)"></path>'
            f'<rect x="{R - 4}" y="{-4.6 * K}" width="5" height="{2.4 * K}" rx="2" fill="{RED}"></rect>')


def front_c():
    """C 白色纽扣：暖白平面，灯圈藏在一道细槽里。"""
    return (bail('#E6E0D6') + f'<circle r="{R}" fill="url(#white)"></circle>'
            f'<circle r="{12 * K}" fill="none" stroke="#B9B2A7" stroke-width="5"></circle>'
            f'<circle r="{12 * K}" fill="none" stroke="{CYAN}" stroke-width="2.5" opacity=".9"></circle>'
            f'<circle r="{12 * K}" fill="none" stroke="{CYAN}" stroke-width="5" opacity=".4" filter="url(#pg)"></circle>'
            + ''.join(f'<circle cx="{x}" cy="{y}" r="1.6" fill="#A9A398"></circle>' for x in range(-12, 13, 6) for y in range(-12, 13, 6)))


def side_c():
    return (f'<path d="M{-R} 0v{-7 * K}q0 {-2 * K} {2 * K} {-2 * K}h{2 * R - 4 * K}q{2 * K} 0 {2 * K} {2 * K}v{7 * K}z" fill="url(#sideW)"></path>'
            f'<rect x="{R - 2}" y="{-4.6 * K}" width="5" height="{2.4 * K}" rx="2" fill="{RED}"></rect>')


OPTIONS = [
    ('A · 小 IF', '推荐', front_a, side_a,
     ['和家里的球是同一套语言：暖白机身 + 黑色亮面圆顶 + 交界处一圈灯', '看一眼就知道是「同一个代理的另一个身体」',
      '黑色圆顶就是按键：按一下唤醒或确认，长按 3 秒关机'],
     ['两种材质拼接，工艺比纯色多一道']),
    ('B · 黑色鹅卵石', '', front_b, side_b,
     ['现在设计稿里的方向，整体黑色亮面', '最低调，配什么衣服都不突兀'],
     ['和暖白底座的家庭版不像一家', '黑色亮面容易留指纹']),
    ('C · 白色纽扣', '', front_c, side_c,
     ['整体暖白，最轻巧、最像饰品', '灯圈藏在细槽里，不亮时几乎看不见'],
     ['和家里的球少了黑色圆顶这个共同点', '浅色挂在胸前容易脏']),
]


def build():
    cols = []
    for title, tag, front, side, pros, cons in OPTIONS:
        hl = tag == '推荐'
        tag_html = (f'<span style="font-size: 13px; padding: 2px 8px; border-radius: 6px; margin-left: 8px; background: #12303A; color: #56DEFF">{tag}</span>'
                    if tag else '')
        lis = ''.join(f'<li>{p}</li>' for p in pros) + ''.join(f'<li style="color: #8E9AAF">{c}</li>' for c in cons)
        cols.append(f'''<div style="flex: 1 1 0; min-width: 0; display: flex; flex-direction: column; gap: 12px; padding: 20px 22px; border-radius: 16px; background: #10141C;{" outline: 1px solid #2F5C68;" if hl else ""}">
<div style="font-size: 19px; font-weight: 500">{title}{tag_html}</div>
<div style="display: flex; align-items: flex-end; justify-content: center; gap: 36px">
<svg role="img" aria-label="{title} 正面" viewBox="-120 -190 240 320" width="210" height="280"><ellipse cx="0" cy="{R + 16}" rx="{R}" ry="9" fill="#000" opacity=".6" filter="url(#ps)"></ellipse>{front()}</svg>
<svg role="img" aria-label="{title} 侧面" viewBox="-110 -80 220 100" width="170" height="77">{side()}</svg>
</div>
<div style="display: flex; justify-content: space-around; font-size: 12px; color: #8E9AAF; margin-top: -6px"><span>正面</span><span>侧面（右侧红色是静音滑块）</span></div>
<ul style="margin: 0; padding-left: 18px; font-size: 14px; line-height: 1.8; color: #B7C1D1">{lis}</ul>
</div>''')
    body = (SHELL.format(gap=22)
            + f'<svg aria-hidden="true" width="0" height="0" style="position: absolute"><defs>{DEFS}</defs></svg>\n'
            + header('工作页 · 挂坠外观', '挂坠长什么样',
                     '尺寸都是 Ø38 × 9 mm，背面平整，能半嵌进家庭版底座的充电槽。图中 1 mm = 5 px，约放大 1.9 倍。灰字是缺点。', 560)
            + '<div style="display: flex; gap: 20px; flex: 1; min-height: 0">\n' + '\n'.join(cols) + '\n</div>\n</div>\n')
    (ROOT / 'static-html' / 'X5-PendantOptions.html').write_text(page('挂坠外观对比', body), encoding='utf-8')
    print('built X5-PendantOptions')


if __name__ == '__main__':
    build()
