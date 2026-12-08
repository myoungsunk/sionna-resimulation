import numpy as np
AX,H=10.0,2.2
def fit(psi,s):
    A=np.c_[np.ones_like(psi),np.cos(2*psi),np.sin(2*psi)]; c,*_=np.linalg.lstsq(A,s,rcond=None)
    return c[0],np.hypot(c[1],c[2]),0.5*np.degrees(np.arctan2(c[2],c[1])),(s-A@c).std()
def l3(axis_angle,bore,k):
    # Ludwig-3 polarization of an aperture element with boresight 'bore' (+z or -z), co-pol axis at axis_angle from x in the horizontal plane, toward direction k
    z=np.array([0,0,bore]); xh=np.array([np.cos(axis_angle),np.sin(axis_angle),0.0]); yh=np.cross(z,xh)
    ct=k@z; st=np.sqrt(max(1-ct*ct,0)); ph=np.arctan2(k@yh,k@xh)
    th_hat=(ct*(np.cos(ph)*xh+np.sin(ph)*yh)-st*z); ph_hat=-np.sin(ph)*xh+np.cos(ph)*yh
    return np.cos(ph)*th_hat-np.sin(ph)*ph_hat     # L3 co-pol unit vector for x-polarised element
def dip(axis_angle,k):
    u=np.array([np.cos(axis_angle),np.sin(axis_angle),0.0]); return u-k*(u@k)   # unnormalised: includes dipole gain
def sweep(x,gam,bb,model):
    psi=np.radians(np.arange(-180,180,10)); s=[]
    A=np.array([AX,0,H]); T=np.array([x,0,0]); k=(T-A)/np.linalg.norm(T-A)
    for p in psi:
        if model=='l3':
            ea=l3(gam,-1,k); ep=l3(p+bb,+1,-k); em=l3(p+bb-np.pi/2,+1,-k)
        else:
            ea=dip(gam,k); ea/=np.linalg.norm(ea); ep=dip(p+bb,k); em=dip(p+bb-np.pi/2,k)
        qp,qm=(ea@ep)**2,(ea@em)**2; s.append((qp-qm)/(qp+qm))
    return fit(psi,np.array(s))
for gam_deg in (135,):
  for model in ('dip','l3'):
    print(model,'gamma',gam_deg)
    for x in (1.2,3.9,6.6,7.95,9.3,9.75,10.2,10.65,12.0,13.35,16.05,18.75):
        r=sweep(x,np.radians(gam_deg),np.pi/4,model); print('  x=%5.2f s0=%+.3f eta=%.3f psi0=%+6.1f rms=%.3f'%(x,*r))
