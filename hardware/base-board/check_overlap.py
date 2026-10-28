import pcbnew,sys,itertools
b=pcbnew.LoadBoard(sys.argv[1])
boxes=[]
for fp in b.GetFootprints():
    bb=fp.GetCourtyard(pcbnew.F_CrtYd).BBox() if fp.GetCourtyard(pcbnew.F_CrtYd).OutlineCount() else fp.GetBoundingBox(False,False)
    boxes.append((fp.GetReference(),[pcbnew.ToMM(v) for v in (bb.GetLeft(),bb.GetTop(),bb.GetRight(),bb.GetBottom())]))
for (a,A),(c,C) in itertools.combinations(boxes,2):
    if a.startswith('H') and c.startswith('H'): continue
    if 'U3' in (a,c):
        o=C if a=='U3' else A; m=[-41.4,-9.1,-15.6,9.1]
        if not (o[0]<m[2] and m[0]<o[2] and o[1]<m[3] and m[1]<o[3]): continue
    if A[0]<C[2] and C[0]<A[2] and A[1]<C[3] and C[1]<A[3]:
        print('overlap',a,c)
import math
for r,B in boxes:
    for x in (B[0],B[2]):
        for y in (B[1],B[3]):
            if math.hypot(x,y)>(float(sys.argv[2]) if len(sys.argv)>2 else 43.0)+0.3 and not r.startswith('H') and r not in (sys.argv[3].split(',') if len(sys.argv)>3 else ('J1','J2','SW1','U3')): print('edge',r,round(math.hypot(x,y),1))
