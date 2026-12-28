"""Antenna file: direct-path s of the old and the new FFD at the confirmed mounting (existing grids of 12-24), read at the sweep poses. Then: is what remains fixed to the robot or to the room?"""
import sys; sys.path.insert(0,'/mnt/project-files/psi0_cause_20261228/code'); import numpy as np,pandas as pd
from scan import score,PO,MS,DX
R=[dict(cond='MEASURED',**score(MS))]; K={}
for n in('pub','oldphys','newphys'):
    z=np.load(f'/home/user/w/cause/g_{n}.npz'); G,X,Y,P=z['G'],z['DX'],z['DY'],z['PS']; P=np.rad2deg(P) if P.max()<10 else P; print(n,X[[0,-1]],Y[[0,-1]],P[[0,1,-1]],np.nanmin(G),np.nanmax(G)); g=G[:,np.argmin(abs(Y))]; g=np.c_[g,g[:,:1]]; Pp=np.r_[P,P[0]+360]
    ix=np.clip(np.searchsorted(X,DX)-1,0,len(X)-2); w=(DX-X[ix])/(X[ix+1]-X[ix]); q=(PO.psi_deg.values-P[0])%360+P[0]; f=lambda i:np.array([np.interp(a,Pp,g[k]) for a,k in zip(q,i)]); K[n]=f(ix)*(1-w)+f(ix+1)*w; R.append(dict(cond=n,**score(K[n])))
d=pd.DataFrame(R); print(d.drop(columns='curve').round(3).to_string()); [print(c,k) for c,k in zip(d.cond,d.curve)]
o=np.load('/home/user/w/cause/orient_s.npz'); K['rt old confirmed']=o['tag 180 anchor 180 feed -45']; K['rt stored']=o['tag 0 anchor 0 feed +45']; np.savez('/home/user/w/cause/k.npz',**K)
psi=PO.psi_deg.values; rel=(np.where(DX<0,0.,180.)-psi+180)%360-180
def dm(a): b=((np.asarray(a)%360)//30).astype(int); return np.eye(12)[b]
def cv(X,y,g):
    p=np.zeros(len(y))
    for k in np.unique(g): t=g!=k; p[~t]=X[~t]@np.linalg.solve(X[t].T@X[t]+1e-2*np.eye(X.shape[1]),X[t].T@y[t])
    return 1-np.sum((y-p)**2)/np.sum(y**2),p
out=np.abs(DX)>=1.65; st=PO.station.values
for n in K:
    e=(MS-K[n])[out]; r=[]; 
    for f in(dm(rel[out]),dm(psi[out])): r.append(cv(f,e,st[out])[0])
    b=[np.array([e[(DX[out]*s>0)&(((rel[out]%360)//30).astype(int)==k)].mean() for k in range(12)]) for s in(-1,1)]; c=[np.array([e[(DX[out]*s>0)&(((psi[out]%360)//30).astype(int)==k)].mean() for k in range(12)]) for s in(-1,1)]
    print(f'{n:18s} share of out-zone residual power explained at an unseen station: robot frame {r[0]:.2f} room frame {r[1]:.2f} | corr L-R robot {np.corrcoef(*b)[0,1]:.2f} room {np.corrcoef(*c)[0,1]:.2f}')
    if n in('newphys','rt old confirmed'): print('   rel 0..330 L',b[0].round(2),'\n              R',b[1].round(2))
