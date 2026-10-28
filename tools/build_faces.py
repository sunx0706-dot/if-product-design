"""生成 06 情绪表达系统、06b 它有自己的小心思 两页（static-html 和 design-source 同时更新）。

用法：python3 tools/build_faces.py
表情的字符画在 tools/pixel_faces.py 里。
"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from glow_faces import C, defs  # noqa: E402
from glow_faces import face_svg as _glow_svg  # noqa: E402


def face_svg(name, color, size, label, extra=''):
    """颜色由每个表情自己决定（glow_faces.C），color 参数只为兼容旧调用。"""
    return _glow_svg(name, size, label, extra=extra)
from build_dc import main as build_dc  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
FONTS = ('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@300;400;500;700'
         '&amp;family=JetBrains+Mono:wght@400;500&amp;display=swap">')


# 全稿统一质感：深黑聚光底 + 半透明玻璃卡片（和封面、App 页一致）
STAGE_BG = 'background: radial-gradient(ellipse 75% 60% at 50% 40%, #16181D, #050608 75%)'
CARD_BG = 'background: linear-gradient(160deg, rgba(255,255,255,.06), rgba(255,255,255,.02)); box-shadow: inset 0 0 0 1px rgba(255,255,255,.07)'


def polish(html):
    """把老配色换成统一质感：页面底色换成聚光底，深色卡片换成玻璃卡片。可重复运行。"""
    html = re.sub(r'(<div style="width: 1600px; height: 900px;[^"]*?)background: #0B0E14', lambda m: m.group(1) + STAGE_BG, html, count=1)
    for old in ('background: #10141C', 'background: #10151F'):
        html = html.replace(old, CARD_BG)
    return html.replace('body{background:#0B0E14}', 'body{background:#050608}')


def page(title, body):
    body = polish(body)
    return (f'<!doctype html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=1600">\n'
            f'<title>{title}</title>\n{FONTS}\n<style>body{{margin:0}}</style>\n<style>body{{background:#0B0E14}}</style>\n'
            f'</head>\n<body>\n{body}</body>\n</html>\n')


def header(num, title, desc, width):
    return f'''<div style="display: flex; justify-content: space-between; align-items: flex-end">
<div style="display: flex; flex-direction: column; gap: 14px">
<div style="font-family: 'JetBrains Mono', monospace; font-size: 14px; letter-spacing: 0.18em; color: #56DEFF">{num}</div>
<h2 style="margin: 0; font-size: 44px; font-weight: 300; letter-spacing: .01em; background: linear-gradient(180deg, #FFFFFF 35%, #AEB8C8); -webkit-background-clip: text; background-clip: text; color: transparent">{title}</h2>
</div>
<p style="margin: 0; font-size: 16px; line-height: 1.7; color: #B7C1D1; max-width: {width}px; text-align: right; font-weight: 300">{desc}</p>
</div>
'''


SHELL = ('<div style="width: 1600px; height: 900px; box-sizing: border-box; padding: 64px 96px 52px; display: flex; '
         'flex-direction: column; gap: {gap}px; background: #0B0E14; color: #EEF1F6; '
         "font-family: 'Noto Sans SC', system-ui, sans-serif; position: relative\">\n")


def hidden_defs(extra=''):
    return (f'<svg aria-hidden="true" width="0" height="0" style="position: absolute">\n<defs>\n{defs()}\n{extra}</defs>\n</svg>\n')


# ---------- 06 情绪表达系统 ----------

MOOD_GRID = [  # 行：兴奋 → 困；列：低落 → 开心
    ('anxious', 'anxious', '着急：眼睛缩小，冒一滴汗', '着急'),
    ('curious', 'curious', '好奇：一只眼睛大一只小', '好奇'),
    ('joy', 'joy', '兴奋：眼睛弯成大月牙', '兴奋'),
    ('sad', 'sad', '难过：眼角下垂', '难过'),
    ('calm', 'calm', '平静：柔和的椭圆眼睛', '平静'),
    ('happy', 'happy', '开心：眼睛弯成月牙', '开心'),
    ('bored', 'bored', '无聊：半闭的眼睛看向一边', '无聊'),
    ('sleepy', 'sleepy', '困倦：眼睛压成一条线', '困倦'),
    ('content', 'content', '满足：闭着眼微笑，脸红', '满足'),
]
HAPPY_VARIANTS = [('happy', '眯眼笑'), ('joy', '笑开了'), ('shy', '害羞地笑'), ('laugh', '笑出声')]
PUZZLED_VARIANTS = [('puzzled', '眯一只眼'), ('look_up', '往上想'), ('curious', '一大一小'), ('look_left', '瞟一边')]

# 碗沿状态光：和挂坠同一套颜色
RIM_STATES = [
    ('待机', '没设图片时轻呼吸', '<ellipse rx="30" ry="9" fill="none" stroke="#56DEFF" stroke-opacity=".3" stroke-width="3"></ellipse>'),
    ('聆听', '整圈常亮', '<ellipse rx="30" ry="9" fill="none" stroke="#56DEFF" stroke-width="3"></ellipse>'),
    ('思考', '一段光流动', '<ellipse rx="30" ry="9" fill="none" stroke="#2A3345" stroke-width="3"></ellipse>'
                      '<ellipse rx="30" ry="9" fill="none" stroke="#A78BFA" stroke-width="3" stroke-dasharray="30 92" stroke-linecap="round"></ellipse>'),
    ('执行', '进度弧', '<ellipse rx="30" ry="9" fill="none" stroke="#2A3345" stroke-width="3"></ellipse>'
                   '<ellipse rx="30" ry="9" fill="none" stroke="#34D399" stroke-width="3" stroke-dasharray="76 46"></ellipse>'),
    ('完成', '整圈闪一下', '<ellipse rx="30" ry="9" fill="none" stroke="#86EFAC" stroke-width="3"></ellipse>'
                     '<ellipse rx="34" ry="12" fill="none" stroke="#86EFAC" stroke-opacity=".35" stroke-width="1.5"></ellipse>'),
    ('需要确认', '琥珀双圈脉动', '<ellipse rx="30" ry="9" fill="none" stroke="#FFC233" stroke-width="3"></ellipse>'
                       '<ellipse rx="35" ry="13" fill="none" stroke="#FFC233" stroke-width="1.5" stroke-dasharray="3 3"></ellipse>'),
    ('出错', '粉色四段', '<ellipse rx="30" ry="9" fill="none" stroke="#FF3D8B" stroke-width="3" stroke-dasharray="20 10.5"></ellipse>'),
    ('静音', '红色常亮', '<ellipse rx="30" ry="9" fill="none" stroke="#FF4D4D" stroke-width="4"></ellipse>'),
]


def p6():
    cells = []
    for i, (face, color, label, name) in enumerate(MOOD_GRID):
        outline = '; outline: 1px solid #2F3A50' if name == '平静' else ''
        cells.append('<div style="background: #10141C; border-radius: 12px; display: flex; flex-direction: column; '
                     f'align-items: center; justify-content: center; gap: 2px{outline}">'
                     f'{face_svg(face, C[color], 116, label)}<div>{name}</div></div>')

    def variants(items, color):
        return '\n'.join(f'<div style="width: 104px">{face_svg(f, C[color], 96, n)}<div>{n}</div></div>' for f, n in items)

    rim = '\n'.join(
        f'<div style="display: flex; flex-direction: column; align-items: center; gap: 4px; width: 84px">'
        f'<svg role="img" aria-label="碗沿状态光：{n}，{d}" viewBox="-40 -16 80 32" width="80" height="32">{s}</svg>'
        f'<div style="font-size: 13px; color: #EEF1F6">{n}</div><div style="font-size: 11px; color: #8E9AAF">{d}</div></div>'
        for n, d, s in RIM_STATES)

    ring_confirm = '<circle r="45" fill="none" stroke="currentColor" stroke-width="2" stroke-dasharray="4 5"></circle>'
    ring_mute = '<circle r="45" fill="none" stroke="currentColor" stroke-width="4"></circle>'
    safety = (face_svg('confirm', C['confirm'], 62, '需要确认，固定琥珀色', ring_confirm) + '\n'
              + face_svg('error', C['error'], 62, '出错，固定粉红色') + '\n'
              + face_svg('mute', C['mute'], 62, '静音，固定红色', ring_mute))

    body = (SHELL.format(gap=22) + hidden_defs()
            + header('06 · 表情', '不是一套表情图，是一张会自己动的脸',
                     '眼睛的形状、角度、开合实时组合，同一种情绪每次都不太一样。平时只有眼睛，说话时才出现小嘴；每种情绪有自己的颜色。按成品分辨率绘制：5 mm 间距，一只眼睛约 8×7 颗，边缘灯珠只亮一部分形成柔和光边。', 520)
            + f'''<div style="display: flex; gap: 56px; flex: 1; min-height: 0">
<div style="flex: 0 0 600px; display: flex; flex-direction: column; gap: 12px">
<div style="font-size: 15px; color: #8E9AAF">心情地图 · 在格子之间平滑过渡，不会突变</div>
<div style="display: flex; gap: 14px; flex: 1">
<div style="display: flex; flex-direction: column; justify-content: space-between; align-items: center; width: 22px; font-size: 13px; color: #8E9AAF; padding: 8px 0 36px"><span>兴奋</span><span style="writing-mode: vertical-rl; letter-spacing: 0.3em">精神</span><span>困</span></div>
<div style="flex: 1; display: flex; flex-direction: column; gap: 10px">
<div style="flex: 1; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); grid-template-rows: repeat(3, minmax(0, 1fr)); gap: 10px; font-size: 14px; text-align: center">
{chr(10).join(cells)}
</div>
<div style="display: flex; justify-content: space-between; font-size: 13px; color: #8E9AAF; padding: 0 8px"><span>低落</span><span>心情</span><span>开心</span></div>
</div>
</div>
</div>
<div style="flex: 1; display: flex; flex-direction: column; gap: 20px">
<div style="display: flex; flex-direction: column; gap: 8px">
<div style="font-size: 15px; color: #8E9AAF">同一个“开心”，每次都不一样</div>
<div style="display: flex; gap: 14px; font-size: 13px; text-align: center; color: #B7C1D1">
{variants(HAPPY_VARIANTS, 'happy')}
</div>
</div>
<div style="display: flex; flex-direction: column; gap: 8px">
<div style="font-size: 15px; color: #8E9AAF">同一个“疑惑”，也有不同想法</div>
<div style="display: flex; gap: 14px; font-size: 13px; text-align: center; color: #B7C1D1">
{variants(PUZZLED_VARIANTS, 'puzzled')}
</div>
</div>
<div style="display: flex; flex-direction: column; gap: 10px">
<div style="font-size: 15px; color: #8E9AAF">碗沿状态光 · 和挂坠同一套颜色，工作时才亮，设了待机图片时熄灭</div>
<div style="display: flex; justify-content: space-between; text-align: center">
{rim}
</div>
</div>
<div style="margin-top: auto; padding: 16px 20px; border: 1px solid #3A3220; border-radius: 12px; display: flex; gap: 22px; align-items: center">
<div style="display: flex; gap: 10px">
{safety}
</div>
<div style="font-size: 14px; line-height: 1.7; color: #FFD27A">情绪可以自由发挥，但确认、出错、静音三种安全状态的样子和颜色永远固定。情绪色避开琥珀、粉红、正红这三种颜色及相近色，脸红只用低亮度的暖橘。</div>
</div>
</div>
</div>
</div>
''')
    return page('情绪表达系统', body)


# ---------- 06b 它有自己的小心思 ----------

MOMENTS = [
    ('没人理它时，会走神', '没事做时眼睛会飘向窗外，眼皮慢慢垂下，最后困得眯成一条线。',
     [('look_up_left', 'calm', '眼睛飘向左上方'), ('bored', 'bored', '眼皮慢慢垂下'), ('sleepy', 'sleepy', '困得眯成一条线')]),
    ('听出是你回来了', '认出你的声音，眼睛一下睁大，整颗球转过来，然后眯眼笑。',
     [('sleepy', 'sleepy', '迷迷糊糊'), ('surprised', 'surprised', '眼睛一下睁大'), ('shy', 'happy', '眯眼笑，脸红')]),
    ('被夸了，会害羞', '先愣一下，再把视线躲开、脸红，最后忍不住笑出来。',
     [('surprised', 'surprised', '愣了一下'), ('shy_away', 'shy', '视线躲开，脸红'), ('shy', 'shy', '害羞地笑')]),
    ('想不通，然后想通了', '遇到难题会眯起一只眼、往上想，想通的那一刻眼睛一下弯起来。',
     [('puzzled', 'puzzled', '眯一只眼'), ('look_up', 'calm', '眼睛往上想'), ('joy', 'joy', '想通了')]),
    ('有自己的看法', '觉得不对时会眯眼盯着你，然后认真地说出它的想法（说话时才出现小嘴）。',
     [('puzzled', 'puzzled', '有点怀疑'), ('focus', 'calm', '认真盯着你'), ('talk_b', 'calm', '说出想法')]),
    ('深夜陪你加班', '半夜你还在忙，它会担心，自己也犯困，最后闭着眼笑着劝你休息。',
     [('sad', 'sad', '担心地看着你'), ('sleepy', 'sleepy', '自己也犯困'), ('content', 'content', '温柔地劝你休息')]),
]
NEXT = '<svg aria-hidden="true" viewBox="0 -8 10 16" width="12" height="16"><use href="#nx"></use></svg>'


def p6b():
    cards = []
    for title, desc, faces in MOMENTS:
        seq = f'\n{NEXT}\n'.join(face_svg(f, C[c], 118, label) for f, c, label in faces)
        cards.append(f'''<div style="background: #10141C; border-radius: 14px; padding: 20px 22px; display: flex; flex-direction: column; gap: 12px">
<div style="font-size: 18px; font-weight: 500">{title}</div>
<div style="display: flex; align-items: center; gap: 8px">
{seq}
</div>
<div style="font-size: 14px; line-height: 1.6; color: #B7C1D1">{desc}</div>
</div>''')
    nx = ('<path id="nx" d="M0 6l8-6-8-6" fill="none" stroke="#5A6478" stroke-width="2" '
          'stroke-linecap="round" stroke-linejoin="round"></path>\n')
    body = (SHELL.format(gap=26) + hidden_defs(nx)
            + header('06b · 表情', '它有自己的小心思',
                     '表情不是按指令切换，而是一段段小反应。下面六个片段，每个都是几秒内连续发生的。', 520)
            + '<div style="display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); grid-template-rows: repeat(2, minmax(0, 1fr)); gap: 20px; flex: 1">\n'
            + '\n\n'.join(cards)
            + '''
</div>
<div style="display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 24px; font-size: 14px; line-height: 1.6; color: #B7C1D1">
<div><b style="color: #EEF1F6; font-weight: 500">情绪有惯性</b><br>开心会延续一会儿，慢慢回落，不会说变就变</div>
<div><b style="color: #EEF1F6; font-weight: 500">每次都有点不一样</b><br>同一种反应，节奏、幅度、视线每次随机微调</div>
<div><b style="color: #EEF1F6; font-weight: 500">眼睛一直是活的</b><br>会眨眼、扫视、走神，转身看向说话的人</div>
<div><b style="color: #EEF1F6; font-weight: 500">反应来自它自己</b><br>依据时间、谁在说话、任务结果，不揣测你的情绪</div>
</div>
</div>
''')
    return page('它有自己的小心思', body)


if __name__ == '__main__':
    (ROOT / 'static-html' / 'P6-Faces.html').write_text(p6(), encoding='utf-8')
    (ROOT / 'static-html' / 'P6b-Moments.html').write_text(p6b(), encoding='utf-8')
    build_dc(['P6-Faces', 'P6b-Moments'])
