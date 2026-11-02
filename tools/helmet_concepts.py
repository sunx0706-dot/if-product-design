"""家庭版头盔 / 头饰的概念图（参考 fuzzi 那种可爱风格：圆滚滚、粗描边、马卡龙色、像贴纸），挑中了再做 3D。

每款都守着同样的规矩：正面开口露出整张脸（眼睛、表情、「画给你看」、摄像头），下沿离碗沿远（转身不碰），吸在球上跟着转。
  python3 tools/helmet_concepts.py   → static-html/X14-Helmets.html、renders/helmet_concepts.png
"""
import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
INK = '#2B2320'            # 描边：深咖啡色（比纯黑软）
SW = 5                     # 描边粗细

CX, CY, R = 200, 235, 140  # 球


def arc_pts(cx, cy, r, a0, a1, n=40):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy - r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def path(pts, close=True):
    d = 'M' + ' L'.join(f'{x:.1f},{y:.1f}' for x, y in pts)
    return d + (' Z' if close else '')


def cap(r_out=152, side_deg=200, front_top=None, lift=0):
    """头盔外形：外沿顺着球顶（半径 r_out），里面的开口是一个拱（露出整张脸），两边往下包到眼睛外侧"""
    outer = arc_pts(CX, CY - lift, r_out, side_deg, 180 - side_deg + 360 if side_deg > 180 else -20)
    # 从左下（side_deg）顺时针经过顶上到右下
    a0, a1 = side_deg, -(side_deg - 180)
    outer = arc_pts(CX, CY - lift, r_out, a0, a1, 60)
    # 开口：一条拱，从右下回到左下（经过额头）
    ft = front_top if front_top is not None else CY - 95
    lx, ly = outer[0]
    rx, ry = outer[-1]
    inner = []
    for i in range(41):
        t = i / 40
        x = rx + (lx - rx) * t
        # 拱：两头在 ry，中间在 ft，像一个圆润的门洞
        y = ry + (ft - ry) * math.sin(math.pi * t) ** 0.55
        inner.append((x - (8 * math.sin(math.pi * t * 2) if False else 0), y))
    return path(outer + inner)


def hood(r_out=152, bottom=None, win_w=108, win_top=None, rc=34):
    """包裹式头盔（2026-11 定）：整个球包住，只在正面开一个脸的窗口（下面通到头盔下沿），下沿在碗沿上面一点"""
    bottom = CY + 50 if bottom is None else bottom
    win_top = CY - 82 if win_top is None else win_top
    a = math.degrees(math.asin((bottom - CY) / r_out))          # 下沿和外圈相交的角度
    outer = arc_pts(CX, CY, r_out, -a, 180 + a, 72)              # 右下 → 顶 → 左下
    win = [(CX - win_w, bottom)]
    win += arc_pts(CX - win_w + rc, win_top + rc, rc, 180, 90, 10)
    win += arc_pts(CX + win_w - rc, win_top + rc, rc, 90, 0, 10)
    win += [(CX + win_w, bottom)]
    return path(outer + win)


