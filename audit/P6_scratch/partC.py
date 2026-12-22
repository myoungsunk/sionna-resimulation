# audit: estimator sensitivity (pairwise Pearson vs P6 normalisation), gap-aware AR(1) innovations, pair_leg effect, clock flags
import numpy as np, pandas as pd
from scipy.stats import chi2
R='research/pol_heading_causal_20261221/P6/results/'; d=pd.read_csv(R+'residuals_states.csv',float_precision='round_trip')
def grid(g,c='e63'):
    x=np.full(g.slot.max()+1,np.nan); x[g.slot]=g[c]-g[c].mean(); return x
def pear(x,k):
    a,b=x[k:],x[:-k]; m=np.isfinite(a*b); return np.corrcoef(a[m],b[m])[0,1]
def p6(x,k): return np.nanmean(x[k:]*x[:-k])/np.nanmean(x**2)
for run,g in d.groupby('run',sort=False):
    x=grid(g); r1=p6(x,1); u=x[1:]-r1*x[:-1]   # keep NaN: gap-aware
    uc=u-np.nanmean(u); v=np.nanmean(uc**2); ru=np.array([np.nanmean(uc[k:]*uc[:-k])/v for k in range(1,21)]); nu=np.isfinite(u).sum(); Q=nu*(nu+2)*np.sum(ru**2/(nu-np.arange(1,21)))
    leg=g.groupby('pair_leg').e63.mean(); gl=g.assign(e2=g.e63-g.pair_leg.map(leg)); x2=grid(gl,'e2')
    st=g[g.state=='still']; 
    print(run,'P6 r1,r2,r10 %.3f %.3f %.3f'%(r1,p6(x,2),p6(x,10)),'| Pearson r1,r2,r10 %.3f %.3f %.3f'%(pear(x,1),pear(x,2),pear(x,10)),'| gap-aware innov lag1 %.3f LB20 %.0f p %.1e (n=%d)'%(ru[0],Q,chi2.sf(Q,19),nu),'| leg means',leg.round(4).to_dict(),'r1 after leg-demean %.3f'%p6(x2,1),'| missing-slot frac %.3f'%(1-len(g)/len(x)), '| isolated obs', int(((g.slot.diff()!=1)&(g.slot.diff(-1)!=-1)).sum()))
# AR(1)+white-noise (nugget) check: does r(k)=c*phi^k for k>=1 fit lags 1..10? crude
for run,g in d.groupby('run',sort=False):
    x=grid(g); r=np.array([pear(x,k) for k in range(1,34)]); print(run,'Pearson acf at 0.3,0.6,0.9,3,6,9.9 s:',r[[0,1,2,9,19,32]].round(3))
# clock flags
S='meas_ffd_ekf_results/phase2_short_cache/'
for run in ('A1_R19B','A2_R19B','A2_R20','C2S_R20','S1_R18','S2_R18'):
    rf=pd.read_csv(S+f'{run}/rf_txn_{run}.csv'); v=rf[rf.s.notna()]; print(run,'clock_gate_pass',v.clock_gate_pass.value_counts().to_dict(),'rf_time_usable',v.rf_time_usable.value_counts().to_dict(),'sessions',v.session.nunique(),'fit_gap_s max',v.fit_gap_s.max())
# still seg count / length
print(d[d.state=='still'].groupby(['run','seg']).size().groupby('run').agg(['count','median','max']))
# revisit geography: where are r>=2 pairs
b=pd.read_csv(R+'revisit_blocks.csv'); print(b.groupby('kind').r_m.describe().round(2)); print('cross_run r>=3m share',(b[b.kind=='cross_run'].r_m>=3).mean(), 'distinct blocks used (cross):',len(set(zip(b.ra,b.ba))|set(zip(b.rb,b.bb))))
c=b[b.kind=='cross_run']; print('cross-run corr leaving out per-run-pair mean:',np.corrcoef(c.ea-c.groupby(['ra','rb']).ea.transform('mean'),c.eb-c.groupby(['ra','rb']).eb.transform('mean'))[0,1])
for z,x in (('r<2',c[c.r_m<2]),('r>=2',c[c.r_m>=2])): print(z,'within-run-pair corr',np.corrcoef(x.ea-x.groupby(['ra','rb']).ea.transform('mean'),x.eb-x.groupby(['ra','rb']).eb.transform('mean'))[0,1],'n',len(x))
print('s5 NaN outside B/C2:',d[~d.run.isin(['B','C2'])].s5.isna().all())
