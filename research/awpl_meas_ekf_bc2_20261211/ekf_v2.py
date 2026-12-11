"""EKF v2 (MSK's changes, 2026-12-11):
- range: HZ fixed at the measured 1.568 m, rbias(dx) absorbs the rest, plus a range-bias state (sigma0 0.1 m);
- s: kappa_s separate from range (variant A: kappa from residual lag-1 autocorr, (1+rho)/(1-rho));
     variant B: pose-indexed s-error state, Gauss-Markov in travelled distance (L_d 0.2 m) and heading change (L_psi 10 deg);
- R_ss(dx,|dy|): zone LOSO variance times a |dy| factor (variance only, no mean correction);
- range from pair leg A only (leg B range is noisier and slowly varying; set in run_v2.py);
- Q: ARW 0.08 deg/sqrt(s) and rate random walk 0.0003 deg/s/sqrt(s) from a fit of the gyro-vs-mapICP Allan deviation while driving
  (angle white noise 0.06-0.07 deg separated out), gyro bias sigma0 0.03 deg/s."""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ekf_meas import *
HZ2=1.568
ST2=ST.copy(); ST2['rbias']=ST2.r_med-np.sqrt(ST2.dx**2+ST2.dy**2+HZ2**2)
class Model2(Model):
    def hr(s,x,y):
        dx,dy=x-AXd,y-AYd; rh=np.sqrt(dx**2+dy**2+HZ2**2)
        return rh+np.interp(np.clip(dx,s.dx[0],s.dx[-1]),s.dx,s.RB), dx/rh, dy/rh
def loso_r2():
    rows=[]
    for i,r in ST2.iterrows():
        Mi=Model2(ST2.drop(i).reset_index(drop=True),'M4'); tt=T[(T.new_name==r.station)&(T.rng>0.5)&(T.rng<15)]
        e=tt.rng.values-Mi.hr(tt.dx.values+AXd,tt.dy.values+AYd)[0]; rows+=[(r.dx,v) for v in e]
    L=pd.DataFrame(rows,columns=['dx','e']); L['z']=zidx(L.dx)
    return L.groupby('z').e.apply(lambda v: np.mean(v**2)).reindex([0,1,2]).values
