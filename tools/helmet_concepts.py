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


# ---------- 职业 ----------
def ellipse(x, y, rx, ry, fill, rot=0, sw=SW):
    return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" transform="rotate({rot} {x} {y})" fill="{fill}" stroke="{INK}" stroke-width="{sw}"/>'


def star_path(x, y, r1, r2, n=5, rot=90):
    pts = []
    for k in range(2 * n):
        a = math.radians(rot + 180 * k / n)
        r = r1 if k % 2 == 0 else r2
        pts.append((x + r * math.cos(a), y - r * math.sin(a)))
    return path(pts)


def firefighter():
    """小消防员：红色头盔，额头一块金色盾牌，后面一圈帽檐"""
    s = [stroke(hood(156), '#E8473D')]
    s.append(f'<path d="M{CX - 150},{CY - 30} Q{CX},{CY - 70} {CX + 150},{CY - 30}" fill="none" stroke="#B5302A" stroke-width="7" stroke-linecap="round"/>')
    s.append(stroke(f'M{CX - 26},{CY - 150} L{CX + 26},{CY - 150} L{CX + 22},{CY - 118} Q{CX},{CY - 98} {CX - 22},{CY - 118} Z', '#FFD45C'))
    s.append(f'<text x="{CX}" y="{CY - 120}" text-anchor="middle" font-size="18" font-weight="800" fill="{INK}" font-family="sans-serif">119</text>')
    s.append(shine(CX - 80, CY - 118, 20, 8))
    return ''.join(s)


def police():
    """小警察：藏青色帽子，帽檐 + 金色警徽"""
    s = [stroke(hood(), '#3B5BA5')]
    s.append(stroke(f'M{CX - 132},{CY - 108} Q{CX},{CY - 178} {CX + 132},{CY - 108} L{CX + 118},{CY - 86} Q{CX},{CY - 132} {CX - 118},{CY - 86} Z', '#2A3F78'))
    s.append(stroke(f'M{CX - 110},{CY - 84} Q{CX},{CY - 58} {CX + 110},{CY - 84} Q{CX},{CY - 104} {CX - 110},{CY - 84} Z', '#1E2A4A'))
    s.append(stroke(star_path(CX, CY - 132, 18, 8), '#FFD45C'))
    return ''.join(s)


def nurse():
    """小护士：白色帽子、粉色发带、红十字"""
    s = [stroke(hood(), '#FFFFFF')]
    s.append(f'<path d="M{CX - 140},{CY - 52} Q{CX},{CY - 92} {CX + 140},{CY - 52}" fill="none" stroke="#FFB3C7" stroke-width="12" stroke-linecap="round"/>')
    s.append(stroke(f'M{CX - 50},{CY - 160} L{CX + 50},{CY - 160} L{CX + 40},{CY - 118} L{CX - 40},{CY - 118} Z', '#FFFFFF'))
    s.append(f'<rect x="{CX - 6}" y="{CY - 154}" width="12" height="30" fill="#E8473D"/><rect x="{CX - 15}" y="{CY - 145}" width="30" height="12" fill="#E8473D"/>')
    return ''.join(s)


def pilot():
    """小飞行员：皮质飞行帽，额头上一副大风镜"""
    s = [stroke(hood(), '#A9744F')]
    for k in range(-3, 4):
        s.append(f'<path d="M{CX + k * 30},{CY - 150 + abs(k) * 6} Q{CX + k * 34},{CY - 110} {CX + k * 36},{CY - 90}" stroke="#8A5C3C" stroke-width="3" fill="none"/>')
    s.append(f'<path d="M{CX - 150},{CY - 98} Q{CX},{CY - 140} {CX + 150},{CY - 98}" fill="none" stroke="{INK}" stroke-width="9" stroke-linecap="round"/>')
    for x in (-34, 34):
        s.append(circle(CX + x, CY - 118, 28, '#C9A27E'))
        s.append(circle(CX + x, CY - 118, 18, '#FFC233', SW - 1))
        s.append(shine(CX + x - 6, CY - 124, 6, 3))
    return ''.join(s)


