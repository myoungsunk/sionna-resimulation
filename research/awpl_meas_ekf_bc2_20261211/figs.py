import os
import sys; from load import *; from truth import truth
import pickle, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from mapicp import M as MAPPTS, REAR0, LAT0
OUT=os.path.join(os.environ.get('WORK','.'),'out')
# ---- Fig 1: LiDAR path check (B and C2) ----
fig,axs=plt.subplots(3,1,figsize=(13,11),gridspec_kw=dict(height_ratios=[1,1,1.1]))
for ax,run in zip(axs[:2],['B','C2']):
    L=lidar(run); L=L[L.ok]; D=pd.read_pickle(f'mapicp_{run}.pkl').dropna(subset=['mx'])
    ax.plot(MAPPTS[:,0],MAPPTS[:,1],'.',ms=0.6,color='0.6',label='static reference map (51 scans)')
    ax.plot(L.fx+REAR0,L.fy+LAT0,'-',color='tab:red',lw=0.8,label='kit fit (P01 reference only, raw)')
    ax.plot(D.mx+REAR0,D.my+LAT0,'-',color='tab:blue',lw=1.0,label='scan-to-map ICP (this check)')
    ax.plot(XA:=5.3586,0.0156,'k*',ms=10,label='anchor')
    ax.set_aspect('equal'); ax.set_xlim(-0.3,12.6); ax.set_ylim(-1.5,1.5); ax.set_title(f'{run} (R13): map frame (x from rear end wall)')
    ax.legend(loc='lower right',fontsize=7,ncol=4)
W=pd.read_pickle('wallx_B.pkl'); D=pd.read_pickle('mapicp_B.pkl'); L=lidar('B'); L=L[L.ok]; t0=L.t.min()
import pickle as pk; Wc=pk.load(open('wallx.pkl','rb'))
ax=axs[2]; m=(L.t-t0>250)&(L.t-t0<420)
ax.plot(L.t[m]-t0,L.fx[m]+REAR0,color='tab:red',lw=0.7,label='kit fit x')
m2=(D.t-t0>250)&(D.t-t0<420); ax.plot(D.t[m2]-t0,D.mx[m2]+REAR0,color='tab:blue',lw=1,label='scan-to-map ICP x')
m3=(W.t-t0>250)&(W.t-t0<420)
xw=np.where(W.fx<1.45,W.xb,W.xf)  # back wall when close to it, far wall otherwise (drive frame)
ax.plot(W.t[m3]-t0,xw[m3]+REAR0,'.',ms=1.5,color='tab:green',label='direct end-wall ranging x')
O=rfodom('B'); mo=(O.t-t0>250)&(O.t-t0<420); ax.plot(O.t[mo]-t0,O.rx[mo]+REAR0,color='k',lw=0.6,ls='--',label='wheel odom x')
ax.set_xlabel('time since first scan [s]'); ax.set_ylabel('x in map frame [m]'); ax.set_title('B, top edge to far end (map x 5.3 to 7.4 m): kit x slips, map ICP and wall ranging stay smooth')
ax.legend(fontsize=8); ax.grid(alpha=.3)
fig.tight_layout(); fig.savefig(OUT+'/fig1_lidar_path_check.png',dpi=130)
# ---- Fig 2: EKF errors ----
T=pickle.load(open('traces.pkl','rb'))
arms=[('H0','M4',1,'H0 DR','k'),('H1','M4',1,'H1 +range','tab:orange'),('H2s','M4',5,'H2s +s (kappa 5)','tab:green'),('H2','M4',1,'H2 +range+s','tab:blue'),('H2','M5',1,'H2 +range+s, eq.(5)','tab:purple')]
fig,axs=plt.subplots(3,2,figsize=(14,10))
for j,run in enumerate(['B','C2']):
    for a,mk,kp,lab,c in arms:
        tr,eh,exy=T[(run,'full',a,mk,kp)]; tt=tr.t-tr.t.iloc[0]
        axs[0,j].plot(tt,np.median(eh,1),color=c,lw=0.9,label=lab); axs[1,j].plot(tt,100*np.median(exy,1),color=c,lw=0.9)
        for k,(v,u) in enumerate([(np.abs(eh).ravel(),'|heading err| [deg]'),(100*exy.ravel(),'XY err [cm]')]):
            v=np.sort(v); axs[2,j].plot(v,np.linspace(0,1,len(v)),color=c,lw=0.9,ls='-' if k==0 else ':')
    axs[0,j].set_title(f'{run} full run: median over 20 initial-error seeds'); axs[0,j].set_ylabel('heading err [deg]'); axs[1,j].set_ylabel('XY err [cm]')
    axs[2,j].set_xlabel('error (solid: heading deg, dotted: XY cm)'); axs[2,j].set_ylabel('CDF'); axs[2,j].set_xlim(0,80); axs[1,j].set_xlabel('time [s]')
    for i in range(3): axs[i,j].grid(alpha=.3)
    axs[0,j].legend(fontsize=7)
fig.tight_layout(); fig.savefig(OUT+'/fig2_ekf_errors.png',dpi=130)
print('ok')
