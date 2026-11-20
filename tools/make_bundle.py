"""把做一台样机要用的东西按「下单 → 打印 → 买零件 → 组装 → 刷固件」分好类，打成一个压缩包。

  python3 tools/make_bundle.py <输出文件夹> <固件文件夹> [产品渲染图文件夹]
固件文件夹：GitHub「固件编译」下载下来的产物（firmware-sphere/、firmware-pendant/、firmware-eye-test-board/）
加上底座主板 Arduino 编出来的 base-board.ino.merged.bin 放在 <固件文件夹>/base/ 里。
需要：markdown、openpyxl、esptool（pip install）、playwright（文档转 PDF）。
"""
import datetime
import json
import pathlib
import re
import shutil
import subprocess
import sys
import zipfile

import markdown
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_DIR, FW = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
RENDERS = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else None   # tools/render_product.py 的输出
DATE = datetime.date.today().isoformat()
NAME = f'伊芙样机全套资料_{DATE}'
B = OUT_DIR / NAME
if B.exists():
    shutil.rmtree(B)
B.mkdir(parents=True)

CSS = '''body{font-family:"Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif;font-size:10.5pt;line-height:1.65;color:#1b1f24;margin:0}
h1{font-size:18pt;margin:0 0 10px}h2{font-size:13.5pt;margin:20px 0 8px;border-bottom:1px solid #ddd;padding-bottom:4px}h3{font-size:11.5pt;margin:14px 0 6px}
table{border-collapse:collapse;width:100%;margin:8px 0;font-size:9pt}th,td{border:1px solid #ccc;padding:4px 6px;vertical-align:top;text-align:left}th{background:#f2f4f6}
code{font-family:"IBM Plex Mono",Menlo,monospace;font-size:8.5pt;background:#f2f4f6;padding:0 3px;border-radius:3px}pre{background:#f6f8fa;padding:8px;overflow:hidden;white-space:pre-wrap}
blockquote{color:#555;border-left:3px solid #ccc;margin:6px 0;padding:2px 10px}'''


def to_pdf(md_text, pdf_path, title):
    html = markdown.markdown(md_text, extensions=['tables', 'fenced_code'])
    page = f'<!doctype html><meta charset="utf-8"><title>{title}</title><style>{CSS}</style>{html}'
    tmp = pdf_path.with_suffix('.html')
    tmp.write_text(page, encoding='utf-8')
    js = ("const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();const p=await b.newPage();"
          f"await p.goto('file://{tmp}');await p.pdf({{path:'{pdf_path}',format:'A4',margin:{{top:'14mm',bottom:'14mm',left:'14mm',right:'14mm'}}}});await b.close();}})()")
    subprocess.run(['node', '-e', js], check=True)
    tmp.unlink()


def doc(src, dst_dir, name=None):
    p = ROOT / src
    name = name or p.stem
    dst_dir.mkdir(parents=True, exist_ok=True)
    to_pdf(p.read_text(encoding='utf-8'), dst_dir / f'{name}.pdf', name)


def copytree(src, dst, pattern='*'):
    dst.mkdir(parents=True, exist_ok=True)
    n = 0
    for f in sorted(pathlib.Path(src).glob(pattern)):
        if f.is_file():
            shutil.copy(f, dst / f.name)
            n += 1
    return n


# ---------- 1 电路板下单 ----------
D1 = B / '1-电路板下单（嘉立创）'
with zipfile.ZipFile(ROOT / '伊芙电路板下单文件.zip') as z:
    for i in z.infolist():
        if i.is_dir() or i.filename.endswith('.md'):
            continue
        t = D1 / i.filename
        t.parent.mkdir(parents=True, exist_ok=True)
        t.write_bytes(z.read(i))
doc('hardware/order/下单步骤.md', D1, '下单步骤（每块板每个选项怎么填）')
doc('hardware/order/下单说明.md', D1, '下单说明（总览和估价）')

