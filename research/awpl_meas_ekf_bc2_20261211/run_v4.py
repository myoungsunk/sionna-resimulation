"""EKF v4: h = 1.568 m (confirmed: anchor 1.8 m, tag antenna 0.232 m). Range-bias models without a per-station table:
- 'elev': b(el) = b0 + b1*cos(el), el = elevation angle from the tag to the anchor (fit over all sweep stations);
- 'scale': r = k*d + b (range scale error);
compared with 'table' (v2, per-station rbias(dx)) and 'const' (one bias from P012). Rest as v2."""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ekf_v2 import *
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'run_v3.py')).read().split('COMBOS=')[0])  # Model3, ZS, DYF, KAP
OUT=os.path.join(os.environ.get('WORK','.'),'out'); H=1.568
class Model4(Model3):
    def __init__(s,ST,kind,mode):
        super().__init__(ST,kind,H,'table' if mode=='table' else 'const'); s.m4=mode
        rho=np.sqrt(ST.dx**2+ST.dy**2); d=np.sqrt(rho**2+H**2); ce=rho/d
        if mode=='elev': s.c=np.linalg.lstsq(np.c_[np.ones(len(d)),ce],ST.r_med-d,rcond=None)[0]
        if mode=='scale': s.c=np.linalg.lstsq(np.c_[d,np.ones(len(d))],ST.r_med,rcond=None)[0]
    def hr(s,x,y):
        if s.m4 in ('table','const'): return super().hr(x,y)
        dx,dy=x-AXd,y-AYd; d=np.sqrt(dx**2+dy**2+H**2); rho=np.hypot(dx,dy)
        if s.m4=='elev':
            # d/dx of b1*rho/d = b1*(dx/(rho*d) - rho*dx/d^3)
            b0,b1=s.c; v=d+b0+b1*rho/d; g=b1*(1/(rho+1e-9)/d-rho/d**3)
            return v, dx/d+g*dx, dy/d+g*dy
        k,b=s.c; return k*d+b, k*dx/d, k*dy/d
def rrr4(mode,leave=True):
    rows=[]
    for i,r in ST.iterrows():
        Mi=Model4(ST.drop(i).reset_index(drop=True) if (leave and mode!='const') else ST,'M4',mode)
        tt=T[(T.new_name==r.station)&(T.rng>0.5)&(T.rng<15)]
        e=tt.rng.values-Mi.hr(tt.dx.values+AXd,tt.dy.values+AYd)[0]; rows+=[(r.dx,v) for v in e]
    L=pd.DataFrame(rows,columns=['dx','e']); L['z']=zidx(L.dx)
    return L.groupby('z').e.apply(lambda v: np.mean(v**2)).reindex([0,1,2]).values
MODES=['table','const','elev','scale']; geo=[]; RR={}
for mode in MODES:
    M=Model4(ST,'M4',mode); RR[mode]=rrr4(mode)
    e=ST.r_med-M.hr(ST.dx.values+AXd,ST.dy.values+AYd)[0]; far=np.abs(ST.dx)>2.5
    geo.append(dict(mode=mode,params=(np.round(M.c,4).tolist() if mode in('elev','scale') else (round(M.b0,4) if mode=='const' else 'per station')),
        station_rms_m=np.sqrt(np.mean(e**2)),far_resid_m=e[far].mean(),loso_Rrr_zone_m=np.sqrt(RR[mode]).round(3).tolist()))
    print(geo[-1],flush=True)
pd.DataFrame(geo).to_csv(OUT+'/range_geometry_v4.csv',index=False)
rows=[]
for run in ['B','C2']:
    U=inputs(run); Tr,delta=truth(run); X=txn(run); X=X[X.ok==True].copy()
    X.loc[X.pair_leg!='A','range_direct_m']=np.nan
    t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max()); segs=[('full',t0,t1)]
    if run=='B':
        L=lidar(run); L=L[L.ok]; W=L.groupby('win').t.agg(['min','max'])
        segs+=[('lap1',W.loc['L006','min'],W.loc['T019','max']),('lap2_partial',W.loc['L020','min'],min(W.loc['L027','max'],t1))]
    for mode in MODES:
        for seg,a,b_ in segs:
            for arm,mk,var in [('H1','M4','-'),('H2','M4','A'),('H2','M5','A'),('H2','M4','B'),('H2','M5','B')]:
                M=Model4(ST,mk,mode)
                per,ex,tr=run_ekf2(U,X,Tr,M,arm,a,b_,rss=ZS[mk],rrr=RR[mode],dyf=DYF,variant=('B' if var=='B' else 'A'),
                                   kappa_s=(KAP[run] if var=='A' else 1.0))
                rows.append(dict(run=run,seg=seg,rbias=mode,arm=arm,model=mk,s_noise=dict(A='kappa_s',B='pose-indexed state').get(var,'-'),
                    head_rmse_deg=per.head_rmse.median(),xy_rmse_cm=100*per.xy_rmse.median(),mirror_seeds=int(per.mirror.sum()),
                    nees3=per.nees3.median(),rb_final_m=per.rb_final.median()))
                r=rows[-1]; print(run,seg,mode,arm,mk,var,'%.2f deg %.1f cm nees %.1f rb %.3f'%(r['head_rmse_deg'],r['xy_rmse_cm'],r['nees3'],r['rb_final_m']),flush=True)
            pd.DataFrame(rows).round(3).to_csv(OUT+'/ekf_v4_summary.csv',index=False)
