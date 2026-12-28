import os,sys,numpy as np,pandas as pd,pickle
src=open('/home/user/work/r30w/rc/sweep_cal.py').read().split('OUTD={}')[0]
exec(compile(src,'sweep_cal.py','exec'))
o=build('PRIMARY'); STc=o['ST']; tq=o['tq']; print('kappa code %.3f rho %.4f'%(o['kappa'],o['rho']))
seqs={'M4':[],'M5':[]}
for mk in ('M4','M5'):
  for i,r in STc.iterrows():
    Mi=Model(STc.drop(i).reset_index(drop=True),mk); tt=tq[tq.new_name==r.station].sort_values(['rf_dir','txn'])
    tt=tt.assign(e=tt.s.values-Mi.hs(tt.dx_m.values+AXd,np.deg2rad(tt.psi_deg.values))[0])
    for _,g in tt.groupby('rf_dir'): seqs[mk].append((g.txn.values,g.e.values))
L=[len(e) for _,e in seqs['M4']]; print('poses',len(L),'txn/pose median',np.median(L),'min',min(L),'max',max(L))
dtx=np.concatenate([np.diff(t) for t,_ in seqs['M4']]); print('txn index step counts',pd.Series(dtx).value_counts().head().to_dict())
def acf(seq,lag,demean=False):
    a=[];b=[]
    for _,e in seq:
        if demean: e=e-e.mean()
        if len(e)>lag: a+=list(e[:-lag]); b+=list(e[lag:])
    return np.corrcoef(a,b)[0,1],len(a)
R={}
for mk in ('M4','M5'):
  for lag in range(1,15):
    c,n=acf(seqs[mk],lag); cd,_=acf(seqs[mk],lag,True); R[(mk,lag)]=c
    print(mk,'lag',lag,'rho %.4f n %d kappa %.2f | pose-demeaned rho %.3f'%(c,n,(1+c)/(1-c),cd))
pickle.dump(dict(seqs=seqs,R=R),open('/home/user/work/rv/dec/kk.pkl','wb'))
