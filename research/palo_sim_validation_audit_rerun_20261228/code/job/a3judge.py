import pandas as pd, numpy as np; pd.set_option('display.width',250,'display.max_rows',200)
d=pd.read_csv('/home/user/w/v2/res/a3a5.csv'); O=['Loop','Zigzag','B','b_seam055','c2a','c2s','c2orig','c2t']; q=d[~d.kappa.str.startswith('thin')]
t=q.pivot_table(index=['arm','power','er','kappa'],columns='drive',values='head')[O]; t['mean']=t.mean(axis=1); x=q.pivot_table(index=['arm','power','er','kappa'],columns='drive',values='xy')[O].mean(axis=1); t['xy']=x; print(t.round(2).to_string())
b=t.loc[('DR+range+s','first path',1,'corrected'),O]; b1=t.loc[('DR+range','first path',1,'corrected'),O]
for n,k in(('total power',('total',1,'corrected')),('e_r off',('first path',0,'corrected')),('no kappa',('first path',1,'1')),('old kappa',('first path',1,'old')),('no kappa_s',('first path',1,'ks=1, kr corr')),('no kappa_r',('first path',1,'ks corr, kr=1'))):
    for arm,bb in(('DR+range+s',b),('DR+range',b1)): e=t.loc[(arm,*k),O]-bb; m=e.mean(); c=max((e>0).sum(),(e<0).sum()); same=int((np.sign(e)==np.sign(m)).sum()); print(f'{arm:11s} {n:12s} diff vs default mean {m:+.2f} same sign {same}/8 EFFECT {abs(m)>=.5 and same>=6}', e.round(2).tolist())
print('\nA5'); a=q[(q.power=='first path')&(q.er==1)&q.kappa.isin(['old','corrected'])]; print(a.pivot_table(index=['arm','kappa'],columns='drive',values=['nees'])['nees'][O].round(2).to_string()); 
for v in('nis_r','nis_s'): print(v); print(a.pivot_table(index=['arm','kappa'],columns='drive',values=v)[O].round(3).to_string())
h=d[d.kappa.str.startswith('thin')]
for v in('nis_r','nis_s','nees','head','rej_s'): print('thinned',v); print(h.pivot_table(index=['arm','kappa'],columns='drive',values=v)[O].round(2).to_string())
print(h.groupby(['kappa','drive'])[['ks','kr','n_s','n_r']].first().unstack(0).round(0).to_string())