def ball(eyes='calm'):
    """熏黑亮面球 + 像素眼睛 + 白色底座"""
    out = []
    # 底座（碗）
    out.append(f'<path d="M{CX - 150},{CY + 62} C{CX - 158},{CY + 140} {CX - 110},{CY + 170} {CX - 92},{CY + 172} L{CX + 92},{CY + 172} '
               f'C{CX + 110},{CY + 170} {CX + 158},{CY + 140} {CX + 150},{CY + 62} Z" fill="#FAFAF8" stroke="{INK}" stroke-width="{SW}" stroke-linejoin="round"/>')
    out.append(f'<ellipse cx="{CX}" cy="{CY + 178}" rx="70" ry="9" fill="#d9dbe0" stroke="{INK}" stroke-width="{SW - 1}"/>')
    # 球
    out.append(f'<circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#ballg)" stroke="{INK}" stroke-width="{SW}"/>')
    # 碗沿盖住球的下半（前面那圈）
    out.append(f'<path d="M{CX - 150},{CY + 62} Q{CX},{CY + 98} {CX + 150},{CY + 62} L{CX + 150},{CY + 74} Q{CX},{CY + 112} {CX - 150},{CY + 74} Z" fill="#FAFAF8" stroke="{INK}" stroke-width="{SW}" stroke-linejoin="round"/>')
    out.append(f'<path d="M{CX - 150},{CY + 62} Q{CX},{CY + 98} {CX + 150},{CY + 62}" fill="none" stroke="{INK}" stroke-width="{SW}"/>')
    # 眼睛：像素点
    px = []
    for ex in (-46, 46):
        for i in range(7):
            for j in range(6):
                if (i in (0, 6)) and (j in (0, 5)):
                    continue
                x = CX + ex + (i - 3) * 9
                y = CY + 8 + (j - 2.5) * 9
                if eyes == 'happy' and j > 3 - abs(i - 3) * 0.4 + 1.2:
                    continue
                px.append(f'<rect x="{x - 3.6:.1f}" y="{y - 3.6:.1f}" width="7.2" height="7.2" rx="1.6" fill="#56DEFF"/>')
    out.append(f'<g filter="url(#glow)">{"".join(px)}</g>')
    # 高光
    out.append(f'<ellipse cx="{CX - 72}" cy="{CY - 70}" rx="26" ry="12" transform="rotate(-35 {CX - 72} {CY - 70})" fill="#ffffff" opacity="0.55"/>')
    return ''.join(out)


def shine(x, y, rx=14, ry=6, rot=-30):
    return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" transform="rotate({rot} {x} {y})" fill="#ffffff" opacity="0.7"/>'


def stroke(d, fill, extra=''):
    return f'<path d="{d}" fill="{fill}" stroke="{INK}" stroke-width="{SW}" stroke-linejoin="round" stroke-linecap="round" {extra}/>'


def circle(x, y, r, fill, sw=SW):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{INK}" stroke-width="{sw}"/>'


# ---------- 8 款 ----------
def cat_nap():
    """小猫趴在头顶睡觉（尾巴从一边垂下来，两只前爪搭在额头上）"""
    s = [stroke(hood(), '#FCE3CF')]
    s.append(stroke(f'M{CX + 120},{CY - 70} C{CX + 175},{CY - 40} {CX + 168},{CY + 20} {CX + 150},{CY + 40} C{CX + 140},{CY + 52} {CX + 128},{CY + 40} {CX + 138},{CY + 28} '
                    f'C{CX + 150},{CY + 10} {CX + 150},{CY - 30} {CX + 112},{CY - 52} Z', '#F4B183'))                                   # 尾巴
    body = f'M{CX - 128},{CY - 40} C{CX - 140},{CY - 150} {CX + 140},{CY - 150} {CX + 128},{CY - 40} C{CX + 90},{CY - 70} {CX - 90},{CY - 70} {CX - 128},{CY - 40} Z'
    s.append(stroke(body, '#F7C9A6'))                                                                                                    # 趴着的身子
    s.append(stroke(f'M{CX - 60},{CY - 112} C{CX - 40},{CY - 128} {CX - 20},{CY - 128} {CX},{CY - 112}', 'none'))                        # 背上的花纹
    s.append(stroke(f'M{CX + 10},{CY - 116} C{CX + 30},{CY - 130} {CX + 50},{CY - 128} {CX + 68},{CY - 110}', 'none'))
    head = (CX - 92, CY - 112)
    s.append(stroke(f'M{head[0] - 34},{head[1] - 14} L{head[0] - 30},{head[1] - 52} L{head[0] - 6},{head[1] - 30} Z', '#F7C9A6'))       # 耳朵
    s.append(stroke(f'M{head[0] + 34},{head[1] - 14} L{head[0] + 30},{head[1] - 52} L{head[0] + 6},{head[1] - 30} Z', '#F7C9A6'))
    s.append(circle(head[0], head[1], 38, '#F7C9A6'))                                                                                     # 头
    s.append(stroke(f'M{head[0] - 22},{head[1] - 2} q8,8 16,0 M{head[0] + 6},{head[1] - 2} q8,8 16,0', 'none'))                         # 闭着的眼睛
    s.append(f'<ellipse cx="{head[0] - 24}" cy="{head[1] + 14}" rx="7" ry="4" fill="#F59BA6"/><ellipse cx="{head[0] + 24}" cy="{head[1] + 14}" rx="7" ry="4" fill="#F59BA6"/>')
    s.append(stroke(f'M{head[0] - 4},{head[1] + 12} q4,4 8,0', 'none'))
    for x in (-30, 30):                                                                                                                  # 搭在额头上的前爪
        s.append(f'<ellipse cx="{CX + x}" cy="{CY - 58}" rx="20" ry="13" fill="#F7C9A6" stroke="{INK}" stroke-width="{SW}"/>')
    s.append(f'<text x="{head[0] + 46}" y="{head[1] - 46}" font-size="22" font-weight="700" fill="{INK}" font-family="sans-serif">z z</text>')
    s.append(shine(CX + 40, CY - 120))
    return ''.join(s)


