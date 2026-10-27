"""生成手机 App 设计两页：P11-AppDaily（首页、待确认、行动记录、委托额度）、P11b-AppManage（家人与声纹、隐私、用量与费用、设备）。

用法：python3 tools/build_app.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_dc import main as build_dc  # noqa: E402
from build_faces import SHELL, header, page  # noqa: E402
from glow_faces import C as FACE_C, defs as glow_defs, render_layers  # noqa: E402
from mini_faces import svg_paths  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
CYAN, GREEN, AMBER, PINK, RED, LILAC = '#7FE8FF', '#34D399', '#FFC233', '#FF3D8B', '#FF4D4D', '#A78BFA'
MUTED, TEXT, SUB, CARD, LINE = '#8E9AAF', '#EEF1F6', '#B7C1D1', '#161C28', '#232B3B'

EXTRA_DEFS = '''<radialGradient id="apw" cx="40%" cy="32%" r="80%"><stop offset="0" stop-color="#FBF8F3"></stop><stop offset=".7" stop-color="#E6E0D6"></stop><stop offset="1" stop-color="#BDB6AB"></stop></radialGradient>
<radialGradient id="apd" cx="38%" cy="30%" r="75%"><stop offset="0" stop-color="#2E3440"></stop><stop offset=".5" stop-color="#0C0E13"></stop><stop offset="1" stop-color="#020304"></stop></radialGradient>
<filter id="afg" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2"></feGaussianBlur></filter>
<radialGradient id="avb" cx="38%" cy="30%" r="80%"><stop offset="0" stop-color="#2A303B"></stop><stop offset=".55" stop-color="#0B0D12"></stop><stop offset="1" stop-color="#020304"></stop></radialGradient>
<filter id="avg" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="2.6"></feGaussianBlur></filter>
<clipPath id="avc"><circle r="45"></circle></clipPath>
'''


# ---------- 小部件 ----------

def phone(title, body, back=False, tabs=True, active=0):
    back_html = f'<span style="color: {CYAN}; font-size: 15px; margin-right: 6px">‹</span>' if back else ''
    tab_html = ''
    if tabs:
        items = [('首页', '◎'), ('记录', '☰'), ('家人', '◍'), ('我的', '◌')]
        tab_html = ('<div style="position: absolute; left: 0; right: 0; bottom: 0; height: 52px; border-top: 1px solid #1E2636; background: #0E121A; display: flex">'
                    + ''.join(f'<div style="flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; font-size: 10px; color: {CYAN if i == active else MUTED}">'
                              f'<span style="font-size: 15px">{ic}</span>{n}</div>' for i, (n, ic) in enumerate(items)) + '</div>')
    return f'''<div style="position: relative; width: 280px; height: 580px; border-radius: 40px; background: #05070A; padding: 9px; box-sizing: border-box; box-shadow: 0 0 0 1.5px #2A3345, 0 30px 60px rgba(0,0,0,.5)">
<div style="position: relative; width: 100%; height: 100%; border-radius: 32px; background: #0B0E14; overflow: hidden; font-family: 'Noto Sans SC', system-ui, sans-serif; color: {TEXT}">
<div style="height: 34px; display: flex; justify-content: space-between; align-items: center; padding: 0 22px; font-size: 11px; font-weight: 500"><span>9:41</span><span style="width: 72px; height: 20px; border-radius: 10px; background: #000"></span><span>5G ▮</span></div>
<div style="padding: 4px 16px 0; display: flex; align-items: center; font-size: 20px; font-weight: 700">{back_html}{title}</div>
<div style="padding: 10px 14px 64px; display: flex; flex-direction: column; gap: 9px">{body}</div>
{tab_html}
</div></div>'''


def card(inner, border=None, pad='11px 12px', bg=CARD):
    b = f'border: 1px solid {border};' if border else ''
    return f'<div style="background: {bg}; border-radius: 14px; padding: {pad}; {b} display: flex; flex-direction: column; gap: 6px">{inner}</div>'


def label(t, color=MUTED, size=11):
    return f'<div style="font-size: {size}px; color: {color}">{t}</div>'


def row(left, right='', sub='', dot=None, right_color=SUB):
    d = f'<span style="width: 8px; height: 8px; border-radius: 4px; background: {dot}; flex: 0 0 8px; margin-top: 5px"></span>' if dot else ''
    s = f'<div style="font-size: 10.5px; color: {MUTED}; margin-top: 1px">{sub}</div>' if sub else ''
    return (f'<div style="display: flex; gap: 8px; align-items: flex-start; padding: 6px 0; border-bottom: 1px solid {LINE}">{d}'
            f'<div style="flex: 1; min-width: 0"><div style="font-size: 12.5px">{left}</div>{s}</div>'
            f'<div style="font-size: 11px; color: {right_color}; white-space: nowrap">{right}</div></div>')


def toggle(on=True):
    bg, x = (GREEN, 16) if on else ('#3A4252', 2)
    return (f'<span style="display: inline-block; width: 34px; height: 20px; border-radius: 10px; background: {bg}; position: relative; vertical-align: middle">'
            f'<span style="position: absolute; top: 2px; left: {x}px; width: 16px; height: 16px; border-radius: 8px; background: #fff"></span></span>')


def chip(t, color=CYAN, solid=False):
    style = f'background: {color}; color: #0B0E14;' if solid else f'border: 1px solid {color}; color: {color};'
    return f'<span style="display: inline-block; font-size: 10px; padding: 1px 7px; border-radius: 8px; {style}">{t}</span>'


def button(t, color=CYAN, ghost=False):
    style = f'border: 1px solid #3A4252; color: {SUB};' if ghost else f'background: {color}; color: #0B0E14; font-weight: 600;'
    return f'<div style="flex: 1; text-align: center; font-size: 13px; padding: 9px 0; border-radius: 12px; {style}">{t}</div>'


SAFE_C = {'confirm': '#FFC233', 'error': '#FF3D8B', 'mute': '#FF4D4D'}


def ball(face, size=56, rim=None):
    """App 头像：只取球的正脸，眼睛居中，黑色亮面 + 左上高光 + 外圈细光环。"""
    col = SAFE_C.get(face) or FACE_C.get(face, FACE_C['calm'])
    layers = render_layers(face, pitch=3.7, size=3.1)
    dy = (15.5 - 11.8) * 3.7                       # 眼睛中心挪到圆心
    eyes = ''.join(f'<path d="{d}" fill="{col}" opacity="{op:.2f}"></path>' for op, d in layers)
    ring = rim or '#2A3345'
    return (f'<svg viewBox="-50 -50 100 100" width="{size}" height="{size}" role="img" aria-label="伊芙头像" style="flex: 0 0 {size}px">'
            f'<circle r="49" fill="none" stroke="{ring}" stroke-width="2" opacity="{1 if rim else .9}"></circle>'
            f'<circle r="45" fill="url(#avb)"></circle>'
            f'<g clip-path="url(#avc)"><g transform="translate(0 {dy:.1f})"><g filter="url(#avg)" opacity=".8">{eyes}</g>{eyes}</g></g>'
            f'<ellipse cx="-17" cy="-25" rx="15" ry="6" transform="rotate(-32 -17 -25)" fill="#fff" opacity=".16"></ellipse></svg>')


def pendant(face, size=40, ring=None):
    eyes = svg_paths(face, 0, 0, 26, 'afg') if face else ''
    r = f'<circle r="28" fill="none" stroke="{ring}" stroke-width="2.4"></circle>' if ring else ''
    return (f'<svg viewBox="-40 -40 80 80" width="{size}" height="{size}" role="img" aria-label="挂坠">'
            f'<circle r="36" fill="url(#apw)"></circle>{r}<circle r="26" fill="url(#apd)"></circle>{eyes}</svg>')


# ---------- 页面 ----------

def home():
    def dev(icon, name, note, right):
        return (f'<div style="display: flex; gap: 10px; align-items: center"><div style="flex: 0 0 40px; display: flex; justify-content: center">{icon}</div>'
                f'<div style="flex: 1; white-space: nowrap"><div style="font-size: 13px; font-weight: 500">{name}</div>{label(note)}</div>'
                f'<div style="font-size: 11px; color: {GREEN}; white-space: nowrap">{right}</div></div>')
    devices = card(dev(ball('calm', 40), '伊芙', '客厅', '在家') + dev(pendant(None, 36, GREEN), '挂坠', '电量 64% · 约 15 小时', '在身上'))
    pending = card(f'''<div style="display: flex; justify-content: space-between; align-items: center"><div style="font-size: 13px; font-weight: 600; color: {AMBER}">1 件等你确认</div>{chip('付款', AMBER)}</div>
<div style="font-size: 12.5px">明晚湖边那家酒店 · 大床房</div>{label('468 元 · 可免费取消到明天 12:00')}''', border=AMBER)
    today = card(label('今天') + row('10:00 产品周会', '日程', dot=CYAN) + row('回复了王总的邮件', '已办完', dot=GREEN, right_color=GREEN)
                 + row('路过药店提醒：买创可贴', '待提醒', dot=LILAC) + row('「周五前把报价发给李经理」', '随口记', dot=MUTED))
    ask = '<div style="display: flex; gap: 8px; align-items: center; background: #121825; border-radius: 22px; padding: 9px 14px; font-size: 12px; color: #8E9AAF">🎙 打字或按住说话，交给伊芙…</div>'
    return phone('早上好', devices + pending + today)


def confirm():
    head = (f'<div style="display: flex; flex-direction: column; align-items: center; gap: 2px">{ball("confirm", 50, AMBER)}'
            f'<div style="font-size: 15px; font-weight: 600">确认这笔付款</div>{label("伊芙替你订的，要你点头才会付")}</div>')
    detail = card(row('酒店', '湖边那家') + row('日期', '明晚 · 1 晚') + row('房型', '大床房') + row('付款', '尾号 6688 的卡')
                  + f'<div style="display: flex; justify-content: space-between; align-items: baseline; padding-top: 4px"><span style="font-size: 12px; color: {SUB}">金额</span><span style="font-family: JetBrains Mono, monospace; font-size: 22px; font-weight: 600">¥468</span></div>')
    safe = f'<div style="display: flex; gap: 6px; flex-wrap: wrap">{chip("明天 12:00 前可免费取消", GREEN)}{chip("超出单笔额度 300 元", AMBER)}</div>'
    fp = f'<div style="text-align: center">{label("在家按底座上的指纹 · 在外用手机指纹或面容", SUB)}</div>'
    btns = f'<div style="display: flex; gap: 8px">{button("算了", ghost=True)}{button("用指纹确认", AMBER)}</div>'
    return phone('待确认', head + detail + safe + fp + btns, back=True, tabs=False)


def log():
    items = [
        ('09:12', '订了明晚的酒店', '等你确认付款', AMBER, '待确认'),
        ('08:47', '回复王总：「周四下午可以」', '你说「确认」后发出', GREEN, '可撤回'),
        ('08:30', '把 10 点的会提前到 9:45', '对方已同意', GREEN, '可撤销'),
        ('08:02', '查了今天的天气和路况', '小事，直接办', CYAN, ''),
        ('07:00', '叫你起床，说了今天的 3 件事', '', CYAN, ''),
        ('昨天 22:15', '给妈妈的消息没有发出', '网络中断，已告诉你', PINK, '出错'),
    ]
    body = (f'<div style="display: flex; gap: 6px">{chip("全部", CYAN, True)}{chip("付款")}{chip("消息")}{chip("可撤销")}</div>'
            + card(''.join(row(t, tag and chip(tag, c) or '', sub=f'{when}{" · " + note if note else ""}', dot=c, right_color=c)
                           for when, t, note, c, tag in items), pad='4px 12px')
            + label('也可以直接问伊芙「你刚才做了什么」'))
    return phone('行动记录', body, active=1)


def limits():
    def slider(name, val, pct, note):
        return (f'<div style="display: flex; justify-content: space-between; font-size: 12.5px"><span>{name}</span><span style="font-family: JetBrains Mono, monospace">{val}</span></div>'
                f'<div style="height: 5px; border-radius: 3px; background: #2A3345; position: relative; margin: 6px 0 2px"><div style="width: {pct}%; height: 100%; border-radius: 3px; background: {CYAN}"></div>'
                f'<div style="position: absolute; left: calc({pct}% - 8px); top: -5px; width: 16px; height: 16px; border-radius: 8px; background: #fff"></div></div>{label(note)}')
    body = (card(slider('小事直接办', '≤ 100 元', 30, '低于这个金额的事不用问你（首版不自动付款，先搭好框架）'))
            + card(slider('单笔上限', '300 元', 45, '超过就算是小事也要确认'))
            + card(slider('每天上限', '1,000 元', 60, '今天已用 132 元'))
            + card(row('发信前先复述收件人', toggle(True)) + row('允许它主动提议', toggle(True), sub='比如「要不要帮你改签？」')
                   + row('家人能让它花钱', toggle(False)), pad='4px 12px')
            + card(f'<div style="font-size: 12px; color: {SUB}">付款、发信永远要你确认，这一条不能关。</div>', border='#3A3220', bg='#14120C'))
    return phone('委托规则', body, back=True, tabs=False)


def family():
    members = [('你', '主人', CYAN, '全部功能 · 声纹 3 月 2 日注册'), ('小林', '家人', GREEN, '基础查询、自己的日程'), ('妈妈', '家人', GREEN, '基础查询、自己的日程'),
               ('朵朵', '儿童', MUTED, '不注册声纹，按访客处理')]
    rows = ''.join(f'''<div style="display: flex; gap: 10px; align-items: center; padding: 7px 0; border-bottom: 1px solid {LINE}">
<div style="width: 32px; height: 32px; border-radius: 16px; background: #232B3B; display: flex; align-items: center; justify-content: center; font-size: 13px">{n[0]}</div>
<div style="flex: 1"><div style="font-size: 13px">{n} {chip(role, c)}</div>{label(note, size=10.5)}</div><span style="color: {MUTED}">›</span></div>''' for n, role, c, note in members)
    voice = card(f'''<div style="display: flex; justify-content: space-between; align-items: center"><div style="font-size: 13px; font-weight: 500">你的声纹</div>{chip('只存在设备里', GREEN)}</div>
{label('只用来分辨谁在说话，不能当付款密码')}
<div style="display: flex; gap: 8px; margin-top: 4px">{button('重新注册', ghost=True)}{button('删除', ghost=True)}</div>''')
    visitor = card(row('访客能问的', '天气、时间、公共信息') + row('访客能让它办事', toggle(False)), pad='4px 12px')
    return phone('家人与声纹', card(rows + f'<div style="font-size: 12px; color: {CYAN}; padding-top: 7px">＋ 邀请家人</div>', pad='4px 12px') + voice + visitor, active=2)


def privacy():
    body = (card(f'''<div style="display: flex; gap: 10px; align-items: center">{ball('mute', 50, RED)}<div><div style="font-size: 13px; font-weight: 500">硬件静音</div>{label('拨底座背面的开关：麦克风电路断开，App 里关不掉也打不开')}</div></div>''')
            + card(row('摄像头画面', '只在设备里识别', sub='不上传、不保存', right_color=GREEN)
                   + row('唤醒前的声音', '不离开设备', right_color=GREEN)
                   + row('原始录音保留', '24 小时', sub='可改成「不保留」')
                   + row('用于模型训练', toggle(False)), pad='4px 12px')
            + card(label('已连接的服务', SUB, 12) + row('日历', '断开', right_color=PINK) + row('邮箱', '断开', right_color=PINK)
                   + f'<div style="font-size: 11px; color: {MUTED}">每个服务的授权都放在你自己的隔离环境里</div>', pad='8px 12px')
            + f'<div style="display: flex; gap: 8px">{button("导出数据", ghost=True)}{button("删除全部记忆", ghost=True)}</div>')
    return phone('隐私', body, back=True, tabs=False)


def usage():
    bars = [18, 26, 14, 32, 41, 22, 12]
    days = '一二三四五六日'
    chart = ''.join(f'<div style="flex: 1; display: flex; flex-direction: column; align-items: center; gap: 4px"><div style="width: 18px; height: {h * 1.6:.0f}px; border-radius: 5px; background: {CYAN if i == 4 else "#2F5C68"}"></div>'
                    f'<span style="font-size: 10px; color: {MUTED}">{days[i]}</span></div>' for i, h in enumerate(bars))
    body = (card(f'''{label('本月 AI 费用')}<div style="display: flex; align-items: baseline; gap: 8px"><span style="font-family: JetBrains Mono, monospace; font-size: 30px; font-weight: 600">¥38.40</span>{label('上限 ¥80')}</div>
<div style="height: 6px; border-radius: 3px; background: #2A3345"><div style="width: 48%; height: 100%; border-radius: 3px; background: {CYAN}"></div></div>
<div style="display: flex; align-items: flex-end; gap: 4px; height: 84px; margin-top: 8px">{chart}</div>''')
            + card(row('聊天和问答', '¥12.10') + row('查信息、比价', '¥17.60', sub='订酒店那次花了 ¥2.30') + row('语音识别与合成', '¥8.70'), pad='4px 12px')
            + card(row('计费方式', '自带密钥', sub='费用直接付给模型服务商，伊芙不加价') + row('快到上限时提醒我', toggle(True)), pad='4px 12px'))
    return phone('用量与费用', body, back=True, tabs=False)


def device():
    styles = ''.join(f'<div style="flex: 1; text-align: center; font-size: 11px; padding: 6px 0; border-radius: 9px; {("background: " + CYAN + "; color: #0B0E14; font-weight: 600") if i == 1 else "border: 1px solid #3A4252; color: " + SUB}">{n}</div>'
                     for i, n in enumerate(('安静', '自然', '活泼')))
    body = (card(f'''<div style="display: flex; gap: 12px; align-items: center">{ball('happy', 64)}<div style="flex: 1"><div style="font-size: 14px; font-weight: 600">伊芙</div>{label('固件 1.0.3 · 已是最新')}{label('客厅 · Wi-Fi 信号好')}</div></div>''')
            + card(label('性格', SUB, 12) + f'<div style="display: flex; gap: 6px">{styles}</div>' + label('只改表情和话量，安全提示不受影响'))
            + card(row('App 里的形象', '小熊皮套 ›', sub='毛绒头套，只在 App 里；实体不带'), pad='2px 12px')
            + card(row('待机', '没设图片时呼吸光') + row('睡前模式', '23:00 自动'), pad='4px 12px')
            + card(f'''<div style="display: flex; gap: 12px; align-items: center">{pendant('charging', 48)}<div style="flex: 1"><div style="font-size: 13px; font-weight: 500">挂坠</div>{label('在底座上充电 · 64%')}</div><span style="color: {MUTED}">›</span></div>'''
                   + row('震动提醒', '只在要确认时') + row('忘带提醒', toggle(True)), pad='8px 12px'))
    return phone('设备', body, active=3)


NOTES_DAILY = [
    ('首页', '两个身体的状态一眼看到；待确认的事永远排在最上面，用琥珀色框出来，和设备上的确认颜色一致。'),
    ('待确认', '复述关键信息、标出能不能撤销、超了哪条额度。付款只能用指纹：在家按底座，在外面用手机。'),
    ('行动记录', '它做过的每件事都在这里，能撤销的标出来；出错的事用粉色，和设备上的出错颜色一致。'),
    ('委托规则', '小事额度、单笔和每天上限都由你定。「付款、发信必须确认」是唯一不能关掉的开关。'),
]
NOTES_MANAGE = [
    ('家人与声纹', '主人、家人、儿童三档权限；声纹只存在设备里，随时重新注册或删除。'),
    ('隐私', '硬件静音在 App 里关不掉也打不开；摄像头只在本地识别；每个已连接的服务都能一键断开。'),
    ('用量与费用', 'AI 费用按实际调用透明显示，首版用你自己的密钥，伊芙不加价；能设月度上限。'),
    ('设备', '性格只调表情和话量，安全提示不受影响；挂坠的电量、震动和忘带提醒也在这里。'),
]


def build_page(num, title, desc, screens, notes, html_title, name):
    cols = ''.join(f'''<div style="display: flex; flex-direction: column; align-items: center; gap: 12px">{s}
<div style="width: 290px"><div style="font-size: 15px; font-weight: 600">{t}</div><div style="font-size: 12.5px; line-height: 1.55; color: {SUB}; margin-top: 3px">{d}</div></div></div>'''
                   for s, (t, d) in zip(screens, notes))
    body = (SHELL.format(gap=14)
            + f'<svg aria-hidden="true" width="0" height="0" style="position: absolute"><defs>{glow_defs()}\n{EXTRA_DEFS}</defs></svg>\n'
            + header(num, title, desc, 600)
            + f'<div style="display: flex; justify-content: space-between">{cols}</div>\n</div>\n')
    (ROOT / 'static-html' / f'{name}.html').write_text(page(html_title, body), encoding='utf-8')
    build_dc([name])


if __name__ == '__main__':
    build_page('11 · 手机 App', '你和伊芙之间的「账本」', '设备负责说话和执行，App 负责把它做过的事、要你点头的事、你给它的权限都摆清楚。',
               [home(), confirm(), log(), limits()], NOTES_DAILY, 'App · 日常', 'P11-AppDaily')
    build_page('11b · 手机 App', '权限、隐私和花费，都由你定', '家人、声纹、隐私规则、AI 费用、设备设置。每一项都能看清楚、改得了、删得掉。',
               [family(), privacy(), usage(), device()], NOTES_MANAGE, 'App · 管理', 'P11b-AppManage')
