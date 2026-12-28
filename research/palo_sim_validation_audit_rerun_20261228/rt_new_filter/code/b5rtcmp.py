import pandas as pd, numpy as np
D={}
for v in('old','new'):
    a,b=(pd.read_csv(f'res/b5rt_{v}_{w}_judge.csv').query('best') for w in('S1','S2')); m=a.merge(b,on=['arm','level','kappa'],suffixes=('_S1','_S2'))
    q=m[['arm','level','kappa']].copy()
    for c in('head','xy'):
        q[c]=m[c+'_S1']
        for w in('S1','S2'): q[f'{c}_gain_{w}']=m[f'{c}_gain_{w}']; q[f'{c}_wins_{w}']=m[f'{c}_wins_{w}']; q[f'{c}_{w}']=m[f'{c}_verdict_{w}']
        q[c+'_conclusion']=np.where((m[c+'_verdict_S1']==m[c+'_verdict_S2']),m[c+'_verdict_S1'],'none')
    D[v]=q
t=D['old'].merge(D['new'],on=['arm','level'],suffixes=('_old','_new'))
for c in('head','xy'): t[c+'_changed']=t[c+'_conclusion_old']!=t[c+'_conclusion_new']
t.to_csv('res/B5_RT_OLD_vs_NEW.csv',index=False); pd.set_option('display.width',280,'display.max_columns',60,'display.max_rows',99)
for c in('head','xy'): print(t[['arm','level','kappa_old','kappa_new']+[f'{c}_{v}' for v in('old','new')]+[f'{c}_{k}_{v}' for v in('old','new') for k in('gain_S1','wins_S1','gain_S2','wins_S2','S1','S2','conclusion')]+[c+'_changed']].round(2).to_string(index=False))
for v in('old','new'):
    for a in('phi','beta'):
        q=D[v][(D[v].arm==a)&D[v].level.str.startswith('bias')]; x=q.level.str.split().str[1].astype(float).values
        for c in('head','xy'):
            for w in('S1','S2'):
                y=q[f'{c}_gain_{w}'].values; i=np.flatnonzero((y[:-1]<0)&(y[1:]>=0)); print(v,a,c,w,[round(x[k]-y[k]*(x[k+1]-x[k])/(y[k+1]-y[k]),2) for k in i])