def wizard():
    """小魔法师：紫色的尖顶帽，上面有星星和月亮"""
    s = [stroke(hood(), '#7B5BC9')]
    s.append(stroke(f'M{CX - 120},{CY - 108} Q{CX - 30},{CY - 170} {CX + 20},{CY - 226} Q{CX + 40},{CY - 200} {CX + 60},{CY - 196} Q{CX + 50},{CY - 150} {CX + 120},{CY - 108} Q{CX},{CY - 140} {CX - 120},{CY - 108} Z', '#8E6FE0'))
    s.append(stroke(f'M{CX - 150},{CY - 98} Q{CX},{CY - 150} {CX + 150},{CY - 98} Q{CX},{CY - 124} {CX - 150},{CY - 98} Z', '#6A48B8'))
    s.append(stroke(star_path(CX - 20, CY - 168, 12, 5), '#FFD45C'))
    s.append(stroke(star_path(CX + 30, CY - 140, 8, 3.5), '#FFD45C'))
    s.append(stroke(star_path(CX + 20, CY - 226, 10, 4), '#FFD45C'))
    return ''.join(s)


def pirate():
    """小海盗：红底白点的头巾，侧面打个结"""
    s = [stroke(hood(), '#E8473D')]
    for x, y in ((-90, -110), (-40, -138), (20, -140), (78, -118), (118, -70), (-122, -60), (-60, -96), (0, -110), (60, -92)):
        s.append(f'<circle cx="{CX + x}" cy="{CY + y}" r="7" fill="#FFF3E8"/>')
    s.append(stroke(f'M{CX + 140},{CY - 40} q30,-6 40,14 q-22,6 -36,-2 Z', '#E8473D'))
    s.append(stroke(f'M{CX + 140},{CY - 36} q22,20 18,44 q-18,-14 -24,-38 Z', '#E8473D'))
    s.append(circle(CX + 142, CY - 38, 8, '#C93A31'))
    return ''.join(s)


def detective():
    """小侦探：咖啡格子的猎鹿帽，前后都有小帽檐，顶上一个小扣子"""
    s = [stroke(hood(), '#B8875C')]
    for k in range(-4, 5):
        s.append(f'<path d="M{CX + k * 30},{CY - 150 + abs(k) * 5} L{CX + k * 36},{CY - 80}" stroke="#8A5C3C" stroke-width="3" opacity=".8"/>')
    for y in (-130, -104, -78):
        s.append(f'<path d="M{CX - 145},{CY + y + 36} Q{CX},{CY + y - 20} {CX + 145},{CY + y + 36}" stroke="#8A5C3C" stroke-width="3" fill="none" opacity=".8"/>')
    s.append(stroke(f'M{CX - 70},{CY - 86} Q{CX},{CY - 112} {CX + 70},{CY - 86} Q{CX},{CY - 66} {CX - 70},{CY - 86} Z', '#9C6E47'))
    s.append(circle(CX, CY - 154, 8, '#9C6E47'))
    return ''.join(s)


def farmer():
    """小农夫：大大的草帽，红色帽带"""
    s = [stroke(hood(), '#F3D9A4')]
    s.append(ellipse(CX, CY - 102, 178, 30, '#F5C86A'))
    s.append(stroke(f'M{CX - 96},{CY - 104} Q{CX - 90},{CY - 196} {CX},{CY - 196} Q{CX + 90},{CY - 196} {CX + 96},{CY - 104} Z', '#F5C86A'))
    s.append(f'<path d="M{CX - 96},{CY - 120} Q{CX},{CY - 132} {CX + 96},{CY - 120}" stroke="#E8473D" stroke-width="12" fill="none"/>')
    for k in range(-6, 7):
        s.append(f'<path d="M{CX + k * 26},{CY - 92} l6,-10" stroke="#D9A441" stroke-width="2.5"/>')
    return ''.join(s)


def painter():
    """小画家：歪戴的红色贝雷帽，插一支画笔"""
    s = [stroke(hood(), '#FFF1DC')]
    for x, y, c in ((-120, -40, '#FF8FA3'), (128, -20, '#7EC8F2'), (-100, -110, '#FFD45C'), (110, -100, '#8FD694')):
        s.append(f'<circle cx="{CX + x}" cy="{CY + y}" r="11" fill="{c}"/>')
    s.append(ellipse(CX - 20, CY - 140, 112, 36, '#E8473D', -8))
    s.append(circle(CX - 20, CY - 178, 9, '#E8473D'))
    s.append(stroke(f'M{CX + 70},{CY - 150} L{CX + 120},{CY - 210}', 'none', 'stroke-width="7"'))
    s.append(stroke(f'M{CX + 118},{CY - 208} q10,-14 18,-10 q-2,12 -14,16 Z', '#7B5BC9'))
    return ''.join(s)


