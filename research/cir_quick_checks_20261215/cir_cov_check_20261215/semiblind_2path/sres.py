import os,sys,warnings; warnings.filterwarnings('ignore'); exec(open('sb.py').read())
F=pickle.load(open(f'fits_{WA}_{WB}.pkl','rb'))
Pt=pd.read_pickle('/home/user/work/cirq/pose_tab2.pkl')
D3=pd.read_pickle('/home/user/work/cirq/probe_feats3.pkl'); sh=D3.groupby(['sha','port'])[['sh0','sh2']].median().unstack('port')
Q=P.copy(); Q['sh0_d']=(sh[('sh0','A')]-sh[('sh0','B')]).reindex(Q.raw_sha256).values; Q['sh2_d']=(sh[('sh2','A')]-sh[('sh2','B')]).reindex(Q.raw_sha256).values
def posefeat(key,tag):
    G=F[key]; d=pd.DataFrame({'pose':meta.pose,'port':meta.port,'p1':np.abs(G['a'][:,0])**2,'r':G['a'][:,1]/G['a'][:,0]})
    a=d.groupby(['pose','port']).agg(p1=('p1','mean'),lr=('r',lambda z:np.log(np.median(np.abs(z)))),u=('r',lambda z:np.mean(z/np.abs(z)))).unstack('port')
    Q['sdir_'+tag]=((a.p1.A-a.p1.B)/(a.p1.A+a.p1.B)).values; Q['lrd_'+tag]=(a.lr.A-a.lr.B).values
    ph=np.angle((a.u.A/a.u.B).values); Q['c_'+tag]=np.cos(ph); Q['s_'+tag]=np.sin(ph)
posefeat('SB-G2 G2','g2'); posefeat('SB-L1 L1','l1')
d=pd.DataFrame({'pose':meta.pose,'port':meta.port,'p1':np.abs(F['SB-L1 L1']['a'][:,0])**2})
print('corr s_PRIMARY vs s_dir(L1 amp) %.3f, vs s_dir(G2 direct) %.3f'%(np.corrcoef(Q.s_PRIMARY,Q.sdir_l1)[0,1],np.corrcoef(Q.s_PRIMARY,Q.sdir_g2)[0,1]))
def loso(cols):
    out=np.zeros(len(Q))
    for st in Q.station.unique():
        tr=Q[Q.station!=st]; Xc=tr[cols].values; mu=Xc.mean(0); sd=Xc.std(0)+1e-12
        X=np.c_[np.ones(len(tr)),(Xc-mu)/sd]; c=np.linalg.solve(X.T@X+1e-3*np.eye(X.shape[1]),X.T@tr.e_loso.values)
        m=(Q.station==st).values; out[m]=np.c_[np.ones(m.sum()),(Q.loc[m,cols].values-mu)/sd]@c
    e=Q.e_loso-out; return ' '.join('%s %.3f'%(z,np.sqrt(np.mean(e[Q.zone==z]**2))) for z in ('near','mid','far'))
print('none            ',' '.join('%s %.3f'%(z,np.sqrt(np.mean(Q.e_loso[Q.zone==z]**2))) for z in ('near','mid','far')))
for nm,cols in [('s only',['s_PRIMARY']),('s+shape(prev)',['s_PRIMARY','sh0_d','sh2_d']),
                ('s+ s_dir G2',['s_PRIMARY','sdir_g2']),('s+ 2path feats',['s_PRIMARY','sdir_g2','lrd_g2','c_g2','s_g2']),
                ('s+ s_dir L1',['s_PRIMARY','sdir_l1']),
                ('s+shape+2path',['s_PRIMARY','sh0_d','sh2_d','sdir_g2','lrd_g2','c_g2','s_g2'])]:
    print('%-16s'%nm,loso(cols))
