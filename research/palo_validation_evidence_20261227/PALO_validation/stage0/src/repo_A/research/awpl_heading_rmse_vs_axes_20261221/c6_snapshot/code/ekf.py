"""Offline C6 filter for the two frozen runs. All distances in metres, angles in radians internally.
The propagation and update loop is the archived run_ekf5f kernel with the recorded C6 substitutions.
"""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / 'coefficients.json').read_bytes())
AXd, AYd = CONFIG['geometry']['drive_anchor_m']
H = CONFIG['geometry']['height_difference_m']
SEEDS = CONFIG['filter']['seeds']
GATE = CONFIG['filter']['gate_nis']
COV = CONFIG['covariance']
GRID = np.asarray(COV['horizontal_knots_m'])

def vt(x,y,v):
    return np.interp(np.hypot(x-AXd,y-AYd), GRID, v)

def wrap(a):
    return (a+np.pi) % (2*np.pi) - np.pi

def zidx(d):
    return np.where(abs(d)<.8,0,np.where(abs(d)<2,1,2))

class Model:
    def __init__(self, stations):
        self.dx = stations.dx.values
        self.C0, self.A, self.B = (stations[k].values for k in ('c0','a','b'))
        self.dC0, self.dA, self.dB = (np.gradient(v,self.dx) for v in (self.C0,self.A,self.B))
        r = CONFIG['range_model']
        self.c = np.array([r['b0_m_fixed'],r['b1_m_fitted']])

    def hr(self,x,y):
        # The kernel adds the dynamic b_r state after evaluating this function.
        dx=x-AXd;dy=y-AYd;rho2=dx*dx+dy*dy;L2=rho2+H*H;L=np.sqrt(L2)
        b0,b1=self.c; J=1/L+2*b1*H*H/(L2*L2)
        return L+b0+b1*rho2/L2,dx*J,dy*J

    def hs(self,x,psi):
        # Interpolate station gradients separately from the values.
        d=x-AXd
        dc=np.clip(d,self.dx[0],self.dx[-1])
        inr=(d>self.dx[0])&(d<self.dx[-1])
        c2,s2=np.cos(2*psi),np.sin(2*psi)
        a,b=np.interp(dc,self.dx,self.A),np.interp(dc,self.dx,self.B)
        hx=np.interp(dc,self.dx,self.dC0)+np.interp(dc,self.dx,self.dA)*c2+np.interp(dc,self.dx,self.dB)*s2
        return np.interp(dc,self.dx,self.C0)+a*c2+b*s2, np.where(inr,hx,0.0), -2*a*s2+2*b*c2