def cloud():
    """云朵帽：一团软软的云，边上挂两颗小雨滴"""
    s = [stroke(hood(), '#DDF0FB')]
    blobs = [(-118, -42, 40), (-86, -96, 48), (-30, -126, 54), (34, -128, 54), (90, -98, 48), (122, -44, 40)]
    d = ''
    for x, y, r in blobs:
        s.append(circle(CX + x, CY + y, r, '#FFFFFF'))
    for x, y, r in blobs:                                                                                                                # 去掉相交处的描边
        s.append(f'<circle cx="{CX + x}" cy="{CY + y}" r="{r - SW / 2}" fill="#FFFFFF"/>')
    s.append(f'<path d="M{CX - 150},{CY - 30} Q{CX},{CY - 76} {CX + 150},{CY - 30}" fill="none" stroke="#C9E6F7" stroke-width="10" stroke-linecap="round" opacity=".9"/>')
    for x, y in ((-150, 18), (150, 18)):
        s.append(stroke(f'M{CX + x},{CY + y - 22} C{CX + x + 12},{CY + y - 4} {CX + x + 12},{CY + y + 8} {CX + x},{CY + y + 8} C{CX + x - 12},{CY + y + 8} {CX + x - 12},{CY + y - 4} {CX + x},{CY + y - 22} Z', '#7EC8F2'))
    s.append(shine(CX - 40, CY - 150, 18, 8))
    for x in (-60, 60):                                                                                                                  # 云上的小脸蛋
        s.append(f'<ellipse cx="{CX + x}" cy="{CY - 88}" rx="9" ry="5" fill="#FFC2CC"/>')
    return ''.join(s)


def dino():
    """小恐龙：绿色头盔，从额头到后面一排橙色背刺"""
    s = [stroke(hood(), '#9ED98A')]
    for k, a in enumerate((118, 100, 82, 64)):
        x, y = CX + 154 * math.cos(math.radians(a)), CY - 154 * math.sin(math.radians(a))
        n = (math.cos(math.radians(a)), -math.sin(math.radians(a)))
        t = (-n[1], n[0])
        h = 34 if k in (1, 2) else 28
        s.append(stroke(f'M{x - t[0] * 16},{y - t[1] * 16} L{x + n[0] * h},{y + n[1] * h} L{x + t[0] * 16},{y + t[1] * 16} Z', '#FFA45C'))
    for x, y in ((-104, -40), (-70, -100), (90, -76), (116, -10)):                                                                         # 斑点
        s.append(f'<circle cx="{CX + x}" cy="{CY + y}" r="9" fill="#6FBF63"/>')
    s.append(shine(CX - 70, CY - 115))
    return ''.join(s)


def afro():
    """彩虹蓬蓬头：一圈彩色的小毛球"""
    s = [stroke(hood(), '#F6E7FF')]
    cols = ['#FF9AA2', '#FFB7B2', '#FFDAC1', '#E2F0CB', '#B5EAD7', '#C7CEEA', '#D5B8F5']
    pts = []
    for row, (rr, n, a0, a1) in enumerate(((156, 9, 172, 8), (126, 6, 150, 30))):            # 最低的毛球也在碗沿上面（转身不碰）
        for i in range(n):
            a = a0 + (a1 - a0) * i / (n - 1)
            pts.append((CX + rr * math.cos(math.radians(a)), CY - 20 - rr * math.sin(math.radians(a)) * 0.92, 30 if row == 0 else 34))
    for k, (x, y, r) in enumerate(pts):
        s.append(circle(x, y, r, cols[k % len(cols)]))
        s.append(f'<ellipse cx="{x - r * 0.35:.1f}" cy="{y - r * 0.4:.1f}" rx="{r * 0.28:.1f}" ry="{r * 0.16:.1f}" fill="#fff" opacity=".7"/>')
    return ''.join(s)


