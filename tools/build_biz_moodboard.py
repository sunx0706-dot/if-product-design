"""商业部分开工前的参考板（工作页，给用户先选方向用）：
X9a-BizStyles：三种页面风格样张（发布会 / 杂志 / 数据）
X9b-Competitors：竞品定位图 + 价格
X9c-Market：市场数字 + 前人踩过的坑

素材来自 2026 年 10 月的网络搜索，数字为第三方估算，正式用之前要再核实（来源见页面底部）。
用法：python3 tools/build_biz_moodboard.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_dc import main as build_dc  # noqa: E402
from build_faces import SHELL, header, page  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
IMG = '../assets/hero'
SERIF = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@300;500;700&amp;display=swap">'
MONO = "font-family: 'JetBrains Mono', monospace"
SUB, MUTED = '#A1A9B6', '#6E7787'


def mini(inner, scale=0.28):
    """把一张 1600×900 的样张缩小放进参考板。"""
    w, h = 1600 * scale, 900 * scale
    return (f'<div style="width: {w:.0f}px; height: {h:.0f}px; border-radius: 10px; overflow: hidden; box-shadow: 0 20px 50px rgba(0,0,0,.55), 0 0 0 1px rgba(255,255,255,.08)">'
            f'<div style="width: 1600px; height: 900px; transform: scale({scale}); transform-origin: 0 0">{inner}</div></div>')


def style_keynote():
    return f'''<div style="width: 1600px; height: 900px; position: relative; background: radial-gradient(ellipse 45% 70% at 72% 50%, #262B33, #000 70%); color: #F5F5F7; font-family: 'Noto Sans SC', sans-serif">
<img src="{IMG}/front.png" alt="" style="position: absolute; left: 900px; top: 140px; width: 560px">
<div style="position: absolute; left: 130px; top: 230px">
<div style="{MONO}; font-size: 20px; letter-spacing: .3em; color: #7FE8FF">市场</div>
<div style="font-size: 190px; font-weight: 200; line-height: 1; margin-top: 30px; letter-spacing: -.02em">1.54 亿</div>
<div style="font-size: 34px; font-weight: 300; color: #A1A9B6; margin-top: 30px; line-height: 1.6">2025 年全球卖出的智能音箱和屏。<br>它们都还只会回答问题。</div></div></div>'''


def style_editorial():
    return f'''<div style="width: 1600px; height: 900px; position: relative; background: #EFEBE4; color: #1D1D1F; font-family: 'Noto Serif SC', serif">
<div style="position: absolute; left: 110px; top: 90px; right: 110px; display: flex; justify-content: space-between; font-family: 'Noto Sans SC', sans-serif; font-size: 18px; letter-spacing: .25em; color: #8A847A"><span>IF · 伊芙</span><span>商业模式</span><span>07</span></div>
<div style="position: absolute; left: 110px; top: 130px; right: 110px; height: 1px; background: #CFC8BC"></div>
<div style="position: absolute; left: 110px; top: 210px; width: 760px; font-size: 88px; font-weight: 500; line-height: 1.2">硬件卖一次，<br>她每天都在干活。</div>
<div style="position: absolute; left: 110px; top: 560px; width: 780px; display: grid; grid-template-columns: repeat(3, 1fr); gap: 40px; font-family: 'Noto Sans SC', sans-serif">
{''.join(f'<div><div style="font-size: 54px; font-weight: 300; font-family: Noto Serif SC, serif">{n}</div><div style="font-size: 20px; color: #6B655C; margin-top: 10px; line-height: 1.6">{t}</div></div>' for n, t in (("一次", "硬件销售"), ("按用量", "AI 充值，不订阅"), ("每季", "底座套和挂坠圈")))}</div>
<div style="position: absolute; right: 80px; top: 170px; width: 600px; height: 620px; border-radius: 300px 300px 24px 24px; background: linear-gradient(180deg, #DCD5CA, #E9E4DC)"></div>
<img src="{IMG}/front.png" alt="" style="position: absolute; right: 110px; top: 250px; width: 540px; filter: drop-shadow(0 40px 40px rgba(60,40,20,.25))"></div>'''


def style_data():
    bars = [(2025, 1.43), (2026, 1.64), (2027, 1.88), (2028, 2.16), (2029, 2.48), (2030, 2.86)]
    cols = ''.join(f'''<div style="flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: flex-end; gap: 14px">
<div style="font-size: 22px; color: {"#F5F5F7" if y == 2030 else "#6E7787"}; {MONO}">{v:.2f}</div>
<div style="width: 70px; height: {v * 150:.0f}px; border-radius: 10px 10px 0 0; background: {"linear-gradient(180deg, #7FE8FF, #2A6F86)" if y == 2030 else "linear-gradient(180deg, #2C3440, #1A1F27)"}; {"box-shadow: 0 0 60px rgba(127,232,255,.35)" if y == 2030 else ""}"></div>
<div style="font-size: 20px; color: #6E7787; {MONO}">{y}</div></div>''' for y, v in bars)
    kpis = ''.join(f'<div style="padding: 26px 30px; border-radius: 20px; background: rgba(255,255,255,.04); border: 1px solid rgba(255,255,255,.08)"><div style="font-size: 18px; color: #6E7787">{k}</div><div style="font-size: 48px; font-weight: 300; margin-top: 8px; {MONO}">{v}</div></div>'
                   for k, v in (('年复合增长', '14.7%'), ('2030 规模', '$2.86B')))
    grid = 'background-image: linear-gradient(rgba(255,255,255,.035) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,.035) 1px, transparent 1px); background-size: 80px 80px'
    return f'''<div style="width: 1600px; height: 900px; position: relative; background: #07090C; {grid}; color: #F5F5F7; font-family: 'Noto Sans SC', sans-serif; padding: 100px 120px; box-sizing: border-box">
<div style="{MONO}; font-size: 20px; letter-spacing: .3em; color: #7FE8FF">陪伴机器人市场 · 十亿美元</div>
<div style="font-size: 64px; font-weight: 300; margin-top: 22px">五年翻一倍。</div>
<div style="display: flex; gap: 60px; margin-top: 60px; height: 520px">
<div style="flex: 1; display: flex; gap: 20px; align-items: flex-end; padding-bottom: 30px; border-bottom: 1px solid #222832">{cols}</div>
<div style="width: 360px; display: flex; flex-direction: column; gap: 22px; justify-content: flex-end; padding-bottom: 30px">{kpis}</div></div></div>'''


def x9a():
    styles = [
        (style_keynote(), 'A · 发布会', '纯黑舞台、一个巨大的数字、一张产品图。每页只说一件事，和现在的封面、主视觉最统一。',
         '适合：路演现场大屏；数字少而硬的时候。'),
        (style_editorial(), 'B · 杂志', '暖白纸色、衬线大标题、照片感的产品图。商业部分换成浅色，和前面的产品部分拉开节奏。',
         '适合：发给投资人自己读的 PDF；显得更「消费品牌」。'),
        (style_data(), 'C · 数据', '深色网格、发光的柱子和关键数字卡片。信息密度最高，图表最清楚。',
         '适合：市场规模、财务预测、用户数据多的页面。'),
    ]
    cols = ''.join(f'''<div style="display: flex; flex-direction: column; gap: 18px">{mini(s)}
<div><div style="font-size: 20px; color: #F5F5F7">{t}</div><div style="font-size: 14px; font-weight: 300; line-height: 1.75; color: {SUB}; margin-top: 8px">{d}</div>
<div style="font-size: 13px; font-weight: 300; line-height: 1.7; color: {MUTED}; margin-top: 6px">{u}</div></div></div>''' for s, t, d, u in styles)
    body = (SHELL.format(gap=40) + SERIF
            + header('参考 · 商业页风格', '三种方向，选一个', '同一组内容用三种风格各做了一张样张。也可以混用：大部分用 A，数据多的页面用 C。', 560)
            + f'<div style="flex: 1; display: flex; justify-content: space-between; align-items: center; padding-bottom: 30px">{cols}</div>\n'
            + f'<div style="font-size: 12px; color: {MUTED}">样张里的市场数字为第三方估算，仅示意排版。</div>\n</div>\n')
    return page('商业页风格', body)


# 竞品：名称、形态、价格、状态、x（0 在家 → 1 随身）、y（0 陪伴 → 1 能办事）、颜色
COMPETITORS = [
    ('Amazon Echo + Alexa+', '智能音箱', '音箱 $50 起 · Alexa+ $19.99/月（Prime 免费）', '在售', .08, .62, '#8E9AAF'),
    ('OpenAI × Jony Ive', '无屏设备', '传闻 $200–300', '预计 2026 下半年–2027', .55, .9, '#8E9AAF'),
    ('Loona', '桌面宠物机器人', '$219–499', '在售', .12, .18, '#8E9AAF'),
    ('Looi', '桌面机器人（用手机当脸）', '$179', '在售', .2, .3, '#8E9AAF'),
    ('Emo', '桌面宠物机器人', '$279–450', '在售', .06, .1, '#8E9AAF'),
    ('Friend', '陪伴吊坠', '$129', '在售，口碑两极', .9, .08, '#8E9AAF'),
    ('Nirva', '吊坠', '$249', '2026 年底发货', .84, .4, '#8E9AAF'),
    ('Humane AI Pin', '胸针', '$699 + $24/月', '已停产，资产卖给 HP', .95, .72, '#FF4D4D'),
    ('Rabbit R1', '掌上设备', '$199', '10 万预订 → 约 5 千活跃', .72, .62, '#FF4D4D'),
    ('Fuzozo 芙崽', '毛绒 AI 玩具（国内）', '¥ 数百元', '双十一约 10 万台', .45, .05, '#8E9AAF'),
]


def x9b():
    W, H = 640, 560
    dots = ''
    for n, _, _, _, x, y, c in COMPETITORS:
        px, py = 40 + x * (W - 80), H - 40 - y * (H - 80)
        dots += (f'<div style="position: absolute; left: {px:.0f}px; top: {py:.0f}px; transform: translate(-50%, -50%); display: flex; align-items: center; gap: 8px; white-space: nowrap">'
                 f'<span style="width: 10px; height: 10px; border-radius: 5px; background: {c}"></span><span style="font-size: 13px; color: {"#FF8A8A" if c == "#FF4D4D" else SUB}">{n}</span></div>')
    # 伊芙横跨两端：家里的球 + 随身挂坠，同一个能办事的代理
    me = f'''<div style="position: absolute; left: {40 + .1 * (W - 80):.0f}px; width: {.8 * (W - 80):.0f}px; top: {H - 40 - .82 * (H - 80) - 22:.0f}px; height: 44px; border-radius: 22px; background: linear-gradient(90deg, rgba(127,232,255,.28), rgba(127,232,255,.12) 50%, rgba(127,232,255,.28)); border: 1px solid rgba(127,232,255,.6); display: flex; align-items: center; justify-content: space-between; padding: 0 16px; box-sizing: border-box; box-shadow: 0 0 40px rgba(127,232,255,.2)">
<span style="font-size: 13px; color: #7FE8FF">● 家里的球</span><span style="font-size: 15px; font-weight: 500; color: #F5F5F7">伊芙 IF · 同一个代理</span><span style="font-size: 13px; color: #7FE8FF">随身挂坠 ●</span></div>'''
    plot = f'''<div style="position: relative; width: {W}px; height: {H}px; border-radius: 20px; background: #0F1319; border: 1px solid #1E2430">
<div style="position: absolute; left: 40px; right: 40px; top: {H / 2}px; height: 1px; background: #232A36"></div>
<div style="position: absolute; top: 40px; bottom: 40px; left: {W / 2}px; width: 1px; background: #232A36"></div>
<div style="position: absolute; left: 16px; bottom: 12px; font-size: 12px; color: {MUTED}">← 在家</div><div style="position: absolute; right: 16px; bottom: 12px; font-size: 12px; color: {MUTED}">随身 →</div>
<div style="position: absolute; left: {W / 2 + 8}px; top: 12px; font-size: 12px; color: {MUTED}">↑ 能替你办事</div><div style="position: absolute; left: {W / 2 + 8}px; bottom: 12px; font-size: 12px; color: {MUTED}">↓ 陪伴、卖萌</div>
{dots}{me}</div>'''
    rows = ''.join(f'''<div style="display: grid; grid-template-columns: 170px 1fr 150px; gap: 14px; padding: 9px 0; border-bottom: 1px solid #1A2029; font-size: 13px">
<div style="color: {"#FF8A8A" if c == "#FF4D4D" else "#F5F5F7"}">{n}<div style="font-size: 11.5px; color: {MUTED}; margin-top: 2px">{f}</div></div>
<div style="color: {SUB}">{p}</div><div style="color: {MUTED}; font-size: 12px">{s}</div></div>''' for n, f, p, s, _, _, c in COMPETITORS)
    body = (SHELL.format(gap=30)
            + header('参考 · 竞品', '大家都只占了一个角', '桌面机器人会卖萌但办不了事；吊坠随身但多是记录和陪聊；音箱能办事但离不开家。没人同时占住「在家」和「随身」。', 640)
            + f'<div style="display: flex; gap: 48px; align-items: flex-start">{plot}<div style="flex: 1">'
            + f'<div style="display: grid; grid-template-columns: 170px 1fr 150px; gap: 14px; font-size: 12px; color: {MUTED}; padding-bottom: 6px; border-bottom: 1px solid #232A36"><div>产品</div><div>价格</div><div>现状</div></div>{rows}</div></div>\n'
            + f'<div style="margin-top: auto; font-size: 11.5px; color: {MUTED}">价格和现状来自 2026 年 10 月网络公开报道，各来源有出入；红色为已失败或用户大量流失。位置为主观判断。</div>\n</div>\n')
    return page('竞品', body)


def x9c():
    nums = [('1.54 亿台', '2025 年全球智能音箱和屏出货', 'TechInsights：到 2030 年约 1.83 亿台'),
            ('$150–166 亿', '2025 年智能音箱市场规模', 'Mordor / Straits 等估算，口径不一'),
            ('$14 → 29 亿', '陪伴机器人 2025 → 2030', '年复合约 14.7%'),
            ('¥383 亿+', '2026 年中国 AI 玩具销售（预测）', '企业新闻稿引用，需核实')]
    cards = ''.join(f'''<div style="padding: 26px 26px 24px; border-radius: 20px; background: linear-gradient(160deg, rgba(255,255,255,.06), rgba(255,255,255,.02)); border: 1px solid rgba(255,255,255,.07)">
<div style="font-size: 38px; font-weight: 300; letter-spacing: -.01em">{n}</div><div style="font-size: 15px; color: #F5F5F7; margin-top: 10px">{t}</div><div style="font-size: 12.5px; color: {MUTED}; margin-top: 6px">{s}</div></div>''' for n, t, s in nums)
    lessons = [('Humane AI Pin', '$699 + 每月 $24，功能不如宣传；退货一度多于购买，最后以约 1.16 亿美元把资产卖给 HP（融了约 2.3 亿）。', '不要又贵又订阅；演示必须是真的。'),
               ('Rabbit R1', '10 万台预订，几个月后只剩约 5 千人在用；能做的事手机都能做，还更慢。', '要有手机替代不了的理由：伊芙是「家里的身体」。'),
               ('Friend 吊坠', '随身陪聊，话题度高但口碑两极，隐私争议大。', '随身设备要说清楚什么时候在听；伊芙有硬件静音、灯圈提示。'),
               ('Alexa+', '亚马逊把音箱升级成能办事的代理，按月 $19.99 收费（Prime 会员免费）。', '「能办事的家庭代理」被巨头验证了需求，也说明要差异化。')]
    les = ''.join(f'''<div style="display: grid; grid-template-columns: 150px 1fr 330px; gap: 24px; padding: 16px 0; border-bottom: 1px solid #1A2029">
<div style="font-size: 16px; color: #F5F5F7">{n}</div><div style="font-size: 13.5px; font-weight: 300; line-height: 1.7; color: {SUB}">{d}</div>
<div style="font-size: 13.5px; line-height: 1.7; color: #7FE8FF">→ {l}</div></div>''' for n, d, l in lessons)
    src = ('来源：TechInsights 智能音箱出货预测；Mordor Intelligence、Straits Research 市场规模；GII 陪伴机器人报告；WARC、企业新闻稿（中国 AI 玩具）；'
           'Tom\'s Guide、TechRadar、Fast Company（Humane / Rabbit）；各产品官网与 2026 年 AI 硬件汇总文章。')
    body = (SHELL.format(gap=28)
            + header('参考 · 市场与教训', '需求是真的，坑也是真的', '能办事的家庭 AI 已被巨头验证；随身 AI 设备死过一批。我们的故事可以从这两件事讲起。', 600)
            + f'<div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 18px">{cards}</div>\n'
            + f'<div><div style="display: grid; grid-template-columns: 150px 1fr 330px; gap: 24px; font-size: 12px; color: {MUTED}; padding-bottom: 6px; border-bottom: 1px solid #232A36"><div>前人</div><div>发生了什么</div><div>对伊芙的启示</div></div>{les}</div>\n'
            + f'<div style="margin-top: auto; font-size: 11px; line-height: 1.6; color: {MUTED}">{src}</div>\n</div>\n')
    return page('市场与教训', body)


def main():
    out = ROOT / 'static-html'
    (out / 'X9a-BizStyles.html').write_text(x9a(), encoding='utf-8')
    (out / 'X9b-Competitors.html').write_text(x9b(), encoding='utf-8')
    (out / 'X9c-Market.html').write_text(x9c(), encoding='utf-8')
    build_dc(['X9a-BizStyles', 'X9b-Competitors', 'X9c-Market'])


if __name__ == '__main__':
    main()
