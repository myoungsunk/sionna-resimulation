import os,sys,pickle
CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
import load
def dec(U,Tr,a,b):
    u=U[(U.t>=a)&(U.t<=b)].reset_index(drop=True); t=u.t.values; dt=np.diff(t); w=u.wz.values[1:]
    yg=np.interp(t,Tr.t,np.unwrap(Tr.yaw.values)); og=np.diff(yg)/dt
    z=(w==0); E=np.cumsum((w-og)*dt)
    D=np.cumsum(np.where(z,-og*dt,0)); nz=~z
    A=np.c_[np.ones(nz.sum()),w[nz]]; (bb,kk),*_=np.linalg.lstsq(A*dt[nz,None],(w-og)[nz]*dt[nz],rcond=None)
    Bc=np.cumsum(np.where(nz,bb*dt,0)); Kc=np.cumsum(np.where(nz,kk*w*dt,0)); R=E-D-Bc-Kc
    d=np.rad2deg
    return dict(T_s=t[-1]-t[0],net_yaw=d(yg[-1]-yg[0]),abs_turn=d(np.sum(np.abs(np.diff(yg)))),frac_zero=z.mean(),
        b_dps=d(bb),scale=kk,E_end=d(E[-1]),dead_end=d(D[-1]),bias_end=d(Bc[-1]),scale_end=d(Kc[-1]),rest_end=d(R[-1]),
        E_rms=d(np.sqrt(np.mean(E**2))),dead_rms=d(np.sqrt(np.mean(D**2))),bias_rms=d(np.sqrt(np.mean(Bc**2))),scale_rms=d(np.sqrt(np.mean(Kc**2))))
rows=[]
for run in ['B','C2','b_loop3_rf','b_seam055_rf','c2a_rf','c2s_rf','c2t_rf','c2orig_rf']:
    r13=run in('B','C2'); load.ROOT='/home/user/work/stage/inputs' if r13 else '/home/user/work/r30_root'; os.environ['WORK']='/home/user/work/bc2_work' if r13 else '/home/user/work/r30_work'
    U=inputs(run); Tr,_=truth(run); X=txn(run); X=X[X.ok==True]
    t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max()); segs=[('full',t0,t1)]
    if run=='B':
        L=lidar(run); L=L[L.ok]; W=L.groupby('win').t.agg(['min','max'])
        segs+=[('lap1',W.loc['L006','min'],W.loc['T019','max']),('lap2_partial',W.loc['L020','min'],min(W.loc['L027','max'],t1))]
    for sg,a,b in segs:
        d=dec(U,Tr,max(a,Tr.t.min()),b); d.update(run=run,seg=sg)
        if True:
            per,ex,_=run_ekf2(U,X,Tr,Model4(ST,'M4','elev'),'H0',a,b,rss=ZS['M4'],rrr=RR['elev'],dyf=np.ones(3))
            d['H0_rmse']=per.head_rmse.median()
        rows.append(d); print(run,sg,flush=True)
R=pd.DataFrame(rows); R.to_csv('/home/user/work/r30w/zeta/h0dec.csv',index=False); pd.set_option('display.width',250); print(R.round(3).to_string())
