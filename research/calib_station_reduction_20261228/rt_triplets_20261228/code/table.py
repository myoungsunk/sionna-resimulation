"""Side-by-side table: measured (symmetric_triplets.csv) and RT (rt_triplets_all.csv), data start, eight drives."""
import pandas as pd, numpy as np
O='/mnt/project-files/rt_triplets_20261228/results/'; pd.set_option('display.width',240)
a=pd.read_csv(O+'rt_triplets_all.csv'); g=a.groupby(['drive','set'],sort=False)[['head','xy','static','ks','vs_far']].median().reset_index(); g['mir']=a.groupby(['drive','set'],sort=False).mirror.sum().values
P=lambda c:g.pivot(index='set',columns='drive',values=c); h,x=P('head'),P('xy'); win=(h<np.minimum(h.loc['H0'],h.loc['H1']))&(x<np.minimum(x.loc['H0'],x.loc['H1']))
o=['H0','H1']+[k for k in a.set.unique() if k not in('H0','H1')]; r=pd.DataFrame(dict(rt_head=h.mean(1),rt_xy=x.mean(1),rt_win=win.sum(1),rt_static=P('static').mean(1),rt_ks=P('ks').mean(1),rt_mir=P('mir').sum(1))).loc[o]
m=pd.read_csv('/mnt/project-files/symmetric_triplets_20261228/symmetric_triplets.csv'); m=m[m.start=='data'].copy(); m['set']=m.d.map(lambda v:{'nominal22':'22'}.get(v,v) if v in('H0','H1','nominal22') else f'{float(v):.1f}')
q=m.groupby('set').agg(m_head=('head','mean'),m_xy=('xy','mean')); q['m_win']=m[m.win.notna()].groupby('set').win.apply(lambda s:int(s.astype(float).sum())); r=q.join(r,how='right').loc[o]; print(r.round(3).to_string()); r.round(4).to_csv(O+'side_by_side.csv')
print(h.loc[o].round(2).to_string()); print(x.loc[o].round(1).to_string()); print(win.loc[o].astype(int).to_string())
d=[k for k in o if k not in('H0','H1','22')]; v=r.rt_head[d]; print('drops',(-v.diff()).round(2).to_dict()); print('mean d<=1.5',v[:5].mean().round(2),'d>=1.8',v[5:].mean().round(2)); s=a.pivot_table(index='set',columns='noise',values='head').loc[o]; print('8-drive mean by noise set\n',s.round(2).to_string())
