import pandas as pd, numpy as np
O=['Loop','Zigzag','B','b_seam055','c2a','c2s','c2orig','c2t']; T=[]
for f in('b5_step2','b5_sweep'):
    o,n=(pd.read_csv(f'../{v}/res/{f}_judge.csv') for v in('v2','v3')); o,n=(q[q.best] for q in(o,n))
    m=o.merge(n,on=['arm','level'],suffixes=('_old','_new'))
    for c in('head','xy'):
        x=m[['arm','level','kappa_old','kappa_new']+[f'{c}{s}_{v}' for v in('old','new') for s in('','_gain','_lo','_hi','_wins','_verdict')]].copy(); x.columns=['arm','level','kappa_old','kappa_new']+[f'{s}_{v}' for v in('old','new') for s in('mean','gain','lo','hi','drives_s_better','verdict')]; x.insert(0,'metric',c); x.insert(0,'table',f); x['changed']=x.verdict_old!=x.verdict_new; T.append(x)
t=pd.concat(T); t.to_csv('res/OLD_vs_NEW.csv',index=False); pd.set_option('display.width',250,'display.max_rows',300,'display.max_columns',30); print(t.drop(columns=['table']).round(2).to_string(index=False))
