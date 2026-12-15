import numpy as np, pandas as pd
import os
EQ5=os.environ.get('EQ5_DATA','../awpl_station_sweep_eq5_20261209/data'); W=os.environ.get('WORK','.')
from sweep import XA, YA
REAR0,LAT0=2.0476936631970295,0.00571432716697462
AXd,AYd=XA-REAR0,YA-LAT0          # anchor in drive (P01) frame
SIG_SP,SIG_RP=0.0906,0.0877        # per-txn packet noise, stationary sweep (within-pose std, median)
def zidx(dx):
    a=np.abs(dx); return np.where(a<0.8,0,np.where(a<2.0,1,2))
S=pd.read_csv(EQ5+'/station_sweep_points.csv'); F=pd.read_csv(EQ5+'/station_fits.csv'); F=F[F.source=='meas']
T=pd.read_pickle(W+'/sweep_txn.pkl')
def st_table():
    rows=[]
    for st,g in S.groupby('station'):
        p=np.deg2rad(g.psi_deg.values); X=np.c_[np.ones(len(p)),np.cos(2*p),np.sin(2*p)]
        c,*_=np.linalg.lstsq(X,g.s_meas.values,rcond=None)
        f=F[F.station==st].iloc[0]; pe=np.deg2rad(f.eq5_psi0_deg)
        tt=T[T.new_name==st]; r=tt.rng[(tt.rng>0.5)&(tt.rng<15)]
        rows.append(dict(station=st,dx=g.dx_m.iloc[0],dy=g.y_m.iloc[0]-YA,c0=c[0],a=c[1],b=c[2],
            e0=f.eq5_s0,ea=f.eq5_eta*np.cos(2*pe),eb=f.eq5_eta*np.sin(2*pe),r_med=np.median(r)))
    return pd.DataFrame(rows).sort_values('dx').reset_index(drop=True)
ST=st_table()
# range geometry: r = sqrt(dx^2+dy^2+h^2) + b0, LS over stations
from scipy.optimize import least_squares
res=least_squares(lambda p: np.sqrt(ST.dx**2+ST.dy**2+p[0]**2)+p[1]-ST.r_med,[1.5,0.3])
HZ,B0=res.x; ST['rbias']=ST.r_med-np.sqrt(ST.dx**2+ST.dy**2+HZ**2)
class Model:
    def __init__(s,ST,kind='M4'):
        s.dx=ST.dx.values
        cols={'M4':('c0','a','b'),'M5':('e0','ea','eb')}[kind]
        s.C0,s.A,s.B=(ST[c].values for c in cols); s.RB=ST.rbias.values
        s.dC0,s.dA,s.dB=(np.gradient(v,s.dx) for v in (s.C0,s.A,s.B))
    def hs(s,x,psi):
        d=x-AXd; dc=np.clip(d,s.dx[0],s.dx[-1]); inr=(d>s.dx[0])&(d<s.dx[-1])
        c2,s2=np.cos(2*psi),np.sin(2*psi); a,b=np.interp(dc,s.dx,s.A),np.interp(dc,s.dx,s.B)
        hx=np.interp(dc,s.dx,s.dC0)+np.interp(dc,s.dx,s.dA)*c2+np.interp(dc,s.dx,s.dB)*s2
        return np.interp(dc,s.dx,s.C0)+a*c2+b*s2, np.where(inr,hx,0.0), -2*a*s2+2*b*c2
    def hr(s,x,y):
        dx,dy=x-AXd,y-AYd; rh=np.sqrt(dx**2+dy**2+HZ**2)
        return rh+np.interp(np.clip(dx,s.dx[0],s.dx[-1]),s.dx,s.RB), dx/rh, dy/rh
def loso(kind):
    rows=[]
    for i,r in ST.iterrows():
        Mi=Model(ST.drop(i).reset_index(drop=True),kind); g=S[S.station==r.station]
        x=g.dx_m.values+AXd; p=np.deg2rad(g.psi_deg.values); e_s=g.s_meas.values-Mi.hs(x,p)[0]
        tt=T[(T.new_name==r.station)&(T.rng>0.5)&(T.rng<15)]
        e_r=tt.rng.values-Mi.hr(tt.dx.values+AXd,tt.dy.values+AYd)[0]
        rows+= [(r.dx,'s',v) for v in e_s]+[(r.dx,'r',v) for v in e_r]
    L=pd.DataFrame(rows,columns=['dx','k','e']); L['zone']=zidx(L.dx)
    q=lambda k: L[L.k==k].groupby('zone').e.apply(lambda v: np.sqrt(np.mean(v**2))).reindex([0,1,2]).values
    # pose-level s residual already averages ~30 txn, so add per-txn packet var; range residual is per-txn
    return q('s'), q('r'), L
if __name__=='__main__':
    print('HZ %.3f b0 %.3f anchor drive (%.4f, %.4f)'%(HZ,B0,AXd,AYd))
    for k in ['M4','M5']:
        zs,zr,L=loso(k); print(k,'LOSO s rms',zs.round(4),'range rms',zr.round(4),'R_ss',(zs**2+SIG_SP**2).round(4),'R_rr',(zr**2).round(4))
    print(ST.round(3).to_string())
