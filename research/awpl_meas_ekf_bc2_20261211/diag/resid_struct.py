import os,sys; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from load import *; from truth import truth; from model import *
M=Model(ST,'M5'); D=[]
for run in ['B','C2']:
    Tr,_=truth(run); X=txn(run); X=X[(X.ok==True)&np.isfinite(X.s)].sort_values('t')
    x,y,p=(np.interp(X.t,Tr.t,v) for v in (Tr.x,Tr.y,Tr.yaw)); h,hx,hp=M.hs(x,p)
    D.append(pd.DataFrame(dict(run=run,t=X.t.values,dx=x-AXd,dy=y-AYd,psi=p,s=X.s.values,h=h,hp=hp,e=X.s.values-h)))
D=pd.concat(D,ignore_index=True)
for run,g in D.groupby('run'):
    e=g.e.values; sm=pd.Series(e).rolling(15,center=True,min_periods=5).mean().values
    print(run,'resid var %.4f, slow part (15-txn mean) var %.4f -> %.0f%% of var is slow'%(e.var(),np.nanvar(sm),100*np.nanvar(sm)/e.var()))
    # heading bias implied by slow residual where heading is observable
    hb=np.rad2deg(sm/g.hp.values); ok=np.abs(g.hp.values)>0.1
    along=np.abs(np.cos(g.psi.values))>0.94
    print('   implied heading bias |slow resid / dh/dpsi|: along-corridor median %.1f deg, other %.1f deg'%(
        np.nanmedian(np.abs(hb[ok&along])),np.nanmedian(np.abs(hb[ok&~along]))))
    # repeatability: B lap structure -> same pose bin, different time
    g=g.assign(xb=np.round(g.dx/0.3),side=np.sign(g.dy).astype(int),dirn=np.sign(np.cos(g.psi)).astype(int),tb=(g.t-g.t.min())//300)
    P=g.groupby(['xb','side','dirn','tb']).e.mean().unstack('tb')
    if P.shape[1]>=2:
        c=P.dropna(thresh=2); cols=P.columns
        pairs=[(i,j) for i in range(len(cols)) for j in range(i+1,len(cols))]
        for i,j in pairs:
            m=P[[cols[i],cols[j]]].dropna()
            if len(m)>5: print('   pose-binned mean resid, time block %d vs %d: n=%d corr %.2f'%(cols[i],cols[j],len(m),np.corrcoef(m.iloc[:,0],m.iloc[:,1])[0,1]))
# does lateral offset explain it? fit dy-dependent correction on one run, test on the other
def feats(g):
    c2,s2=np.cos(2*g.psi),np.sin(2*g.psi)
    return np.c_[np.ones(len(g)),g.dy,g.dy*c2,g.dy*s2,np.abs(g.dy),np.abs(g.dy)*c2,np.abs(g.dy)*s2]
for tr,te in [('B','C2'),('C2','B')]:
    A=D[D.run==tr]; Bt=D[D.run==te]
    w,*_=np.linalg.lstsq(feats(A),A.e,rcond=None)
    print('dy-term fit on %s -> test %s: resid rms %.3f -> %.3f; in-sample %.3f -> %.3f'%(tr,te,
        np.sqrt(np.mean(Bt.e**2)),np.sqrt(np.mean((Bt.e-feats(Bt)@w)**2)),np.sqrt(np.mean(A.e**2)),np.sqrt(np.mean((A.e-feats(A)@w)**2))))
# residual near sweep line vs off
for run,g in D.groupby('run'):
    for lo,hi in [(0,0.15),(0.15,0.35),(0.35,0.6)]:
        m=(np.abs(g.dy)>=lo)&(np.abs(g.dy)<hi)&(np.abs(g.hp)>0.1)
        if m.sum()>30: print(run,'|dy| %.2f-%.2f n=%d resid rms %.3f, |mean| by 0.3m x-bin %.3f'%(lo,hi,m.sum(),np.sqrt(np.mean(g.e[m]**2)),
            g[m].groupby(np.round(g.dx[m]/0.3)).e.mean().abs().median()))