# ---------- 2 3D 打印 ----------
D2 = B / '2-3D打印'
copytree(ROOT / 'model/home_unit_stl', D2 / '家庭版（底座、球形骨架、内部结构件）', '*.stl')
(D2 / '家庭版（底座、球形骨架、内部结构件）' / '底座_样机版.stl').unlink()       # 外观样机用的，放到第 6 个文件夹
copytree(ROOT / 'model/pendant_case', D2 / '挂坠（机身、后盖、圆顶光圈）', '*.stl')
copytree(ROOT / 'model/helmets', D2 / '头盔（18 款，多色）', '*.3mf')
copytree(ROOT / 'model/pendant_skins', D2 / '挂坠外壳（18 款，多色）', '*.3mf')
copytree(ROOT / 'model/sphere_skins', D2 / '球头饰（4 款）', '*.stl')
(D2 / '先看这个-打印说明.txt').write_text('''伊芙 · 3D 打印说明

建议第一轮只打：底座、球形骨架、4 个内部结构件、挂坠 3 件、1 款头盔、1 款挂坠外壳。试装没问题再打其它的。

家庭版：白色光敏树脂。底座背面碗口下面有一个小槽和一个小窝，放碗沿板的舌头和排线插座，不是打印缺陷。
        球壳一般买现成的 16 cm 亚克力球（下半球离最底点 47 mm 切平），也可以用「球壳.stl」打透明树脂。
挂坠：  机身、后盖白色树脂；圆顶光圈透明树脂，打完圆顶外面喷熏黑亮面，光圈那一圈磨砂不喷。
头盔：  ⚠ 先量买到的亚克力球直径（卡尺量 3 个方向取最大）。头盔只留 0.2 mm 缝，球大一点就戴不上——把数字告诉 Claude 重出。
        多色打印（拓竹 AMS 或下单「多色 3D 打印」）；头顶里面的窝粘 Ø6×2 mm N52 磁铁，S 极朝里。
挂坠外壳：壁薄（侧壁 0.8 mm），0.2 mm 喷嘴或光固化；从正面按到挂坠上「咔」一声卡住。
球头饰：发箍内侧三处各粘 Ø5×1 mm 磁铁；顶上 Ø6×2 磁铁 N 极朝里（和头盔相反）。
''', encoding='utf-8')

# ---------- 3 买零件 ----------
D3 = B / '3-买零件'
D3.mkdir()
doc('正式样机零件清单.md', D3, '正式样机零件清单（详细说明）')


def md_tables(text):
    """每张表 → (所在小节标题, 表头, 行)"""
    out, sec, lines = [], '', text.splitlines()
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith('## '):
            sec = ln[3:].strip()
        if ln.startswith('|') and i + 1 < len(lines) and re.match(r'^\|\s*-', lines[i + 1]):
            head = [c.strip() for c in ln.strip('|').split('|')]
            rows, i = [], i + 2
            while i < len(lines) and lines[i].startswith('|'):
                rows.append([c.strip() for c in lines[i].strip('|').split('|')])
                i += 1
            out.append((sec, head, rows))
            continue
        i += 1
    return out


def clean(s):
    return re.sub(r'\*\*|`', '', s or '')


COLS = ['类别', '零件', '型号 / 规格', '淘宝搜索关键词', '大概价格', '数量', '接到哪 / 用在哪', '要注意', '买了没 ✓']
KEYS = {'零件': '零件', '打印件': '零件', '东西': '零件', '推荐型号': '型号 / 规格', '规格': '型号 / 规格', '文件': '型号 / 规格',
        '搜索关键词': '淘宝搜索关键词', '大概价格': '大概价格', '接到哪': '接到哪 / 用在哪', '用在哪': '接到哪 / 用在哪', '要注意': '要注意'}
items = []
for sec, head, rows in md_tables((ROOT / '正式样机零件清单.md').read_text(encoding='utf-8')):
    if not any(h in KEYS for h in head):
        continue
    cat = re.sub(r'^[A-Z]\.\s*', '', sec)
    for r in rows:
        d = {'类别': cat, '数量': 1}
        for h, v in zip(head, r):
            if h in KEYS:
                d[KEYS[h]] = clean(v)
        if '3D 打印' in cat:
            d['淘宝搜索关键词'] = '嘉立创 3D 打印（上传 2-3D打印 文件夹里的文件）'
        if '×2' in d.get('大概价格', ''):
            d['数量'] = 2
        items.append(d)
