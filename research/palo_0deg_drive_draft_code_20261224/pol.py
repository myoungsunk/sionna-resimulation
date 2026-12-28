# Replay the C6 filter with s-skip policies on the frozen Loop/Zigzag inputs, whole and cut into single laps.
import numpy as np, pandas as pd, sys, json
B='c6/research/awpl_dlp_vs_anchors_20261221/c6_snapshot/'; sys.path.insert(0,B+'code'); sys.dont_write_bytecode=True
import ekf
from ekf import *
M=Model(pd.read_csv(B+'calibration/stations_22.csv',float_precision='round_trip'))
rss=np.array(COV['V_s']); rrr=COV['kappa_r']*np.array(COV['V_r_m2'])
def load(r):
    f=np.load(B+f'inputs/{r}.npz'); return f['U'],f['X'],f['Tr'],f['win']
def rep(r,pol,t0=None,t1=None):
    U,X,Tr,w=load(r); t0=w[0] if t0 is None else t0; t1=w[1] if t1 is None else t1
    U=U[(U[:,0]>=t0)&(U[:,0]<=t1)]; X=X[(X[:,0]>=t0)&(X[:,0]<=t1)]
    ut,ud,uw=U.T; aw=np.abs(uw); S=len(SEEDS); rng=[np.random.default_rng(s) for s in SEEDS]
    T=lambda t,j:np.interp(t,Tr[:,0],Tr[:,j]); St=np.zeros((S,5)); a=ut[0]
    St[:,0]=T(a,1)+[g.normal(0,.1) for g in rng]; St[:,1]=T(a,2)+[g.normal(0,.1) for g in rng]
    St[:,2]=T(a,3)+0+np.array([g.normal(0,np.deg2rad(3)) for g in rng])
    P=np.zeros((S,5,5)); P[:,0,0]=P[:,1,1]=.01; P[:,2,2]=np.deg2rad(3)**2; P[:,3,3]=np.deg2rad(.03)**2; P[:,4,4]=.01
    I=np.eye(5); ARW=np.deg2rad(.08); xi=0; G=[]; HT=[]; cell=np.zeros((2,2)); skip=0; ntot=0; rf=[]; g=t0+1
    for k in range(1,len(ut)):
        while g<ut[k]: G.append((g,St.copy())); g+=1            # last state before the grid point
        dt=ut[k]-ut[k-1]; ds=ud[k]; dpm=.5*(uw[k]+uw[k-1])*dt; dpe=dpm-St[:,3]*dt; pm=St[:,2]+dpe/2; c,s=np.cos(pm),np.sin(pm)
        St[:,0]+=ds*c; St[:,1]+=ds*s; St[:,2]+=dpe
        F=np.tile(I,(S,1,1)); F[:,0,2]=-ds*s; F[:,1,2]=ds*c; F[:,2,3]=-dt; Q=np.zeros((S,5,5)); q=(.01*ds)**2+1e-8
        Q[:,0,0]=q*c*c+1e-8; Q[:,1,1]=q*s*s+1e-8; Q[:,0,1]=Q[:,1,0]=q*c*s; Q[:,2,2]=ARW**2*dt+(.01*dpm)**2; Q[:,3,3]=np.deg2rad(.0003)**2*dt; Q[:,4,4]=1e-6*dt
        P=F@P@F.transpose(0,2,1)+Q
        while xi<len(X) and X[xi,0]<=ut[k]:
            t,sv,z=X[xi]; xi+=1
            for m in 'rs':
                H=np.zeros((S,5))
                if m=='r':
                    if pol=='H0' or not (.5<z<15): continue
                    hv,hx,hy=M.hr(St[:,0],St[:,1]); hv=hv+St[:,4]; H[:,0],H[:,1],H[:,4]=hx,hy,1; R=vt(St[:,0],St[:,1],rrr); v=z
                else:
                    if pol in('H0','H1') or not np.isfinite(sv): continue
                    hv,hx,hp=M.hs(St[:,0],St[:,2]); H[:,0],H[:,2]=hx,hp; R=COV['kappa_s']*vt(St[:,0],St[:,1],rss); v=sv
                nu=v-hv; PH=np.einsum('sij,sj->si',P,H); Sn=np.einsum('si,si->s',H,PH)+R; ok=nu**2/Sn<=GATE
                if m=='s':
                    d=np.abs((np.rad2deg(St[:,2])+45)%90-45); D=d>37.5; w=(ut>t-.5)&(ut<=t); tn=bool(w.any() and aw[w].mean()>=np.deg2rad(2))
                    for i in(0,1): cell[i,int(tn)]+=(D==bool(i)).sum()/S
                    sk=dict(fixed=False&D,diag=D,turn=np.full(S,tn),both=D&tn)[pol]; skip+=(sk&ok).sum()/S; ok=ok&~sk; ntot+=1
                K=PH/Sn[:,None]; K[~ok]=0; St=St+K*nu[:,None]; L=I-np.einsum('si,sj->sij',K,H); P=L@P@L.transpose(0,2,1)+np.einsum('si,sj->sij',K,K)*R[:,None,None]
            rf.append(np.rad2deg(wrap(St[:,2]-T(t,3))))
    ref=Tr[:,0]; keep=[(t,s) for t,s in G if (lambda i:i>0 and i<len(ref) and ref[i]-ref[i-1]<=.5)(np.searchsorted(ref,t))]
    E=np.array([np.rad2deg(wrap(s[:,2]-T(t,3))) for t,s in keep])
    return dict(rf=float(np.median(np.sqrt((np.array(rf)**2).mean(0)))),grid=np.sqrt((E**2).mean(0)),cell=cell,skip=skip,n=ntot,ts=[t for t,_ in keep],E=E)
if __name__=='__main__':
    U,X,Tr,w=load('Loop')
    # lap cuts: passages of (1.3,0.4) corner start -> use truth x<1.6 & heading near 0 entering top lane
    m=(Tr[:,0]>=w[0])&(Tr[:,0]<=w[1]); t,x,y=Tr[m,0],Tr[m,1],Tr[m,2]; up=(y>0)&(x<2); c=[t[i] for i in range(1,len(t)) if up[i] and not up[i-1] and x[i]<1.7]; print('lap starts',np.round(np.array(c)-w[0]),w[1]-w[0])
    for r,cuts in(('Loop',[(None,None)]),('Zigzag',[(None,None)])):
        for p in('fixed','both','diag','turn'):
            o=rep(r,p); print(r,p,'rf %.3f grid %.3f skip %.1f n %d'%(o['rf'],np.median(o['grid']),o['skip'],o['n']),o['cell'].round(1).tolist() if p=='fixed' else '',flush=True)
