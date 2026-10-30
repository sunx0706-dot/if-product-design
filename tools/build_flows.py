"""生成关键交互流程两页：P10-FlowsSetup（开机引导、声纹注册）、P10b-FlowsDaily（付款发信确认、两款设备交接）。

用法：python3 tools/build_flows.py
每一步：(图标, 标题, 它说的话, 说明)。图标写法：
  ('ball', 表情名, 碗沿灯颜色或 None)   ('pendant', 小图案名或 None, 灯圈颜色或 None)   ('phone', 手机上显示的字)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_dc import main as build_dc  # noqa: E402
from build_faces import SHELL, header, page  # noqa: E402
from glow_faces import defs as glow_defs, face_svg  # noqa: E402
from mini_faces import svg_paths  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
CYAN, LILAC, GREEN, AMBER, RED = '#56DEFF', '#A78BFA', '#34D399', '#FFC233', '#FF4D4D'

EXTRA_DEFS = '''<radialGradient id="fpw" cx="40%" cy="32%" r="80%"><stop offset="0" stop-color="#FBF8F3"></stop><stop offset=".7" stop-color="#E6E0D6"></stop><stop offset="1" stop-color="#BDB6AB"></stop></radialGradient>
<radialGradient id="fpd" cx="38%" cy="30%" r="75%"><stop offset="0" stop-color="#2E3440"></stop><stop offset=".5" stop-color="#0C0E13"></stop><stop offset="1" stop-color="#020304"></stop></radialGradient>
<filter id="fg" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2.5"></feGaussianBlur></filter>
'''

SETUP = {
    'title': '开机引导',
    'desc': '第一次插电到说出第一句话，大约 5 分钟。每一步都有声音和表情反馈，不需要看说明书。',
    'steps': [
        (('ball', None, None), '插上电', '（底部缝里的光慢慢呼吸）', '球是黑的，像在睡觉'),
        (('ball', 'calm', CYAN), '睁眼', '「你好，我是 IF。」', '眼睛慢慢睁开，转向说话的方向'),
        (('phone', '靠近配对'), '打开 App', '「把手机靠近我一点。」', '配对联网一步完成；登录、付款、授权账号'),
        (('ball', 'mute', RED), '先认识静音', '「拨一下底座背面的开关试试。」', '整颗球变红：麦克风断电了，它听不见'),
        (('ball', 'happy', None), '声纹注册', '「让我记住你的声音。」', '见下面的声纹流程，可以跳过以后再做'),
        (('pendant', 'calm', CYAN), '放上挂坠', '「这是我出门的身体。」', '挂坠放进槽里自动配对，圆顶睁眼'),
        (('ball', 'joy', None), '第一件事', '「明早 7 点叫我。」→「好，记住了。」', '完成一个真实的小任务，引导结束'),
    ],
    'fallback': '没有手机也能先用：语音问天气、设闹钟这类不需要账号的功能可以直接用，联网和账号之后再补。配对失败时说「重新配对」，或长按挂坠圆顶 10 秒恢复出厂。',
}

VOICE = {
    'title': '声纹注册',
    'desc': '一分钟以内。声纹只存在设备里，只用来分辨「谁在说话」，不能当付款密码。',
    'steps': [
        (('ball', 'calm', CYAN), '先说清楚用途', '「声纹只存在我这里，随时能删。」', '你说一声「好」才开始'),
        (('ball', 'curious', CYAN), '跟读三句', '「请跟我读：今天天气不错。」', '眼睛看着你，碗沿灯随你的声音亮起'),
        (('ball', 'look_left', CYAN), '换个位置', '「走远一点，再说一句。」', '记住你在不同距离、方向的声音'),
        (('ball', 'happy', None), '记住了', '「以后我一听就知道是你。」', '选择身份：主人 / 家人'),
        (('ball', 'calm', None), '家里其他人', '「要不要也介绍一下家人？」', '家人只能用基础功能；儿童不注册，按访客处理'),
    ],
    'fallback': '感冒、戴口罩认不出来时：短按一下再说，或者在手机上确认；它不会硬猜。对 IF 说「删掉我的声纹」或「重新记一次」就行，App 设置里也能看到。',
}

CONFIRM = {
    'title': '付款、发信要你确认',
    'desc': '小事直接办；付款、发信一律等你点头。确认的样子和颜色在所有场景都一样，不会被表情风格改掉。',
    'steps': [
        (('ball', 'calm', CYAN), '你提出', '「帮我订明晚那家酒店。」', '碗沿青色：在听'),
        (('ball', 'puzzled', LILAC), '它去办', '「好的，我去查。」', '碗沿紫色流动：在想；慢任务放后台'),
        (('ball', 'calm', None), '先报价', '「两个房型，398 和 468，要哪个？」', '复杂任务开始前先说要花多少钱'),
        (('ball', 'confirm', AMBER), '复述关键信息', '「明晚，湖边那家，468 元，用尾号 6688 的卡付，确认吗？」', '琥珀双圈固定样子；挂坠短震一下'),
        (('phone', '指纹'), '你确认', '发信：说一声「确认」 · 付款：指纹或面容', '在家按底座指纹；在外面锁屏上面容确认'),
        (('ball', 'happy', GREEN), '办完了', '「订好了，可以免费取消到明天中午。」', '记进行动记录；能撤销的操作会标出来'),
    ],
    'fallback': '没确认就一直停在「待确认」，绝不自动执行；你说「算了」就取消。静音或关机时付款、发信也停在待确认，解除后再问你。超过你设的额度，哪怕是小事也要确认。',
}

RELAY = {
    'title': '两款设备交接',
    'desc': '同一个代理，在两个身体之间接力。拿起挂坠就带着最新状态出门，放回去就把外面的事交还给家里。',
    'steps': [
        (('pendant', 'calm', CYAN), '出门拿起挂坠', '「今天有 3 件事，第一件 10 点开会。」', '圆顶睁眼，耳机里播一句简报'),
        (('ball', 'happy', None), '球送你', '「路上小心。」', '球转向门口，眼睛弯起来'),
        (('pendant', None, CYAN), '路上随口记', '「提醒我买创可贴。」', '变成待办；路过药店时提醒'),
        (('pendant', None, AMBER), '外面要你确认', '（挂坠短震一下）', '耳机里说明，锁屏上面容确认；没戴耳机只给简短提示'),
        (('pendant', 'charging', None), '回家放回槽里', '（圆顶显示充电电池）', '开始充电，同步外面的事'),
        (('ball', 'calm', CYAN), '球接着办', '「出门这段时间办完 3 件，还有 1 件等你确认。」', '待确认的选项在球上一项项说'),
    ],
    'fallback': '挂坠没放回去也能交接：回到家进了 IF 的蓝牙范围就自动同步。断网时随口记先存在挂坠里，联网后补上。手机离开、挂坠还在家：提醒你忘带了。',
}


def icon(spec, size=96):
    kind = spec[0]
    if kind == 'ball':
        _, face, rim = spec
        extra = f'<path d="M-41 8.75H41" stroke="{rim}" stroke-width="3.2"></path>' if rim else ''
        if face is None:
            glow = '<ellipse cx="0" cy="44" rx="26" ry="5" fill="#56DEFF" opacity=".5" filter="url(#gg)"></ellipse>'
            return (f'<svg viewBox="-48 -48 96 96" width="{size}" height="{size}" role="img" aria-label="球体未亮，底部呼吸光">'
                    f'<use href="#gb"></use><use href="#gbase"></use>{glow}</svg>')
        return face_svg(face, size, face, extra=extra)
    if kind == 'pendant':
        _, face, ring = spec
        eyes = svg_paths(face, 0, 0, 26, 'fg') if face else ''
        ring_svg = (f'<circle r="28" fill="none" stroke="{ring}" stroke-width="3" opacity=".6" filter="url(#fg)"></circle>'
                    f'<circle r="28" fill="none" stroke="{ring}" stroke-width="2.4"></circle>') if ring else ''
        buzz = ''
        if ring == AMBER:
            buzz = ''.join(f'<path d="M{s * 44} -10q{s * 5} 10 0 20" stroke="{AMBER}" stroke-width="2" fill="none"></path>' for s in (-1, 1))
        return (f'<svg viewBox="-48 -48 96 96" width="{size}" height="{size}" role="img" aria-label="挂坠">'
                f'<circle r="36" fill="url(#fpw)"></circle>{ring_svg}<circle r="26" fill="url(#fpd)"></circle>{eyes}{buzz}</svg>')
    if kind == 'phone':
        return (f'<svg viewBox="-48 -48 96 96" width="{size}" height="{size}" role="img" aria-label="手机：{spec[1]}">'
                f'<rect x="-22" y="-40" width="44" height="80" rx="9" fill="#1A2030" stroke="#46546E" stroke-width="1.5"></rect>'
                f'<rect x="-8" y="-36" width="16" height="3" rx="1.5" fill="#46546E"></rect>'
                f'<text x="0" y="4" text-anchor="middle" font-size="9" fill="#EEF1F6" font-family="Noto Sans SC, system-ui, sans-serif">{spec[1]}</text></svg>')
    raise ValueError(kind)


ARROW = '<svg aria-hidden="true" viewBox="0 0 14 16" width="14" height="16" style="flex: 0 0 14px; margin-top: 42px"><path d="M2 2l9 6-9 6" fill="none" stroke="#46546E" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"></path></svg>'


def flow(f):
    steps = []
    for i, (ic, title, say, note) in enumerate(f['steps']):
        steps.append(f'''<div style="flex: 1 1 0; min-width: 0; display: flex; flex-direction: column; align-items: center; gap: 6px; text-align: center">
{icon(ic)}
<div style="font-family: 'JetBrains Mono', monospace; font-size: 11px; color: #56DEFF">{i + 1:02d}</div>
<div style="font-size: 15px; font-weight: 500">{title}</div>
<div style="font-size: 13px; line-height: 1.5; color: #EEF1F6">{say}</div>
<div style="font-size: 12px; line-height: 1.5; color: #8E9AAF">{note}</div>
</div>''')
    return f'''<div style="background: #10141C; border-radius: 16px; padding: 18px 22px 16px; display: flex; flex-direction: column; gap: 12px; flex: 1 1 0; min-height: 0">
<div style="display: flex; align-items: baseline; gap: 18px"><div style="font-size: 20px; font-weight: 600">{f['title']}</div><div style="font-size: 14px; color: #B7C1D1">{f['desc']}</div></div>
<div style="display: flex; align-items: flex-start; gap: 6px">{('\n' + ARROW + '\n').join(steps)}</div>
<div style="margin-top: auto; padding-top: 10px; border-top: 1px solid #1E2636; font-size: 13px; line-height: 1.6; color: #B7C1D1"><b style="color: #FFD27A; font-weight: 500">出岔子时</b>　{f['fallback']}</div>
</div>'''


def build_page(num, title, desc, flows, html_title, name):
    body = (SHELL.format(gap=18)
            + f'<svg aria-hidden="true" width="0" height="0" style="position: absolute"><defs>{glow_defs()}\n{EXTRA_DEFS}</defs></svg>\n'
            + header(num, title, desc, 560)
            + '\n'.join(flow(f) for f in flows) + '\n</div>\n')
    (ROOT / 'static-html' / f'{name}.html').write_text(page(html_title, body), encoding='utf-8')
    build_dc([name])


if __name__ == '__main__':
    build_page('10 · 关键流程', '第一次见面', '从插上电到它记住你的声音。每一步都说清楚它在做什么、你要做什么。',
               [SETUP, VOICE], '第一次见面', 'P10-FlowsSetup')
    build_page('10b · 关键流程', '每天怎么用', '最需要信任的两个时刻：它替你花钱的时候，和它在两个身体之间交接的时候。',
               [CONFIRM, RELAY], '每天怎么用', 'P10b-FlowsDaily')
