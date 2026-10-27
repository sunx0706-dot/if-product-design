"""对电路板做设计规则检查（DRC），把结果按类型汇总。用法：python3 drc.py [板子文件]"""
import collections
import re
import sys

import pcbnew

path = sys.argv[1] if len(sys.argv) > 1 else 'eye_test_board.kicad_pcb'
board = pcbnew.LoadBoard(path)
rep = path.replace('.kicad_pcb', '_drc.txt')
pcbnew.WriteDRCReport(board, rep, pcbnew.EDA_UNITS_MILLIMETRES, True)
text = open(rep, encoding='utf-8').read()
kinds = collections.Counter(re.findall(r'^\[(\w+)\]', text, re.M))
print(dict(kinds))
for line in re.findall(r'\*\* Found (\d+) (.*?) \*\*', text):
    print(line)
