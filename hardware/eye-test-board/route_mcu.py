"""只给主控区自动布线：整块板子太大，自动布线软件跑不动。

步骤：
  python3 build_board.py --mini   # 生成「只有主控区」的小板 mcu_only.kicad_pcb 和 mcu_only.dsn
  （用 freerouting 布 mcu_only.dsn，得到 mcu_only.ses）
  python3 route_mcu.py mcu_only.ses   # 把布好的线复制回完整电路板
小板上把灯珠区整块设成禁止走线区，只在第一颗灯珠的数据脚下面留一个口子，保证布出的线不会碰到灯珠。
"""
import pathlib
import sys

import pcbnew

HERE = pathlib.Path(__file__).resolve().parent
FULL = HERE / 'eye_test_board.kicad_pcb'
MINI = HERE / 'mcu_only.kicad_pcb'
MM = pcbnew.FromMM


def V(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


def parse(text):
    """最简单的 S 表达式解析：返回嵌套列表。"""
    import re
    tokens = re.findall(r'\(|\)|"[^"]*"|[^\s()]+', text)
    stack = [[]]
    for t in tokens:
        if t == '(':
            stack.append([])
        elif t == ')':
            done = stack.pop()
            stack[-1].append(done)
        else:
            stack[-1].append(t.strip('"'))
    return stack[0][0]


def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def merge(ses):
    """KiCad 7 的脚本接口在没有图形界面时不能导入布线结果，所以这里直接读 .ses 文件：
    坐标单位是 0.1 微米，y 轴向上（KiCad 向下）。"""
    tree = parse(pathlib.Path(ses).read_text(encoding='utf-8'))
    full = pcbnew.LoadBoard(str(FULL))
    k = 1e-4                                    # 0.1 微米 → 毫米
    added = 0
    for net in find(find(find(tree, 'routes')[0], 'network_out')[0], 'net'):
        n = full.FindNet(net[1])
        for wire in find(net, 'wire'):
            path = find(wire, 'path')[0]
            layer, width, nums = path[1], float(path[2]) * k, [float(v) for v in path[3:] if not isinstance(v, list)]
            pts = list(zip(nums[0::2], nums[1::2]))
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                t = pcbnew.PCB_TRACK(full)
                t.SetStart(V(x0 * k, -y0 * k))
                t.SetEnd(V(x1 * k, -y1 * k))
                t.SetWidth(MM(width))
                t.SetLayer(full.GetLayerID(layer))
                t.SetNet(n)
                full.Add(t)
                added += 1
        for via in find(net, 'via'):
            size, drill = (int(v) / 1000 for v in via[1].split('_')[1].split(':'))
            v = pcbnew.PCB_VIA(full)
            v.SetPosition(V(float(via[2]) * k, -float(via[3]) * k))
            v.SetWidth(MM(size))
            v.SetDrill(MM(drill))
            v.SetNet(n)
            v.SetViaType(pcbnew.VIATYPE_THROUGH)
            full.Add(v)
            added += 1
    full.Save(str(FULL))
    full = pcbnew.LoadBoard(str(FULL))
    full.BuildConnectivity()
    pcbnew.ZONE_FILLER(full).Fill(full.Zones())
    full.Save(str(FULL))
    print('merged', added, 'track segments / vias')


if __name__ == '__main__':
    merge(sys.argv[1])