for sec, head, rows in md_tables((ROOT / 'hardware/pendant/README.md').read_text(encoding='utf-8')):
    if '外接件' in sec:
        for r in rows:
            d = {'类别': '挂坠里（焊在挂坠主板上）', '数量': 1}
            for h, v in zip(head, r):
                if h in KEYS:
                    d[KEYS[h]] = clean(v)
            d.setdefault('大概价格', {'锂电池': '10–20 元', '小喇叭': '3–8 元', '振动马达': '2–5 元', '无线充线圈': '5–15 元'}.get(d.get('零件', ''), ''))
            items.append(d)
items.append({'类别': '电路板', '零件': '8 块电路板（贴好元件）', '型号 / 规格': '见 1-电路板下单 文件夹', '淘宝搜索关键词': '嘉立创 www.jlc.com 下单',
              '大概价格': '见 下单说明', '数量': 1, '接到哪 / 用在哪': '—', '要注意': '球内主板、底座主板、挂坠主板下单前请电子工程师看一眼'})
items.append({'类别': '工具', '零件': '电烙铁、焊锡、卡尺、热熔螺母烙铁头、AB 胶 / UV 胶、3M 薄双面胶、万用表', '数量': 1,
              '淘宝搜索关键词': '恒温电烙铁 套装、数显卡尺、热熔铜螺母 烙铁头', '接到哪 / 用在哪': '组装', '要注意': '挂坠的线很细，不会焊可以拿去手机维修店'})
wb = openpyxl.Workbook()
ws = wb.active
ws.title = '采购清单'
ws.append(COLS)
for d in items:
    ws.append([d.get(c, '') for c in COLS])
hdr = PatternFill('solid', fgColor='1F2937')
for c in ws[1]:
    c.font = Font(bold=True, color='FFFFFF')
    c.fill = hdr
for row in ws.iter_rows(min_row=2):
    for c in row:
        c.alignment = Alignment(wrap_text=True, vertical='top')
for col, w in zip('ABCDEFGHI', (16, 26, 34, 30, 14, 6, 26, 44, 9)):
    ws.column_dimensions[col].width = w
ws.freeze_panes = 'B2'
ws2 = wb.create_sheet('费用汇总')
SUM = [('电路板（7 块正式板，嘉立创做板 + 贴片）', '', '', ''),
       ('  球面灯珠软板（贴 3 片 = 一个球）', 1200, 2000, ''), ('  球内主板（贴 2 片）', 500, 750, ''), ('  底座主板（贴 2 片）', 400, 600, ''),
       ('  碗沿板（贴 2 片）', 700, 900, ''), ('  挂坠灯板（贴 2 片）', 500, 800, '推算'), ('  挂坠主板（贴 2 片）', 750, 1250, '推算'),
       ('  球顶磁场小板（贴 2 片）', 100, 150, '推算'), ('  运费、税', 200, 300, ''),
       ('电路板以外的零件（采购清单那一页）', 478, 978, ''),
       ('3D 打印第一轮（底座、骨架、内部件、挂坠、1 款头盔 + 1 款挂坠外壳）', 290, 790, ''),
       ('合计', '=SUM(B3:B12)', '=SUM(C3:C12)', '最可能 6,500 左右'),
       ('', '', '', ''),
       ('可能另外花的', '', '', ''), ('  工具（电烙铁、卡尺、胶……已经有就不用买）', 0, 250, ''), ('  底座套试穿的布、找裁缝', 30, 150, ''),
       ('  灯珠测试板（已经下单，831 元，不算在合计里）', '', '', '已付')]
ws2.append(['项目', '最少（元）', '最多（元）', '备注'])
for r in SUM:
    ws2.append(list(r))
for c in ws2[1]:
    c.font = Font(bold=True, color='FFFFFF'); c.fill = hdr
for r in (2, 13, 15):
    ws2.cell(r, 1).font = Font(bold=True)
for c in ws2[13]:
    c.font = Font(bold=True); c.fill = PatternFill('solid', fgColor='FFF4CC')
for col, w in zip('ABCD', (62, 12, 12, 20)):
    ws2.column_dimensions[col].width = w
