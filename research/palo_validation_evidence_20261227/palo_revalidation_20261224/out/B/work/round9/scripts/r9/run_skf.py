import os,sys
CODE='D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
exec(open('D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/round9/scripts/r9/skf.py').read())
import load
# --- pre-registered sweep-only parameters (round 10 notes) ---
w=T[np.isfinite(T.s)].groupby(['new_name','rf_dir']).s.var().rename('v').reset_index()
PAR={}
for kind,Lx,Lp in (('M4',0.209,12.5),('M5',0.197,13.1)):
    rows=[]
    for i,r in ST.iterrows():
        Mi=Model(ST.drop(i).reset_index(drop=True),kind); g=S[S.station==r.station]
        e=g.s_meas.values-Mi.hs(g.dx_m.values+AXd,np.deg2rad(g.psi_deg.values))[0]
        rows.append(dict(dx=r.dx,b1=e.mean()**2,b2=np.mean((e-e.mean())**2),pk=w[w.new_name==r.station].v.mean()))
    R=pd.DataFrame(rows); R['z']=zidx(R.dx); G=R.groupby('z').mean().reindex([0,1,2])
    PAR[kind]=dict(B=(G.b1+G.b2).values,Rpk=G.pk.values,B1=G.b1.values,R23=(G.b2+G.pk).values,Lx=Lx,Lp=np.deg2rad(Lp))
    print(kind,{k:(np.round(v,4) if isinstance(v,np.ndarray) else round(v,4)) for k,v in PAR[kind].items()},'check B vs ZS-SIG_SP^2',np.round(ZS[kind]-SIG_SP**2,4),flush=True)
KSW=7.803
run=sys.argv[1]; r13=run in('B','C2')
load.ROOT='D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/stage/inputs' if r13 else 'D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/r30_root'; os.environ['WORK']='D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/bc2_work' if r13 else 'D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/r30_work'
U=inputs(run); Tr,delta=truth(run); X=txn(run); X=X[X.ok==True].copy()
Xs=X[np.isfinite(X.s)].sort_values('t'); xx,pp=(np.interp(Xs.t,Tr.t,v) for v in (Tr.x,Tr.yaw)); e=Xs.s.values-Model(ST,'M5').hs(xx,pp)[0]
rho=np.corrcoef(e[:-1],e[1:])[0,1]; kap_own=(1+rho)/(1-rho)
X.loc[X.pair_leg!='A','range_direct_m']=np.nan
t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max())
rows=[]
for mk in ('M4','M5'):
    M=Model4(ST,mk,'elev'); p=PAR[mk]
    arms=[('v4_own',None),('kap1',None),('kap_sweep',None),('SKF',1.0),('SKF_Lx0.5',0.5),('SKF_Lx2',2.0),('SKF_plan',None)]
    for name,f in arms:
        if name in ('v4_own','kap1','kap_sweep'):
            ka={'v4_own':kap_own,'kap1':1.0,'kap_sweep':KSW}[name]
            per,ex,_=run_ekf2(U,X,Tr,M,'H2',t0,t1,rss=ZS[mk],rrr=RR['elev'],dyf=np.ones(3),variant='A',kappa_s=ka); nis=ex['nis_s']
        elif name=='SKF_plan':
            per,ex=run_skf(U,X,Tr,M,t0,t1,RR['elev'],p['B1'],p['R23'],0.30,1.0,pos_only=True); nis=ex['nis_s']
        else:
            per,ex=run_skf(U,X,Tr,M,t0,t1,RR['elev'],p['B'],p['Rpk'],p['Lx']*f,p['Lp']*f); nis=ex['nis_s']
        rows.append(dict(run=run,model=mk,arm=name,kappa_own=kap_own,head_rmse_deg=per.head_rmse.median(),head_p95_deg=per.head_p95.median(),
            xy_rmse_cm=100*per.xy_rmse.median(),nees3=per.nees3.median(),mirror_seeds=int(per.mirror.sum()),nis_s=nis))
        q=rows[-1]; print(run,mk,name,'%.3f deg %.2f cm nees3 %.2f nis_s %.2f mirror %d'%(q['head_rmse_deg'],q['xy_rmse_cm'],q['nees3'],q['nis_s'],q['mirror_seeds']),flush=True)
    pd.DataFrame(rows).round(4).to_csv(f'D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/r30_work/out/ekf_skf_{run}.csv',index=False)
