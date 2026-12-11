"""Sanity check of txn time alignment and geometry: range and s residual vs truth for time lags (s)."""
import os,sys,numpy as np; sys.path.insert(0,'/home/claude/meas')
import load
from model import AXd,AYd
from truth import truth
H=1.568
for spec in sys.argv[1:]:
    root,run=spec.split(':'); load.ROOT=root
    Tr,d=truth(run); X=load.txn(run); X=X[X.ok==True]
    r=X.range_direct_m.values; t=X.t.values; ok=np.isfinite(r)&(r<15)
    out=[]
    for lag in np.arange(-2,2.01,0.25):
        x=np.interp(t+lag,Tr.t,Tr.x); y=np.interp(t+lag,Tr.t,Tr.y); g=np.sqrt((x-AXd)**2+(y-AYd)**2+H**2)
        e=(r-g)[ok]; out.append((lag,np.median(np.abs(e-np.median(e)))))
    best=min(out,key=lambda z:z[1])
    x=np.interp(t,Tr.t,Tr.x); y=np.interp(t,Tr.t,Tr.y); g=np.sqrt((x-AXd)**2+(y-AYd)**2+H**2); e=(r-g)[ok]
    print(f'{run:15s} n {ok.sum():5d} rng resid med {np.median(e):+.3f} MAD {np.median(np.abs(e-np.median(e))):.3f}  best lag {best[0]:+.2f} s (MAD {best[1]:.3f}) | lag0 {out[8][1]:.3f}  tTr {Tr.t.min():.1f}..{Tr.t.max():.1f} tX {t.min():.1f}..{t.max():.1f}  rng range {r[ok].min():.2f}..{r[ok].max():.2f} geo {g.min():.2f}..{g.max():.2f}')
