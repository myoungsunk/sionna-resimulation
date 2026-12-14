"""Schmidt-Kalman consider-bias version of ekf_v2.run_ekf2 (H2, variant A path, DYF=1).
s = h_s(x) + sb(zone)*u + v,  u unit-variance consider variable, u_hat = 0, K_u = 0.
u_{k+1} = phi_k u_k + w,  phi_k = exp(-|ds|/Lx - |dpsi|/Lpsi)  (pos_only: exp(-|ds|/Lx)).
Carries Pxu (S x NS). Range rows: G = 0. Pxx is the total error covariance (NEES uses it)."""
import numpy as np, pandas as pd
def run_skf(U,X,Tr,model,t0,t1,rrr,Bz,Rz,Lx,Lpsi,pos_only=False,
            arw_deg=0.08,scale=0.01,wheel=0.01,bg0_deg=0.03,bgrw=np.deg2rad(0.0003)**2,rb0=0.1,rbrw=0.01**2/100):
    u=U[(U.t>=t0)&(U.t<=t1)].reset_index(drop=True); x=X[(X.t>=t0)&(X.t<=t1)].reset_index(drop=True)
    S=len(SEEDS); rng=[np.random.default_rng(s) for s in SEEDS]
    tx,ty,tp=(lambda t: np.interp(t,Tr.t,Tr.x)),(lambda t: np.interp(t,Tr.t,Tr.y)),(lambda t: np.interp(t,Tr.t,Tr.yaw))
    ARW=np.deg2rad(arw_deg); NS=6; St=np.zeros((S,NS)); a=u.t.iloc[0]
    St[:,0]=tx(a)+np.array([g.normal(0,0.1) for g in rng]); St[:,1]=ty(a)+np.array([g.normal(0,0.1) for g in rng])
    St[:,2]=tp(a)+np.array([g.normal(0,np.deg2rad(3)) for g in rng])
    sb=np.sqrt(np.asarray(Bz,float)); Rz=np.asarray(Rz,float)
    P=np.zeros((S,NS,NS)); P[:,0,0]=P[:,1,1]=0.01; P[:,2,2]=np.deg2rad(3)**2; P[:,3,3]=np.deg2rad(bg0_deg)**2; P[:,4,4]=rb0**2
    Pxu=np.zeros((S,NS))
    xi=0; out=[]; nis={'r':[],'s':[]}
    ut,uw,ud=u.t.values,u.wz.values,u.ds.values
    for k in range(1,len(u)):
        dt=ut[k]-ut[k-1]; ds=ud[k]; dpm=0.5*(uw[k]+uw[k-1])*dt
        dpe=dpm-St[:,3]*dt; pm=St[:,2]+dpe/2; c,s=np.cos(pm),np.sin(pm)
        St[:,0]+=ds*c; St[:,1]+=ds*s; St[:,2]=St[:,2]+dpe
        F=np.tile(np.eye(NS),(S,1,1)); F[:,0,2]=-ds*s; F[:,1,2]=ds*c; F[:,2,3]=-dt
        Q=np.zeros((S,NS,NS)); qs=(wheel*ds)**2+1e-8
        Q[:,0,0]=qs*c*c+1e-8; Q[:,1,1]=qs*s*s+1e-8; Q[:,0,1]=Q[:,1,0]=qs*c*s
        Q[:,2,2]=ARW**2*dt+(scale*dpm)**2; Q[:,3,3]=bgrw*dt; Q[:,4,4]=rbrw*dt
        phi=np.exp(-abs(ds)/Lx) if pos_only else np.exp(-abs(ds)/Lx-abs(dpm)/Lpsi)
        P=F@P@F.transpose(0,2,1)+Q; Pxu=np.einsum('sij,sj->si',F,Pxu)*phi
        while xi<len(x) and x.t.iloc[xi]<=ut[k]:
            row=x.iloc[xi]; xi+=1
            for q in ('r','s'):
                Hr=np.zeros((S,NS)); G=np.zeros(S)
                if q=='r':
                    zm=row.range_direct_m
                    if not (0.5<zm<15): continue
                    hv,hx,hy=model.hr(St[:,0],St[:,1]); hv=hv+St[:,4]; Hr[:,0],Hr[:,1],Hr[:,4]=hx,hy,1.0
                    Rv=rrr[zidx(St[:,0]-AXd)]
                else:
                    zm=row.s
                    if not np.isfinite(zm): continue
                    hv,hx,hp=model.hs(St[:,0],St[:,2]); Hr[:,0],Hr[:,2]=hx,hp
                    zz=zidx(St[:,0]-AXd); G=sb[zz]; Rv=Rz[zz]
                nu=zm-hv
                PH=np.einsum('sij,sj->si',P,Hr)+Pxu*G[:,None]           # Pxx H' + Pxu G'
                HPu=np.einsum('si,si->s',Hr,Pxu)
                Sn=np.einsum('si,sij,sj->s',Hr,P,Hr)+2*HPu*G+G*G+Rv
                ni=nu**2/Sn; ok=ni<=GATE; nis[q]+=ni.tolist()
                K=PH/Sn[:,None]; K[~ok]=0; St=St+K*nu[:,None]
                I=np.tile(np.eye(NS),(S,1,1)); IKH=I-np.einsum('si,sj->sij',K,Hr)
                KG=K*G[:,None]
                A=np.einsum('sij,sj->si',IKH,Pxu)                         # (I-KH) Pxu
                P=IKH@P@IKH.transpose(0,2,1)-np.einsum('si,sj->sij',A,KG)-np.einsum('si,sj->sij',KG,A)+np.einsum('si,sj->sij',K,K)*(G*G+Rv)[:,None,None]
                Pxu=A-KG                                                    # (I-KH)Pxu - K G B (B=1)
            tt=row.t; e=np.stack([St[:,0]-tx(tt),St[:,1]-ty(tt),wrap(St[:,2]-tp(tt))],1)
            nees=np.einsum('si,sij,sj->s',e,np.linalg.inv(P[:,:3,:3]),e)
            out.append(dict(t=tt,ex=e[:,0],ey=e[:,1],eh=e[:,2],nees=nees))
    eh=np.rad2deg(np.array([o['eh'] for o in out])); exy=np.hypot(np.array([o['ex'] for o in out]),np.array([o['ey'] for o in out]))
    NE=np.array([o['nees'] for o in out])
    per=pd.DataFrame(dict(seed=SEEDS,head_rmse=np.sqrt((eh**2).mean(0)),head_p95=np.percentile(np.abs(eh),95,axis=0),
        xy_rmse=np.sqrt((exy**2).mean(0)),nees3=NE.mean(0),mirror=((np.abs(eh)>30).mean(0)>0.10).astype(int)))
    return per,dict(nis_s=np.mean(nis['s']) if nis['s'] else np.nan,nis_r=np.mean(nis['r']) if nis['r'] else np.nan)
