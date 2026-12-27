import pandas as pd, numpy as np
import os; O=os.environ['RERUN_CODE']+'/../out/'
a=pd.read_csv(O+'three_per_set.csv')
real=a[a.world=='real'].set_index(['route','policy'])
print('--- where the single measured run falls among the 20 synthetic sets')
for w in ('4A+synrange','4A+realrange'):
  for r in ('Loop','B','Zigzag'):
    g=a[(a.world==w)&(a.route==r)&(a.model=='RTgen|refit')]
    h=a[(a.world=='4A+synrange')&(a.route==r)&(a.policy=='H1')].L
    f=g[g.policy=='fixed']
    def q(x,v): x=np.asarray(x); return f"real {v:.2f} | synth med {np.median(x):.2f} [{x.min():.2f},{x.max():.2f}] n<=real {int((x<=v).sum())}/20"
    print(w,r); print('  fixed ',q(f.L,real.loc[(r,'fixed'),'L'])); print('  H1-fixed',q(f.gain_H1,real.loc[(r,'fixed'),'gain_H1']))
    for p in ('turn','both','diag'): print('  gain',p,q(g[g.policy==p].gain,real.loc[(r,p),'gain']))
    if w=='4A+synrange': print('  H1    ',q(h,real.loc[(r,'H1'),'L']))
d=pd.read_csv(O+'dev48_per_input.csv.gz'); m=d.groupby(['world','model','policy','family','block'])[['L','gain','gain_H1']].mean().reset_index()
H=m[(m.policy=='H1')].set_index(['world','family','block']).L
print('--- 48 routes: median of per-seed differences vs difference of medians')
for (w,mo),k in m[m.policy=='fixed'].groupby(['world','model']):
  k=k.set_index(['family','block']); dl=H.loc[w].reindex(k.index)-k.L
  print(w,mo,'median-of-diff %.3f blocks %d | diff-of-medians %.3f blocks %d'%(k.gain_H1.mean(),(k.gain_H1.groupby('block').mean()>0).sum(),dl.mean(),(dl.groupby('block').mean()>0).sum()))
print(m[(m.world=='R1')&((m.model=='RTgen|refit')|(m.model=='-'))].groupby(['family','policy']).L.mean().unstack().round(2))
print(m[(m.world=='R0')&((m.model=='RTraw|refit')|(m.model=='-'))].groupby(['family','policy']).L.mean().unstack().round(2))
