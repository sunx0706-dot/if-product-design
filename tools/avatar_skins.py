"""App 里的伊芙形象：脸（黑色屏幕 + 发光眼睛）不变，外面可以套一层毛绒玩偶头套。只在 App 里，实体头上不带东西。

用法：from avatar_skins import avatar_defs, plush_avatar
"""
from glow_faces import C, render_layers

# 皮套：名字 → (显示名, 主色, 亮部, 耳朵内侧, 耳朵样式)
SKINS = {
    'none': ('原样', None, None, None, None),
    'bear': ('小熊', '#9A6A47', '#C79A72', '#E9C9A8', 'round'),
    'cat': ('小猫', '#8D929C', '#C3C7CF', '#F2C6CF', 'cat'),
    'bunny': ('兔兔', '#EDE7DD', '#FFFFFF', '#F4C7D1', 'bunny'),
    'frog': ('青蛙', '#6FA65A', '#9FD07F', '#C9E8B0', 'frog'),
    'sheep': ('小羊', '#E8E0D0', '#FFFDF8', '#D9C9AE', 'sheep'),
}


def avatar_defs():
    return '''<filter id="fuzz" x="-25%" y="-25%" width="150%" height="150%"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="3" result="n"></feTurbulence><feDisplacementMap in="SourceGraphic" in2="n" scale="4.5" xChannelSelector="R" yChannelSelector="G"></feDisplacementMap></filter>
<filter id="furtex" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="2.2" numOctaves="1" seed="7"></feTurbulence><feColorMatrix type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 .28 -.04"></feColorMatrix><feComposite in2="SourceGraphic" operator="in"></feComposite></filter>
<radialGradient id="avscreen" cx="40%" cy="30%" r="80%"><stop offset="0" stop-color="#232833"></stop><stop offset=".6" stop-color="#090B10"></stop><stop offset="1" stop-color="#020304"></stop></radialGradient>
<filter id="aveg" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="2"></feGaussianBlur></filter>
'''


def _eyes(face, pitch, cy):
    col = C.get(face, C['calm'])
    layers = render_layers(face, pitch=pitch, size=pitch * 0.84)
    dy = cy + (15.5 - 11.8) * pitch
    body = ''.join(f'<path d="{d}" fill="{col}" opacity="{op:.2f}"></path>' for op, d in layers)
    return f'<g transform="translate(0 {dy:.1f})"><g filter="url(#aveg)" opacity=".8">{body}</g>{body}</g>'


def _ears(kind, main, light, inner):
    if kind == 'round':
        return ''.join(f'<circle cx="{s * 34}" cy="-34" r="14" fill="{main}"></circle><circle cx="{s * 34}" cy="-34" r="7.5" fill="{inner}"></circle>' for s in (-1, 1))
    if kind == 'cat':
        return ''.join(f'<path d="M{s * 18} -38L{s * 40} -62L{s * 44} -22Z" fill="{main}"></path><path d="M{s * 24} -36L{s * 38} -52L{s * 40} -28Z" fill="{inner}"></path>' for s in (-1, 1))
    if kind == 'bunny':
        return ''.join(f'<ellipse cx="{s * 17}" cy="-58" rx="10" ry="27" transform="rotate({s * 12} {s * 17} -58)" fill="{main}"></ellipse>'
                       f'<ellipse cx="{s * 17}" cy="-56" rx="5" ry="19" transform="rotate({s * 12} {s * 17} -56)" fill="{inner}"></ellipse>' for s in (-1, 1))
    if kind == 'frog':
        return ''.join(f'<circle cx="{s * 22}" cy="-40" r="15" fill="{main}"></circle><circle cx="{s * 22}" cy="-42" r="7" fill="{light}"></circle>' for s in (-1, 1))
    if kind == 'sheep':
        curls = ''.join(f'<circle cx="{x}" cy="{y}" r="11" fill="{light}"></circle>' for x, y in ((-28, -36), (-12, -44), (6, -46), (22, -40), (34, -28), (-38, -22)))
        return curls + ''.join(f'<ellipse cx="{s * 50}" cy="-2" rx="15" ry="7" transform="rotate({s * 20} {s * 50} -2)" fill="{inner}"></ellipse>' for s in (-1, 1))
    return ''


def plush_avatar(skin='bear', face='calm', size=96, uid='a'):
    _, main, light, inner, ears = SKINS[skin]
    if main is None:                      # 原样：只有球的正脸
        return (f'<svg viewBox="-60 -60 120 120" width="{size}" height="{size}" role="img" aria-label="伊芙形象：原样" style="flex: 0 0 {size}px">'
                f'<circle r="46" fill="url(#avscreen)"></circle><circle r="46" fill="none" stroke="#2A3345" stroke-width="2"></circle>'
                f'<clipPath id="cl{uid}"><circle r="44"></circle></clipPath><g clip-path="url(#cl{uid})">{_eyes(face, 3.3, 0)}</g>'
                f'<ellipse cx="-17" cy="-26" rx="14" ry="5" transform="rotate(-32 -17 -26)" fill="#fff" opacity=".15"></ellipse></svg>')
    grad = (f'<radialGradient id="hg{uid}" cx="40%" cy="30%" r="75%"><stop offset="0" stop-color="{light}"></stop>'
            f'<stop offset=".75" stop-color="{main}"></stop><stop offset="1" stop-color="{main}"></stop></radialGradient>')
    hood = f'<circle cx="0" cy="2" r="47"></circle>'
    return f'''<svg viewBox="-76 -90 152 152" width="{size}" height="{size}" role="img" aria-label="伊芙形象：{SKINS[skin][0]}皮套" style="flex: 0 0 {size}px">
<defs>{grad}<clipPath id="cl{uid}"><ellipse cx="0" cy="8" rx="33" ry="28"></ellipse></clipPath></defs>
<g filter="url(#fuzz)">{_ears(ears, main, light, inner)}<g fill="url(#hg{uid})">{hood}</g></g>
<g filter="url(#furtex)" fill="#000">{hood}</g>
<ellipse cx="0" cy="8" rx="35" ry="30" fill="#000" opacity=".25"></ellipse>
<ellipse cx="0" cy="8" rx="33" ry="28" fill="url(#avscreen)"></ellipse>
<g clip-path="url(#cl{uid})">{_eyes(face, 2.6, 8)}</g>
<ellipse cx="-14" cy="-6" rx="10" ry="3.5" transform="rotate(-30 -14 -6)" fill="#fff" opacity=".14"></ellipse>
</svg>'''
