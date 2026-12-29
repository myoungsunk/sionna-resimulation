"""Additional mounting control with the LP+ pattern rotated -90 degrees around each phase center."""
from project import *
import os
import time
r=[{'psi_deg':psi} for j in range(21) for psi in range(0,360,10)]
def produce(i):
    path=root/'rays'/('pos_%05d.npz'%(104+i//72*72+i%72%36 if i%72<36 else 104+i//72*72+((i%72-36)^1)))
    with np.load(root/'bc'/('el_%04d.npz'%i)) as z:elem=dict(z)
    psi=float(r[i//2]['psi_deg'])
    assert psi==elem['psi']
    hh,ll,(tau,ev,ob,v)=project(path,[psi,psi-90])
    for full,key in [(hh,'h'),(ll,'l')]:
        np.testing.assert_allclose(full[0,:,0],elem[key][:,0],atol=1e-16,rtol=1e-11)
    assert np.array_equal(elem['tau'],tau)
    np.testing.assert_allclose(v[0,0],elem['v'][0],atol=1e-16,rtol=1e-11)
    np.savez_compressed(root/'co'/('el_%04d.npz'%i),h=hh[1,:,0],l=ll[1,:,0],v=v[1,0],i=i)
if __name__=='__main__':
    m,w=map(int,sys.argv[1:])
    for i in range(w,len(r)*2,m):
        path=root/'co'/('el_%04d.npz'%i)
        if path.exists():continue
        if not (root/'bc'/path.name).exists():continue
        produce(i)
    print('OK',w,flush=True)
