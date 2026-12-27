"""Variants next to v4 (PDF settings): kap1 (kappa_s=1), dyf1 (DYF=1), r2 (start at actual route start R2),
legAB (both legs' range, B leg minus sweep port offset), strong (each txn's range only if its own port fp is stronger).
Everything else = run_v4_r30.py. H2 kappa = run's own (as baseline)."""
import os,sys
CODE=sys.argv[1]; sys.path.insert(0,CODE); os.chdir(CODE)
src=open(os.path.join(CODE,'run_v4.py')).read().split('rows=[]\nfor run')[0]
__file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
import load
B_OFF=0.0263   # sweep pose-level median(B leg range) - median(A leg range), rf_probes_r5
def own_kappa(Tr,X):
    X=X[(X.ok==True)&np.isfinite(X.s)].sort_values('t')
    xx,pp=(np.interp(X.t,Tr.t,v) for v in (Tr.x,Tr.yaw)); e=X.s.values-Model(ST,'M5').hs(xx,pp)[0]
    rho=np.corrcoef(e[:-1],e[1:])[0,1]; return rho,(1+rho)/(1-rho)
R2={}
for f in ('D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/round9/scripts/route_start_times_fd350ad.csv',os.path.join(CODE,'short_routes/route_start_times.csv')):
    for _,r in pd.read_csv(f).iterrows(): R2.setdefault(r.run,r.r2_mono)
VARS={'kap1':['H2'],'dyf1':['H2'],'r2':['H0','H1','H2'],'legAB':['H1','H2'],'strong':['H1','H2']}
rows=[]; RUNS=sys.argv[2].split(','); VSEL=sys.argv[3].split(',') if len(sys.argv)>3 else list(VARS)
R30=os.environ['R30_ROOT']; R30W=os.environ['R30_WORK']; BC=os.environ['BC2_ROOT']; BCW=os.environ['BC2_WORK']
for run in RUNS:
    r13=run in ('B','C2'); load.ROOT=BC if r13 else R30; os.environ['WORK']=BCW if r13 else R30W
    U=inputs(run); Tr,delta=truth(run); X0=txn(run); X0=X0[X0.ok==True].copy()
    rho,kap=own_kappa(Tr,X0)
    pa,pb=10**(X0.fp_A_dbm/10),10**(X0.fp_B_dbm/10); strong=np.where(X0.pair_leg=='A',pa>pb,pb>pa)
    for v in VSEL:
        X=X0.copy(); dyf=DYF; ka=kap
        if v=='legAB': X.loc[X.pair_leg=='B','range_direct_m']-=B_OFF
        elif v=='strong': X.loc[X.pair_leg=='B','range_direct_m']-=B_OFF; X.loc[~strong,'range_direct_m']=np.nan
        else: X.loc[X.pair_leg!='A','range_direct_m']=np.nan
        if v=='kap1': ka=1.0
        if v=='dyf1': dyf=np.ones(3)
        t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max())
        if v=='r2': t0=float(R2[run]); assert Tr.t.min()<=t0<t1
        k=(Tr.t>=t0)&(Tr.t<=t1); path=np.hypot(np.diff(Tr.x[k]),np.diff(Tr.y[k])).sum()
        nr=int((((X.t>=t0)&(X.t<=t1))&np.isfinite(X.range_direct_m)).sum())
        for arm in VARS[v]:
            for mk in (['M5','M4'] if arm=='H2' else ['M4']):
                per,ex,tr=run_ekf2(U,X,Tr,Model4(ST,mk,'elev'),arm,t0,t1,rss=ZS[mk],rrr=RR['elev'],dyf=dyf,variant='A',kappa_s=(ka if arm=='H2' else 1.0))
                rows.append(dict(run=run,variant=v,arm=arm,model=(mk if arm!='H0' else '-'),kappa_s=(ka if arm=='H2' else np.nan),dyf=str(np.round(dyf,3).tolist()),
                    t0=round(t0,3),dur_s=round(t1-t0,1),path_m=path,n_range=nr,head_rmse_deg=per.head_rmse.median(),head_p95_deg=per.head_p95.median(),
                    xy_rmse_cm=100*per.xy_rmse.median(),mirror_seeds=int(per.mirror.sum()),nees3=per.nees3.median(),rb_final_m=per.rb_final.median()))
                q=rows[-1]; print(run,v,arm,q['model'],'%.3f deg %.2f cm mirror %d n_r %d dur %.0f'%(q['head_rmse_deg'],q['xy_rmse_cm'],q['mirror_seeds'],nr,q['dur_s']),flush=True)
        pd.DataFrame(rows).round(4).to_csv(os.path.join(R30W,'out',f'ekf_var_{"_".join(RUNS)}.csv'),index=False)
