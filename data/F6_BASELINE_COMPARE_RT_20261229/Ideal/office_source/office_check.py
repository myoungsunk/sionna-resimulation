"""Validation of raw Office-E rays and projected channels."""
import csv, json, hashlib, sys
from pathlib import Path
import numpy as np
rows=list(csv.DictReader(open('reference_poses.csv')))
assert len(rows)==756
assert [int(r['pose_id']) for r in rows]==list(range(756))
scene=json.loads(Path('scene_f6/SCENE.json').read_text())
assert len(scene['material_bindings'])==42
for mesh in scene['material_bindings']:
    assert hashlib.sha256((Path('scene_f6')/mesh['ply']).read_bytes()).hexdigest()==mesh['sha256']
fail=[]
found={'A':0,'BC_elements':0}
max_error={'distance_m':0.,'center_sum':0.,'center_LoS':0.}
outset=[]
for j in range(21+1512):
    a=j<21
    k=j if a else j-21
    path=Path('fit_%03d.npz'%j if a else 'bc/el_%04d.npz'%k)
    if not path.exists():
        fail.append(j)
        continue
    with np.load(path) as f:z=dict(f)
    if a:
        orders=rows[36*k:36*k+36]
        assert np.array_equal(z['idx'],[int(r['pose_id']) for r in orders])
        assert np.array_equal(z['yaw'],[float(r['psi_deg']) for r in orders])
        x,y=float(orders[0]['x_m']),float(orders[0]['y_m'])
        assert z['h'].shape==z['l'].shape==(36,257,2)
        assert z['v'].shape==(36,2,len(z['tau']))
        assert np.array_equal(z['freq'],6500000000+1950000*np.arange(-128,129))
        found['A']+=1
        station=k
    else:
        i,p=divmod(k,2)
        r=rows[i]
        assert z['i']==k and z['psi']==float(r['psi_deg'])
        offset=.01155*(1-2*p)
        x=float(r['x_m'])+offset*np.cos(np.deg2rad(z['psi']))
        y=float(r['y_m'])+offset*np.sin(np.deg2rad(z['psi']))
        assert abs(z['x']-x)<1e-14 and abs(z['y']-y)<1e-14
        assert z['h'].shape==z['l'].shape==(257,2)
        assert z['v'].shape==(2,len(z['tau']))
        found['BC_elements']+=1
        station=21+(i//36)*36+((i%36+18*p)%36)
        if z['direct']:outset.append(k)
    assert (Path('rays')/('site_%04d.npz'%station)).is_file()
    assert np.isfinite(z['h']).all() and np.isfinite(z['l']).all() and np.isfinite(z['v']).all() and np.isfinite(z['tau']).all()
    assert np.isin(z['ob'][z['event']!=0],np.arange(1,43)).all()
    los,=np.flatnonzero((z['event']==0).all(axis=1))
    max_error['distance_m']=max(max_error['distance_m'],float(abs(z['tau'][los]*299792458.-np.linalg.norm([x-5.,y-2.2,1.568]))))
    for label,ref,value in [('center_sum',z['h'][...,128,:],z['v'].sum(axis=-1)),('center_LoS',z['l'][...,128,:],z['v'][...,los])]:
        np.testing.assert_allclose(ref,value,atol=1e-15,rtol=1e-11)
        max_error[label]=max(max_error[label],float(abs(value-ref).max()))
assert max_error['distance_m']<1e-5
print(found,max_error,'missing',len(fail),'direct endpoint count',len(outset))
if '--final' in sys.argv:
    assert not fail
    assert len(list(Path('rays').glob('site_*.npz')))==777
    Path('office_check.json').write_text(json.dumps(dict(counts=found,max_errors=max_error,n_sites=777,exact_elements=outset,missing=fail),indent=2)+'\n')