def builder():
    """小建筑工：黄色安全帽，前面一盏小头灯"""
    s = [stroke(hood(156), '#FFC233')]
    s.append(f'<path d="M{CX},{CY - 154} L{CX},{CY - 92}" stroke="#E0A21A" stroke-width="10" stroke-linecap="round"/>')
    s.append(f'<path d="M{CX - 150},{CY - 34} Q{CX},{CY - 76} {CX + 150},{CY - 34}" fill="none" stroke="#E0A21A" stroke-width="8" stroke-linecap="round"/>')
    s.append(f'<rect x="{CX - 22}" y="{CY - 120}" width="44" height="26" rx="8" fill="#5A5F6B" stroke="{INK}" stroke-width="{SW}"/>')
    s.append(circle(CX, CY - 107, 9, '#FFF3B0', SW - 1))
    s.append(shine(CX - 80, CY - 118, 20, 8))
    return ''.join(s)


# ---------- 动物 ----------
def panda():
    """熊猫：白色帽子、黑耳朵，窗口两个上角是黑眼圈"""
    s = []
    for x in (-112, 112):
        s.append(circle(CX + x, CY - 130, 34, '#2B2320'))
    s.append(stroke(hood(), '#FFFFFF'))
    for x in (-82, 82):
        s.append(ellipse(CX + x, CY - 74, 30, 18, '#2B2320', 20 if x < 0 else -20))
    return ''.join(s)


def dog():
    """小狗：奶油色帽子，两只耷拉下来的大耳朵，一块小斑点"""
    s = [stroke(hood(), '#F3D9B1')]
    s.append(f'<ellipse cx="{CX + 50}" cy="{CY - 130}" rx="34" ry="22" fill="#C9A27E"/>')
    for x, r in ((-148, 18), (148, -18)):
        s.append(ellipse(CX + x, CY - 20, 26, 66, '#A9744F', r))
    s.append(f'<ellipse cx="{CX - 50}" cy="{CY - 70}" rx="10" ry="6" fill="#FFB3BA"/><ellipse cx="{CX + 50}" cy="{CY - 70}" rx="10" ry="6" fill="#FFB3BA"/>')
    return ''.join(s)


def bunny():
    """小兔：白色帽子，两只竖起来的长耳朵（里面粉色）"""
    s = []
    for x, r in ((-58, -10), (58, 10)):
        s.append(ellipse(CX + x, CY - 168, 22, 46, '#FFFFFF', r))
        s.append(f'<ellipse cx="{CX + x}" cy="{CY - 168}" rx="10" ry="32" transform="rotate({r} {CX + x} {CY - 168})" fill="#FFC2D1"/>')
    s.append(stroke(hood(), '#FFFFFF'))
    s.append(f'<ellipse cx="{CX - 112}" cy="{CY - 50}" rx="11" ry="6" fill="#FFC2D1"/><ellipse cx="{CX + 112}" cy="{CY - 50}" rx="11" ry="6" fill="#FFC2D1"/>')
    return ''.join(s)


def tiger():
    """小老虎：橙色帽子、黑条纹、圆耳朵，额头一个「王」"""
    s = []
    for x in (-110, 110):
        s.append(circle(CX + x, CY - 130, 30, '#FF9F45'))
        s.append(f'<circle cx="{CX + x}" cy="{CY - 130}" r="14" fill="#FFF1DC"/>')
    s.append(stroke(hood(), '#FF9F45'))
    for x, y, r in ((-130, -40, 20), (130, -40, -20), (-110, -100, 30), (110, -100, -30)):
        s.append(f'<path d="M{CX + x - 14},{CY + y} q14,-8 28,0" stroke="{INK}" stroke-width="7" stroke-linecap="round" fill="none" transform="rotate({r} {CX + x} {CY + y})"/>')
    for dy in (-128, -114, -100):
        s.append(f'<path d="M{CX - 16},{CY + dy} h32" stroke="{INK}" stroke-width="6" stroke-linecap="round"/>')
    s.append(f'<path d="M{CX},{CY - 128} v28" stroke="{INK}" stroke-width="6" stroke-linecap="round"/>')
    return ''.join(s)


def piggy():
    """小猪：粉色帽子、两只折下来的三角耳朵，额头一个小猪鼻子"""
    s = [stroke(hood(), '#FFC2CC')]
    for x, sgn in ((-96, -1), (96, 1)):
        s.append(stroke(f'M{CX + x - 24 * sgn},{CY - 128} L{CX + x + 34 * sgn},{CY - 150} L{CX + x + 20 * sgn},{CY - 96} Z', '#FFA3B4'))
    s.append(ellipse(CX, CY - 120, 30, 20, '#FFA3B4'))
    s.append(f'<ellipse cx="{CX - 10}" cy="{CY - 120}" rx="5" ry="7" fill="{INK}"/><ellipse cx="{CX + 10}" cy="{CY - 120}" rx="5" ry="7" fill="{INK}"/>')
    return ''.join(s)


