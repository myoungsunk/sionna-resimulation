import json,sys,time
from pathlib import Path
import numpy as np
from run_f6_rt import load_runtime,capture_trace,load_scene
root=Path('/work')
from project import P,ANCHOR_ROTATION,rot_z,banks,f,groups,project

ax,ay=5.3564,0.
positions=[('P1',round(k*.3,3),0.) for k in range(-10,11)]
rows=[(tag,ax+dx,ay+dy,psi) for tag,dx,dy in positions for psi in range(0,360,10)]
assert len(rows)==756
def trace(i,x,y):
    if i<21: return root/'wide_rays'/('A_%03d.npz'%i)
    return root/'wide_rays'/('el_%04d.npz'%(i-21))
if sys.argv[1]=='A':
    from project import project
    n,w=map(int,sys.argv[2:])
    for i in range(w,len(positions),n):
        a,dx,dy=positions[i]
        out=root/('fit_%03d.npz'%i)
        if out.exists():continue
        start=time.time()
        path=trace(i,ax+dx,ay+dy)
        if not path.exists():continue
        yaw=np.arange(0,360,10)
        h,l,(tau,ev,ob,v)=project(path,yaw)
        np.savez_compressed(out,h=h,l=l,tau=tau,event=ev,ob=ob,v=v,yaw=yaw,freq=f,x=ax+dx,y=ay+dy,direct='bin_path_offsets' in np.load(path))
        print('DONE',i,a,dx,dy,time.time()-start,flush=True)
    sys.exit(0)

rh=P.Bank(dict(np.load('noflip/RHCP_bank.npz')))
assert np.array_equal(f,rh.freqs_hz)
n,w=map(int,sys.argv[2:])
def endpoint(i):
    a,x,y,psi=rows[i//2]
    delta=(1-2*(i%2))*.01155
    return x+delta*np.cos(np.deg2rad(psi)),y+delta*np.sin(np.deg2rad(psi)),psi
# Both members use the same phase center after 180 deg yaw plus port exchange.
# Reproject each distinct antenna yaw on the common channel separately.
jobs=[j*72+p for j in range(20,-1,-1) for p in range(36)]
for job in jobs[w::n]:
    x,y,psi=endpoint(job)
    t=time.time()
    mate=job+36+(1-2*(job%2))
    if all((root/'bc'/('el_%04d.npz'%i)).exists() for i in (job,mate)):continue
    path=trace(21+job,x,y)
    if not path.exists():continue
    for i in (job,mate):
        xx,yy,psi=endpoint(i)
        assert np.hypot(xx-x,yy-y)<1e-12
        out=root/'bc'/('el_%04d.npz'%i)
        if out.exists():continue
        with np.load(path) as z:raw=dict(z)
        H=np.empty((len(f),2),complex)
        L=np.empty_like(H)
        used=np.zeros(len(f),int)
        for ids,tau,ang,J,ev,ob in groups(raw):
            used[ids]+=1
            k,=np.flatnonzero((ev==0).all(axis=1))
            assert abs(tau[k]*299792458.-np.linalg.norm([x-ax,y-ay,1.568]))<1e-5
            tx=P.field_world(banks[0],ANCHOR_ROTATION,*ang[:2],ids)
            rx=np.stack([P.field_world(b,rot_z(psi),*ang[2:],ids) for b in (banks[0],rh)])
            v=np.einsum('rbni,bni->brn',rx,np.einsum('bnij,bnj->bni',J,tx))*np.exp(-2j*np.pi*f[ids,None]*tau[None,:])[:,None,:]
            H[ids]=v.sum(-1)
            L[ids]=v[:,:,k]
            np.testing.assert_allclose(H[ids],P.channel_from_jones(J,tau,f[ids],rx,tx[None])[:,:,0],atol=1e-16,rtol=1e-11)
            if 256 in ids:meta=dict(tau=tau,event=ev,ob=ob,v=v[list(ids).index(256)])
        assert (used==1).all() and np.isfinite(H).all() and np.isfinite(L).all()
        np.savez_compressed(out,h=H,l=L,x=x,y=y,psi=psi,i=i,direct='bin_path_offsets' in raw,**meta)
        print('DONE',i,x,y,'bin_path_offsets' in raw,round(time.time()-t,2),flush=True)
