"""Is the far-side distortion fixed to the room or to the robot? residual = measured s - RT s, sweep and eight drives."""
import numpy as np,pandas as pd,sys,os
sys.path.insert(0,'/home/user/w/c6x/code'); from other_drives import *
d=pd.read_pickle('d.pkl'); d['srt']=np.load('/home/user/w/rt/s/sweep.npz')['s']; d['e']=d.s_PRIMARY-d.srt; w=lambda x:(x+180)%360-180
def prof(dx,dy,psi,e,m,frame):
    be=np.rad2deg(np.arctan2(-dy,-dx)); r=w(psi) if frame=='room' else w(be-psi); b=((r+195)%360//30).astype(int); return np.array([np.nanmean(e[m&(b==k)]) if (m&(b==k)).sum()>4 else np.nan for k in range(12)]),np.array([(m&(b==k)).sum() for k in range(12)])
print('bins centre',np.arange(-180,180,30))
def show(n,dx,dy,psi,e):
    for lo,hi in((0,1.2),(1.2,1.65),(1.65,9)):
        a=np.abs(dx); L=(dx<0)&(a>=lo)&(a<hi); R=(dx>0)&(a>=lo)&(a<hi); print(f'{n} |dx| {lo}-{hi}')
        for f in('room','robot'):
            l,nl=prof(dx,dy,psi,e,L,f); r,nr=prof(dx,dy,psi,e,R,f); k=np.isfinite(l)&np.isfinite(r); print(' ',f,'L',l.round(2),'\n        R',r.round(2),'corr L-R %.2f'%np.corrcoef(l[k],r[k])[0,1], 'n',nl.min(),nr.min())
show('SWEEP',d.dx_m.values,np.zeros(len(d)),d.psi_deg.values,d.e.values)
X=[]
for n,_ in JOBS[:8]:
    U,Z,T=load(n,'data'); f=[np.interp(Z[:,0],T[:,0],T[:,k]) for k in(1,2,3)]; X.append(np.c_[f[0]-kern.AX,f[1]-kern.AY,np.rad2deg(f[2]),Z[:,1],np.load(f'/home/user/w/rt/s/{n}.npz')['s']])
q=np.concatenate(X); show('DRIVES',q[:,0],q[:,1],q[:,2],q[:,3]-q[:,4])
print('harmonics of measured s by station: 1psi amplitude and direction of bearing');
for s,g in d.groupby('station'):
    a=np.deg2rad(g.psi_deg.values); B=np.c_[np.ones(len(a)),np.cos(2*a),np.sin(2*a),np.cos(a),np.sin(a)]; c=np.linalg.lstsq(B,g.s_PRIMARY.values,rcond=None)[0]; t=np.linalg.lstsq(B,g.srt.values,rcond=None)[0]; print(f'{g.dx_m.median():6.2f} psi0 3-term {np.rad2deg(np.arctan2(*(np.linalg.lstsq(B[:,:3],g.s_PRIMARY.values,rcond=None)[0][[2,1]])))/2:6.1f} psi0 with 1psi {np.rad2deg(np.arctan2(c[2],c[1]))/2:6.1f}  1psi amp {np.hypot(c[3],c[4]):.2f} toward yaw {np.rad2deg(np.arctan2(c[4],c[3])):6.0f} | RT 1psi {np.hypot(t[3],t[4]):.2f} {np.rad2deg(np.arctan2(t[4],t[3])):5.0f}')
