import os,sys,pickle; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ekf_v2 import *
OUT=os.path.join(os.environ.get('WORK','.'),'out')
RRR2=loso_r2(); print('R_rr with HZ 1.568:',RRR2.round(4),'rbias range',ST2.rbias.min().round(3),ST2.rbias.max().round(3),flush=True)
ZS={k:loso(k)[0]**2+SIG_SP**2 for k in ['M4','M5']}
# |dy| variance factor from drive residuals, pooled over both runs (variance only)
res=[]; RHO={}
for run in ['B','C2']:
    Tr,_=truth(run); X=txn(run); X=X[(X.ok==True)&np.isfinite(X.s)].sort_values('t')
    xx,yy,pp=(np.interp(X.t,Tr.t,v) for v in (Tr.x,Tr.y,Tr.yaw)); e=X.s.values-Model(ST,'M5').hs(xx,pp)[0]
    RHO[run]=np.corrcoef(e[:-1],e[1:])[0,1]; res.append(pd.DataFrame(dict(dy=yy-AYd,e=e)))
R=pd.concat(res); b=np.searchsorted(DYB,np.abs(R.dy)); v=np.array([np.mean(R.e[b==i]**2) for i in range(3)]); DYF=v/v[0]
KAP={r:(1+p)/(1-p) for r,p in RHO.items()}
print('dy factor',DYF.round(3),'rho',{k:round(v,3) for k,v in RHO.items()},'kappa_s',{k:round(v,2) for k,v in KAP.items()},flush=True)
rows=[]; traces={}
for run in ['B','C2']:
    U=inputs(run); Tr,delta=truth(run); X=txn(run); X=X[X.ok==True].copy()
    X.loc[X.pair_leg!='A','range_direct_m']=np.nan   # leg B range: std 0.22/0.15 m and slow (same-leg lag-1 autocorr 0.81/0.60); leg A only
    t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max()); segs=[('full',t0,t1)]
    if run=='B':
        L=lidar(run); L=L[L.ok]; W=L.groupby('win').t.agg(['min','max'])
        segs+=[('lap1',W.loc['L006','min'],W.loc['T019','max']),('lap2_partial',W.loc['L020','min'],min(W.loc['L027','max'],t1))]
    for seg,a,b_ in segs:
        cfgs=[('H0','M4','-')]+[('H1','M4','-')]+[(arm,mk,var) for arm in ['H2s','H2'] for mk in ['M4','M5'] for var in ['A','B']]
        for arm,mk,var in cfgs:
            M=Model2(ST2,mk)
            per,ex,tr=run_ekf2(U,X,Tr,M,arm,a,b_,rss=ZS[mk],rrr=RRR2,dyf=DYF,variant=('B' if var=='B' else 'A'),
                               kappa_s=(KAP[run] if var=='A' else 1.0))
            rows.append(dict(run=run,seg=seg,arm=arm,model=mk,s_noise=dict(A='kappa_s from autocorr',B='pose-indexed error state').get(var,'-'),
                dur_s=round(ex['dur_s']),head_rmse_deg=per.head_rmse.median(),head_p95_deg=per.head_p95.median(),xy_rmse_cm=100*per.xy_rmse.median(),
                mirror_seeds=int(per.mirror.sum()),nees3=per.nees3.median(),nis_r=ex['nis_r'],nis_s=ex['nis_s'],rb_final_m=per.rb_final.median()))
            traces[(run,seg,arm,mk,var)]=tr
            r=rows[-1]; print(run,seg,arm,mk,var,'%.2f deg %.1f cm nees %.1f rb %.3f mirror %d'%(r['head_rmse_deg'],r['xy_rmse_cm'],r['nees3'],r['rb_final_m'],r['mirror_seeds']),flush=True)
pd.DataFrame(rows).round(3).to_csv(OUT+'/ekf_v2_summary.csv',index=False)
pickle.dump(traces,open(os.path.join(os.environ.get('WORK','.'),'traces_v2.pkl'),'wb'))
