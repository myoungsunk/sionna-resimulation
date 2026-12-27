import sys,os; W=sys.argv[1]; sys.path.insert(0,W+'/stage/code'); import load,numpy as np,pandas as pd; from truth import truth
A=pd.concat([pd.read_csv(W+'/round9/inputs/'+f) for f in ('route_start_times_fd350ad.csv','route_start_times_r30.csv')]).set_index('run')
for r in 'B C2 b_loop3_rf b_seam055_rf c2a_rf c2s_rf c2t_rf c2orig_rf'.split():
    q=r in('B','C2'); load.ROOT=W+('/stage/inputs' if q else '/r30_root'); os.environ['WORK']=W+('/bc2_work' if q else '/r30_work')
    T,d=truth(r); X=load.txn(r); ok=X[X.ok==True]; t0=max(ok.t.min(),T.t.min())-.5; t1=min(ok.t.max(),T.t.max()); w=ok[(ok.t>=t0)&(ok.t<=t1)]
    print(r,'t0-P01 %.1f s, t0-R2 %.1f s, dur %.1f, txn %d (leg A %d, B %d), yaw delta %.2f deg, x %.2f..%.2f, NaN truth %d'%(t0-A.p01_mono[r],t0-A.r2_mono[r],t1-t0,len(w),(w.pair_leg=='A').sum(),(w.pair_leg!='A').sum(),np.rad2deg(d),T.x.min(),T.x.max(),T.x.isna().sum()))
