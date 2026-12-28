"""Nadir + two stations at the same distance (10 pairs). Values come from the existing 110-combination runs (other_drives_all.csv, C6 PRIMARY M4); nothing re-tuned."""
import pandas as pd, numpy as np
K=[-3.314,-3.004,-2.704,-2.411,-2.107,-1.817,-1.507,-1.204,-.898,-.604,-.288,0,.298,.618,.925,1.227,1.522,1.808,2.106,2.433,2.738,3.053]
d=pd.read_csv('/mnt/project-files/sparse_calibration_20261224/results/other_drives_all.csv'); R=[]
for (n,s),g in d.groupby(['drive','start'],sort=False):
    v=lambda k:g[g.set==k].iloc[0]; bh,bx=min(v('H0')['head'],v('H1')['head']),min(v('H0').xy,v('H1').xy)
    for k in range(1,11):
        q=g[(g.stations==f'{11-k}-11-{11+k}')&g.set.isin(['ends3','other3'])]; assert len(q)==1
        q=q.iloc[0]; R.append(dict(drive=n,start=s,d=round((K[11+k]-K[11-k])/2,2),head=q['head'],xy=q.xy,win=int((q['head']<bh)&(q.xy<bx)),mirror=q.mirror))
    for k in ('H0','H1','nominal22'): R.append(dict(drive=n,start=s,d=k,head=v(k)['head'],xy=v(k).xy,win=None,mirror=v(k).mirror))
r=pd.DataFrame(R); r.to_csv('/mnt/project-files/symmetric_triplets_20261228/symmetric_triplets.csv',index=False); pd.set_option('display.width',220)
D=r[r.start=='data']; six=~D.drive.isin(['Loop','Zigzag'])
for m in('head','xy'):
    p=D.pivot(index='d',columns='drive',values=m); o=[c for c in p if c not in('Loop','Zigzag')]; p['mean8']=p[o+['Loop','Zigzag']].mean(axis=1); p['mean6']=p[o].mean(axis=1); print(m,'data start'); print(p.round(2).to_string())
w=D[D.win.notna()]; print(w.groupby('d').win.sum().to_dict(), w[six.reindex(w.index)].groupby('d').win.sum().to_dict())
b=r[(r.start=='box')]; print(b.pivot(index='d',columns='drive',values='head').round(2).to_string()); print(b.pivot(index='d',columns='drive',values='xy').round(2).to_string()); print(b[b.win.notna()].pivot(index='d',columns='drive',values='win').to_string())
print(D[D.win==False][['drive','d']].to_string(index=False))