def frog():
    """青蛙帽：绿色小帽 + 头顶两只大眼睛"""
    s = [stroke(hood(), '#8FD694')]
    for x in (-58, 58):
        s.append(circle(CX + x, CY - 142, 36, '#8FD694'))
        s.append(circle(CX + x, CY - 146, 24, '#FFFFFF', SW - 1))
        s.append(f'<circle cx="{CX + x + 4}" cy="{CY - 144}" r="11" fill="{INK}"/><circle cx="{CX + x + 8}" cy="{CY - 149}" r="4" fill="#fff"/>')
    s.append(f'<ellipse cx="{CX - 108}" cy="{CY - 60}" rx="11" ry="6" fill="#FFB3BA"/><ellipse cx="{CX + 108}" cy="{CY - 60}" rx="11" ry="6" fill="#FFB3BA"/>')
    return ''.join(s)


def astronaut():
    """宇航员：圆圆的白头盔，脸那圈是一个粗粗的面罩框，顶上一根带星星的天线"""
    s = [stroke(hood(156), '#F4F6FA')]
    s.append(f'<path d="{hood(156)}" fill="none" stroke="#9AD7F5" stroke-width="10" opacity=".55"/>')
    for x in (-150, 150):                                                                                                                # 两边的耳机
        s.append(f'<rect x="{CX + x - 18}" y="{CY - 12}" width="36" height="54" rx="16" fill="#FF8FA3" stroke="{INK}" stroke-width="{SW}"/>')
    s.append(stroke(f'M{CX + 70},{CY - 132} L{CX + 96},{CY - 186}', 'none'))
    star = []
    for k in range(10):
        a = math.radians(90 + 36 * k)
        r = 16 if k % 2 == 0 else 7
        star.append((CX + 98 + r * math.cos(a), CY - 196 - r * math.sin(a)))
    s.append(stroke(path(star), '#FFD45C'))
    s.append(shine(CX - 80, CY - 120, 20, 8))
    return ''.join(s)


def bear():
    """小熊帽：奶茶色毛线帽，圆耳朵，顶上一个小毛球"""
    s = []
    for x in (-108, 108):
        s.append(circle(CX + x, CY - 128, 36, '#C9A27E'))
        s.append(f'<circle cx="{CX + x}" cy="{CY - 128}" r="18" fill="#F3C9C2"/>')
    s.append(stroke(hood(), '#C9A27E'))
    for k in range(-5, 6):                                                                                                               # 毛线的竖纹
        x = CX + k * 22
        s.append(f'<path d="M{x},{CY - 140 + abs(k) * 6} Q{x + 2},{CY - 110 + abs(k) * 4} {x},{CY - 95 + abs(k) * 6}" stroke="#A9825F" stroke-width="3" fill="none" opacity=".7"/>')
    s.append(circle(CX, CY - 166, 18, '#F3E5D0'))
    return ''.join(s)


def chef():
    """小厨师帽：白白的蓬蓬帽（做饭模式的时候戴，正好配「一步一步教做饭」）"""
    s = [stroke(hood(), '#FFFFFF')]
    for x, y, r in ((-62, -160, 42), (0, -182, 48), (62, -160, 42)):
        s.append(circle(CX + x, CY + y, r, '#FFFFFF'))
    for x, y, r in ((-62, -160, 42), (0, -182, 48), (62, -160, 42)):
        s.append(f'<circle cx="{CX + x}" cy="{CY + y}" r="{r - SW / 2}" fill="#FFFFFF"/>')
    s.append(f'<rect x="{CX - 92}" y="{CY - 136}" width="184" height="24" rx="10" fill="#FFFFFF" stroke="{INK}" stroke-width="{SW}"/>')
    s.append(f'<circle cx="{CX + 64}" cy="{CY - 124}" r="7" fill="#FF8FA3"/>')
    return ''.join(s)


