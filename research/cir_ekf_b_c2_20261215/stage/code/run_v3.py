"""EKF v3: range geometry from MSK's heights (2026-12-11 03:08 UTC).
Anchor 1.8 m above floor, tag antenna 0.40-0.53 m -> vertical h = 1.27-1.40 m (mid 1.335).
Two range-bias models: 'table' = rbias(dx) from the sweep (elevation-dependent), 'const' = one bias from P012 (b = r_med(P012) - h).
Everything else as v2 (leg A range, kappa_s, pose-indexed s-error state, dy variance, Q). H0/H2s use no range and are unchanged."""
import os,sys,pickle; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ekf_v2 import *
OUT=os.path.join(os.environ.get('WORK','.'),'out')
class Model3(Model):
    def __init__(s,ST,kind,h,mode):
        super().__init__(ST,kind); s.h=h; s.mode=mode
        p=ST.loc[np.abs(ST.dx).idxmin()]
        s.b0=p.r_med-np.sqrt(p.dx**2+p.dy**2+h**2)
        s.RB=(ST.r_med-np.sqrt(ST.dx**2+ST.dy**2+h**2)).values
    def hr(s,x,y):
        dx,dy=x-AXd,y-AYd; rh=np.sqrt(dx**2+dy**2+s.h**2)
        b=np.interp(np.clip(dx,s.dx[0],s.dx[-1]),s.dx,s.RB) if s.mode=='table' else s.b0
        return rh+b, dx/rh, dy/rh
def rrr3(h,mode):
    rows=[]
    for i,r in ST.iterrows():
        Mi=Model3(ST if mode=='const' else ST.drop(i).reset_index(drop=True),'M4',h,mode)
        tt=T[(T.new_name==r.station)&(T.rng>0.5)&(T.rng<15)]
        e=tt.rng.values-Mi.hr(tt.dx.values+AXd,tt.dy.values+AYd)[0]; rows+=[(r.dx,v) for v in e]
    L=pd.DataFrame(rows,columns=['dx','e']); L['z']=zidx(L.dx)
    return L.groupby('z').e.apply(lambda v: np.mean(v**2)).reindex([0,1,2]).values, L
ZS={k:loso(k)[0]**2+SIG_SP**2 for k in ['M4','M5']}
res=[]; RHO={}
for run in ['B','C2']:
    Tr,_=truth(run); X=txn(run); X=X[(X.ok==True)&np.isfinite(X.s)].sort_values('t')
    xx,yy,pp=(np.interp(X.t,Tr.t,v) for v in (Tr.x,Tr.y,Tr.yaw)); e=X.s.values-Model(ST,'M5').hs(xx,pp)[0]
    RHO[run]=np.corrcoef(e[:-1],e[1:])[0,1]; res.append(pd.DataFrame(dict(dy=yy-AYd,e=e)))
R=pd.concat(res); bb=np.searchsorted(DYB,np.abs(R.dy)); v=np.array([np.mean(R.e[bb==i]**2) for i in range(3)]); DYF=v/v[0]
KAP={r:(1+p)/(1-p) for r,p in RHO.items()}
COMBOS=[(1.27,'table'),(1.335,'table'),(1.40,'table'),(1.27,'const'),(1.335,'const'),(1.40,'const'),(1.568,'const')]
geo=[]
for h,mode in COMBOS:
    rr,L=rrr3(h,mode); M=Model3(ST,'M4',h,mode)
    e=ST.r_med-M.hr(ST.dx.values+AXd,ST.dy.values+AYd)[0]; far=np.abs(ST.dx)>2.5
    geo.append(dict(h=h,mode=mode,b_P012=M.b0,rbias_min=M.RB.min(),rbias_max=M.RB.max(),
        station_rms_m=np.sqrt(np.mean(e**2)),far_resid_m=e[far].mean(),Rrr_zone=np.sqrt(rr).round(3).tolist()))
    print(geo[-1],flush=True)
pd.DataFrame(geo).round(4).to_csv(OUT+'/range_geometry_v3.csv',index=False)
rows=[]
for run in ['B','C2']:
    U=inputs(run); Tr,delta=truth(run); X=txn(run); X=X[X.ok==True].copy()
    X.loc[X.pair_leg!='A','range_direct_m']=np.nan
    t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max()); segs=[('full',t0,t1)]
    if run=='B':
        L=lidar(run); L=L[L.ok]; W=L.groupby('win').t.agg(['min','max'])
        segs+=[('lap1',W.loc['L006','min'],W.loc['T019','max']),('lap2_partial',W.loc['L020','min'],min(W.loc['L027','max'],t1))]
    for h,mode in COMBOS:
        rr,_=rrr3(h,mode)
        for seg,a,b_ in segs:
            for arm,mk,var in [('H1','M4','-'),('H2','M4','A'),('H2','M5','A'),('H2','M4','B'),('H2','M5','B')]:
                M=Model3(ST,mk,h,mode)
                per,ex,tr=run_ekf2(U,X,Tr,M,arm,a,b_,rss=ZS[mk],rrr=rr,dyf=DYF,variant=('B' if var=='B' else 'A'),
                                   kappa_s=(KAP[run] if var=='A' else 1.0))
                rows.append(dict(run=run,seg=seg,h=h,rbias=mode,arm=arm,model=mk,s_noise=dict(A='kappa_s',B='pose-indexed state').get(var,'-'),
                    head_rmse_deg=per.head_rmse.median(),xy_rmse_cm=100*per.xy_rmse.median(),mirror_seeds=int(per.mirror.sum()),
                    nees3=per.nees3.median(),rb_final_m=per.rb_final.median()))
                r=rows[-1]; print(run,seg,h,mode,arm,mk,var,'%.2f deg %.1f cm nees %.1f rb %.3f mirror %d'%(r['head_rmse_deg'],r['xy_rmse_cm'],r['nees3'],r['rb_final_m'],r['mirror_seeds']),flush=True)
            pd.DataFrame(rows).round(3).to_csv(OUT+'/ekf_v3_summary.csv',index=False)
