"""s measured vs M5 model at truth pose: bias, rms, correlation and LS slope (sign/scale check across hardware revisions)."""
import os,sys,numpy as np; sys.path.insert(0,'/home/claude/meas')
import load
from truth import truth
from model import Model,ST,AXd
for spec in sys.argv[1:]:
    root,run=spec.split(':'); load.ROOT=root
    Tr,d=truth(run); X=load.txn(run); X=X[(X.ok==True)&np.isfinite(X.s)]
    x=np.interp(X.t,Tr.t,Tr.x); p=np.interp(X.t,Tr.t,Tr.yaw); s=X.s.values; m=Model(ST,'M5').hs(x,p)[0]
    k=np.abs(x-AXd)<2.5; sl=np.polyfit(m[k],s[k],1)
    print(f'{run:14s} n {k.sum():5d} s mean {s[k].mean():+.3f} model mean {m[k].mean():+.3f} bias {np.mean(s[k]-m[k]):+.3f} rms {np.sqrt(np.mean((s[k]-m[k])**2)):.3f} corr {np.corrcoef(s[k],m[k])[0,1]:+.2f} slope {sl[0]:+.2f} s std {s[k].std():.3f} model std {m[k].std():.3f}  yaw range {np.rad2deg(np.ptp(p)):.0f} deg')
    dp=np.deg2rad(1.0); sens=np.abs(Model(ST,'M5').hs(x,p+dp)[0]-Model(ST,'M5').hs(x,p-dp)[0])/2  # |ds/dpsi| per degree
    print(f'   median |ds/dpsi| {np.median(sens[k]):.4f} per deg; share of txn with |ds/dpsi|<0.005/deg {np.mean(sens[k]<0.005):.2f}')