wb.move_sheet('费用汇总', offset=-1)
wb.active = 0
wb.save(D3 / '采购清单（边买边打勾）.xlsx')

# ---------- 4 组装 ----------
D4 = B / '4-组装'
doc('正式样机组装说明.md', D4, '正式样机组装说明（先看这个）')
copytree(ROOT / 'model/base_sleeve', D4 / '底座套裁片', '*.pdf')
copytree(ROOT / 'model/base_sleeve', D4 / '底座套裁片', '*.svg')
doc('model/base_sleeve/README.md', D4 / '底座套裁片', '裁片说明')
doc('电路方案.md', D4 / '参考：插座和接线', '电路方案（滑环 12 路怎么分）')
for board, nm in (('sphere-board', '球内主板'), ('base-board', '底座主板'), ('rim-board', '碗沿板'), ('globe-flex', '球面灯珠软板'),
                  ('hat-sensor', '球顶磁场小板'), ('pendant', '挂坠两块板')):
    doc(f'hardware/{board}/README.md', D4 / '参考：插座和接线', f'{nm}（每个插座接什么）')

# ---------- 5 刷固件 ----------
D5 = B / '5-刷固件'
D5.mkdir()


def merge(chip, out, parts):
    args = [sys.executable, '-m', 'esptool', '--chip', chip, 'merge-bin', '-o', str(out), '--flash-size', '16MB']
    for off, f in parts:
        args += [off, str(f)]
    subprocess.run(args, check=True, capture_output=True)


s = FW / 'firmware-sphere'
merge('esp32p4', D5 / '球内主板_伊芙球（ESP32-P4）.bin', [('0x2000', s / 'bootloader/bootloader.bin'), ('0x8000', s / 'partition_table/partition-table.bin'),
      ('0xd000', s / 'ota_data_initial.bin'), ('0x20000', s / 'xiaozhi.bin'), ('0xc00000', s / 'generated_assets.bin')])
p = FW / 'firmware-pendant'
merge('esp32s3', D5 / '挂坠主板_伊芙挂坠（ESP32-S3）.bin', [('0x0', p / 'bootloader/bootloader.bin'), ('0x8000', p / 'partition_table/partition-table.bin'),
      ('0xd000', p / 'ota_data_initial.bin'), ('0x20000', p / 'xiaozhi.bin'), ('0x800000', p / 'generated_assets.bin')])
shutil.copy(FW / 'base' / 'base-board.ino.merged.bin', D5 / '底座主板（ESP32-S3）.bin')
shutil.copy(FW / 'firmware-eye-test-board' / 'eye-test-board.bin', D5 / '灯珠测试板.bin')
to_pdf(f'''# 刷固件

每块板一个文件，都是**合并好的完整固件**：从地址 **0x0** 开始刷，一次刷完。

| 文件 | 刷到哪块板 |
| --- | --- |
| 球内主板_伊芙球（ESP32-P4）.bin | 球内主板（USB-C 插电脑） |
| 挂坠主板_伊芙挂坠（ESP32-S3）.bin | 挂坠主板（挂坠底部 USB-C） |
| 底座主板（ESP32-S3）.bin | 底座主板（USB-C） |
| 灯珠测试板.bin | 灯珠测试板（已经下单的那块） |

## 步骤（不用装软件）

1. 电脑用 **Chrome 或 Edge** 打开乐鑫官方网页刷写工具：https://espressif.github.io/esptool-js/
2. 板子用 USB-C 数据线插电脑（有的线只能充电，换一根能传数据的）。
3. 点 **Connect**，弹出的列表里选新出现的那个串口（USB JTAG / USB Serial）。
   连不上：按住板上的 **BOOT** 键不放，按一下 **RESET**，松开 BOOT，再点 Connect。
4. **Flash Address** 填 `0x0`，**File** 选上面对应的 .bin 文件。
5. 第一次刷先点 **Erase Flash**（清空），再点 **Program**，等进度条走完（球的固件约 12 MB，要几分钟）。
6. 拔掉重插（或按 RESET）就开始运行了。

## 刷完以后

- **球**：第一次开机没有 Wi-Fi，会开一个热点，伊芙会念出热点名字；手机连上，按弹出的页面填家里 Wi-Fi。
- **底座**：上电时电机会轻轻转一下自动校准；把球转到正对前方，在串口工具里输入 `zero` 记住正前方（详见组装说明第 1.7 步）。
- **挂坠**：插 USB-C 充电，灯圈亮就是好了。

固件版本：GitHub「固件编译」{DATE} 前最新通过的一次（代码在 firmware/ 文件夹）。以后远程升级不用再插线。
''', D5 / '刷固件说明.pdf', '刷固件说明')

