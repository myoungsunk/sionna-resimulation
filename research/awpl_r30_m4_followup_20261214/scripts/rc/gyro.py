"""Gyro bias diagnostics (no new filter): stationary gyro mean, GT-derived bias/scale per window, filter b_g trajectory, NEES split."""
import os,sys,pickle
CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
import load
s2=open('ekf_v2.py').read(); a=s2.index('def run_ekf2'); b=s2.index('    return per,ex,trace')+len('    return per,ex,trace')
s2=s2[a:b].replace("out.append(dict(t=tt,","out.append(dict(bg=St[:,3].copy(),Pd=np.diagonal(P,axis1=1,axis2=2)[:,:4].copy(),t=tt,").replace('    return per,ex,trace','    global LAST; LAST=out\n    return per,ex,trace')
exec(s2.replace('def run_ekf2','def run_ekf2x'))
C=pickle.load(open('/home/user/work/r30w/rc/sweep_cal.pkl','rb'))['CURRENT']
run=sys.argv[1]; r13=run in('B','C2')
load.ROOT='/home/user/work/stage/inputs' if r13 else '/home/user/work/r30_root'; os.environ['WORK']='/home/user/work/bc2_work' if r13 else '/home/user/work/r30_work'
U=inputs(run); Tr,delta=truth(run); X=txn(run); X=X[X.ok==True].copy(); X.loc[X.pair_leg!='A','range_direct_m']=np.nan
t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max())
u=U[(U.t>=Tr.t.min())&(U.t<=Tr.t.max())].reset_index(drop=True)
yaw=np.unwrap(Tr.yaw.values); dt=np.diff(u.t.values)
# 1) stationary: odom ds==0 over >=2 s and GT yaw change < 0.3 deg
st=(np.abs(u.ds.values)<1e-6); res=[]
i=0
while i<len(u):
    if st[i]:
        j=i
        while j<len(u) and st[j]: j+=1
        if u.t[j-1]-u.t[i]>=2.0:
            dy=np.interp(u.t[j-1],Tr.t,yaw)-np.interp(u.t[i],Tr.t,yaw)
            if abs(np.rad2deg(dy))<0.3: res.append((u.t[i]-u.t[0],u.t[j-1]-u.t[i],np.rad2deg(u.wz[i:j].mean())))
        i=j
    else: i+=1
Z=pd.DataFrame(res,columns=['t','dur','wz_mean_dps'])
# 2) GT-derived: window 20 s, fit d(err)/dt = b + k*wz
yi=np.interp(u.t,Tr.t,yaw); W=[]
for ws in np.arange(u.t.iloc[0],u.t.iloc[-1]-20,10.0):
    m=(u.t>=ws)&(u.t<ws+20); uu=u[m]
    if len(uu)<50: continue
    integ=np.sum(uu.wz.values[1:]*np.diff(uu.t.values)); gt=yi[m.values][-1]-yi[m.values][0]; T_=uu.t.iloc[-1]-uu.t.iloc[0]
    W.append((ws-u.t.iloc[0],T_,np.rad2deg(integ-gt)/T_,np.rad2deg(gt)/T_,np.rad2deg(np.abs(uu.wz).mean())))
W=pd.DataFrame(W,columns=['t','T','err_rate_dps','gt_rate_dps','abs_wz_dps'])
A=np.c_[np.ones(len(W)),W.gt_rate_dps]; cf=np.linalg.lstsq(A,W.err_rate_dps,rcond=None)[0]
W['b_dps']=W.err_rate_dps-cf[1]*W.gt_rate_dps
tr=np.polyfit(W.t,W.b_dps,1)[0]*600  # change per 10 min
# whole-drive integrated error
tot=np.rad2deg(np.sum(u.wz.values[1:]*dt)-(yaw[-1]-yaw[0]) if False else (np.sum(u.wz.values[1:]*dt)-(yi[-1]-yi[0])))
# 3) filter b_g and NEES split
out={}
for arm in ('H0','H2'):
    per,ex,_=run_ekf2x(U,X,Tr,Model4(C['ST'],'M4','elev'),arm,t0,t1,rss=C['ZS']['M4'],rrr=RR['elev'],dyf=np.ones(3),variant='A',kappa_s=C['kappa'])
    L=LAST; bg=np.rad2deg(np.median(np.array([o['bg'] for o in L]),1)); Pd=np.array([o['Pd'] for o in L])  # n,S,4
    e=np.stack([np.array([o['ex'] for o in L]),np.array([o['ey'] for o in L]),np.array([o['eh'] for o in L])],2)
    zz=e**2/Pd[:,:,:3]
    out[arm]=dict(bg0=bg[0],bg_end=bg[-1],bg_min=bg.min(),bg_max=bg.max(),sig_bg_end=np.rad2deg(np.sqrt(np.median(Pd[-1,:,3]))),
        nx=np.median(zz[:,:,0].mean(0)),ny=np.median(zz[:,:,1].mean(0)),nh=np.median(zz[:,:,2].mean(0)),
        sig_h_med=np.rad2deg(np.median(np.sqrt(Pd[:,:,2]))),sig_xy_cm=100*np.median(np.sqrt(Pd[:,:,0]+Pd[:,:,1])),head=per.head_rmse.median())
    if arm=='H2': np.save(f'/home/user/work/r30w/rc/bg_{run}.npy',np.c_[[o['t'] for o in L],bg])
R=dict(run=run,dur_s=u.t.iloc[-1]-u.t.iloc[0],n_stat=len(Z),stat_mean_dps=Z.wz_mean_dps.mean() if len(Z) else np.nan,stat_std_dps=Z.wz_mean_dps.std() if len(Z)>1 else np.nan,
       stat_slope_dps_per10min=(np.polyfit(Z.t,Z.wz_mean_dps,1)[0]*600 if len(Z)>2 else np.nan),
       gt_b_dps=cf[0],gt_scale=cf[1],gt_b_std_dps=W.b_dps.std(),gt_b_trend_dps_per10min=tr,gt_b_first=W.b_dps.iloc[:6].mean(),gt_b_last=W.b_dps.iloc[-6:].mean(),
       tot_err_deg=tot,turn_deg=np.rad2deg(np.sum(np.abs(np.diff(yi)))))
for arm,d in out.items():
    for k,v in d.items(): R[f'{arm}_{k}']=v
pd.DataFrame([R]).to_csv(f'/home/user/work/r30w/rc/gyro_{run}.csv',index=False); print(pd.Series(R).to_string())
W.to_csv(f'/home/user/work/r30w/rc/gyrowin_{run}.csv',index=False); Z.to_csv(f'/home/user/work/r30w/rc/gyrostat_{run}.csv',index=False)