CONCEPTS = [
    ('cat_nap', '小猫趴趴', '一只小猫趴在她头上睡觉，尾巴从一边垂下来', cat_nap, 'calm'),
    ('cloud', '云朵帽', '软软的一团云，边上挂两颗小雨滴', cloud, 'happy'),
    ('dino', '小恐龙', '绿色头盔，额头到后脑一排橙色背刺', dino, 'calm'),
    ('afro', '彩虹蓬蓬头', '一圈彩色小毛球，像 fuzzi 那种', afro, 'happy'),
    ('frog', '青蛙帽', '头顶两只大大的青蛙眼睛', frog, 'calm'),
    ('astronaut', '小宇航员', '圆圆的头盔、面罩框、星星天线、粉色耳机', astronaut, 'happy'),
    ('bear', '小熊毛线帽', '奶茶色、圆耳朵、顶上一个小毛球', bear, 'calm'),
    ('chef', '小厨师', '蓬蓬的厨师帽，做饭的时候戴', chef, 'happy'),
]

DEFS = f'''<defs>
<radialGradient id="ballg" cx="38%" cy="32%" r="75%"><stop offset="0" stop-color="#2a2d33"/><stop offset=".55" stop-color="#0b0c0e"/><stop offset="1" stop-color="#000"/></radialGradient>
<filter id="glow" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="2.2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
</defs>'''


def svg(fn, eyes):
    return (f'<svg viewBox="0 0 400 440" xmlns="http://www.w3.org/2000/svg" role="img">{DEFS}'
            f'{ball(eyes)}{fn()}</svg>')


def main():
    cards = ''.join(
        f'<figure class="card"><div class="art">{svg(fn, eyes)}</div><figcaption><b>{name}</b><span>{desc}</span></figcaption></figure>'
        for key, name, desc, fn, eyes in CONCEPTS)
    html = f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>伊芙头盔概念</title>
<style>
:root {{ --bg: #FFF7EE; --ink: {INK}; --sub: #7A6A60; --card: #FFFFFF; }}
body {{ margin: 0; background: var(--bg); color: var(--ink); font-family: 'Noto Sans SC', system-ui, sans-serif; }}
.wrap {{ max-width: 1400px; margin: 0 auto; padding: 28px max(16px, env(safe-area-inset-left, 0px)) 40px max(16px, env(safe-area-inset-right, 0px)); }}
h1 {{ margin: 0 0 6px; font-size: clamp(26px, 4vw, 38px); }}
p.lead {{ margin: 0 0 22px; color: var(--sub); line-height: 1.7; max-width: 70ch; }}
.grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 18px; }}
.card {{ margin: 0; background: var(--card); border: 3px solid var(--ink); border-radius: 26px; padding: 12px 12px 16px; box-shadow: 6px 6px 0 var(--ink); }}
.art svg {{ width: 100%; height: auto; display: block; }}
figcaption {{ display: grid; gap: 4px; padding: 0 6px; }}
figcaption b {{ font-size: 20px; }}
figcaption span {{ color: var(--sub); font-size: 14px; line-height: 1.5; }}
</style></head><body><div class="wrap">
<h1>伊芙的头盔 · 概念</h1>
<p class="lead">参考 fuzzi 那种可爱风格：圆滚滚、粗描边、马卡龙色。每一款都把整个球包住，只露出正面脸这一块（眼睛、表情、「画给你看」、摄像头都在这块里）；下沿在碗沿上面一点，吸在球上跟着球一起转。要整球氛围灯就摘掉头盔。
戴上以后，球顶的感应芯片认出来，被盖住的灯自动不点。挑几款喜欢的，再做成能打印的 3D 文件。</p>
<div class="grid">{cards}</div></div></body></html>
'''
    (ROOT / 'static-html' / 'X14-Helmets.html').write_text(html, encoding='utf-8')


if __name__ == '__main__':
    main()
