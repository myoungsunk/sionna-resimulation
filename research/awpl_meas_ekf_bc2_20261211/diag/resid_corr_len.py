"""Correlation length of the s residual in travelled distance and heading change (drive data, truth poses)."""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from load import *; from truth import truth; from model import *
M=Model(ST,'M5')
for run in ['B','C2']:
    Tr,_=truth(run); X=txn(run); X=X[(X.ok==True)&np.isfinite(X.s)].sort_values('t')
    x,y,p=(np.interp(X.t,Tr.t,v) for v in (Tr.x,Tr.y,Tr.yaw)); e=X.s.values-M.hs(x,p)[0]
    d=np.r_[0,np.cumsum(np.hypot(np.diff(x),np.diff(y)))]; ps=np.unwrap(p); n=len(e); ev=e-e.mean()
    # pairs within 60 txn
    I,J=np.triu_indices(n,1); keep=(J-I)<=80; I,J=I[keep],J[keep]
    dd=np.abs(d[J]-d[I]); dp=np.rad2deg(np.abs(ps[J]-ps[I])); pr=ev[I]*ev[J]/ev.var()
    print(run,'corr vs travelled distance (|dpsi|<3 deg):',' '.join('%.2fm:%.2f'%(a,pr[(dd>=a)&(dd<b)&(dp<3)].mean()) for a,b in [(0,0.02),(0.02,0.05),(0.05,0.1),(0.1,0.2),(0.2,0.4),(0.4,0.8),(0.8,1.6)]))
    print(run,'corr vs heading change (dist<0.05 m):',' '.join('%gdeg:%.2f'%(a,pr[(dp>=a)&(dp<b)&(dd<0.05)].mean()) if ((dp>=a)&(dp<b)&(dd<0.05)).sum()>50 else '%gdeg:-'%a for a,b in [(0,2),(2,5),(5,10),(10,20),(20,40),(40,90)]))
