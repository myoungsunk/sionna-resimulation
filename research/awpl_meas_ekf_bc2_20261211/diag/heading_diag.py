import os,sys; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from load import *; from truth import truth; from model import *
M4=Model(ST,'M4'); M5=Model(ST,'M5')
print(ST[['station','dx','dy','c0','a','b']].round(3).to_string())
for run in ['B','C2']:
    Tr,d=truth(run); X=txn(run); X=X[(X.ok==True)&np.isfinite(X.s)]
    x=np.interp(X.t,Tr.t,Tr.x); y=np.interp(X.t,Tr.t,Tr.y); p=np.interp(X.t,Tr.t,Tr.yaw)
    dx=x-AXd; dy=y-AYd; pw=np.rad2deg(np.angle(np.exp(1j*p)))
    print('\n==',run,len(X),'txn')
    print('dx range %.2f..%.2f (sweep %.2f..%.2f), dy pct'%(dx.min(),dx.max(),ST.dx.min(),ST.dx.max()), np.percentile(dy,[5,50,95]).round(2))
    print('heading hist (deg, 30 bins):',np.histogram(pw,bins=[-180,-150,-120,-90,-60,-30,0,30,60,90,120,150,180])[0])
    for nm,M in [('M4',M4),('M5',M5)]:
        h,hx,hp=M.hs(x,p); e=X.s.values-h; G=np.abs(hp)
        z=zidx(dx)
        print(nm,'s resid rms %.3f mean %+.3f | |dh/dpsi| median %.3f (p10 %.3f)'%(np.sqrt(np.mean(e**2)),e.mean(),np.median(G),np.percentile(G,10)))
        # single-txn heading sigma implied by packet noise alone and by full residual
        print('   implied 1-txn heading sigma: packet-only median %.1f deg, full-resid median %.1f deg'%(
            np.rad2deg(np.median(SIG_SP/G)),np.rad2deg(np.median(np.sqrt(np.mean(e**2))/G))))
        # residual vs y offset
        for lo,hi in [(-1,0.1),(0.1,0.3),(0.3,0.5),(0.5,2)]:
            m=(np.abs(dy)>=lo)&(np.abs(dy)<hi)
            if m.sum()>30: print('   |dy| %.1f-%.1f n=%4d resid rms %.3f mean %+.3f'%(max(lo,0),hi,m.sum(),np.sqrt(np.mean(e[m]**2)),e[m].mean()))
    # sensitivity along corridor headings
    a=np.interp(dx,M4.dx,M4.A); b=np.interp(dx,M4.dx,M4.B)
    along=(np.abs(np.cos(p))>0.94)
    print('along-corridor share %.2f; |dh/dpsi| along median %.3f vs cross %.3f; amp sqrt(a2+b2) median %.3f'%(
        along.mean(),np.median(np.abs(M4.hs(x,p)[2])[along]),np.median(np.abs(M4.hs(x,p)[2])[~along]),np.median(np.hypot(a,b))))
