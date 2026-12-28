import numpy as np, pandas as pd
D=pd.read_pickle('probe_feats3.pkl'); D=D[np.isfinite(D.fp_rc)]; D['w']=10**(D.fp_rc/10)
P=pd.read_pickle('pose_tab2.pkl')
S=['sh0','sh2','sh3','sh4']
# pose-level shape
g=D.groupby(['sha','port'])[S].median().unstack('port'); g.columns=[a+'_'+b for a,b in g.columns]
for k in S: g[k+'_d']=g[k+'_A']-g[k+'_B']
P=P.merge(g,left_on='raw_sha256',right_index=True).reset_index(drop=True)
# txn-level
t=D.groupby(['sha','txn','port']).agg(w=('w','mean'),**{k:(k,'mean') for k in S}).unstack('port').dropna()
T=pd.DataFrame({'s':(t[('w','A')]-t[('w','B')])/(t[('w','A')]+t[('w','B')])})
for k in S: T[k+'_d']=t[(k,'A')]-t[(k,'B')]
T=T.reset_index().merge(P[['raw_sha256','station','zone','s_PRIMARY','e_loso']],left_on='sha',right_on='raw_sha256')
T['pred']=T.s_PRIMARY-T.e_loso  # model prediction at pose
T['e']=T.s-T.pred
cols=['s']+[k+'_d' for k in S]
print('within-pose / between-pose std of sh0_d: %.3f / %.3f'%(T.groupby('sha').sh0_d.std().median(),P.sh0_d.std()))
out=np.zeros(len(T)); outp=np.zeros(len(T))
for st,gp in P.groupby('station'):
    tr=P[P.station!=st]; Xc=tr[['s_PRIMARY']+[k+'_d' for k in S]].values; mu=Xc.mean(0); sd=Xc.std(0)
    X=np.c_[np.ones(len(tr)),(Xc-mu)/sd]; c=np.linalg.solve(X.T@X+1e-3*np.eye(X.shape[1]),X.T@tr.e_loso.values)
    m=(T.station==st).values; Xt=np.c_[np.ones(m.sum()),(T.loc[m,cols].values-mu)/sd]; out[m]=Xt@c
    # pose-mean features applied to each txn (upper bound with averaging)
    gp2=T.loc[m].merge(P[['raw_sha256','s_PRIMARY']+[k+'_d' for k in S]],on='raw_sha256',suffixes=('','_p'))
    Xp=np.c_[np.ones(m.sum()),(gp2[['s_PRIMARY_p']+[k+'_d_p' for k in S]].values-mu)/sd]; outp[m]=Xp@c
T['ec']=T.e-out; T['ecp']=T.e-outp
def lag1(col):
    pr=[]
    for _,g in T.sort_values('txn').groupby('sha'): v=g[col].values; pr+=list(zip(v[:-1],v[1:]))
    A=np.array(pr); return np.corrcoef(A[:,0],A[:,1])[0,1]
for col,nm in (('e','none'),('ec','per-txn features'),('ecp','pose-avg features')):
    print('%-18s'%nm,' '.join('%s %.3f'%(z,np.sqrt(np.mean(T.loc[T.zone==z,col]**2))) for z in ('near','mid','far')),' lag1 rho %.3f kappa %.2f'%(lag1(col),(1+lag1(col))/(1-lag1(col))))
