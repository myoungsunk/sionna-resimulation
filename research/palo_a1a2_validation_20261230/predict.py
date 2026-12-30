"""Frozen E contrast and exact Jacobian. Use anchor-relative u,v in m and yaw in rad."""
import numpy as np,json
from pathlib import Path
cfg=json.loads(Path(__file__).with_name('final_model.json').read_text(encoding='utf-8'))
k=np.asarray(cfg['knots_m'])
table=np.asarray(cfg['c_a_b'])
cfg0=cfg['replay']
def observe(u,v,psi):
 u,v,psi=np.broadcast_arrays(np.asarray(u,float),np.asarray(v,float),np.asarray(psi,float))
 if not (np.isfinite(u)&np.isfinite(v)&np.isfinite(psi)).all():raise ValueError('nonfinite coordinate')
 i=np.clip(np.searchsorted(k,u,side='right')-1,0,len(k)-2)
 w=(np.clip(u,k[0],k[-1])-k[i])/(k[i+1]-k[i])
 c,a,b=np.moveaxis((1-w[...,None])*table[i]+w[...,None]*table[i+1],-1,0)
 dc,da,db=np.moveaxis((table[i+1]-table[i])/(k[i+1]-k[i])[...,None],-1,0)
 C,S=np.cos(2*psi),np.sin(2*psi)
 gu=np.where((u>k[0])&(u<k[-1]),dc+da*C+db*S,0.)
 gp=2*(b*C-a*S)
 JJ=np.stack([gu,np.zeros_like(gu),gp],axis=-1)
 var=cfg0['ks']*np.interp(np.hypot(u,v),cfg0['variance_knots_m'],cfg0['vs'])
 return dict(s=c+a*C+b*S,H_uvpsi=JJ,R_s=var,clamped=(u<k[0])|(u>k[-1]))
if __name__=='__main__':
 print(observe(-1.,.30,np.deg2rad(20.)))
