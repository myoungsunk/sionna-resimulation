import pandas as pd, numpy as np; pd.set_option('display.width',250)
r=pd.read_csv('/home/user/w/v3/res/b0.csv'); DRV=['Loop','Zigzag','B','b_seam055','c2a','c2s','c2orig','c2t']
r['world']=r.s_world+'x'+r.r_world; g=r.groupby(['world','arm','drive'])[['head','xy','mean','h2','nees','nis_r','nis_s','ks','kr']].median(); M=g.loc['S0xR0']; tol=lambda m,a: np.maximum(a,.15*m)
dr=M.loc['DR']
def tab(w,arm,v,a):
    s,m=g.loc[(w,arm),v].loc[DRV],M.loc[arm,v].loc[DRV]; q=r[(r.world==w)&(r.arm==arm)].groupby('drive')[v]; lo,hi=q.quantile(.05)[DRV],q.quantile(.95)[DRV]; return pd.DataFrame(dict(sim=s,meas=m,diff=s-m,tol=tol(m,a),ok=(s-m).abs()<=tol(m,a),lo=lo,hi=hi,inband=(m>=lo)&(m<=hi)))
print('measured'); print(M[['head','xy','mean','nees','nis_r','nis_s','ks','kr']].unstack(0).loc[DRV][['head','xy']].round(2).to_string())
for w in ('S2xR1','S1xR0','S1xR1','S2xR0','S0xR1'):
    print('\n=====',w); ok={}
    for arm in ('DR+range','DR+range+s'):
        rw=w[-2:]; src=w if arm=='DR+range+s' else ('S0x'+rw)
        for v,a in (('head',.5),('xy',3.)): t=tab(src,arm,v,a); ok[arm,v]=t; print(arm,v,'inside tol',int(t.ok.sum()),'/8; in band',int(t.inband.sum()),'/8; mean sim %.2f meas %.2f'%(t.sim.mean(),t.meas.mean())); print(t.round(2).T.to_string())
    c1=all(ok[k].ok[d] for k in ok for d in ('Loop','Zigzag')); o=lambda f:[tuple(np.argsort([dr['head'][d],f('DR+range')[d],f('DR+range+s')[d]])) for d in ('Loop','Zigzag')]; os,om=o(lambda a:ok[a,'head'].sim),o(lambda a:ok[a,'head'].meas); c3=int(ok['DR+range+s','head'].ok.sum()); print('TEST1',c1,'TEST2',os==om,os,om,'TEST3',c3,'/8 ->','PASS' if c1 and os==om and c3>=6 else 'NOT PASSED')
print('\nmean signed heading error'); print(r[r.arm=='DR+range+s'].groupby(['world','drive'])['mean'].median().unstack().loc[:,DRV].round(2).to_string()); print(r[r.arm=='DR+range'].groupby(['world','drive'])['mean'].median().unstack().loc[:,DRV].round(2).to_string())
print('nis,nees +s'); print(r[r.arm=='DR+range+s'].groupby(['world','drive'])[['nis_r','nis_s','nees']].median().unstack().round(2).to_string())
