import os
"""Measured-data EKF (B, C2 R13, 2026-12-11) with the measured SWB-C station-sweep model.
State [x, y, psi, b_g] in the drive (P01) frame. Prediction at /imu rate: wheel distance from /odom
position increments, heading increment from /imu z-rate. Updates per UWB txn: range (H1/H2) and s (H2s/H2).
Truth: scan-to-map ICP on the static reference map (yaw shifted by the per-run laser/P01 offset)."""
import sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from load import *; from truth import truth; from model import *
GATE=10.83; SEEDS=list(range(10,30))
def wrap(a): return (a+np.pi)%(2*np.pi)-np.pi
def inputs(run):
    I=bag(run,'/imu'); O=bag(run,'/odom'); w=wmm(run)
    ti=np.array([d['stamp_ns'] for d in I])*1e-9-w*1e-9; wz=np.array([d['w'][2] for d in I])
    to=np.array([d['stamp_ns'] for d in O])*1e-9-w*1e-9; px=np.array([d['p'][0] for d in O]); py=np.array([d['p'][1] for d in O])
    vx=np.array([d['v'][0] for d in O])
    if len(ti)!=len(to) or not np.allclose(ti,to):  # short-route runs: one extra /imu or /odom message; keep stamps present in both
        ki=np.isin(I_ns:=np.array([d['stamp_ns'] for d in I]),O_ns:=np.array([d['stamp_ns'] for d in O])); ko=np.isin(O_ns,I_ns)
        assert ki.sum()>=len(ti)-3 and ko.sum()>=len(to)-3, (len(ti),len(to),ki.sum(),ko.sum())
        ti,wz=ti[ki],wz[ki]; to,px,py,vx=to[ko],px[ko],py[ko],vx[ko]
    assert np.allclose(ti,to)
    dp=np.r_[0,np.hypot(np.diff(px),np.diff(py))]*np.sign(np.r_[0,vx[1:]+vx[:-1]]+1e-12)
    return pd.DataFrame(dict(t=ti,wz=wz,ds=dp))
