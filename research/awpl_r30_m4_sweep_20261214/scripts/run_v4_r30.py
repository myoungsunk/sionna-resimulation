"""PDF (12/11 interim) settings = EKF v4 (cb75fe8): h 1.568, rbias 'elev', full drive from data start, no ZUPT, 20 seeds,
kappa_s = (1+rho)/(1-rho) from the run's own lag-1 M5 s residual (same rule as KAP[B], KAP[C2]); DYF from B/C2 (v3).
Code: fd350ad code dir, unchanged; this driver only loops over runs. Gate: B, C2 reproduce ekf_v4_summary (elev, full) and v2 H0."""
import os,sys
CODE=sys.argv[1]; sys.path.insert(0,CODE); os.chdir(CODE)
src=open(os.path.join(CODE,'run_v4.py')).read().split('rows=[]\nfor run')[0]
__file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
import load
KAP_ALL=float(np.mean([KAP['B'],KAP['C2']]))
def own_kappa(Tr,X):
    X=X[(X.ok==True)&np.isfinite(X.s)].sort_values('t')
    xx,pp=(np.interp(X.t,Tr.t,v) for v in (Tr.x,Tr.yaw)); e=X.s.values-Model(ST,'M5').hs(xx,pp)[0]
    rho=np.corrcoef(e[:-1],e[1:])[0,1]; return rho,(1+rho)/(1-rho)
ARMS=[('H0','M4','-',None),('H1','M4','-',None),('H2','M5','A','own'),('H2','M4','A','own'),('H2','M5','A','mean')]
rows=[]
RUNS=sys.argv[2].split(','); R30=os.environ['R30_ROOT']; R30W=os.environ['R30_WORK']; BC=os.environ['BC2_ROOT']; BCW=os.environ['BC2_WORK']
for run in RUNS:
    r13=run in ('B','C2'); load.ROOT=BC if r13 else R30; os.environ['WORK']=BCW if r13 else R30W
    U=inputs(run); Tr,delta=truth(run); X=txn(run); X=X[X.ok==True].copy()
    rho,kap=own_kappa(Tr,X)
    if r13: assert abs(kap-KAP[run])<1e-9, (run,kap,KAP[run])
    X.loc[X.pair_leg!='A','range_direct_m']=np.nan
    t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max())
    k=(Tr.t>=t0)&(Tr.t<=t1); path=np.hypot(np.diff(Tr.x[k]),np.diff(Tr.y[k])).sum()
    for arm,mk,var,kk in ARMS:
        M=Model4(ST,mk,'elev'); ka={'own':kap,'mean':KAP_ALL,None:1.0}[kk]
        per,ex,tr=run_ekf2(U,X,Tr,M,arm,t0,t1,rss=ZS[mk],rrr=RR['elev'],dyf=DYF,variant='A',kappa_s=ka)
        rows.append(dict(run=run,seg='full',rbias='elev',arm=arm,model=(mk if arm!='H0' else '-'),kappa_rule=(kk or '-'),kappa_s=(ka if kk else np.nan),
            rho_s=rho,delta_deg=np.rad2deg(delta),dur_s=round(t1-t0,1),path_m=path,n_txn=int(((X.t>=t0)&(X.t<=t1)).sum()),
            head_rmse_deg=per.head_rmse.median(),head_p95_deg=per.head_p95.median(),xy_rmse_cm=100*per.xy_rmse.median(),
            mirror_seeds=int(per.mirror.sum()),nees3=per.nees3.median(),rb_final_m=per.rb_final.median()))
        q=rows[-1]; print(run,arm,mk,kk,'kap %.3f'%q['kappa_s'] if kk else '','%.3f deg %.2f cm mirror %d'%(q['head_rmse_deg'],q['xy_rmse_cm'],q['mirror_seeds']),flush=True)
    pd.DataFrame(rows).round(4).to_csv(os.path.join(R30W,'out',f'ekf_v4pdf_{"_".join(RUNS)}.csv'),index=False)
