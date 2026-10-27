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


def merge(ses):
    mini = pcbnew.LoadBoard(str(MINI))
    if not pcbnew.ImportSpecctraSES(mini, str(ses)):
        sys.exit('导入失败')
    full = pcbnew.LoadBoard(str(FULL))
    nets = {n: full.FindNet(n) for n in set(t.GetNetname() for t in mini.GetTracks())}
    added = 0
    for t in mini.GetTracks():
        c = t.Duplicate()
        c.SetParent(full)
        c.SetNet(nets[t.GetNetname()])
        full.Add(c)
        added += 1
    full.Save(str(FULL))
    full = pcbnew.LoadBoard(str(FULL))
    full.BuildConnectivity()
    pcbnew.ZONE_FILLER(full).Fill(full.Zones())
    full.Save(str(FULL))
    print('merged', added, 'tracks/vias')


if __name__ == '__main__':
    merge(sys.argv[1])
