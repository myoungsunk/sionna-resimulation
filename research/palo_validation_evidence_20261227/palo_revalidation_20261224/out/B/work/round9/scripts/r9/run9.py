import os,sys
CODE='D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
exec(open('D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/round9/scripts/r9/sub.py').read())
import load
KSRC={'sweep':7.803,'heldout':12.119}   # from gate9.py (pre-registered rules)
def own_kappa(Tr,X):
    X=X[(X.ok==True)&np.isfinite(X.s)].sort_values('t')
    xx,pp=(np.interp(X.t,Tr.t,v) for v in (Tr.x,Tr.yaw)); e=X.s.values-Model(ST,'M5').hs(xx,pp)[0]
    rho=np.corrcoef(e[:-1],e[1:])[0,1]; return (1+rho)/(1-rho)
D=subsets(); SUB={}
for k,m in D.items():
    STs=make_ST(m); z4,rr=loso_sub(STs,'M4'); z5,_=loso_sub(STs,'M5'); SUB[k]=(STs,{'M4':z4,'M5':z5},rr)
    print(k,len(STs),'Rss M4',np.sqrt(z4).round(3),'M5',np.sqrt(z5).round(3),'Rrr',np.sqrt(rr).round(3),'b',Model4(STs,'M4','elev').c.round(3),flush=True)
run=sys.argv[1]; r13=run in('B','C2')
load.ROOT='D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/stage/inputs' if r13 else 'D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/r30_root'; os.environ['WORK']='D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/bc2_work' if r13 else 'D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/r30_work'
U=inputs(run); Tr,delta=truth(run); X=txn(run); X=X[X.ok==True].copy(); kap_own=own_kappa(Tr,X)
X.loc[X.pair_leg!='A','range_direct_m']=np.nan
t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max())
rows=[]
for sk,(STs,zs,rr) in SUB.items():
    jobs=[('H1','M4',None)]+[('H2',mk,kk) for kk in ('own','sweep','heldout') for mk in ('M4','M5')]
    for arm,mk,kk in jobs:
        ka=1.0 if kk is None else (kap_own if kk=='own' else KSRC[kk])
        per,ex,tr=run_ekf2(U,X,Tr,Model4(STs,mk,'elev'),arm,t0,t1,rss=zs[mk],rrr=rr,dyf=np.ones(3),variant='A',kappa_s=ka)
        rows.append(dict(run=run,subset=sk,n_st=len(STs),arm=arm,model=mk if arm=='H2' else '-',kappa_src=kk or '-',kappa_s=ka,
            head_rmse_deg=per.head_rmse.median(),head_p95_deg=per.head_p95.median(),xy_rmse_cm=100*per.xy_rmse.median(),mirror_seeds=int(per.mirror.sum()),nees3=per.nees3.median()))
        q=rows[-1]; print(run,sk,arm,q['model'],q['kappa_src'],'%.3f deg %.2f cm mirror %d'%(q['head_rmse_deg'],q['xy_rmse_cm'],q['mirror_seeds']),flush=True)
    pd.DataFrame(rows).round(4).to_csv(f'D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/r30_work/out/ekf_r9_{run}.csv',index=False)
