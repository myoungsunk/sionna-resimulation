import sys, numpy as np
sys.dont_write_bytecode=True
import common as cm
fw=cm.forward(); l3=cm.model_cb(fw)
for run in ('A1_R19B','A2_R19B','A2_R20'):
    U,rf,T,(lo,hi),_=cm.load(run,2.3); s=rf.s.to_numpy(float); k=np.isfinite(s); t=rf.t.to_numpy()[k]; g=cm.gt(T,t)
    e=s[k]-l3(g[:,0],g[:,1],g[:,2])[0]; h=1e-3; ap=(l3(g[:,0],g[:,1],g[:,2]+h)[0]-l3(g[:,0],g[:,1],g[:,2]-h)[0])/(2*h)
    # 닫힌 꼴 단순회귀: e = c + delta*a_psi
    d=np.cov(ap,e,bias=True)[0,1]/ap.var(); r2=np.corrcoef(ap,e)[0,1]**2
    b=((t-t[0])//30).astype(int); rng=np.random.default_rng(5); bs=[]
    for _ in range(2000):
        i=np.concatenate([np.flatnonzero(b==p) for p in rng.integers(0,b.max()+1,b.max()+1)]); bs.append(np.cov(ap[i],e[i],bias=True)[0,1]/ap[i].var())
    print(run,'n',len(e),'delta %.2f deg  r2 %.3f  30s-block CI [%.1f, %.1f]'%(np.degrees(d),r2,*np.degrees(np.quantile(bs,[.025,.975]))))
