"""Dead-reckoning trajectories vs map-ICP truth: (A) /odom pose as published (wheel distance + IMU yaw),
(B) wheel only (distance + integrated /odom angular rate), (C) wheel distance + absolute heading (truth yaw)."""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from load import *; from truth import truth; from model import REAR0,LAT0
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
OUT=os.path.join(os.environ.get('WORK','.'),'out')
def wrap(a): return (a+np.pi)%(2*np.pi)-np.pi
def odom(run):
    O=bag(run,'/odom'); w=wmm(run)
    t=np.array([o['stamp_ns'] for o in O])*1e-9-w*1e-9
    p=np.array([o['p'][:2] for o in O]); q=np.array([o['q'] for o in O]); vx=np.array([o['v'][0] for o in O]); wo=np.array([o['w'][2] for o in O])
    yaw=np.unwrap(2*np.arctan2(q[:,2],q[:,3]))
    ds=np.r_[0,np.hypot(*np.diff(p,axis=0).T)]*np.sign(np.r_[0,vx[1:]+vx[:-1]]+1e-12)
    yw=np.r_[0,np.cumsum(0.5*(wo[1:]+wo[:-1])*np.diff(t))]
    return pd.DataFrame(dict(t=t,px=p[:,0],py=p[:,1],yaw=yaw,ds=ds,yw=yw))
def integ(t,ds,psi):
    pm=np.r_[psi[0],0.5*(psi[1:]+psi[:-1])]
    return np.cumsum(ds*np.cos(pm)),np.cumsum(ds*np.sin(pm))
def tracks(run,t0,t1):
    Tr,_=truth(run); O=odom(run); O=O[(O.t>=t0)&(O.t<=t1)].reset_index(drop=True)
    tx,ty,tp=(np.interp(O.t,Tr.t,v) for v in (Tr.x,Tr.y,Tr.yaw))
    x0,y0,p0=tx[0],ty[0],tp[0]; ds=O.ds.values.copy(); ds[0]=0
    out={'truth':(tx,ty,tp)}
    # A: published odom pose, rigidly aligned at start
    th=p0-O.yaw[0]; c,s=np.cos(th),np.sin(th); dx,dy=O.px-O.px[0],O.py-O.py[0]
    out['A odom (wheel+IMU yaw)']=((x0+c*dx-s*dy).values,(y0+s*dx+c*dy).values,O.yaw.values+th)
    pb=p0+O.yw.values-O.yw[0]; X,Y=integ(O.t.values,ds,pb); out['B wheel only']=(x0+X,y0+Y,pb)
    X,Y=integ(O.t.values,ds,tp); out['C wheel + abs heading']=(x0+X,y0+Y,tp)
    return O.t.values,out
rows=[]; figdat={}
segs=[('B','full',None),('B','lap1',('L006','T019')),('B','lap2_partial',('L020','L027')),('C2','full',None)]
for run,seg,w in segs:
    Tr,_=truth(run); X=txn(run)
    t0,t1=max(X.t.min(),Tr.t.min()),min(X.t.max(),Tr.t.max())
    if w:
        L=lidar(run); L=L[L.ok]; W=L.groupby('win').t.agg(['min','max']); t0,t1=W.loc[w[0],'min'],min(W.loc[w[1],'max'],t1)
    t,out=tracks(run,t0,t1); tx,ty,tp=out['truth']
    path=np.sum(np.hypot(np.diff(tx),np.diff(ty)))
    for k,(x,y,p) in out.items():
        if k=='truth': continue
        e=np.hypot(x-tx,y-ty); eh=np.rad2deg(wrap(p-tp))
        rows.append(dict(run=run,seg=seg,variant=k,dur_s=round(t[-1]-t[0]),path_m=round(path,1),xy_rmse_cm=100*np.sqrt(np.mean(e**2)),
            xy_max_cm=100*e.max(),xy_final_cm=100*e[-1],final_pct_of_path=100*e[-1]/path,head_rmse_deg=np.sqrt(np.mean(eh**2)),head_final_deg=eh[-1]))
    if seg=='full': figdat[run]=(t,out)
R=pd.DataFrame(rows).round(2); R.to_csv(OUT+'/odom_traj_summary.csv',index=False); print(R.to_string())
mp=np.load(os.environ.get('BC2_ROOT','../../data/b_c2_r13_20261211')+'/maps/REFERENCE_MAP_STATIC_20261203/reference_map_points.npz')['xy_m']
col={'truth':'k','A odom (wheel+IMU yaw)':'tab:red','B wheel only':'tab:orange','C wheel + abs heading':'tab:blue'}
fig,ax=plt.subplots(2,2,figsize=(13,8.5),gridspec_kw=dict(height_ratios=[1.3,1]))
for j,run in enumerate(['B','C2']):
    t,out=figdat[run]; a=ax[0,j]; a.scatter(mp[:,0],mp[:,1],s=0.3,c='0.75')
    for k,(x,y,p) in out.items(): a.plot(x+REAR0,y+LAT0,color=col[k],lw=1.6 if k=='truth' else 1.0,label=k if k!='truth' else 'truth (map ICP)')
    a.set_aspect('equal'); a.set_title(f'{run}: dead reckoning vs truth (map frame)'); a.set_xlabel('x [m]'); a.set_ylabel('y [m]')
    a.set_xlim(-0.2,10.5); a.set_ylim(-1.6,1.6)
    if j==0: a.legend(fontsize=8,loc='lower right')
    b=ax[1,j]; tx,ty,tp=out['truth']
    for k,(x,y,p) in out.items():
        if k!='truth': b.plot(t-t[0],100*np.hypot(x-tx,y-ty),color=col[k],label=k)
    b.set_xlabel('time [s]'); b.set_ylabel('XY error [cm]'); b.grid(alpha=0.3); b.set_title(f'{run}: position error')
fig.tight_layout(); fig.savefig(OUT+'/fig3_odom_vs_abs_heading.png',dpi=130)
