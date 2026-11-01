"""挂坠两块板出嘉立创下单要的生产文件（和别的板同一套流程）。

用法：
  python3 finish.py led                         # 灯板（全部由脚本连好，不用自动布线）
  python3 finish.py main pendant_main.ses       # 主板：先并回自动布线结果
输出 production/：<板>_gerber.zip、<板>_bom.csv、<板>_cpl.csv、预览图
"""
import collections
import importlib.util
import pathlib
import shutil
import subprocess
import sys

import pcbnew

HERE = pathlib.Path(__file__).resolve().parent
EYE = HERE.parent / 'eye-test-board'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


route = load('route_mcu', EYE / 'route_mcu.py')
fin = load('finish_board', EYE / 'finish_board.py')

NOTES = {
    'U1': 'ESP32-S3R8：主控（芯片内 8 MB PSRAM，Wi-Fi + 蓝牙）', 'U2': '16 MB 闪存', 'Y1': '40 MHz 晶振',
    'L1': '模拟电源滤波 2.0 nH', 'L2': '晶振串联 24 nH', 'R2': '射频匹配（先用 0 Ω）', 'C13': '射频匹配（先不贴）',
    'C14': '射频匹配（先不贴）', 'ANT1': '2.4 GHz 贴片天线', 'J1': 'USB-C：充电、下载程序', 'U9': 'USB 静电保护',
     'U3': '锂电池充电（充满自动停）', 'U4': '电池 → 3.3V',
    'Q1': '灯板电源开关', 'Q2': '开关驱动', 'U5': '升压 5.1V（给灯板）', 'L3': '升压电感', 'D3': '升压二极管',
    'U6': '灯珠数据 3.3V → 5V', 'MK1': '麦克风（左声道）', 'MK2': '麦克风（右声道）', 'U7': '功放（推小喇叭）',
    'U8': '三轴加速度计（拿起来亮屏）', 'Q3': '振动马达开关（PWM 调强弱）', 'D4': '马达续流二极管',
    'U11': 'BQ51050B：无线充接收 + 电池充电（充满自动停）', 'U12': 'TUSB320：USB-C 两用（充电 / 给耳机供电）',
    'Q4': '耳机供电开关（和 Q8 背靠背）', 'Q8': '耳机供电开关（和 Q4 背靠背）', 'Q5': '耳机供电开关驱动', 'Q6': '充电开关（PROG）', 'Q7': '插耳机时停充', 'C31': '无线充串联谐振（按线圈调）', 'C32': '无线充串联谐振（按线圈调）',
    'C34': '无线充并联谐振（按线圈调）', 'R21': '无线充限流', 'R22': '无线充限流 + 异物检测（按线圈调）', 'SW1': '按键（圆顶按下去）',
    'TP1': '电池 +', 'TP2': '电池 −', 'TP3': '喇叭 +', 'TP4': '喇叭 −', 'TP5': '振动马达 +', 'TP6': '振动马达 −',
    'TP7': '无线充线圈 1', 'TP8': '无线充线圈 2',
    'P1': '接灯板：数据', 'P2': '接灯板：地', 'P3': '接灯板：5V', 'P4': '接灯板：地', 'P5': '接灯板：5V', 'P6': '接灯板：地',
}


def gerbers(pcb, out, name):
    g = out / f'gerber_{name}'
    if g.exists():
        shutil.rmtree(g)
    g.mkdir(parents=True)
    inner = 'In1.Cu,In2.Cu,In3.Cu,In4.Cu' if name.endswith('main') else 'In1.Cu,In2.Cu'     # 主板 6 层，灯板 4 层（name 是 pendant_main / pendant_led）
    layers = f'F.Cu,{inner},B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts'
    subprocess.run(['kicad-cli', 'pcb', 'export', 'gerbers', '--layers', layers, '--subtract-soldermask', '--no-x2',
                    '-o', str(g) + '/', str(pcb)], check=True, capture_output=True)
    subprocess.run(['kicad-cli', 'pcb', 'export', 'drill', '--format', 'excellon', '--excellon-separate-th',
                    '-o', str(g) + '/', str(pcb)], check=True, capture_output=True)
    n_cu = len([f for f in g.iterdir() if f.name.endswith(('.gtl', '.gbl')) or f.suffix[1:2] == 'g' and f.suffix[2:].isdigit()])
    want = pcbnew.LoadBoard(str(pcb)).GetCopperLayerCount()
    assert n_cu == want, f'{name}：导出了 {n_cu} 层铜，板子是 {want} 层'      # 以前主板只导出了 4 层，差点下错单
    z = out / f'{name}_gerber.zip'
    import zipfile
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(g.iterdir()):
            zf.write(f, f.name)
    return z