def run_ekf(U,X,Tr,model,arm,t0,t1,arw_deg=0.06,scale=0.01,rss=None,rrr=None,wheel=0.01,kappa_s=1.0,kappa_r=1.0,rbias_sig=0.0):
    u=U[(U.t>=t0)&(U.t<=t1)].reset_index(drop=True); x=X[(X.t>=t0)&(X.t<=t1)].reset_index(drop=True)
    S=len(SEEDS); rng=[np.random.default_rng(s) for s in SEEDS]
    tx,ty,tp=(lambda t: np.interp(t,Tr.t,Tr.x)),(lambda t: np.interp(t,Tr.t,Tr.y)),(lambda t: np.interp(t,Tr.t,Tr.yaw))
    ARW,BSIG=np.deg2rad(arw_deg),np.deg2rad(0.01)
    NS=5; St=np.zeros((S,NS)); a=u.t.iloc[0]
    St[:,0]=tx(a)+np.array([g.normal(0,0.1) for g in rng]); St[:,1]=ty(a)+np.array([g.normal(0,0.1) for g in rng])
    St[:,2]=tp(a)+np.array([g.normal(0,np.deg2rad(3)) for g in rng])
    P=np.zeros((S,NS,NS)); P[:,0,0]=P[:,1,1]=0.01; P[:,2,2]=np.deg2rad(3)**2; P[:,3,3]=BSIG**2; P[:,4,4]=rbias_sig**2
    ups=(['r'] if arm in ('H1','H2') else [])+(['s'] if arm in ('H2','H2s') else [])
    xi=0; out=[]; nis={'r':[], 's':[]}; rej={'r':0,'s':0}; nupd={'r':0,'s':0}
    ut,uw,ud=u.t.values,u.wz.values,u.ds.values
    for k in range(1,len(u)):
        dt=ut[k]-ut[k-1]; ds=ud[k]; dpm=0.5*(uw[k]+uw[k-1])*dt
        dpe=dpm-St[:,3]*dt; pm=St[:,2]+dpe/2; c,s=np.cos(pm),np.sin(pm)
        St[:,0]+=ds*c; St[:,1]+=ds*s; St[:,2]=St[:,2]+dpe
        F=np.tile(np.eye(NS),(S,1,1)); F[:,0,2]=-ds*s; F[:,1,2]=ds*c; F[:,2,3]=-dt
        Q=np.zeros((S,NS,NS)); qs=(wheel*ds)**2+1e-8
        Q[:,0,0]=qs*c*c+1e-8; Q[:,1,1]=qs*s*s+1e-8; Q[:,0,1]=Q[:,1,0]=qs*c*s
        Q[:,2,2]=ARW**2*dt+(scale*dpm)**2; Q[:,3,3]=1e-12*dt
        P=F@P@F.transpose(0,2,1)+Q
        while xi<len(x) and x.t.iloc[xi]<=ut[k]:
            row=x.iloc[xi]; xi+=1
            for q in ups:
                Hr=np.zeros((S,NS))
                if q=='r':
                    zm=row.range_direct_m
                    if not (0.5<zm<15): continue
                    hv,hx,hy=model.hr(St[:,0],St[:,1]); hv=hv+St[:,4]; Hr[:,0],Hr[:,1]=hx,hy; Hr[:,4]=1.0 if rbias_sig>0 else 0.0; Rv=kappa_r*rrr[zidx(St[:,0]-AXd)]
                else:
                    zm=row.s
                    if not np.isfinite(zm): continue
                    hv,hx,hp=model.hs(St[:,0],St[:,2]); Hr[:,0],Hr[:,2]=hx,hp; Rv=kappa_s*rss[zidx(St[:,0]-AXd)]
                nu=zm-hv; PH=np.einsum('sij,sj->si',P,Hr); Sn=np.einsum('si,si->s',Hr,PH)+Rv; ni=nu**2/Sn; ok=ni<=GATE
                nis[q]+=ni.tolist(); rej[q]+=int((~ok).sum()); nupd[q]+=S
                K=PH/Sn[:,None]; K[~ok]=0
                St=St+K*nu[:,None]
                IKH=np.tile(np.eye(NS),(S,1,1))-np.einsum('si,sj->sij',K,Hr)
                P=IKH@P@IKH.transpose(0,2,1)+np.einsum('si,sj->sij',K,K)*Rv[:,None,None]
            tt=row.t
            e=np.stack([St[:,0]-tx(tt),St[:,1]-ty(tt),wrap(St[:,2]-tp(tt))],1)
            nees=np.einsum('si,sij,sj->s',e,np.linalg.inv(P[:,:3,:3]),e)
            out.append(dict(t=tt,ex=e[:,0],ey=e[:,1],eh=e[:,2],nees=nees,xt=tx(tt)))
    E=out; eh=np.rad2deg(np.array([o['eh'] for o in E])); exy=np.hypot(np.array([o['ex'] for o in E]),np.array([o['ey'] for o in E]))
    NE=np.array([o['nees'] for o in E])
    per=pd.DataFrame(dict(seed=SEEDS,head_rmse=np.sqrt((eh**2).mean(0)),head_p95=np.percentile(np.abs(eh),95,axis=0),
        xy_rmse=np.sqrt((exy**2).mean(0)),xy_p95=np.percentile(exy,95,axis=0),nees3=NE.mean(0),
        mirror=((np.abs(eh)>30).mean(0)>0.10).astype(int),final_head=np.abs(eh[-1]),final_xy=exy[-1]))
    ex=dict(nis_r=np.mean(nis['r']) if nis['r'] else np.nan,nis_s=np.mean(nis['s']) if nis['s'] else np.nan,
            rej_r=rej['r']/max(nupd['r'],1),rej_s=rej['s']/max(nupd['s'],1),dur_s=u.t.iloc[-1]-u.t.iloc[0],n_txn=len(E))
    trace=pd.DataFrame(dict(t=[o['t'] for o in E],eh_med=np.median(eh,1),exy_med=np.median(exy,1),xt=[o['xt'] for o in E]))
    return per,ex,trace,eh,exy
