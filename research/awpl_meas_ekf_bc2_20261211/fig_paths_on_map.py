"""GT paths (scan-to-reference-map ICP) of B, C2 and the seven 2026-12-11 short-route drives, drawn on the reference LiDAR map
(drive / P01 frame: map minus (REAR0, LAT0)). Anchor at its drive-frame position."""
import os,sys,numpy as np,matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import load
from model import AXd,AYd,REAR0,LAT0
from truth import truth
MAP=np.load(os.environ['MAP_NPZ'])['xy_m']-np.array([REAR0,LAT0])
RUNS=[('B',os.environ['BC2_ROOT'],os.environ['BC2_WORK'],'B (R13)'),('C2',os.environ['BC2_ROOT'],os.environ['BC2_WORK'],'C2 (R13)')]+\
     [(r,os.environ['SR_ROOT'],os.environ['SR_WORK'],r) for r in 'S1_R18,S2_R18,A1_R19B,A2_R19B,A2_R20,C2S_R20,B_SEAM055_R20'.split(',')]
fig,ax=plt.subplots(5,2,figsize=(13,9.2),sharex=True,sharey=True); ax=ax.ravel()
cols=plt.cm.tab10(np.arange(10))
for i,(run,root,work,lab) in enumerate(RUNS):
    load.ROOT=root; os.environ['WORK']=work; Tr,d=truth(run)
    for a in (ax[i],ax[9]):
        a.scatter(MAP[:,0],MAP[:,1],s=0.3,c='0.6',lw=0) if a is ax[i] or i==0 else None
    ax[i].plot(Tr.x,Tr.y,'-',c=cols[i],lw=0.9); ax[i].plot(Tr.x.iloc[0],Tr.y.iloc[0],'o',c='k',ms=4)
    ax[i].set_title(f'{lab}: {np.hypot(np.diff(Tr.x),np.diff(Tr.y)).sum():.1f} m, x {Tr.x.min():.1f}..{Tr.x.max():.1f}',fontsize=10)
    ax[9].plot(Tr.x,Tr.y,'-',c=cols[i],lw=0.8,label=lab)
ax[9].set_title('all runs',fontsize=10); ax[9].legend(fontsize=7,ncol=5,loc='upper center',bbox_to_anchor=(0.5,-0.32),frameon=False)
for a in ax:
    a.plot(AXd,AYd,'r^',ms=8); a.set_aspect('equal'); a.set_xlim(-1.0,10.6); a.set_ylim(-1.4,1.4); a.grid(alpha=0.3)
for a in ax[8:]: a.set_xlabel('x (m, from P01)')
for a in ax[::2]: a.set_ylabel('y (m)')
fig.suptitle('GT paths (scan-to-map ICP) on the reference LiDAR map; red triangle = anchor, black dot = start',fontsize=11)
fig.tight_layout(); fig.savefig(os.environ['OUT_PNG'],dpi=130); print('saved')