def penguin():
    """企鹅：深蓝色帽子，额头一个小小的黄嘴巴，两边小翅膀"""
    s = [stroke(hood(), '#2F3A56')]
    s.append(stroke(f'M{CX - 16},{CY - 96} L{CX + 16},{CY - 96} L{CX},{CY - 76} Z', '#FFB347'))
    for x, sgn in ((-150, -1), (150, 1)):
        s.append(ellipse(CX + x + 8 * sgn, CY + 6, 16, 40, '#2F3A56', 18 * sgn))
    s.append(f'<ellipse cx="{CX - 112}" cy="{CY - 46}" rx="11" ry="6" fill="#FF9AA2"/><ellipse cx="{CX + 112}" cy="{CY - 46}" rx="11" ry="6" fill="#FF9AA2"/>')
    s.append(shine(CX - 70, CY - 122, 22, 8))
    return ''.join(s)


def chick():
    """小鸡：黄色帽子，头顶三根小呆毛，额头一个橙色小嘴"""
    s = [stroke(hood(), '#FFE066')]
    for dx, rot in ((-12, -20), (0, 0), (12, 20)):
        s.append(f'<path d="M{CX + dx},{CY - 150} q{dx * 0.6},-30 {dx * 1.6 + 6},-36" stroke="{INK}" stroke-width="5" fill="none" stroke-linecap="round"/>')
    s.append(stroke(f'M{CX - 18},{CY - 104} L{CX + 18},{CY - 104} L{CX},{CY - 86} Z', '#FF9F45'))
    s.append(f'<ellipse cx="{CX - 112}" cy="{CY - 46}" rx="11" ry="6" fill="#FF9AA2"/><ellipse cx="{CX + 112}" cy="{CY - 46}" rx="11" ry="6" fill="#FF9AA2"/>')
    return ''.join(s)


def unicorn():
    """独角兽：白色帽子、金色螺旋角、一边垂下彩虹鬃毛"""
    s = [stroke(hood(), '#FFFFFF')]
    for k, c in enumerate(('#FF9AA2', '#FFDAC1', '#B5EAD7', '#C7CEEA')):
        s.append(f'<path d="M{CX + 60 + k * 18},{CY - 146 + k * 8} Q{CX + 140 + k * 8},{CY - 120 + k * 14} {CX + 150 + k * 4},{CY - 20 + k * 10}" stroke="{c}" stroke-width="16" fill="none" stroke-linecap="round"/>')
    s.append(stroke(f'M{CX - 18},{CY - 148} L{CX + 4},{CY - 230} L{CX + 22},{CY - 146} Z', '#FFD45C'))
    for k in range(3):
        y = CY - 165 - k * 20
        s.append(f'<path d="M{CX - 12 + k * 5},{y + 6} L{CX + 16 - k * 5},{y - 6}" stroke="#E0A21A" stroke-width="4"/>')
    return ''.join(s)


def fox():
    """小狐狸：橙色帽子、两只大尖耳朵（里面白色），两边白色的绒毛"""
    s = []
    for x, sgn in ((-90, -1), (90, 1)):
        s.append(stroke(f'M{CX + x - 34 * sgn},{CY - 130} L{CX + x + 14 * sgn},{CY - 214} L{CX + x + 40 * sgn},{CY - 112} Z', '#FF8A3D'))
        s.append(f'<path d="M{CX + x - 14 * sgn},{CY - 134} L{CX + x + 12 * sgn},{CY - 188} L{CX + x + 26 * sgn},{CY - 122} Z" fill="#FFF3E8"/>')
    s.append(stroke(hood(), '#FF8A3D'))
    for x, sgn in ((-142, -1), (142, 1)):
        s.append(stroke(f'M{CX + x},{CY - 20} l{-18 * sgn},14 l{12 * sgn},6 l{-14 * sgn},16 l{20 * sgn},4 Z', '#FFF3E8'))
    return ''.join(s)



