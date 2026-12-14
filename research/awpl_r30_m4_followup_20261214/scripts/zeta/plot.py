import pickle,numpy as np,pandas as pd,matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
runs=['B','C2','b_loop3_rf','b_seam055_rf','c2a_rf','c2s_rf','c2t_rf','c2orig_rf']; info=[]
for run in runs:
    D=pickle.load(open(f'/home/user/work/r30w/zeta/rec_{run}.pkl','rb')); m=D['meta']; Tr=m['Tr']
    p=D['H2']['per']; i=int(np.argmin(np.abs(p.head_rmse-p.head_rmse.median()))); seed=int(p.seed.iloc[i])
    fig,ax=plt.subplots(figsize=(8,7))
    k=(Tr.t>=m['t0'])&(Tr.t<=m['t1'])
    ax.plot(Tr.x[k],Tr.y[k],color='0.75',lw=3,label='GT (LiDAR map-ICP)',zorder=1)
    lim=[]
    for arm,c in (('H0','tab:orange'),('H1','tab:blue'),('H2','tab:red')):
        tr=D[arm]['trj'][:,i,:]; hr=D[arm]['per'].head_rmse.iloc[i]; xy=100*D[arm]['per'].xy_rmse.iloc[i]
        lab={'H0':'H0 IMU+wheel odom DR','H1':'H1 + range','H2':'H2 M4 + range + s'}[arm]
        ax.plot(tr[:,0],tr[:,1],color=c,lw=1.1,label=f'{lab}: heading {hr:.2f}°, xy {xy:.1f} cm',zorder=2)
        info.append(dict(run=run,seed=seed,arm=arm,head=hr,xy_cm=xy))
    ax.plot(m['AXd'],m['AYd'],'k^',ms=10,label='Anchor (ceiling, horizontal position)',zorder=3)
    ax.plot(Tr.x[k].iloc[0],Tr.y[k].iloc[0],'ko',mfc='none',ms=8,label='Start')
    A=np.vstack([np.c_[Tr.x[k],Tr.y[k]]]+[D[a]['trj'][:,i,:2] for a in ('H0','H2')]); x0,y0=A.min(0); x1,y1=A.max(0); mg=0.4
    ax.set_xlim(min(x0,m['AXd'])-mg,max(x1,m['AXd'])+mg); ax.set_ylim(min(y0,m['AYd'])-mg,max(y1,m['AYd'])+mg)
    out=[a for a in ('H0','H1','H2') if (np.abs(D[a]['trj'][:,i,0]-np.clip(D[a]['trj'][:,i,0],x0-mg,x1+mg)).max()>0.01) or (np.abs(D[a]['trj'][:,i,1]-np.clip(D[a]['trj'][:,i,1],y0-mg,y1+mg)).max()>0.01)]
    ax.set_aspect('equal'); ax.grid(alpha=.3); ax.set_xlabel('x (m), drive frame'); ax.set_ylabel('y (m)')
    ttl=f'{run.replace("_rf","")}: filter-estimated trajectory, seed {seed} (median-like for H2)'
    if out: ttl+=f'\n{", ".join(out)} partly outside the view'
    ax.set_title(ttl,fontsize=10); ax.legend(fontsize=7.5,loc='upper center',bbox_to_anchor=(0.5,-0.16),ncol=2)
    fig.tight_layout(); fig.savefig(f'/mnt/project-files/ekf_traj_20261214/traj_{run.replace("_rf","")}.png',dpi=150); plt.close(fig)
pd.DataFrame(info).to_csv('/home/user/work/r30w/zeta/traj_seed.csv',index=False); print(pd.DataFrame(info).round(2).to_string())
