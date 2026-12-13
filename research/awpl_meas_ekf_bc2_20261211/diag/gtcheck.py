"""GT (scan-to-reference-map ICP) vs the kit's own LiDAR fit (lidar_estimate) and RF location labels, per run.
Reports position/yaw differences and a fitted rotation between the two frames."""
import os,sys,json,numpy as np; sys.path.insert(0,'/home/claude/meas')
import load
from truth import truth
for spec in sys.argv[1:]:
    root,run=spec.split(':'); load.ROOT=root
    Tr,d=truth(run); L=load.lidar(run); L=L[L.ok]
    x=np.interp(L.t,Tr.t,Tr.x); y=np.interp(L.t,Tr.t,Tr.y); yw=np.interp(L.t,Tr.t,Tr.yaw)
    k=(L.t>=Tr.t.min())&(L.t<=Tr.t.max())
    dx=(x-L.fx)[k]; dy=(y-L.fy)[k]; dyaw=np.rad2deg(np.angle(np.exp(1j*(yw-np.unwrap(L.fyaw))[k])))
    # rotation+translation fit kit -> GT
    A=np.c_[L.fx[k],L.fy[k]]; B=np.c_[x[k],y[k]]; a0,b0=A.mean(0),B.mean(0); U,S,Vt=np.linalg.svd((A-a0).T@(B-b0)); rot=np.rad2deg(np.arctan2((Vt.T@U.T)[1,0],(Vt.T@U.T)[0,0]))
    q=lambda v:'med %+.3f p95|.| %.3f'%(np.median(v),np.percentile(np.abs(v),95))
    lab=''
    p=f'{root}/{run}/collection/capture/rf_location_labels.json'
    if os.path.exists(p):
        J=json.load(open(p)); J=J.get('labels',J) if isinstance(J,dict) else J
        lab=' labels n %d'%len(J)
    print(f'{run:14s} n {k.sum():5d} GT-kit dx {q(dx)} dy {q(dy)} m | dyaw(after delta) {q(dyaw)} deg | frame rot {rot:+.2f} deg | delta {np.rad2deg(d):+.2f} | GT x {Tr.x.min():.2f}..{Tr.x.max():.2f} y {Tr.y.min():.2f}..{Tr.y.max():.2f}{lab}')
