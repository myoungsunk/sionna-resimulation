import os
import sys; from ekf_meas import *
import pickle
OUT=os.path.join(os.environ.get('WORK','.'),'out'); os.makedirs(OUT,exist_ok=True)
ZT={}
for k in ['M4','M5']:
    zs,zr,_=loso(k); ZT[k]=(zs**2+SIG_SP**2, zr**2, zs, zr)
pd.DataFrame([dict(model=k,zone=z,loso_s_rms=ZT[k][2][i],loso_r_rms=ZT[k][3][i],R_ss=ZT[k][0][i],R_rr=ZT[k][1][i])
    for k in ZT for i,z in enumerate(['near','mid','far'])]).round(5).to_csv(OUT+'/zone_table.csv',index=False)
ST.round(5).to_csv(OUT+'/station_model.csv',index=False)
segs=[]
for run in ['B','C2']:
    U=inputs(run); Tr,delta=truth(run); X=txn(run); X=X[X.ok==True]
    L=lidar(run); L=L[L.ok]; W=L.groupby('win').t.agg(['min','max'])
    t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max())
    S_=[(run,'full',t0,t1)]
    if run=='B': S_+=[('B','lap1',W.loc['L006','min'],W.loc['T019','max']),('B','lap2_partial',W.loc['L020','min'],min(W.loc['L027','max'],t1))]
    for s in S_: segs.append((s,U,Tr,X,delta))
rows=[]; traces={}; per_all=[]
for (run,seg,t0,t1),U,Tr,X,delta in segs:
    for arm in ['H0','H1','H2s','H2']:
      for kap in ([1] if arm=='H0' else [1,5]):
        for mk in (['M4','M5'] if arm in ('H2s','H2') else ['M4']):
            M=Model(ST,mk); rss,rrr=ZT[mk][0],ZT[mk][1]
            per,ex,tr,eh,exy=run_ekf(U,X,Tr,M,arm,t0,t1,rss=rss,rrr=rrr,kappa_s=kap,kappa_r=kap)
            per['run'],per['seg'],per['arm'],per['model'],per['kappa']=run,seg,arm,mk,kap; per_all.append(per)
            rows.append(dict(run=run,seg=seg,arm=arm,model=mk,kappa=kap,dur_s=round(ex['dur_s']),n_txn=ex['n_txn'],
                head_rmse_deg=per.head_rmse.median(),head_p95_deg=per.head_p95.median(),xy_rmse_cm=100*per.xy_rmse.median(),
                xy_p95_cm=100*per.xy_p95.median(),mirror_seeds=int(per.mirror.sum()),nees3=per.nees3.median(),
                nis_r=ex['nis_r'],nis_s=ex['nis_s'],gate_rej_r=ex['rej_r'],gate_rej_s=ex['rej_s']))
            traces[(run,seg,arm,mk,kap)]=(tr,eh,exy)
            print(rows[-1]['run'],seg,arm,mk,kap,'%.2f deg %.1f cm mirror %d'%(rows[-1]['head_rmse_deg'],rows[-1]['xy_rmse_cm'],rows[-1]['mirror_seeds']),flush=True)
pd.DataFrame(rows).round(3).to_csv(OUT+'/ekf_summary.csv',index=False)
pd.concat(per_all).round(4).to_csv(OUT+'/ekf_perseed.csv',index=False)
pickle.dump(traces,open(os.path.join(os.environ.get('WORK','.'),'traces.pkl'),'wb'))