def schematic(board, name, title):
    pins = collections.defaultdict(list)
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname():
                pins[fp.GetReference()].append((pad.GetNumber(), pad.GetNetname()))
    lines = [f'# {title} · 原理图（文字版）', '',
             '电路板由脚本按下面的连接关系生成，这份文件从电路板里导出，两者一致。', '',
             '| 元件 | 作用 | 引脚 → 网络 |', '| --- | --- | --- |']
    for ref in sorted(pins, key=lambda r: (r.rstrip('0123456789'), int(''.join(c for c in r if c.isdigit()) or 0))):
        if name == 'led' and ref.startswith('D') and ref not in ('D1', 'D2'):
            continue
        conn = '，'.join(f'{n}→{net}' for n, net in sorted(set(pins[ref]), key=lambda x: x[0]))
        lines.append(f'| {ref} | {NOTES.get(ref, "") if name == "main" else ""} | {conn} |')
    if name == 'led':
        lines += ['', '灯珠 D1–D236 都一样：1 DOUT → 下一颗的 DIN，2 VDD → +5V_LED，3 GND，4 DIN ← 上一颗的 DOUT（第一颗接 LED_DIN）。',
                  'D1–D23 是状态灯圈（从右上 −15° 开始往上绕一圈，右边天线那一格空着），D24–D236 是点阵（从最右一列开始蛇形）。']
    (HERE / f'schematic_{name}.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def dedupe_vias(pcb):
    """布线结果里会带回扇出时就有的过孔，同一个位置叠了两个：去掉重复的。"""
    board = pcbnew.LoadBoard(str(pcb))
    seen, dup = set(), []
    for t in board.Tracks():
        if t.GetClass() == 'PCB_VIA':
            k = (round(t.GetPosition().x / 10000), round(t.GetPosition().y / 10000), t.GetNetCode())   # 10 微米以内算同一个
            (dup.append(t) if k in seen else seen.add(k))
    for t in dup:
        board.Remove(t)
    board.Save(str(pcb))
    print('去掉重复过孔', len(dup))


def main():
    name = sys.argv[1]
    pcb = HERE / f'pendant_{name}.kicad_pcb'
    if name == 'main' and len(sys.argv) > 2:
        route.FULL = pcb
        route.merge(sys.argv[2])
        dedupe_vias(pcb)
    board = pcbnew.LoadBoard(str(pcb))
    out = HERE / 'production'
    out.mkdir(exist_ok=True)
    gerbers(pcb, out, f'pendant_{name}')
    # BOM / 坐标：借用灯珠测试板的导出函数（它读 HERE/parts.tsv、写 OUT/eye_test_board_*.csv）
    fin.HERE, fin.OUT = HERE, out
    shutil.copy(HERE / f'parts_{name}.tsv', HERE / 'parts.tsv')
    n, kinds = fin.bom_cpl(board)
    (HERE / 'parts.tsv').unlink()
    for kind in ('bom', 'cpl'):
        (out / f'eye_test_board_{kind}.csv').rename(out / f'pendant_{name}_{kind}.csv')
    schematic(board, name, '挂坠灯板 v0.1' if name == 'led' else '挂坠主板 v0.1')
    for layers, side in (('F.Cu,F.Silkscreen,Edge.Cuts', 'top'), ('B.Cu,B.Silkscreen,Edge.Cuts', 'bottom')):
        subprocess.run(['kicad-cli', 'pcb', 'export', 'svg', '--layers', layers, '--page-size-mode', '2', '--exclude-drawing-sheet',
                        '-o', str(out / f'pendant_{name}_{side}.svg'), str(pcb)], check=True, capture_output=True)
    print(f'{name}：BOM {n} 个元件 / {kinds} 种')


if __name__ == '__main__':
    main()