CONCEPTS = [
    ('职业', 'chef', '小厨师', '蓬蓬的厨师帽，做饭的时候戴', chef, 'happy'),
    ('职业', 'astronaut', '小宇航员', '圆圆的头盔、面罩框、星星天线、粉色耳机', astronaut, 'happy'),
    ('职业', 'firefighter', '小消防员', '红色头盔，额头一块金色盾牌', firefighter, 'calm'),
    ('职业', 'police', '小警察', '藏青色帽子、帽檐、金色警徽', police, 'calm'),
    ('职业', 'nurse', '小护士', '白色帽子、粉色发带、红十字', nurse, 'happy'),
    ('职业', 'pilot', '小飞行员', '皮质飞行帽，额头一副大风镜', pilot, 'calm'),
    ('职业', 'wizard', '小魔法师', '紫色尖顶帽，挂满星星', wizard, 'happy'),
    ('职业', 'pirate', '小海盗', '红底白点头巾，侧面打个结', pirate, 'calm'),
    ('职业', 'detective', '小侦探', '咖啡格子猎鹿帽', detective, 'calm'),
    ('职业', 'farmer', '小农夫', '大草帽、红帽带', farmer, 'happy'),
    ('职业', 'painter', '小画家', '歪戴的红贝雷帽、一支画笔、颜料点点', painter, 'happy'),
    ('职业', 'builder', '小建筑工', '黄色安全帽、一盏小头灯', builder, 'calm'),
    ('动物', 'dino', '小恐龙', '绿色头盔，额头到后脑一排橙色背刺', dino, 'calm'),
    ('动物', 'cat_nap', '小猫趴趴', '一只小猫趴在她头上睡觉，尾巴从一边垂下来', cat_nap, 'calm'),
    ('动物', 'panda', '熊猫', '黑耳朵、窗口两角是黑眼圈', panda, 'calm'),
    ('动物', 'dog', '小狗', '两只耷拉下来的大耳朵', dog, 'happy'),
    ('动物', 'bunny', '小兔', '两只竖起来的长耳朵', bunny, 'happy'),
    ('动物', 'tiger', '小老虎', '橙色条纹、圆耳朵、额头一个「王」', tiger, 'calm'),
    ('动物', 'piggy', '小猪', '折下来的三角耳朵、额头一个猪鼻子', piggy, 'happy'),
    ('动物', 'penguin', '企鹅', '深蓝色帽子、小黄嘴、两边小翅膀', penguin, 'calm'),
    ('动物', 'chick', '小鸡', '头顶三根呆毛、橙色小嘴', chick, 'happy'),
    ('动物', 'fox', '小狐狸', '大尖耳朵、两边白绒毛', fox, 'calm'),
    ('动物', 'unicorn', '独角兽', '金色螺旋角、彩虹鬃毛', unicorn, 'happy'),
    ('动物', 'frog', '青蛙帽', '头顶两只大大的青蛙眼睛', frog, 'calm'),
    ('动物', 'bear', '小熊毛线帽', '奶茶色、圆耳朵、顶上一个小毛球', bear, 'calm'),
    ('其他', 'cloud', '云朵帽', '软软的一团云，边上挂两颗小雨滴', cloud, 'happy'),
    ('其他', 'afro', '彩虹蓬蓬头', '一圈彩色小毛球，像 fuzzi 那种', afro, 'happy'),
]

DEFS = f'''<defs>
<radialGradient id="ballg" cx="38%" cy="32%" r="75%"><stop offset="0" stop-color="#2a2d33"/><stop offset=".55" stop-color="#0b0c0e"/><stop offset="1" stop-color="#000"/></radialGradient>
<filter id="glow" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="2.2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
</defs>'''


def svg(fn, eyes):
    return (f'<svg viewBox="0 0 400 440" xmlns="http://www.w3.org/2000/svg" role="img">{DEFS}'
            f'{ball(eyes)}{fn()}</svg>')


def main():
    groups = []
    for g in dict.fromkeys(c[0] for c in CONCEPTS):
        cards = ''.join(f'<figure class="card"><div class="art">{svg(fn, eyes)}</div><figcaption><b>{name}</b><span>{desc}</span></figcaption></figure>'
                        for grp, key, name, desc, fn, eyes in CONCEPTS if grp == g)
        groups.append(f'<h2>{g}</h2><div class="grid">{cards}</div>')
    cards = ''.join(groups)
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
h2 {{ margin: 30px 0 12px; font-size: 24px; }}
</style></head><body><div class="wrap">
<h1>伊芙的头盔 · 概念</h1>
<p class="lead">参考 fuzzi 那种可爱风格：圆滚滚、粗描边、马卡龙色。每一款都把整个球包住，只露出正面脸这一块（眼睛、表情、「画给你看」、摄像头都在这块里）；下沿在碗沿上面一点，吸在球上跟着球一起转。要整球氛围灯就摘掉头盔。
戴上以后，球顶的感应芯片认出来，被盖住的灯自动不点。挑几款喜欢的，再做成能打印的 3D 文件。</p>
{cards}</div></body></html>
'''
    (ROOT / 'static-html' / 'X14-Helmets.html').write_text(html, encoding='utf-8')


if __name__ == '__main__':
    main()
