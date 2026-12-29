"""Additional mounting control with the LP+ pattern rotated -90 degrees around each phase center."""
from project import *
import os
import time
r=list(csv.DictReader(open('reference_poses.csv')))
def produce(i):
    path=root/'rays'/('el_%04d.npz'%i)
    with np.load(root/'bc'/path.name) as z:elem=dict(z)
    psi=float(r[i//2]['psi_deg'])
    assert psi==elem['psi']
    hh,ll,(tau,ev,ob,v)=project(path,[psi,psi-90])
    for full,key in [(hh,'h'),(ll,'l')]:
        np.testing.assert_allclose(full[0,:,0],elem[key][:,0],atol=1e-16,rtol=1e-11)
    assert np.array_equal(elem['tau'],tau)
    np.testing.assert_allclose(v[0,0],elem['v'][0],atol=1e-16,rtol=1e-11)
    np.savez_compressed(root/'co'/path.name,h=hh[1,:,0],l=ll[1,:,0],v=v[1,0],i=i)
if __name__=='__main__':
    m,w=map(int,sys.argv[1:])
    todo=set(range(w,len(r)*2,m))
    while todo:
        ready=[i for i in sorted(todo) if (root/'bc'/('el_%04d.npz'%i)).exists()]
        if not ready:
            time.sleep(15)
            continue
        for i in ready:
            if not (root/'co'/('el_%04d.npz'%i)).exists():produce(i)
            todo.remove(i)
    print('COMPLETE',w,flush=True)

