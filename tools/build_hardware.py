"""硬件方案与成本两页：
P12-Hardware：用 ESP32 能不能做？芯片怎么分工（样机 / 量产）
P12b-Cost：物料清单估算 + 售价推导

数字均为 1 万台量级的粗估（美元），要以供应商报价为准。
用法：python3 tools/build_hardware.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_dc import main as build_dc  # noqa: E402
from build_faces import CARD_BG, SHELL, header, page  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
CYAN, GREEN, AMBER, RED = '#56DEFF', '#34D399', '#FFC233', '#FF8A8A'
SUB, MUTED = '#A1A9B6', '#6E7787'
MONO = "font-family: 'JetBrains Mono', monospace"


def card(inner, pad='22px 24px', extra=''):
    return f'<div style="{CARD_BG}; border-radius: 22px; padding: {pad}; {extra}">{inner}</div>'


def chip(name, role, color=CYAN):
    return (f'<div style="padding: 12px 14px; border-radius: 14px; background: rgba(255,255,255,.04); box-shadow: inset 0 0 0 1px {color}55">'
            f'<div style="{MONO}; font-size: 15px; color: {color}">{name}</div><div style="font-size: 12.5px; color: {SUB}; margin-top: 4px; line-height: 1.5">{role}</div></div>')


def p12():
    verdict = card(f'''<div style="font-size: 13px; letter-spacing: .2em; color: {CYAN}">结论</div>
<div style="font-size: 26px; font-weight: 300; line-height: 1.45; margin-top: 12px">家庭版可以用 ESP32 做，<br>挂坠不建议。</div>
<div style="font-size: 13.5px; font-weight: 300; line-height: 1.85; color: {SUB}; margin-top: 16px">
很火的开源项目「小智 AI」就是 ESP32-S3 + 麦克风 + 喇叭 + 云端大模型，正好是我们「说话 → 云端办事 → 回话」的闭环，样机可以直接拿它起步。<br><br>
家庭版要的：联网、远场收音、回声消除、唤醒词、驱动灯珠、控制电机、接 Matter 智能家居，ESP32 家族都能覆盖，而且便宜、资料多。<br><br>
挂坠要连蓝牙耳机、整天续航，ESP32 功耗偏高，S3 还不支持经典蓝牙音频，换成耳机用的蓝牙音频芯片更合适。</div>''', pad='26px 28px', extra='flex: 0 0 400px')
    home = card(f'''<div style="display: flex; justify-content: space-between; align-items: baseline"><div style="font-size: 18px">家庭版 · 量产方案</div><div style="font-size: 12px; color: {MUTED}">两颗芯片分工</div></div>
<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 16px">
{chip('ESP32-P4', '主控：双核 RISC-V，摄像头接口、视频编码、AI 加速；跑灯珠动画、电机、本地画面识别')}
{chip('ESP32-C5', '无线：双频 Wi-Fi 6（2.4 + 5 GHz）、蓝牙、Thread / Zigbee；直接当 Matter 网关')}
{chip('ESP-SR', '语音前端：回声消除、降噪、唤醒词，配 4 麦克风阵列', GREEN)}
{chip('云端', '语音识别、大模型、代理执行、记忆（和现在的方案一样）', GREEN)}</div>
<div style="font-size: 12.5px; line-height: 1.7; color: {MUTED}; margin-top: 14px">为什么不用 C6：C6 只有 2.4 GHz，很多家庭只开 5 GHz；C5 双频还带 Thread，一颗搞定。<br>要验证：本地声纹和画面识别在 P4 上的速度；不够就换 Linux 芯片（如 RK3576），成本多约 20 美元。</div>''', pad='22px 24px')
    pendant = card(f'''<div style="display: flex; justify-content: space-between; align-items: baseline"><div style="font-size: 18px">挂坠 · 量产方案</div><div style="font-size: 12px; color: {MUTED}">耳机级蓝牙音频芯片</div></div>
<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 16px">
{chip('蓝牙音频 SoC', '恒玄、高通、络达这类耳机芯片：低功耗、支持经典蓝牙和 LE Audio，能直接连耳机', AMBER)}
{chip('手机 / IF', '在外借手机上网；回家进 IF 的蓝牙范围就同步', AMBER)}</div>''', pad='22px 24px')
    proto = card(f'''<div style="font-size: 18px">样机 · 先跑通再说</div>
<div style="font-size: 13.5px; font-weight: 300; line-height: 1.8; color: {SUB}; margin-top: 10px">家庭版和挂坠都先用 <span style="color: {CYAN}">ESP32-S3 开发板 + 小智 AI 开源固件</span>，一两周就能验证「说话 → 办事 → 回话」。挂坠样机先用 3D 打印外壳 + 开发板，不追求续航。</div>''', pad='20px 24px')
    body = (SHELL.format(gap=28)
            + header('12 · 硬件方案', '用 ESP32 能做吗？', '能，但分情况：家庭版用 ESP32 做主控和无线，挂坠换成耳机级蓝牙芯片；样机阶段两个都可以先拿 ESP32 跑通。', 600)
            + f'<div style="display: flex; gap: 24px; flex: 1; min-height: 0">{verdict}<div style="flex: 1; display: flex; flex-direction: column; gap: 16px">{home}{pendant}{proto}</div></div>\n'
            + f'<div style="font-size: 11.5px; color: {MUTED}">芯片能力以乐鑫官方资料为准；本地声纹、画面识别的性能要在样机上实测。</div>\n</div>\n')
    return page('硬件方案', body)


HOME = [('主控 + 无线', 'ESP32-P4 + ESP32-C5 + 存储', 10, 14),
        ('像素显示', '≈2,000 颗灯珠 + 驱动 + 柔性电路板', 35, 60),
        ('收音与发声', '4 麦克风 + 音频芯片 + 喇叭 + 功放', 7, 10),
        ('转动', '电机 + 编码器 + 轴承', 8, 12),
        ('摄像头 · 指纹', '小摄像头模组 + 指纹模块', 7, 10),
        ('电源 · 无线充', '内置 15–20 W 电源 + 挂坠无线充发射', 7, 10),
        ('外壳', '半透明球壳 + 陶瓷白底座 + 模具摊销', 14, 22),
        ('主板 · 组装测试', 'PCB、连接器、装配、测试、包装', 14, 20)]
PENDANT = [('主控', '蓝牙音频 SoC', 3, 5),
           ('显示', '17×17 灯珠 + 驱动', 4, 6),
           ('收音 · 提示', '2 麦克风 + 小喇叭 + 振动 + 运动传感器', 3, 4),
           ('电池 · 充电', '150–200 mAh + 无线充接收 + USB-C', 3, 5),
           ('外壳 · 组装', '外壳、磁吸、挂绳、PCB、测试、包装', 8, 12)]


def table(title, items):
    lo, hi = sum(i[2] for i in items), sum(i[3] for i in items)
    rows = ''.join(f'''<div style="display: grid; grid-template-columns: 120px 1fr 90px; gap: 12px; padding: 6px 0; border-bottom: 1px solid rgba(255,255,255,.06); font-size: 13px">
<div>{n}</div><div style="color: {MUTED}; font-weight: 300">{d}</div><div style="{MONO}; text-align: right; color: {SUB}">{a}–{b}</div></div>''' for n, d, a, b in items)
    return card(f'''<div style="display: flex; justify-content: space-between; align-items: baseline"><div style="font-size: 18px">{title}</div>
<div style="{MONO}; font-size: 22px; color: {CYAN}">${lo}–{hi}</div></div><div style="margin-top: 10px">{rows}</div>''', pad='20px 24px'), lo, hi


def p12b():
    home, hl, hh = table('家庭版', HOME)
    pend, pl, ph = table('挂坠', PENDANT)
    lo, hi = hl + pl, hh + ph
    price = card(f'''<div style="font-size: 13px; letter-spacing: .2em; color: {CYAN}">售价推导</div>
<div style="margin-top: 12px; display: flex; flex-direction: column; gap: 10px">
<div><div style="font-size: 12.5px; color: {MUTED}">整套物料</div><div style="{MONO}; font-size: 30px; font-weight: 300">${lo}–{hi}</div></div>
<div><div style="font-size: 12.5px; color: {MUTED}">消费硬件常见售价 ≈ 物料 × 2.5–3</div><div style="{MONO}; font-size: 30px; font-weight: 300">${round(lo * 2.5, -1):.0f}–{round(hi * 3, -1):.0f}</div></div>
<div style="padding-top: 14px; border-top: 1px solid rgba(255,255,255,.08)"><div style="font-size: 12.5px; color: {MUTED}">建议</div>
<div style="font-size: 30px; font-weight: 300; margin-top: 2px">套装 <span style="{MONO}">$399</span></div>
<div style="font-size: 13px; font-weight: 300; color: {SUB}; line-height: 1.7; margin-top: 4px">国内约 ¥2,499；早鸟 $299。<br>单买家庭版 $329，挂坠 $99。</div></div>
<div style="font-size: 12.5px; font-weight: 300; line-height: 1.75; color: {MUTED}">参照：Loona $219–499，Emo $279–450，Humane $699 + 月费（已失败）。我们不收订阅，AI 按用量充值。</div></div>''', pad='22px 26px', extra='flex: 1')
    big = card(f'''<div style="font-size: 13.5px; font-weight: 300; line-height: 1.7; color: {SUB}"><span style="color: {AMBER}">最贵的是像素显示，占家庭版三分之一以上。</span>
降本方向：减少灯珠到 1,200 颗左右、只在正面半球铺灯，或改用更便宜的单色灯珠。这三种都会影响表情效果，要做样机对比。</div>''', pad='16px 22px')
    body = (SHELL.format(gap=24)
            + header('12b · 成本与定价', f'一套物料 ${lo}–{hi}', '按 1 万台量级粗估。最贵的是那颗会「看你」的球：两千颗灯珠占了家庭版三分之一以上。', 560)
            + f'<div style="display: flex; gap: 24px; flex: 1; min-height: 0"><div style="flex: 1; display: flex; flex-direction: column; gap: 16px">{home}{pend}</div><div style="flex: 0 0 380px; display: flex; flex-direction: column; gap: 16px">{price}{big}</div></div>\n'
            + f'<div style="font-size: 11.5px; color: {MUTED}">单位：美元；不含研发、认证、物流和渠道费用。数字需以供应商报价为准。</div>\n</div>\n')
    return page('成本与定价', body)


def main():
    out = ROOT / 'static-html'
    (out / 'P12-Hardware.html').write_text(p12(), encoding='utf-8')
    (out / 'P12b-Cost.html').write_text(p12b(), encoding='utf-8')
    build_dc(['P12-Hardware', 'P12b-Cost'])


if __name__ == '__main__':
    main()