def run(route, arm, stride=1, offset=0, kr=None):
    if route not in CONFIG['filter']['routes'] or arm not in CONFIG['filter']['arms']:
        raise ValueError('Unknown route or arm')
    if not (stride >= 1 and 0 <= offset < stride):
        raise ValueError('Invalid RF offset')
    path = ROOT/'inputs'/f'{route}.npz'
    with np.load(path, allow_pickle=False) as file:
        txn=file['txn']
        U=pd.DataFrame(file['U'],columns=['t','ds','wz'])
        X=pd.DataFrame(file['X'],columns=['t','s','range_direct_m'])
        Tr=pd.DataFrame(file['Tr'],columns=['t','x','y','yaw'])
        t0,t1=file['win']
    if stride>1:
        X.loc[(txn//2)%stride!=offset,['range_direct_m','s']]=np.nan
    model=Model(pd.read_csv(ROOT/'calibration/stations_22.csv',float_precision='round_trip'))
    rss=np.array(COV['V_s'])
    rrr=(COV['kappa_r'] if kr is None else kr)*np.array(COV['V_r_m2'])
    mk=hashlib.sha256();pstate=hashlib.sha256();rseq=hashlib.sha256()
    def observe(s,p,v,a):
        mk.update(a.tobytes())
        pstate.update(s.tobytes());pstate.update(p.tobytes())
        rseq.update(v.tobytes())

    # Preserve the archived inactive sixth state, update order, gate and trace sampling.
    # V_r is scaled at the knots. V_s is scaled immediately after interpolation.
    def run_ekf5f(U,X,Tr,model,arm,t0,t1,rss,rrr,dyf,variant='A',kappa_s=1.0,kappa_r=1.0,
                 arw_deg=0.08,scale=0.01,wheel=0.01,bg0_deg=0.03,bgrw=np.deg2rad(0.0003)**2,rzones=(0,1,2),
                 rb0=0.1,psi0_off_deg=0.0,psi0_sig_deg=3.0,zupt=False,s_far_off=False,rbrw=0.01**2/100,slow=0.7,Ld=0.2,Lpsi=np.deg2rad(10)):
        u=U[(U.t>=t0)&(U.t<=t1)].reset_index(drop=True); x=X[(X.t>=t0)&(X.t<=t1)].reset_index(drop=True)
        S=len(SEEDS); rng=[np.random.default_rng(s) for s in SEEDS]
        tx,ty,tp=(lambda t: np.interp(t,Tr.t,Tr.x)),(lambda t: np.interp(t,Tr.t,Tr.y)),(lambda t: np.interp(t,Tr.t,Tr.yaw))
        ARW=np.deg2rad(arw_deg); NS=6; St=np.zeros((S,NS)); a=u.t.iloc[0]
        St[:,0]=tx(a)+np.array([g.normal(0,0.1) for g in rng]); St[:,1]=ty(a)+np.array([g.normal(0,0.1) for g in rng])
        St[:,2]=tp(a)+np.deg2rad(psi0_off_deg)*np.where(np.arange(S)%2==0,1,-1)+np.array([g.normal(0,np.deg2rad(3)) for g in rng])
        use_es=(variant=='B')
        def rs(xx,yy): return vt(xx,yy,rss)
        P=np.zeros((S,NS,NS)); P[:,0,0]=P[:,1,1]=0.01; P[:,2,2]=np.deg2rad(psi0_sig_deg)**2; P[:,3,3]=np.deg2rad(bg0_deg)**2; P[:,4,4]=rb0**2
        P[:,5,5]=slow*rs(St[:,0],St[:,1]) if use_es else 0.0
        ups=(['r'] if arm in ('H1','H2') else [])+(['s'] if arm in ('H2','H2s') else [])
        xi=0; out=[]; nis={'r':[],'s':[]}; rej={'r':0,'s':0}; nupd={'r':0,'s':0}
        ut,uw,ud=u.t.values,u.wz.values,u.ds.values
        ust=u.still.values if (zupt and 'still' in u) else np.zeros(len(u),bool)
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
            if ust[k]:  # zero-rate update at standstill: measured rate = gyro bias + white noise
                Hz=np.zeros((S,NS)); Hz[:,3]=1.0; Rz=ARW**2/dt; nu=uw[k]-St[:,3]; PH=P[:,:,3]; Sn=P[:,3,3]+Rz; K=PH/Sn[:,None]
                St=St+K*nu[:,None]; IKH=np.tile(np.eye(NS),(S,1,1))-np.einsum('si,sj->sij',K,Hz); P=IKH@P@IKH.transpose(0,2,1)+np.einsum('si,sj->sij',K,K)*Rz
            while xi<len(x) and x.t.iloc[xi]<=ut[k]:
                row=x.iloc[xi]; xi+=1
                for q in ups:
                    Hr=np.zeros((S,NS))
                    if q=='r':
                        zm=row.range_direct_m
                        if not (0.5<zm<15): continue
                        if zidx(np.median(St[:,0])-AXd) not in rzones: continue
                        hv,hx,hy=model.hr(St[:,0],St[:,1]); hv=hv+St[:,4]; Hr[:,0],Hr[:,1],Hr[:,4]=hx,hy,1.0
                        Rv=kappa_r*vt(St[:,0],St[:,1],rrr)
                    else:
                        zm=row.s
                        if not np.isfinite(zm): continue
                        if s_far_off and zidx(np.median(St[:,0])-AXd)==2: continue
                        hv,hx,hp=model.hs(St[:,0],St[:,2]); Hr[:,0],Hr[:,2]=hx,hp
                        if use_es: hv=hv+St[:,5]; Hr[:,5]=1.0; Rv=(1-slow)*rs(St[:,0],St[:,1])
                        else: Rv=kappa_s*rs(St[:,0],St[:,1])
                    nu=zm-hv; PH=np.einsum('sij,sj->si',P,Hr); Sn=np.einsum('si,si->s',Hr,PH)+Rv; ni=nu**2/Sn; ok=ni<=GATE
                    observe(St,P,Rv,ok); nis[q]+=ni.tolist(); rej[q]+=int((~ok).sum()); nupd[q]+=S
                    K=PH/Sn[:,None]; K[~ok]=0; St=St+K*nu[:,None]
                    IKH=np.tile(np.eye(NS),(S,1,1))-np.einsum('si,sj->sij',K,Hr)
                    P=IKH@P@IKH.transpose(0,2,1)+np.einsum('si,sj->sij',K,K)*Rv[:,None,None]
                tt=row.t; pstate.update(St.tobytes());pstate.update(P.tobytes()); e=np.stack([St[:,0]-tx(tt),St[:,1]-ty(tt),wrap(St[:,2]-tp(tt))],1)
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
        return per,ex,trace,(np.array([o["t"] for o in out]),eh,exy,rej,nupd)

    result,_,_,(ts,hd,xy,rej,nupd)=run_ekf5f(
        U,X,Tr,model,arm,t0,t1,rss,rrr,np.ones(3),
        kappa_s=COV['kappa_s'],kappa_r=1.0,zupt=False)
    traces = dict(t=ts,h=hd,p=xy*100)
    checks = dict(gates=mk.hexdigest(),states_P=pstate.hexdigest(),R=rseq.hexdigest(),
                  rejected=rej,updates=nupd)
    return result,traces,checks
