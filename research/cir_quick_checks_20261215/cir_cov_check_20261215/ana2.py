import numpy as np, pandas as pd
from scipy import stats
D=pd.read_pickle('probe_feats2.pkl'); D=D[np.isfinite(D.fp_rc)]
T=pd.read_pickle('pose_tab.pkl')[['raw_sha256','station','dx_m','psi_deg','zone','s_PRIMARY','e_loso','e_in']]
n=D.rxpacc.astype(float)**2
for k in ('Efp','Elate','Enear','Etail'): D['L'+k[1:]]=10*np.log10(D[k]/n+1e-6)
F=['Ltail','Lnear','Lfp','drms_late','rise','kurt','fp_rc']
f=D.groupby(['sha','port'])[F].median().unstack('port'); f.columns=[a+'_'+b for a,b in f.columns]
for k in F: f[k+'_d']=f[k+'_A']-f[k+'_B']
f['tail2fp_m']=((f.Ltail_A-f.fp_rc_A)+(f.Ltail_B-f.fp_rc_B))/2
P=T.merge(f,left_on='raw_sha256',right_index=True)
print('spearman signed e_loso:')
for k in ['Ltail_d','Lnear_d','Lfp_d','fp_rc_d','drms_late_d','rise_d','kurt_d']:
    r=[stats.spearmanr(P[k],P.e_loso)[0]]+[stats.spearmanr(g[k],g.e_loso)[0] for z,g in P.groupby('zone')]
    print('  %-12s all %.3f far %.3f mid %.3f near %.3f'%(k,*r))
print('corr Lfp_d (CIR fp window) vs fp_rc_d (chip fp):',np.corrcoef(P.Lfp_d,P.fp_rc_d)[0,1].round(3))
def loso(cols,y='e_loso',lam=1e-3):
    out=np.zeros(len(P))
    for s,g in P.groupby('station'):
        tr=P[P.station!=s]; X=np.c_[np.ones(len(tr)),tr[cols].values]; mu=X[:,1:].mean(0); sd=X[:,1:].std(0)+1e-9
        Xs=np.c_[np.ones(len(tr)),(X[:,1:]-mu)/sd]; c=np.linalg.solve(Xs.T@Xs+lam*np.eye(Xs.shape[1]),Xs.T@tr[y].values)
        Xg=np.c_[np.ones(len(g)),(g[cols].values-mu)/sd]; out[P.index.get_indexer(g.index)]=Xg@c
    return out
P=P.reset_index(drop=True)
sets={'none':None,'s itself (control)':['s_PRIMARY'],'tail diff only':['Ltail_d'],
      'leak-free set':['Ltail_d','drms_late_d','rise_d','kurt_d'],
      'leak-free + s':['Ltail_d','drms_late_d','rise_d','kurt_d','s_PRIMARY'],
      'all incl near/fp window':['Ltail_d','Lnear_d','Lfp_d','drms_late_d','rise_d','kurt_d','s_PRIMARY']}
rows=[]
for nm,c in sets.items():
    r=P.e_loso.values-(0 if c is None else loso(c))
    z={zz:np.sqrt(np.mean(r[P.zone==zz]**2)) for zz in ('near','mid','far')}
    rows.append((nm,round(z['near'],3),round(z['mid'],3),round(z['far'],3),round(np.sqrt(np.mean(r**2)),3)))
    P['r_'+nm]=r
print(pd.DataFrame(rows,columns=['bias features (LOSO-station)','near','mid','far','all']).to_string(index=False))
# heteroscedastic: |e| model held out
def nll(r,sig): return np.mean(0.5*np.log(2*np.pi*sig**2)+0.5*r**2/sig**2)
r=P['r_none'].values
zs=np.zeros(len(P)); fs=np.zeros(len(P))
for s,g in P.groupby('station'):
    tr=P[P.station!=s]; ix=P.index.get_indexer(g.index)
    zv=tr.groupby('zone').e_loso.apply(lambda v:np.sqrt(np.mean(v**2))); zs[ix]=zv.reindex(g.zone).values
    cols=['tail2fp_m','drms_late_A','drms_late_B','kurt_A','kurt_B']
    X=np.c_[np.ones(len(tr)),pd.get_dummies(tr.zone).values[:,:2].astype(float),tr[cols].values]; mu=X[:,3:].mean(0); sd=X[:,3:].std(0)+1e-9; X[:,3:]=(X[:,3:]-mu)/sd
    yy=np.log(tr.e_loso.values**2+1e-4); c=np.linalg.lstsq(X,yy,rcond=None)[0]
    Xg=np.c_[np.ones(len(g)),pd.get_dummies(g.zone).reindex(columns=sorted(tr.zone.unique()),fill_value=0).values[:,:2].astype(float),(g[cols].values-mu)/sd]
    v=np.exp(Xg@c)*np.exp(np.mean(yy-X@c))  # smearing
    fs[ix]=np.sqrt(v)
print('held-out Gaussian NLL zone-only %.3f vs zone+CIR-feature variance %.3f'%(nll(r,zs),nll(r,fs)))
print('spearman |e| vs predicted sigma: zone %.3f, feature %.3f'%(stats.spearmanr(np.abs(r),zs)[0],stats.spearmanr(np.abs(r),fs)[0]))
P.to_pickle('pose_tab2.pkl')
print('fs/zs quantiles',np.quantile(fs/zs,[0,.1,.5,.9,1]).round(2))
# simpler: per-zone scale times exp(beta*standardized tail2fp_m), fit by ML on train
from scipy.optimize import minimize
fs2=np.zeros(len(P))
for s,g in P.groupby('station'):
    tr=P[P.station!=s]; ix=P.index.get_indexer(g.index); cols=['tail2fp_m','drms_late_A','drms_late_B']
    mu=tr[cols].mean().values; sd=tr[cols].std().values
    Z=(tr[cols].values-mu)/sd; zi=tr.zone.map({'near':0,'mid':1,'far':2}).values; y=tr.e_loso.values
    def f(th): sig=np.exp(th[zi]+Z@th[3:]); return np.mean(np.log(sig)+0.5*y**2/sig**2)
    th=minimize(f,np.r_[np.log([.19,.2,.29]),np.zeros(len(cols))]).x
    Zg=(g[cols].values-mu)/sd; fs2[ix]=np.exp(th[g.zone.map({'near':0,'mid':1,'far':2}).values]+Zg@th[3:])
print('ML variance model held-out NLL %.3f (zone-only %.3f); spearman |e| %.3f'%(nll(r,fs2),nll(r,zs),stats.spearmanr(np.abs(r),fs2)[0]))
for z in ('near','mid','far'):
    m=(P.zone==z).values; print(z,'NLL zone %.3f feat %.3f'%(nll(r[m],zs[m]),nll(r[m],fs2[m])))
