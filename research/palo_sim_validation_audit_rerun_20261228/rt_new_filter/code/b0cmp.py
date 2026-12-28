import pandas as pd, numpy as np
O=['Loop','Zigzag','B','b_seam055','c2a','c2s','c2orig','c2t']; T=[]
for v in('v2','v3'):
    r=pd.read_csv(f'../{v}/res/b0.csv'); r['world']=r.s_world+'x'+r.r_world; g=r.groupby(['world','arm','drive'])[['head','xy']].median(); M=g.loc['S0xR0']
    for (w,a),q in g.groupby(level=[0,1]):
        q=q.droplevel([0,1]).loc[O]; m=M.loc[a.replace(' other kappa','')].loc[O]; d=dict(run={'v2':'old','v3':'new'}[v],world=w,arm=a)
        for c,t in(('head',.5),('xy',3.)):
            ok=(q[c]-m[c]).abs()<=np.maximum(t,.15*m[c]); d|={c+'_mean':q[c].mean(),c+'_measured':m[c].mean(),c+'_inside':ok.sum()}
        d['drives']=q['head'].round(2).tolist(); d['outside_heading']=[o for o in O if abs(q['head'][o]-m['head'][o])>max(.5,.15*m['head'][o])]; T.append(d)
    print(v,'S1 kappa_s',r[(r.arm=='DR+range+s')&(r.s_world=='S1')].groupby('drive').ks.median().round(1).to_dict())
t=pd.DataFrame(T).sort_values(['world','arm','run']); t.to_csv('res/B0_OLD_vs_NEW.csv',index=False); pd.set_option('display.width',260,'display.max_columns',30,'display.max_colwidth',90); print(t.round(2).to_string(index=False))
a,b=(np.load(f'../{v}/res/b0_resid_B.npz')['d'] for v in('v2','v3')); print('same draws',np.nanmax(np.abs(a-b)))
