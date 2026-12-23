"""Compare Ma heading differences with and without artificial clipping. Post hoc only."""
import csv
from pathlib import Path
rows=list(csv.DictReader(Path('ma_replay.csv').open()))
assert len(rows)==156
L={(r['route'],r['noise'],float(r['tag']),r['mode']):float(r['median_L']) for r in rows}
assert len(L)==156
rows=[]
for r,n,t,m in L:
    if t==0 or m!='plain':continue
    a,b=[L[r,n,0,o]-L[r,n,t,o] for o in ['plain','clip']]
    rows.append([r,n,t,a,b,b-a,a*b<0])
with open('clip_diagnostic.csv','w',newline='') as f:
    w=csv.writer(f);w.writerow(['route','noise','tag','D','D_clip','change','sign_flip']);w.writerows(rows)
print('Sign flips',sum(row[-1] for row in rows),'/',len(rows))
print([r for r in rows if r[-1]])