DYB=np.array([0.15,0.35])
def dyfac(dy,fac): return fac[np.searchsorted(DYB,np.abs(dy))]
def run_ekf2(U,X,Tr,model,arm,t0,t1,rss,rrr,dyf,variant='A',kappa_s=1.0,kappa_r=1.0,
             arw_deg=0.08,scale=0.01,wheel=0.01,bg0_deg=0.03,bgrw=np.deg2rad(0.0003)**2,rzones=(0,1,2),
             rb0=0.1,rbrw=0.01**2/100,slow=0.7,Ld=0.2,Lpsi=np.deg2rad(10)):
    u=U[(U.t>=t0)&(U.t<=t1)].reset_index(drop=True); x=X[(X.t>=t0)&(X.t<=t1)].reset_index(drop=True)
    S=len(SEEDS); rng=[np.random.default_rng(s) for s in SEEDS]
    tx,ty,tp=(lambda t: np.interp(t,Tr.t,Tr.x)),(lambda t: np.interp(t,Tr.t,Tr.y)),(lambda t: np.interp(t,Tr.t,Tr.yaw))
    ARW=np.deg2rad(arw_deg); NS=6; St=np.zeros((S,NS)); a=u.t.iloc[0]
    St[:,0]=tx(a)+np.array([g.normal(0,0.1) for g in rng]); St[:,1]=ty(a)+np.array([g.normal(0,0.1) for g in rng])
    St[:,2]=tp(a)+np.array([g.normal(0,np.deg2rad(3)) for g in rng])
    use_es=(variant=='B')
    def rs(xx,yy): return rss[zidx(xx-AXd)]*dyfac(yy-AYd,dyf)
    P=np.zeros((S,NS,NS)); P[:,0,0]=P[:,1,1]=0.01; P[:,2,2]=np.deg2rad(3)**2; P[:,3,3]=np.deg2rad(bg0_deg)**2; P[:,4,4]=rb0**2
    P[:,5,5]=slow*rs(St[:,0],St[:,1]) if use_es else 0.0
    ups=(['r'] if arm in ('H1','H2') else [])+(['s'] if arm in ('H2','H2s') else [])
    xi=0; out=[]; nis={'r':[],'s':[]}; rej={'r':0,'s':0}; nupd={'r':0,'s':0}
    ut,uw,ud=u.t.values,u.wz.values,u.ds.values
    for k in range(1,len(u)):
        dt=ut[k]-ut[k-1]; ds=ud[k]; dpm=0.5*(uw[k]+uw[k-1])*dt
        dpe=dpm-St[:,3]*dt; pm=St[:,2]+dpe/2; c,s=np.cos(pm),np.sin(pm)
        St[:,0]+=ds*c; St[:,1]+=ds*s; St[:,2]=St[:,2]+dpe
        F=np.tile(np.eye(NS),(S,1,1)); F[:,0,2]=-ds*s; F[:,1,2]=ds*c; F[:,2,3]=-dt
        Q=np.zeros((S,NS,NS)); qs=(wheel*ds)**2+1e-8
        Q[:,0,0]=qs*c*c+1e-8; Q[:,1,1]=qs*s*s+1e-8; Q[:,0,1]=Q[:,1,0]=qs*c*s
        Q[:,2,2]=ARW**2*dt+(scale*dpm)**2; Q[:,3,3]=bgrw*dt; Q[:,4,4]=rbrw*dt
        if use_es:
            phi=np.exp(-abs(ds)/Ld-abs(dpm)/Lpsi); St[:,5]*=phi; F[:,5,5]=phi; Q[:,5,5]=slow*rs(St[:,0],St[:,1])*(1-phi**2)
        P=F@P@F.transpose(0,2,1)+Q
        while xi<len(x) and x.t.iloc[xi]<=ut[k]:
            row=x.iloc[xi]; xi+=1
            for q in ups:
                Hr=np.zeros((S,NS))
                if q=='r':
                    zm=row.range_direct_m
                    if not (0.5<zm<15): continue
                    if zidx(np.median(St[:,0])-AXd) not in rzones: continue
                    hv,hx,hy=model.hr(St[:,0],St[:,1]); hv=hv+St[:,4]; Hr[:,0],Hr[:,1],Hr[:,4]=hx,hy,1.0
                    Rv=kappa_r*rrr[zidx(St[:,0]-AXd)]
                else:
                    zm=row.s
                    if not np.isfinite(zm): continue
                    hv,hx,hp=model.hs(St[:,0],St[:,2]); Hr[:,0],Hr[:,2]=hx,hp
                    if use_es: hv=hv+St[:,5]; Hr[:,5]=1.0; Rv=(1-slow)*rs(St[:,0],St[:,1])
                    else: Rv=kappa_s*rs(St[:,0],St[:,1])
                nu=zm-hv; PH=np.einsum('sij,sj->si',P,Hr); Sn=np.einsum('si,si->s',Hr,PH)+Rv; ni=nu**2/Sn; ok=ni<=GATE
                nis[q]+=ni.tolist(); rej[q]+=int((~ok).sum()); nupd[q]+=S
                K=PH/Sn[:,None]; K[~ok]=0; St=St+K*nu[:,None]
                IKH=np.tile(np.eye(NS),(S,1,1))-np.einsum('si,sj->sij',K,Hr)
                P=IKH@P@IKH.transpose(0,2,1)+np.einsum('si,sj->sij',K,K)*Rv[:,None,None]
            tt=row.t; e=np.stack([St[:,0]-tx(tt),St[:,1]-ty(tt),wrap(St[:,2]-tp(tt))],1)
            nees=np.einsum('si,sij,sj->s',e,np.linalg.inv(P[:,:3,:3]),e)
            out.append(dict(t=tt,ex=e[:,0],ey=e[:,1],eh=e[:,2],nees=nees,rb=St[:,4].copy()))
    eh=np.rad2deg(np.array([o['eh'] for o in out])); exy=np.hypot(np.array([o['ex'] for o in out]),np.array([o['ey'] for o in out]))
    NE=np.array([o['nees'] for o in out])
    per=pd.DataFrame(dict(seed=SEEDS,head_rmse=np.sqrt((eh**2).mean(0)),head_p95=np.percentile(np.abs(eh),95,axis=0),
        xy_rmse=np.sqrt((exy**2).mean(0)),nees3=NE.mean(0),mirror=((np.abs(eh)>30).mean(0)>0.10).astype(int),
        rb_final=out[-1]['rb']))
    ex=dict(nis_r=np.mean(nis['r']) if nis['r'] else np.nan,nis_s=np.mean(nis['s']) if nis['s'] else np.nan,
            rej_s=rej['s']/max(nupd['s'],1),dur_s=u.t.iloc[-1]-u.t.iloc[0])
    trace=pd.DataFrame(dict(t=[o['t'] for o in out],eh_med=np.median(eh,1),exy_med=np.median(exy,1)))
    return per,ex,trace
