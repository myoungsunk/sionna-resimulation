"""B6 and A3: 6 of 8 drives against 5 of 6 routes, stored values, stepwise medians"""
import pandas as pd, numpy as np
O=['Loop','Zigzag','B','b_seam055','c2a','c2s','c2orig','c2t']; RT={'B':'Loop','c2orig':'Zigzag'}; rt=lambda x: x.groupby(lambda n: RT.get(n,n)).mean(); D='/mnt/project-files/sim_validation_20261228/results'; R=[]
med=lambda d,k: d.groupby(k+['set'])['head'].median().groupby(k).median()
def add(test,cond,m,key,base=None,hurt=True):
    h8=h6=u8=u6=True; r=dict(test=test,cond=cond)
    for w in('W1','W2'):
        e=(m[(*key,'W1','DR+range')].loc[O]-m[(*key,w,'DR+range+s')].loc[O]); q=rt(e); b=m[(*key,w,'DR+range+s')].loc[O]-m[(*base,w,'DR+range+s')].loc[O]
        h8&=e.mean()>0 and (e>0).sum()>=6; h6&=q.mean()>0 and (q>0).sum()>=5; u8&=b.mean()>1; u6&=rt(b).mean()>1; r|={w+'_8':f'{e.mean():+.2f} {(e>0).sum()}/8',w+'_6':f'{q.mean():+.2f} {(q>0).sum()}/6'}
    R.append(r|dict(helps8=h8,helps6=h6,hurts8=u8,hurts6=u6))
d=pd.read_csv(D+'/b6_speed.csv.gz'); m=med(d,['speed','interval','world','arm','drive'])
for v in sorted(d.speed.unique()):
    for T in sorted(d.interval.unique()): add('one pass',f'{v} m/s, {T} s',m,(v,T),(.02,.3))
d=pd.read_csv(D+'/b7.csv.gz'); d['skew']=d['skew'].astype(str); m=med(d,['speed','interval','skew','world','arm','drive'])
for v in sorted(d.speed.unique()):
    for T in sorted(d.interval.unique()): add('equal time',f'{v} m/s, {T} s',m,(v,T,'32 ms'),(.02,T,'32 ms'))
d=pd.read_csv(D+'/b6_body.csv.gz'); m=med(d,['dx','person','world','arm','drive'])
for x in sorted(d.dx.unique()): add('person',f'dx {x} m',m,(x,'person'),(x,'no person'))
r=pd.DataFrame(R); r['changed']=(r.helps8!=r.helps6)|(r.hurts8!=r.hurts6); r.to_csv('res/B6_routes.csv',index=False); pd.set_option('display.width',250); print(r.to_string(index=False))
d=pd.read_csv('/home/user/w/v2/res/a3a5.csv'); q=d[~d.kappa.str.startswith('thin')]; t=q.pivot_table(index=['arm','power','er','kappa'],columns='drive',values='head')[O]; A=[]
for n,k in(('total power',('total',1,'corrected')),('e_r off',('first path',0,'corrected')),('no kappa',('first path',1,'1')),('old kappa',('first path',1,'old')),('no kappa_s',('first path',1,'ks=1, kr corr')),('no kappa_r',('first path',1,'ks corr, kr=1'))):
    for arm in('DR+range+s','DR+range'):
        e=t.loc[(arm,*k)]-t.loc[(arm,'first path',1,'corrected')]; g=rt(e); s8=int((np.sign(e)==np.sign(e.mean())).sum()); s6=int((np.sign(g)==np.sign(g.mean())).sum()); A.append(dict(arm=arm,factor=n,mean8=e.mean(),same8=s8,effect8=abs(e.mean())>=.5 and s8>=6,mean6=g.mean(),same6=s6,effect6=abs(g.mean())>=.5 and s6>=5))
a=pd.DataFrame(A); a['changed']=a.effect8!=a.effect6; a.to_csv('res/A3_routes.csv',index=False); print(a.round(2).to_string(index=False))
