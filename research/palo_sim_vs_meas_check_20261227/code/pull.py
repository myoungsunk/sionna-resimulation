import sys; sys.path.insert(0, __import__('os').environ['RERUN_CODE'])
from run3 import *
def pull(e,x,yaw,t,M,T):
    H=(M.hs(x,yaw+.01)-M.hs(x,yaw-.01))/.02; k=np.isfinite(e); g=((t-t[0])//T).astype(int); n=np.bincount(g[k],H[k]*e[k]); d=np.bincount(g[k],H[k]**2); d2=d>np.median(d)*.2; return np.rad2deg(np.sqrt(np.mean((n[d2]/d[d2])**2)))
for r in SPL:
    q=gen.slots(r); x,yaw,t=q.x.values,q.yaw.values,q.t.values; c=gen.fit(*SPL[r]); a,b,tap,_=gen.power(r,0); s0=np.where(tap,np.nan,ratio(a,b)); Mr=calibrate(*synth(c,'raw'),ks=KS6)[0]
    for T in (30,60,120):
        v=[pull(gen.generate(r,0,i,c).s.values-(M:=calibrate(*synth(c,'gen',i))[0]).hs(x,yaw),x,yaw,t,M,T) for i in range(6)]
        print(r,T,'real %.1f R0 %.1f 4A %.1f [%.1f-%.1f]'%(pull(q.s.values-M_C6.hs(x,yaw),x,yaw,t,M_C6,T),pull(s0-Mr.hs(x,yaw),x,yaw,t,Mr,T),np.median(v),min(v),max(v)))
