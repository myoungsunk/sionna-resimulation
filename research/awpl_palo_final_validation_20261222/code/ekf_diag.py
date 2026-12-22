"""Instrumented copy of the C6 kernel (research/awpl_c6_range_error_20261217/code/ekf.py, commit 1c66685).
Same equations, parameters, seeds, gate, update order. Additions (diagnosis only):
  Tr=..., X=... overrides (alternative reference / substituted range); log=True records per-update internals.
Paper configuration is not changed when no override is given."""
import sys, numpy as np, pandas as pd
import os
C6 = os.environ.get('C6_DIR', '/home/user/work/research/awpl_c6_range_error_20261217')
sys.path.insert(0, C6 + '/code')
import ekf as E
from ekf import Model, wrap, zidx, vt, AXd, AYd, SEEDS, GATE, COV, ROOT

def load(route):
    with np.load(ROOT/'inputs'/f'{route}.npz', allow_pickle=False) as f:
        return dict(txn=f['txn'], U=pd.DataFrame(f['U'], columns=['t','ds','wz']), X=pd.DataFrame(f['X'], columns=['t','s','range_direct_m']),
                    Tr=pd.DataFrame(f['Tr'], columns=['t','x','y','yaw']), win=f['win'])

def run(route, arm, Tr=None, X=None, log=False, kappa_r=None, update_bg=True, R_scale_r=1.0, win=None, jac_ref=False):
    d = load(route); U = d['U']; t0, t1 = d['win'] if win is None else win
    X = d['X'] if X is None else X; Tr = d['Tr'] if Tr is None else Tr
    model = Model(pd.read_csv(ROOT/'calibration/stations_22.csv', float_precision='round_trip'))
    rss = np.array(COV['V_s']); rrr = (COV['kappa_r'] if kappa_r is None else kappa_r)*np.array(COV['V_r_m2'])*R_scale_r
    kappa_s = COV['kappa_s']
    arw_deg=0.08; scale=0.01; wheel=0.01; bg0_deg=0.03; bgrw=np.deg2rad(0.0003)**2; rb0=0.1; rbrw=0.01**2/100
    u = U[(U.t>=t0)&(U.t<=t1)].reset_index(drop=True); x = X[(X.t>=t0)&(X.t<=t1)].reset_index(drop=True)
    S = len(SEEDS); rng = [np.random.default_rng(s) for s in SEEDS]
    tx,ty,tp = (lambda t: np.interp(t,Tr.t,Tr.x)),(lambda t: np.interp(t,Tr.t,Tr.y)),(lambda t: np.interp(t,Tr.t,Tr.yaw))
    ARW = np.deg2rad(arw_deg); NS = 6; St = np.zeros((S,NS)); a = u.t.iloc[0]
    St[:,0]=tx(a)+np.array([g.normal(0,0.1) for g in rng]); St[:,1]=ty(a)+np.array([g.normal(0,0.1) for g in rng])
    St[:,2]=tp(a)+0.0*np.where(np.arange(S)%2==0,1,-1)+np.array([g.normal(0,np.deg2rad(3)) for g in rng])
    P=np.zeros((S,NS,NS)); P[:,0,0]=P[:,1,1]=0.01; P[:,2,2]=np.deg2rad(3.0)**2; P[:,3,3]=np.deg2rad(bg0_deg)**2; P[:,4,4]=rb0**2
    ups=(['r'] if arm in ('H1','H2') else [])+(['s'] if arm=='H2' else [])
    xi=0; out=[]; L=[]; rej={'r':0,'s':0}; nupd={'r':0,'s':0}
    ut,uw,ud=u.t.values,u.wz.values,u.ds.values
    acc=dict(gyro=np.zeros(S),bias=np.zeros(S),r=np.zeros(S),s=np.zeros(S)); psi_init=St[:,2].copy()
    for k in range(1,len(u)):
        dt=ut[k]-ut[k-1]; ds=ud[k]; dpm=0.5*(uw[k]+uw[k-1])*dt
        dpe=dpm-St[:,3]*dt; pm=St[:,2]+dpe/2; c,s=np.cos(pm),np.sin(pm)
        acc['gyro']+=dpm; acc['bias']-=St[:,3]*dt
        St[:,0]+=ds*c; St[:,1]+=ds*s; St[:,2]=St[:,2]+dpe
        F=np.tile(np.eye(NS),(S,1,1))
        if jac_ref:
            pr=tp(0.5*(ut[k]+ut[k-1])); F[:,0,2]=-ds*np.sin(pr); F[:,1,2]=ds*np.cos(pr)
        else:
            F[:,0,2]=-ds*s; F[:,1,2]=ds*c
        F[:,2,3]=-dt
        Q=np.zeros((S,NS,NS)); qs=(wheel*ds)**2+1e-8
        Q[:,0,0]=qs*c*c+1e-8; Q[:,1,1]=qs*s*s+1e-8; Q[:,0,1]=Q[:,1,0]=qs*c*s
        Q[:,2,2]=ARW**2*dt+(scale*dpm)**2; Q[:,3,3]=bgrw*dt; Q[:,4,4]=rbrw*dt
        P=F@P@F.transpose(0,2,1)+Q
        while xi<len(x) and x.t.iloc[xi]<=ut[k]:
            row=x.iloc[xi]; xi+=1
            for q in ups:
                Hr=np.zeros((S,NS))
                if q=='r':
                    zm=row.range_direct_m
                    if not (0.5<zm<15): continue
                    if zidx(np.median(St[:,0])-AXd) not in (0,1,2): continue
                    hv,hx,hy=model.hr(St[:,0],St[:,1]); hv=hv+St[:,4]; Hr[:,0],Hr[:,1],Hr[:,4]=hx,hy,1.0
                    if jac_ref:
                        _,hx2,hy2=model.hr(np.full(S,tx(row.t)),np.full(S,ty(row.t))); Hr[:,0],Hr[:,1]=hx2,hy2
                    Rv=1.0*vt(St[:,0],St[:,1],rrr)
                else:
                    zm=row.s
                    if not np.isfinite(zm): continue
                    hv,hx,hp=model.hs(St[:,0],St[:,2]); Hr[:,0],Hr[:,2]=hx,hp
                    if jac_ref:
                        _,hx2,hp2=model.hs(np.full(S,tx(row.t)),np.full(S,tp(row.t))); Hr[:,0],Hr[:,2]=hx2,hp2
                    Rv=kappa_s*vt(St[:,0],St[:,1],rss)
                nu=zm-hv; PH=np.einsum('sij,sj->si',P,Hr); Sn=np.einsum('si,si->s',Hr,PH)+Rv; ni=nu**2/Sn; ok=ni<=GATE
                K=PH/Sn[:,None]; K[~ok]=0
                if not update_bg: K[:,3]=0
                if log:
                    tt=row.t
                    L.append(dict(t=tt,q=q,nu=nu.copy(),S=Sn.copy(),nis=ni.copy(),ok=ok.copy(),Kpsi=K[:,2].copy(),Kbg=K[:,3].copy(),
                        Kx=K[:,0].copy(),Ky=K[:,1].copy(),Kbr=K[:,4].copy(),dpsi=(K[:,2]*nu).copy(),dbg=(K[:,3]*nu).copy(),
                        Ppsi=P[:,2,2].copy(),Pxpsi=P[:,0,2].copy(),Pypsi=P[:,1,2].copy(),Ppsibr=P[:,2,4].copy(),Ppsibg=P[:,2,3].copy(),
                        Hx=Hr[:,0].copy(),Hy=Hr[:,1].copy(),Hpsi=Hr[:,2].copy(),
                        x=St[:,0].copy(),y=St[:,1].copy(),psi=St[:,2].copy(),bg=St[:,3].copy(),br=St[:,4].copy(),
                        xr=tx(tt),yr=ty(tt),psir=tp(tt),zm=zm))
                rej[q]+=int((~ok).sum()); nupd[q]+=S
                acc[q]+=K[:,2]*nu
                St=St+K*nu[:,None]
                IKH=np.tile(np.eye(NS),(S,1,1))-np.einsum('si,sj->sij',K,Hr)
                P=IKH@P@IKH.transpose(0,2,1)+np.einsum('si,sj->sij',K,K)*Rv[:,None,None]
            tt=row.t; e=np.stack([St[:,0]-tx(tt),St[:,1]-ty(tt),wrap(St[:,2]-tp(tt))],1)
            out.append(dict(t=tt,ex=e[:,0],ey=e[:,1],eh=e[:,2],x=St[:,0].copy(),y=St[:,1].copy(),psi=St[:,2].copy(),bg=St[:,3].copy(),br=St[:,4].copy(),
                            Ppsi=P[:,2,2].copy(),Pxx=P[:,0,0].copy(),Pyy=P[:,1,1].copy(),Pfull=P[:,:3,:3].copy(),
                            acc_gyro=acc['gyro'].copy(),acc_bias=acc['bias'].copy(),acc_r=acc['r'].copy(),acc_s=acc['s'].copy(),psi_init=psi_init,psi_ref0=tp(ut[0])))
    eh=np.rad2deg(np.array([o['eh'] for o in out])); exy=np.hypot(np.array([o['ex'] for o in out]),np.array([o['ey'] for o in out]))
    per=pd.DataFrame(dict(seed=SEEDS,head_rmse=np.sqrt((eh**2).mean(0)),xy_rmse=np.sqrt((exy**2).mean(0))))
    return per, out, L, dict(rej=rej,nupd=nupd)

def table(per): return float(per.head_rmse.median()), float(100*per.xy_rmse.median())

if __name__=='__main__':
    for r in ('Loop','Zigzag'):
        for a in ('H0','H1','H2'):
            per,out,_,_=run(r,a); exp=pd.read_csv(f'{C6}/results/series/kr716_{r}_{a}.csv')
            print(r,a,table(per), float(np.abs(per.head_rmse.values-exp.head_rmse.values).max()) if 'head_rmse' in exp else exp.columns.tolist())