# ---------- 6 外观样机（可选） ----------
D6 = B / '6-外观样机（可选，不用电路板）'
D6.mkdir()
doc('样机采购清单.md', D6, '外观样机采购清单（旧手机放球里当眼睛）')
shutil.copy(ROOT / 'model/home_unit_stl/底座_样机版.stl', D6 / '底座_样机版.stl')

# ---------- 7 参考 ----------
D7 = B / '7-参考'
doc('首版产品清单.md', D7, '首版产品清单（所有已定的设计）')
doc('项目现在的状态.md', D7, '项目现在的状态')
if RENDERS and RENDERS.exists():
    copytree(RENDERS, D7 / '产品渲染图', '*.png')

# ---------- 00 先看这个 ----------
to_pdf(f'''# 伊芙样机全套资料（{DATE}）

照文件夹的编号一步步来。每个文件夹里都有说明（PDF），表格用 Excel 打开。

| 步骤 | 文件夹 | 做什么 | 要多久 |
| --- | --- | --- | --- |
| 1 | 1-电路板下单（嘉立创） | 8 块电路板在嘉立创下单（贴好元件）。**每块板每个选项怎么填**看「下单步骤」PDF。球内主板、底座主板、挂坠主板下单前请电子工程师看一眼 | 下单半天，到货 1–2 周 |
| 2 | 2-3D打印 | 外壳和内部结构件。先打第一轮试装件（打印说明里列了） | 3–7 天 |
| 3 | 3-买零件 | 「采购清单」Excel：每样东西的型号、淘宝关键词、价格，**最后一列边买边打勾** | 下单 1 天，到货约 1 周 |
| 4 | 4-组装 | 「正式样机组装说明」从到货先做的 4 件事开始，一步步装；底座套裁片在里面 | 1–2 天 |
| 5 | 5-刷固件 | 每块板一个固件文件，浏览器里就能刷，步骤在「刷固件说明」 | 半小时 |
| 6 | 6-外观样机（可选） | 不用电路板、用旧手机当眼睛的外观样机，想先看效果可以做 | — |
| 7 | 7-参考 | 产品清单、项目状态、产品渲染图 | — |

## 到货先做

1. **用卡尺量亚克力球的直径**（3 个方向取最大），把数字告诉 Claude，头盔按它重出再打印。
2. 每块电路板到手先插 USB-C 刷固件（第 5 个文件夹），确认灯能亮再装进去。

## 一台样机大概花多少

| 项目 | 大概 |
| --- | --- |
| 电路板（7 块，做板 + 贴片） | 4,350–6,750 元 |
| 电路板以外的零件 | 480–980 元 |
| 3D 打印第一轮 | 290–790 元 |
| **合计** | **约 5,100–8,500 元，最可能 6,500 左右** |

明细在「3-买零件」的 Excel 第一页「费用汇总」。电路板一次做 5 片、贴 2 套，第二台样机只要再贴一套球面软板，会便宜很多。
''', B / '00-先看这个.pdf', '先看这个')

# ---------- 打包 ----------
zp = OUT_DIR / f'{NAME}.zip'
if zp.exists():
    zp.unlink()
with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
    for f in sorted(B.rglob('*')):
        if f.is_file():
            z.write(f, f.relative_to(OUT_DIR))
print(zp, round(zp.stat().st_size / 1e6, 1), 'MB', sum(1 for f in B.rglob('*') if f.is_file()), '个文件')
print(json.dumps({d.name: sum(1 for f in d.rglob('*') if f.is_file()) for d in sorted(B.iterdir()) if d.is_dir()}, ensure_ascii=False))
