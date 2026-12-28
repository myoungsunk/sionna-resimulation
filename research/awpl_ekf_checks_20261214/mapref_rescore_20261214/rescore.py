"""Re-score the Table I box-start EKF estimates (rvbox_<run>.pkl, unchanged) against the R30 map reference.
est = old truth at t + stored error; new error = est - map reference at t (linear interp, same clock)."""
import sys,pickle,numpy as np,pandas as pd
PK,MR=sys.argv[1],sys.argv[2]
w=lambda a: np.angle(np.exp(1j*a))
rows=[]
for run,mr in (('b_loop3_rf','b_loop3'),):
    d=pickle.load(open(f'{PK}/rvbox_{run}.pkl','rb'))
    for ver in ('no_curtain','full_map'):
        M=pd.read_csv(f'{MR}/trajectories/{mr}_{ver}.csv')
        for arm in ('H0','H1','H2'):
            v=d['arms'][arm]; t=v['t']; assert t.min()>=M.t_mono_s.min() and t.max()<=M.t_mono_s.max()
            mx=np.interp(t,M.t_mono_s,M.x_m); my=np.interp(t,M.t_mono_s,M.y_m); myaw=np.interp(t,M.t_mono_s,np.unwrap(M.yaw_rad))
            ex=v['x'][:,None]+v['ex']-mx[:,None]; ey=v['y'][:,None]+v['ey']-my[:,None]; eh=w(v['yaw'][:,None]+v['eh']-myaw[:,None])
            h=np.sqrt((np.rad2deg(eh)**2).mean(0)); p=100*np.sqrt((ex**2+ey**2).mean(0))
            # reference difference itself (old truth - map) over the same samples
            rdx=v['x']-mx; rdy=v['y']-my; rdh=np.rad2deg(w(v['yaw']-myaw))
            rows.append(dict(run=run,ref=ver,arm=arm,head_med=np.median(h),head_old=np.median(v['head']),xy_med=np.median(p),xy_old=np.median(v['xy']),
                             mirror_seeds=int(((np.abs(np.rad2deg(eh))>30).mean(0)>0.10).sum()),
                             ref_dpos_rms_cm=100*np.sqrt(np.mean(rdx**2+rdy**2)),ref_dpos_p95_cm=100*np.percentile(np.hypot(rdx,rdy),95),ref_dyaw_med=np.median(rdh),ref_dyaw_rms=np.sqrt(np.mean(rdh**2))))
            if ver=='no_curtain' and arm=='H2':
                hn=h; ho=v['head']; print('H2 per-seed head new-old: med %.2f min %.2f max %.2f'%(np.median(hn-ho),(hn-ho).min(),(hn-ho).max()))
R=pd.DataFrame(rows); print(R.round(2).to_string(index=False)); R.round(4).to_csv('rescore_b_loop3.csv',index=False)
